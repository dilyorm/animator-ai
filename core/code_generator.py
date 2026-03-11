"""Code Generator — generates Remotion or Manim animation code from scene plans."""

from __future__ import annotations

import json
import logging

from api.models import RenderEngine, ScenePlan
from core.design_system import get_design_context
from core.gemini_client import generate_text

logger = logging.getLogger(__name__)

# ── System Prompts ─────────────────────────────────────────────────────────────

REMOTION_SYSTEM_PROMPT = """You are an expert Remotion developer and motion designer. You generate complete, self-contained Remotion React/TypeScript composition code.

CRITICAL RULES:
1. Generate a SINGLE complete .tsx file that exports a React component
2. Use `useCurrentFrame()` and `useVideoConfig()` from 'remotion'
3. Use `interpolate()` for all value animations with proper input/output ranges
4. Use `spring()` for natural physics-based animations
5. Use `<Sequence>` for timeline-based element ordering
6. Use `<AbsoluteFill>` as the root container
7. Use `Easing` correctly: `Easing.inOut(Easing.ease)`, NOT `Easing.easeInOut`
8. Apply `extrapolateLeft: 'clamp'` and `extrapolateRight: 'clamp'` on ALL interpolate calls
9. ALL text must use the specified fonts from the design system
10. ALL colors must come from the provided palette
11. NEVER use linear easing — always use Easing.inOut(Easing.ease), spring, etc.
12. Add subtle secondary animations (shadows, glows, scale pulses)
13. Use fontSize in px, not em/rem
14. Export the component as default

AVAILABLE PACKAGES (ONLY import from these — no other packages are installed):
- 'remotion' — AbsoluteFill, useCurrentFrame, useVideoConfig, spring, interpolate, Sequence, Easing, Img, staticFile, etc.
- '@remotion/google-fonts' — e.g. `import { loadFont } from '@remotion/google-fonts/Inter';` then call `const { fontFamily } = loadFont();`
- 'react' / 'react-dom'
Do NOT import from any other @remotion/* sub-package or any npm package not listed above.

ANIMATION BEST PRACTICES:
- Anticipation: slight scale-down (0.95) before scale-up
- Follow-through: overshoot target by 2-5%, then settle
- Stagger: delay grouped elements by 5-8 frames each
- Slow in/slow out: never constant velocity
- Secondary action: subtle background movement, particle effects
- Breathing room: gaps between major animations

EXAMPLE STRUCTURE:
```tsx
import { AbsoluteFill, useCurrentFrame, useVideoConfig, spring, interpolate, Sequence, Easing } from 'remotion';

const MyComposition: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();

  const titleOpacity = interpolate(frame, [0, 20], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const titleY = spring({ frame, fps, config: { damping: 10, mass: 0.5, stiffness: 100 } });

  return (
    <AbsoluteFill style={{ backgroundColor: '#0A0E27' }}>
      <Sequence from={0} durationInFrames={90}>
        <div style={{
          opacity: titleOpacity,
          transform: `translateY(${{interpolate(titleY, [0, 1], [50, 0])}}px)`,
          fontSize: 72,
          fontWeight: 'bold',
          color: '#FFFFFF',
          fontFamily: 'Inter',
          textAlign: 'center',
          position: 'absolute',
          top: '40%',
          width: '100%',
        }}>
          Hello World
        </div>
      </Sequence>
    </AbsoluteFill>
  );
};

export default MyComposition;
```

OUTPUT ONLY THE TSX CODE. No explanations, no markdown code blocks, just pure TSX."""


MANIM_SYSTEM_PROMPT = """You are an expert Manim developer and motion designer. You generate complete, self-contained Manim Community Edition scene code.

CRITICAL RULES:
1. Generate a SINGLE complete .py file with a Scene class
2. Import from `manim` (Community Edition, NOT 3b1b's version)
3. The scene class MUST be named `GeneratedScene`
4. Implement `construct(self)` method
5. Use `self.play()` for all animations
6. Use `self.wait()` for pauses between animations
7. Apply proper easing with `rate_func=` (smooth, rush_into, rush_from, there_and_back, etc.)
8. Use `VGroup` to group related elements
9. Use `LaggedStart` for staggered animations
10. Set colors using hex strings or manim color constants
11. Use `Text()` for typography (supports font_size, font, color, weight)
12. Use `self.camera.background_color` to set background

ANIMATION BEST PRACTICES:
- Use `FadeIn`, `FadeOut`, `Write`, `Create`, `DrawBorderThenFill`
- Use `Transform`, `ReplacementTransform` for morphing
- Use `GrowFromCenter`, `GrowFromEdge`, `SpinInFromNothing` for entrances
- Use `MoveToTarget` with `.generate_target()` for smooth repositioning
- Use `AnimationGroup` for simultaneous animations
- Use `LaggedStart` with `lag_ratio=0.1-0.3` for staggered group animations
- Use `rate_func=smooth` (default) or `rate_func=rush_from` for exits
- Add `run_time=` to control animation duration

EXAMPLE STRUCTURE:
```python
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        self.camera.background_color = "#0A0E27"

        title = Text("Hello World", font_size=72, font="Inter", color="#FFFFFF", weight=BOLD)
        subtitle = Text("Subtitle", font_size=36, font="Inter", color="#3A86FF")
        
        group = VGroup(title, subtitle).arrange(DOWN, buff=0.5)

        self.play(
            LaggedStart(
                FadeIn(title, shift=UP * 0.5),
                FadeIn(subtitle, shift=UP * 0.3),
                lag_ratio=0.3,
            ),
            run_time=1.5,
        )
        self.wait(1)

        self.play(FadeOut(group, shift=DOWN * 0.5), run_time=0.8)
```

OUTPUT ONLY THE PYTHON CODE. No explanations, no markdown code blocks, just pure Python."""


# ── Code Generation ────────────────────────────────────────────────────────────


async def generate_animation_code(
    scene_plan: ScenePlan,
    original_prompt: str,
    previous_code: str = "",
    refinement_feedback: str = "",
) -> str:
    """Generate animation code (Remotion TSX or Manim Python) from a scene plan."""

    design_ctx = get_design_context(scene_plan.style.value)
    scene_plan_json = json.dumps(scene_plan.model_dump(), indent=2, default=str)

    if scene_plan.engine == RenderEngine.REMOTION:
        system_prompt = REMOTION_SYSTEM_PROMPT
        code_type = "Remotion React/TypeScript (.tsx)"
    else:
        system_prompt = MANIM_SYSTEM_PROMPT
        code_type = "Manim Python (.py)"

    # Build the generation prompt
    parts = [
        f"Generate {code_type} code for this motion design.",
        f"\nORIGINAL USER REQUEST: \"{original_prompt}\"",
        f"\n{design_ctx}",
        f"\nSCENE PLAN:\n{scene_plan_json}",
        f"\nVIDEO SETTINGS:",
        f"  Width: {scene_plan.width}px",
        f"  Height: {scene_plan.height}px",
        f"  FPS: {scene_plan.fps}",
        f"  Total duration: {scene_plan.total_duration_s}s ({int(scene_plan.total_duration_s * scene_plan.fps)} frames)",
    ]

    # If refining, include previous code and feedback
    if previous_code and refinement_feedback:
        parts.extend([
            f"\n--- REFINEMENT MODE ---",
            f"The user wants changes to the previously generated code.",
            f"FEEDBACK: \"{refinement_feedback}\"",
            f"\nPREVIOUS CODE:\n{previous_code}",
            f"\nApply the requested changes while keeping everything else intact.",
        ])

    prompt = "\n".join(parts)

    try:
        code = await generate_text(
            prompt=prompt,
            system_instruction=system_prompt,
            temperature=0.6,
            max_output_tokens=8192,
        )

        # Strip markdown code fences if the model wrapped them
        code = _strip_code_fences(code)

        logger.info(
            f"Generated {scene_plan.engine.value} code: "
            f"{len(code)} chars, {code.count(chr(10))} lines"
        )
        return code

    except Exception as e:
        logger.error(f"Code generation failed: {e}")
        raise


async def fix_code(
    code: str,
    error_message: str,
    engine: RenderEngine,
) -> str:
    """Ask Gemini to fix broken animation code based on an error message."""

    if engine == RenderEngine.REMOTION:
        system_prompt = REMOTION_SYSTEM_PROMPT
        lang = "TypeScript/React"
    else:
        system_prompt = MANIM_SYSTEM_PROMPT
        lang = "Python/Manim"

    prompt = f"""The following {lang} animation code failed to render.

ERROR:
{error_message}

BROKEN CODE:
{code}

Fix the code so it renders successfully. Keep the same visual design and animations.
Only fix the error — don't change the creative intent.
Output ONLY the fixed code."""

    try:
        fixed = await generate_text(
            prompt=prompt,
            system_instruction=system_prompt,
            temperature=0.3,
            max_output_tokens=8192,
        )
        return _strip_code_fences(fixed)
    except Exception as e:
        logger.error(f"Code fix failed: {e}")
        raise


def _strip_code_fences(code: str) -> str:
    """Remove markdown code fences if present."""
    code = code.strip()

    # Remove opening fence
    for fence in ["```tsx", "```typescript", "```python", "```py", "```jsx", "```"]:
        if code.startswith(fence):
            code = code[len(fence):]
            break

    # Remove closing fence
    if code.endswith("```"):
        code = code[:-3]

    return code.strip()
