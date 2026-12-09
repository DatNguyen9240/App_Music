import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional


def _get_ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def _get_ffprobe_exe() -> str:
    exe = shutil.which("ffprobe")
    if exe:
        return exe
    ffmpeg_exe = Path(_get_ffmpeg_exe())
    candidate = ffmpeg_exe.with_name("ffprobe.exe" if sys.platform == "win32" else "ffprobe")
    if candidate.exists():
        return str(candidate)
    return "ffprobe"


def probe_duration(video_path: Path) -> float:
    """Returns duration in seconds of a media file via ffprobe, OpenCV, or ffmpeg."""
    ffprobe_exe = shutil.which("ffprobe")
    if not ffprobe_exe:
        ffmpeg_exe = Path(_get_ffmpeg_exe())
        candidate = ffmpeg_exe.with_name("ffprobe.exe" if sys.platform == "win32" else "ffprobe")
        if candidate.exists():
            ffprobe_exe = str(candidate)

    if ffprobe_exe:
        cmd = [
            ffprobe_exe,
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json",
            str(video_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            data = json.loads(res.stdout or "{}")
            dur = float(data.get("format", {}).get("duration", 0.0))
            if dur > 0:
                return dur

    # Fallback: OpenCV VideoCapture (works without ffprobe binary)
    try:
        import cv2
        cap = cv2.VideoCapture(str(video_path))
        if cap.isOpened():
            fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
            frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
            cap.release()
            if fps > 0 and frames > 0:
                return float(frames / fps)
    except Exception:
        pass

    raise RuntimeError(f"Could not determine duration for {video_path}")


def download_source_videos(
    sources: List[str],
    output_dir: Path,
    max_per_query: int = 3,
    max_height: int = 1080,
    max_duration_sec: int = 360,
) -> List[Path]:
    """
    Downloads videos from URLs or ytsearch queries using yt-dlp,
    or resolves existing local video files/directories.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    collected: List[Path] = []
    video_exts = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}

    for idx, src in enumerate(sources):
        src_clean = src.strip()
        if not src_clean:
            continue

        local_p = Path(src_clean)
        if local_p.exists():
            if local_p.is_file() and local_p.suffix.lower() in video_exts:
                collected.append(local_p)
            elif local_p.is_dir():
                for child in sorted(local_p.iterdir()):
                    if child.is_file() and child.suffix.lower() in video_exts:
                        collected.append(child)
            continue

        # Remote URL or search query (e.g. "ytsearch3:cyberpunk car night")
        is_search = not (src_clean.startswith("http://") or src_clean.startswith("https://"))
        target = src_clean if (not is_search or src_clean.startswith("ytsearch")) else f"ytsearch{max_per_query}:{src_clean}"

        out_tmpl = str(output_dir / f"src_{idx}_%(id)s.%(ext)s")
        cmd = [
            sys.executable, "-m", "yt_dlp",
            "--no-warnings",
            "--ignore-errors",
            "-f", f"bestvideo[height<={max_height}][ext=mp4]/best[height<={max_height}][ext=mp4]/best",
            "--max-downloads", str(max_per_query),
            "-o", out_tmpl,
        ]
        if is_search:
            cmd.extend(["--reject-title", "(?i)(lyric|lyrics|karaoke|reaction|cover|instrumental)"])
            if max_duration_sec > 0:
                cmd.extend(["--match-filter", f"duration <= {max_duration_sec}"])
        cmd.append(target)
        subprocess.run(cmd, check=False)

    # Collect all downloaded mp4/video files from output_dir
    for p in sorted(output_dir.iterdir()):
        if p.is_file() and p.suffix.lower() in video_exts and p not in collected:
            collected.append(p)

    if not collected:
        raise RuntimeError("No source videos found or downloaded.")
    return collected


def _plan_segment_durations(
    target_duration: float,
    beat_markers: Optional[List[float]],
    min_clip_sec: float,
    max_clip_sec: float,
    rng: random.Random,
) -> List[float]:
    """Plans cut durations, snapping to beat_markers when available."""
    durations: List[float] = []
    t = 0.0

    if beat_markers and len(beat_markers) >= 4:
        beats = sorted(b for b in beat_markers if 0.0 <= b <= target_duration)
        idx = 0
        while t < target_duration - 0.05:
            # Advance 2, 3, or 4 beats to stay within [min_clip_sec, max_clip_sec]
            chosen_end: Optional[float] = None
            candidates = []
            for step in (2, 3, 4, 6, 8):
                if idx + step < len(beats):
                    d = beats[idx + step] - t
                    if min_clip_sec <= d <= max_clip_sec:
                        candidates.append((idx + step, d))
            if candidates:
                next_idx, d = rng.choice(candidates)
                idx = next_idx
                chosen_end = t + d
            else:
                d = rng.uniform(min_clip_sec, max_clip_sec)
                chosen_end = min(target_duration, t + d)
                while idx < len(beats) and beats[idx] < chosen_end:
                    idx += 1

            seg_d = min(chosen_end - t, target_duration - t)
            if seg_d < 0.35 and durations:
                durations[-1] += seg_d
                break
            durations.append(round(seg_d, 3))
            t += seg_d
        return durations

    while t < target_duration - 0.05:
        d = rng.uniform(min_clip_sec, max_clip_sec)
        seg_d = min(d, target_duration - t)
        if seg_d < 0.35 and durations:
            durations[-1] += seg_d
            break
        durations.append(round(seg_d, 3))
        t += seg_d

    return durations


def _detect_letterbox_bounds(frame) -> tuple[int, int, int, int]:
    """Returns (x1, y1, x2, y2) non-black content bounds for a BGR frame."""
    import cv2
    import numpy as np

    h, w = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    row_means = gray.mean(axis=1)
    col_means = gray.mean(axis=0)

    non_black_rows = np.where(row_means > 18)[0]
    non_black_cols = np.where(col_means > 18)[0]
    if len(non_black_rows) < h * 0.30 or len(non_black_cols) < w * 0.30:
        return 0, 0, w, h

    return (
        int(non_black_cols[0]),
        int(non_black_rows[0]),
        int(non_black_cols[-1]) + 1,
        int(non_black_rows[-1]) + 1,
    )


def _detect_letterbox_crop_at(video_path: Path, start_sec: float, seg_dur: float) -> Optional[str]:
    """Detects baked-in black bars specifically within [start_sec, start_sec + seg_dur]."""
    import cv2

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return None
    vw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    vh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if vw <= 0 or vh <= 0:
        cap.release()
        return None

    best_x1, best_y1, best_x2, best_y2 = 0, 0, vw, vh
    for frac in (0.15, 0.55, 0.85):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int((start_sec + seg_dur * frac) * fps))
        ok, frame = cap.read()
        if not ok or frame is None:
            continue
        x1, y1, x2, y2 = _detect_letterbox_bounds(frame)
        best_x1 = max(best_x1, x1)
        best_y1 = max(best_y1, y1)
        best_x2 = min(best_x2, x2)
        best_y2 = min(best_y2, y2)
    cap.release()

    cw = best_x2 - best_x1
    ch = best_y2 - best_y1
    if cw < vw * 0.96 or ch < vh * 0.96:
        cw = max(64, cw - (cw % 2))
        ch = max(64, ch - (ch % 2))
        if cw >= vw * 0.35 and ch >= vh * 0.35:
            return f"crop={cw}:{ch}:{best_x1}:{best_y1}"
    return None


DEFAULT_FACE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_detector/"
    "blaze_face_short_range/float16/latest/blaze_face_short_range.tflite"
)
DEFAULT_FACE_MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "blaze_face_short_range.tflite"


def _create_face_detector():
    """Creates a MediaPipe BlazeFace FaceDetector (auto-downloads 230KB model if needed)."""
    try:
        import urllib.request
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        if not DEFAULT_FACE_MODEL_PATH.exists() or DEFAULT_FACE_MODEL_PATH.stat().st_size < 10000:
            DEFAULT_FACE_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(DEFAULT_FACE_MODEL_URL, str(DEFAULT_FACE_MODEL_PATH))

        opts = vision.FaceDetectorOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(DEFAULT_FACE_MODEL_PATH)),
            running_mode=vision.RunningMode.IMAGE,
            min_detection_confidence=0.45,
        )
        return mp, vision.FaceDetector.create_from_options(opts)
    except Exception:
        return None, None


def _detect_face_box_blazeface(mp_mod, detector, active_bgr) -> Optional[tuple[float, float, float]]:
    """
    Returns (cx_norm, cy_norm, area_norm) of largest detected face, or None.
    Tiles wide frames into overlapping square regions so BlazeFace short-range
    accurately detects medium/wide MV faces instead of only close-ups.
    """
    import cv2

    ah, aw = active_bgr.shape[:2]
    candidates: List[tuple[float, float, float]] = []

    # Build tiles: full frame + up to 3 square horizontal tiles if wide
    tiles: List[tuple[int, int, int, int]] = [(0, 0, aw, ah)]
    if aw > ah * 1.25:
        tile_w = ah
        tiles.append((0, 0, tile_w, ah))
        tiles.append((max(0, (aw - tile_w) // 2), 0, min(aw, (aw + tile_w) // 2), ah))
        tiles.append((max(0, aw - tile_w), 0, aw, ah))

    for tx1, ty1, tx2, ty2 in tiles:
        sub = active_bgr[ty1:ty2, tx1:tx2]
        if sub.size == 0:
            continue
        rgb = cv2.cvtColor(sub, cv2.COLOR_BGR2RGB)
        mp_img = mp_mod.Image(image_format=mp_mod.ImageFormat.SRGB, data=rgb)
        res = detector.detect(mp_img)
        if not res.detections:
            continue
        for d in res.detections:
            bb = d.bounding_box
            cx = (tx1 + bb.origin_x + bb.width * 0.5) / aw
            cy = (ty1 + bb.origin_y + bb.height * 0.5) / ah
            area = (bb.width * bb.height) / max(1, aw * ah)
            candidates.append((float(cx), float(cy), float(area)))

    if not candidates:
        return None
    return max(candidates, key=lambda item: item[2])


def _detect_subject_center_at(
    video_path: Path,
    start_sec: float,
    seg_dur: float,
) -> tuple[float, float]:
    """
    Finds the normalized (cx, cy) in [0, 1] of the main person's face / head
    within [start_sec, start_sec + seg_dur] using MediaPipe BlazeFace first,
    then Haar cascades, then head-region of largest person mask.
    """
    try:
        import cv2
        import numpy as np
    except ImportError:
        return 0.5, 0.38

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return 0.5, 0.38

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    mp_face, face_detector = _create_face_detector()

    haar_dir = getattr(cv2.data, "haarcascades", "")
    frontal_cascade = cv2.CascadeClassifier(haar_dir + "haarcascade_frontalface_default.xml") if haar_dir else None

    face_xs: List[float] = []
    face_ys: List[float] = []

    segmenter = None
    mp_seg = None

    try:
        for frac in (0.15, 0.4, 0.65, 0.85):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int((start_sec + seg_dur * frac) * fps))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue

            x1, y1, x2, y2 = _detect_letterbox_bounds(frame)
            active = frame[y1:y2, x1:x2]
            if active.size == 0:
                continue
            ah, aw = active.shape[:2]

            # 1. BlazeFace deep-learning face detector (handles sunglasses, tilts, dark lighting)
            if face_detector is not None and mp_face is not None:
                bf = _detect_face_box_blazeface(mp_face, face_detector, active)
                if bf is not None:
                    face_xs.append(bf[0])
                    face_ys.append(bf[1])
                    continue

            # 2. Haar frontal fallback
            if frontal_cascade is not None and not frontal_cascade.empty():
                gray = cv2.cvtColor(active, cv2.COLOR_BGR2GRAY)
                f_rects = frontal_cascade.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=3, minSize=(36, 36))
                if len(f_rects) > 0:
                    fx, fy, fw, fh = max(f_rects, key=lambda r: r[2] * r[3])
                    face_xs.append((fx + fw * 0.5) / aw)
                    face_ys.append((fy + fh * 0.5) / ah)
                    continue

            # 3. Fallback: head region (top 28%) of largest person in MediaPipe mask
            if segmenter is None:
                try:
                    from .depth_compositor import _create_segmenter
                    kind, mp_seg, seg = _create_segmenter()
                    if kind == "tasks":
                        segmenter = seg
                except Exception:
                    segmenter = None

            if segmenter is not None and mp_seg is not None:
                small = cv2.resize(active, (256, 256), interpolation=cv2.INTER_AREA)
                rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
                mp_img = mp_seg.Image(image_format=mp_seg.ImageFormat.SRGB, data=rgb)
                res = segmenter.segment_for_video(mp_img, int(frac * 1000) + 1)
                if res.confidence_masks:
                    mask = np.squeeze(res.confidence_masks[0].numpy_view())
                    bin_mask = (mask > 0.55).astype(np.uint8)
                    num_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(bin_mask, connectivity=8)
                    if num_lbl > 1:
                        best_lbl = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
                        bx, by, bw, bh, area = stats[best_lbl]
                        if area > 40:
                            head_y2 = min(mask.shape[0], by + max(8, int(bh * 0.28)))
                            head_slice = (labels[by:head_y2, bx : bx + bw] == best_lbl)
                            hys, hxs = np.where(head_slice)
                            if len(hxs) > 5:
                                face_xs.append((bx + float(hxs.mean())) / mask.shape[1])
                                face_ys.append((by + float(hys.mean())) / mask.shape[0])
    finally:
        cap.release()
        if face_detector is not None and hasattr(face_detector, "close"):
            face_detector.close()
        if segmenter is not None and hasattr(segmenter, "close"):
            segmenter.close()

    if not face_xs:
        return 0.5, 0.38
    return float(np.median(face_xs)), float(np.median(face_ys))


def _score_candidate_windows(
    video_path: Path,
    src_dur: float,
    num_samples: int = 110,
    prefer_person: bool = True,
) -> List[tuple[float, float]]:
    """
    Samples candidate start timestamps in `video_path` and checks BOTH t+0.1s and t+0.9s:
      - Brightness & contrast on non-black active area
      - Motion energy between t and t+0.8s (rejects static title cards)
      - BlazeFace face detection + MediaPipe person ratio (10%-48% = medium/wide)
    Returns list of (start_sec, score) sorted descending.
    """
    try:
        import cv2
        import numpy as np
    except ImportError:
        return [(t, 1.0) for t in [src_dur * (i + 1) / (num_samples + 2) for i in range(num_samples)]]

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return [(0.0, 1.0)]

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    mp_face, face_detector = _create_face_detector() if prefer_person else (None, None)

    segmenter = None
    mp_mod = None
    if prefer_person:
        try:
            from .depth_compositor import _create_segmenter
            kind, mp_mod, seg = _create_segmenter()
            if kind == "tasks":
                segmenter = seg
        except Exception:
            segmenter = None

    # Skip first 6% (intros) and last 16% (end-credits/outros)
    safe_start = min(src_dur * 0.06, 4.0)
    safe_end = max(safe_start + 0.5, src_dur * 0.84 - 2.5)
    step = (safe_end - safe_start) / max(1, num_samples - 1)

    scored: List[tuple[float, float]] = []
    try:
        for i in range(num_samples):
            t = safe_start + i * step
            cap.set(cv2.CAP_PROP_POS_FRAMES, int((t + 0.1) * fps))
            ok1, f1 = cap.read()
            if not ok1 or f1 is None:
                continue

            x1, y1, x2, y2 = _detect_letterbox_bounds(f1)
            active1 = f1[y1:y2, x1:x2]
            if active1.size == 0:
                continue

            small1 = cv2.resize(active1, (256, 256), interpolation=cv2.INTER_AREA)
            gray1 = cv2.cvtColor(small1, cv2.COLOR_BGR2GRAY)
            luma = float(gray1.mean())
            contrast = float(gray1.std())

            if luma < 22.0 or contrast < 18.0:
                scored.append((t, -2.0))
                continue

            cap.set(cv2.CAP_PROP_POS_FRAMES, int((t + 0.9) * fps))
            ok2, f2 = cap.read()
            motion = 0.0
            active2 = None
            if ok2 and f2 is not None:
                active2 = f2[y1:y2, x1:x2]
                if active2.size > 0:
                    small2 = cv2.resize(active2, (256, 256), interpolation=cv2.INTER_AREA)
                    gray2 = cv2.cvtColor(small2, cv2.COLOR_BGR2GRAY)
                    motion = float(np.abs(gray2.astype(np.float32) - gray1.astype(np.float32)).mean())

            score = min(contrast / 40.0, 1.5) + min(motion / 15.0, 1.5)

            if prefer_person:
                # Require medium-shot face/person presence on BOTH start and end of clip
                bf1 = _detect_face_box_blazeface(mp_face, face_detector, active1) if (face_detector and mp_face) else None
                bf2 = _detect_face_box_blazeface(mp_face, face_detector, active2) if (face_detector and mp_face and active2 is not None and active2.size > 0) else None

                faces_found = (1 if bf1 is not None else 0) + (1 if bf2 is not None else 0)
                max_face_area = max((bf1[2] if bf1 else 0.0), (bf2[2] if bf2 else 0.0))

                if max_face_area > 0.048:
                    score -= 6.0  # Reject close-up faces!
                elif faces_found == 2:
                    score += 6.0  # Face on both ends
                elif faces_found == 1:
                    score += 3.0  # Face on at least one end (common in dark/fast-cut MVs)
                else:
                    score -= 5.0

                if segmenter is not None and mp_mod is not None:
                    rgb = cv2.cvtColor(small1, cv2.COLOR_BGR2RGB)
                    mp_img = mp_mod.Image(image_format=mp_mod.ImageFormat.SRGB, data=rgb)
                    res = segmenter.segment_for_video(mp_img, int(i * 1000) + 1)
                    if res.confidence_masks:
                        mask = np.squeeze(res.confidence_masks[0].numpy_view())
                        person_ratio = float((mask > 0.6).mean())
                        if 0.08 <= person_ratio <= 0.42:
                            score += 3.5
                        elif person_ratio > 0.46:
                            score -= 5.0  # Reject close-ups
                        elif person_ratio < 0.06:
                            score -= 5.0  # Reject scenery / end-credits

            scored.append((t, score))
    finally:
        cap.release()
        if face_detector is not None and hasattr(face_detector, "close"):
            face_detector.close()
        if segmenter is not None and hasattr(segmenter, "close"):
            segmenter.close()

    if not scored:
        return [(0.0, 1.0)]

    scored.sort(key=lambda x: x[1], reverse=True)
    return scored


def _verify_cropped_segment_has_centered_face(seg_path: Path) -> bool:
    """
    Post-crop quality gate: inspects frames at 30% and 70% of a rendered 9:16
    segment and returns True only if a clear face is centered (0.20 <= cx <= 0.80)
    and not a giant close-up shoulder/back-of-head (0.008 <= area <= 0.14).
    """
    try:
        import cv2
    except ImportError:
        return True

    mp_face, detector = _create_face_detector()
    if detector is None or mp_face is None:
        return True

    cap = cv2.VideoCapture(str(seg_path))
    if not cap.isOpened():
        if hasattr(detector, "close"):
            detector.close()
        return True

    try:
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        for frac in (0.30, 0.70):
            cap.set(cv2.CAP_PROP_POS_FRAMES, min(max(0, total - 1), int(total * frac)))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            bf = _detect_face_box_blazeface(mp_face, detector, frame)
            if bf is not None:
                cx, cy, area = bf
                if (0.20 <= cx <= 0.80) and (0.12 <= cy <= 0.65) and (0.008 <= area <= 0.13):
                    return True
        return False
    finally:
        cap.release()
        if hasattr(detector, "close"):
            detector.close()


def _color_grade_filter(color_grade: str) -> List[str]:
    """Returns FFmpeg color-grading filter parts for unifying clip tones."""
    cg = (color_grade or "none").strip().lower()
    if cg == "dark_moody":
        return [
            "eq=contrast=1.12:brightness=-0.04:saturation=0.82",
            "colorbalance=rs=-0.03:bs=0.05",
            "vignette=PI/6",
        ]
    if cg == "warm_film":
        return [
            "eq=contrast=1.06:saturation=0.88",
            "colorbalance=rs=0.04:gs=0.01:bs=-0.03",
            "vignette=PI/7",
        ]
    if cg == "teal_orange":
        return [
            "eq=contrast=1.10:saturation=1.08",
            "colorbalance=rs=0.05:gs=-0.01:bs=0.04:rm=-0.02:bm=0.03",
        ]
    if cg == "clean_crisp":
        return ["eq=contrast=1.05:saturation=1.02"]
    return []


def build_random_montage(
    source_videos: List[Path],
    output_path: Path,
    target_duration: float,
    beat_markers: Optional[List[float]] = None,
    min_clip_sec: float = 1.2,
    max_clip_sec: float = 2.8,
    width: int = 1080,
    height: int = 1920,
    fps: int = 60,
    seed: Optional[int] = None,
    prefer_person: bool = True,
    keep_continuous: bool = False,
    color_grade: str = "none",
    beat_flash: bool = False,
    bass_zoom: bool = False,
    speed_ramp: bool = False,
) -> Path:
    """
    Cuts high-scoring subclips (auto-removing letterbox bars per-clip, avoiding
    extreme close-ups/black/static frames, and prioritizing medium-framed
    shots with a clear person in frame) from source_videos, shuffles them,
    and concatenates into a 9:16 montage of `target_duration` seconds.
    """
    if not source_videos:
        raise ValueError("source_videos must not be empty")

    rng = random.Random(seed)
    ffmpeg = _get_ffmpeg_exe()

    # Probe and score each source video
    analyzed_sources: List[tuple[Path, float, List[tuple[float, float]]]] = []
    for v in source_videos:
        try:
            dur = probe_duration(v)
            if dur >= 0.8:
                scored_ts = _score_candidate_windows(v, dur, prefer_person=prefer_person)
                good_cnt = sum(1 for _, sc in scored_ts if sc >= 4.0)
                print(f"[AutoCutter] {v.name}: {good_cnt} good windows (out of {len(scored_ts)})", flush=True)
                analyzed_sources.append((v, dur, scored_ts))
        except Exception:
            continue

    if not analyzed_sources:
        raise RuntimeError("No valid source videos with readable duration.")

    seg_durations = _plan_segment_durations(
        target_duration=target_duration,
        beat_markers=beat_markers,
        min_clip_sec=min_clip_sec,
        max_clip_sec=max_clip_sec,
        rng=rng,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Continuous mode (e.g. vlog/podcast): preserve natural speaker continuity without random chopping
    if keep_continuous:
        src_video, src_dur = max(
            ((v, probe_duration(v)) for v in source_videos),
            key=lambda item: item[1],
        )
        seg_dur = min(target_duration, max(0.5, src_dur))
        start_at = 0.0
        crop_f = _detect_letterbox_crop_at(src_video, start_at, seg_dur)
        cx_norm, cy_norm = _detect_subject_center_at(src_video, start_at, seg_dur)
        vf_parts: List[str] = []
        if crop_f:
            vf_parts.append(crop_f)
        vf_parts.extend([
            f"scale={width}:{height}:force_original_aspect_ratio=increase",
            (
                f"crop={width}:{height}:"
                f"max(0\\,min(iw-{width}\\,iw*{cx_norm:.3f}-{width // 2})):"
                f"max(0\\,min(ih-{height}\\,ih*{cy_norm:.3f}-{int(height * 0.45)}))"
            ),
            *_color_grade_filter(color_grade),
            f"fps={fps}",
            "setsar=1",
            "format=yuv420p",
        ])
        cmd = [
            ffmpeg, "-y",
            "-ss", f"{start_at:.3f}",
            "-t", f"{seg_dur:.3f}",
            "-i", str(src_video),
            "-an",
            "-vf", ",".join(vf_parts),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            str(output_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg continuous vlog prep failed: {res.stderr[-500:]}")
        return output_path

    with tempfile.TemporaryDirectory(prefix="montage_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        seg_files: List[Path] = []
        last_src_idx = -1
        used_starts: dict[int, List[float]] = {idx: [] for idx in range(len(analyzed_sources))}
        used_thumbs: dict[int, List] = {idx: [] for idx in range(len(analyzed_sources))}

        def _is_visually_distinct(v_path: Path, t_sec: float, prev_thumbs: List) -> bool:
            if not prev_thumbs:
                return True
            try:
                import cv2
                import numpy as np
                cap = cv2.VideoCapture(str(v_path))
                fps_v = cap.get(cv2.CAP_PROP_FPS) or 30.0
                cap.set(cv2.CAP_PROP_POS_FRAMES, int((t_sec + 0.4) * fps_v))
                ok, frm = cap.read()
                cap.release()
                if not ok or frm is None:
                    return True
                thumb = cv2.resize(cv2.cvtColor(frm, cv2.COLOR_BGR2GRAY), (48, 48)).astype(np.float32)
                for pt in prev_thumbs:
                    if float(np.abs(thumb - pt).mean()) < 16.0:
                        return False
                return True
            except Exception:
                return True

        def _record_thumb(v_path: Path, t_sec: float, thumbs_list: List) -> None:
            try:
                import cv2
                import numpy as np
                cap = cv2.VideoCapture(str(v_path))
                fps_v = cap.get(cv2.CAP_PROP_FPS) or 30.0
                cap.set(cv2.CAP_PROP_POS_FRAMES, int((t_sec + 0.4) * fps_v))
                ok, frm = cap.read()
                cap.release()
                if ok and frm is not None:
                    thumbs_list.append(
                        cv2.resize(cv2.cvtColor(frm, cv2.COLOR_BGR2GRAY), (48, 48)).astype(np.float32)
                    )
            except Exception:
                pass

        # Include all sources that have at least 1 valid face+person window (score >= 4.0)
        verified_indices = [
            idx for idx, (_, _, sc_list) in enumerate(analyzed_sources)
            if any(sc >= 4.0 for _, sc in sc_list)
        ] or list(range(len(analyzed_sources)))
        exhausted_sources: set[int] = set()
        deck: List[int] = []

        for i, seg_dur in enumerate(seg_durations):
            seg_out = tmp_path / f"seg_{i:04d}.mp4"
            accepted = False
            for attempt in range(max(12, len(verified_indices) * 3)):
                if not deck:
                    active_sources = [idx for idx in verified_indices if idx not in exhausted_sources]
                    if not active_sources:
                        exhausted_sources.clear()
                        active_sources = verified_indices.copy()
                    deck = active_sources
                    rng.shuffle(deck)
                    if len(deck) > 1 and deck[0] == last_src_idx:
                        deck[0], deck[-1] = deck[-1], deck[0]
                src_idx = deck.pop(0)
                src_video, src_dur, scored_ts = analyzed_sources[src_idx]

                max_valid_start = max(0.0, src_dur - seg_dur - 0.1)
                good_ts = [t for t, sc in scored_ts if sc >= 4.0 and t <= max_valid_start]
                if not good_ts:
                    good_ts = [t for t, _ in scored_ts[:6] if t <= max_valid_start] or [0.0]

                unused = [
                    t for t in good_ts
                    if all(abs(t - prev) >= 14.0 for prev in used_starts[src_idx])
                    and _is_visually_distinct(src_video, t, used_thumbs[src_idx])
                ]
                if not unused:
                    unused = [t for t in good_ts if all(abs(t - prev) >= 10.0 for prev in used_starts[src_idx])]
                if not unused:
                    exhausted_sources.add(src_idx)
                    if len(exhausted_sources) < len(verified_indices):
                        continue
                last_src_idx = src_idx
                pool = unused or good_ts
                start_at = rng.choice(pool)
                used_starts[src_idx].append(start_at)
                _record_thumb(src_video, start_at, used_thumbs[src_idx])

                crop_f = _detect_letterbox_crop_at(src_video, start_at, seg_dur)
                cx_norm, cy_norm = _detect_subject_center_at(src_video, start_at, seg_dur)

                use_ramp = speed_ramp and (i % 2 == 1) and (start_at + seg_dur * 1.25 < src_dur)
                read_dur = seg_dur * 1.20 if use_ramp else seg_dur

                vf_parts: List[str] = []
                if crop_f:
                    vf_parts.append(crop_f)
                vf_parts.extend([
                    f"scale={width}:{height}:force_original_aspect_ratio=increase",
                    (
                        f"crop={width}:{height}:"
                        f"max(0\\,min(iw-{width}\\,iw*{cx_norm:.3f}-{width // 2})):"
                        f"max(0\\,min(ih-{height}\\,ih*{cy_norm:.3f}-{int(height * 0.45)}))"
                    ),
                ])
                if use_ramp:
                    vf_parts.append("setpts='PTS*(0.78+0.44*min(1,T/0.55))'")
                if bass_zoom:
                    vf_parts.append(
                        f"scale=trunc(iw*(1+0.06*max(0\\,1-t/0.16))/2)*2:"
                        f"trunc(ih*(1+0.06*max(0\\,1-t/0.16))/2)*2:eval=frame,"
                        f"crop={width}:{height}"
                    )
                if beat_flash and i > 0:
                    vf_parts.append("eq=brightness='0.28*max(0\\,1-t/0.09)':eval=frame")
                vf_parts.extend(_color_grade_filter(color_grade))
                vf_parts.extend([f"fps={fps}", "setsar=1", "format=yuv420p"])

                cmd = [
                    ffmpeg, "-y",
                    "-ss", f"{start_at:.3f}",
                    "-t", f"{read_dur:.3f}",
                    "-i", str(src_video),
                    "-an",
                    "-vf", ",".join(vf_parts),
                    "-t", f"{seg_dur:.3f}",
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "18",
                    "-pix_fmt", "yuv420p",
                    str(seg_out),
                ]
                res = subprocess.run(cmd, capture_output=True, text=True)
                if res.returncode != 0:
                    raise RuntimeError(f"FFmpeg segment {i} failed: {res.stderr[-500:]}")

                # Post-crop verification: ensure rendered 9:16 segment actually has a centered face
                if not prefer_person or attempt == 9:
                    accepted = True
                    break
                if _verify_cropped_segment_has_centered_face(seg_out):
                    accepted = True
                    break

            if accepted:
                seg_files.append(seg_out)

        concat_list = tmp_path / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in seg_files),
            encoding="utf-8",
        )

        concat_cmd = [
            ffmpeg, "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy",
            "-t", f"{target_duration:.3f}",
            str(output_path),
        ]
        res = subprocess.run(concat_cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg concat failed: {res.stderr[-500:]}")

    return output_path
