from dataclasses import dataclass
from typing import Dict, Literal

PresetId = Literal["hiphop", "ballad", "vlog", "scenery"]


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


VIDEO_PRESETS: Dict[PresetId, VideoPreset] = {
    "hiphop": VideoPreset(
        id="hiphop",
        label="Hip-Hop / Rap / Hype",
        description="Cắt nhanh theo beat (0.7-1.35s), chữ khối Anton lớn + Hollow Poster sau người.",
        min_clip_sec=0.7,
        max_clip_sec=1.35,
        prefer_person=True,
        keep_continuous=False,
        depth_mask=True,
        feather_px=2,
        behind_font="Anton",
        front_font="Be Vietnam Pro",
        behind_style="hollow_poster",
    ),
    "ballad": VideoPreset(
        id="ballad",
        label="Ballad / Chill / Lofi",
        description="Cắt chậm mượt (2.2-4.0s), font Be Vietnam Pro nghiêng mềm mại, trôi nhẹ tinh tế.",
        min_clip_sec=2.2,
        max_clip_sec=4.0,
        prefer_person=True,
        keep_continuous=False,
        depth_mask=True,
        feather_px=4,
        behind_font="Be Vietnam Pro",
        front_font="Be Vietnam Pro",
        behind_style="soft_editorial",
    ),
    "vlog": VideoPreset(
        id="vlog",
        label="Vlog / Podcast / Review",
        description="Giữ mạch video người nói liên tục, tách nền chèn từ khóa lớn sau lưng + phụ đề sạch.",
        min_clip_sec=4.0,
        max_clip_sec=8.0,
        prefer_person=True,
        keep_continuous=True,
        depth_mask=True,
        feather_px=2,
        behind_font="Anton",
        front_font="Be Vietnam Pro",
        behind_style="clean_keyword",
    ),
    "scenery": VideoPreset(
        id="scenery",
        label="Cinematic / Xe / Phong cảnh",
        description="Cắt cảnh đẹp chuyển động mượt (1.4-2.6s), không cần người, chữ Space Grotesk hiện đại.",
        min_clip_sec=1.4,
        max_clip_sec=2.6,
        prefer_person=False,
        keep_continuous=False,
        depth_mask=False,
        feather_px=3,
        behind_font="Space Grotesk",
        front_font="Be Vietnam Pro",
        behind_style="cinematic_overlay",
    ),
}


def get_preset(preset_id: str) -> VideoPreset:
    key = preset_id.strip().lower()
    if key not in VIDEO_PRESETS:
        raise ValueError(f"Unknown preset '{preset_id}'. Valid presets: {list(VIDEO_PRESETS.keys())}")
    return VIDEO_PRESETS[key]  # type: ignore[index]
