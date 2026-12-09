import re
import sys
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, r"d:\Dat\New folder\backend")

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


def parse_srt_time(ts: str) -> float:
    h, m, rest = ts.strip().split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def parse_srt(path: Path) -> list[tuple[float, float, str]]:
    raw = path.read_text(encoding="utf-8-sig").strip()
    blocks = re.split(r"\r?\n\r?\n", raw)
    entries: list[tuple[float, float, str]] = []
    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if len(lines) >= 3 and "-->" in lines[1]:
            s_str, e_str = lines[1].split("-->")
            text = " ".join(lines[2:])
            # Strip decorative music symbols that may render as missing-glyph boxes
            text = re.sub(r"[♫𝔐♪]+", "", text).strip()
            text = re.sub(r"\s+", " ", text)
            if text:
                entries.append((parse_srt_time(s_str), parse_srt_time(e_str), text))
    return entries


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
    proj_dir = settings.projects_dir / "mck_taivisao"
    entries = parse_srt(proj_dir / "input.vi.srt")
    y, sr = sf.read(str(proj_dir / "input.wav"), dtype="float32")
    if y.ndim > 1:
        y = np.mean(y, axis=1)

    bpm, beats, duration = fast_extract_bpm_and_beats(y, sr)

    lines: list[AnalyzedLine] = []
    for i, (s_t, e_t, text) in enumerate(entries):
        tokens = text.split()
        step = (e_t - s_t) / max(1, len(tokens))
        is_adlib = text.startswith("(") and text.endswith(")")
        words: list[AnalyzedWord] = []
        for j, tok in enumerate(tokens):
            w_s = round(s_t + j * step, 3)
            w_e = round(s_t + (j + 0.95) * step, 3)
            rms = word_rms(y, sr, w_s, w_e)
            emp = 3 if rms > 0.88 else (2 if rms > 0.65 else 1)
            words.append(
                AnalyzedWord(
                    id=f"l{i+1}_w{j+1}",
                    text=tok,
                    start=w_s,
                    end=w_e,
                    rms_energy=rms,
                    pitch_hz=0.0,
                    emphasis=emp,  # type: ignore[arg-type]
                    is_adlib=is_adlib,
                )
            )
        gap_after = round(entries[i + 1][0] - e_t, 3) if i + 1 < len(entries) else 2.0
        lines.append(
            AnalyzedLine(
                id=f"l{i+1}",
                text=text,
                start=round(s_t, 3),
                end=round(e_t, 3),
                is_adlib=is_adlib,
                gap_after_sec=max(0.0, gap_after),
                words=words,
            )
        )

    sections = [
        AnalyzedSection(id="sec_intro", type="Intro", start=0.0, end=25.0, mood="moody", energy=0.68),
        AnalyzedSection(id="sec_v1", type="Verse", start=25.0, end=66.0, mood="groove", energy=0.80),
        AnalyzedSection(id="sec_c1", type="Chorus", start=66.0, end=96.5, mood="explosive", energy=0.95),
        AnalyzedSection(id="sec_bridge", type="Bridge", start=96.5, end=133.0, mood="moody", energy=0.72),
        AnalyzedSection(id="sec_outro", type="Drop", start=133.0, end=duration, mood="explosive", energy=0.92),
    ]

    analysis = AnalysisResult(
        project_id="mck_taivisao",
        title="TẠI VÌ SAO",
        artist="RPT MCK",
        duration_sec=duration,
        bpm=bpm,
        beat_markers=beats,
        is_duet=False,
        auto_hook=AutoHook(start=66.0, end=96.0, reason="Verse cuối nối vào điệp khúc Tại Vì Sao"),
        sections=sections,
        lines=lines,
    )

    manifest = load_manifest(settings.registry_path)
    script = direct_timeline(analysis, manifest)

    (proj_dir / "analysis.json").write_text(analysis.model_dump_json(indent=2), encoding="utf-8")
    (proj_dir / "timeline_script.json").write_text(script.model_dump_json(indent=2), encoding="utf-8")
    ass_path = export_to_ass(script, proj_dir / "output.ass", top_zone=True)

    all_words = [w for s in script.sections for ln in s.lines for w in ln.words]
    print(f"BPM={bpm} | Duration={duration}s | Lines={len(lines)} | Words={len(all_words)} | Saved={ass_path}")


if __name__ == "__main__":
    main()
