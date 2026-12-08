# AI Kinetic Typography & Artistic Lyric Video Studio

Hệ thống tự động phân tích nhạc, đạo diễn kịch bản chuyển động chữ nghệ thuật (`timeline_script.json`) theo luật khóa phong cách (Style-Lock) và render video 60fps.

## Kiến trúc 3 lớp
1. **Audio & Semantic Analyzer (`backend/app/analyzer/`):** Trích xuất `BPM`, `beat_markers`, `RMS Energy`, và hỗ trợ đồng bộ lời từ `.srt` / transcript.
2. **AI Director Engine (`backend/app/director/`):** Đọc `registry/manifest.json` + dữ liệu phân tích -> sinh `timeline_script.json` qua bộ kiểm duyệt `style_lock_guard.py` (1 Style Pack toàn bài, $\le 15\%$ từ `emphasis: 3`).
3. **Render & Interactive Engine (`frontend/` + `backend/app/exporter/`):**
   - **Web Studio 60fps:** React + TypeScript + Vite (`MathRules.ts`, `TextMeasurer.ts`, `SafeZoneManager.ts`).
   - **Batch / CLI Export:** Xuất `.ass` và render MP4 `1080x1920 @ 60fps` bằng FFmpeg (`render_kinetic_clip.py`).

## Chạy nhanh trên Windows
### 1. Backend
```powershell
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

### 3. Render CLI từ file `.srt` + audio + background
```powershell
python backend/process_srt_to_full_video.py --srt projects/supercar_mtp/official_en.srt --top-zone
python backend/render_kinetic_clip.py --start 0 --duration 172.52 --output output_full_bg_60fps.mp4 --bg projects/supercar_mtp/bg_supercar_9x16.jpg
```

## Kiểm thử
```powershell
python -m unittest discover -s backend/tests -v
```
