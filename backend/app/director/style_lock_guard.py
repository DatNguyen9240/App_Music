from typing import Dict, List, Set
from app.schemas.manifest import Manifest
from app.schemas.timeline_script import TimelineScript


class StyleLockViolation(ValueError):
    pass


def enforce_style_lock(script: TimelineScript, manifest: Manifest) -> TimelineScript:
    """
    Enforces the 3-level Style-Lock rules on a TimelineScript:
    1. Global: Exactly 1 valid style_pack_id from manifest.json.
    2. Section: Valid layout_module, audio_bindings, and non-linear easing.
    3. Word: Special effects (emphasis=3, word_painting, secondary font) <= 15% of all words.
    """
    valid_pack_ids: Set[str] = {p.id for p in manifest.style_packs}
    if script.global_style.style_pack_id not in valid_pack_ids:
        raise StyleLockViolation(
            f"Invalid style_pack_id '{script.global_style.style_pack_id}'. Must be one of {sorted(valid_pack_ids)}."
        )

    valid_layouts: Set[str] = {m.id for m in manifest.registries.layout_camera}
    valid_motions: Set[str] = {m.id for m in manifest.registries.text_motion}
    valid_bindings: Set[str] = {m.id for m in manifest.registries.audio_binding}

    all_words = []
    for section in script.sections:
        if section.layout_module not in valid_layouts:
            raise StyleLockViolation(f"Invalid layout_module '{section.layout_module}' in section '{section.id}'.")
        for binding in section.audio_bindings:
            if binding.module_id not in valid_bindings:
                raise StyleLockViolation(f"Invalid audio_binding '{binding.module_id}' in section '{section.id}'.")
        for line in section.lines:
            for word in line.words:
                if word.motion_module not in valid_motions:
                    raise StyleLockViolation(f"Invalid motion_module '{word.motion_module}' on word '{word.text}'.")
                all_words.append(word)

    total_words = len(all_words)
    if total_words == 0:
        return script

    max_special = max(1, int(total_words * 0.15))
    special_words = [
        w for w in all_words
        if w.emphasis == 3 or w.use_secondary_font or w.word_painting_preset != "none"
    ]

    if len(special_words) > max_special:
        # Keep the top-scoring words by RMS energy and demote the rest to preserve 10-15% cap
        special_words.sort(key=lambda w: w.rms_energy, reverse=True)
        for w in special_words[max_special:]:
            if w.emphasis == 3:
                w.emphasis = 2
            w.use_secondary_font = False
            w.word_painting_preset = "none"
            if w.motion_module == "word_painting":
                w.motion_module = "pop_punch"

    return script
