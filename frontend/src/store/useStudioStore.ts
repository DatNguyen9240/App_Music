import { create } from 'zustand';
import { AspectRatio, MotionModule, TimelineScript } from '../types/timeline';

interface StudioState {
  script: TimelineScript | null;
  currentTime: number;
  isPlaying: boolean;
  aspectRatio: AspectRatio;
  showSafeZone: boolean;
  snapToBeat: boolean;
  vjPulseStrength: number;
  selectedWordId: string | null;

  setScript: (script: TimelineScript) => void;
  setCurrentTime: (time: number) => void;
  setIsPlaying: (playing: boolean) => void;
  setAspectRatio: (ratio: AspectRatio) => void;
  toggleSafeZone: () => void;
  toggleSnapToBeat: () => void;
  triggerVjPulse: () => void;
  decayVjPulse: (dt: number) => void;
  selectWord: (wordId: string | null) => void;
  cycleWordEmphasis: (wordId: string) => void;
  setWordMotion: (wordId: string, motion: MotionModule) => void;
  snapTimeToNearestBeat: (time: number) => number;
}

export const useStudioStore = create<StudioState>((set, get) => ({
  script: null,
  currentTime: 0,
  isPlaying: false,
  aspectRatio: '9:16',
  showSafeZone: true,
  snapToBeat: true,
  vjPulseStrength: 0,
  selectedWordId: null,

  setScript: (script) => set({ script, currentTime: 0 }),
  setCurrentTime: (time) => set({ currentTime: Math.max(0, time) }),
  setIsPlaying: (playing) => set({ isPlaying: playing }),
  setAspectRatio: (aspectRatio) => set({ aspectRatio }),
  toggleSafeZone: () => set((s) => ({ showSafeZone: !s.showSafeZone })),
  toggleSnapToBeat: () => set((s) => ({ snapToBeat: !s.snapToBeat })),
  triggerVjPulse: () => set({ vjPulseStrength: 1.0 }),
  decayVjPulse: (dt) =>
    set((s) => ({ vjPulseStrength: Math.max(0, s.vjPulseStrength - dt * 4.5) })),
  selectWord: (selectedWordId) => set({ selectedWordId }),

  cycleWordEmphasis: (wordId) =>
    set((s) => {
      if (!s.script) return s;
      const next: TimelineScript = structuredClone(s.script);
      for (const sec of next.sections) {
        for (const ln of sec.lines) {
          for (const w of ln.words) {
            if (w.id === wordId) {
              w.emphasis = ((w.emphasis % 3) + 1) as 1 | 2 | 3;
              w.use_secondary_font = w.emphasis === 3;
            }
          }
        }
      }
      return { script: next };
    }),

  setWordMotion: (wordId, motion) =>
    set((s) => {
      if (!s.script) return s;
      const next: TimelineScript = structuredClone(s.script);
      for (const sec of next.sections) {
        for (const ln of sec.lines) {
          for (const w of ln.words) {
            if (w.id === wordId) {
              w.motion_module = motion;
            }
          }
        }
      }
      return { script: next };
    }),

  snapTimeToNearestBeat: (time) => {
    const { script, snapToBeat } = get();
    if (!snapToBeat || !script || script.audio_timeline.beat_markers.length === 0) {
      return time;
    }
    let best = time;
    let minDist = 0.12; // 120ms magnet radius
    for (const beat of script.audio_timeline.beat_markers) {
      const dist = Math.abs(beat - time);
      if (dist < minDist) {
        minDist = dist;
        best = beat;
      }
    }
    return best;
  },
}));
