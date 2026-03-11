"""Manifest-to-Code — Deterministic conversion of VideoManifest → Remotion render command or Manim Python.

Instead of asking the AI to write code (fragile), we:
1. Get a JSON manifest from Gemini
2. For Remotion: pass the manifest as --props to the ManifestPlayer component (zero code generation)
3. For Manim: deterministically template Manim Python from the manifest (no LLM code)

This is the "Secret Sauce" — 100% rendering reliability.
"""

from __future__ import annotations

import json
import logging
import textwrap
from typing import Any

from core.manifest import (
    AnimationType,
    EasingType,
    ElementType,
    ManifestElement,
    ManifestScene,
    ShapeKind,
    VideoManifest,
)

logger = logging.getLogger(__name__)

# ── Manim Animation Mappings ───────────────────────────────────────────────────

_MANIM_ENTER_MAP: dict[str, str] = {
    "fade_in": "FadeIn({el})",
    "slide_up": "FadeIn({el}, shift=UP * 0.5)",
    "slide_down": "FadeIn({el}, shift=DOWN * 0.5)",
    "slide_left": "FadeIn({el}, shift=LEFT * 1.0)",
    "slide_right": "FadeIn({el}, shift=RIGHT * 1.0)",
    "scale_in": "GrowFromCenter({el})",
    "pop_in": "GrowFromCenter({el})",
    "spin_in": "SpinInFromNothing({el})",
    "bounce_in": "GrowFromCenter({el})",
    "grow_from_center": "GrowFromCenter({el})",
    "draw_stroke": "Create({el})",
    "typewriter": "Write({el})",
    "blur_in": "FadeIn({el})",
    "wipe_in": "FadeIn({el}, shift=RIGHT * 2.0)",
    "flip_in": "FadeIn({el}, shift=UP * 0.3)",
    "none": "FadeIn({el})",
}

_MANIM_EXIT_MAP: dict[str, str] = {
    "fade_out": "FadeOut({el})",
    "slide_out_up": "FadeOut({el}, shift=UP * 0.5)",
    "slide_out_down": "FadeOut({el}, shift=DOWN * 0.5)",
    "slide_out_left": "FadeOut({el}, shift=LEFT * 1.0)",
    "slide_out_right": "FadeOut({el}, shift=RIGHT * 1.0)",
    "scale_out": "ShrinkToCenter({el})",
    "spin_out": "FadeOut({el})",
    "none": "FadeOut({el})",
}

_MANIM_RATE_FUNC: dict[str, str] = {
    "ease_out": "rate_func=rush_from",
    "ease_in_out": "rate_func=smooth",
    "spring": "rate_func=smooth",
    "spring_gentle": "rate_func=smooth",
    "bounce": "rate_func=there_and_back",
    "overshoot": "rate_func=rush_into",
    "sharp": "rate_func=rush_from",
    "smooth": "rate_func=smooth",
}


def manifest_to_manim(manifest: VideoManifest) -> str:
    """Convert a VideoManifest to deterministic Manim Community Edition Python code.

    This produces a single .py file with a GeneratedScene class that
    renders all scenes and elements described in the manifest.
    """
    theme = manifest.theme
    lines: list[str] = []

    # Header
    lines.append("from manim import *")
    lines.append("")
    lines.append("")
    lines.append("class GeneratedScene(Scene):")
    lines.append("    def construct(self):")
    lines.append(f'        self.camera.background_color = "{theme.background}"')
    lines.append("")

    el_counter = 0

    for scene_idx, scene in enumerate(manifest.scenes):
        lines.append(f"        # ── Scene {scene_idx + 1}: {scene.id} ──")

        # Background color change if different from global
        if scene.background and scene.background != theme.background:
            lines.append(f'        self.camera.background_color = "{scene.background}"')

        scene_elements: list[str] = []  # track element variable names for cleanup

        for elem in scene.elements:
            el_counter += 1
            var_name = f"el_{el_counter}"
            anim = elem.animation

            # Generate element
            manim_code = _element_to_manim(elem, var_name, theme)
            if manim_code:
                lines.extend(f"        {line}" for line in manim_code)
                scene_elements.append(var_name)

                # Enter animation
                enter_type = anim.enter.value if hasattr(anim.enter, "value") else str(anim.enter)
                enter_template = _MANIM_ENTER_MAP.get(enter_type, "FadeIn({el})")
                rate = _MANIM_RATE_FUNC.get(
                    anim.easing.value if hasattr(anim.easing, "value") else str(anim.easing),
                    "rate_func=smooth"
                )
                enter_call = enter_template.format(el=var_name)
                run_time = max(0.3, anim.enter_duration_frames / manifest.fps)
                delay_s = anim.delay_frames / manifest.fps

                if delay_s > 0.05:
                    lines.append(f"        self.wait({delay_s:.2f})")

                lines.append(
                    f"        self.play({enter_call}, {rate}, run_time={run_time:.2f})"
                )

        # Hold for scene duration (minus animation time)
        total_anim_time = sum(
            max(0.3, (e.animation.enter_duration_frames + e.animation.delay_frames) / manifest.fps)
            for e in scene.elements
        )
        hold_time = max(0.2, (scene.duration_frames / manifest.fps) - total_anim_time - 0.5)
        lines.append(f"        self.wait({hold_time:.2f})")

        # Exit animations for all elements in this scene
        if scene_elements:
            exit_calls = []
            for elem, var in zip(scene.elements, scene_elements):
                exit_type = elem.animation.exit.value if hasattr(elem.animation.exit, "value") else str(elem.animation.exit)
                exit_template = _MANIM_EXIT_MAP.get(exit_type, "FadeOut({el})")
                exit_calls.append(exit_template.format(el=var))

            if len(exit_calls) == 1:
                lines.append(f"        self.play({exit_calls[0]}, run_time=0.5)")
            else:
                group_str = ", ".join(exit_calls)
                lines.append(f"        self.play({group_str}, run_time=0.5)")

        lines.append("")

    # Final hold
    lines.append("        self.wait(0.5)")

    return "\n".join(lines)


def _element_to_manim(
    elem: ManifestElement,
    var_name: str,
    theme: Any,
) -> list[str]:
    """Convert a ManifestElement to Manim object creation lines."""
    lines: list[str] = []

    if elem.type == ElementType.TEXT:
        ts = elem.text_style
        if ts:
            font_size = ts.font_size if ts else 48
            color = ts.color if ts else theme.text_color
            weight = 'BOLD' if ts and ts.font_weight == "bold" else 'NORMAL'
            font = ts.font_family if ts else "Inter"
        else:
            font_size = 48
            color = theme.text_color
            weight = 'BOLD'
            font = "Inter"

        content = (elem.content or "").replace('"', '\\"').replace("\n", "\\n")
        lines.append(
            f'{var_name} = Text("{content}", font_size={font_size}, '
            f'color="{color}", font="{font}", weight={weight})'
        )
        # Position
        pos_cmd = _manim_position(elem)
        if pos_cmd:
            lines.append(f"{var_name}{pos_cmd}")

    elif elem.type == ElementType.SHAPE:
        ss = elem.shape_style
        kind = ss.kind if ss else ShapeKind.CIRCLE
        fill = ss.fill if ss else theme.primary
        width = (ss.width if ss else 200) / 100  # convert px to manim units (approx)
        height = (ss.height if ss else 200) / 100

        kind_val = kind.value if hasattr(kind, "value") else str(kind)

        if kind_val == "circle":
            lines.append(f'{var_name} = Circle(radius={width / 2:.2f}, color="{fill}", fill_opacity=1)')
        elif kind_val == "rectangle" or kind_val == "rounded_rect":
            lines.append(
                f'{var_name} = RoundedRectangle(width={width:.2f}, height={height:.2f}, '
                f'corner_radius=0.2, color="{fill}", fill_opacity=1)'
            )
        elif kind_val == "line":
            lines.append(f'{var_name} = Line(LEFT * 2, RIGHT * 2, color="{fill}")')
        elif kind_val == "triangle":
            lines.append(f'{var_name} = Triangle(color="{fill}", fill_opacity=1).scale({width / 2:.2f})')
        elif kind_val == "star":
            lines.append(f'{var_name} = Star(n=5, outer_radius={width / 2:.2f}, color="{fill}", fill_opacity=1)')
        elif kind_val == "ring":
            stroke = ss.stroke if ss else fill
            lines.append(
                f'{var_name} = Annulus(inner_radius={width / 4:.2f}, outer_radius={width / 2:.2f}, '
                f'color="{stroke}")'
            )
        elif kind_val == "arrow":
            lines.append(f'{var_name} = Arrow(LEFT * 2, RIGHT * 2, color="{fill}")')
        else:
            lines.append(f'{var_name} = Square(side_length={width:.2f}, color="{fill}", fill_opacity=1)')

        pos_cmd = _manim_position(elem)
        if pos_cmd:
            lines.append(f"{var_name}{pos_cmd}")

    elif elem.type == ElementType.IMAGE:
        src = ""
        if elem.image_style and elem.image_style.src:
            src = elem.image_style.src
        elif elem.content:
            src = elem.content

        if src:
            width = (elem.image_style.width if elem.image_style else 400) / 200
            lines.append(f'{var_name} = ImageMobject("{src}").scale_to_fit_width({width:.2f})')
            pos_cmd = _manim_position(elem)
            if pos_cmd:
                lines.append(f"{var_name}{pos_cmd}")
        else:
            # Fallback: placeholder square
            lines.append(f'{var_name} = Square(side_length=3, color="#333333", fill_opacity=0.5)')

    elif elem.type == ElementType.CODE_BLOCK:
        content = (elem.content or "print('hello')").replace('"', '\\"').replace('\\', '\\\\')
        language = elem.extra.get("language", "python") if elem.extra else "python"
        code_str = elem.content or "print('hello')"
        code_str = code_str.replace('\\', '\\\\').replace('"', '\\"')
        lines.append(
            f'{var_name} = Code(code="{code_str}", language="{language}", font_size=24, background="rectangle")'
        )
        pos_cmd = _manim_position(elem)
        if pos_cmd:
            lines.append(f"{var_name}{pos_cmd}")

    elif elem.type == ElementType.DIVIDER:
        color = theme.accent if theme else "#3A86FF"
        if elem.extra and elem.extra.get("color"):
            color = elem.extra["color"]
        lines.append(f'{var_name} = Line(LEFT * 2, RIGHT * 2, color="{color}", stroke_width=3)')
        pos_cmd = _manim_position(elem)
        if pos_cmd:
            lines.append(f"{var_name}{pos_cmd}")

    else:
        # Unsupported type — render as text label
        content = (elem.content or elem.type.value if hasattr(elem.type, "value") else str(elem.type))
        lines.append(f'{var_name} = Text("{content}", font_size=36, color="{theme.text_color}")')

    return lines


def _manim_position(elem: ManifestElement) -> str:
    """Return a .move_to() or .to_edge() command based on position."""
    pos = elem.position.value if hasattr(elem.position, "value") else str(elem.position)

    pos_map = {
        "center": "",
        "top_center": ".to_edge(UP, buff=1.0)",
        "bottom_center": ".to_edge(DOWN, buff=1.0)",
        "left_center": ".to_edge(LEFT, buff=1.0)",
        "right_center": ".to_edge(RIGHT, buff=1.0)",
        "top_left": ".to_corner(UL, buff=0.8)",
        "top_right": ".to_corner(UR, buff=0.8)",
        "bottom_left": ".to_corner(DL, buff=0.8)",
        "bottom_right": ".to_corner(DR, buff=0.8)",
    }

    if pos == "custom" and (elem.x != 0 or elem.y != 0):
        # Convert pixel coords to manim coords (rough: divide by ~140)
        mx = elem.x / 140
        my = -elem.y / 140  # Manim Y is inverted
        return f".move_to([{mx:.2f}, {my:.2f}, 0])"

    return pos_map.get(pos, "")


def manifest_to_remotion_props(manifest: VideoManifest) -> dict:
    """Convert a VideoManifest to the JSON props dict to pass to Remotion's ManifestPlayer.

    For Remotion, we don't generate code at all — we pass the manifest
    as --props to the render command. The ManifestPlayer component handles
    everything client-side.
    """
    return {
        "manifest": manifest.model_dump(mode="json")
    }
