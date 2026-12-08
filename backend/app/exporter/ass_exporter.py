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
