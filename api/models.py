"""Pydantic models for the animation pipeline."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ── Enums ──────────────────────────────────────────────────────────────────────


class RenderEngine(str, Enum):
    """Which rendering engine to use."""

    REMOTION = "remotion"
    MANIM = "manim"


class DesignStyle(str, Enum):
    """Visual style preset."""

    MODERN = "modern"
    MINIMAL = "minimal"
    BOLD = "bold"
    ELEGANT = "elegant"
    NEON = "neon"
    CORPORATE = "corporate"


class AspectRatio(str, Enum):
    """Output aspect ratio."""

    LANDSCAPE = "16:9"
    PORTRAIT = "9:16"
    SQUARE = "1:1"


class JobStatus(str, Enum):
    """Job processing stages."""

    QUEUED = "queued"
    ANALYZING = "analyzing"
    GENERATING_IMAGES = "generating_images"
    GENERATING_CODE = "generating_code"
    RENDERING = "rendering"
    SELECTING_SFX = "selecting_sfx"
    MIXING_AUDIO = "mixing_audio"
    MUXING = "muxing"
    COMPLETE = "complete"
    ERROR = "error"


class MotionType(str, Enum):
    """Classification of the motion design type."""

    LOGO_REVEAL = "logo_reveal"
    TYPOGRAPHY = "typography"
    SHAPE_ANIMATION = "shape_animation"
    SOCIAL_MEDIA = "social_media"
    EXPLAINER = "explainer"
    DATA_VIZ = "data_viz"
    TRANSITION = "transition"
    TITLE_CARD = "title_card"
    LOWER_THIRD = "lower_third"
    ABSTRACT = "abstract"


class SFXCategory(str, Enum):
    """Sound effect categories."""

    WHOOSH = "whoosh"
    IMPACT = "impact"
    TRANSITION = "transition"
    RISER = "riser"
    CLICK = "click"
    BOOM = "boom"
    SPARKLE = "sparkle"
    POP = "pop"
    AMBIENT = "ambient"
    NOTIFICATION = "notification"
    TYPING = "typing"
    REVERSE = "reverse"


class SFXIntensity(str, Enum):
    """Sound effect intensity level."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AnimationEvent(str, Enum):
    """Types of animation events that trigger SFX."""

    FLY_IN = "fly_in"
    FLY_OUT = "fly_out"
    POP_IN = "pop_in"
    SCALE_UP = "scale_up"
    SCALE_DOWN = "scale_down"
    FADE_IN = "fade_in"
    FADE_OUT = "fade_out"
    SLIDE_IN = "slide_in"
    SLIDE_OUT = "slide_out"
    SCENE_TRANSITION = "scene_transition"
    TEXT_REVEAL = "text_reveal"
    TEXT_TYPEWRITER = "text_typewriter"
    LOGO_REVEAL = "logo_reveal"
    EMPHASIS = "emphasis"
    BOUNCE = "bounce"
    ROTATE = "rotate"
    MORPH = "morph"
    DRAW = "draw"
    PARTICLE_BURST = "particle_burst"
    BACKGROUND_LOOP = "background_loop"


# ── SFX Models ─────────────────────────────────────────────────────────────────


class SFXEntry(BaseModel):
    """A single sound effect in the catalog."""

    id: str
    file: str
    category: SFXCategory
    tags: list[str] = Field(default_factory=list)
    duration_ms: int
    intensity: SFXIntensity = SFXIntensity.MEDIUM
    energy: str = "neutral"  # rising, falling, sustained, neutral
    license: str = "CC0"
    source: str = "freesound"
    source_id: str = ""
    description: str = ""


class SFXCue(BaseModel):
    """A sound effect cue in the scene plan."""

    event: AnimationEvent
    timestamp_s: float
    duration_s: float | None = None
    intensity: SFXIntensity = SFXIntensity.MEDIUM
    description: str = ""


class SFXPlacement(BaseModel):
    """A resolved SFX placement (after selection from catalog)."""

    sfx_id: str
    file: str
    start_ms: int
    volume: float = 0.8  # 0.0 to 1.0
    fade_in_ms: int = 30
    fade_out_ms: int = 50


# ── Scene Plan Models ──────────────────────────────────────────────────────────


class SceneElement(BaseModel):
    """An individual element within a scene."""

    type: str  # text, shape, image, logo, particle, chart_bar, etc.
    content: str = ""
    animation: str = ""  # fly_in_left, pop_in, typewriter, etc.
    start_s: float = 0.0
    duration_s: float = 1.0
    properties: dict[str, Any] = Field(default_factory=dict)


class Scene(BaseModel):
    """A single scene in the animation."""

    id: str
    duration_s: float
    elements: list[SceneElement] = Field(default_factory=list)
    sfx_cues: list[SFXCue] = Field(default_factory=list)
    transition: str = "none"  # cut, fade, wipe, morph, zoom
    background: str = "#000000"


class ScenePlan(BaseModel):
    """The full structured plan for a motion design."""

    engine: RenderEngine
    motion_type: MotionType
    scenes: list[Scene] = Field(default_factory=list)
    total_duration_s: float = 10.0
    palette: list[str] = Field(default_factory=lambda: ["#1a1a2e", "#16213e", "#0f3460", "#e94560"])
    fonts: list[str] = Field(default_factory=lambda: ["Inter", "Playfair Display"])
    style: DesignStyle = DesignStyle.MODERN
    mood: str = "energetic"
    width: int = 1920
    height: int = 1080
    fps: int = 30


# ── API Request/Response Models ────────────────────────────────────────────────


class GenerateRequest(BaseModel):
    """Request body for /generate endpoint."""

    prompt: str = Field(..., min_length=5, max_length=2000)
    duration: float = Field(default=10.0, ge=3.0, le=60.0)
    style: DesignStyle = DesignStyle.MODERN
    aspect_ratio: AspectRatio = AspectRatio.LANDSCAPE
    include_sfx: bool = True
    uploaded_assets: list[str] = Field(
        default_factory=list,
        description="Paths to uploaded asset images.",
    )
    brand_colors: list[str] = Field(
        default_factory=list,
        description="Brand colors extracted from assets or specified by user (hex values).",
    )
    # User library integrations
    style_id: str | None = Field(
        default=None,
        description="ID of a saved style preset to apply to this generation.",
    )
    library_image_ids: list[str] = Field(
        default_factory=list,
        description="IDs of images from the user's library to include in the animation.",
    )


class RefineRequest(BaseModel):
    """Request body for /refine endpoint."""

    feedback: str = Field(..., min_length=5, max_length=1000)


class JobResponse(BaseModel):
    """Response from /generate endpoint."""

    job_id: str
    status: JobStatus
    message: str = ""


class JobStatusResponse(BaseModel):
    """Response from /status endpoint."""

    job_id: str
    status: JobStatus
    progress: float = 0.0  # 0.0 to 1.0
    message: str = ""
    created_at: datetime | None = None
    completed_at: datetime | None = None
    error: str | None = None


class UploadAssetResponse(BaseModel):
    """Response from /upload-asset endpoint."""

    filename: str
    path: str
    extracted_colors: list[str] = Field(default_factory=list)
    suggested_theme: dict[str, str] = Field(default_factory=dict)
    message: str = "Asset uploaded successfully"


class SFXUploadResponse(BaseModel):
    """Response from /sfx/upload endpoint."""

    id: str
    filename: str
    category: SFXCategory
    duration_ms: int
    message: str = "Sound effect uploaded successfully"


# ── Job State (stored in Redis) ────────────────────────────────────────────────


class JobState(BaseModel):
    """Full state of a generation job, persisted to Redis."""

    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: JobStatus = JobStatus.QUEUED
    progress: float = 0.0
    message: str = ""

    # Request
    prompt: str = ""
    duration: float = 10.0
    style: DesignStyle = DesignStyle.MODERN
    aspect_ratio: AspectRatio = AspectRatio.LANDSCAPE
    include_sfx: bool = True

    # Generated artifacts
    scene_plan: ScenePlan | None = None
    manifest: Any | None = None  # VideoManifest stored as dict
    generated_code: str = ""
    engine_used: RenderEngine | None = None

    # Uploaded assets & brand
    uploaded_assets: list[str] = Field(default_factory=list)
    brand_colors: list[str] = Field(default_factory=list)

    # User library / style preset applied
    style_id: str | None = None
    library_image_ids: list[str] = Field(default_factory=list)

    # File paths
    video_path: str = ""
    audio_path: str = ""
    output_path: str = ""

    # SFX selections
    sfx_placements: list[SFXPlacement] = Field(default_factory=list)

    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None
    error: str | None = None
    retry_count: int = 0

    # For refinement
    previous_code: str = ""
    refinement_feedback: str = ""
