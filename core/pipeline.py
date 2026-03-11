"""Pipeline — orchestrates the full generation flow from prompt to final video.

Manim-only 7-step flow:
  1. Generate manifest   (Gemini JSON analysis)
  2. Generate images     (Gemini image gen + rembg bg removal)
  3. Generate Manim code (Gemini code gen from manifest)
  4. Render Manim        (subprocess, with retry/fix loop)
  5. Select SFX          (catalog lookup)
  6. Mix audio           (pydub)
  7. Mux video + audio   (ffmpeg)
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from api.config import settings
from api.models import (
    AnimationEvent,
    JobState,
    JobStatus,
    SFXCue,
    SFXIntensity,
)
from core.audio_mixer import AudioMixer
from core.image_generator import ImageGenerator
from core.manim_generator import fix_manim_code, generate_manim_code
from core.manim_renderer import ManimRenderer, RenderError
from core.manifest import VideoManifest
from core.manifest_analyzer import generate_manifest
from core.muxer import Muxer, MuxError
from core.sfx_manager import SFXManager

logger = logging.getLogger(__name__)


class Pipeline:
    """Orchestrates the entire motion design generation pipeline (Manim-only)."""

    def __init__(self):
        self.sfx_manager = SFXManager()
        self.audio_mixer = AudioMixer()
        self.muxer = Muxer()
        self.manim_renderer = ManimRenderer()
        self.image_generator = ImageGenerator()

    async def run(self, job: JobState, on_update=None) -> JobState:
        """Run the full 7-step Manim generation pipeline."""
        try:
            # ── Step 1: Generate Manifest ─────────────────────────────────
            job.status = JobStatus.ANALYZING
            job.progress = 0.05
            job.message = "Analyzing your prompt and designing the animation..."
            if on_update:
                await on_update(job)

            manifest = await generate_manifest(
                prompt=job.prompt,
                duration=job.duration,
                style=job.style,
                aspect_ratio=job.aspect_ratio,
                uploaded_assets=getattr(job, "uploaded_assets", None),
                brand_colors=getattr(job, "brand_colors", None),
            )
            job.manifest = manifest

            logger.info(
                f"[{job.job_id}] Manifest: {len(manifest.scenes)} scenes, "
                f"{manifest.total_frames} frames @ {manifest.fps} fps"
            )

            # ── Step 2: Generate Images ───────────────────────────────────
            job.status = JobStatus.GENERATING_IMAGES
            job.progress = 0.15
            job.message = "Generating image assets..."
            if on_update:
                await on_update(job)

            await self._generate_needed_images(manifest)

            # ── Step 3: Generate Manim Code ───────────────────────────────
            job.status = JobStatus.GENERATING_CODE
            job.progress = 0.30
            job.message = "Writing Manim animation code..."
            if on_update:
                await on_update(job)

            code = await generate_manim_code(
                manifest=manifest,
                original_prompt=job.prompt,
                previous_code=job.previous_code,
                refinement_feedback=job.refinement_feedback,
            )
            job.generated_code = code

            logger.info(f"[{job.job_id}] Generated {len(code)} chars of Manim code")

            # ── Step 4: Render Manim (with retry loop) ────────────────────
            job.status = JobStatus.RENDERING
            job.progress = 0.45
            job.message = "Rendering animation with Manim..."
            if on_update:
                await on_update(job)

            video_path = await self._render_with_retries(
                code=code,
                manifest=manifest,
                job=job,
                on_update=on_update,
            )
            job.video_path = str(video_path)

            # ── Step 5–7: SFX, Mix, Mux ───────────────────────────────────
            if job.include_sfx:
                await self._process_sfx(job, manifest, on_update)
            else:
                job.output_path = str(video_path)

            # ── Done ──────────────────────────────────────────────────────
            job.status = JobStatus.COMPLETE
            job.progress = 1.0
            job.message = "Motion design generated successfully!"
            job.completed_at = datetime.utcnow()
            if on_update:
                await on_update(job)

            logger.info(f"[{job.job_id}] Pipeline complete: {job.output_path}")
            return job

        except Exception as e:
            job.status = JobStatus.ERROR
            job.error = str(e)
            job.message = f"Generation failed: {str(e)[:200]}"
            if on_update:
                await on_update(job)
            logger.error(f"[{job.job_id}] Pipeline failed: {e}", exc_info=True)
            return job

    # ── Image Generation ───────────────────────────────────────────────────────

    async def _generate_needed_images(self, manifest: VideoManifest) -> None:
        """Scan manifest for image elements that need AI generation."""
        for scene in manifest.scenes:
            for elem in scene.elements:
                if elem.image_style and elem.image_style.src:
                    src = elem.image_style.src
                    if src.startswith("GENERATE:"):
                        description = src[9:].strip()
                        logger.info(f"Generating image: {description}")
                        path = await self.image_generator.generate(
                            prompt=description,
                            style=manifest.mood,
                            remove_bg=True,
                        )
                        if path:
                            elem.image_style.src = str(path)
                            manifest.generated_images.append(str(path))
                        else:
                            logger.warning(f"Image generation failed for: {description}")
                            elem.image_style.src = ""

    # ── Manim Rendering with Retry Loop ───────────────────────────────────────

    async def _render_with_retries(
        self,
        code: str,
        manifest: VideoManifest,
        job: JobState,
        on_update=None,
    ) -> Path:
        """Render Manim code with an automatic fix-and-retry loop."""
        max_retries = settings.max_retries
        current_code = code

        for attempt in range(1, max_retries + 1):
            try:
                return await self.manim_renderer.render(
                    code=current_code,
                    width=manifest.width,
                    height=manifest.height,
                    fps=manifest.fps,
                )

            except RenderError as e:
                error_msg = str(e)
                job.retry_count = attempt
                logger.warning(
                    f"[{job.job_id}] Render attempt {attempt}/{max_retries} failed: "
                    f"{error_msg[:300]}"
                )

                if attempt < max_retries:
                    job.progress = 0.45 + 0.05 * attempt
                    job.message = f"Fixing animation code (attempt {attempt + 1}/{max_retries})..."
                    if on_update:
                        await on_update(job)

                    current_code = await fix_manim_code(
                        code=current_code,
                        error_message=error_msg,
                    )
                    job.generated_code = current_code
                else:
                    raise RenderError(
                        f"Rendering failed after {max_retries} attempts. "
                        f"Last error: {error_msg[:400]}"
                    )

        raise RenderError("Rendering failed: no attempts made")

    # ── SFX Processing ─────────────────────────────────────────────────────────

    async def _process_sfx(
        self, job: JobState, manifest: VideoManifest, on_update=None
    ) -> None:
        """Steps 5–7: select SFX, mix audio, mux into final video."""
        # Step 5: Select SFX
        job.status = JobStatus.SELECTING_SFX
        job.progress = 0.70
        job.message = "Selecting sound effects..."
        if on_update:
            await on_update(job)

        all_cues: list[SFXCue] = self._manifest_to_sfx_cues(manifest)
        placements = self.sfx_manager.select_for_cues(all_cues)
        job.sfx_placements = placements

        # Step 6: Mix audio
        job.status = JobStatus.MIXING_AUDIO
        job.progress = 0.82
        job.message = "Mixing sound effects..."
        if on_update:
            await on_update(job)

        total_duration_ms = int(manifest.total_duration_s * 1000)
        audio_path = self.audio_mixer.mix(
            placements=placements,
            total_duration_ms=total_duration_ms,
        )
        job.audio_path = str(audio_path)

        # Step 7: Mux video + audio
        job.status = JobStatus.MUXING
        job.progress = 0.92
        job.message = "Combining video and audio..."
        if on_update:
            await on_update(job)

        try:
            video_path = Path(job.video_path)
            output_path = self.muxer.mux(
                video_path=video_path,
                audio_path=audio_path,
            )
            job.output_path = str(output_path)
        except MuxError as e:
            logger.warning(f"[{job.job_id}] Muxing failed, using video-only: {e}")
            job.output_path = job.video_path

    def _manifest_to_sfx_cues(self, manifest: VideoManifest) -> list[SFXCue]:
        """Convert manifest element animations to SFX cues."""
        cues: list[SFXCue] = []
        scene_offset_frames = 0

        enter_to_event: dict[str, AnimationEvent] = {
            "slide_up": AnimationEvent.SLIDE_IN,
            "slide_down": AnimationEvent.SLIDE_IN,
            "slide_left": AnimationEvent.FLY_IN,
            "slide_right": AnimationEvent.FLY_IN,
            "pop_in": AnimationEvent.POP_IN,
            "scale_in": AnimationEvent.SCALE_UP,
            "spin_in": AnimationEvent.ROTATE,
            "bounce_in": AnimationEvent.BOUNCE,
            "fade_in": AnimationEvent.FADE_IN,
            "typewriter": AnimationEvent.TEXT_TYPEWRITER,
            "draw_stroke": AnimationEvent.DRAW,
            "grow_from_center": AnimationEvent.SCALE_UP,
            "blur_in": AnimationEvent.FADE_IN,
            "wipe_in": AnimationEvent.SCENE_TRANSITION,
        }

        for scene in manifest.scenes:
            if scene.transition_in != "cut":
                cues.append(SFXCue(
                    event=AnimationEvent.SCENE_TRANSITION,
                    timestamp_s=scene_offset_frames / manifest.fps,
                    intensity=SFXIntensity.MEDIUM,
                    description=f"Scene transition: {scene.transition_in}",
                ))

            for elem in scene.elements:
                anim = elem.animation
                enter_type = (
                    anim.enter.value if hasattr(anim.enter, "value") else str(anim.enter)
                )
                event = enter_to_event.get(enter_type, AnimationEvent.FADE_IN)
                timestamp_s = (
                    (scene_offset_frames + elem.start_frame + anim.delay_frames)
                    / manifest.fps
                )
                cues.append(SFXCue(
                    event=event,
                    timestamp_s=timestamp_s,
                    intensity=SFXIntensity.MEDIUM,
                    description=f"{elem.type} enters with {enter_type}",
                ))

            scene_offset_frames += scene.duration_frames

        return cues
