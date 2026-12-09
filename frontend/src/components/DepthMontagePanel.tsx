import React, { useEffect, useState } from 'react';

type PresetId = 'hiphop' | 'ballad' | 'vlog' | 'scenery';

interface PresetOption {
  id: PresetId;
  label: string;
  description: string;
}

interface ProjectOption {
  project_id: string;
  videos: string[];
}

const FALLBACK_PRESETS: PresetOption[] = [
  {
    id: 'hiphop',
    label: 'Hip-Hop / Rap / Hype',
    description: 'Cắt nhanh theo beat (0.7-1.35s), chữ khối Anton lớn + Hollow Poster sau người.',
  },
  {
    id: 'ballad',
    label: 'Ballad / Chill / Lofi',
    description: 'Cắt chậm mượt (2.2-4.0s), font mềm mại, trôi nhẹ tinh tế.',
  },
  {
    id: 'vlog',
    label: 'Vlog / Podcast / Review',
    description: 'Giữ mạch video người nói liên tục, tách nền chèn từ khóa lớn sau lưng + phụ đề sạch.',
  },
  {
    id: 'scenery',
    label: 'Cinematic / Xe / Phong cảnh',
    description: 'Cắt cảnh đẹp chuyển động mượt (1.4-2.6s), không cần người, chữ hiện đại.',
  },
];

export const DepthMontagePanel: React.FC = () => {
  const [presets, setPresets] = useState<PresetOption[]>(FALLBACK_PRESETS);
  const [projects, setProjects] = useState<ProjectOption[]>([{ project_id: 'supercar_mtp', videos: [] }]);
  const [projectId, setProjectId] = useState<string>('supercar_mtp');
  const [preset, setPreset] = useState<PresetId>('hiphop');
  const [sourcesText, setSourcesText] = useState<string>('ytsearch1:Son Tung MTP Supercar Official\nytsearch1:Son Tung MTP Come My Way Official');
  const [startSec, setStartSec] = useState<number>(49.7);
  const [durationSec, setDurationSec] = useState<number>(15);
  const [outputName, setOutputName] = useState<string>('output_studio_60fps.mp4');
  const [colorGrade, setColorGrade] = useState<string>('dark_moody');
  const [beatFlash, setBeatFlash] = useState<boolean>(true);
  const [bassZoom, setBassZoom] = useState<boolean>(true);
  const [speedRamp, setSpeedRamp] = useState<boolean>(true);
  const [isRendering, setIsRendering] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<string>('');
  const [previewUrl, setPreviewUrl] = useState<string>('');

  useEffect(() => {
    fetch('/api/presets')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.presets?.length) setPresets(data.presets);
      })
      .catch(() => {});

    fetch('/api/projects')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.projects?.length) {
          setProjects(data.projects);
          setProjectId(data.projects[0].project_id);
        }
      })
      .catch(() => {});
  }, []);

  const selectedPreset = presets.find((p) => p.id === preset) ?? presets[0];

  const handleRender = async () => {
    const sources = sourcesText
      .split(/\r?\n/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (sources.length === 0) {
      setStatusMsg('Vui lòng nhập ít nhất 1 link YouTube/TikTok, từ khóa ytsearch, hoặc đường dẫn thư mục video.');
      return;
    }

    setIsRendering(true);
    setStatusMsg('Đang tải video, lọc mặt BlazeFace, tách nền MediaPipe & render 60fps...');
    setPreviewUrl('');

    try {
      const res = await fetch(`/api/projects/${encodeURIComponent(projectId)}/render-depth-montage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sources,
          preset,
          start_sec: Number(startSec) || 0,
          duration_sec: Number(durationSec) || 15,
          color_grade: colorGrade,
          beat_flash: beatFlash,
          bass_zoom: bassZoom,
          speed_ramp: speedRamp,
          output_name: outputName.trim() || 'output_studio_60fps.mp4',
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.detail || `HTTP ${res.status}`);
      }
      setStatusMsg(`Render thành công (${data.preset} / ${data.mode}): ${data.output_path}`);
      if (data.video_url) {
        setPreviewUrl(`${data.video_url}?t=${Date.now()}`);
      }
    } catch (err) {
      setStatusMsg(`Lỗi: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setIsRendering(false);
    }
  };

  return (
    <section
      style={{
        background: '#18181b',
        border: '1px solid #27272a',
        borderRadius: 12,
        padding: 16,
        display: 'flex',
        flexDirection: 'column',
        gap: 12,
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 15, color: '#fff' }}>AI Auto-Cut &amp; Depth Text Studio (4-Layer)</h2>
          <span style={{ fontSize: 12, color: '#a1a1aa' }}>
            Tự tải video đa nguồn • Bám mặt 9:16 • Tách người &amp; chữ theo thể loại
          </span>
        </div>
        <button
          onClick={handleRender}
          disabled={isRendering}
          style={{
            padding: '8px 16px',
            borderRadius: 8,
            background: isRendering ? '#3f3f46' : '#00F0FF',
            color: '#09090b',
            border: 'none',
            fontWeight: 700,
            cursor: isRendering ? 'not-allowed' : 'pointer',
          }}
        >
          {isRendering ? 'Đang Render 60fps...' : 'Render Video 60fps'}
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 10 }}>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12, color: '#d4d4d8' }}>
          Project
          <select
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            style={{ padding: '7px 10px', borderRadius: 6, background: '#09090b', color: '#fff', border: '1px solid #3f3f46' }}
          >
            {projects.map((p) => (
              <option key={p.project_id} value={p.project_id}>
                {p.project_id}
              </option>
            ))}
          </select>
        </label>

        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12, color: '#d4d4d8' }}>
          Thể loại (Preset)
          <select
            value={preset}
            onChange={(e) => setPreset(e.target.value as PresetId)}
            style={{ padding: '7px 10px', borderRadius: 6, background: '#09090b', color: '#fff', border: '1px solid #3f3f46' }}
          >
            {presets.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>
        </label>

        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12, color: '#d4d4d8' }}>
          Bắt đầu (giây)
          <input
            type="number"
            step="0.1"
            min="0"
            value={startSec}
            onChange={(e) => setStartSec(parseFloat(e.target.value))}
            style={{ padding: '7px 10px', borderRadius: 6, background: '#09090b', color: '#fff', border: '1px solid #3f3f46' }}
          />
        </label>

        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12, color: '#d4d4d8' }}>
          Thời lượng (giây)
          <input
            type="number"
            step="1"
            min="1"
            value={durationSec}
            onChange={(e) => setDurationSec(parseFloat(e.target.value))}
            style={{ padding: '7px 10px', borderRadius: 6, background: '#09090b', color: '#fff', border: '1px solid #3f3f46' }}
          />
        </label>

        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12, color: '#d4d4d8' }}>
          Tên file xuất
          <input
            type="text"
            value={outputName}
            onChange={(e) => setOutputName(e.target.value)}
            style={{ padding: '7px 10px', borderRadius: 6, background: '#09090b', color: '#fff', border: '1px solid #3f3f46' }}
          />
        </label>
      </div>

      {selectedPreset && (
        <div style={{ fontSize: 12, color: '#a1a1aa', background: '#09090b', padding: '6px 10px', borderRadius: 6 }}>
          <strong style={{ color: '#e4e4e7' }}>{selectedPreset.label}:</strong> {selectedPreset.description}
        </div>
      )}

      <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap', alignItems: 'center', fontSize: 12, color: '#d4d4d8' }}>
        <label style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          Tông màu:
          <select
            value={colorGrade}
            onChange={(e) => setColorGrade(e.target.value)}
            style={{ padding: '4px 8px', borderRadius: 6, background: '#09090b', color: '#fff', border: '1px solid #3f3f46' }}
          >
            <option value="dark_moody">Dark Moody</option>
            <option value="warm_film">Warm Film</option>
            <option value="teal_orange">Teal &amp; Orange</option>
            <option value="clean_crisp">Clean Crisp</option>
            <option value="none">Gốc (None)</option>
          </select>
        </label>
        <label style={{ display: 'flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
          <input type="checkbox" checked={beatFlash} onChange={(e) => setBeatFlash(e.target.checked)} />
          Beat Flash
        </label>
        <label style={{ display: 'flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
          <input type="checkbox" checked={bassZoom} onChange={(e) => setBassZoom(e.target.checked)} />
          Bass Zoom
        </label>
        <label style={{ display: 'flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
          <input type="checkbox" checked={speedRamp} onChange={(e) => setSpeedRamp(e.target.checked)} />
          Speed Ramp
        </label>
      </div>

      <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12, color: '#d4d4d8' }}>
        Nguồn video (mỗi dòng 1 link YouTube/TikTok, từ khóa ytsearch, hoặc đường dẫn thư mục/file)
        <textarea
          rows={3}
          value={sourcesText}
          onChange={(e) => setSourcesText(e.target.value)}
          style={{
            padding: '8px 10px',
            borderRadius: 6,
            background: '#09090b',
            color: '#fff',
            border: '1px solid #3f3f46',
            fontFamily: 'monospace',
            fontSize: 12,
          }}
        />
      </label>

      {statusMsg && <div style={{ fontSize: 12, color: '#e4e4e7' }}>{statusMsg}</div>}

      {previewUrl && (
        <video
          src={previewUrl}
          controls
          style={{ width: '100%', maxHeight: 420, borderRadius: 8, background: '#000' }}
        />
      )}
    </section>
  );
};
