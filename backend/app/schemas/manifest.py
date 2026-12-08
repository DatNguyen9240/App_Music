from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class StylePack(BaseModel):
    id: str
    name: str
    primary_font: str
    secondary_font: str
    default_bg: str
    palette: List[str] = Field(min_length=3, max_length=5)


class ParamSpec(BaseModel):
    type: Literal["number", "string", "boolean", "enum"]
    default: Any
    min: Optional[float] = None
    max: Optional[float] = None
    options: Optional[List[str]] = None


class ModuleSpec(BaseModel):
    id: str
    category: str
    best_for: List[str]
    params_schema: Dict[str, ParamSpec]


class Registries(BaseModel):
    text_motion: List[ModuleSpec]
    layout_camera: List[ModuleSpec]
    background_postfx: List[ModuleSpec]
    audio_binding: List[ModuleSpec]


class Manifest(BaseModel):
    version: str
    style_packs: List[StylePack]
    registries: Registries
