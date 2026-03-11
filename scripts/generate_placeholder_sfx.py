"""Generate placeholder sound effects for development/testing.

Creates simple synthesized WAV files so the system can run without 
downloading from Freesound. These are basic tones/noise — not production quality.

Usage:
    python scripts/generate_placeholder_sfx.py
"""

from __future__ import annotations

import json
import math
import struct
import wave
from pathlib import Path


def generate_sine_wave(
    frequency: float,
    duration_ms: int,
    sample_rate: int = 44100,
    amplitude: float = 0.3,
    fade_in_ms: int = 10,
    fade_out_ms: int = 30,
) -> bytes:
    """Generate a sine wave as raw PCM bytes."""
    num_samples = int(sample_rate * duration_ms / 1000)
    fade_in_samples = int(sample_rate * fade_in_ms / 1000)
    fade_out_samples = int(sample_rate * fade_out_ms / 1000)

    samples = []
    for i in range(num_samples):
        t = i / sample_rate
        value = amplitude * math.sin(2 * math.pi * frequency * t)

        # Fade in
        if i < fade_in_samples:
            value *= i / fade_in_samples
        # Fade out
        if i > num_samples - fade_out_samples:
            remaining = num_samples - i
            value *= remaining / fade_out_samples

        samples.append(int(value * 32767))

    return struct.pack(f"<{len(samples)}h", *samples)


def generate_noise_burst(
    duration_ms: int,
    sample_rate: int = 44100,
    amplitude: float = 0.2,
    fade_out_ms: int = 50,
) -> bytes:
    """Generate filtered noise burst."""
    import random

    num_samples = int(sample_rate * duration_ms / 1000)
    fade_out_samples = int(sample_rate * fade_out_ms / 1000)

    samples = []
    prev = 0
    for i in range(num_samples):
        # Low-pass filtered noise
        noise = random.uniform(-1, 1)
        value = 0.7 * prev + 0.3 * noise
        prev = value
        value *= amplitude

        # Exponential decay
        decay = math.exp(-3 * i / num_samples)
        value *= decay

        # Fade out
        if i > num_samples - fade_out_samples:
            remaining = num_samples - i
            value *= remaining / fade_out_samples

        samples.append(int(value * 32767))

    return struct.pack(f"<{len(samples)}h", *samples)


def generate_sweep(
    start_freq: float,
    end_freq: float,
    duration_ms: int,
    sample_rate: int = 44100,
    amplitude: float = 0.25,
) -> bytes:
    """Generate a frequency sweep (for whoosh/riser effects)."""
    num_samples = int(sample_rate * duration_ms / 1000)
    fade_samples = int(sample_rate * 30 / 1000)

    samples = []
    for i in range(num_samples):
        t = i / sample_rate
        progress = i / num_samples
        freq = start_freq + (end_freq - start_freq) * progress
        value = amplitude * math.sin(2 * math.pi * freq * t)

        # Fade in/out
        if i < fade_samples:
            value *= i / fade_samples
        if i > num_samples - fade_samples:
            value *= (num_samples - i) / fade_samples

        samples.append(int(value * 32767))

    return struct.pack(f"<{len(samples)}h", *samples)


def write_wav(filepath: Path, pcm_data: bytes, sample_rate: int = 44100) -> None:
    """Write PCM data to a WAV file."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(filepath), "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)  # 16-bit
        wav.setframerate(sample_rate)
        wav.writeframes(pcm_data)


def generate_all(sfx_dir: Path) -> None:
    """Generate all placeholder SFX."""
    catalog_path = sfx_dir / "catalog.json"
    with open(catalog_path) as f:
        catalog = json.load(f)

    generated = 0
    for entry in catalog["sounds"]:
        filepath = sfx_dir / entry["file"]
        if filepath.exists():
            continue

        category = entry["category"]
        duration_ms = entry["duration_ms"]

        # Generate appropriate placeholder based on category
        if category == "whoosh":
            pcm = generate_sweep(200, 2000, duration_ms, amplitude=0.2)
        elif category == "impact":
            pcm = generate_noise_burst(duration_ms, amplitude=0.4)
        elif category == "transition":
            pcm = generate_sweep(500, 1500, duration_ms, amplitude=0.2)
        elif category == "riser":
            pcm = generate_sweep(100, 3000, duration_ms, amplitude=0.15)
        elif category == "click":
            pcm = generate_sine_wave(2000, duration_ms, amplitude=0.15)
        elif category == "boom":
            pcm = generate_sine_wave(60, duration_ms, amplitude=0.5)
        elif category == "sparkle":
            pcm = generate_sine_wave(4000, duration_ms, amplitude=0.1)
        elif category == "pop":
            pcm = generate_noise_burst(duration_ms, amplitude=0.25)
        elif category == "ambient":
            pcm = generate_sine_wave(200, duration_ms, amplitude=0.05)
        elif category == "notification":
            pcm = generate_sine_wave(880, duration_ms, amplitude=0.15)
        elif category == "typing":
            pcm = generate_noise_burst(duration_ms, amplitude=0.1)
        elif category == "reverse":
            pcm = generate_sweep(2000, 200, duration_ms, amplitude=0.2)
        else:
            pcm = generate_sine_wave(440, duration_ms, amplitude=0.1)

        write_wav(filepath, pcm)
        generated += 1
        print(f"  Generated: {entry['file']}")

    print(f"\nGenerated {generated} placeholder SFX files")
    print("Replace with real CC0 sounds using: python scripts/curate_sfx.py")


if __name__ == "__main__":
    sfx_dir = Path(__file__).parent.parent / "sfx"
    print("Generating placeholder sound effects for development...")
    generate_all(sfx_dir)
    print("Done!")
