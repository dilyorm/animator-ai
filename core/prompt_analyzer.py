"""Prompt Analyzer — classifies user prompts and generates structured scene plans."""

from __future__ import annotations

import json
import logging
import re

from api.models import (
    AnimationEvent,
    AspectRatio,
    DesignStyle,
    MotionType,
    RenderEngine,
    Scene,
    SceneElement,
    ScenePlan,
    SFXCue,
    SFXIntensity,
)
from core.design_system import get_all_palettes_summary, get_design_context
from core.gemini_client import generate_json

logger = logging.getLogger(__name__)

ANALYZER_SYSTEM_PROMPT = """You are an expert motion designer and creative director. Your job is to analyze a user's text prompt and produce a detailed, structured scene plan for a professional motion design video.

You understand:
- The 12 principles of animation (anticipation, follow-through, slow in/slow out, staging, timing, exaggeration, secondary action, etc.)
- Professional motion design conventions (easing, stagger, breathing room, visual hierarchy)
- Typography animation techniques (character reveals, kinetic text, baseline shifts)
- Shape and geometric animation patterns
- Logo reveal techniques (particle convergence, stroke draw, morph, scale)
- Scene transition patterns (wipe, morph, zoom, fade, slide)
- Color theory and palette harmony
- Audio-visual synchronization

RULES:
1. Choose the rendering engine based on the content:
   - "remotion" for: branded content, typography-heavy, social media, modern web aesthetics, gradients, shadows, glassmorphism, responsive layouts
   - "manim" for: geometric animations, mathematical visualizations, algorithm explanations, abstract art, educational content, data structures, physics simulations

2. Every scene MUST have at least one sfx_cue for sound design
3. Use proper animation events that map to sound effects
4. Ensure total duration matches the requested duration
5. Apply professional timing: stagger elements, add breathing room, use proper easing
6. Pick colors from the design system palette matching the requested style
7. Each scene should have a clear purpose and visual hierarchy

ANIMATION EVENTS available for sfx_cues:
- fly_in, fly_out, pop_in, scale_up, scale_down
- fade_in, fade_out, slide_in, slide_out
- scene_transition, text_reveal, text_typewriter
- logo_reveal, emphasis, bounce, rotate, morph
- draw, particle_burst, background_loop
"""


async def analyze_prompt(
    prompt: str,
    duration: float = 10.0,
    style: DesignStyle = DesignStyle.MODERN,
    aspect_ratio: AspectRatio = AspectRatio.LANDSCAPE,
) -> ScenePlan:
    """Analyze a user prompt and generate a structured scene plan."""

    # Build dimensions from aspect ratio
    width, height = _aspect_to_dimensions(aspect_ratio)

    design_context = get_design_context(style.value)
    palettes_summary = get_all_palettes_summary()

    user_prompt = f"""Analyze this motion design request and create a detailed scene plan.

USER REQUEST: "{prompt}"
REQUESTED DURATION: {duration} seconds
STYLE: {style.value}
DIMENSIONS: {width}x{height} ({aspect_ratio.value})

{design_context}

{palettes_summary}

Create a scene plan with the following JSON structure:
{{
  "engine": "remotion" or "manim",
  "motion_type": one of ["logo_reveal", "typography", "shape_animation", "social_media", "explainer", "data_viz", "transition", "title_card", "lower_third", "abstract"],
  "scenes": [
    {{
      "id": "scene_1",
      "duration_s": 3.0,
      "elements": [
        {{
          "type": "text|shape|image|logo|particle|chart_bar|line|circle|rect",
          "content": "actual text content or shape description",
          "animation": "fly_in_left|fly_in_right|fly_in_top|fly_in_bottom|pop_in|scale_up|fade_in|slide_in|typewriter|draw_stroke|morph|bounce_in|rotate_in|particle_converge",
          "start_s": 0.5,
          "duration_s": 1.0,
          "properties": {{
            "fontSize": 72,
            "fontWeight": "bold",
            "color": "#FFFFFF",
            "x": 0,
            "y": 0,
            "width": 200,
            "height": 200
          }}
        }}
      ],
      "sfx_cues": [
        {{
          "event": "fly_in|pop_in|scene_transition|text_reveal|logo_reveal|emphasis|etc",
          "timestamp_s": 0.5,
          "duration_s": null,
          "intensity": "low|medium|high",
          "description": "whoosh as title flies in from left"
        }}
      ],
      "transition": "none|fade|wipe|morph|zoom|slide",
      "background": "#0A0E27"
    }}
  ],
  "total_duration_s": {duration},
  "palette": ["#color1", "#color2", "#color3", "#color4", "#color5"],
  "fonts": ["HeadingFont", "BodyFont"],
  "style": "{style.value}",
  "mood": "energetic|calm|dramatic|playful|professional|elegant",
  "width": {width},
  "height": {height},
  "fps": 30
}}

IMPORTANT:
- Break the animation into 2-5 logical scenes
- Each scene should last 2-5 seconds
- Stagger element entrances within each scene (don't make everything appear at once)
- Include a background_loop sfx_cue in the first scene for ambient sound
- Include scene_transition sfx_cues between scenes
- End with a clean exit/fade out
- Total of all scene durations must equal {duration} seconds
"""

    try:
        result = await generate_json(
            prompt=user_prompt,
            system_instruction=ANALYZER_SYSTEM_PROMPT,
            temperature=0.5,
            max_output_tokens=16384,
        )

        plan_data = _safe_parse_json(result)
        plan = _parse_scene_plan(plan_data, width, height)
        logger.info(
            f"Generated scene plan: engine={plan.engine.value}, "
            f"type={plan.motion_type.value}, scenes={len(plan.scenes)}"
        )
        return plan

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse scene plan JSON: {e}")
        return _fallback_scene_plan(prompt, duration, style, width, height)
    except Exception as e:
        logger.error(f"Prompt analysis failed: {e}")
        return _fallback_scene_plan(prompt, duration, style, width, height)


def _safe_parse_json(raw: str) -> dict:
    """Parse JSON with repair for truncated Gemini responses.

    When the model exhausts its output tokens the JSON is cut off mid-string
    or mid-object.  We try progressively more aggressive fixes so we can still
    get a usable scene plan instead of falling back to the generic one.
    """
    # 1. Try normal parse first
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # 2. Strip markdown fences if any
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
    cleaned = re.sub(r"\s*```\s*$", "", cleaned, flags=re.MULTILINE)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # 3. Truncation repair — close open strings, arrays, objects
    repaired = cleaned.rstrip()

    # Close any unterminated string literal
    if repaired.count('"') % 2 != 0:
        repaired += '"'

    # Strip trailing comma (invalid JSON)
    repaired = re.sub(r",\s*$", "", repaired)

    # Count open/close braces & brackets and append closers
    open_braces = repaired.count("{") - repaired.count("}")
    open_brackets = repaired.count("[") - repaired.count("]")
    repaired += "]" * max(open_brackets, 0)
    repaired += "}" * max(open_braces, 0)

    try:
        return json.loads(repaired)
    except json.JSONDecodeError:
        pass

    # 4. Last resort: find the largest valid JSON prefix
    #    Walk backwards from the end and try to close/parse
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

    # Nothing worked — let normal json.loads raise a clear error
    return json.loads(raw)


def _aspect_to_dimensions(aspect_ratio: AspectRatio) -> tuple[int, int]:
    """Convert aspect ratio to pixel dimensions."""
    match aspect_ratio:
        case AspectRatio.LANDSCAPE:
            return 1920, 1080
        case AspectRatio.PORTRAIT:
            return 1080, 1920
        case AspectRatio.SQUARE:
            return 1080, 1080


def _parse_scene_plan(data: dict, width: int, height: int) -> ScenePlan:
    """Parse raw JSON dict into a validated ScenePlan."""
    # Parse engine
    engine_str = data.get("engine", "remotion").lower()
    engine = RenderEngine.REMOTION if engine_str == "remotion" else RenderEngine.MANIM

    # Parse motion type
    motion_type_str = data.get("motion_type", "typography").lower()
    try:
        motion_type = MotionType(motion_type_str)
    except ValueError:
        motion_type = MotionType.TYPOGRAPHY

    # Parse style
    style_str = data.get("style", "modern").lower()
    try:
        style = DesignStyle(style_str)
    except ValueError:
        style = DesignStyle.MODERN

    # Parse scenes
    scenes = []
    for scene_data in data.get("scenes", []):
        elements = []
        for elem_data in scene_data.get("elements", []):
            elements.append(SceneElement(
                type=elem_data.get("type", "text"),
                content=elem_data.get("content", ""),
                animation=elem_data.get("animation", "fade_in"),
                start_s=float(elem_data.get("start_s", 0)),
                duration_s=float(elem_data.get("duration_s", 1.0)),
                properties=elem_data.get("properties", {}),
            ))

        sfx_cues = []
        for cue_data in scene_data.get("sfx_cues", []):
            event_str = cue_data.get("event", "fade_in")
            try:
                event = AnimationEvent(event_str)
            except ValueError:
                event = AnimationEvent.FADE_IN

            intensity_str = cue_data.get("intensity", "medium")
            try:
                intensity = SFXIntensity(intensity_str)
            except ValueError:
                intensity = SFXIntensity.MEDIUM

            sfx_cues.append(SFXCue(
                event=event,
                timestamp_s=float(cue_data.get("timestamp_s", 0)),
                duration_s=float(cue_data["duration_s"]) if cue_data.get("duration_s") else None,
                intensity=intensity,
                description=cue_data.get("description", ""),
            ))

        scenes.append(Scene(
            id=scene_data.get("id", f"scene_{len(scenes) + 1}"),
            duration_s=float(scene_data.get("duration_s", 3.0)),
            elements=elements,
            sfx_cues=sfx_cues,
            transition=scene_data.get("transition", "none"),
            background=scene_data.get("background", "#000000"),
        ))

    return ScenePlan(
        engine=engine,
        motion_type=motion_type,
        scenes=scenes,
        total_duration_s=float(data.get("total_duration_s", 10.0)),
        palette=data.get("palette", ["#1a1a2e", "#16213e", "#0f3460", "#e94560"]),
        fonts=data.get("fonts", ["Inter", "Playfair Display"]),
        style=style,
        mood=data.get("mood", "energetic"),
        width=width,
        height=height,
        fps=int(data.get("fps", 30)),
    )


def _fallback_scene_plan(
    prompt: str,
    duration: float,
    style: DesignStyle,
    width: int,
    height: int,
) -> ScenePlan:
    """Generate a basic fallback scene plan when Gemini fails."""
    half = duration / 2

    return ScenePlan(
        engine=RenderEngine.REMOTION,
        motion_type=MotionType.TYPOGRAPHY,
        scenes=[
            Scene(
                id="scene_1",
                duration_s=half,
                elements=[
                    SceneElement(
                        type="text",
                        content=prompt[:50],
                        animation="fly_in_left",
                        start_s=0.5,
                        duration_s=1.0,
                        properties={"fontSize": 64, "fontWeight": "bold", "color": "#FFFFFF"},
                    ),
                ],
                sfx_cues=[
                    SFXCue(
                        event=AnimationEvent.BACKGROUND_LOOP,
                        timestamp_s=0.0,
                        intensity=SFXIntensity.LOW,
                        description="ambient background",
                    ),
                    SFXCue(
                        event=AnimationEvent.FLY_IN,
                        timestamp_s=0.5,
                        intensity=SFXIntensity.MEDIUM,
                        description="text fly in",
                    ),
                ],
                background="#1a1a2e",
            ),
            Scene(
                id="scene_2",
                duration_s=half,
                elements=[
                    SceneElement(
                        type="text",
                        content="",
                        animation="fade_out",
                        start_s=half - 1.0,
                        duration_s=1.0,
                    ),
                ],
                sfx_cues=[
                    SFXCue(
                        event=AnimationEvent.SCENE_TRANSITION,
                        timestamp_s=0.0,
                        intensity=SFXIntensity.MEDIUM,
                        description="scene transition",
                    ),
                ],
                background="#1a1a2e",
            ),
        ],
        total_duration_s=duration,
        palette=["#1a1a2e", "#16213e", "#0f3460", "#e94560"],
        fonts=["Inter", "Inter"],
        style=style,
        mood="professional",
        width=width,
        height=height,
        fps=30,
    )
