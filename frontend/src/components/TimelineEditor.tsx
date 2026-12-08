import React from 'react';
import { useStudioStore } from '../store/useStudioStore';
import { MotionModule } from '../types/timeline';

const MOTIONS: MotionModule[] = ['pop_punch', 'fade_drift', 'karaoke_fill', 'word_painting'];

export const TimelineEditor: React.FC = () => {
  const {
    script,
    currentTime,
    selectedWordId,
    snapToBeat,
    setCurrentTime,
    selectWord,
    cycleWordEmphasis,
    setWordMotion,
    snapTimeToNearestBeat,
  } = useStudioStore();

  if (!script) return null;

  const duration = Math.max(1, script.meta.duration_sec);

  const selectedWord = script.sections
    .flatMap((s) => s.lines)
    .flatMap((l) => l.words)
    .find((w) => w.id === selectedWordId);

  return (
    <div style={{ background: '#18181b', borderRadius: 12, padding: 16, border: '1px solid #27272a' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
        <strong style={{ fontSize: 14 }}>Timeline & Beat Markers (AI 90% – Người chỉnh 10%)</strong>
        <span style={{ fontSize: 12, color: snapToBeat ? '#22d3ee' : '#71717a' }}>
          Snap to Beat: {snapToBeat ? 'BẬT' : 'TẮT'}
        </span>
      </div>

      {/* Scrubbing Bar + Beat Markers */}
      <div
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
          setCurrentTime(snapTimeToNearestBeat(ratio * duration));
        }}
        style={{
          position: 'relative',
          height: 36,
          background: '#09090b',
          borderRadius: 8,
          cursor: 'pointer',
          overflow: 'hidden',
          border: '1px solid #27272a',
          marginBottom: 14,
        }}
      >
        {script.audio_timeline.beat_markers.map((beat, idx) => (
          <div
            key={idx}
            style={{
              position: 'absolute',
              left: `${(beat / duration) * 100}%`,
              top: 0,
              bottom: 0,
              width: 1,
              background: 'rgba(255,255,255,0.16)',
            }}
          />
        ))}
        <div
          style={{
            position: 'absolute',
            left: `${(currentTime / duration) * 100}%`,
            top: 0,
            bottom: 0,
            width: 2,
            background: '#00F0FF',
          }}
        />
      </div>

      {/* Interactive Word Chips */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 170, overflowY: 'auto' }}>
        {script.sections.map((sec) => (
          <div key={sec.id}>
            <div style={{ fontSize: 11, color: '#a1a1aa', marginBottom: 4 }}>
              [{sec.type}] {sec.layout_module} • {sec.easing}
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {sec.lines.flatMap((ln) => ln.words).map((w) => {
                const isActive = currentTime >= w.start && currentTime <= w.end;
                const isSelected = selectedWordId === w.id;
                return (
                  <button
                    key={w.id}
                    onClick={() => {
                      selectWord(w.id);
                      setCurrentTime(w.start);
                    }}
                    onDoubleClick={() => cycleWordEmphasis(w.id)}
                    title="Click để chọn / Double-click để đổi mức nhấn (1/2/3)"
                    style={{
                      padding: '4px 8px',
                      borderRadius: 6,
                      fontSize: 12,
                      cursor: 'pointer',
                      border: isSelected ? '1px solid #00F0FF' : '1px solid #3f3f46',
                      background: isActive ? '#FF2A85' : w.emphasis === 3 ? '#27272a' : '#121215',
                      color: w.emphasis === 3 ? '#00F0FF' : '#f4f4f5',
                      fontWeight: w.emphasis === 3 ? 700 : 400,
                    }}
                  >
                    {w.text} <span style={{ opacity: 0.6, fontSize: 10 }}>E{w.emphasis}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {/* Quick Override Bar for Selected Word */}
      {selectedWord && (
        <div
          style={{
            marginTop: 12,
            paddingTop: 10,
            borderTop: '1px solid #27272a',
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            flexWrap: 'wrap',
            fontSize: 12,
          }}
        >
          <span>
            Đang chọn: <strong>{selectedWord.text}</strong> (Emphasis: {selectedWord.emphasis})
          </span>
          <button
            onClick={() => cycleWordEmphasis(selectedWord.id)}
            style={{ padding: '4px 10px', borderRadius: 6, background: '#27272a', color: '#fff', border: 'none', cursor: 'pointer' }}
          >
            Đổi Emphasis (1/2/3)
          </button>
          <select
            value={selectedWord.motion_module}
            onChange={(e) => setWordMotion(selectedWord.id, e.target.value as MotionModule)}
            style={{ padding: '4px 8px', borderRadius: 6, background: '#09090b', color: '#fff', border: '1px solid #3f3f46' }}
          >
            {MOTIONS.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>
      )}
    </div>
  );
};
