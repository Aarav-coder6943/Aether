"""WORLD 4 — MAGIC WAND.

The index finger is a magic wand.  Draw circles to open portals, stars
to unleash spark explosions, spirals to release magical bursts.  Golden
sparkles and purple glow everywhere.
"""

from __future__ import annotations

import math
import random

from ..physics.particles import ParticleSystem
from ..rendering.renderer import SID_DOT, SID_RING, SID_SPARK, SID_STAR
from .base import World

TRAIL_MAX = 220
TRAIL_AGE = 2.4

GOLD = (1.0, 0.78, 0.30)
PURPLE = (0.55, 0.35, 0.95)


class MagicWorld(World):
    number = 4
    key = "magic"
    name = "MAGIC WAND"
    audio_key = "magic"

    def __init__(self, env):
        super().__init__(env)
        self.trails: dict[int, list] = {}
        self.portals: list[dict] = []
        self.fx = ParticleSystem(600)
        self.flash = 0.0
        self.env_hands = []

    def reset(self) -> None:
        self.trails.clear()
        self.portals.clear()
        self.fx.reset()
        self.flash = 0.0

    def on_enter(self) -> None:
        self.env.sounds.set_ambience(self.audio_key)

    # ------------------------------------------------------------------ sim
    def update(self, dt: float, hands, events) -> None:
        super().update(dt, hands, events)
        self.env_hands = hands
        self.flash *= math.exp(-4.0 * dt)
        now = self.t

        seen = set()
        for hand in hands:
            hid = hand.id
            seen.add(hid)
            trail = self.trails.setdefault(hid, [])
            tip = hand.index_tip
            if trail and math.hypot(tip[0] - trail[-1][0], tip[1] - trail[-1][1]) < 4.0:
                trail[-1] = (tip[0], tip[1], now)
            else:
                trail.append((tip[0], tip[1], now))
                if len(trail) > TRAIL_MAX:
                    del trail[:len(trail) - TRAIL_MAX]

            if hand.speed > 380.0 and random.random() < dt * 14.0:
                a = random.uniform(0, math.tau)
                self.fx.spawn(
                    tip[0], tip[1], math.cos(a) * 90, math.sin(a) * 90 - 30,
                    random.uniform(1.5, 3.5), GOLD, random.uniform(0.25, 0.6),
                    sprite=SID_SPARK, gravity=60.0, drag=2.0,
                )
                self.fx.particles[-1].rot = math.atan2(
                    self.fx.particles[-1].vy, self.fx.particles[-1].vx)

            if len(trail) > 90 and hand.speed < 90.0:
                self._try_gesture(hid, trail)
                self.trails[hid] = []

        for hid in list(self.trails):
            if hid not in seen:
                trail = self.trails[hid]
                if len(trail) > 60:
                    self._try_gesture(hid, trail)
                self.trails.pop(hid, None)

        for trail in self.trails.values():
            while trail and now - trail[0][2] > TRAIL_AGE:
                trail.pop(0)

        for portal in self.portals:
            portal["age"] += dt
        self.portals = [p for p in self.portals if p["age"] < p["life"]]
        self.fx.update(dt)

    def _try_gesture(self, hid: int, trail: list) -> None:
        pts = [trail[i] for i in range(0, len(trail), 3)]
        if len(pts) < 14:
            return
        shape = self._classify(pts)
        if shape is None:
            self._fizzle(pts[-1][0], pts[-1][1])
            return
        x, y = pts[-1][0], pts[-1][1]
        if shape == "circle":
            self._portal(x, y)
        elif shape == "star":
            self._star_burst(x, y)
        elif shape == "spiral":
            self._spiral_burst(x, y)
        self.env.sounds.one_shot("sparkle", 0.8)

    @staticmethod
    def _classify(pts) -> str | None:
        n = len(pts)
        cx = sum(p[0] for p in pts) / n
        cy = sum(p[1] for p in pts) / n
        radii = [math.hypot(p[0] - cx, p[1] - cy) for p in pts]
        mean_r = sum(radii) / n
        if mean_r < 12.0:
            return None
        var = math.sqrt(sum((r - mean_r) ** 2 for r in radii) / n) / mean_r
        closure = math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1])

        if closure < mean_r * 0.55 and var < 0.26:
            return "circle"

        spikes = 0
        for i in range(1, n - 1):
            if (radii[i] > radii[i - 1] and radii[i] > radii[i + 1]
                    and radii[i] > mean_r * 1.12):
                spikes += 1
        if spikes >= 4:
            return "star"

        turn = 0.0
        prev_a = None
        for i in range(1, n):
            dx = pts[i][0] - pts[i - 1][0]
            dy = pts[i][1] - pts[i - 1][1]
            a = math.atan2(dy, dx)
            if prev_a is not None:
                d = a - prev_a
                turn += abs((d + math.pi) % (2 * math.pi) - math.pi)
            prev_a = a
        if turn > math.pi * 5.0:
            return "spiral"
        return None

    def _fizzle(self, x: float, y: float) -> None:
        self.fx.burst(x, y, 8, ((0.5, 0.8), (0.3, 0.6), (0.9, 1.0)),
                      30, 140, 2.0, 4.5, 0.4, 0.9, sprite=SID_SPARK, drag=2.0)

    def _portal(self, x: float, y: float) -> None:
        self.portals.append({"x": x, "y": y, "age": 0.0, "life": 2.6})
        for i in range(34):
            a = random.uniform(0, math.tau)
            rad = random.uniform(30, 90)
            self.fx.spawn(
                x, y, math.cos(a) * rad * 1.5, math.sin(a) * rad * 1.5,
                random.uniform(2.5, 5.0), PURPLE, random.uniform(0.6, 1.3),
                sprite=SID_DOT, drag=3.2,
            )
            self.fx.particles[-1].rot = 0.0
        self.env.sounds.one_shot("whoosh", 0.9)

    def _star_burst(self, x: float, y: float) -> None:
        self.flash = min(0.35, self.flash + 0.18)
        self.fx.burst(x, y, 40, ((1.0, 1.0), (0.65, 0.9), (0.2, 0.6)),
                      140, 780, 2.0, 6.0, 0.5, 1.3, sprite=SID_STAR,
                      alpha=1.0, gravity=120.0, drag=1.2)
        self.fx.burst(x, y, 16, ((1.0, 1.0), (0.8, 0.95), (0.3, 0.5)),
                      40, 240, 3.0, 8.0, 0.7, 1.6, sprite=SID_DOT, drag=1.0)

    def _spiral_burst(self, x: float, y: float) -> None:
        for i in range(46):
            t = i / 46.0
            a = t * 6.283 * 2.6
            rad = 40 + t * 260
            self.fx.spawn(
                x, y, math.cos(a) * rad * 2.4, math.sin(a) * rad * 2.4,
                random.uniform(2.0, 4.5),
                (0.85 - 0.3 * t, 0.5, 1.0 - 0.4 * t),
                random.uniform(0.5, 1.2), sprite=SID_SPARK, drag=2.4,
            )
        self.env.sounds.one_shot("chime", 0.6)

    # ------------------------------------------------------------------ draw
    def render_background(self, r) -> None:
        w, h = self.w, self.h
        r.rect(0, 0, w, h, (0.02, 0.012, 0.045), 1.0, additive=False)
        r.draw_sprite(SID_DOT, w * 0.72, h * 0.20, w * 0.8, (0.16, 0.05, 0.28), 0.35, additive=True)
        r.draw_sprite(SID_DOT, w * 0.25, h * 0.75, w * 0.7, (0.05, 0.08, 0.30), 0.30, additive=True)
        drift = (self.t * 8.0) % h
        for i in range(26):
            y = (i * 47 + drift) % h
            x = (math.sin(self.t * 0.3 + i * 1.7) * 40 + i * 97) % w
            r.draw_sprite(SID_DOT, x, y, 7.0, (0.6, 0.45, 0.95), 0.22, additive=True)

    def render(self, r) -> None:
        # wand trails: old segments glow purple, fresh segments burn gold
        for trail in self.trails.values():
            if len(trail) < 2:
                continue
            recent = []
            old = []
            for i, (x, y, t) in enumerate(trail):
                bucket = recent if (self.t - t) < 0.55 else old
                bucket.append((x, y))
            if len(old) >= 2:
                r.polyline(old, 4.5, PURPLE, 0.30, additive=True, glow=2.0)
                r.polyline(old, 1.6, PURPLE, 0.45, additive=True)
            if len(recent) >= 2:
                r.polyline(recent, 5.5, GOLD, 0.55, additive=True, glow=2.2)
                r.polyline(recent, 2.0, (1.0, 0.92, 0.7), 0.85, additive=True)
            if trail:
                x, y, t = trail[-1]
                r.circle(x, y, 12, PURPLE, 0.55, additive=True)

        for portal in self.portals:
            t = portal["age"] / portal["life"]
            pulse = 0.75 + 0.25 * math.sin(self.t * 6.0)
            r.ring(portal["x"], portal["y"], 46 + t * 34, (0.7, 0.45, 1.0),
                   0.5 * pulse * (1.0 - t * 0.5), additive=True)
            r.ring(portal["x"], portal["y"], 26 + t * 20, (0.85, 0.6, 1.0),
                   0.35 * (1.0 - t), additive=True)
            r.circle(portal["x"], portal["y"], 16, PURPLE, 0.8 * (1.0 - t * 0.6), additive=True)
            if random.random() < 0.35:
                self.fx.spawn(portal["x"], portal["y"],
                              random.uniform(-60, 60), random.uniform(-60, 60),
                              random.uniform(1.5, 3.0), GOLD,
                              random.uniform(0.3, 0.7), sprite=SID_SPARK, drag=3.0)

        self.fx.render(r)

        for hand in self.env_hands:
            x, y = hand.index_tip
            r.circle(x, y, 18, PURPLE, 0.55, additive=True)
            r.draw_sprite(SID_STAR, x, y, 14, GOLD, 0.8, self.t * 3.0, additive=True)

        if self.flash > 0.01:
            r.rect(0, 0, self.w, self.h, (1.0, 0.92, 0.6), min(0.16, self.flash), additive=True)
