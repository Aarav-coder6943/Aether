"""WORLD 1 — RIPPLE.

The fingertip becomes water.  A shallow-water wave simulation creates
realistic, interacting, reflecting ripples with subtle reflections,
glowing crests and slow fading waves.
"""

from __future__ import annotations

import math
import random

from ..physics.particles import ParticleSystem
from ..physics.water import WaterSurface
from ..rendering.renderer import SID_DOT
from .base import World


class RippleWorld(World):
    number = 1
    key = "ripple"
    name = "RIPPLE"
    audio_key = "water"

    def __init__(self, env):
        super().__init__(env)
        g = env.cfg["water"]
        self.water = WaterSurface(int(g["grid_width"]), int(g["grid_height"]))
        self.sparks = ParticleSystem(300)
        self._splash_cd = 0.0
        self._ambient_cd = random.uniform(1.0, 3.0)
        self._tips: list = []
        self._reflections: list[dict] = []
        self._caustics: list[dict] = []
        for i in range(4):
            self._reflections.append({
                "x": env.w * (0.15 + 0.18 * i),
                "y": env.h * (0.3 + 0.35 * random.random()),
                "len": env.w * random.uniform(0.10, 0.22),
                "speed": random.uniform(12.0, 30.0),
                "phase": random.uniform(0.0, 6.283),
                "dir": 1.0 if random.random() < 0.5 else -1.0,
            })
        for i in range(9):
            self._caustics.append({
                "x": env.w * random.random(),
                "y": env.h * random.random(),
                "size": env.w * random.uniform(0.06, 0.14),
                "phase": random.uniform(0.0, 6.283),
            })

    def reset(self) -> None:
        self.water.reset()
        self.sparks.reset()

    def on_enter(self) -> None:
        self.env.sounds.set_ambience(self.audio_key)

    # ------------------------------------------------------------------ sim
    def update(self, dt: float, hands, events) -> None:
        super().update(dt, hands, events)
        gw, gh = self.water.gw, self.water.gh
        self._tips = []
        self._splash_cd = max(0.0, self._splash_cd - dt)
        self._ambient_cd -= dt

        for hand in hands:
            tip = hand.index_tip
            gx = tip[0] / self.w * gw
            gy = tip[1] / self.h * gh
            strength = 0.30 + min(1.5, hand.speed * 0.0011)
            self.water.disturb(gx, gy, strength)
            self._tips.append((tip, hand.speed))
            if hand.speed > 520.0:
                if random.random() < dt * 9.0:
                    self.sparks.spawn(
                        tip[0], tip[1],
                        random.uniform(-30, 30), random.uniform(-90, -20),
                        random.uniform(2, 6),
                        (0.65, 0.92, 1.0), random.uniform(0.3, 0.7),
                        gravity=120.0, drag=1.2,
                    )
                if self._splash_cd <= 0.0:
                    self.env.sounds.one_shot("splash", min(1.0, hand.speed / 2600.0))
                    self._splash_cd = 0.4

        if self._ambient_cd <= 0.0 and not hands:
            self.water.disturb(random.uniform(0, gw), random.uniform(0, gh),
                               random.uniform(0.12, 0.3))
            self._ambient_cd = random.uniform(2.2, 5.0)

        self.water.step(dt)
        self.sparks.update(dt)

        for ref in self._reflections:
            ref["x"] += ref["speed"] * ref["dir"] * dt
            ref["phase"] += dt * 2.0
            if ref["x"] < -self.w * 0.1:
                ref["x"] = self.w * 1.1
            elif ref["x"] > self.w * 1.1:
                ref["x"] = -self.w * 0.1

    # ------------------------------------------------------------------ draw
    def render_background(self, r) -> None:
        w, h = self.w, self.h
        r.rect(0, 0, w, h, (0.016, 0.035, 0.09), 1.0, additive=False)
        r.draw_sprite(SID_DOT, w * 0.18, h * 0.12, w * 1.1, (0.02, 0.06, 0.16), 0.9, additive=False)
        r.draw_sprite(SID_DOT, w * 0.85, h * 0.85, w * 0.9, (0.02, 0.05, 0.14), 0.8, additive=False)
        for c in self._caustics:
            a = 0.10 + 0.08 * math.sin(c["phase"] + self.t * 0.5)
            r.draw_sprite(SID_DOT, c["x"], c["y"], c["size"], (0.05, 0.22, 0.30), a, additive=True)

    def render(self, r) -> None:
        w, h = self.w, self.h
        r.image(self.water.render(), 0, 0, w, h)

        for ref in self._reflections:
            flick = 0.045 + 0.03 * math.sin(ref["phase"])
            r.polyline(
                [(ref["x"] - ref["len"], ref["y"]), (ref["x"] + ref["len"], ref["y"])],
                w * 0.004,
                (0.5, 0.85, 1.0), flick, additive=True,
            )

        for tip, speed in self._tips:
            glow = 0.30 + min(0.5, speed / 1800.0)
            r.circle(tip[0], tip[1], 34, (0.30, 0.78, 1.0), glow, additive=True)

        self.sparks.render(r)
