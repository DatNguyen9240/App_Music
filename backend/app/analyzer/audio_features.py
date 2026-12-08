from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np


def extract_audio_features(audio_path: Path) -> Dict[str, object]:
    """
    Extracts BPM, beat_markers, and duration using Librosa.
    """
    import librosa

    y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
    duration = float(librosa.get_duration(y=y, sr=sr))
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    bpm = float(np.atleast_1d(tempo)[0])
    beat_times = librosa.frames_to_time(beat_frames, sr=sr).tolist()

    return {
        "duration_sec": round(duration, 3),
        "bpm": round(bpm, 2) if bpm > 0 else 120.0,
        "beat_markers": [round(float(t), 3) for t in beat_times],
        "y": y,
        "sr": sr,
    }


def compute_word_rms_and_pitch(
    vocal_y: np.ndarray,
    sr: int,
    start: float,
    end: float,
) -> Tuple[float, float]:
    """
    Computes normalized RMS energy [0..1] and median pitch (Hz) on the vocal track for [start, end].
    """
    import librosa

    s_idx = max(0, int(start * sr))
    e_idx = min(len(vocal_y), int(end * sr))
    if e_idx <= s_idx:
        return 0.5, 0.0

    segment = vocal_y[s_idx:e_idx]
    rms = float(np.sqrt(np.mean(segment ** 2)))
    rms_norm = min(1.0, max(0.0, rms * 4.5))

    f0 = librosa.yin(segment, fmin=70, fmax=600, sr=sr)
    valid_f0 = f0[(f0 > 75) & (f0 < 580)]
    pitch_hz = float(np.median(valid_f0)) if len(valid_f0) > 0 else 0.0
    return round(rms_norm, 3), round(pitch_hz, 1)
