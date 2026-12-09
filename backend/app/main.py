from dataclasses import asdict
import json
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.director.director_agent import direct_timeline, load_manifest
from app.director.style_lock_guard import StyleLockViolation, enforce_style_lock
from app.exporter.ass_exporter import export_split_ass, export_to_ass
from app.schemas.analysis import AnalysisResult, AnalyzedLine, AnalyzedSection, AnalyzedWord, AutoHook
from app.schemas.timeline_script import TimelineScript
from app.video.auto_cutter import build_random_montage, download_source_videos
from app.video.depth_compositor import DepthMaskConfig, composite_4layer_depth_video
from app.video.presets import VIDEO_PRESETS, PresetId, get_preset

app = FastAPI(title="AI Kinetic Typography Studio API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _create_vietnamese_demo_analysis(project_id: str = "demo_vi") -> AnalysisResult:
    """Creates a realistic Vietnamese song analysis sample for immediate MVP preview."""
    beat_markers = [round(i * 0.5, 3) for i in range(40)]  # 120 BPM
    return AnalysisResult(
        project_id=project_id,
        title="Đêm Phố Bay (Demo)",
        artist="AI Studio",
        duration_sec=16.0,
        bpm=120.0,
        beat_markers=beat_markers,
        is_duet=False,
        auto_hook=AutoHook(start=6.0, end=14.0, reason="Điệp khúc cao trào năng lượng cao nhất"),
        sections=[
            AnalyzedSection(id="sec_1", type="Verse", start=0.5, end=6.0, mood="chill", energy=0.55),
            AnalyzedSection(id="sec_2", type="Chorus", start=6.0, end=15.0, mood="energetic", energy=0.92),
        ],
        lines=[
            AnalyzedLine(
                id="line_1",
                text="Ánh đèn đường trôi nhẹ qua vai",
                start=0.6,
                end=3.2,
                gap_after_sec=1.8,
                words=[
                    AnalyzedWord(id="w1", text="Ánh", start=0.6, end=0.9, rms_energy=0.45, emphasis=1),
                    AnalyzedWord(id="w2", text="đèn", start=0.9, end=1.2, rms_energy=0.5, emphasis=1),
                    AnalyzedWord(id="w3", text="đường", start=1.2, end=1.55, rms_energy=0.55, emphasis=1),
                    AnalyzedWord(id="w4", text="trôi", start=1.55, end=2.45, rms_energy=0.72, emphasis=3),
                    AnalyzedWord(id="w5", text="nhẹ", start=2.45, end=2.75, rms_energy=0.4, emphasis=1),
                    AnalyzedWord(id="w6", text="qua", start=2.75, end=2.95, rms_energy=0.4, emphasis=1),
                    AnalyzedWord(id="w7", text="vai", start=2.95, end=3.2, rms_energy=0.5, emphasis=2),
                ],
            ),
            AnalyzedLine(
                id="line_2",
                text="Giấc mộng vỡ tan giữa màn đêm",
                start=6.0,
                end=9.2,
                gap_after_sec=0.4,
                words=[
                    AnalyzedWord(id="w8", text="Giấc", start=6.0, end=6.35, rms_energy=0.75, emphasis=2),
                    AnalyzedWord(id="w9", text="mộng", start=6.35, end=6.7, rms_energy=0.78, emphasis=2),
                    AnalyzedWord(id="w10", text="vỡ", start=6.7, end=7.1, rms_energy=0.95, emphasis=3),
                    AnalyzedWord(id="w11", text="tan", start=7.1, end=7.95, rms_energy=0.88, emphasis=2),
                    AnalyzedWord(id="w12", text="giữa", start=7.95, end=8.3, rms_energy=0.65, emphasis=1),
                    AnalyzedWord(id="w13", text="màn", start=8.3, end=8.7, rms_energy=0.7, emphasis=1),
                    AnalyzedWord(id="w14", text="đêm", start=8.7, end=9.2, rms_energy=0.82, emphasis=2),
                ],
            ),
            AnalyzedLine(
                id="line_3",
                text="Chạm vào từng nhịp đập rực rỡ",
                start=9.6,
                end=13.4,
                gap_after_sec=1.6,
                words=[
                    AnalyzedWord(id="w15", text="Chạm", start=9.6, end=10.0, rms_energy=0.82, emphasis=2),
                    AnalyzedWord(id="w16", text="vào", start=10.0, end=10.25, rms_energy=0.65, emphasis=1),
                    AnalyzedWord(id="w17", text="từng", start=10.25, end=10.55, rms_energy=0.7, emphasis=1),
                    AnalyzedWord(id="w18", text="nhịp", start=10.55, end=10.95, rms_energy=0.85, emphasis=2),
                    AnalyzedWord(id="w19", text="đập", start=10.95, end=11.35, rms_energy=0.9, emphasis=2),
                    AnalyzedWord(id="w20", text="rực", start=11.35, end=12.1, rms_energy=0.92, emphasis=2),
                    AnalyzedWord(id="w21", text="rỡ", start=12.1, end=13.4, rms_energy=0.98, emphasis=3),
                ],
            ),
        ],
    )


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/manifest")
def get_manifest() -> Dict[str, Any]:
    return load_manifest(settings.registry_path).model_dump()


@app.post("/projects/demo")
def create_demo_project() -> Dict[str, Any]:
    manifest = load_manifest(settings.registry_path)
    analysis = _create_vietnamese_demo_analysis("demo_vi")
    script = direct_timeline(analysis, manifest)

    proj_dir = settings.projects_dir / "demo_vi"
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "analysis.json").write_text(analysis.model_dump_json(indent=2), encoding="utf-8")
    (proj_dir / "timeline_script.json").write_text(script.model_dump_json(indent=2), encoding="utf-8")
    return script.model_dump()


@app.get("/projects/{project_id}/timeline")
def get_timeline(project_id: str) -> Dict[str, Any]:
    path = settings.projects_dir / project_id / "timeline_script.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="timeline_script.json not found")
    return json.loads(path.read_text(encoding="utf-8"))


@app.put("/projects/{project_id}/timeline")
def update_timeline(project_id: str, script: TimelineScript) -> Dict[str, Any]:
    manifest = load_manifest(settings.registry_path)
    try:
        validated = enforce_style_lock(script, manifest)
    except StyleLockViolation as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    proj_dir = settings.projects_dir / project_id
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "timeline_script.json").write_text(validated.model_dump_json(indent=2), encoding="utf-8")
    return validated.model_dump()


@app.post("/projects/{project_id}/export/ass")
def export_ass(project_id: str) -> Dict[str, str]:
    path = settings.projects_dir / project_id / "timeline_script.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="timeline_script.json not found")
    script = TimelineScript.model_validate_json(path.read_text(encoding="utf-8"))
    ass_path = export_to_ass(script, settings.projects_dir / project_id / "output.ass")
    return {"ass_path": str(ass_path)}


@app.get("/presets")
def list_presets() -> Dict[str, Any]:
    return {"presets": [asdict(p) for p in VIDEO_PRESETS.values()]}


@app.get("/projects")
def list_projects() -> Dict[str, Any]:
    items = []
    if settings.projects_dir.exists():
        for child in sorted(settings.projects_dir.iterdir()):
            if child.is_dir() and (child / "timeline_script.json").exists():
                videos = sorted(p.name for p in child.glob("*.mp4"))
                items.append({"project_id": child.name, "videos": videos})
    return {"projects": items}


@app.get("/projects/{project_id}/video/{filename}")
def get_project_video(project_id: str, filename: str) -> FileResponse:
    safe_name = Path(filename).name
    video_path = settings.projects_dir / project_id / safe_name
    if not video_path.exists() or video_path.suffix.lower() != ".mp4":
        raise HTTPException(status_code=404, detail="Video not found")
    return FileResponse(path=str(video_path), media_type="video/mp4", filename=safe_name)


class DepthMontageRequest(BaseModel):
    sources: list[str] = Field(..., min_length=1, description="Video URLs, ytsearch queries, or local paths")
    preset: PresetId = "hiphop"
    duration_sec: float = Field(default=20.0, gt=0.5)
    start_sec: float = Field(default=0.0, ge=0.0)
    min_clip_sec: Optional[float] = Field(default=None, gt=0.3)
    max_clip_sec: Optional[float] = Field(default=None, gt=0.5)
    feather_px: Optional[int] = Field(default=None, ge=0, le=20)
    depth_mask: Optional[bool] = None
    color_grade: Optional[str] = None
    beat_flash: Optional[bool] = None
    bass_zoom: Optional[bool] = None
    speed_ramp: Optional[bool] = None
    output_name: str = "output_depth_montage_60fps.mp4"


@app.post("/projects/{project_id}/render-depth-montage")
def render_depth_montage(project_id: str, req: DepthMontageRequest) -> Dict[str, str]:
    proj_dir = settings.projects_dir / project_id
    script_path = proj_dir / "timeline_script.json"
    if not script_path.exists():
        raise HTTPException(status_code=404, detail="timeline_script.json not found")

    preset_cfg = get_preset(req.preset)
    min_clip = req.min_clip_sec if req.min_clip_sec is not None else preset_cfg.min_clip_sec
    max_clip = req.max_clip_sec if req.max_clip_sec is not None else preset_cfg.max_clip_sec
    feather = req.feather_px if req.feather_px is not None else preset_cfg.feather_px
    use_depth = req.depth_mask if req.depth_mask is not None else preset_cfg.depth_mask
    c_grade = req.color_grade if req.color_grade is not None else preset_cfg.color_grade
    b_flash = req.beat_flash if req.beat_flash is not None else preset_cfg.beat_flash
    b_zoom = req.bass_zoom if req.bass_zoom is not None else preset_cfg.bass_zoom
    s_ramp = req.speed_ramp if req.speed_ramp is not None else preset_cfg.speed_ramp

    script = TimelineScript.model_validate_json(script_path.read_text(encoding="utf-8"))
    downloaded = download_source_videos(req.sources, proj_dir / "source_videos")
    beat_markers = script.audio_timeline.beat_markers if script.audio_timeline else None
    montage_path = build_random_montage(
        source_videos=downloaded,
        output_path=proj_dir / "montage_bg.mp4",
        target_duration=req.duration_sec,
        beat_markers=beat_markers,
        min_clip_sec=min_clip,
        max_clip_sec=max_clip,
        prefer_person=preset_cfg.prefer_person,
        keep_continuous=preset_cfg.keep_continuous,
        color_grade=c_grade,
        beat_flash=b_flash,
        bass_zoom=b_zoom,
        speed_ramp=s_ramp,
    )

    out_path = proj_dir / req.output_name
    audio_path = proj_dir / "input.m4a"
    fonts_dir = settings.base_dir / "frontend" / "public" / "fonts"

    behind_ass, front_ass = export_split_ass(
        script,
        proj_dir / "behind.ass",
        proj_dir / "front.ass",
        preset=preset_cfg.id,
    )

    if use_depth:
        composite_4layer_depth_video(
            bg_video_path=montage_path,
            output_path=out_path,
            behind_ass_path=behind_ass,
            front_ass_path=front_ass,
            audio_path=audio_path if audio_path.exists() else None,
            fonts_dir=fonts_dir,
            config=DepthMaskConfig(feather_px=feather),
            start_sec=req.start_sec,
            duration_sec=req.duration_sec,
        )
        return {
            "output_path": str(out_path),
            "video_url": f"/api/projects/{project_id}/video/{req.output_name}",
            "montage_path": str(montage_path),
            "preset": preset_cfg.id,
            "mode": "4layer_depth_mask",
        }

    return {
        "output_path": str(montage_path),
        "video_url": f"/api/projects/{project_id}/video/{montage_path.name}",
        "montage_path": str(montage_path),
        "preset": preset_cfg.id,
        "mode": "montage_only",
    }
