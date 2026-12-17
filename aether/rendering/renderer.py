"""Renderers, sprite atlas and shared drawing primitives.

Aether uses a small hardware-agnostic 2D API so every world can target
either the OpenGL backend (moderngl) or the raster backend (QPainter)
with the exact same code:

- draw_sprite: soft particles, stars, sparks, rings (additive glow)
- polyline:  glowing trails, lightning arcs, constellation lines
- rect:      full-screen flashes and fades
- circle / ring: convenience wrappers
"""

from __future__ import annotations

import math

import numpy as np

SLOT = 128
ATLAS_COLS, ATLAS_ROWS = 4, 4

SID_SOLID = 0
SID_DOT = 1
SID_STAR = 2
SID_SPARK = 3
SID_RING = 4


def _make_dot(size: int) -> np.ndarray:
    y, x = np.mgrid[0:size, 0:size]
    r = np.sqrt((x - size / 2 + 0.5) ** 2 + (y - size / 2 + 0.5) ** 2) / (size / 2)
    a = np.exp(-4.2 * r * r) * (1.0 - np.clip((r - 0.72) / 0.28, 0.0, 1.0))
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., 0] = 255
    arr[..., 1] = 255
    arr[..., 2] = 255
    arr[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
    return arr


def _make_star(size: int) -> np.ndarray:
    y, x = np.mgrid[0:size, 0:size]
    dx = x - size / 2 + 0.5
    dy = y - size / 2 + 0.5
    r = np.sqrt(dx * dx + dy * dy) / (size / 2)
    th = np.arctan2(dy, dx)
    lobes = np.abs(np.cos(2.0 * th)) ** 3.0
    shape_r = 0.52 + 0.48 * lobes
    s = r / shape_r
    a = np.exp(-5.0 * s * s) * (0.30 + 0.70 * np.clip(1.0 - s, 0.0, 1.0))
    a *= 1.0 - np.clip((r - 0.95) / 0.05, 0.0, 1.0)
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., 0] = 235
    arr[..., 1] = 244
    arr[..., 2] = 255
    arr[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
    return arr


def _make_spark(size: int) -> np.ndarray:
    y, x = np.mgrid[0:size, 0:size]
    dx = (x - size / 2 + 0.5) / (size / 2) * 2.9
    dy = (y - size / 2 + 0.5) / (size / 2)
    a = np.exp(-4.5 * (dx * dx + dy * dy)) * np.exp(-3.0 * dy * dy)
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., 0] = 255
    arr[..., 1] = 255
    arr[..., 2] = 255
    arr[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
    return arr


def _make_ring(size: int) -> np.ndarray:
    y, x = np.mgrid[0:size, 0:size]
    r = np.sqrt((x - size / 2 + 0.5) ** 2 + (y - size / 2 + 0.5) ** 2) / (size / 2)
    band = np.exp(-((r - 0.60) / 0.14) ** 2)
    band *= 1.0 - np.clip((r - 0.85) / 0.15, 0.0, 1.0)
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., 0] = 255
    arr[..., 1] = 255
    arr[..., 2] = 255
    arr[..., 3] = np.clip(band * 255, 0, 255).astype(np.uint8)
    return arr


def build_atlas() -> np.ndarray:
    """Returns a (512, 512, 4) uint8 RGBA atlas with all sprites."""
    atlas = np.zeros((ATLAS_ROWS * SLOT, ATLAS_COLS * SLOT, 4), dtype=np.uint8)
    makers = {
        SID_SOLID: None,
        SID_DOT: _make_dot,
        SID_STAR: _make_star,
        SID_SPARK: _make_spark,
        SID_RING: _make_ring,
    }
    for sid, maker in makers.items():
        col = sid % ATLAS_COLS
        row = sid // ATLAS_COLS
        x0, y0 = col * SLOT, row * SLOT
        if maker is None:
            atlas[y0:y0 + SLOT, x0:x0 + SLOT, :] = 255
        else:
            atlas[y0:y0 + SLOT, x0:x0 + SLOT, :] = maker(SLOT)
    return atlas


def atlas_uv(sid: int):
    col = sid % ATLAS_COLS
    row = sid // ATLAS_COLS
    u0 = col * SLOT / (ATLAS_COLS * SLOT)
    v0 = row * SLOT / (ATLAS_ROWS * SLOT)
    u1 = (col + 1) * SLOT / (ATLAS_COLS * SLOT)
    v1 = (row + 1) * SLOT / (ATLAS_ROWS * SLOT)
    return u0, v0, u1, v1


class Renderer:
    """Base class for both backends. Subclasses implement _emit_*."""

    def __init__(self, width: int, height: int):
        self.w = width
        self.h = height
        self.cam_scale = 1.0
        self.cam_cx = width / 2
        self.cam_cy = height / 2

    def set_camera(self, scale: float = 1.0, cx: float | None = None, cy: float | None = None) -> None:
        self.cam_scale = scale
        self.cam_cx = self.w / 2 if cx is None else cx
        self.cam_cy = self.h / 2 if cy is None else cy

    def begin_frame(self) -> None:
        raise NotImplementedError

    def end_frame(self):
        raise NotImplementedError

    def draw_sprite(self, sid, x, y, size, color=(1.0, 1.0, 1.0), alpha=1.0, rotation=0.0, additive=True):
        raise NotImplementedError

    def polyline(self, pts, width, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, glow=1.0):
        raise NotImplementedError

    def rect(self, x, y, w, h, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, radius=0.0):
        raise NotImplementedError

    def circle(self, x, y, radius, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True):
        self.draw_sprite(SID_DOT, x, y, radius * 2.2, color, alpha, additive=additive)

    def ring(self, x, y, radius, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, width=None):
        self.draw_sprite(SID_RING, x, y, radius * 2.3, color, alpha, additive=additive)

    @staticmethod
    def flash_alpha(energy: float, dt: float):
        return max(0.0, energy - dt * 2.6)


def make_sprite_pixmaps(atlas: np.ndarray):
    """Converts the atlas into per-sprite RGBA byte arrays for uploads."""
    out = {}
    for sid in range(5):
        col = sid % ATLAS_COLS
        row = sid // ATLAS_COLS
        x0, y0 = col * SLOT, row * SLOT
        out[sid] = atlas[y0:y0 + SLOT, x0:x0 + SLOT].copy()
    return out
