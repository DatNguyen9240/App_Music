import sys
from pathlib import Path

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


def build_supercar_analysis() -> AnalysisResult:
    """
    Simulated beat-synced AnalysisResult at 141 BPM for:
    Sơn Tùng M-TP - SUPERCAR (Afro-drill / Hip-hop, 2026).
    Note: Timestamps are beat-grid approximations (1 beat = 60/141 = 0.4255s)
    since no local .mp3/.wav audio file is provided.
    """
    bpm = 141.0
    beat_sec = 60.0 / bpm
    beat_markers = [round(i * beat_sec, 3) for i in range(64)]

    def make_words(prefix: str, tokens: list[str], start: float, step: float, rms: float, emp_idx: int = -1):
        words = []
        for idx, tok in enumerate(tokens):
            w_start = round(start + idx * step, 3)
            w_end = round(w_start + step * 0.92, 3)
            words.append(
                AnalyzedWord(
                    id=f"{prefix}_w{idx+1}",
                    text=tok,
                    start=w_start,
                    end=w_end,
                    rms_energy=0.95 if idx == emp_idx else rms,
                    emphasis=3 if idx == emp_idx else (2 if rms > 0.75 else 1),
                )
            )
        return words

    lines = [
        AnalyzedLine(
            id="sc_l1",
            text="Áo da, kính đen khiến em mê tít",
            start=0.426,
            end=2.553,
            gap_after_sec=0.2,
            words=make_words("l1", ["Áo", "da,", "kính", "đen", "khiến", "em", "mê", "tít"], 0.426, 0.26, 0.65, emp_idx=7),
        ),
        AnalyzedLine(
            id="sc_l2",
            text="Vít ga, lắc vai, lái theo nhịp beat",
            start=2.75,
            end=4.85,
            gap_after_sec=0.2,
            words=make_words("l2", ["Vít", "ga,", "lắc", "vai,", "lái", "theo", "nhịp", "beat"], 2.75, 0.26, 0.72, emp_idx=1),
        ),
        AnalyzedLine(
            id="sc_l3",
            text="Tiếng bass xé toang bóng đêm, it's lit",
            start=5.05,
            end=7.15,
            gap_after_sec=0.15,
            words=make_words("l3", ["Tiếng", "bass", "xé", "toang", "bóng", "đêm,", "it's", "lit"], 5.05, 0.26, 0.85, emp_idx=1),
        ),
        AnalyzedLine(
            id="sc_l4",
            text="(Tới đê)",
            start=7.3,
            end=8.1,
            is_adlib=True,
            gap_after_sec=0.4,
            words=make_words("l4", ["(Tới", "đê)"], 7.3, 0.38, 0.9, emp_idx=1),
        ),
        AnalyzedLine(
            id="sc_l5",
            text="Move it like a superstar",
            start=8.5,
            end=10.6,
            gap_after_sec=0.15,
            words=make_words("l5", ["Move", "it", "like", "a", "superstar"], 8.5, 0.41, 0.9, emp_idx=4),
        ),
        AnalyzedLine(
            id="sc_l6",
            text="Ride a supercar",
            start=10.75,
            end=12.4,
            gap_after_sec=0.2,
            words=make_words("l6", ["Ride", "a", "supercar"], 10.75, 0.52, 0.95, emp_idx=2),
        ),
        AnalyzedLine(
            id="sc_l7",
            text="Keep riding like a fast car (Ride like a supercar)",
            start=12.6,
            end=16.0,
            gap_after_sec=1.6,
            words=make_words("l7", ["Keep", "riding", "like", "a", "fast", "car"], 12.6, 0.45, 0.88, emp_idx=4),
        ),
        AnalyzedLine(
            id="sc_l8",
            text="(Tới đê, tới đê) Ga lên nữa đi",
            start=17.6,
            end=20.4,
            is_adlib=True,
            gap_after_sec=0.5,
            words=make_words("l8", ["(Tới", "đê,", "tới", "đê)", "Ga", "lên", "nữa", "đi"], 17.6, 0.34, 0.92, emp_idx=4),
        ),
    ]

    return AnalysisResult(
        project_id="supercar_mtp",
        title="SUPERCAR",
        artist="Sơn Tùng M-TP",
        duration_sec=21.5,
        bpm=bpm,
        beat_markers=beat_markers,
        is_duet=False,
        auto_hook=AutoHook(start=8.5, end=16.0, reason="Chorus cao trào Afro-drill 141 BPM"),
        sections=[
            AnalyzedSection(id="sec_intro", type="Intro", start=0.0, end=8.5, mood="hype", energy=0.72),
            AnalyzedSection(id="sec_chorus", type="Chorus", start=8.5, end=17.5, mood="explosive", energy=0.96),
            AnalyzedSection(id="sec_post", type="Drop", start=17.5, end=21.5, mood="party", energy=0.92),
        ],
        lines=lines,
    )


def main() -> None:
    manifest = load_manifest(settings.registry_path)
    analysis = build_supercar_analysis()
    script = direct_timeline(analysis, manifest)

    proj_dir = settings.projects_dir / "supercar_mtp"
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "analysis.json").write_text(analysis.model_dump_json(indent=2), encoding="utf-8")
    (proj_dir / "timeline_script.json").write_text(script.model_dump_json(indent=2), encoding="utf-8")
    ass_path = export_to_ass(script, proj_dir / "output.ass")

    all_words = [w for s in script.sections for ln in s.lines for w in ln.words]
    e3_count = sum(1 for w in all_words if w.emphasis == 3)
    print(f"Project: {script.meta.artist} - {script.meta.title} ({script.meta.bpm} BPM)")
    print(f"Style Pack: {script.global_style.style_pack_id}")
    print(f"Sections: {len(script.sections)} | Total Words: {len(all_words)} | Emphasis-3 Words: {e3_count} ({e3_count/len(all_words)*100:.1f}%)")
    print(f"Generated: {proj_dir / 'timeline_script.json'}")
    print(f"Generated: {ass_path}")


if __name__ == "__main__":
    main()
