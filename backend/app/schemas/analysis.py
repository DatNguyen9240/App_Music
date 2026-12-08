from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class AnalyzedWord(BaseModel):
    id: str
    text: str
    start: float
    end: float
    rms_energy: float = Field(ge=0.0, le=1.0, default=0.5)
    pitch_hz: float = Field(ge=0.0, default=0.0)
    emphasis: Literal[1, 2, 3] = 1
    speaker: str = "A"
    is_adlib: bool = False


class AnalyzedLine(BaseModel):
    id: str
    text: str
    start: float
    end: float
    speaker: str = "A"
    is_adlib: bool = False
    gap_after_sec: float = 0.0
    words: List[AnalyzedWord]


class AnalyzedSection(BaseModel):
    id: str
    type: Literal["Intro", "Verse", "Chorus", "Drop", "Bridge", "Outro"]
    start: float
    end: float
    mood: str = "neutral"
    energy: float = Field(ge=0.0, le=1.0, default=0.5)


class AutoHook(BaseModel):
    start: float
    end: float
    reason: str


class AnalysisResult(BaseModel):
    project_id: str
    title: str
    artist: str = "Unknown"
    duration_sec: float
    bpm: float
    beat_markers: List[float]
    is_duet: bool = False
    auto_hook: Optional[AutoHook] = None
    sections: List[AnalyzedSection]
    lines: List[AnalyzedLine]
