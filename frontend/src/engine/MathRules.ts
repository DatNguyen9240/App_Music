import { EasingName, WordScript } from '../types/timeline';

export function clamp01(v: number): number {
  return Math.max(0, Math.min(1, v));
}

/**
 * Non-linear easing functions (linear is strictly forbidden).
 */
export function evaluateEasing(t: number, easing: EasingName, bpm = 120): number {
  const x = clamp01(t);
  switch (easing) {
    case 'Expo.out':
      return x === 1 ? 1 : 1 - Math.pow(2, -10 * x);
    case 'Back.out': {
      const c1 = 1.70158;
      const c3 = c1 + 1;
      return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
    }
    case 'Cubic.inOut':
      return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
    case 'Sine.out':
      return Math.sin((x * Math.PI) / 2);
    case 'Spring.bpm': {
      const freq = (bpm / 60) * 2.2;
      const decay = 6.5;
      return x === 1 ? 1 : 1 - Math.exp(-decay * x) * Math.cos(freq * Math.PI * x);
    }
  }
}

export interface WordTransformState {
  visible: boolean;
  progress: number;
  karaokeFill: number;
  opacity: number;
  scale: number;
  offsetX: number;
  offsetY: number;
  letterSpacingPx: number;
  blurPx: number;
  fontWeight: number;
}

/**
 * Computes word kinetic transform obeying:
 * - Anticipation: 50ms - 100ms before start
 * - Duration < 0.2s: fast snap (0.05s), no blur
 * - Duration > 0.8s: sustain life (scale 1.0 -> 1.12, letter-spacing, vibrato)
 * - Gap > 1.5s: slow_blur_out
 */
export function computeWordTransform(
  word: WordScript,
  currentTime: number,
  lineEnd: number,
  gapAfterSec: number,
  easing: EasingName,
  bpm: number,
  vocalBindingStrength: number
): WordTransformState {
  const anticipationSec = Math.min(0.1, Math.max(0.05, (word.anticipation_ms || 70) / 1000));
  const effectiveStart = word.start - anticipationSec;
  const duration = Math.max(0.05, word.end - word.start);

  const outWindow = gapAfterSec > 1.5 ? 0.9 : 0.35;
  if (currentTime < effectiveStart || currentTime > lineEnd + outWindow) {
    return {
      visible: false,
      progress: 0,
      karaokeFill: 0,
      opacity: 0,
      scale: 1,
      offsetX: 0,
      offsetY: 0,
      letterSpacingPx: 0,
      blurPx: 0,
      fontWeight: 600,
    };
  }

  // Entry duration rule
  const entryDuration = duration < 0.2 ? 0.05 : Math.min(0.32, duration * 0.6);
  const rawEntry = clamp01((currentTime - effectiveStart) / entryDuration);
  const easedEntry = evaluateEasing(rawEntry, easing, bpm);
  const karaokeFill = clamp01((currentTime - word.start) / duration);

  let scale = 1;
  let offsetX = 0;
  let offsetY = 0;
  let opacity = easedEntry;
  let blurPx = 0;
  let letterSpacingPx = 0;

  if (duration < 0.2) {
    // Fast rap/cut: crisp snap, zero blur
    scale = 0.85 + 0.15 * easedEntry;
    blurPx = 0;
  } else if (word.motion_module === 'pop_punch') {
    scale = 1.25 - 0.25 * easedEntry;
    if (word.emphasis === 3) scale *= 1.12;
  } else if (word.motion_module === 'fade_drift') {
    offsetY = (1 - easedEntry) * 18;
    blurPx = (1 - easedEntry) * 3;
  } else if (word.motion_module === 'word_painting') {
    const activeT = clamp01((currentTime - word.start) / Math.max(0.4, duration));
    if (word.word_painting_preset === 'gravity_fall') {
      offsetY = activeT * activeT * 28;
    } else if (word.word_painting_preset === 'float_drift') {
      offsetY = -Math.sin(activeT * Math.PI) * 18;
    } else if (word.word_painting_preset === 'shatter_dust') {
      letterSpacingPx = activeT * 10;
      opacity *= 1 - activeT * 0.35;
    } else if (word.word_painting_preset === 'freeze_frost') {
      scale = 1.04;
      blurPx = activeT * 1.5;
    }
  }

  // Long sustain (> 0.8s): keep word alive
  if (duration > 0.8 && currentTime >= word.start && currentTime <= word.end) {
    const sustainT = clamp01((currentTime - word.start) / duration);
    scale *= 1 + 0.12 * sustainT;
    letterSpacingPx += sustainT * 4.5;
    offsetY += Math.sin(currentTime * 28) * 1.2; // subtle vibrato
  }

  // Gap > 1.5s: slow_blur_out after lineEnd
  if (currentTime > lineEnd) {
    const outT = clamp01((currentTime - lineEnd) / outWindow);
    opacity *= 1 - outT;
    if (gapAfterSec > 1.5) {
      blurPx += outT * 10;
      scale *= 1 + outT * 0.06;
    }
  }

  // Variable font weight driven by vocal RMS energy
  const baseWeight = word.emphasis === 3 ? 800 : word.emphasis === 2 ? 700 : 500;
  const dynamicBoost = Math.round(word.rms_energy * vocalBindingStrength * 250);
  const fontWeight = Math.min(900, Math.max(300, baseWeight + dynamicBoost));

  return {
    visible: opacity > 0.01,
    progress: easedEntry,
    karaokeFill,
    opacity,
    scale,
    offsetX,
    offsetY,
    letterSpacingPx,
    blurPx,
    fontWeight,
  };
}
