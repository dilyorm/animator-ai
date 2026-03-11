"""Manim Generator — AI-powered Manim code generation from VideoManifest.

Uses Gemini to produce high-quality Manim Community Edition Python code
directly from a VideoManifest. Unlike the deterministic manifest_to_code.py,
this path leverages the AI's creative expertise for richer, more expressive
animations with proper timing, layout, and visual hierarchy.
"""

from __future__ import annotations

import json
import logging
import re

from api.config import settings
from core.gemini_client import generate_text
from core.manifest import VideoManifest

logger = logging.getLogger(__name__)


# ── System Prompt ──────────────────────────────────────────────────────────────

MANIM_SYSTEM_PROMPT = """You are a world-class Manim Community Edition developer and motion designer.
You write complete, production-quality Manim Python code that looks like Apple / Stripe motion design — rendered with Manim's geometric precision.

ABSOLUTE RULES:
1. Output a SINGLE complete .py file — no text outside the code
2. Import ONLY `from manim import *`  (Community Edition v0.18+, NOT 3b1b original)
3. The class MUST be named `GeneratedScene` and inherit from `Scene`
4. Implement `construct(self)` — the sole entry point
5. First line of construct(): `self.camera.background_color = "<hex>"`
6. ALL animations via `self.play()`, all pauses via `self.wait()`
7. ALL colors are hex strings — e.g. `"#3A86FF"`, never bare names
8. Output ONLY valid Python — zero markdown, zero prose, zero explanations

TIMING (CRITICAL):
- Manifest frame counts are at 30 fps
- Convert frames → seconds:  s = frames / 30.0
- construct() total runtime MUST equal total_duration_s
- run_time= on self.play() is wall-clock animation duration
- self.wait(t) holds the current state for t seconds

COORDINATE SYSTEM (16:9):
- Origin = center  (0, 0, 0)
- x ∈ [-7.11, 7.11]    y ∈ [-4.0, 4.0]
- RIGHT/LEFT/UP/DOWN are unit vectors
- Align to edges:   obj.to_edge(UP, buff=0.5)
- Align to corners: obj.to_corner(UL)  UL / UR / DL / DR
- Arbitrary:        obj.move_to([x, y, 0])

TYPOGRAPHY:
  Text("Headline",  font_size=72, font="Inter", color="#FFFFFF", weight=BOLD)
  Text("Subheading",font_size=40, font="Inter", color="#94A3B8", weight=NORMAL)
  Text("Body copy", font_size=28, font="Inter", color="#CBD5E1")
  Scale guide: title 64-80 · heading 48-56 · sub 32-40 · body 24-28 · caption 18-22
  weight= BOLD  or  NORMAL  only

LAYOUT:
  VGroup(a, b, c).arrange(DOWN, buff=0.4).move_to(ORIGIN)
  VGroup(a, b).arrange(RIGHT, buff=0.6).to_edge(UP, buff=1.0)
  NOTE: .arrange() mutates in place — do NOT chain after it like .move_to().
        Correct:  grp = VGroup(a, b); grp.arrange(DOWN, buff=0.3); grp.move_to(ORIGIN)

SHAPES:
  Circle(radius=1.5, color="#3A86FF", fill_opacity=1)
  RoundedRectangle(width=5.0, height=2.5, corner_radius=0.3, color="#3A86FF", fill_opacity=1)
  Rectangle(width=6.0, height=0.06, color="#3A86FF", fill_opacity=1)  # thin divider
  Annulus(inner_radius=1.0, outer_radius=1.6, color="#3A86FF")
  Triangle(color="#E94560", fill_opacity=1).scale(1.2)
  Star(n=5, outer_radius=1.5, inner_radius=0.65, color="#FFD700", fill_opacity=1)
  Arrow(LEFT * 2.5, RIGHT * 2.5, color="#FFFFFF", stroke_width=4)
  Line(LEFT * 5, RIGHT * 5, color="#3A86FF", stroke_width=3)
  DashedLine(LEFT * 3, RIGHT * 3, color="#FFFFFF", stroke_width=2)
  Background accent: Circle(radius=5, color="#3A86FF", fill_opacity=0.04, stroke_width=0)

  IMAGES:
  img = ImageMobject("/absolute/path/to/image.png")
  img.scale_to_fit_width(4.0)   # preserves aspect ratio
  img.move_to(ORIGIN)
  self.play(FadeIn(img), run_time=0.8)
  self.play(FadeIn(img, scale=0.5), run_time=1.0)  # fade + scale-up from smaller

  MANDATE: If the user prompt includes a "GENERATED IMAGE ASSETS" section, you MUST
  include EVERY listed ImageMobject path in your code. These images ARE the primary
  visual content. Generating a text-only animation when images are provided is WRONG.

  CRITICAL — ImageMobject animation restrictions:
  ONLY FadeIn / FadeOut work with ImageMobject.
  NEVER use: GrowFromCenter, Create, Write, DrawBorderThenFill, SpinInFromNothing, or
  any VMobject-only animation on an ImageMobject — they will crash the render.
  For a "grow" effect: self.play(FadeIn(img, scale=0.6), run_time=1.0)
  For a "zoom in": img.scale(0.5); self.play(FadeIn(img), img.animate.scale(2), run_time=1.2)

  CRITICAL — Group vs VGroup with ImageMobject:
  VGroup ONLY accepts VMobject subclasses. ImageMobject is NOT a VMobject.
  NEVER do: VGroup(shape, img)  ← CRASHES with TypeError
  ALWAYS use plain Group when mixing ImageMobject with other objects:
    grp = Group(img, label)    # ← correct for mixed types
    grp = VGroup(a, b, c)      # ← only when ALL items are VMobjects (Text, Shape, etc.)

ANIMATION TOOLKIT:
  Entrances:
    FadeIn(obj)                             # opacity 0→1
    FadeIn(obj, shift=UP * 0.5)            # fade + rise from below
    FadeIn(obj, scale=0.85)                # fade + slight grow
    GrowFromCenter(obj)                    # scale 0→1 from center
    Write(text_obj)                        # stroke-by-stroke letter draw
    Create(shape)                          # stroke-by-stroke shape draw
    DrawBorderThenFill(shape)              # outline → fill
    SpinInFromNothing(obj)                 # spin + grow simultaneously

  Exits:
    FadeOut(obj)
    FadeOut(obj, shift=DOWN * 0.4)
    ShrinkToCenter(obj)
    Uncreate(shape)

  Simultaneous / grouped:
    AnimationGroup(FadeIn(a), Create(b))           # exact same time
    LaggedStart(FadeIn(a), FadeIn(b), FadeIn(c), lag_ratio=0.2)  # staggered
    self.play(FadeOut(a), FadeOut(b), run_time=0.7)  # parallel in one play()

  CRITICAL: self.play(FadeOut(a, b)) is INVALID — put each mobject in its own FadeOut:
    self.play(FadeOut(a), FadeOut(b), run_time=0.6)   ✓
    self.play(*[FadeOut(x) for x in group_list])       ✓

  Transforms:
    Transform(src, tgt)              # morph src into tgt (src stays, changes)
    ReplacementTransform(src, tgt)   # morph and replace

  Emphasis:
    Flash(obj, color="#FFD700", flash_radius=0.8, run_time=0.5)
    Indicate(obj, color="#FFFF00", scale_factor=1.2)
    Circumscribe(obj, color="#3A86FF")

QUALITY MANDATES:
- ALL grouped entrances use LaggedStart (lag_ratio 0.15–0.25)
- NEVER show all elements simultaneously
- self.wait(0.3–0.8) between major beats for breathing room
- Entrance run_time:  text 0.8–1.2s · shapes 0.5–0.8s · logos/images 1.0–1.5s
- Exit everything cleanly before the next scene begins
- Add subtle background decoration: translucent rings, faint lines, soft circles
- Each scene should feel complete: intro → hold → outro

REFERENCE TEMPLATE:
```python
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        self.camera.background_color = "#0A0E27"

        # ── Scene 1 ─────────────────────────────────────────────────────
        bg_ring = Circle(radius=4.5, color="#3A86FF", fill_opacity=0.04, stroke_width=0)
        accent  = Circle(radius=1.2, color="#3A86FF", fill_opacity=1)

        title = Text("Motion Design", font_size=72, font="Inter",
                     color="#FFFFFF", weight=BOLD)
        sub   = Text("AI-Powered", font_size=36, font="Inter", color="#94A3B8")

        grp = VGroup(title, sub)
        grp.arrange(DOWN, buff=0.35)
        grp.move_to(ORIGIN)

        self.play(
            FadeIn(bg_ring, scale=0.7),
            GrowFromCenter(accent),
            run_time=0.6,
        )
        self.play(
            LaggedStart(
                FadeIn(title, shift=UP * 0.4),
                FadeIn(sub,   shift=UP * 0.3),
                lag_ratio=0.3,
            ),
            run_time=1.1,
        )
        self.wait(1.6)

        self.play(
            FadeOut(bg_ring), ShrinkToCenter(accent),
            FadeOut(title, shift=DOWN * 0.3),
            FadeOut(sub,   shift=DOWN * 0.3),
            run_time=0.7,
        )
        self.wait(0.2)
```

OUTPUT: ONLY the Python code. Nothing else whatsoever."""


# ── Main Generator ─────────────────────────────────────────────────────────────


async def generate_manim_code(
    manifest: VideoManifest,
    original_prompt: str,
    previous_code: str = "",
    refinement_feedback: str = "",
) -> str:
    """Generate Manim Python code from a VideoManifest using Gemini AI.

    This is the primary code generation path. The AI receives the full manifest
    as context and writes expressive, well-timed Manim code.

    Args:
        manifest: The VideoManifest describing the animation.
        original_prompt: The user's original text prompt.
        previous_code: Previously generated code (for refinement).
        refinement_feedback: User feedback for refining previous code.

    Returns:
        Complete, runnable Manim Python code as a string.
    """
    total_s = manifest.total_duration_s
    total_frames = manifest.total_frames
    manifest_json = _manifest_to_prompt_json(manifest)
    image_context = _build_image_context(manifest)

    parts: list[str] = [
        f'Generate professional Manim animation code for: "{original_prompt}"',
        "",
        "=== VIDEO MANIFEST (your specification) ===",
        "```json",
        manifest_json,
        "```",
        "",
        "=== TIMING ===",
        f"  Total:    {total_s:.2f}s  =  {total_frames} frames  @  {manifest.fps} fps",
        f"  1 frame = {1/manifest.fps:.4f}s     |     30 frames = 1.00s",
        "",
        "=== CANVAS ===",
        f"  {manifest.width} × {manifest.height} px",
        "  Manim coords: x ∈ [-7.11, 7.11]   y ∈ [-4.0, 4.0]",
        "",
        "=== THEME COLORS (use these exactly) ===",
        f"  background:   {manifest.theme.background}",
        f"  primary:      {manifest.theme.primary}",
        f"  secondary:    {manifest.theme.secondary}",
        f"  accent:       {manifest.theme.accent}",
        f"  text:         {manifest.theme.text_color}",
        f"  text_muted:   {manifest.theme.text_muted}",
        f"  heading_font: {manifest.theme.heading_font}",
        f"  body_font:    {manifest.theme.body_font}",
    ]

    if image_context:
        parts += [
            "",
            "=== GENERATED IMAGE ASSETS — YOU MUST USE ALL OF THESE ===",
            "Copy these EXACT ImageMobject() calls into your code.",
            "Every path listed below MUST appear in your animation. Do NOT skip any.",
            "A text-only animation when images are provided is WRONG.",
            "",
            image_context,
            "",
            "REMINDER: FadeIn(img) / FadeOut(img) only — never GrowFromCenter/Create on ImageMobject.",
            "REMINDER: Use Group(img, shape) not VGroup(img, shape) when mixing with ImageMobject.",
        ]

    if previous_code and refinement_feedback:
        parts += [
            "",
            "=== REFINEMENT MODE ===",
            f'User feedback: "{refinement_feedback}"',
            "",
            "PREVIOUS CODE:",
            previous_code,
            "",
            "Apply the feedback while keeping structure and total timing intact.",
        ]

    parts += [
        "",
        "Write the complete GeneratedScene class.",
        "Follow the manifest scene breakdown for content and element ordering.",
        "Use your Manim expertise to produce the best visual result.",
        f"Total construct() runtime MUST equal {total_s:.2f}s.",
    ]

    prompt = "\n".join(parts)

    try:
        code = await generate_text(
            prompt=prompt,
            system_instruction=MANIM_SYSTEM_PROMPT,
            model=settings.gemini_code_model,
            temperature=0.55,
            max_output_tokens=16384,
        )

        code = _strip_code_fences(code)
        code = _ensure_generated_scene(code)

        logger.info(
            f"Generated Manim code: {len(code)} chars, "
            f"{code.count(chr(10))} lines"
        )
        return code

    except Exception as e:
        logger.error(f"Manim code generation failed: {e}")
        raise


async def fix_manim_code(code: str, error_message: str) -> str:
    """Ask Gemini to fix broken Manim code based on render error output.

    Args:
        code: The Manim Python code that failed to render.
        error_message: The full stderr/stdout from the Manim renderer.

    Returns:
        Fixed Manim Python code.
    """
    prompt = f"""The following Manim Community Edition code failed to render.

ERROR OUTPUT:
{error_message[:3000]}

BROKEN CODE:
{code}

Fix ONLY what causes the error. Keep the same visual design, timing, and scene structure.

Common Manim pitfalls:
- `Text(weight="bold")` is WRONG — use `weight=BOLD` (the constant)
- `self.play(FadeOut(a, b))` is WRONG — use `self.play(FadeOut(a), FadeOut(b))`
- `VGroup.arrange()` mutates in place; do NOT chain: `grp.arrange(DOWN); grp.move_to(ORIGIN)`
- `LaggedStart` takes positional animation args, NOT a list
- `Star` must use keyword args: `Star(n=5, outer_radius=1.5, inner_radius=0.65, ...)`
- `Annulus` must use keyword args: `Annulus(inner_radius=0.8, outer_radius=1.4, ...)`
- `ImageMobject` requires an existing file — skip it if path is empty
- `GrowFromCenter(img)` where img is ImageMobject is INVALID — use `FadeIn(img, scale=0.6)` instead
- `Create(img)`, `Write(img)`, `DrawBorderThenFill(img)`, `SpinInFromNothing(img)` on ImageMobject are INVALID — only FadeIn/FadeOut work on ImageMobject
- `VGroup(shape, img)` where img is ImageMobject is INVALID — use `Group(shape, img)` instead; VGroup only accepts VMobjects
- Missing `from manim import *`

Output ONLY the corrected Python code."""

    try:
        fixed = await generate_text(
            prompt=prompt,
            system_instruction=MANIM_SYSTEM_PROMPT,
            model=settings.gemini_code_model,
            temperature=0.2,
            max_output_tokens=16384,
        )
        fixed = _strip_code_fences(fixed)
        return _ensure_generated_scene(fixed)

    except Exception as e:
        logger.error(f"Manim code fix failed: {e}")
        raise


# ── Helpers ────────────────────────────────────────────────────────────────────


def _fix_paths_in_obj(obj: object) -> object:
    """Recursively replace backslashes with forward slashes in all strings.

    Prevents Windows paths like C:\\Users\\... from becoming broken Python
    escape sequences (\\U, \\d, etc.) when the AI writes them into code.
    """
    if isinstance(obj, dict):
        return {k: _fix_paths_in_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_fix_paths_in_obj(v) for v in obj]
    if isinstance(obj, str):
        return obj.replace("\\", "/")
    return obj


def _manifest_to_prompt_json(manifest: VideoManifest) -> str:
    """Serialise manifest to compact JSON for the prompt.

    Drops fields the AI doesn't need (version, dimensions, fps — these are
    given separately in the prompt for clarity).
    """
    data = manifest.model_dump(mode="json")
    for key in ("version", "description", "generated_images",
                "engine_hint", "width", "height", "fps"):
        data.pop(key, None)
    data = _fix_paths_in_obj(data)  # Fix Windows backslashes in all embedded paths
    return json.dumps(data, indent=2)


def _build_image_context(manifest: VideoManifest) -> str:
    """Build ready-to-use ImageMobject() lines from all resolved image paths in the manifest.

    Each line is a copy-paste-ready Python expression so the model knows exactly
    what to write.  Paths are deduplicated and backslashes are replaced with
    forward slashes so they are valid Python string literals on Windows.
    """
    lines: list[str] = []
    seen: set[str] = set()

    def _add(raw_path: str, label: str) -> None:
        if not raw_path or raw_path.startswith("GENERATE:"):
            return
        safe = raw_path.replace("\\", "/").strip()
        if not safe or safe in seen:
            return
        seen.add(safe)
        lines.append(f'  ImageMobject("{safe}")  # {label}')

    for scene in manifest.scenes:
        for elem in scene.elements:
            if elem.image_style and elem.image_style.src:
                _add(elem.image_style.src, elem.id or elem.type.value)

    for path in manifest.generated_images:
        _add(path, "generated asset")

    return "\n".join(lines)


def _strip_code_fences(code: str) -> str:
    """Strip markdown code fences the model may have added around the output."""
    code = code.strip()
    for fence in ("```python", "```py", "```"):
        if code.startswith(fence):
            code = code[len(fence):]
            break
    if code.endswith("```"):
        code = code[:-3]
    return code.strip()


def _ensure_generated_scene(code: str) -> str:
    """Guarantee the code exports a class named GeneratedScene(Scene).

    If the model used a different class name, the first Scene subclass is
    renamed. If no Scene subclass exists at all, a minimal fallback is
    prepended.
    """
    if "class GeneratedScene" in code:
        return code

    logger.warning("Generated code lacks 'class GeneratedScene' — attempting auto-rename.")

    # Try to rename the first Scene subclass
    patched = re.sub(
        r"class\s+\w+\s*\(\s*Scene\s*\)",
        "class GeneratedScene(Scene)",
        code,
        count=1,
    )
    if "class GeneratedScene" in patched:
        return patched

    # No Scene subclass found — prepend a minimal fallback wrapper
    logger.error("No Scene subclass found in generated code; using fallback stub.")
    fallback = (
        "from manim import *\n\n\n"
        "class GeneratedScene(Scene):\n"
        "    def construct(self):\n"
        "        self.camera.background_color = '#0A0E27'\n"
        "        msg = Text('Animation', font_size=64, font='Inter',\n"
        "                   color='#FFFFFF', weight=BOLD)\n"
        "        self.play(FadeIn(msg, shift=UP * 0.3), run_time=1.0)\n"
        "        self.wait(2.0)\n"
        "        self.play(FadeOut(msg), run_time=0.7)\n"
    )
    return fallback
