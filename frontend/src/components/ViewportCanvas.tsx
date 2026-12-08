import React, { useEffect, useRef } from 'react';
import { renderFrame } from '../engine/EngineCore';
import { useStudioStore } from '../store/useStudioStore';

export const ViewportCanvas: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const { script, currentTime, isPlaying, aspectRatio, showSafeZone, vjPulseStrength, setCurrentTime, decayVjPulse } =
    useStudioStore();

  useEffect(() => {
    let rafId = 0;
    let lastTs = performance.now();

    const loop = (now: number) => {
      const dt = Math.min(0.05, (now - lastTs) / 1000);
      lastTs = now;

      const state = useStudioStore.getState();
      if (state.isPlaying && state.script) {
        let nextTime = state.currentTime + dt;
        if (nextTime >= state.script.meta.duration_sec) {
          nextTime = 0; // Seamless loop playback
        }
        setCurrentTime(nextTime);
      }
      if (state.vjPulseStrength > 0) {
        decayVjPulse(dt);
      }

      const canvas = canvasRef.current;
      if (canvas && state.script) {
        const ctx = canvas.getContext('2d');
        if (ctx) {
          renderFrame(ctx, state.script, state.currentTime, {
            aspectRatio: state.aspectRatio,
            showSafeZone: state.showSafeZone,
            vjPulseStrength: state.vjPulseStrength,
          });
        }
      }

      rafId = requestAnimationFrame(loop);
    };

    rafId = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(rafId);
  }, [setCurrentTime, decayVjPulse]);

  if (!script) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 480, color: '#a1a1aa' }}>
        Đang tải kịch bản timeline_script.json...
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10 }}>
      <canvas
        ref={canvasRef}
        style={{
          maxHeight: '62vh',
          maxWidth: '100%',
          borderRadius: 12,
          border: '1px solid #27272a',
          boxShadow: '0 20px 50px rgba(0,0,0,0.6)',
        }}
      />
      <div style={{ fontSize: 12, color: '#a1a1aa' }}>
        {aspectRatio} • {script.meta.bpm} BPM • {currentTime.toFixed(2)}s / {script.meta.duration_sec.toFixed(2)}s •{' '}
        {isPlaying ? '60fps Playing' : 'Paused'} {showSafeZone ? '• Safe Zone ON' : ''}
      </div>
    </div>
  );
};
