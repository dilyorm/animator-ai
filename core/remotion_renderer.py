"""Remotion Renderer — writes generated TSX code and renders via subprocess.

Supports two modes:
  1. MANIFEST MODE (new) — receives a JSON props file, uses ManifestVideo composition
  2. LEGACY MODE — receives raw TSX code, writes a component + renders it
"""

from __future__ import annotations

import json
import logging
import subprocess
import uuid
from pathlib import Path

from api.config import settings

logger = logging.getLogger(__name__)


class RemotionRenderer:
    """Renders Remotion React compositions to MP4 video."""

    def __init__(
        self,
        remotion_dir: Path | None = None,
        output_dir: Path | None = None,
    ):
        self.remotion_dir = remotion_dir or settings.remotion_dir
        self.output_dir = output_dir or settings.output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.compositions_dir = self.remotion_dir / "src" / "compositions"
        self.compositions_dir.mkdir(parents=True, exist_ok=True)

    async def render(
        self,
        code: str,
        width: int = 1920,
        height: int = 1080,
        fps: int = 30,
        duration_s: float = 10.0,
        codec: str = "h264",
    ) -> Path:
        """Render Remotion TSX code to an MP4 file.

        Args:
            code: The React/TSX component code.
            width: Output width in pixels.
            height: Output height in pixels.
            fps: Frames per second.
            duration_s: Total video duration in seconds.
            codec: Output codec (h264, h265, vp8, vp9).

        Returns:
            Path to the rendered MP4 file.
        """
        job_id = str(uuid.uuid4())[:8]
        composition_id = f"Generated_{job_id}"
        duration_frames = int(duration_s * fps)

        # Write the component file
        component_file = self.compositions_dir / f"{composition_id}.tsx"
        component_file.write_text(code, encoding="utf-8")

        # Write a dynamic registration file
        self._write_registration(composition_id, width, height, fps, duration_frames)

        # Output path
        output_path = self.output_dir / f"remotion_{job_id}.mp4"

        # Build render command
        cmd = [
            "npx", "remotion", "render",
            str(self.remotion_dir / "src" / "index.ts"),
            composition_id,
            str(output_path),
            "--codec", codec,
            "--width", str(width),
            "--height", str(height),
            "--disable-web-security",
        ]

        logger.info(f"Rendering Remotion composition: {composition_id}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600,  # 10-minute timeout
                cwd=str(self.remotion_dir),
                env=self._get_env(),
            )

            if result.returncode != 0:
                error_msg = result.stderr or result.stdout
                logger.error(f"Remotion render failed:\n{error_msg}")
                raise RemotionRenderError(f"Remotion rendering failed: {error_msg}")

            if not output_path.exists():
                raise RemotionRenderError("Remotion rendered but output file not found")

            logger.info(f"Remotion render complete: {output_path}")
            return output_path

        except subprocess.TimeoutExpired:
            raise RemotionRenderError("Remotion rendering timed out after 10 minutes")
        except RemotionRenderError:
            raise
        except Exception as e:
            raise RemotionRenderError(f"Remotion rendering error: {e}")
        finally:
            # Clean up the generated component file (optional, keep for debugging)
            pass

    def _write_registration(
        self,
        composition_id: str,
        width: int,
        height: int,
        fps: int,
        duration_frames: int,
    ) -> None:
        """Write a dynamic composition registration file for Remotion."""
        reg_content = f"""// Auto-generated composition registration
import {{ Composition }} from 'remotion';
import Component from './compositions/{composition_id}';

export const {composition_id}Registration = () => (
  <Composition
    id="{composition_id}"
    component={{Component}}
    durationInFrames={{{duration_frames}}}
    fps={{{fps}}}
    width={{{width}}}
    height={{{height}}}
  />
);
"""
        reg_file = self.remotion_dir / "src" / f"reg_{composition_id}.tsx"
        reg_file.write_text(reg_content, encoding="utf-8")

        # Update the main Root.tsx to include this composition
        self._update_root(composition_id)

    def _update_root(self, composition_id: str) -> None:
        """Add the new composition to Root.tsx."""
        root_file = self.remotion_dir / "src" / "Root.tsx"

        if not root_file.exists():
            # Create Root.tsx from scratch
            content = f"""import {{ Composition }} from 'remotion';
import Component from './compositions/{composition_id}';

export const RemotionRoot: React.FC = () => {{
  return (
    <>
      <Composition
        id="{composition_id}"
        component={{Component}}
        durationInFrames={{300}}
        fps={{30}}
        width={{1920}}
        height={{1080}}
      />
    </>
  );
}};
"""
            root_file.write_text(content, encoding="utf-8")
        else:
            # For simplicity, overwrite with just this composition
            content = f"""import {{ Composition }} from 'remotion';
import Component from './compositions/{composition_id}';

export const RemotionRoot: React.FC = () => {{
  return (
    <>
      <Composition
        id="{composition_id}"
        component={{Component}}
        durationInFrames={{300}}
        fps={{30}}
        width={{1920}}
        height={{1080}}
      />
    </>
  );
}};
"""
            root_file.write_text(content, encoding="utf-8")

    def _get_env(self) -> dict[str, str]:
        """Build environment variables for the Remotion subprocess."""
        import os

        env = os.environ.copy()
        # Ensure Node.js can find the project
        env["NODE_ENV"] = "production"
        # Chromium flags required for running inside Docker containers
        env["CHROMIUM_FLAGS"] = "--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage --disable-gpu"
        return env


    # ── Manifest-based rendering (new) ──────────────────────────────────────

    async def render_manifest(
        self,
        props_path: Path,
        width: int = 1920,
        height: int = 1080,
        fps: int = 30,
        duration_s: float = 10.0,
        codec: str = "h264",
    ) -> Path:
        """Render using the ManifestPlayer composition — zero code generation.

        The ManifestVideo composition in Root.tsx reads the props JSON and
        renders deterministically via smart components.

        Args:
            props_path: Path to the JSON file containing manifest props.
            width: Output width in pixels.
            height: Output height in pixels.
            fps: Frames per second.
            duration_s: Total video duration in seconds.
            codec: Output codec.

        Returns:
            Path to the rendered MP4 file.
        """
        job_id = str(uuid.uuid4())[:8]
        duration_frames = int(duration_s * fps)
        output_path = self.output_dir / f"manifest_{job_id}.mp4"

        cmd = [
            "npx", "remotion", "render",
            str(self.remotion_dir / "src" / "index.ts"),
            "ManifestVideo",
            str(output_path),
            "--codec", codec,
            "--width", str(width),
            "--height", str(height),
            "--props", str(props_path),
            "--disable-web-security",
        ]

        logger.info(
            f"Rendering manifest video: {output_path.name} "
            f"({width}x{height} @ {fps}fps, {duration_s:.1f}s)"
        )

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600,
                cwd=str(self.remotion_dir),
                env=self._get_env(),
            )

            if result.returncode != 0:
                error_msg = result.stderr or result.stdout
                logger.error(f"Remotion manifest render failed:\n{error_msg}")
                raise RemotionRenderError(
                    f"Manifest rendering failed: {error_msg}"
                )

            if not output_path.exists():
                raise RemotionRenderError(
                    "Manifest rendered but output file not found"
                )

            logger.info(f"Manifest render complete: {output_path}")
            return output_path

        except subprocess.TimeoutExpired:
            raise RemotionRenderError(
                "Manifest rendering timed out after 10 minutes"
            )
        except RemotionRenderError:
            raise
        except Exception as e:
            raise RemotionRenderError(f"Manifest rendering error: {e}")


class RemotionRenderError(Exception):
    """Raised when Remotion rendering fails."""
    pass
