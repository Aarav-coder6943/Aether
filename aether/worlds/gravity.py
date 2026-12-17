"""WORLD 5 — GRAVITY SANDBOX.

Hundreds of glowing particles float freely.  Your hand bends space:
approach and they orbit, move fast and they scatter, pinch to create a
temporary black hole, open your hand to blast everything outward.
"""

from __future__ import annotations

import colorsys
import math
import random

from ..core.input_state import EVENT_OPEN, EVENT_PINCH_ON
from ..physics.particles import ParticleSystem
from ..rendering.renderer import SID_DOT, SID_RING, SID_SPARK
from .base import World


class GravityWorld(World):
    number = 5
    key = "gravity"
    name = "GRAVITY"
    audio_key = "gravity"

    def __init__(self, env):
        super().__init__(env)
        n = int(env.cfg["particles"]["gravity_count"])
        self.n = n
        self.px = [0.0] * n
        self.py = [0.0] * n
        self.vx = [0.0] * n
        self.vy = [0.0] * n
        self.size = [0.0] * n
        self.hue = [0.0] * n
        self.phase = [0.0] * n
        self.rate = [0.0] * n
        self.color = [None] * n
        self._respawn_all()
        self.black_holes: list[dict] = []
        self.fx = ParticleSystem(400)
        self.env_hands = []

    def _respawn_all(self) -> None:
        for i in range(self.n):
            self._respawn(i)

    def _respawn(self, i: int) -> None:
        self.px[i] = random.uniform(0, self.w)
        self.py[i] = random.uniform(0, self.h)
        self.vx[i] = random.uniform(-14, 14)
        self.vy[i] = random.uniform(-14, 14)
        self.size[i] = random.uniform(2.0, 4.6)
        self.hue[i] = random.uniform(0.50, 0.78)
        if random.random() < 0.10:
            self.color[i] = (1.0, 1.0, 1.0)
        else:
            self.color[i] = colorsys.hsv_to_rgb(self.hue[i], 0.55, 1.0)
        self.phase[i] = random.uniform(0, 6.28)
        self.rate[i] = random.uniform(1.0, 3.0)

    def reset(self) -> None:
        self.black_holes.clear()
        self.fx.reset()
        self._respawn_all()

    def on_enter(self) -> None:
        self.env.sounds.set_ambience(self.audio_key)

    # ------------------------------------------------------------------ sim
    def update(self, dt: float, hands, events) -> None:
        super().update(dt, hands, events)
        self.env_hands = hands
        dt = min(dt, 0.05)

        for ev_type, ev in events:
            if ev_type == EVENT_PINCH_ON:
                if len(self.black_holes) < 2:
                    self.black_holes.append({"x": ev["x"], "y": ev["y"], "age": 0.0})
                    self.env.sounds.one_shot("blip", 1.0)
            elif ev_type == EVENT_OPEN:
                self._open_pulse(ev["x"], ev["y"], ev["speed"])

        active_holes = []
        for bh in self.black_holes:
            bh["age"] += dt
            if bh["age"] > 1.35:
                self.env.sounds.one_shot("blip", 0.5)
                continue
            active_holes.append(bh)
            if random.random() < dt * 40.0:
                a = random.uniform(0, math.tau)
                self.fx.spawn(bh["x"], bh["y"], math.cos(a) * 200, math.sin(a) * 200,
                              2.0, (0.55, 0.75, 1.0), 0.35, sprite=SID_SPARK, drag=5.0)
        self.black_holes = active_holes

        for i in range(self.n):
            ax, ay = 0.0, 0.0
            for hand in hands:
                hx, hy = hand.palm
                dx = hx - self.px[i]
                dy = hy - self.py[i]
                d = math.hypot(dx, dy)
                if d < 1.0:
                    d = 1.0
                d = max(d, 30.0)
                f = 2.1e7 / (d * d)
                f = min(f, 6500.0)
                ax += dx / d * f
                ay += dy / d * f
                if d < 260.0:
                    k = 0.32 * (1.0 - d / 260.0)
                    ax += (hand.vx * 0.25 - self.vx[i]) * k * 8.0
                    ay += (hand.vy * 0.25 - self.vy[i]) * k * 8.0
            for bh in active_holes:
                dx = bh["x"] - self.px[i]
                dy = bh["y"] - self.py[i]
                d = math.hypot(dx, dy)
                if d < 24.0:
                    self._respawn(i)
                    continue
                f = min(9.0e7 / (d * d), 12000.0)
                ax += dx / d * f
                ay += dy / d * f

            self.vx[i] += ax * dt
            self.vy[i] += ay * dt
            drag = 1.0 - 0.35 * dt
            self.vx[i] *= drag
            self.vy[i] *= drag
            self.px[i] += self.vx[i] * dt
            self.py[i] += self.vy[i] * dt

            if self.px[i] < 2.0:
                self.px[i] = 2.0
                self.vx[i] = abs(self.vx[i]) * 0.55
            elif self.px[i] > self.w - 2.0:
                self.px[i] = self.w - 2.0
                self.vx[i] = -abs(self.vx[i]) * 0.55
            if self.py[i] < 2.0:
                self.py[i] = 2.0
                self.vy[i] = abs(self.vy[i]) * 0.55
            elif self.py[i] > self.h - 2.0:
                self.py[i] = self.h - 2.0
                self.vy[i] = -abs(self.vy[i]) * 0.55
            self.phase[i] += self.rate[i] * dt

        self.fx.update(dt)

    def _open_pulse(self, x: float, y: float, speed: float) -> None:
        strength = min(1.5, 0.55 + speed / 800.0)
        for i in range(self.n):
            dx = self.px[i] - x
            dy = self.py[i] - y
            d = math.hypot(dx, dy)
            if d < 460.0 and d > 1e-6:
                push = (1.0 - d / 460.0) * 1500.0 * strength
                self.vx[i] += dx / d * push
                self.vy[i] += dy / d * push
        self.fx.burst(x, y, 30, ((0.4, 0.9), (0.5, 1.0), (0.7, 1.0)),
                      90, 620, 2.0, 5.0, 0.4, 1.0, sprite=SID_SPARK, drag=1.6)
        self.env.sounds.one_shot("whoosh", min(1.0, 0.5 + strength * 0.4))

    # ------------------------------------------------------------------ draw
    def render_background(self, r) -> None:
        w, h = self.w, self.h
        r.rect(0, 0, w, h, (0.01, 0.012, 0.035), 1.0, additive=False)
        r.draw_sprite(SID_DOT, w * 0.5, h * 0.5, w * 1.1, (0.02, 0.03, 0.09), 0.9, additive=False)
        drift = (self.t * 5.0) % h
        for i in range(18):
            y = (i * 83 + drift) % h
            x = (math.sin(self.t * 0.25 + i * 2.3) * 30 + i * 151) % w
            r.draw_sprite(SID_DOT, x, y, 6.0, (0.35, 0.5, 0.85), 0.18, additive=True)

    def render(self, r) -> None:
        for i in range(self.n):
            tw = 0.7 + 0.3 * math.sin(self.phase[i])
            c = self.color[i]
            vx, vy = self.vx[i], self.vy[i]
            sp = math.hypot(vx, vy)
            if sp > 20.0:
                trail = min(1.0, sp / 700.0)
                r.draw_sprite(SID_DOT, self.px[i] - vx * 0.045, self.py[i] - vy * 0.045,
                              self.size[i] * 6.0, c, tw * 0.28 * trail, additive=True)
                r.draw_sprite(SID_DOT, self.px[i] - vx * 0.09, self.py[i] - vy * 0.09,
                              self.size[i] * 5.0, c, tw * 0.12 * trail, additive=True)
            r.draw_sprite(SID_DOT, self.px[i], self.py[i],
                          self.size[i] * 6.0, c, tw, additive=True)

        for bh in self.black_holes:
            pulse = 1.0 + 0.08 * math.sin(self.t * 7.0)
            r.draw_sprite(SID_DOT, bh["x"], bh["y"], 150 * pulse, (0.12, 0.22, 0.55), 0.85, additive=True)
            r.ring(bh["x"], bh["y"], 46 * pulse, (0.55, 0.75, 1.0), 0.55, additive=True)
            r.ring(bh["x"], bh["y"], 66 * pulse, (0.30, 0.50, 0.90), 0.28, additive=True)
            r.draw_sprite(SID_DOT, bh["x"], bh["y"], 34, (0.02, 0.02, 0.06), 1.0, additive=False)

        self.fx.render(r)

        for hand in self.env_hands:
            x, y = hand.palm
            r.circle(x, y, 30, (0.45, 0.75, 1.0), 0.16, additive=True)
