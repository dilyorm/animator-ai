"""Audio Mixer — assembles SFX placements into a single audio track."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from pydub import AudioSegment
from pydub.generators import Sine

from api.config import settings
from api.models import SFXPlacement

logger = logging.getLogger(__name__)


class AudioMixer:
    """Mixes multiple sound effects into a single audio track."""

    def __init__(
        self,
        sfx_dir: Path | None = None,
        output_dir: Path | None = None,
    ):
        self.sfx_dir = sfx_dir or settings.sfx_dir
        self.output_dir = output_dir or settings.output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def mix(
        self,
        placements: list[SFXPlacement],
        total_duration_ms: int,
        output_format: str = "wav",
    ) -> Path:
        """Mix SFX placements into a single audio track.

        Args:
            placements: List of SFX placements with timing and volume.
            total_duration_ms: Total audio duration in milliseconds.
            output_format: Output format (wav, mp3).

        Returns:
            Path to the mixed audio file.
        """
        if not placements:
            # Generate silence
            return self._generate_silence(total_duration_ms, output_format)

        # Create a silent base track
        base = AudioSegment.silent(duration=total_duration_ms)

        for placement in placements:
            try:
                sfx_path = self.sfx_dir / placement.file
                if not sfx_path.exists():
                    logger.warning(f"SFX file not found: {sfx_path}, generating placeholder")
                    # Generate a subtle placeholder tone
                    sfx = self._generate_placeholder(placement)
                else:
                    sfx = AudioSegment.from_file(sfx_path)

                # Adjust volume (pydub uses dB, convert from 0-1 scale)
                if placement.volume < 1.0:
                    volume_db = 20 * _safe_log10(placement.volume)
                    sfx = sfx + volume_db

                # Apply fade in/out
                if placement.fade_in_ms > 0:
                    sfx = sfx.fade_in(min(placement.fade_in_ms, len(sfx)))
                if placement.fade_out_ms > 0:
                    sfx = sfx.fade_out(min(placement.fade_out_ms, len(sfx)))

                # Overlay at the specified position
                start_pos = min(placement.start_ms, total_duration_ms - 1)
                base = base.overlay(sfx, position=start_pos)

                logger.debug(
                    f"Mixed SFX {placement.sfx_id} at {placement.start_ms}ms "
                    f"(vol={placement.volume:.1f})"
                )

            except Exception as e:
                logger.warning(f"Failed to mix SFX {placement.sfx_id}: {e}")
                continue

        # Normalize audio levels
        base = self._normalize(base)

        # Export
        job_id = str(uuid.uuid4())[:8]
        output_path = self.output_dir / f"audio_{job_id}.{output_format}"
        base.export(str(output_path), format=output_format)

        logger.info(f"Audio mix complete: {output_path} ({total_duration_ms}ms)")
        return output_path

    def _generate_silence(self, duration_ms: int, output_format: str) -> Path:
        """Generate a silent audio file."""
        silence = AudioSegment.silent(duration=duration_ms)
        job_id = str(uuid.uuid4())[:8]
        output_path = self.output_dir / f"audio_{job_id}.{output_format}"
        silence.export(str(output_path), format=output_format)
        return output_path

    def _generate_placeholder(self, placement: SFXPlacement) -> AudioSegment:
        """Generate a subtle placeholder sound when the actual SFX file is missing."""
        # Generate a very short, quiet sine wave as a placeholder
        duration = min(200, 500)  # 200ms default
        freq = 440  # A4 note

        # Use pydub's Sine generator
        tone = Sine(freq).to_audio_segment(duration=duration)
        tone = tone - 30  # Very quiet (-30dB)
        tone = tone.fade_in(20).fade_out(50)

        return tone

    def _normalize(self, audio: AudioSegment, target_dbfs: float = -14.0) -> AudioSegment:
        """Normalize audio to a target loudness."""
        if audio.dBFS == float("-inf"):
            return audio  # Silent audio

        change_in_dbfs = target_dbfs - audio.dBFS
        # Don't amplify too much, only reduce if too loud
        if change_in_dbfs < -1:
            return audio + change_in_dbfs
        return audio


def _safe_log10(x: float) -> float:
    """Safe log10 that handles 0."""
    import math

    if x <= 0:
        return -60  # -60dB floor
    return math.log10(x)
