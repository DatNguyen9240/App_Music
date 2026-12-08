import sys
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.config import settings
from app.director.director_agent import direct_timeline, load_manifest
from app.exporter.ass_exporter import export_to_ass
from app.schemas.analysis import (
    AnalysisResult,
    AnalyzedLine,
    AnalyzedSection,
    AnalyzedWord,
    AutoHook,
)


def fast_extract_bpm_and_beats(y: np.ndarray, sr: int) -> tuple[float, list[float], float]:
    duration = float(len(y) / sr)
    hop = 512
    n_frames = len(y) // hop
    frames = y[: n_frames * hop].reshape(n_frames, hop)
    energy = np.sqrt(np.mean(frames ** 2, axis=1))
    novelty = np.maximum(0.0, np.diff(energy, prepend=energy[0]))

    fps = sr / hop
    ac = signal.correlate(novelty, novelty, mode="full")[len(novelty) - 1 :]
    min_lag = int(fps * 60.0 / 180.0)
    max_lag = int(fps * 60.0 / 80.0)
    best_lag = min_lag + int(np.argmax(ac[min_lag:max_lag]))
    bpm = round(float(60.0 * fps / best_lag), 2)

    peaks, _ = signal.find_peaks(novelty, height=np.percentile(novelty, 85), distance=int(fps * 0.25))
    first_beat = float(peaks[0] / fps) if len(peaks) > 0 else 0.4
    beat_sec = 60.0 / bpm
    beats = []
    t = first_beat
    while t < duration:
        beats.append(round(t, 3))
        t += beat_sec
    return bpm, beats, round(duration, 3)


def word_rms(y: np.ndarray, sr: int, start: float, end: float) -> float:
    s_idx = max(0, int(start * sr))
    e_idx = min(len(y), int(end * sr))
    if e_idx <= s_idx:
        return 0.5
    rms = float(np.sqrt(np.mean(y[s_idx:e_idx] ** 2)))
    return round(min(1.0, max(0.0, rms * 4.5)), 3)


def main() -> None:
    proj_dir = settings.projects_dir / "supercar_mtp"
    wav_path = proj_dir / "input.wav"
    y, sr = sf.read(str(wav_path), dtype="float32")
    if y.ndim > 1:
        y = np.mean(y, axis=1)

    bpm, beats, duration = fast_extract_bpm_and_beats(y, sr)

    def build_line(line_id: str, tokens: list[str], start: float, end: float, is_adlib: bool = False, key_idx: int = -1):
        words = []
        step = (end - start) / max(1, len(tokens))
        for idx, tok in enumerate(tokens):
            w_s = round(start + idx * step, 3)
            w_e = round(start + (idx + 0.94) * step, 3)
            rms = word_rms(y, sr, w_s, w_e)
            emp = 3 if idx == key_idx else (2 if rms > 0.65 else 1)
            words.append(
                AnalyzedWord(
                    id=f"{line_id}_w{idx+1}",
                    text=tok,
                    start=w_s,
                    end=w_e,
                    rms_energy=rms,
                    pitch_hz=0.0,
                    emphasis=emp,  # type: ignore[arg-type]
                    is_adlib=is_adlib,
                )
            )
        return AnalyzedLine(
            id=line_id,
            text=" ".join(tokens),
            start=round(start, 3),
            end=round(end, 3),
            is_adlib=is_adlib,
            gap_after_sec=0.25,
            words=words,
        )

    # Real timestamps from Scriptivox transcript of input.m4a (Verse 1 -> Chorus 1 -> Post-Chorus)
    lines = [
        build_line("v1", ["Now", "we", "'bout", "to", "party", "hard,", "where", "my", "ladies", "at?"], 30.0, 33.0, key_idx=4),
        build_line("v2", ["Tonight", "we", "feelin'", "alive"], 34.0, 36.0, key_idx=3),
        build_line("v3", ["When", "the", "bass", "drop,", "we", "shake", "that", "ground"], 41.0, 44.5, key_idx=2),
        build_line("c1", ["Move", "it", "like", "a", "superstar"], 48.2, 50.8, key_idx=4),
        build_line("c2", ["Ride", "a", "supercar"], 51.0, 52.5, key_idx=2),
        build_line("c3", ["See", "as", "I", "don't", "raise", "the", "bar"], 52.6, 54.4, key_idx=4),
        build_line("c4", ["Rocking", "that", "body", "like", "a", "superstar"], 54.6, 59.4, key_idx=5),
        build_line("c5", ["Ride", "it", "like", "a", "fast", "car,", "keep", "riding"], 59.8, 62.8, key_idx=4),
        build_line("c6", ["(Ride", "like", "a", "supercar)"], 63.0, 65.0, is_adlib=True, key_idx=3),
        build_line("p1", ["(Tới", "đê,", "tới", "đê)", "Bae,", "back", "up", "your", "waist"], 65.2, 68.5, is_adlib=True, key_idx=1),
    ]

    analysis = AnalysisResult(
        project_id="supercar_mtp",
        title="SUPERCAR",
        artist="Sơn Tùng M-TP",
        duration_sec=duration,
        bpm=bpm,
        beat_markers=beats,
        is_duet=False,
        auto_hook=AutoHook(start=48.0, end=68.5, reason="Chorus 1 thật theo Scriptivox (48s - 68.5s)"),
        sections=[
            AnalyzedSection(id="sec_verse", type="Verse", start=29.5, end=48.0, mood="hype", energy=0.75),
            AnalyzedSection(id="sec_chorus", type="Chorus", start=48.0, end=65.1, mood="explosive", energy=0.96),
            AnalyzedSection(id="sec_post", type="Drop", start=65.1, end=70.0, mood="party", energy=0.92),
        ],
        lines=lines,
    )

    manifest = load_manifest(settings.registry_path)
    script = direct_timeline(analysis, manifest)

    (proj_dir / "analysis.json").write_text(analysis.model_dump_json(indent=2), encoding="utf-8")
    (proj_dir / "timeline_script.json").write_text(script.model_dump_json(indent=2), encoding="utf-8")
    ass_path = export_to_ass(script, proj_dir / "output.ass")

    all_words = [w for s in script.sections for ln in s.lines for w in ln.words]
    e3_count = sum(1 for w in all_words if w.emphasis == 3)
    print(f"Synced with Scriptivox | Duration: {duration}s | BPM: {bpm} | Emphasis-3: {e3_count}/{len(all_words)}")
    print(f"Saved: {ass_path}")


if __name__ == "__main__":
    main()
