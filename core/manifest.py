"""Manifest — the JSON-based scene description that replaces raw code generation.

Instead of asking the AI to write fragile TSX/Python code, we ask it to output
a structured JSON "manifest" describing WHAT should appear on screen.  A
deterministic renderer then converts the manifest into working Remotion TSX
or Manim Python — with zero syntax errors.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ── Animation Types ────────────────────────────────────────────────────────────


class AnimationType(str, Enum):
    """Pre-built animation presets — the AI picks from these, never invents."""

    # Entrances
    FADE_IN = "fade_in"
    SLIDE_UP = "slide_up"
    SLIDE_DOWN = "slide_down"
    SLIDE_LEFT = "slide_left"
    SLIDE_RIGHT = "slide_right"
    SCALE_IN = "scale_in"
    SPIN_IN = "spin_in"
    POP_IN = "pop_in"
    BOUNCE_IN = "bounce_in"
    TYPEWRITER = "typewriter"
    DRAW_STROKE = "draw_stroke"
    BLUR_IN = "blur_in"
    WIPE_IN = "wipe_in"
    FLIP_IN = "flip_in"
    GROW_FROM_CENTER = "grow_from_center"

    # Exits
    FADE_OUT = "fade_out"
    SLIDE_OUT_UP = "slide_out_up"
    SLIDE_OUT_DOWN = "slide_out_down"
    SLIDE_OUT_LEFT = "slide_out_left"
    SLIDE_OUT_RIGHT = "slide_out_right"
    SCALE_OUT = "scale_out"
    SPIN_OUT = "spin_out"

    # Looping / Sustained
    FLOAT = "float"
    PULSE = "pulse"
    ROTATE_SLOW = "rotate_slow"
    SHIMMER = "shimmer"
    BREATHE = "breathe"

    # Special
    NONE = "none"


class EasingType(str, Enum):
    """Curated easing presets — no linear allowed."""

    EASE_OUT = "ease_out"
    EASE_IN_OUT = "ease_in_out"
    SPRING = "spring"
    SPRING_GENTLE = "spring_gentle"
    BOUNCE = "bounce"
    OVERSHOOT = "overshoot"
    SHARP = "sharp"
    SMOOTH = "smooth"


class ElementType(str, Enum):
    """The kinds of visual elements our engine supports."""

    TEXT = "text"
    IMAGE = "image"
    SHAPE = "shape"
    ICON = "icon"
    CODE_BLOCK = "code_block"
    GRADIENT_BG = "gradient_bg"
    PARTICLE_FIELD = "particle_field"
    DIVIDER = "divider"
    PROGRESS_BAR = "progress_bar"
    CHART_BAR = "chart_bar"
    VIDEO = "video"


class ShapeKind(str, Enum):
    """Supported shape types."""

    CIRCLE = "circle"
    RECTANGLE = "rectangle"
    ROUNDED_RECT = "rounded_rect"
    TRIANGLE = "triangle"
    LINE = "line"
    RING = "ring"
    BLOB = "blob"
    ARROW = "arrow"
    STAR = "star"


class LayoutPosition(str, Enum):
    """Pre-defined layout positions (so AI doesn't need pixel math)."""

    CENTER = "center"
    TOP_CENTER = "top_center"
    BOTTOM_CENTER = "bottom_center"
    LEFT_CENTER = "left_center"
    RIGHT_CENTER = "right_center"
    TOP_LEFT = "top_left"
    TOP_RIGHT = "top_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_RIGHT = "bottom_right"
    CUSTOM = "custom"  # uses explicit x, y


# ── Manifest Element Models ───────────────────────────────────────────────────


class AnimationConfig(BaseModel):
    """Animation settings for an element."""

    enter: AnimationType = AnimationType.FADE_IN
    exit: AnimationType = AnimationType.FADE_OUT
    easing: EasingType = EasingType.SPRING
    enter_duration_frames: int = 20
    exit_duration_frames: int = 15
    delay_frames: int = 0  # stagger delay from parent start
    loop: AnimationType = AnimationType.NONE  # sustained animation


class TextStyle(BaseModel):
    """Typography styling."""

    font_size: int = 48
    font_weight: str = "bold"  # normal, bold, 100-900
    font_family: str = "Inter"  # from curated list
    color: str = "#FFFFFF"
    text_align: str = "center"  # left, center, right
    letter_spacing: float = 0.0
    line_height: float = 1.2
    text_transform: str = "none"  # uppercase, lowercase, capitalize, none
    max_width: int | None = None  # px, for wrapping


class ShapeStyle(BaseModel):
    """Shape styling."""

    kind: ShapeKind = ShapeKind.CIRCLE
    width: int = 200
    height: int = 200
    fill: str = "#3A86FF"
    stroke: str = ""
    stroke_width: int = 0
    border_radius: int = 0
    opacity: float = 1.0
    shadow: str = ""  # none, sm, md, lg, xl
    blur: int = 0
    gradient: str = ""  # e.g. "linear-gradient(135deg, #6366f1, #a78bfa)"


class ImageStyle(BaseModel):
    """Image element styling."""

    src: str = ""  # URL or asset path
    width: int = 400
    height: int = 400
    object_fit: str = "cover"  # cover, contain, fill
    border_radius: int = 0
    shadow: str = ""  # none, sm, md, lg, xl
    border: str = ""  # e.g. "3px solid #fff"
    opacity: float = 1.0


class ManifestElement(BaseModel):
    """A single visual element in the timeline."""

    id: str = ""
    type: ElementType = ElementType.TEXT
    content: str = ""  # text content, image url, code string, etc.

    # Positioning
    position: LayoutPosition = LayoutPosition.CENTER
    x: int = 0  # only used when position == CUSTOM
    y: int = 0
    z_index: int = 0

    # Timing (in frames relative to parent scene start)
    start_frame: int = 0
    duration_frames: int = 60

    # Animation
    animation: AnimationConfig = Field(default_factory=AnimationConfig)

    # Type-specific styles (only the relevant one is used)
    text_style: TextStyle | None = None
    shape_style: ShapeStyle | None = None
    image_style: ImageStyle | None = None

    # Generic overrides
    opacity: float = 1.0
    scale: float = 1.0
    rotation: float = 0.0  # degrees
    extra: dict[str, Any] = Field(default_factory=dict)


# ── Scene & Manifest ──────────────────────────────────────────────────────────


class SceneTransition(str, Enum):
    """Transitions between scenes."""

    CUT = "cut"
    FADE = "fade"
    WIPE_LEFT = "wipe_left"
    WIPE_RIGHT = "wipe_right"
    ZOOM_IN = "zoom_in"
    ZOOM_OUT = "zoom_out"
    SLIDE_LEFT = "slide_left"
    SLIDE_RIGHT = "slide_right"
    MORPH = "morph"


class ManifestScene(BaseModel):
    """A single scene in the video."""

    id: str = "scene_1"
    duration_frames: int = 90  # at 30fps = 3 seconds
    background: str = "#0A0E27"  # solid color or gradient CSS
    elements: list[ManifestElement] = Field(default_factory=list)
    transition_in: SceneTransition = SceneTransition.CUT
    transition_out: SceneTransition = SceneTransition.FADE


class ManifestTheme(BaseModel):
    """Global theme applied to the entire video."""

    background: str = "#0A0E27"
    primary: str = "#3A86FF"
    secondary: str = "#00D4FF"
    accent: str = "#E94560"
    text_color: str = "#FFFFFF"
    text_muted: str = "#94A3B8"
    heading_font: str = "Inter"
    body_font: str = "Inter"
    accent_font: str = "Space Grotesk"


class VideoManifest(BaseModel):
    """The complete video manifest — this is what Gemini outputs.

    The deterministic renderer reads this and produces either Remotion TSX
    or Manim Python with zero chance of syntax errors.
    """

    version: str = "1.0"
    title: str = ""
    description: str = ""
    width: int = 1920
    height: int = 1080
    fps: int = 30
    theme: ManifestTheme = Field(default_factory=ManifestTheme)
    scenes: list[ManifestScene] = Field(default_factory=list)

    # Metadata for the pipeline
    engine_hint: str = "auto"  # auto, remotion, manim
    mood: str = "professional"
    generated_images: list[str] = Field(default_factory=list)  # paths to AI-generated images

    @property
    def total_frames(self) -> int:
        return sum(s.duration_frames for s in self.scenes)

    @property
    def total_duration_s(self) -> float:
        return self.total_frames / self.fps if self.fps > 0 else 0
