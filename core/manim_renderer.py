"""Manim Renderer — writes generated Manim code to disk and renders via subprocess."""

from __future__ import annotations

import asyncio
import logging
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from api.config import settings

logger = logging.getLogger(__name__)


class ManimRenderer:
    """Renders Manim scene code to MP4 video."""

    def __init__(self, output_dir: Path | None = None):
        self.output_dir = output_dir or settings.output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def render(
        self,
        code: str,
        scene_name: str = "GeneratedScene",
        width: int = 1920,
        height: int = 1080,
        fps: int = 30,
        quality: str = "high",  # low, medium, high
    ) -> Path:
        """Render Manim code to an MP4 file.

        Args:
            code: The Manim Python source code.
            scene_name: The Scene class name to render.
            width: Output width in pixels.
            height: Output height in pixels.
            fps: Frames per second.
            quality: Render quality preset (low/medium/high).

        Returns:
            Path to the rendered MP4 file.

        Raises:
            RenderError: If rendering fails or times out.
        """
        job_id = str(uuid.uuid4())[:8]

        # Write code to a temp directory
        temp_dir = Path(tempfile.mkdtemp(prefix="animator_manim_"))
        scene_file = temp_dir / f"scene_{job_id}.py"
        scene_file.write_text(code, encoding="utf-8")

        media_dir = temp_dir / "media"

        # Use --resolution "W,H" (v0.18+). Explicitly set --fps too.
        cmd = [
            sys.executable, "-m", "manim", "render",
            "--fps", str(fps),
            "--resolution", f"{width},{height}",
            "--format", "mp4",
            "--media_dir", str(media_dir),
            "--disable_caching",
            "--log-level", "DEBUG",
            str(scene_file),
            scene_name,
        ]

        logger.info(f"[{job_id}] Rendering Manim scene: {' '.join(cmd)}")

        try:
            # Use asyncio.to_thread + subprocess.run instead of
            # asyncio.create_subprocess_exec, which raises NotImplementedError
            # on Windows when uvicorn overrides the event loop.
            result: subprocess.CompletedProcess = await asyncio.wait_for(
                asyncio.to_thread(
                    subprocess.run,
                    cmd,
                    capture_output=True,
                    cwd=str(temp_dir),
                    timeout=290,  # inner subprocess timeout (slightly under outer)
                ),
                timeout=300,
            )

            stdout_text = result.stdout.decode(errors="replace") if result.stdout else ""
            stderr_text = result.stderr.decode(errors="replace") if result.stderr else ""

            # Always log stderr — it contains Manim progress info
            if stderr_text:
                logger.debug(f"[{job_id}] Manim stderr:\n{stderr_text}")
            if stdout_text:
                logger.debug(f"[{job_id}] Manim stdout:\n{stdout_text}")

            if result.returncode != 0:
                combined = (stderr_text + "\n" + stdout_text).strip()
                logger.error(f"[{job_id}] Manim render failed (rc={result.returncode}):\n{combined}")
                raise RenderError(
                    f"Manim rendering failed (exit {result.returncode}):\n{combined}"
                )

            # Find the output video file
            video_path = self._find_output_video(media_dir, scene_name)
            if not video_path:
                logger.error(
                    f"[{job_id}] Manim exited 0 but no MP4 found under {media_dir}. "
                    f"stderr:\n{stderr_text}"
                )
                raise RenderError(
                    f"Manim rendered successfully but output MP4 not found.\n"
                    f"stderr: {stderr_text[:800]}"
                )

            # Move to permanent output directory
            final_path = self.output_dir / f"manim_{job_id}.mp4"
            video_path.rename(final_path)

            logger.info(f"[{job_id}] Manim render complete: {final_path}")
            return final_path

        except asyncio.TimeoutError:
            raise RenderError("Manim rendering timed out after 5 minutes")
        except RenderError:
            raise
        except Exception as e:
            logger.exception(f"[{job_id}] Unexpected error during Manim render")
            raise RenderError(f"Manim rendering error: {e}") from e

    def _find_output_video(self, media_dir: Path, scene_name: str) -> Path | None:
        """Search the Manim media directory tree for the rendered MP4.

        Manim writes to a path like:
            media/videos/<stem>/<resolution>/SceneName.mp4
        We try increasingly broad glob patterns to find it.
        """
        if not media_dir.exists():
            return None

        # Pattern 1: exact scene name match anywhere in tree
        for mp4 in media_dir.rglob("*.mp4"):
            if mp4.stem == scene_name:
                return mp4

        # Pattern 2: stem starts with scene name (Manim sometimes appends suffixes)
        for mp4 in media_dir.rglob("*.mp4"):
            if mp4.stem.startswith(scene_name):
                return mp4

        # Pattern 3: any mp4 inside a videos/ subdirectory (standard Manim layout)
        for mp4 in media_dir.rglob("videos/**/*.mp4"):
            return mp4

        # Pattern 4: absolute last resort — any mp4 anywhere under media_dir
        all_mp4s = list(media_dir.rglob("*.mp4"))
        if all_mp4s:
            # Prefer the largest file (most likely the full render, not a partial)
            return max(all_mp4s, key=lambda p: p.stat().st_size)

        return None


class RenderError(Exception):
    """Raised when Manim rendering fails."""
    pass
