from pathlib import Path
from typing import List
from app.schemas.timeline_script import TimelineScript


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def export_to_ass(script: TimelineScript, output_path: Path, top_zone: bool = False) -> Path:
    """
    Exports TimelineScript to an Advanced SubStation Alpha (.ass) file
    with kinetic typography animations: zoom-in/out, scale overshoot,
    big/small emphasis contrast, tilt (\\frz), glow (\\be), and karaoke (\\k).
    """
    align = 8 if top_zone else 5
    margin_v = 340 if top_zone else 260
    header = "\n".join([
        "[Script Info]",
        f"Title: {script.meta.title}",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,Be Vietnam Pro,66,&H00FFFFFF,&H009CA3AF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,4,2,{align},90,90,{margin_v},1",
        f"Style: Hero,Be Vietnam Pro,78,&H003B3BFF,&H00D8D8E0,&H00000000,&H64000000,-1,0,0,0,100,100,2,0,1,5,2,{align},90,90,{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

    events: List[str] = []
    for sec_idx, section in enumerate(script.sections):
        is_high = section.type in ("Chorus", "Drop")
        for ln_idx, line in enumerate(section.lines):
            start_str = _fmt_ass_time(line.start)
            end_str = _fmt_ass_time(line.end)
            line_dur_ms = max(200, int(round((line.end - line.start) * 1000)))

            # Line-level kinetic camera zoom / pop-in entrance + exit
            if is_high or section.layout_module in ("center_hero", "camera_3d_fly"):
                # Punchy zoom-in overshoot (132% -> 100%) + slow zoom drift to 112%
                tilt = -3 if ln_idx % 2 == 0 else 3
                line_prefix = (
                    f"{{\\fad(60,90)\\fscx132\\fscy132\\frz{tilt}"
                    f"\\t(0,110,0.4,\\fscx100\\fscy100\\frz0)"
                    f"\\t(110,{line_dur_ms},\\fscx112\\fscy112)}}"
                )
            else:
                # Smooth drift zoom (92% -> 104%)
                line_prefix = (
                    f"{{\\fad(140,160)\\fscx92\\fscy92"
                    f"\\t(0,{line_dur_ms},0.6,\\fscx104\\fscy104)}}"
                )

            karaoke_parts: List[str] = []
            offset_ms = 0
            for w_idx, w in enumerate(line.words):
                dur_ms = max(50, int(round((w.end - w.start) * 1000)))
                dur_cs = max(5, dur_ms // 10)
                t0 = offset_ms
                t_peak = t0 + min(90, dur_ms // 2)
                t1 = t0 + dur_ms

                if w.emphasis == 3:
                    # Key word: Big pop (148% -> 128%), Neon Cyan/Pink alternating, glow + slight tilt
                    color_tag = "\\1c&H00F0FF&" if (w_idx + sec_idx) % 2 == 0 else "\\1c&H852AFF&"
                    w_tilt = -4 if w_idx % 2 == 0 else 4
                    extra = "\\fsp8" if w.word_painting_preset == "shatter_dust" else ""
                    karaoke_parts.append(
                        f"{{\\k{dur_cs}\\be2{color_tag}\\fscx95\\fscy95"
                        f"\\t({t0},{t_peak},0.4,\\fscx148\\fscy148\\frz{w_tilt}{extra})"
                        f"\\t({t_peak},{t1},0.7,\\fscx128\\fscy128\\frz0)}}"
                        f"{w.text}"
                        f"{{\\r}}"
                    )
                elif w.emphasis == 2:
                    # Medium word: snappy bounce (118% -> 105%)
                    karaoke_parts.append(
                        f"{{\\k{dur_cs}\\be1\\fscx100\\fscy100"
                        f"\\t({t0},{t_peak},0.5,\\fscx118\\fscy118)"
                        f"\\t({t_peak},{t1},\\fscx105\\fscy105)}}"
                        f"{w.text}"
                        f"{{\\r}}"
                    )
                else:
                    # Normal word: smaller subtle scale (88% -> 94%) for size contrast
                    karaoke_parts.append(
                        f"{{\\k{dur_cs}\\fscx88\\fscy88"
                        f"\\t({t0},{t1},\\fscx94\\fscy94)}}"
                        f"{w.text}"
                        f"{{\\r}}"
                    )

                offset_ms += dur_ms

            text_payload = line_prefix + " ".join(karaoke_parts)
            style_name = "Hero" if (is_high and line.is_adlib) or section.layout_module == "center_hero" else "Default"
            events.append(f"Dialogue: 0,{start_str},{end_str},{style_name},{line.speaker},0,0,0,,{text_payload}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(header + "\n" + "\n".join(events) + "\n", encoding="utf-8")
    return output_path


def export_split_ass(
    script: TimelineScript,
    behind_ass_path: Path,
    front_ass_path: Path,
    behind_mode: str = "auto",
) -> tuple[Path, Path]:
    """
    Exports TimelineScript into two synchronized ASS subtitle files for 4-layer
    modern kinetic depth compositing:
      1. behind_ass_path: Cycles modern CapCut/AE-style effects BEHIND the person:
         - RGB Chromatic Glitch Slam (3-layer Cyan/Pink/White split)
         - Hollow Echo Stack (Solid hero + hollow outline ghost echoes)
         - 3D Perspective Flip & Slant (\\frx/\\fry/\\fax)
         - Blur Focus-Pull + Expanding Tracking (\\blur + \\fsp)
      2. front_ass_path: Playful modern foreground captions IN FRONT of the person:
         - Baseline Clip-Mask Wipe (\\clip + \\move)
         - Mixed Bold/Italic Serif emphasis + Neon Box Highlight
         - Tilted bounce & per-word dynamic scale/color contrast
    """
    behind_header = "\n".join([
        "[Script Info]",
        f"Title: {script.meta.title} (Behind Subject - Modern Kinetic)",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: BehindHero,Anton,220,&H00FFFFFF,&H00FFFFFF,&H70000000,&H90000000,0,0,0,0,100,100,6,0,1,2.0,8,5,50,50,120,1",
        "Style: BehindAccent,Anton,220,&H00FFFFFF,&H00FFFFFF,&H70000000,&H90000000,0,0,0,0,100,100,6,0,1,2.0,8,5,50,50,120,1",
        "Style: BehindHollow,Anton,220,&HFF000000,&H00FFFFFF,&H00FFFFFF,&H00000000,0,0,0,0,100,100,6,0,1,3.5,0,5,50,50,120,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

    front_header = "\n".join([
        "[Script Info]",
        f"Title: {script.meta.title} (Front Subject - Modern Kinetic)",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: FrontCaption,Be Vietnam Pro,64,&H00FFFFFF,&H80D4D4D8,&H90000000,&HB0000000,-1,0,0,0,100,100,1,0,1,2.5,4,2,70,70,290,1",
        "Style: FrontHighlight,Be Vietnam Pro,66,&H00FFFFFF,&H80D4D4D8,&H90000000,&HB0000000,-1,0,0,0,100,100,1,0,1,2.5,4,2,70,70,290,1",
        "Style: FrontEditorial,Be Vietnam Pro,66,&H00FFFFFF,&H80D4D4D8,&H90000000,&HB0000000,-1,0,0,0,100,100,1,0,1,2.5,4,2,70,70,290,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

    behind_events: List[str] = []
    front_events: List[str] = []

    for sec_idx, section in enumerate(script.sections):
        sec_type = section.type
        is_drop_or_chorus = sec_type in ("Chorus", "Drop") or section.intensity >= 0.8

        for ln_idx, line in enumerate(section.lines):
            start_str = _fmt_ass_time(line.start)
            end_str = _fmt_ass_time(line.end)
            dur_ms = max(250, int(round((line.end - line.start) * 1000)))

            # --- 1. BEHIND SUBJECT LAYER (Cohesive, steady Hip-Hop poster typography) ---
            key_words = [w for w in line.words if w.emphasis >= 2]
            peak_words = [w for w in line.words if w.emphasis == 3]

            show_behind = False
            if behind_mode == "all":
                show_behind = True
            elif behind_mode == "auto":
                if is_drop_or_chorus and (len(key_words) > 0 or ln_idx % 2 == 0):
                    show_behind = True
                elif len(peak_words) > 0:
                    show_behind = True

            if show_behind:
                # Pick meaningful ending/peak words rather than awkwardly cutting off the first 2 words
                if peak_words:
                    hero_text = " ".join(w.text for w in peak_words[-2:]).upper()
                elif len(line.words) <= 3:
                    hero_text = line.text.upper()
                else:
                    hero_text = " ".join(w.text for w in line.words[-2:]).upper()

                char_len = len(hero_text)
                if char_len <= 6:
                    base_fs = 290
                elif char_len <= 10:
                    base_fs = 232
                elif char_len <= 14:
                    base_fs = 182
                else:
                    base_fs = 152

                cy = 460
                # Distinct, striking hollow + solid poster typography
                if is_drop_or_chorus and ln_idx % 2 == 0:
                    # 3-row kinetic poster wall: Hollow slides from Left + Solid Center + Hollow slides from Right
                    echo_gap = int(base_fs * 0.90)
                    top_echo = (
                        f"{{\\q2\\fs{base_fs}\\fad(80,140)\\3c&HFFFFFF&\\bord3.5\\alpha&H22&"
                        f"\\move(400,{cy - echo_gap},540,{cy - echo_gap},0,220)}}"
                    )
                    bot_echo = (
                        f"{{\\q2\\fs{base_fs}\\fad(80,140)\\3c&HFFFFFF&\\bord3.5\\alpha&H22&"
                        f"\\move(680,{cy + echo_gap},540,{cy + echo_gap},0,220)}}"
                    )
                    core_tag = (
                        f"{{\\q2\\fs{base_fs}\\fad(60,130)\\1c&HFFFFFF&\\pos(540,{cy})"
                        f"\\fscx116\\fscy116\\t(0,190,0.38,\\fscx100\\fscy100)"
                        f"\\t(190,{dur_ms},\\fscx105\\fscy105)}}"
                    )
                    behind_events.append(f"Dialogue: 0,{start_str},{end_str},BehindHollow,{line.speaker},0,0,0,,{top_echo}{hero_text}")
                    behind_events.append(f"Dialogue: 0,{start_str},{end_str},BehindHollow,{line.speaker},0,0,0,,{bot_echo}{hero_text}")
                    behind_events.append(f"Dialogue: 1,{start_str},{end_str},BehindHero,{line.speaker},0,0,0,,{core_tag}{hero_text}")
                else:
                    # Crisp architectural hollow offset shadow (zero letter collision)
                    bg_hollow = (
                        f"{{\\q2\\fs{base_fs}\\fad(90,150)\\3c&HFFFFFF&\\bord3.5\\alpha&H30&"
                        f"\\move(540,{cy},554,{cy + 16},0,220)}}"
                    )
                    core_tag = (
                        f"{{\\q2\\fs{base_fs}\\fad(70,140)\\1c&HFFFFFF&\\pos(540,{cy})"
                        f"\\fsp14\\fscx108\\fscy108"
                        f"\\t(0,220,0.45,\\fsp6\\fscx100\\fscy100)"
                        f"\\t(220,{dur_ms},\\fscx104\\fscy104)}}"
                    )
                    behind_events.append(f"Dialogue: 0,{start_str},{end_str},BehindHollow,{line.speaker},0,0,0,,{bg_hollow}{hero_text}")
                    behind_events.append(f"Dialogue: 1,{start_str},{end_str},BehindHero,{line.speaker},0,0,0,,{core_tag}{hero_text}")

            # --- 2. FRONT OF SUBJECT LAYER (Smooth phrase sweep, NO per-word jumping) ---
            f_anim = (
                f"{{\\clip(40,1420,1040,1740)\\move(540,1645,540,1590,0,180)\\fad(80,120)}}"
            )

            # Smooth continuous karaoke fill (\kf) in unified White/Silver (no rainbow word jumping)
            karaoke_parts: List[str] = []
            for w in line.words:
                w_dur_ms = max(60, int(round((w.end - w.start) * 1000)))
                w_dur_cs = max(6, w_dur_ms // 10)
                karaoke_parts.append(f"{{\\kf{w_dur_cs}}}{w.text}")

            f_style = "FrontHighlight" if is_drop_or_chorus else "FrontCaption"
            front_events.append(
                f"Dialogue: 0,{start_str},{end_str},{f_style},{line.speaker},0,0,0,,{f_anim}{' '.join(karaoke_parts)}"
            )

    behind_ass_path.parent.mkdir(parents=True, exist_ok=True)
    front_ass_path.parent.mkdir(parents=True, exist_ok=True)
    behind_ass_path.write_text(behind_header + "\n" + "\n".join(behind_events) + "\n", encoding="utf-8")
    front_ass_path.write_text(front_header + "\n" + "\n".join(front_events) + "\n", encoding="utf-8")
    return behind_ass_path, front_ass_path
