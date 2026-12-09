import React, { useEffect } from 'react';
import { DepthMontagePanel } from './components/DepthMontagePanel';
import { TimelineEditor } from './components/TimelineEditor';
import { ViewportCanvas } from './components/ViewportCanvas';
import { useStudioStore } from './store/useStudioStore';
import { AspectRatio, TimelineScript } from './types/timeline';

const FALLBACK_DEMO_SCRIPT: TimelineScript = {
  meta: {
    project_id: 'demo_vi',
    title: 'Đêm Phố Bay (Demo)',
    artist: 'AI Studio',
    duration_sec: 16,
    bpm: 120,
    language: 'vi',
    is_duet: false,
    is_bilingual: false,
  },
  global_style: {
    style_pack_id: 'neon_kinetic_rap',
    background: {
      module_id: 'fluid_mesh_gradient',
      params: { palette: ['#0B0D17', '#FF2A85', '#00F0FF', '#FFFFFF'] },
    },
    post_processing: {
      motion_blur: 0.35,
      film_grain: 0.22,
      halation: 0.32,
      chromatic_aberration: 0.15,
      vhs_glitch: 0,
    },
    vietnamese_metrics: { mask_padding_top_ratio: 0.25, mask_padding_bottom_ratio: 0.2 },
  },
  audio_timeline: {
    beat_markers: Array.from({ length: 32 }, (_, i) => i * 0.5),
  },
  sections: [
    {
      id: 'sec_1',
      type: 'Verse',
      start: 0.5,
      end: 6.0,
      mood: 'chill',
      intensity: 0.55,
      easing: 'Spring.bpm',
      layout_module: 'apple_music_scroll',
      audio_bindings: [{ module_id: 'vocal_to_variable_font', strength: 0.5 }],
      lines: [
        {
          id: 'line_1',
          start: 0.6,
          end: 3.2,
          text: 'Ánh đèn đường trôi nhẹ qua vai',
          speaker: 'A',
          is_adlib: false,
          gap_after_sec: 1.8,
          words: [
            { id: 'w1', text: 'Ánh', start: 0.6, end: 0.9, anticipation_ms: 70, rms_energy: 0.45, pitch_hz: 0, emphasis: 1, use_secondary_font: false, motion_module: 'karaoke_fill', word_painting_preset: 'none' },
            { id: 'w2', text: 'đèn', start: 0.9, end: 1.2, anticipation_ms: 70, rms_energy: 0.5, pitch_hz: 0, emphasis: 1, use_secondary_font: false, motion_module: 'karaoke_fill', word_painting_preset: 'none' },
            { id: 'w3', text: 'đường', start: 1.2, end: 1.55, anticipation_ms: 70, rms_energy: 0.55, pitch_hz: 0, emphasis: 1, use_secondary_font: false, motion_module: 'karaoke_fill', word_painting_preset: 'none' },
            { id: 'w4', text: 'trôi', start: 1.55, end: 2.45, anticipation_ms: 70, rms_energy: 0.72, pitch_hz: 0, emphasis: 3, use_secondary_font: true, motion_module: 'word_painting', word_painting_preset: 'float_drift' },
            { id: 'w5', text: 'nhẹ', start: 2.45, end: 2.75, anticipation_ms: 70, rms_energy: 0.4, pitch_hz: 0, emphasis: 1, use_secondary_font: false, motion_module: 'karaoke_fill', word_painting_preset: 'none' },
            { id: 'w6', text: 'qua', start: 2.75, end: 2.95, anticipation_ms: 70, rms_energy: 0.4, pitch_hz: 0, emphasis: 1, use_secondary_font: false, motion_module: 'karaoke_fill', word_painting_preset: 'none' },
            { id: 'w7', text: 'vai', start: 2.95, end: 3.2, anticipation_ms: 70, rms_energy: 0.5, pitch_hz: 0, emphasis: 2, use_secondary_font: false, motion_module: 'karaoke_fill', word_painting_preset: 'none' },
          ],
        },
      ],
    },
    {
      id: 'sec_2',
      type: 'Chorus',
      start: 6.0,
      end: 15.0,
      mood: 'energetic',
      intensity: 0.9,
      easing: 'Expo.out',
      layout_module: 'apple_music_scroll',
      audio_bindings: [
        { module_id: 'vocal_to_variable_font', strength: 0.8 },
        { module_id: 'bass_to_shake', strength: 0.65 },
        { module_id: 'vocal_to_glow', strength: 0.75 },
      ],
      lines: [
        {
          id: 'line_2',
          start: 6.0,
          end: 9.2,
          text: 'Giấc mộng vỡ tan giữa màn đêm',
          speaker: 'A',
          is_adlib: false,
          gap_after_sec: 0.4,
          words: [
            { id: 'w8', text: 'Giấc', start: 6.0, end: 6.35, anticipation_ms: 70, rms_energy: 0.75, pitch_hz: 0, emphasis: 2, use_secondary_font: false, motion_module: 'pop_punch', word_painting_preset: 'none' },
            { id: 'w9', text: 'mộng', start: 6.35, end: 6.7, anticipation_ms: 70, rms_energy: 0.78, pitch_hz: 0, emphasis: 2, use_secondary_font: false, motion_module: 'pop_punch', word_painting_preset: 'none' },
            { id: 'w10', text: 'vỡ', start: 6.7, end: 7.1, anticipation_ms: 70, rms_energy: 0.95, pitch_hz: 0, emphasis: 3, use_secondary_font: true, motion_module: 'word_painting', word_painting_preset: 'shatter_dust' },
            { id: 'w11', text: 'tan', start: 7.1, end: 7.95, anticipation_ms: 70, rms_energy: 0.88, pitch_hz: 0, emphasis: 2, use_secondary_font: false, motion_module: 'pop_punch', word_painting_preset: 'none' },
            { id: 'w12', text: 'giữa', start: 7.95, end: 8.3, anticipation_ms: 70, rms_energy: 0.65, pitch_hz: 0, emphasis: 1, use_secondary_font: false, motion_module: 'pop_punch', word_painting_preset: 'none' },
            { id: 'w13', text: 'màn', start: 8.3, end: 8.7, anticipation_ms: 70, rms_energy: 0.7, pitch_hz: 0, emphasis: 1, use_secondary_font: false, motion_module: 'pop_punch', word_painting_preset: 'none' },
            { id: 'w14', text: 'đêm', start: 8.7, end: 9.2, anticipation_ms: 70, rms_energy: 0.82, pitch_hz: 0, emphasis: 2, use_secondary_font: false, motion_module: 'pop_punch', word_painting_preset: 'none' },
          ],
        },
      ],
    },
  ],
  export_config: {
    aspect_ratios: ['9:16', '16:9', '1:1'],
    fps: 60,
    resolution: '1080p',
    safe_zone_margin_pct: { top: 12, bottom: 20, left: 8, right: 15 },
    seamless_loop: true,
  },
};

export function App() {
  const { isPlaying, aspectRatio, setScript, setIsPlaying, setAspectRatio, toggleSafeZone, toggleSnapToBeat, triggerVjPulse } =
    useStudioStore();

  useEffect(() => {
    fetch('/api/projects/demo', { method: 'POST' })
      .then((res) => (res.ok ? res.json() : Promise.reject()))
      .then((data: TimelineScript) => setScript(data))
      .catch(() => setScript(FALLBACK_DEMO_SCRIPT));
  }, [setScript]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.code === 'Space') {
        e.preventDefault();
        setIsPlaying(!useStudioStore.getState().isPlaying);
      } else if (e.key.toLowerCase() === 'j') {
        triggerVjPulse();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [setIsPlaying, triggerVjPulse]);

  return (
    <div style={{ maxWidth: 1120, margin: '0 auto', padding: 20, display: 'flex', flexDirection: 'column', gap: 16 }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 18 }}>AI Kinetic Typography & Lyric Video Studio</h1>
          <span style={{ fontSize: 12, color: '#a1a1aa' }}>MVP 60fps Engine • Phím Space: Play/Pause • Phím J: Live VJ Bass Pulse</span>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <button
            onClick={() => setIsPlaying(!isPlaying)}
            style={{ padding: '6px 14px', borderRadius: 8, background: '#FF2A85', color: '#fff', border: 'none', fontWeight: 600, cursor: 'pointer' }}
          >
            {isPlaying ? 'Pause' : 'Play'}
          </button>
          {(['9:16', '16:9', '1:1'] as AspectRatio[]).map((r) => (
            <button
              key={r}
              onClick={() => setAspectRatio(r)}
              style={{
                padding: '6px 10px',
                borderRadius: 8,
                background: aspectRatio === r ? '#00F0FF' : '#27272a',
                color: aspectRatio === r ? '#09090b' : '#fff',
                border: 'none',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              {r}
            </button>
          ))}
          <button onClick={toggleSafeZone} style={{ padding: '6px 10px', borderRadius: 8, background: '#27272a', color: '#fff', border: 'none', cursor: 'pointer' }}>
            Safe Zone
          </button>
          <button onClick={toggleSnapToBeat} style={{ padding: '6px 10px', borderRadius: 8, background: '#27272a', color: '#fff', border: 'none', cursor: 'pointer' }}>
            Snap Beat
          </button>
        </div>
      </header>

      <ViewportCanvas />
      <TimelineEditor />
      <DepthMontagePanel />
    </div>
  );
}

export default App;
