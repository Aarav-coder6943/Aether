"""Smoothing filters that turn raw MediaPipe landmarks into silky motion."""

from __future__ import annotations

import math
import time


class OneEuroFilter:
    """One-Euro filter — low-latency smoothing with zero visible lag.

    Keeps fast motion responsive while killing high-frequency jitter.
    """

    def __init__(self, min_cutoff: float = 1.1, beta: float = 0.05, d_cutoff: float = 1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.reset()

    def reset(self) -> None:
        self.x_prev = None
        self.dx_prev = 0.0
        self.t_prev = None

    def _alpha(self, cutoff: float, dt: float) -> float:
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / max(dt, 1e-5))

    def __call__(self, x: float, t: float | None = None) -> float:
        if t is None:
            t = time.monotonic()
        if self.x_prev is None:
            self.x_prev = x
            self.dx_prev = 0.0
            self.t_prev = t
            return x
        dt = max(t - self.t_prev, 1e-4)
        dx = (x - self.x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1.0 - a_d) * self.dx_prev
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt)
        x_hat = a * x + (1.0 - a) * self.x_prev
        self.x_prev = x_hat
        self.dx_prev = dx_hat
        self.t_prev = t
        return x_hat


class ExpSmoother:
    """Exponential moving average."""

    def __init__(self, alpha: float = 0.25, initial: float = 0.0):
        self.alpha = alpha
        self.value = initial

    def __call__(self, x: float) -> float:
        self.value = self.alpha * x + (1.0 - self.alpha) * self.value
        return self.value

    def reset(self, value: float = 0.0) -> None:
        self.value = value


class VelocityTracker:
    """Smoothed velocity of a moving point."""

    def __init__(self, alpha: float = 0.2):
        self.alpha = alpha
        self.vx = 0.0
        self.vy = 0.0
        self.speed = 0.0

    def update(self, x: float, y: float, prev_x: float, prev_y: float, dt: float) -> None:
        if dt <= 0.0:
            return
        vx = (x - prev_x) / dt
        vy = (y - prev_y) / dt
        self.vx = self.alpha * vx + (1.0 - self.alpha) * self.vx
        self.vy = self.alpha * vy + (1.0 - self.alpha) * self.vy
        self.speed = math.hypot(self.vx, self.vy)

    def reset(self) -> None:
        self.vx = 0.0
        self.vy = 0.0
        self.speed = 0.0
