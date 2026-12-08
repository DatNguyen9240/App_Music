import { AspectRatio, LineScript, SectionScript, TimelineScript } from '../types/timeline';
import { computeWordTransform } from './MathRules';
import { getCanvasDimensions } from './SafeZoneManager';
import { measureVietnameseText } from './TextMeasurer';

export interface RenderOptions {
  aspectRatio: AspectRatio;
  showSafeZone: boolean;
  vjPulseStrength: number;
}

export function renderFrame(
  ctx: CanvasRenderingContext2D,
  script: TimelineScript,
  currentTime: number,
  options: RenderOptions
): void {
  const { width, height, safeRect } = getCanvasDimensions(
    options.aspectRatio,
    script.export_config.safe_zone_margin_pct,
    0.5
  );

  if (ctx.canvas.width !== width || ctx.canvas.height !== height) {
    ctx.canvas.width = width;
    ctx.canvas.height = height;
  }

  const palette = (script.global_style.background.params.palette as string[] | undefined) ?? [
    '#0B0D17',
    '#FF2A85',
    '#00F0FF',
    '#FFFFFF',
  ];

  const activeSection: SectionScript | undefined =
    script.sections.find((s) => currentTime >= s.start && currentTime <= s.end) ?? script.sections[0];

  const bpm = script.meta.bpm || 120;
  const beatPhase = (currentTime * (bpm / 60)) % 1;
  const beatImpulse = Math.pow(1 - beatPhase, 3);

  // Seamless Loop helper: smooth phase wrapping
  const loopPhase = script.export_config.seamless_loop
    ? (currentTime / Math.max(1, script.meta.duration_sec)) * Math.PI * 2
    : currentTime * 0.6;

  // 1. Background: fluid_mesh_gradient synced to BPM
  ctx.save();
  ctx.fillStyle = palette[0];
  ctx.fillRect(0, 0, width, height);

  const grad1X = width * (0.5 + 0.25 * Math.cos(loopPhase));
  const grad1Y = height * (0.4 + 0.2 * Math.sin(loopPhase));
  const rad1 = ctx.createRadialGradient(grad1X, grad1Y, 10, grad1X, grad1Y, Math.max(width, height) * 0.75);
  rad1.addColorStop(0, palette[1] + 'AA');
  rad1.addColorStop(1, 'transparent');
  ctx.fillStyle = rad1;
  ctx.fillRect(0, 0, width, height);

  const grad2X = width * (0.5 - 0.25 * Math.sin(loopPhase));
  const grad2Y = height * (0.65 + 0.15 * Math.cos(loopPhase));
  const rad2 = ctx.createRadialGradient(grad2X, grad2Y, 10, grad2X, grad2Y, Math.max(width, height) * 0.65);
  rad2.addColorStop(0, palette[2] + '88');
  rad2.addColorStop(1, 'transparent');
  ctx.fillStyle = rad2;
  ctx.fillRect(0, 0, width, height);

  // Audio binding: bass_to_shake + Live VJ pulse
  const hasShake = activeSection?.audio_bindings.some((b) => b.module_id === 'bass_to_shake');
  const shakeAmount = (hasShake ? beatImpulse * 6 : 0) + options.vjPulseStrength * 10;
  if (shakeAmount > 0.2) {
    const sx = Math.sin(currentTime * 57) * shakeAmount;
    const sy = Math.cos(currentTime * 43) * shakeAmount;
    ctx.translate(sx, sy);
  }

  // 2. Render active & nearby lines inside Safe Zone
  if (activeSection) {
    const vocalBinding =
      activeSection.audio_bindings.find((b) => b.module_id === 'vocal_to_variable_font')?.strength ?? 0.5;
    const glowBinding = activeSection.audio_bindings.find((b) => b.module_id === 'vocal_to_glow')?.strength ?? 0;

    const visibleLines = activeSection.lines.filter(
      (ln) => currentTime >= ln.start - 0.2 && currentTime <= ln.end + (ln.gap_after_sec > 1.5 ? 0.9 : 0.4)
    );

    const centerX = safeRect.x + safeRect.w / 2;
    const centerY = safeRect.y + safeRect.h / 2;

    visibleLines.forEach((line: LineScript, idx: number) => {
      const baseFontSize = options.aspectRatio === '9:16' ? 30 : 34;
      const lineY = centerY + (idx - (visibleLines.length - 1) / 2) * (baseFontSize * 1.9);

      // Measure total line width for centering
      let totalW = 0;
      const wordWidths: number[] = [];
      for (const w of line.words) {
        const fSize = w.emphasis === 3 ? baseFontSize * 1.25 : baseFontSize;
        ctx.font = `700 ${fSize}px "${w.use_secondary_font ? 'Playfair Display' : 'Be Vietnam Pro'}", sans-serif`;
        const box = measureVietnameseText(
          ctx,
          w.text + ' ',
          fSize,
          script.global_style.vietnamese_metrics.mask_padding_top_ratio,
          script.global_style.vietnamese_metrics.mask_padding_bottom_ratio
        );
        wordWidths.push(box.width);
        totalW += box.width;
      }

      let cursorX = centerX - totalW / 2;

      line.words.forEach((word, wIdx) => {
        const tf = computeWordTransform(
          word,
          currentTime,
          line.end,
          line.gap_after_sec,
          activeSection.easing,
          bpm,
          vocalBinding
        );

        const wWidth = wordWidths[wIdx];
        if (!tf.visible) {
          cursorX += wWidth;
          return;
        }

        const fSize = word.emphasis === 3 ? baseFontSize * 1.25 : baseFontSize;
        const fontFamily = word.use_secondary_font ? 'Playfair Display' : 'Be Vietnam Pro';

        ctx.save();
        ctx.globalAlpha = tf.opacity;
        ctx.translate(cursorX + wWidth / 2 + tf.offsetX, lineY + tf.offsetY);
        ctx.scale(tf.scale, tf.scale);

        if (tf.blurPx > 0.1) {
          ctx.filter = `blur(${tf.blurPx.toFixed(1)}px)`;
        }

        ctx.font = `${tf.fontWeight} ${fSize}px "${fontFamily}", sans-serif`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';

        // Halation / vocal_to_glow
        if (glowBinding > 0 || script.global_style.post_processing.halation > 0) {
          ctx.shadowColor = word.emphasis === 3 ? palette[1] : palette[2];
          ctx.shadowBlur = 10 + word.rms_energy * glowBinding * 22;
        }

        // Inactive text
        ctx.fillStyle = 'rgba(255,255,255,0.42)';
        ctx.fillText(word.text, 0, 0);

        // Karaoke fill overlay with Vietnamese-safe vertical clip padding
        if (tf.karaokeFill > 0) {
          const box = measureVietnameseText(
            ctx,
            word.text,
            fSize,
            script.global_style.vietnamese_metrics.mask_padding_top_ratio,
            script.global_style.vietnamese_metrics.mask_padding_bottom_ratio
          );
          ctx.save();
          ctx.beginPath();
          ctx.rect(
            -box.width / 2 - 4,
            -box.height / 2 - box.padTop,
            (box.width + 8) * tf.karaokeFill,
            box.height + box.padTop + box.padBottom
          );
          ctx.clip();
          ctx.fillStyle = word.emphasis === 3 ? palette[2] : '#FFFFFF';
          ctx.fillText(word.text, 0, 0);
          ctx.restore();
        }

        ctx.restore();
        cursorX += wWidth;
      });
    });
  }

  // 3. Safe Zone Guide Overlay (editor only)
  if (options.showSafeZone) {
    ctx.save();
    ctx.strokeStyle = 'rgba(0, 240, 255, 0.35)';
    ctx.setLineDash([6, 4]);
    ctx.lineWidth = 1.5;
    ctx.strokeRect(safeRect.x, safeRect.y, safeRect.w, safeRect.h);
    ctx.restore();
  }

  ctx.restore();
}
