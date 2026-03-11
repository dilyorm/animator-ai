"""Generate high-quality SFX for the Animator motion design pipeline.

Uses numpy and scipy to synthesize professional-sounding motion design sound effects.
Produces 12 distinct sonic characters (whoosh, impact, click, boom, riser, sparkle,
pop, transition, ambient, notification, typing, reverse) that are clearly different
from one another and appropriate for their animation event.

Run once to replace the basic placeholder tones from generate_placeholder_sfx.py:

    python scripts/generate_hq_sfx.py
"""

from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

try:
    from scipy.signal import butter, chirp, sosfilt

    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

SR = 44100  # sample rate


# ── Low-level DSP helpers ─────────────────────────────────────────────────────


def write_wav(filepath: Path, samples: np.ndarray) -> None:
    """Write float64 samples (−1..1) to a 16-bit mono WAV file."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -0.999, 0.999)
    i16 = (clipped * 32767).astype("<i2")
    with wave.open(str(filepath), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(i16.tobytes())


def ns(ms: float) -> int:
    """Milliseconds → number of samples."""
    return max(1, int(SR * ms / 1000))


def ta(ms: float) -> np.ndarray:
    """Time array in seconds for a given duration in ms."""
    return np.linspace(0, ms / 1000, ns(ms))


def adsr(
    length: int,
    atk: float = 0.02,   # fraction of total length
    dec: float = 0.10,
    sus: float = 0.80,
    rel: float = 0.20,
) -> np.ndarray:
    """ADSR envelope — all params are fractions of total length."""
    env = np.zeros(length)
    a = int(length * atk)
    d = int(length * dec)
    r = int(length * rel)
    s = max(0, length - a - d - r)
    if a:
        env[:a] = np.linspace(0, 1.0, a)
    if d:
        env[a : a + d] = np.linspace(1.0, sus, d)
    if s:
        env[a + d : a + d + s] = sus
    if r:
        tail_start = sus if (s or d) else 1.0
        env[-r:] = np.linspace(tail_start, 0.0, r)
    return env


def exp_env(length: int, tau: float = 5.0) -> np.ndarray:
    """Exponential decay (higher tau = faster decay)."""
    return np.exp(-tau * np.linspace(0, 1.0, length))


def bpf(sig: np.ndarray, lo: float, hi: float, order: int = 2) -> np.ndarray:
    if HAS_SCIPY and 0 < lo < hi < SR / 2 - 1:
        sos = butter(order, [lo, hi], btype="bandpass", fs=SR, output="sos")
        return sosfilt(sos, sig).astype(np.float64)
    return sig


def hpf(sig: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    if HAS_SCIPY and 0 < cutoff < SR / 2 - 1:
        sos = butter(order, cutoff, btype="highpass", fs=SR, output="sos")
        return sosfilt(sos, sig).astype(np.float64)
    return sig


def lpf(sig: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    if HAS_SCIPY and 0 < cutoff < SR / 2 - 1:
        sos = butter(order, cutoff, btype="lowpass", fs=SR, output="sos")
        return sosfilt(sos, sig).astype(np.float64)
    return sig


def norm(sig: np.ndarray, peak: float = 0.85) -> np.ndarray:
    mx = np.max(np.abs(sig))
    return sig * (peak / mx) if mx > 1e-9 else sig


def freq_sweep(dur_ms: float, f0: float, f1: float) -> np.ndarray:
    """Logarithmic frequency chirp."""
    tv = ta(dur_ms)
    if HAS_SCIPY:
        return chirp(tv, f0=f0, f1=f1, t1=tv[-1], method="logarithmic")
    # Fallback manual chirp
    freq = np.logspace(np.log10(max(f0, 1)), np.log10(max(f1, 1)), len(tv))
    phase = np.cumsum(2 * np.pi * freq / SR)
    return np.sin(phase)


# ── Per-category generators ───────────────────────────────────────────────────


def gen_whoosh(dur_ms: int, f0: float = 400, f1: float = 5000, reverse: bool = False) -> np.ndarray:
    """Air movement whoosh — bright, directional, velocity-pitched."""
    nn = ns(dur_ms)
    rng = np.random.default_rng(42)

    lo, hi = (f1, f0) if reverse else (f0, f1)
    sweep = freq_sweep(dur_ms, lo, hi)

    noise = rng.standard_normal(nn)
    noise = bpf(noise, max(min(f0, f1) * 0.4, 80), min(max(f0, f1) * 1.8, 20000))

    sig = sweep * 0.38 + noise * 0.62

    if reverse:
        env = adsr(nn, atk=0.6, dec=0.0, sus=1.0, rel=0.05)
        sig *= env[::-1]
    else:
        env = adsr(nn, atk=0.04, dec=0.76, sus=0.0, rel=0.20)
        sig *= env

    return norm(sig)


def gen_impact(dur_ms: int, heavy: bool = True) -> np.ndarray:
    """Percussive thud — sub-bass body + transient crack."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)
    rng = np.random.default_rng(1)

    freq = 55 if heavy else 110
    thud = np.sin(2 * np.pi * freq * tv) + np.sin(2 * np.pi * freq * 1.5 * tv) * 0.35
    thud = lpf(thud, 220 if heavy else 350)
    thud *= exp_env(nn, tau=3.5 if heavy else 7.0) * (0.72 if heavy else 0.45)

    crack = rng.standard_normal(nn)
    crack = bpf(crack, 180, 7000 if heavy else 5000)
    crack *= exp_env(nn, tau=14.0) * (0.82 if heavy else 0.55)

    sig = thud * 0.55 + crack * 0.45
    return norm(sig)


def gen_click(dur_ms: int, soft: bool = False) -> np.ndarray:
    """Short UI click — transient + harmonic content."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)
    rng = np.random.default_rng(2)

    freq = 1100 if soft else 2600
    tone = np.sin(2 * np.pi * freq * tv) + np.sin(2 * np.pi * freq * 2 * tv) * 0.22
    tone *= exp_env(nn, tau=24.0)

    noise = rng.standard_normal(nn)
    noise = hpf(noise, 900 if soft else 2000)
    noise *= exp_env(nn, tau=33.0) * 0.38

    sig = tone * 0.62 + noise * 0.38
    return norm(sig, peak=0.55)


def gen_click_snap(dur_ms: int) -> np.ndarray:
    """Extra-crisp snap click — broadband transient."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)
    rng = np.random.default_rng(14)

    noise = rng.standard_normal(nn)
    noise = bpf(noise, 1200, 14000)
    noise *= exp_env(nn, tau=28.0) * 0.6

    tone = np.sin(2 * np.pi * 3800 * tv) + np.sin(2 * np.pi * 5600 * tv) * 0.3
    tone *= exp_env(nn, tau=32.0) * 0.4

    sig = noise * 0.58 + tone * 0.42
    sig[: ns(2)] *= np.linspace(0, 1, ns(2))  # 2 ms attack
    return norm(sig, peak=0.65)


def gen_boom(dur_ms: int, sub: bool = True) -> np.ndarray:
    """Deep cinematic boom — sub-bass + mid thud + transient crack."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)
    rng = np.random.default_rng(3)

    sub_bass = np.sin(2 * np.pi * 48 * tv) + np.sin(2 * np.pi * 72 * tv) * 0.55
    sub_bass = lpf(sub_bass, 130)
    sub_bass *= exp_env(nn, tau=2.2)

    mid = np.sin(2 * np.pi * 110 * tv) * 0.32
    mid += np.sin(2 * np.pi * 160 * tv) * 0.18
    mid *= exp_env(nn, tau=5.0)

    trans = rng.standard_normal(nn)
    trans = bpf(trans, 90, 1800)
    trans *= exp_env(nn, tau=9.0) * 0.45

    sig = sub_bass * 0.50 + mid * 0.25 + trans * 0.25
    return norm(sig)


def gen_riser(dur_ms: int) -> np.ndarray:
    """Cinematic tension riser — rising sweep + building noise + harmonics."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)
    rng = np.random.default_rng(4)

    s1 = freq_sweep(dur_ms, 70, 3500)
    s2 = freq_sweep(dur_ms, 140, 7000) * 0.38
    s3 = freq_sweep(dur_ms, 210, 10500) * 0.18

    noise = rng.standard_normal(nn)
    noise = bpf(noise, 400, 14000)
    noise *= np.linspace(0.0, 0.55, nn)

    amp = np.linspace(0.05, 1.0, nn) ** 1.3

    sig = (s1 + s2 + s3 + noise) * amp
    return norm(sig)


def gen_sparkle(dur_ms: int, kind: str = "shimmer") -> np.ndarray:
    """High-frequency musical sparkle — bell, shimmer, or star variants."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)
    sig = np.zeros(nn)

    if kind == "chime":
        # Bell partials with realistic inharmonicity
        for freq, amp_coef, decay_tau in [
            (2093, 1.00, 3.5),
            (2093 * 2.76, 0.45, 4.5),
            (2093 * 5.40, 0.20, 6.0),
        ]:
            if freq < SR / 2:
                sig += np.sin(2 * np.pi * freq * tv) * exp_env(nn, tau=decay_tau) * amp_coef

    elif kind == "star":
        rng = np.random.default_rng(5)
        freqs = [3000, 4200, 5500, 6800]
        for i, f in enumerate(freqs):
            delay = ns(dur_ms * 0.14 * i)
            length = nn - delay
            if length <= 0:
                continue
            tone_t = np.linspace(0, length / SR, length)
            partial = np.sin(2 * np.pi * f * tone_t)
            partial *= exp_env(length, tau=9.0)
            sig[delay:] += partial * (0.72 ** i)

    else:  # shimmer
        semitones = [0, 3, 7, 12, 19]
        base = 2000.0
        for i, st in enumerate(semitones):
            f = base * (2 ** (st / 12.0))
            lfo = 1.0 + 0.055 * np.sin(2 * np.pi * (2.2 + i * 0.45) * tv)
            partial = np.sin(2 * np.pi * f * tv) * lfo
            partial *= adsr(nn, atk=0.10, dec=0.55, sus=0.0, rel=0.35)
            sig += partial * (0.52 ** i)

    return norm(sig, peak=0.55)


def gen_pop(dur_ms: int, kind: str = "bubble") -> np.ndarray:
    """Short pitch-drop pop — playful, snappy."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)
    rng = np.random.default_rng(8)

    if kind == "snap":
        sig = rng.standard_normal(nn)
        sig = bpf(sig, 700, 12000)
        sig *= exp_env(nn, tau=16.0)
        sig[: ns(3)] *= np.linspace(0, 1, ns(3))
    else:
        f0 = 650 if kind == "bubble" else 380
        f1 = 90 if kind == "bubble" else 65
        freq = np.logspace(np.log10(f0), np.log10(f1), nn)
        phase = np.cumsum(2 * np.pi * freq / SR)
        sig = np.sin(phase)

        burst = rng.standard_normal(nn)
        burst = hpf(burst, 1200)
        burst *= exp_env(nn, tau=28.0) * 0.22
        sig = sig + burst
        sig *= exp_env(nn, tau=7.5)
        sig[: ns(4)] *= np.linspace(0, 1, ns(4))

    return norm(sig, peak=0.68)


def gen_transition(dur_ms: int, kind: str = "swoosh") -> np.ndarray:
    """Scene transition sound."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)
    rng = np.random.default_rng(9)

    if kind == "glitch":
        sig = np.zeros(nn)
        for seed in range(10):
            rng2 = np.random.default_rng(seed + 100)
            start = int(rng2.integers(0, max(1, nn - ns(40))))
            length = int(rng2.integers(ns(8), ns(36)))
            freq = rng2.choice([440, 880, 1760, 3520, 7040])
            burst_t = np.linspace(0, length / SR, length)
            burst = np.sign(np.sin(2 * np.pi * freq * burst_t))
            end = min(start + length, nn)
            sig[start:end] += burst[: end - start] * 0.28
        sig = bpf(sig, 150, 14000)

    elif kind == "smooth":
        s = freq_sweep(dur_ms, 100, 1100)
        noise = rng.standard_normal(nn)
        noise = bpf(noise, 120, 2600)
        sig = s * 0.42 + noise * 0.58
        sig *= adsr(nn, atk=0.20, dec=0.50, sus=0.10, rel=0.20)

    else:  # swoosh
        s = freq_sweep(dur_ms, 220, 4800)
        noise = rng.standard_normal(nn)
        noise = bpf(noise, 280, 10000)
        sig = s * 0.34 + noise * 0.66
        sig *= adsr(nn, atk=0.04, dec=0.70, sus=0.0, rel=0.26)

    return norm(sig)


def gen_ambient(dur_ms: int, kind: str = "pad") -> np.ndarray:
    """Sustained ambient texture — pad, drone, or digital."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)
    sig = np.zeros(nn)

    if kind == "drone":
        for freq, amp in [(55, 0.50), (110, 0.28), (165, 0.14), (220, 0.07), (275, 0.035)]:
            lfo_rate = 0.11 + (freq / 55) * 0.03
            lfo = 1.0 + 0.065 * np.sin(2 * np.pi * lfo_rate * tv)
            sig += np.sin(2 * np.pi * freq * tv) * amp * lfo
        sig = lpf(sig, 650)

    elif kind == "digital":
        # FM synthesis: carrier 440, modulator 2.7
        carrier_freq = 440.0
        mod_freq = 2.7
        mod_idx = 0.48
        sig = np.sin(2 * np.pi * carrier_freq * tv + mod_idx * np.sin(2 * np.pi * mod_freq * tv))
        sig += np.sin(2 * np.pi * carrier_freq * 2 * tv) * 0.22
        sig += np.sin(2 * np.pi * carrier_freq * 3 * tv) * 0.09
        sig = bpf(sig, 200, 4200)

    else:  # pad
        for freq, amp in [(220, 0.42), (330, 0.24), (440, 0.14), (550, 0.08), (660, 0.05)]:
            lfo_r = 0.07 + (freq - 200) * 0.0001
            phase_off = (freq / 220.0) * math.pi
            lfo = 1.0 + 0.075 * np.sin(2 * np.pi * lfo_r * tv + phase_off)
            sig += np.sin(2 * np.pi * freq * tv) * amp * lfo
        sig = lpf(sig, 950)

    # Gentle fade in/out
    fade = min(ns(500), nn // 4)
    sig[:fade] *= np.linspace(0, 1.0, fade)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)

    return norm(sig, peak=0.42)


def gen_notification(dur_ms: int, kind: str = "ding") -> np.ndarray:
    """Pleasant notification sound — major-third chime or pure ding."""
    nn = ns(dur_ms)
    tv = ta(dur_ms)

    if kind == "chime":
        f1, f2 = 1047.0, 1319.0  # C6 + E6 (major third)
        sig = (
            np.sin(2 * np.pi * f1 * tv) * 0.58
            + np.sin(2 * np.pi * f2 * tv) * 0.50
            + np.sin(2 * np.pi * f1 * 2 * tv) * 0.14
        )
    else:  # ding
        f = 1760.0  # A6
        sig = (
            np.sin(2 * np.pi * f * tv)
            + np.sin(2 * np.pi * f * 2 * tv) * 0.26
            + np.sin(2 * np.pi * f * 3 * tv) * 0.09
        )

    sig *= adsr(nn, atk=0.01, dec=0.08, sus=0.30, rel=0.61)
    return norm(sig, peak=0.56)


def gen_typing(dur_ms: int, burst: bool = False) -> np.ndarray:
    """Mechanical keyboard click(s) — sharp and crisp."""
    nn = ns(dur_ms)
    rng = np.random.default_rng(12)

    if burst:
        sig = np.zeros(nn)
        interval_ms = 80
        num_taps = max(1, dur_ms // interval_ms)
        for i in range(num_taps):
            start = int(i * nn / num_taps)
            tap_len = ns(16)
            if start + tap_len > nn:
                break
            tap = rng.standard_normal(tap_len)
            tap = hpf(tap, 2400)
            tap *= exp_env(tap_len, tau=20.0)
            tap *= 0.22 + 0.14 * rng.random()
            sig[start : start + tap_len] += tap
    else:
        sig = rng.standard_normal(nn)
        sig = hpf(sig, 2200)
        sig *= exp_env(nn, tau=22.0)

    return norm(sig, peak=0.52)


def gen_reverse_cymbal(dur_ms: int) -> np.ndarray:
    """Reversed cymbal crash — builds from silence to a swell."""
    nn = ns(dur_ms)
    rng = np.random.default_rng(13)

    hi = rng.standard_normal(nn)
    hi = hpf(hi, 3500)
    mid = rng.standard_normal(nn)
    mid = bpf(mid, 400, 3500)

    sig = hi * 0.60 + mid * 0.40
    sig *= exp_env(nn, tau=3.8)  # crash envelope
    sig = sig[::-1]  # reverse → build-up

    # Smooth the very end
    fade = ns(60)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)

    return norm(sig)


# ── Sound definition table ────────────────────────────────────────────────────

SOUNDS: dict[str, "callable[[], np.ndarray]"] = {
    # Whooshes: vary frequency range for different "speeds"
    "whooshes/whoosh_fast_01.wav":    lambda: gen_whoosh(350, f0=700,  f1=9000),
    "whooshes/whoosh_fast_02.wav":    lambda: gen_whoosh(400, f0=500,  f1=6500),
    "whooshes/whoosh_medium_01.wav":  lambda: gen_whoosh(500, f0=280,  f1=4200),
    "whooshes/whoosh_slow_01.wav":    lambda: gen_whoosh(800, f0=140,  f1=2200),
    "whooshes/whoosh_reverse_01.wav": lambda: gen_whoosh(400, f0=4500, f1=180,  reverse=True),
    # Impacts: heavy = deep thud, light = higher tap
    "impacts/impact_heavy_01.wav":    lambda: gen_impact(600, heavy=True),
    "impacts/impact_medium_01.wav":   lambda: gen_impact(400, heavy=False),
    "impacts/impact_light_01.wav":    lambda: gen_impact(250, heavy=False),
    # Transitions
    "transitions/transition_swoosh_01.wav":  lambda: gen_transition(600, "swoosh"),
    "transitions/transition_smooth_01.wav":  lambda: gen_transition(700, "smooth"),
    "transitions/transition_glitch_01.wav":  lambda: gen_transition(500, "glitch"),
    # Risers
    "risers/riser_tension_01.wav":    lambda: gen_riser(2000),
    "risers/riser_short_01.wav":      lambda: gen_riser(800),
    "risers/riser_cinematic_01.wav":  lambda: gen_riser(3000),
    # Clicks
    "clicks/click_ui_01.wav":         lambda: gen_click(100, soft=False),
    "clicks/click_soft_01.wav":       lambda: gen_click(80,  soft=True),
    "clicks/click_snap_01.wav":       lambda: gen_click_snap(120),
    # Booms
    "booms/boom_deep_01.wav":         lambda: gen_boom(1500),
    "booms/boom_sub_drop_01.wav":     lambda: gen_boom(1000),
    # Sparkles
    "sparkles/sparkle_shimmer_01.wav": lambda: gen_sparkle(800, "shimmer"),
    "sparkles/sparkle_chime_01.wav":   lambda: gen_sparkle(600, "chime"),
    "sparkles/sparkle_star_01.wav":    lambda: gen_sparkle(500, "star"),
    # Pops
    "pops/pop_bubble_01.wav":          lambda: gen_pop(200, "bubble"),
    "pops/pop_plop_01.wav":            lambda: gen_pop(180, "plop"),
    "pops/pop_snap_01.wav":            lambda: gen_pop(150, "snap"),
    # Ambient pads
    "ambient/ambient_pad_01.wav":      lambda: gen_ambient(5000, "pad"),
    "ambient/ambient_drone_01.wav":    lambda: gen_ambient(5000, "drone"),
    "ambient/ambient_digital_01.wav":  lambda: gen_ambient(5000, "digital"),
    # Notifications
    "notifications/notification_ding_01.wav":   lambda: gen_notification(400, "ding"),
    "notifications/notification_chime_01.wav":  lambda: gen_notification(500, "chime"),
    # Typing
    "typing/typing_key_01.wav":        lambda: gen_typing(80,   burst=False),
    "typing/typing_burst_01.wav":      lambda: gen_typing(1200, burst=True),
    # Reverse
    "reverse/reverse_cymbal_01.wav":   lambda: gen_reverse_cymbal(1500),
    "reverse/reverse_swoosh_01.wav":   lambda: gen_whoosh(500, f0=3200, f1=140, reverse=True),
}


def main() -> None:
    sfx_dir = Path(__file__).parent.parent / "sfx"
    print(f"Generating high-quality SFX in: {sfx_dir}")
    print(f"scipy DSP: {'enabled' if HAS_SCIPY else 'NOT available — basic mode'}\n")

    ok = err = 0
    for filename, gen_fn in SOUNDS.items():
        path = sfx_dir / filename
        try:
            samples = gen_fn()
            write_wav(path, samples)
            dur_ms = int(len(samples) * 1000 / SR)
            print(f"  OK  {filename}  ({dur_ms}ms, {len(samples)} samples)")
            ok += 1
        except Exception as exc:
            print(f"  ERR {filename}: {exc}")
            err += 1

    print(f"\nDone: {ok} generated, {err} errors")
    print("Restart the server to pick up the new sounds.")


if __name__ == "__main__":
    main()
