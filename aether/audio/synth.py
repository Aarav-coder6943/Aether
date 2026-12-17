"""Procedural sound synthesis — all ambient loops and one-shots are
generated as 16-bit WAV files on first launch, so the museum install
needs no audio assets shipped alongside the code.

Every loop is made seamless (crossfaded head/tail) and every world
sound is deliberately subtle and non-repetitive: layers are sparse and
randomized, and one-shots come in several variants.
"""

from __future__ import annotations

import math
import os
import random
import wave

import numpy as np

SR = 44100


# ---------------------------------------------------------------------------
# DSP building blocks
# ---------------------------------------------------------------------------

def _noise(n: int, brown: bool = False) -> np.ndarray:
    x = np.random.randn(n)
    if brown:
        x = np.cumsum(x)
        x /= max(np.abs(x).max(), 1e-9)
    return x


def _sine(freq: float, n: int) -> np.ndarray:
    t = np.arange(n) / SR
    return np.sin(2.0 * math.pi * freq * t)


def _fft_filter(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    n = len(x)
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    gain = np.ones_like(freqs)
    if lo is not None:
        gain *= 1.0 / (1.0 + (lo / np.maximum(freqs, 1e-6)) ** 4)
    if hi is not None:
        gain *= 1.0 / (1.0 + (freqs / hi) ** 4)
    return np.fft.irfft(spec * gain, n)


def _envelope(n: int, attack: float, decay: float) -> np.ndarray:
    a = int(attack * SR)
    env = np.ones(n)
    if a > 0:
        env[:a] = np.linspace(0.0, 1.0, a)
    d = np.exp(-np.arange(n) / SR * decay)
    env = np.minimum(env, d)
    return env


def _normalize(x: np.ndarray, peak: float = 0.88) -> np.ndarray:
    m = np.abs(x).max()
    if m < 1e-9:
        return x
    return x * (peak / m)


def _add(dst: np.ndarray, src: np.ndarray, at: int, vol: float = 1.0) -> None:
    if at < 0:
        src = src[-at:]
        at = 0
    n = min(len(dst) - at, len(src))
    if n > 0:
        dst[at:at + n] += src[:n] * vol


def _loopify(x: np.ndarray, fade_s: float = 0.8) -> np.ndarray:
    n = int(fade_s * SR)
    if 2 * n >= len(x):
        return x
    ramp = np.linspace(0.0, 1.0, n)
    out = x.copy()
    out[:n] = x[:n] * (1.0 - ramp) + x[-n:] * ramp
    return out


def _silence(sec: float) -> np.ndarray:
    return np.zeros(int(sec * SR), dtype=np.float64)


def _write_wav(path: str, x: np.ndarray) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    x = np.clip(x, -1.0, 1.0)
    data = (x * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


# ---------------------------------------------------------------------------
# Ambient loops
# ---------------------------------------------------------------------------

def water_loop(sec: float = 12.0) -> np.ndarray:
    n = int(sec * SR)
    out = _silence(sec)
    base = _fft_filter(_noise(n), None, 850.0) * 0.5
    lfo = 0.62 + 0.38 * np.sin(np.arange(n) / SR * math.tau * 0.13)
    _add(out, base * lfo, 0, 1.0)
    shimmer = _fft_filter(_noise(n), 2600.0, None) * 0.025
    _add(out, shimmer, 0, 0.6)
    for _ in range(16):
        at = random.randint(0, n - 1)
        dur = random.uniform(0.25, 0.7)
        freq = random.uniform(170, 430)
        blip = _sine(freq, int(dur * SR)) * _envelope(int(dur * SR), 0.01, 9.0)
        _add(out, blip, at, random.uniform(0.03, 0.09))
    return _normalize(out, 0.7)


def storm_loop(sec: float = 14.0) -> np.ndarray:
    n = int(sec * SR)
    out = _silence(sec)
    rumble = _fft_filter(_noise(n, brown=True), None, 150.0) * 0.9
    swell = 0.55 + 0.45 * np.sin(np.arange(n) / SR * math.tau * 0.045)
    _add(out, rumble * swell, 0, 0.9)
    for _ in range(14):
        at = random.randint(0, n - 1)
        dur = random.uniform(0.2, 0.8)
        pop = _fft_filter(_noise(int(dur * SR), brown=True), None, 240.0)
        _add(out, pop * _envelope(int(dur * SR), 0.02, 5.0), at, random.uniform(0.05, 0.14))
    for _ in range(34):
        at = random.randint(0, n - 1)
        dur = random.uniform(0.02, 0.06)
        tick = _fft_filter(_noise(int(dur * SR)), 2800.0, None)
        _add(out, tick * _envelope(int(dur * SR), 0.001, 60.0), at, random.uniform(0.02, 0.06))
    return _normalize(out, 0.75)


def space_loop(sec: float = 16.0) -> np.ndarray:
    n = int(sec * SR)
    out = _silence(sec)
    t = np.arange(n) / SR
    for freq, amp, rate, phase in [
        (55.0, 0.22, 0.05, 0.0), (55.8, 0.16, 0.07, 1.7),
        (82.4, 0.13, 0.04, 3.1), (83.1, 0.10, 0.06, 4.4),
        (110.0, 0.06, 0.09, 2.2),
    ]:
        wob = 0.7 + 0.3 * np.sin(t * math.tau * rate + phase)
        _add(out, np.sin(2 * math.pi * freq * t + phase) * wob, 0, amp)
    for _ in range(24):
        at = random.randint(0, n - 1)
        freq = random.uniform(1500, 4200)
        dur = random.uniform(0.5, 1.6)
        ring = _sine(freq, int(dur * SR)) * _envelope(int(dur * SR), 0.05, 2.6)
        ring += _sine(freq * 1.5, int(dur * SR)) * _envelope(int(dur * SR), 0.05, 3.2) * 0.4
        vol = random.uniform(0.008, 0.03)
        _add(out, ring, at, vol)
        _add(out, ring, at + int(0.35 * SR), vol * 0.4)
    return _normalize(out, 0.8)


def magic_loop(sec: float = 13.0) -> np.ndarray:
    n = int(sec * SR)
    out = _silence(sec)
    t = np.arange(n) / SR
    for freq, amp, rate, phase in [
        (261.6, 0.07, 0.06, 0.0), (263.0, 0.05, 0.08, 1.3),
        (329.6, 0.06, 0.05, 2.6), (392.0, 0.045, 0.09, 0.9),
    ]:
        wob = 0.65 + 0.35 * np.sin(t * math.tau * rate + phase)
        _add(out, np.sin(2 * math.pi * freq * t) * wob, 0, amp)
    pent = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5]
    for _ in range(9):
        at = random.randint(0, n - 1)
        freq = random.choice(pent)
        dur = 1.6
        pluck = _sine(freq, int(dur * SR)) * _envelope(int(dur * SR), 0.005, 3.4)
        pluck += _sine(freq * 2, int(dur * SR)) * _envelope(int(dur * SR), 0.005, 5.0) * 0.35
        _add(out, pluck, at, random.uniform(0.02, 0.05))
    return _normalize(out, 0.7)


def gravity_loop(sec: float = 15.0) -> np.ndarray:
    n = int(sec * SR)
    out = _silence(sec)
    t = np.arange(n) / SR
    pulse = 0.6 + 0.4 * np.sin(t * math.tau * 0.22)
    _add(out, np.sin(2 * math.pi * 41.0 * t) * pulse, 0, 0.4)
    _add(out, np.sin(2 * math.pi * 41.8 * t) * pulse, 0, 0.3)
    for _ in range(5):
        at = random.randint(0, n - 1)
        dur = 1.0
        sweep = np.linspace(58.0, 40.0, int(dur * SR))
        phase = 2 * math.pi * np.cumsum(sweep) / SR
        whoomp = np.sin(phase) * _envelope(int(dur * SR), 0.15, 2.6)
        _add(out, whoomp, at, random.uniform(0.05, 0.1))
    return _normalize(out, 0.85)


# ---------------------------------------------------------------------------
# One-shots
# ---------------------------------------------------------------------------

def splash() -> np.ndarray:
    n = int(0.45 * SR)
    x = _fft_filter(_noise(n), None, 1600.0) * _envelope(n, 0.002, 18.0)
    t = np.arange(n) / SR
    tone = np.sin(2 * math.pi * np.cumsum(np.linspace(520, 190, n)) / SR)
    x += tone * _envelope(n, 0.01, 14.0) * 0.6
    return _normalize(x, 0.8)


def crackle() -> np.ndarray:
    n = int(random.uniform(0.05, 0.16) * SR)
    x = _fft_filter(_noise(n), 2600.0, None)
    x *= _envelope(n, 0.001, random.uniform(40.0, 90.0))
    return _normalize(x, random.uniform(0.5, 0.9))


CHIMES = [659.25, 783.99, 880.0, 987.77, 1174.66, 1318.51, 1567.98, 1760.0]


def chime() -> np.ndarray:
    freq = random.choice(CHIMES)
    n = int(1.5 * SR)
    x = np.zeros(n)
    for mult, amp, dec in [(1.0, 1.0, 3.2), (2.0, 0.5, 4.0), (3.0, 0.3, 5.0), (4.2, 0.15, 6.0)]:
        f = freq * mult * random.uniform(0.998, 1.002)
        x += _sine(f, n) * _envelope(n, 0.004, dec) * amp
    return _normalize(x, 0.7)


def boom() -> np.ndarray:
    n = int(1.1 * SR)
    t = np.arange(n) / SR
    freq = np.linspace(55, 36, n)
    x = np.sin(2 * math.pi * np.cumsum(freq) / SR) * _envelope(n, 0.01, 2.8)
    thump = _fft_filter(_noise(n, brown=True), None, 130.0) * _envelope(n, 0.005, 7.0)
    x += thump * 0.7
    return _normalize(x, 0.9)


def whoosh() -> np.ndarray:
    n = int(0.55 * SR)
    x = np.zeros(n)
    blocks = 12
    bs = n // blocks
    for i in range(blocks):
        lo = 300 * (1 + i * 4)
        hi = 900 + i * 600
        blk = _fft_filter(_noise(bs), lo, hi)
        x[i * bs:(i + 1) * bs] += blk * (0.5 + 0.5 * i / blocks)
    x *= _envelope(n, 0.05, 6.0)
    return _normalize(x, 0.7)


def blip() -> np.ndarray:
    freq = random.uniform(130, 250)
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    sweep = freq * np.linspace(1.0, 1.35, n)
    x = np.sin(2 * math.pi * np.cumsum(sweep) / SR) * _envelope(n, 0.002, 26.0)
    return _normalize(x, 0.6)


def sparkle() -> np.ndarray:
    n = int(0.3 * SR)
    x = np.zeros(n)
    t0 = 0
    for _ in range(4):
        freq = random.uniform(2800, 5200)
        dur = int(random.uniform(0.04, 0.09) * SR)
        x[t0:t0 + dur] += _sine(freq, dur) * _envelope(dur, 0.001, 60.0) * 0.7
        t0 += int(0.055 * SR)
    return _normalize(x, 0.55)


# ---------------------------------------------------------------------------
# Asset generation
# ---------------------------------------------------------------------------

LOOP_MAKERS = {
    "water_loop.wav": water_loop,
    "storm_loop.wav": storm_loop,
    "space_loop.wav": space_loop,
    "magic_loop.wav": magic_loop,
    "gravity_loop.wav": gravity_loop,
}

ONE_SHOT_MAKERS = {
    "splash.wav": [splash] * 1,
    "crackle_%d.wav": [crackle] * 6,
    "chime_%d.wav": [chime] * 8,
    "boom.wav": [boom] * 1,
    "whoosh.wav": [whoosh] * 2,
    "blip_%d.wav": [blip] * 4,
    "sparkle_%d.wav": [sparkle] * 4,
}


def generate_missing(cache_dir: str) -> None:
    os.makedirs(cache_dir, exist_ok=True)
    for name, maker in LOOP_MAKERS.items():
        path = os.path.join(cache_dir, name)
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            _write_wav(path, _loopify(maker()))
    for pattern, makers in ONE_SHOT_MAKERS.items():
        for i, maker in enumerate(makers):
            name = pattern % (i + 1) if "%d" in pattern else pattern
            path = os.path.join(cache_dir, name)
            if not os.path.exists(path) or os.path.getsize(path) == 0:
                _write_wav(path, maker())


def all_asset_names(cache_dir: str) -> list[str]:
    names = [os.path.join(cache_dir, n) for n in LOOP_MAKERS]
    names += [os.path.join(cache_dir, f"crackle_{i}.wav") for i in range(1, 7)]
    names += [os.path.join(cache_dir, f"chime_{i}.wav") for i in range(1, 9)]
    names += [os.path.join(cache_dir, "splash.wav"), os.path.join(cache_dir, "boom.wav")]
    names += [os.path.join(cache_dir, "whoosh.wav")]
    names += [os.path.join(cache_dir, f"blip_{i}.wav") for i in range(1, 5)]
    names += [os.path.join(cache_dir, f"sparkle_{i}.wav") for i in range(1, 5)]
    return names
