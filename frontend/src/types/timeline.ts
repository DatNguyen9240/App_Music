export type EasingName = 'Expo.out' | 'Back.out' | 'Cubic.inOut' | 'Sine.out' | 'Spring.bpm';
export type MotionModule = 'pop_punch' | 'fade_drift' | 'karaoke_fill' | 'word_painting';
export type WordPaintingPreset = 'none' | 'gravity_fall' | 'float_drift' | 'shatter_dust' | 'freeze_frost';
export type LayoutModule =
  | 'center_hero'
  | 'apple_music_scroll'
  | 'duet_left_right'
  | 'adlib_ghost'
  | 'bilingual_3tier'
  | 'camera_3d_fly';
export type AspectRatio = '9:16' | '16:9' | '1:1';

export interface WordScript {
  id: string;
  text: string;
  start: number;
  end: number;
  anticipation_ms: number;
  rms_energy: number;
  pitch_hz: number;
  emphasis: 1 | 2 | 3;
  use_secondary_font: boolean;
  motion_module: MotionModule;
  word_painting_preset: WordPaintingPreset;
}

export interface LineScript {
  id: string;
  start: number;
  end: number;
  text: string;
  phonetic_top?: string | null;
  translation_bottom?: string | null;
  speaker: string;
  is_adlib: boolean;
  gap_after_sec: number;
  words: WordScript[];
}

export interface SectionScript {
  id: string;
  type: 'Intro' | 'Verse' | 'Chorus' | 'Drop' | 'Bridge' | 'Outro';
  start: number;
  end: number;
  mood: string;
  intensity: number;
  easing: EasingName;
  layout_module: LayoutModule;
  audio_bindings: Array<{
    module_id: 'bass_to_shake' | 'vocal_to_glow' | 'vocal_to_variable_font';
    strength: number;
  }>;
  lines: LineScript[];
}

export interface TimelineScript {
  meta: {
    project_id: string;
    title: string;
    artist: string;
    duration_sec: number;
    bpm: number;
    language: string;
    is_duet: boolean;
    is_bilingual: boolean;
    auto_hook?: { start: number; end: number; reason: string } | null;
  };
  global_style: {
    style_pack_id: string;
    background: {
      module_id: 'fluid_mesh_gradient' | 'particle_system' | 'ai_depth_mask';
      params: Record<string, unknown>;
    };
    post_processing: {
      motion_blur: number;
      film_grain: number;
      halation: number;
      chromatic_aberration: number;
      vhs_glitch: number;
    };
    vietnamese_metrics: {
      mask_padding_top_ratio: number;
      mask_padding_bottom_ratio: number;
    };
  };
  audio_timeline: {
    beat_markers: number[];
  };
  sections: SectionScript[];
  export_config: {
    aspect_ratios: AspectRatio[];
    fps: 30 | 60;
    resolution: '1080p' | '4K';
    safe_zone_margin_pct: { top: number; bottom: number; left: number; right: number };
    seamless_loop: boolean;
  };
}
