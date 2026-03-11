"""Manifest Prompt Analyzer — Generates a VideoManifest (JSON) from user prompts.

This replaces the old prompt_analyzer that asked Gemini for raw code.
Now Gemini only outputs a structured JSON manifest with pre-defined element
types and animation presets. Zero chance of syntax errors in the output.
"""

from __future__ import annotations

import json
import logging
import re

from api.models import AspectRatio, DesignStyle
from core.design_system import get_design_context, PALETTES, FONT_PAIRINGS, STYLE_DEFAULTS
from core.gemini_client import generate_json
from core.manifest import (
    AnimationConfig,
    AnimationType,
    EasingType,
    ElementType,
    ImageStyle,
    LayoutPosition,
    ManifestElement,
    ManifestScene,
    ManifestTheme,
    SceneTransition,
    ShapeKind,
    ShapeStyle,
    TextStyle,
    VideoManifest,
)

logger = logging.getLogger(__name__)

# ── System Prompt for Manifest Generation ──────────────────────────────────────

MANIFEST_SYSTEM_PROMPT = """You are a world-class Motion Design Director. You do NOT write code.
You output a JSON VideoManifest that describes a professional animation.

Your animations must feel like Apple/Stripe marketing videos: clean, snappy, premium.

RULES:
1. Output ONLY valid JSON matching the VideoManifest schema below
2. Use ONLY the pre-defined element types, animation types, and easing presets listed
3. Stagger element entrances — NEVER make everything appear at once
4. Add breathing room between animations (5-10 frame gaps)
5. Use spring or overshoot easing for entrances — NEVER linear
6. End every scene with clean exit animations
7. Set delay_frames on elements to create professional stagger (3-8 frames between items)
8. Total scene durations must add up to the requested video duration
9. Keep text concise — motion design is visual, not a novel
10. Use particle_field or gradient_bg elements for visual depth in backgrounds
11. Respond ONLY the engine_hint as "auto". The backend will decide the engine.

ELEMENT TYPES:
- "text" — Typography with font, size, color, weight. Has text_style.
- "image" — User-uploaded or generated images. Has image_style with src.
- "shape" — Geometric shapes (circle, rectangle, ring, blob, star, arrow, line, triangle). Has shape_style.
- "particle_field" — Ambient floating particles. Props in extra: {count, color, max_size, speed}.
- "gradient_bg" — Animated gradient background. Props in extra: {colors[], angle, animate, speed}.
- "code_block" — Animated code display. Content is the code. Props in extra: {language, font_size}.
- "divider" — Horizontal line separator. Props in extra: {width, thickness, color}.
- "progress_bar" — Animated progress indicator. Props in extra: {progress, width, height, fill_color}.

ANIMATION TYPES (enter):
fade_in, slide_up, slide_down, slide_left, slide_right, scale_in, spin_in, pop_in,
bounce_in, typewriter, draw_stroke, blur_in, wipe_in, flip_in, grow_from_center

ANIMATION TYPES (exit):
fade_out, slide_out_up, slide_out_down, slide_out_left, slide_out_right, scale_out, spin_out

ANIMATION TYPES (loop — sustained animations):
float, pulse, rotate_slow, shimmer, breathe, none

EASING TYPES:
ease_out, ease_in_out, spring, spring_gentle, bounce, overshoot, sharp, smooth

POSITIONS (use these instead of pixel coordinates):
center, top_center, bottom_center, left_center, right_center,
top_left, top_right, bottom_left, bottom_right, custom

SHAPE KINDS:
circle, rectangle, rounded_rect, triangle, line, ring, blob, arrow, star

SCENE TRANSITIONS:
cut, fade, wipe_left, wipe_right, zoom_in, zoom_out, slide_left, slide_right, morph

If images are needed but no URLs provided, set image_style.src to "GENERATE:<description>"
and the backend will generate them via AI.

MOTION DESIGN PRINCIPLES:
- Anticipation: pop_in has a slight scale-down before scale-up (built into the component)
- Follow-through: use spring/overshoot easing so elements overshoot then settle
- Stagger: set delay_frames on grouped elements (first=0, second=5, third=10, etc.)
- Breathing room: start scene elements 10-20 frames after the scene begins
- Visual hierarchy: most important element enters first and is largest
- Secondary motion: add particle_field or shape overlays for depth
- Clean exits: every element should exit before the scene ends"""


# ── Manifest Generation ───────────────────────────────────────────────────────


async def generate_manifest(
    prompt: str,
    duration: float = 10.0,
    style: DesignStyle = DesignStyle.MODERN,
    aspect_ratio: AspectRatio = AspectRatio.LANDSCAPE,
    uploaded_assets: list[str] | None = None,
    brand_colors: list[str] | None = None,
) -> VideoManifest:
    """Generate a VideoManifest from a user prompt using Gemini.

    Args:
        prompt: User's text prompt describing the desired animation.
        duration: Total video duration in seconds.
        style: Visual style preset.
        aspect_ratio: Output aspect ratio.
        uploaded_assets: List of uploaded asset URLs/paths.
        brand_colors: Auto-extracted brand colors from uploads.

    Returns:
        A validated VideoManifest.
    """
    width, height = _aspect_to_dimensions(aspect_ratio)
    fps = 30
    total_frames = int(duration * fps)

    # Get design context
    design_context = get_design_context(style.value)
    style_defaults = STYLE_DEFAULTS.get(style.value, STYLE_DEFAULTS["modern"])
    palette = PALETTES[style_defaults["palette"]]
    fonts = FONT_PAIRINGS[style_defaults["fonts"]]

    # Build auto-theme context if brand colors provided
    brand_context = ""
    if brand_colors:
        brand_context = f"""
AUTO-THEMING from user's brand:
The user uploaded assets with these dominant colors: {', '.join(brand_colors)}
Use these colors as the primary/accent colors in the theme.
Make the video match their brand identity.
"""

    # Build asset context
    asset_context = ""
    if uploaded_assets:
        asset_context = f"""
UPLOADED ASSETS (use image_style.src with these exact URLs):
{chr(10).join(f'  - {a}' for a in uploaded_assets)}
"""

    user_prompt = f"""Create a VideoManifest for this animation request.

USER REQUEST: "{prompt}"
DURATION: {duration}s = {total_frames} frames at {fps}fps
DIMENSIONS: {width}x{height} ({aspect_ratio.value})
STYLE: {style.value}

{design_context}
{brand_context}
{asset_context}

OUTPUT the following JSON structure:
{{
  "version": "1.0",
  "title": "descriptive title",
  "width": {width},
  "height": {height},
  "fps": {fps},
  "theme": {{
    "background": "{palette['background']}",
    "primary": "{palette['primary']}",
    "secondary": "{palette['accent']}",
    "accent": "{palette['primary']}",
    "text_color": "{palette['text']}",
    "text_muted": "#94A3B8",
    "heading_font": "{fonts['heading']}",
    "body_font": "{fonts['body']}",
    "accent_font": "{fonts['accent']}"
  }},
  "engine_hint": "auto",
  "mood": "professional",
  "scenes": [
    {{
      "id": "scene_1",
      "duration_frames": <int>,
      "background": "<hex or gradient CSS>",
      "transition_in": "cut|fade",
      "transition_out": "fade",
      "elements": [
        {{
          "id": "el_1",
          "type": "text|image|shape|particle_field|gradient_bg|code_block|divider|progress_bar",
          "content": "text content or image description",
          "position": "center|top_center|bottom_center|...",
          "start_frame": 0,
          "duration_frames": 60,
          "animation": {{
            "enter": "slide_up|pop_in|fade_in|...",
            "exit": "fade_out|slide_out_up|...",
            "easing": "spring|overshoot|...",
            "enter_duration_frames": 20,
            "exit_duration_frames": 15,
            "delay_frames": 0,
            "loop": "none|float|pulse|..."
          }},
          "text_style": {{ "font_size": 48, "font_weight": "bold", "color": "#FFF", "font_family": "Inter" }},
          "shape_style": {{ "kind": "circle", "width": 200, "height": 200, "fill": "#3A86FF" }},
          "image_style": {{ "src": "URL or GENERATE:description", "width": 400, "height": 400 }},
          "extra": {{}}
        }}
      ]
    }}
  ]
}}

IMPORTANT:
- Break into 2-5 scenes. Each scene 2-5 seconds ({fps * 2}-{fps * 5} frames).
- Total frames across ALL scenes MUST equal {total_frames}.
- Stagger elements with delay_frames (0, 5, 10, 15...).
- Add a gradient_bg or particle_field as the first element in at least one scene.
- Include at least one shape element for visual depth.
- Text content should be concise and impactful.
"""

    try:
        result = await generate_json(
            prompt=user_prompt,
            system_instruction=MANIFEST_SYSTEM_PROMPT,
            temperature=0.5,
            max_output_tokens=16384,
        )

        data = _safe_parse_json(result)
        manifest = _parse_manifest(data, width, height, fps, total_frames, style, palette, fonts)

        logger.info(
            f"Generated manifest: {len(manifest.scenes)} scenes, "
            f"{manifest.total_frames} frames, engine_hint={manifest.engine_hint}"
        )
        return manifest

    except Exception as e:
        logger.error(f"Manifest generation failed: {e}")
        return _fallback_manifest(prompt, total_frames, fps, width, height, style, palette, fonts)


# ── Parsing ────────────────────────────────────────────────────────────────────


def _parse_manifest(
    data: dict,
    width: int,
    height: int,
    fps: int,
    total_frames: int,
    style: DesignStyle,
    palette: dict,
    fonts: dict,
) -> VideoManifest:
    """Parse raw JSON into a validated VideoManifest with fallback defaults."""

    # Parse theme
    theme_data = data.get("theme", {})
    theme = ManifestTheme(
        background=theme_data.get("background", palette["background"]),
        primary=theme_data.get("primary", palette["primary"]),
        secondary=theme_data.get("secondary", palette.get("accent", "#00D4FF")),
        accent=theme_data.get("accent", palette["primary"]),
        text_color=theme_data.get("text_color", palette["text"]),
        text_muted=theme_data.get("text_muted", "#94A3B8"),
        heading_font=theme_data.get("heading_font", fonts["heading"]),
        body_font=theme_data.get("body_font", fonts["body"]),
        accent_font=theme_data.get("accent_font", fonts.get("accent", "Inter")),
    )

    # Parse scenes
    scenes: list[ManifestScene] = []
    for scene_data in data.get("scenes", []):
        elements: list[ManifestElement] = []
        for el_data in scene_data.get("elements", []):
            anim_data = el_data.get("animation", {})
            animation = AnimationConfig(
                enter=_safe_enum(AnimationType, anim_data.get("enter", "fade_in"), AnimationType.FADE_IN),
                exit=_safe_enum(AnimationType, anim_data.get("exit", "fade_out"), AnimationType.FADE_OUT),
                easing=_safe_enum(EasingType, anim_data.get("easing", "spring"), EasingType.SPRING),
                enter_duration_frames=int(anim_data.get("enter_duration_frames", 20)),
                exit_duration_frames=int(anim_data.get("exit_duration_frames", 15)),
                delay_frames=int(anim_data.get("delay_frames", 0)),
                loop=_safe_enum(AnimationType, anim_data.get("loop", "none"), AnimationType.NONE),
            )

            # Parse text style
            ts_data = el_data.get("text_style")
            text_style = TextStyle(**{k: v for k, v in (ts_data or {}).items() if v is not None}) if ts_data else None

            # Parse shape style
            ss_data = el_data.get("shape_style")
            shape_style = None
            if ss_data:
                ss_data_clean = {k: v for k, v in ss_data.items() if v is not None}
                if "kind" in ss_data_clean:
                    ss_data_clean["kind"] = _safe_enum(ShapeKind, ss_data_clean["kind"], ShapeKind.CIRCLE)
                shape_style = ShapeStyle(**ss_data_clean)

            # Parse image style
            is_data = el_data.get("image_style")
            image_style = ImageStyle(**{k: v for k, v in (is_data or {}).items() if v is not None}) if is_data else None

            elements.append(ManifestElement(
                id=el_data.get("id", ""),
                type=_safe_enum(ElementType, el_data.get("type", "text"), ElementType.TEXT),
                content=el_data.get("content", ""),
                position=_safe_enum(LayoutPosition, el_data.get("position", "center"), LayoutPosition.CENTER),
                x=int(el_data.get("x", 0)),
                y=int(el_data.get("y", 0)),
                z_index=int(el_data.get("z_index", 0)),
                start_frame=int(el_data.get("start_frame", 0)),
                duration_frames=int(el_data.get("duration_frames", 60)),
                animation=animation,
                text_style=text_style,
                shape_style=shape_style,
                image_style=image_style,
                opacity=float(el_data.get("opacity", 1.0)),
                scale=float(el_data.get("scale", 1.0)),
                rotation=float(el_data.get("rotation", 0.0)),
                extra=el_data.get("extra", {}),
            ))

        scenes.append(ManifestScene(
            id=scene_data.get("id", f"scene_{len(scenes) + 1}"),
            duration_frames=int(scene_data.get("duration_frames", 90)),
            background=scene_data.get("background", theme.background),
            elements=elements,
            transition_in=_safe_enum(SceneTransition, scene_data.get("transition_in", "cut"), SceneTransition.CUT),
            transition_out=_safe_enum(SceneTransition, scene_data.get("transition_out", "fade"), SceneTransition.FADE),
        ))

    # Validate total frames
    actual_total = sum(s.duration_frames for s in scenes)
    if actual_total != total_frames and scenes:
        # Adjust last scene to match
        diff = total_frames - actual_total
        scenes[-1].duration_frames = max(30, scenes[-1].duration_frames + diff)

    return VideoManifest(
        version="1.0",
        title=data.get("title", ""),
        description=data.get("description", ""),
        width=width,
        height=height,
        fps=fps,
        theme=theme,
        scenes=scenes,
        engine_hint=data.get("engine_hint", "auto"),
        mood=data.get("mood", "professional"),
    )


def _safe_enum(enum_cls, value, default):
    """Safely parse an enum value with fallback."""
    if isinstance(value, enum_cls):
        return value
    try:
        return enum_cls(str(value).lower())
    except (ValueError, KeyError):
        return default


# ── Fallback ───────────────────────────────────────────────────────────────────


def _fallback_manifest(
    prompt: str,
    total_frames: int,
    fps: int,
    width: int,
    height: int,
    style: DesignStyle,
    palette: dict,
    fonts: dict,
) -> VideoManifest:
    """Generate a basic fallback manifest when Gemini fails."""
    half = total_frames // 2
    remainder = total_frames - half

    theme = ManifestTheme(
        background=palette["background"],
        primary=palette["primary"],
        secondary=palette.get("accent", "#00D4FF"),
        accent=palette["primary"],
        text_color=palette["text"],
        heading_font=fonts["heading"],
        body_font=fonts["body"],
    )

    return VideoManifest(
        version="1.0",
        title=prompt[:50],
        width=width,
        height=height,
        fps=fps,
        theme=theme,
        scenes=[
            ManifestScene(
                id="scene_1",
                duration_frames=half,
                background=palette["background"],
                transition_in=SceneTransition.CUT,
                transition_out=SceneTransition.FADE,
                elements=[
                    ManifestElement(
                        id="bg_particles",
                        type=ElementType.PARTICLE_FIELD,
                        position=LayoutPosition.CENTER,
                        start_frame=0,
                        duration_frames=half,
                        opacity=0.2,
                        extra={"count": 20, "color": palette["primary"]},
                    ),
                    ManifestElement(
                        id="title",
                        type=ElementType.TEXT,
                        content=prompt[:60],
                        position=LayoutPosition.CENTER,
                        start_frame=10,
                        duration_frames=half - 15,
                        animation=AnimationConfig(
                            enter=AnimationType.SLIDE_UP,
                            exit=AnimationType.FADE_OUT,
                            easing=EasingType.SPRING,
                            enter_duration_frames=20,
                            exit_duration_frames=15,
                        ),
                        text_style=TextStyle(
                            font_size=64,
                            font_weight="bold",
                            color=palette["text"],
                            font_family=fonts["heading"],
                        ),
                    ),
                ],
            ),
            ManifestScene(
                id="scene_2",
                duration_frames=remainder,
                background=palette["background"],
                transition_in=SceneTransition.FADE,
                transition_out=SceneTransition.FADE,
                elements=[
                    ManifestElement(
                        id="shape_accent",
                        type=ElementType.SHAPE,
                        position=LayoutPosition.CENTER,
                        start_frame=5,
                        duration_frames=remainder - 15,
                        animation=AnimationConfig(
                            enter=AnimationType.SCALE_IN,
                            exit=AnimationType.SCALE_OUT,
                            easing=EasingType.SPRING,
                        ),
                        shape_style=ShapeStyle(
                            kind=ShapeKind.CIRCLE,
                            width=150,
                            height=150,
                            fill=palette["primary"],
                        ),
                    ),
                ],
            ),
        ],
        engine_hint="auto",
        mood="professional",
    )


def _aspect_to_dimensions(aspect_ratio: AspectRatio) -> tuple[int, int]:
    """Convert aspect ratio to pixel dimensions."""
    match aspect_ratio:
        case AspectRatio.LANDSCAPE:
            return 1920, 1080
        case AspectRatio.PORTRAIT:
            return 1080, 1920
        case AspectRatio.SQUARE:
            return 1080, 1080


def _safe_parse_json(raw: str) -> dict:
    """Parse JSON with repair for truncated responses."""
    # Try normal parse
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Strip markdown fences
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
    cleaned = re.sub(r"\s*```\s*$", "", cleaned, flags=re.MULTILINE)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Truncation repair
    repaired = cleaned.rstrip()
    if repaired.count('"') % 2 != 0:
        repaired += '"'
    repaired = re.sub(r",\s*$", "", repaired)
    open_braces = repaired.count("{") - repaired.count("}")
    open_brackets = repaired.count("[") - repaired.count("]")
    repaired += "]" * max(open_brackets, 0)
    repaired += "}" * max(open_braces, 0)

    try:
        return json.loads(repaired)
    except json.JSONDecodeError:
        pass

    # Last resort: find largest valid JSON prefix
    for end in range(len(cleaned), 0, -200):
        chunk = cleaned[:end].rstrip().rstrip(",")
        if chunk.count('"') % 2 != 0:
            chunk += '"'
        ob = chunk.count("{") - chunk.count("}")
        ol = chunk.count("[") - chunk.count("]")
        chunk += "]" * max(ol, 0)
        chunk += "}" * max(ob, 0)
        try:
            return json.loads(chunk)
        except json.JSONDecodeError:
            continue

    return json.loads(raw)  # Let it raise
