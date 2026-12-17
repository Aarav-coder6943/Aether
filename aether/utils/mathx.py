"""Small, dependency-free math helpers used across Aether."""

from __future__ import annotations

import math

TAU = math.tau


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(a: float, b: float, x: float) -> float:
    t = clamp((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(t: float) -> float:
    u = 1.0 - clamp(t, 0.0, 1.0)
    return 1.0 - u * u * u


def ease_in_out(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t) if t < 0.5 else 1.0 - (1.0 - t) * (1.0 - t) * (2.0 - 1.0 * (1.0 - t))


def damp(current: float, target: float, rate: float, dt: float) -> float:
    return target + (current - target) * math.exp(-rate * dt)


def dist(ax: float, ay: float, bx: float, by: float) -> float:
    dx = bx - ax
    dy = by - ay
    return math.hypot(dx, dy)


def length(x: float, y: float) -> float:
    return math.hypot(x, y)


def normalize(x: float, y: float, fallback=(1.0, 0.0)):
    d = math.hypot(x, y)
    if d < 1e-9:
        return fallback
    return x / d, y / d


def angle(x: float, y: float) -> float:
    return math.atan2(y, x)


def rot2(x: float, y: float, a: float):
    c = math.cos(a)
    s = math.sin(a)
    return x * c - y * s, x * s + y * c
