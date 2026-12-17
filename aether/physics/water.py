"""Shallow-water wave simulation for the RIPPLE world.

A classic two-buffer 2D wave equation on a grid.  The fingertip deposits
velocity impulses which expand into ripples; waves reflect off the
borders and merge naturally.  Implemented with NumPy so it is fast and
numerically stable for hours of continuous running.
"""

from __future__ import annotations

import numpy as np


class WaterSurface:
    def __init__(self, grid_w: int, grid_h: int):
        self.gw = grid_w
        self.gh = grid_h
        self.h0 = np.zeros((grid_h, grid_w), dtype=np.float32)
        self.h1 = np.zeros((grid_h, grid_w), dtype=np.float32)
        self.k = 0.40
        self.damp = 0.992
        ks = 6
        y, x = np.mgrid[-ks:ks + 1, -ks:ks + 1]
        kernel = np.exp(-(x * x + y * y) / (2.0 * 2.4 * 2.4))
        self.kernel = (kernel / kernel.sum()).astype(np.float32)
        self._padded = None
        self._gx = None
        self._gy = None
        self.time = 0.0

    def reset(self) -> None:
        self.h0.fill(0.0)
        self.h1.fill(0.0)
        self.time = 0.0

    def disturb(self, x: float, y: float, strength: float) -> None:
        cx = int(round(x))
        cy = int(round(y))
        k = self.kernel.shape[0] // 2
        x0 = max(0, cx - k)
        x1 = min(self.gw, cx + k + 1)
        y0 = max(0, cy - k)
        y1 = min(self.gh, cy + k + 1)
        kx0 = k - (cx - x0)
        kx1 = k + (x1 - cx)
        ky0 = k - (cy - y0)
        ky1 = k + (y1 - cy)
        self.h1[y0:y1, x0:x1] += self.kernel[ky0:ky1, kx0:kx1] * strength

    def step(self, dt: float = 1.0 / 60.0) -> None:
        pad = np.pad(self.h1, 1, mode="edge")
        lap = (pad[2:, 1:-1] + pad[:-2, 1:-1] + pad[1:-1, 2:] + pad[1:-1, :-2]) * 0.25 - self.h1
        h2 = (self.h1 * 2.0 - self.h0 + lap * self.k) * self.damp
        self.h0, self.h1 = self.h1, h2
        self.time += dt

    def sample_curvature(self, n: int, threshold: float = 0.05):
        """Returns (x, y, intensity) of the n strongest wave crests."""
        flat = np.abs(self.h1).ravel()
        if flat.max() < threshold:
            return []
        idx = np.argpartition(flat, -n)[-n:]
        ys, xs = np.unravel_index(idx, self.h1.shape)
        vals = flat[idx]
        return [(float(xs[i]), float(ys[i]), float(vals[i])) for i in range(len(xs)) if vals[i] >= threshold]

    def render(self) -> np.ndarray:
        """Renders the height field into an (gh, gw, 3) uint8 RGB image."""
        h = self.h1
        pad = np.pad(h, 1, mode="edge")
        gx = (pad[2:, 1:-1] - pad[:-2, 1:-1])
        gy = (pad[1:-1, 2:] - pad[1:-1, :-2])
        nx = -gx * 3.4
        ny = -gy * 3.4
        lum = nx * 0.42 + ny * 0.66 + 1.0
        lum = np.clip(lum * 0.62 + 0.34 + h * 0.9, 0.0, 2.4)

        r = np.clip(14 + 34 * lum, 0, 255).astype(np.float32)
        g = np.clip(26 + 82 * lum, 0, 255).astype(np.float32)
        b = np.clip(52 + 150 * lum, 0, 255).astype(np.float32)

        crest = np.clip((lum - 1.35) * 7.0, 0.0, 1.0)
        r += crest * 150.0
        g += crest * 210.0
        b += crest * 240.0

        spark = np.clip((np.abs(gx) + np.abs(gy)) * 14.0 - 1.4, 0.0, 1.0) * np.clip(
            np.abs(h) * 10.0, 0.0, 1.0
        )
        r += spark * 220.0
        g += spark * 240.0
        b += spark * 255.0

        out = np.empty((self.gh, self.gw, 3), dtype=np.uint8)
        out[..., 0] = np.clip(r, 0, 255)
        out[..., 1] = np.clip(g, 0, 255)
        out[..., 2] = np.clip(b, 0, 255)
        return out
