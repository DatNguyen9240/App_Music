import argparse
import shutil
import subprocess
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.config import settings
from app.exporter.ass_exporter import export_split_ass
from app.schemas.timeline_script import TimelineScript
from app.video.auto_cutter import build_random_montage, download_source_videos
from app.video.depth_compositor import DepthMaskConfig, composite_4layer_depth_video
from app.video.presets import get_preset


def render_clip(
    project_id: str,
    start_sec: float,
    duration_sec: float,
    output_name: str,
    fps: int = 60,
    bg_image: str | None = None,
    bg_video: str | None = None,
    sources: list[str] | None = None,
    depth_mask: bool = False,
    preset: str = "hiphop",
    min_clip_sec: float | None = None,
    max_clip_sec: float | None = None,
    feather_px: int | None = None,
    color_grade: str | None = None,
    beat_flash: bool | None = None,
    bass_zoom: bool | None = None,
    speed_ramp: bool | None = None,
) -> Path:
    proj_dir = settings.projects_dir / project_id
    script = TimelineScript.model_validate_json((proj_dir / "timeline_script.json").read_text(encoding="utf-8"))
    bpm = script.meta.bpm or 140.0
    preset_cfg = get_preset(preset)

    eff_min_clip = min_clip_sec if min_clip_sec is not None else preset_cfg.min_clip_sec
    eff_max_clip = max_clip_sec if max_clip_sec is not None else preset_cfg.max_clip_sec
    eff_feather = feather_px if feather_px is not None else preset_cfg.feather_px
    eff_grade = color_grade if color_grade is not None else preset_cfg.color_grade
    eff_flash = beat_flash if beat_flash is not None else preset_cfg.beat_flash
    eff_zoom = bass_zoom if bass_zoom is not None else preset_cfg.bass_zoom
    eff_ramp = speed_ramp if speed_ramp is not None else preset_cfg.speed_ramp

    out_path = proj_dir / output_name
    ass_rel = f"projects/{project_id}/output.ass"
    fonts_rel = "frontend/public/fonts"
    fonts_dir = settings.base_dir / fonts_rel
    audio_path = proj_dir / "input.m4a"
    ffmpeg_exe = shutil.which("ffmpeg") or "ffmpeg"

    resolved_bg_video: Path | None = Path(bg_video) if bg_video else None
    if sources:
        downloaded = download_source_videos(sources, proj_dir / "source_videos")
        beat_markers = script.audio_timeline.beat_markers if script.audio_timeline else None
        resolved_bg_video = build_random_montage(
            source_videos=downloaded,
            output_path=proj_dir / "montage_bg.mp4",
            target_duration=duration_sec,
            beat_markers=beat_markers,
            min_clip_sec=eff_min_clip,
            max_clip_sec=eff_max_clip,
            fps=fps,
            prefer_person=preset_cfg.prefer_person,
            keep_continuous=preset_cfg.keep_continuous,
            color_grade=eff_grade,
            beat_flash=eff_flash,
            bass_zoom=eff_zoom,
            speed_ramp=eff_ramp,
        )

    use_depth = (depth_mask or (script.global_style.background.module_id == "ai_depth_mask")) and preset_cfg.depth_mask
    if resolved_bg_video and resolved_bg_video.exists():
        if use_depth:
            behind_ass, front_ass = export_split_ass(
                script,
                proj_dir / "behind.ass",
                proj_dir / "front.ass",
                preset=preset_cfg.id,
            )
            return composite_4layer_depth_video(
                bg_video_path=resolved_bg_video,
                output_path=out_path,
                behind_ass_path=behind_ass,
                front_ass_path=front_ass,
                audio_path=audio_path if audio_path.exists() else None,
                fonts_dir=fonts_dir,
                config=DepthMaskConfig(feather_px=eff_feather),
                start_sec=start_sec,
                duration_sec=duration_sec,
            )

        # Non-depth video background (e.g. scenery preset) with styled ASS overlay
        behind_ass, front_ass = export_split_ass(
            script,
            proj_dir / "behind.ass",
            proj_dir / "front.ass",
            preset=preset_cfg.id,
        )
        fonts_esc = str(fonts_dir.resolve()).replace("\\", "/").replace(":", "\\:")
        b_esc = str(behind_ass.resolve()).replace("\\", "/").replace(":", "\\:")
        f_esc = str(front_ass.resolve()).replace("\\", "/").replace(":", "\\:")
        vf_parts = [
            "scale=1080:1920:force_original_aspect_ratio=increase",
            "crop=1080:1920",
            f"fps={fps}",
        ]
        if start_sec > 0:
            vf_parts.append(f"setpts=PTS+{start_sec}/TB")
        vf_parts.append(f"ass='{b_esc}':fontsdir='{fonts_esc}'")
        vf_parts.append(f"ass='{f_esc}':fontsdir='{fonts_esc}'")
        if start_sec > 0:
            vf_parts.append("setpts=PTS-STARTPTS")
        cmd = [
            ffmpeg_exe, "-y",
            "-i", str(resolved_bg_video),
        ]
        if audio_path.exists():
            cmd.extend(["-ss", str(start_sec), "-i", str(audio_path)])
        cmd.extend([
            "-t", str(duration_sec),
            "-vf", ",".join(vf_parts),
            "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
        ])
        if audio_path.exists():
            cmd.extend(["-c:a", "aac", "-b:a", "192k", "-shortest"])
        else:
            cmd.append("-an")
        cmd.append(str(out_path))
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg failed ({res.returncode}): {res.stderr[-800:]}")
        return out_path

    if bg_image:
        # Beat-synced subtle zoom + vignette over custom 9:16 background image
        beat_hz = bpm / 60.0
        vf_parts = [
            "scale=1080:1920:force_original_aspect_ratio=increase",
            "crop=1080:1920",
            f"zoompan=z='1.02+0.025*pow(1-mod(time*{beat_hz:.4f},1),3)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps={fps}",
            "vignette=PI/5",
        ]
        if start_sec > 0:
            vf_parts.append(f"setpts=PTS+{start_sec}/TB")
        vf_parts.append(f"ass={ass_rel}:fontsdir={fonts_rel}")
        if start_sec > 0:
            vf_parts.append("setpts=PTS-STARTPTS")
        vf_str = ",".join(vf_parts)

        cmd = [
            ffmpeg_exe, "-y",
            "-loop", "1",
            "-r", str(fps),
            "-t", str(duration_sec),
            "-i", bg_image,
            "-ss", str(start_sec),
            "-i", str(audio_path),
            "-t", str(duration_sec),
            "-vf", vf_str,
            "-c:v", "libx264",
            "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            str(out_path),
        ]
        log_path = proj_dir / f"{output_name}.ffmpeg.log"
        with log_path.open("w", encoding="utf-8") as log_f:
            res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=log_f)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg failed ({res.returncode}): {log_path.read_text(encoding='utf-8')[-800:]}")
        return out_path

    # Render fluid gradient at 270x480 and upscale cleanly to 1080x1920 in FFmpeg
    w, h = 270, 480
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xx /= w
    yy /= h

    vf_parts = ["scale=1080:1920:flags=bicubic"]
    if start_sec > 0:
        vf_parts.append(f"setpts=PTS+{start_sec}/TB")
    vf_parts.append(f"ass={ass_rel}:fontsdir={fonts_rel}")
    if start_sec > 0:
        vf_parts.append("setpts=PTS-STARTPTS")
    vf_str = ",".join(vf_parts)

    cmd = [
        ffmpeg_exe, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{w}x{h}",
        "-pix_fmt", "rgb24",
        "-r", str(fps),
        "-i", "-",
        "-ss", str(start_sec),
        "-i", str(audio_path),
        "-t", str(duration_sec),
        "-vf", vf_str,
        "-c:v", "libx264",
        "-preset", "fast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(out_path),
    ]

    log_path = proj_dir / f"{output_name}.ffmpeg.log"
    with log_path.open("w", encoding="utf-8") as log_f:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log_f)
        assert proc.stdin is not None

        total_frames = int(duration_sec * fps)
        base_rgb = np.array([11.0, 13.0, 23.0], dtype=np.float32)
        pink_rgb = np.array([255.0, 42.0, 133.0], dtype=np.float32)
        cyan_rgb = np.array([0.0, 240.0, 255.0], dtype=np.float32)

        for f in range(total_frames):
            t = start_sec + f / fps
            beat_phase = (t * (bpm / 60.0)) % 1.0
            beat_pulse = (1.0 - beat_phase) ** 3

            # Swirling orb centers + subtle zoom pulse on beat
            zoom = 1.0 - 0.15 * beat_pulse
            cx1 = 0.5 + 0.30 * np.cos(t * 0.9)
            cy1 = 0.38 + 0.22 * np.sin(t * 1.1)
            d1 = ((xx - cx1) ** 2 + ((yy - cy1) * 1.4) ** 2) * zoom
            orb1 = np.exp(-d1 * 5.2) * (0.48 + 0.35 * beat_pulse)

            cx2 = 0.5 - 0.30 * np.sin(t * 0.8)
            cy2 = 0.64 + 0.20 * np.cos(t * 1.0)
            d2 = ((xx - cx2) ** 2 + ((yy - cy2) * 1.4) ** 2) * zoom
            orb2 = np.exp(-d2 * 5.8) * (0.42 + 0.30 * beat_pulse)

            frame = (
                base_rgb[None, None, :]
                + orb1[:, :, None] * pink_rgb[None, None, :]
                + orb2[:, :, None] * cyan_rgb[None, None, :]
            )
            frame_u8 = np.clip(frame, 0, 255).astype(np.uint8)
            proc.stdin.write(frame_u8.tobytes())

        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed ({ret}): {log_path.read_text(encoding='utf-8')[-800:]}")
    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="supercar_mtp")
    parser.add_argument("--start", type=float, default=124.0)
    parser.add_argument("--duration", type=float, default=20.0)
    parser.add_argument("--output", default="output_hook_60fps.mp4")
    parser.add_argument("--bg", default=None)
    parser.add_argument("--bg-video", default=None, help="Path to a background video file")
    parser.add_argument("--sources", nargs="*", default=None, help="URLs, ytsearch queries, or local video paths for random montage")
    parser.add_argument("--depth-mask", action="store_true", help="Enable 4-layer text-behind-person + front-text compositing")
    parser.add_argument("--preset", default="hiphop", choices=["hiphop", "ballad", "vlog", "scenery"], help="Genre preset")
    parser.add_argument("--min-clip", type=float, default=None)
    parser.add_argument("--max-clip", type=float, default=None)
    parser.add_argument("--feather", type=int, default=None)
    parser.add_argument("--color-grade", default=None, choices=["none", "dark_moody", "warm_film", "teal_orange", "clean_crisp"])
    parser.add_argument("--no-flash", action="store_true")
    parser.add_argument("--no-zoom", action="store_true")
    parser.add_argument("--no-ramp", action="store_true")
    args = parser.parse_args()
    out = render_clip(
        args.project,
        args.start,
        args.duration,
        args.output,
        bg_image=args.bg,
        bg_video=args.bg_video,
        sources=args.sources,
        depth_mask=args.depth_mask,
        preset=args.preset,
        min_clip_sec=args.min_clip,
        max_clip_sec=args.max_clip,
        feather_px=args.feather,
        color_grade=args.color_grade,
        beat_flash=False if args.no_flash else None,
        bass_zoom=False if args.no_zoom else None,
        speed_ramp=False if args.no_ramp else None,
    )
    print(f"Rendered kinetic clip: {out}")
