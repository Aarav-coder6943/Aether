"""A compact, allocation-friendly particle system.

One system serves every world: lightning sparks, supernova bursts,
magic sparkles, transition explosions.  Particles carry a sprite id and
per-particle color so each world gets its own look.
"""

from __future__ import annotations

import math
import random

from ..rendering.renderer import SID_DOT

MAX_PARTICLES = 1400


class Particle:
    __slots__ = (
        "x", "y", "vx", "vy", "size", "r", "g", "b", "alpha", "life",
        "max_life", "rot", "rot_speed", "sprite", "gravity", "drag",
    )

    def __init__(self):
        self.x = 0.0
        self.y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.size = 8.0
        self.r = 1.0
        self.g = 1.0
        self.b = 1.0
        self.alpha = 1.0
        self.life = 1.0
        self.max_life = 1.0
        self.rot = 0.0
        self.rot_speed = 0.0
        self.sprite = SID_DOT
        self.gravity = 0.0
        self.drag = 0.0


class ParticleSystem:
    def __init__(self, max_n: int = MAX_PARTICLES):
        self.particles: list[Particle] = []
        self._pool: list[Particle] = [Particle() for _ in range(max_n)]

    def reset(self) -> None:
        self.particles.clear()

    def _acquire(self) -> Particle | None:
        if self._pool:
            return self._pool.pop()
        if len(self.particles) >= MAX_PARTICLES:
            return None
        return Particle()

    def _release(self, p: Particle) -> None:
        self._pool.append(p)

    def spawn(self, x, y, vx, vy, size, color, life, sprite=SID_DOT,
              alpha=1.0, gravity=0.0, drag=0.0, rot_speed=0.0):
        p = self._acquire()
        if p is None:
            return
        p.x, p.y = x, y
        p.vx, p.vy = vx, vy
        p.size = size
        p.r, p.g, p.b = color
        p.life = life
        p.max_life = life
        p.alpha = alpha
        p.sprite = sprite
        p.gravity = gravity
        p.drag = drag
        p.rot = random.uniform(0.0, 6.283)
        p.rot_speed = rot_speed
        self.particles.append(p)

    def burst(self, x, y, n, color_range, speed_min, speed_max, size_min, size_max,
              life_min, life_max, sprite=SID_DOT, alpha=1.0, gravity=0.0,
              drag=0.0, spread=6.283):
        for _ in range(n):
            a = random.uniform(0.0, spread)
            sp = random.uniform(speed_min, speed_max)
            self.spawn(
                x, y,
                math.cos(a) * sp, math.sin(a) * sp,
                random.uniform(size_min, size_max),
                (random.uniform(*color_range[0]),
                 random.uniform(*color_range[1]),
                 random.uniform(*color_range[2])),
                random.uniform(life_min, life_max),
                sprite=sprite, alpha=alpha, gravity=gravity, drag=drag,
                rot_speed=random.uniform(-6.0, 6.0),
            )

    def update(self, dt: float) -> None:
        dt = min(dt, 0.05)
        dead = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0.0:
                dead.append(p)
                continue
            p.vy += p.gravity * dt
            if p.drag > 0.0:
                f = max(0.0, 1.0 - p.drag * dt)
                p.vx *= f
                p.vy *= f
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.rot += p.rot_speed * dt
        for p in dead:
            self.particles.remove(p)
            self._release(p)

    def render(self, r) -> None:
        for p in self.particles:
            a = p.alpha * (p.life / p.max_life)
            if a <= 0.01:
                continue
            r.draw_sprite(p.sprite, p.x, p.y, p.size, (p.r, p.g, p.b), a, p.rot, additive=True)

    def __len__(self) -> int:
        return len(self.particles)
