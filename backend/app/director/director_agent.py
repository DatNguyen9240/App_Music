import json
from pathlib import Path
from typing import Dict, List

from app.director.style_lock_guard import enforce_style_lock
from app.schemas.analysis import AnalysisResult
from app.schemas.manifest import Manifest
from app.schemas.timeline_script import (
    AudioBindingItem,
    AudioTimeline,
    AutoHookScript,
    BackgroundConfig,
    ExportConfig,
    GlobalStyle,
    LineScript,
    MetaConfig,
    PostProcessingConfig,
    SectionScript,
    TimelineScript,
    WordScript,
)

WORD_PAINTING_KEYWORDS: Dict[str, str] = {
    "rơi": "gravity_fall",
    "chìm": "gravity_fall",
    "rớt": "gravity_fall",
    "bay": "float_drift",
    "trôi": "float_drift",
    "lơ": "float_drift",
    "vỡ": "shatter_dust",
    "tan": "shatter_dust",
    "nát": "shatter_dust",
    "băng": "freeze_frost",
    "lạnh": "freeze_frost",
    "đông": "freeze_frost",
}


def load_manifest(manifest_path: Path) -> Manifest:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return Manifest.model_validate(data)


def _pick_style_pack_id(analysis: AnalysisResult) -> str:
    if analysis.bpm >= 118:
        return "neon_kinetic_rap"
    if analysis.bpm <= 85:
        return "velvet_ballad"
    return "editorial_monochrome"


def _pick_easing(section_type: str, bpm: float) -> str:
    if section_type in ("Drop", "Chorus") and bpm >= 115:
        return "Expo.out"
    if section_type in ("Intro", "Outro") or bpm <= 85:
        return "Cubic.inOut"
    return "Spring.bpm"


def direct_timeline(analysis: AnalysisResult, manifest: Manifest) -> TimelineScript:
    """
    AI Director Engine:
    Generates a style-locked TimelineScript from AnalysisResult + Manifest.
    Uses semantic + audio energy heuristics as deterministic baseline (LLM-ready).
    """
    style_pack_id = _pick_style_pack_id(analysis)
    style_pack = next(p for p in manifest.style_packs if p.id == style_pack_id)

    sections_out: List[SectionScript] = []
    for sec in analysis.sections:
        sec_lines = [
            ln for ln in analysis.lines
            if ln.start >= sec.start - 0.05 and ln.end <= sec.end + 0.05
        ]
        is_high_energy = sec.type in ("Chorus", "Drop")
        easing = _pick_easing(sec.type, analysis.bpm)
        layout_module = "center_hero" if sec.type == "Drop" else (
            "duet_left_right" if analysis.is_duet else "apple_music_scroll"
        )

        bindings = [AudioBindingItem(module_id="vocal_to_variable_font", strength=0.7 if is_high_energy else 0.4)]
        if is_high_energy:
            bindings.append(AudioBindingItem(module_id="bass_to_shake", strength=0.65))
            bindings.append(AudioBindingItem(module_id="vocal_to_glow", strength=0.75))

        lines_out: List[LineScript] = []
        for ln in sec_lines:
            words_out: List[WordScript] = []
            for w in ln.words:
                clean = w.text.lower().strip(".,!?\"'")
                painting = WORD_PAINTING_KEYWORDS.get(clean, "none")
                duration = max(0.05, w.end - w.start)

                if painting != "none":
                    motion = "word_painting"
                elif duration < 0.2 or analysis.bpm >= 120:
                    motion = "pop_punch"
                elif sec.type in ("Intro", "Outro") or analysis.bpm <= 85:
                    motion = "fade_drift"
                else:
                    motion = "karaoke_fill"

                is_key = w.emphasis == 3 or painting != "none"
                words_out.append(
                    WordScript(
                        id=w.id,
                        text=w.text,
                        start=w.start,
                        end=w.end,
                        anticipation_ms=70,
                        rms_energy=w.rms_energy,
                        pitch_hz=w.pitch_hz,
                        emphasis=3 if is_key else w.emphasis,
                        use_secondary_font=is_key,
                        motion_module=motion,
                        word_painting_preset=painting,  # type: ignore[arg-type]
                    )
                )

            lines_out.append(
                LineScript(
                    id=ln.id,
                    start=ln.start,
                    end=ln.end,
                    text=ln.text,
                    speaker=ln.speaker,
                    is_adlib=ln.is_adlib,
                    gap_after_sec=ln.gap_after_sec,
                    words=words_out,
                )
            )

        sections_out.append(
            SectionScript(
                id=sec.id,
                type=sec.type,
                start=sec.start,
                end=sec.end,
                mood=sec.mood,
                intensity=0.9 if is_high_energy else 0.5,
                easing=easing,  # type: ignore[arg-type]
                layout_module=layout_module,  # type: ignore[arg-type]
                audio_bindings=bindings,
                lines=lines_out,
            )
        )

    script = TimelineScript(
        meta=MetaConfig(
            project_id=analysis.project_id,
            title=analysis.title,
            artist=analysis.artist,
            duration_sec=analysis.duration_sec,
            bpm=analysis.bpm,
            language="vi",
            is_duet=analysis.is_duet,
            auto_hook=AutoHookScript(
                start=analysis.auto_hook.start,
                end=analysis.auto_hook.end,
                reason=analysis.auto_hook.reason,
            ) if analysis.auto_hook else None,
        ),
        global_style=GlobalStyle(
            style_pack_id=style_pack.id,
            background=BackgroundConfig(
                module_id=style_pack.default_bg,  # type: ignore[arg-type]
                params={"palette": style_pack.palette, "swirl_speed_bpm_mult": 1.0},
            ),
            post_processing=PostProcessingConfig(
                motion_blur=0.35,
                film_grain=0.22,
                halation=0.32,
                chromatic_aberration=0.15,
                vhs_glitch=0.0,
            ),
        ),
        audio_timeline=AudioTimeline(beat_markers=analysis.beat_markers),
        sections=sections_out,
        export_config=ExportConfig(aspect_ratios=["9:16", "16:9", "1:1"], fps=60, seamless_loop=True),
    )

    return enforce_style_lock(script, manifest)
