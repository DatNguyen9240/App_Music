from dataclasses import dataclass
from typing import Dict, Literal

PresetId = Literal["hiphop", "ballad", "vlog", "scenery"]
ColorGradeId = Literal["none", "dark_moody", "warm_film", "teal_orange", "clean_crisp"]


@dataclass(frozen=True)
class VideoPreset:
    id: PresetId
    label: str
    description: str
    min_clip_sec: float
    max_clip_sec: float
    prefer_person: bool
    keep_continuous: bool
    depth_mask: bool
    feather_px: int
    behind_font: str
    front_font: str
    behind_style: str
    color_grade: ColorGradeId
    beat_flash: bool
    bass_zoom: bool
    speed_ramp: bool


VIDEO_PRESETS: Dict[PresetId, VideoPreset] = {
    "hiphop": VideoPreset(
        id="hiphop",
        label="Hip-Hop / Rap / Hype",
        description="Cắt nhanh theo beat (0.7-1.35s), Beat Flash, Bass Zoom, Speed Ramp, tông Dark Moody + Hollow/Wallpaper.",
        min_clip_sec=0.7,
        max_clip_sec=1.35,
        prefer_person=True,
        keep_continuous=False,
        depth_mask=True,
        feather_px=2,
        behind_font="Anton",
        front_font="Be Vietnam Pro",
        behind_style="kinetic_mix",
        color_grade="dark_moody",
        beat_flash=True,
        bass_zoom=True,
        speed_ramp=True,
    ),
    "ballad": VideoPreset(
        id="ballad",
        label="Ballad / Chill / Lofi",
        description="Cắt chậm mượt (2.2-4.0s), tông Warm Film, chữ Be Vietnam Pro nghiêng mềm mại.",
        min_clip_sec=2.2,
        max_clip_sec=4.0,
        prefer_person=True,
        keep_continuous=False,
        depth_mask=True,
        feather_px=4,
        behind_font="Be Vietnam Pro",
        front_font="Be Vietnam Pro",
        behind_style="soft_editorial",
        color_grade="warm_film",
        beat_flash=False,
        bass_zoom=False,
        speed_ramp=False,
    ),
    "vlog": VideoPreset(
        id="vlog",
        label="Vlog / Podcast / Review",
        description="Giữ mạch video người nói liên tục, thẻ kính mờ (Frosted Pill) + từ khóa lớn sau lưng.",
        min_clip_sec=4.0,
        max_clip_sec=8.0,
        prefer_person=True,
        keep_continuous=True,
        depth_mask=True,
        feather_px=2,
        behind_font="Anton",
        front_font="Be Vietnam Pro",
        behind_style="clean_keyword",
        color_grade="clean_crisp",
        beat_flash=False,
        bass_zoom=False,
        speed_ramp=False,
    ),
    "scenery": VideoPreset(
        id="scenery",
        label="Cinematic / Xe / Phong cảnh",
        description="Cắt cảnh đẹp (1.4-2.6s), tông Teal & Orange, Speed Ramp + Bass Zoom, chữ Space Grotesk.",
        min_clip_sec=1.4,
        max_clip_sec=2.6,
        prefer_person=False,
        keep_continuous=False,
        depth_mask=False,
        feather_px=3,
        behind_font="Space Grotesk",
        front_font="Be Vietnam Pro",
        behind_style="cinematic_overlay",
        color_grade="teal_orange",
        beat_flash=False,
        bass_zoom=True,
        speed_ramp=True,
    ),
}


def get_preset(preset_id: str) -> VideoPreset:
    key = preset_id.strip().lower()
    if key not in VIDEO_PRESETS:
        raise ValueError(f"Unknown preset '{preset_id}'. Valid presets: {list(VIDEO_PRESETS.keys())}")
    return VIDEO_PRESETS[key]  # type: ignore[index]
