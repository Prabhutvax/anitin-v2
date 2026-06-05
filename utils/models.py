"""
utils/models.py — All shared data models.
Every agent communicates through these types.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional, Literal
from enum import Enum


# ─────────────────────────────────────────────────────────────────────────────
# SOURCE ADAPTER MODELS
# ─────────────────────────────────────────────────────────────────────────────

class SourceType(str, Enum):
    NEWS = "news"
    YOUTUBE_SENTIMENT = "youtube_sentiment"
    QUORA = "quora"        # future


@dataclass
class ResearchDocument:
    title: str
    content: str
    engagement_score: float        # 0.0 – 1.0
    source: SourceType
    source_url: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[str] = None
    metadata: dict = field(default_factory=dict)


@dataclass
class ResearchBundle:
    topic: str
    source_type: SourceType
    documents: list[ResearchDocument]
    fetched_at: str = ""


# ─────────────────────────────────────────────────────────────────────────────
# SCRIPT MODELS
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ScriptOutput:
    topic: str
    script: str
    word_count: int
    estimated_duration: float      # seconds
    source_type: SourceType


# ─────────────────────────────────────────────────────────────────────────────
# SCENE PLAN MODELS
# ─────────────────────────────────────────────────────────────────────────────

class Emphasis(str, Enum):
    ZOOM_IN    = "zoom_in"
    ZOOM_OUT   = "zoom_out"
    PAN_LEFT   = "pan_left"
    PAN_RIGHT  = "pan_right"
    STATIC     = "static"
    KEN_BURNS  = "ken_burns"


class Transition(str, Enum):
    CUT            = "cut"
    FADE           = "fade"
    CROSS_DISSOLVE = "cross_dissolve"


class VisualType(str, Enum):
    IMAGE      = "image"
    VIDEO_CLIP = "video_clip"


@dataclass
class Scene:
    scene_number: int
    script_segment: str
    duration_seconds: float
    visual_prompt: str
    visual_type: VisualType
    emphasis: Emphasis
    transition_in: Transition
    subtitle_style: Literal["bold", "highlight", "normal"]
    emotional_tone: str
    search_keywords: list[str]


@dataclass
class ScenePlan:
    topic: str
    total_duration: float
    scene_count: int
    scenes: list[Scene]
    background_music_mood: str = "upbeat"
    color_palette_hint: str = "vibrant"


# ─────────────────────────────────────────────────────────────────────────────
# VISUAL MODELS
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class VisualAsset:
    scene_number: int
    local_path: str
    asset_type: VisualType
    width: int
    height: int
    source: str                    # 'pexels' | 'pixabay' | 'fallback' etc.
    duration_needed: float


@dataclass
class VisualBundle:
    scene_count: int
    assets: list[VisualAsset]

    def get_asset(self, scene_number: int) -> Optional[VisualAsset]:
        for a in self.assets:
            if a.scene_number == scene_number:
                return a
        return None


# ─────────────────────────────────────────────────────────────────────────────
# VOICE MODELS
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class WordTiming:
    word: str
    start: float                   # seconds
    duration: float                # seconds


@dataclass
class VoiceOutput:
    audio_path: str
    word_timings: list[WordTiming]
    total_duration: float


# ─────────────────────────────────────────────────────────────────────────────
# SUBTITLE MODELS
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class SubtitleLine:
    words: list[str]
    word_timings: list[WordTiming]
    start_time: float
    end_time: float
    full_text: str


@dataclass
class SubtitleStyle:
    font_size: int = 72
    font_color: tuple = (255, 255, 255)
    stroke_color: tuple = (0, 0, 0)
    stroke_width: int = 3
    highlight_color: tuple = (255, 220, 0)
    bg_opacity: float = 0.0


@dataclass
class SubtitleOutput:
    lines: list[SubtitleLine]
    style: SubtitleStyle


# ─────────────────────────────────────────────────────────────────────────────
# VIDEO OUTPUT MODELS
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class VideoOutput:
    output_path: str
    duration: float
    resolution: str
    file_size_mb: float
