import subprocess
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np

from .auto_cutter import _get_ffmpeg_exe

DEFAULT_SELFIE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/image_segmenter/"
    "selfie_segmenter/float16/latest/selfie_segmenter.tflite"
)
DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "selfie_segmenter.tflite"


@dataclass
class DepthMaskConfig:
    feather_px: int = 2
    temporal_alpha: float = 0.72
    threshold: float = 0.62
    seg_scale: float = 0.65  # Higher-res segmentation for crisp hair/shoulder edges


def _escape_ffmpeg_filter_path(path: Path) -> str:
    """Escapes a filesystem path for FFmpeg filter arguments on Windows/POSIX."""
    s = str(path.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        s = s[0] + "\\:" + s[2:]
    return s.replace("'", "\\'")


def _ensure_model_file(model_path: Path) -> Path:
    if model_path.exists() and model_path.stat().st_size > 10000:
        return model_path
    model_path.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(DEFAULT_SELFIE_MODEL_URL, str(model_path))
    return model_path


def _create_segmenter(model_path: Optional[Path] = None):
    try:
        import mediapipe as mp
    except ImportError as exc:
        raise RuntimeError(
            "mediapipe is required for ai_depth_mask. Install with: pip install mediapipe opencv-python-headless"
        ) from exc

    if hasattr(mp, "tasks"):
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        resolved = _ensure_model_file(model_path or DEFAULT_MODEL_PATH)
        opts = vision.ImageSegmenterOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(resolved)),
            running_mode=vision.RunningMode.VIDEO,
            output_confidence_masks=True,
        )
        return ("tasks", mp, vision.ImageSegmenter.create_from_options(opts))

    if hasattr(mp, "solutions") and hasattr(mp.solutions, "selfie_segmentation"):
        return ("solutions", mp, mp.solutions.selfie_segmentation.SelfieSegmentation(model_selection=1))

    raise RuntimeError("Installed mediapipe does not expose ImageSegmenter or selfie_segmentation.")


def composite_4layer_depth_video(
    bg_video_path: Path,
    output_path: Path,
    behind_ass_path: Optional[Path] = None,
    front_ass_path: Optional[Path] = None,
    audio_path: Optional[Path] = None,
    fonts_dir: Optional[Path] = None,
    config: Optional[DepthMaskConfig] = None,
    start_sec: float = 0.0,
    duration_sec: Optional[float] = None,
) -> Path:
    """
    4-Layer Depth Compositing Pipeline (ai_depth_mask):
      Layer 1: Original background video
      Layer 2: Kinetic typography BEHIND the segmented person (behind_ass_path)
      Layer 3: Segmented person foreground cutout with feathered alpha mask
      Layer 4: Foreground captions/lyrics IN FRONT of the person (front_ass_path)
    """
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError(
            "opencv-python-headless is required for ai_depth_mask. Install with: pip install opencv-python-headless"
        ) from exc

    cfg = config or DepthMaskConfig()
    ffmpeg = _get_ffmpeg_exe()

    cap = cv2.VideoCapture(str(bg_video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open background video: {bg_video_path}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if duration_sec is not None:
        max_frames = min(total_frames, int(round(duration_sec * fps))) if total_frames > 0 else int(round(duration_sec * fps))
    else:
        max_frames = total_frames if total_frames > 0 else 10**9

    seg_w = max(64, int(width * cfg.seg_scale))
    seg_h = max(64, int(height * cfg.seg_scale))

    backend_kind, mp_mod, segmenter = _create_segmenter()

    # Build FFmpeg filter_complex
    fonts_arg = f":fontsdir='{_escape_ffmpeg_filter_path(fonts_dir)}'" if fonts_dir and fonts_dir.exists() else ""

    filter_steps = []
    if behind_ass_path and behind_ass_path.exists():
        b_esc = _escape_ffmpeg_filter_path(behind_ass_path)
        if start_sec > 0:
            filter_steps.append(
                f"[0:v]setpts=PTS+{start_sec:.3f}/TB,ass='{b_esc}'{fonts_arg},setpts=PTS-STARTPTS[bg_behind]"
            )
        else:
            filter_steps.append(f"[0:v]ass='{b_esc}'{fonts_arg}[bg_behind]")
    else:
        filter_steps.append("[0:v]null[bg_behind]")

    filter_steps.append("[0:v][1:v]alphamerge[person_fg]")
    filter_steps.append("[bg_behind][person_fg]overlay=0:0:shortest=1[with_person]")

    if front_ass_path and front_ass_path.exists():
        f_esc = _escape_ffmpeg_filter_path(front_ass_path)
        if start_sec > 0:
            filter_steps.append(
                f"[with_person]setpts=PTS+{start_sec:.3f}/TB,ass='{f_esc}'{fonts_arg},setpts=PTS-STARTPTS[vout]"
            )
        else:
            filter_steps.append(f"[with_person]ass='{f_esc}'{fonts_arg}[vout]")
    else:
        filter_steps.append("[with_person]null[vout]")

    cmd = [
        ffmpeg, "-y",
        "-i", str(bg_video_path),
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{width}x{height}",
        "-pix_fmt", "gray",
        "-r", f"{fps:.3f}",
        "-i", "-",
    ]

    if audio_path and audio_path.exists():
        if start_sec > 0:
            cmd.extend(["-ss", f"{start_sec:.3f}"])
        if duration_sec is not None:
            cmd.extend(["-t", f"{duration_sec:.3f}"])
        cmd.extend(["-i", str(audio_path)])

    cmd.extend([
        "-filter_complex", ";".join(filter_steps),
        "-map", "[vout]",
    ])

    if audio_path and audio_path.exists():
        cmd.extend(["-map", "2:a", "-c:a", "aac", "-b:a", "192k", "-shortest"])
    else:
        cmd.extend(["-an"])

    if duration_sec is not None:
        cmd.extend(["-t", f"{duration_sec:.3f}"])

    cmd.extend([
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        str(output_path),
    ])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    log_path = output_path.with_suffix(".depth.ffmpeg.log")

    prev_mask: Optional[np.ndarray] = None
    blur_k = max(1, int(cfg.feather_px) * 2 + 1)

    with log_path.open("w", encoding="utf-8") as log_f:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log_f)
        assert proc.stdin is not None

        frame_idx = 0
        try:
            while frame_idx < max_frames:
                ok, frame_bgr = cap.read()
                if not ok:
                    break

                small_bgr = cv2.resize(frame_bgr, (seg_w, seg_h), interpolation=cv2.INTER_AREA)
                small_rgb = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2RGB)

                if backend_kind == "tasks":
                    mp_img = mp_mod.Image(image_format=mp_mod.ImageFormat.SRGB, data=small_rgb)
                    ts_ms = int(round((frame_idx / fps) * 1000))
                    res = segmenter.segment_for_video(mp_img, ts_ms)
                    if res.confidence_masks:
                        raw_mask = np.squeeze(res.confidence_masks[0].numpy_view()).astype(np.float32)
                    else:
                        raw_mask = np.zeros((seg_h, seg_w), dtype=np.float32)
                elif backend_kind == "solutions":
                    res = segmenter.process(small_rgb)
                    raw_mask = res.segmentation_mask
                else:
                    raw_mask = np.zeros((seg_h, seg_w), dtype=np.float32)

                if raw_mask is None:
                    raw_mask = np.zeros((seg_h, seg_w), dtype=np.float32)

                # Crisp ramp around threshold + morphological open to eliminate dark background blobs
                soft = np.clip((raw_mask - (cfg.threshold - 0.10)) / 0.25, 0.0, 1.0).astype(np.float32)
                morph_kernel = np.ones((5, 5), dtype=np.uint8)
                soft_u8 = (soft * 255.0).astype(np.uint8)
                soft_u8 = cv2.morphologyEx(soft_u8, cv2.MORPH_OPEN, morph_kernel)
                soft = soft_u8.astype(np.float32) / 255.0

                if prev_mask is not None:
                    soft = cfg.temporal_alpha * soft + (1.0 - cfg.temporal_alpha) * prev_mask
                prev_mask = soft

                if cfg.feather_px > 0:
                    soft = cv2.GaussianBlur(soft, (blur_k, blur_k), 0)

                full_mask = cv2.resize(soft, (width, height), interpolation=cv2.INTER_LINEAR)
                mask_u8 = np.clip(full_mask * 255.0, 0, 255).astype(np.uint8)
                proc.stdin.write(mask_u8.tobytes())
                frame_idx += 1
        finally:
            cap.release()
            if hasattr(segmenter, "close"):
                segmenter.close()
            try:
                proc.stdin.close()
            except Exception:
                pass

        ret = proc.wait()
        if ret != 0:
            tail = log_path.read_text(encoding="utf-8", errors="ignore")[-800:]
            raise RuntimeError(f"FFmpeg 4-layer depth compositing failed ({ret}): {tail}")

    return output_path
