"""Audio-Video Muxer — combines rendered video with mixed audio via FFmpeg."""

from __future__ import annotations

import logging
import subprocess
import uuid
from pathlib import Path

from api.config import settings

logger = logging.getLogger(__name__)


class Muxer:
    """Muxes video and audio files together using FFmpeg."""

    def __init__(self, output_dir: Path | None = None):
        self.output_dir = output_dir or settings.output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def mux(
        self,
        video_path: Path,
        audio_path: Path,
        audio_codec: str = "aac",
        audio_bitrate: str = "192k",
    ) -> Path:
        """Combine video and audio into a single MP4 file.

        Args:
            video_path: Path to the video file (no audio or will be replaced).
            audio_path: Path to the audio file (WAV/MP3).
            audio_codec: Audio codec for output.
            audio_bitrate: Audio bitrate.

        Returns:
            Path to the final muxed MP4.
        """
        job_id = str(uuid.uuid4())[:8]
        output_path = self.output_dir / f"final_{job_id}.mp4"

        cmd = [
            "ffmpeg",
            "-y",  # Overwrite output
            "-i", str(video_path),
            "-i", str(audio_path),
            "-c:v", "copy",  # Don't re-encode video
            "-c:a", audio_codec,
            "-b:a", audio_bitrate,
            "-shortest",  # Match shortest stream duration
            "-movflags", "+faststart",  # Web-optimized MP4
            str(output_path),
        ]

        logger.info(f"Muxing video + audio → {output_path}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
            )

            if result.returncode != 0:
                error = result.stderr
                logger.error(f"FFmpeg mux failed: {error}")
                raise MuxError(f"FFmpeg muxing failed: {error}")

            if not output_path.exists():
                raise MuxError("Muxed file not found after FFmpeg completed")

            logger.info(f"Mux complete: {output_path}")
            return output_path

        except subprocess.TimeoutExpired:
            raise MuxError("FFmpeg muxing timed out after 2 minutes")
        except MuxError:
            raise
        except Exception as e:
            raise MuxError(f"Muxing error: {e}")

    def add_audio_to_silent_video(self, video_path: Path, audio_path: Path) -> Path:
        """Add audio to a video that has no audio track."""
        return self.mux(video_path, audio_path)

    def post_process(
        self,
        video_path: Path,
        crf: int = 18,
        preset: str = "slow",
    ) -> Path:
        """Post-process a video for optimal quality and file size.

        Re-encodes with optimal H.264 settings.
        """
        job_id = str(uuid.uuid4())[:8]
        output_path = self.output_dir / f"optimized_{job_id}.mp4"

        cmd = [
            "ffmpeg",
            "-y",
            "-i", str(video_path),
            "-c:v", "libx264",
            "-crf", str(crf),
            "-preset", preset,
            "-pix_fmt", "yuv420p",  # Broad compatibility
            "-c:a", "copy",  # Keep audio as-is
            "-movflags", "+faststart",
            str(output_path),
        ]

        logger.info(f"Post-processing video: crf={crf}, preset={preset}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode != 0:
                logger.warning(f"Post-processing failed, returning original: {result.stderr}")
                return video_path

            logger.info(f"Post-processing complete: {output_path}")
            return output_path

        except Exception as e:
            logger.warning(f"Post-processing error, returning original: {e}")
            return video_path


class MuxError(Exception):
    """Raised when audio-video muxing fails."""
    pass
