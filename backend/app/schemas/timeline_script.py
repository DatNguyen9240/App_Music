from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class AutoHookScript(BaseModel):
    start: float
    end: float
    reason: str


class MetaConfig(BaseModel):
    project_id: str
    title: str
    artist: str = "Unknown"
    duration_sec: float = Field(ge=0)
    bpm: float = Field(ge=40, le=240)
    language: str = "vi"
    is_duet: bool = False
    is_bilingual: bool = False
    auto_hook: Optional[AutoHookScript] = None


class BackgroundConfig(BaseModel):
    module_id: Literal["fluid_mesh_gradient", "particle_system", "ai_depth_mask"]
    params: Dict[str, Any] = Field(default_factory=dict)


class PostProcessingConfig(BaseModel):
    motion_blur: float = Field(ge=0, le=1, default=0.35)
    film_grain: float = Field(ge=0, le=1, default=0.2)
    halation: float = Field(ge=0, le=1, default=0.3)
    chromatic_aberration: float = Field(ge=0, le=1, default=0.15)
    vhs_glitch: float = Field(ge=0, le=1, default=0.0)


class VietnameseMetricsConfig(BaseModel):
    mask_padding_top_ratio: float = 0.25
    mask_padding_bottom_ratio: float = 0.20


class GlobalStyle(BaseModel):
    style_pack_id: str
    background: BackgroundConfig
    post_processing: PostProcessingConfig
    vietnamese_metrics: VietnameseMetricsConfig = Field(default_factory=VietnameseMetricsConfig)


class AudioTimeline(BaseModel):
    beat_markers: List[float]


class AudioBindingItem(BaseModel):
    module_id: Literal["bass_to_shake", "vocal_to_glow", "vocal_to_variable_font"]
    strength: float = Field(ge=0, le=1, default=0.6)


class WordScript(BaseModel):
    id: str
    text: str
    start: float
    end: float
    anticipation_ms: int = Field(ge=50, le=100, default=70)
    rms_energy: float = Field(ge=0, le=1, default=0.5)
    pitch_hz: float = Field(ge=0, default=0.0)
    emphasis: Literal[1, 2, 3] = 1
    use_secondary_font: bool = False
    motion_module: Literal["pop_punch", "fade_drift", "karaoke_fill", "word_painting"] = "karaoke_fill"
    word_painting_preset: Literal["none", "gravity_fall", "float_drift", "shatter_dust", "freeze_frost"] = "none"


class LineScript(BaseModel):
    id: str
    start: float
    end: float
    text: str
    phonetic_top: Optional[str] = None
    translation_bottom: Optional[str] = None
    speaker: str = "A"
    is_adlib: bool = False
    gap_after_sec: float = 0.0
    words: List[WordScript]


class SectionScript(BaseModel):
    id: str
    type: Literal["Intro", "Verse", "Chorus", "Drop", "Bridge", "Outro"]
    start: float
    end: float
    mood: str
    intensity: float = Field(ge=0.1, le=1.0, default=0.6)
    easing: Literal["Expo.out", "Back.out", "Cubic.inOut", "Sine.out", "Spring.bpm"]
    layout_module: Literal[
        "center_hero",
        "apple_music_scroll",
        "duet_left_right",
        "adlib_ghost",
        "bilingual_3tier",
        "camera_3d_fly",
    ]
    audio_bindings: List[AudioBindingItem] = Field(default_factory=list)
    lines: List[LineScript]


class SafeZoneMargin(BaseModel):
    top: float = 12
    bottom: float = 20
    left: float = 8
    right: float = 15


class ExportConfig(BaseModel):
    aspect_ratios: List[Literal["9:16", "16:9", "1:1"]] = Field(default_factory=lambda: ["9:16"])
    fps: Literal[30, 60] = 60
    resolution: Literal["1080p", "4K"] = "1080p"
    safe_zone_margin_pct: SafeZoneMargin = Field(default_factory=SafeZoneMargin)
    seamless_loop: bool = True


class TimelineScript(BaseModel):
    meta: MetaConfig
    global_style: GlobalStyle
    audio_timeline: AudioTimeline
    sections: List[SectionScript]
    export_config: ExportConfig = Field(default_factory=ExportConfig)
