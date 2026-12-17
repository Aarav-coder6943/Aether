"""WORLD 2 — LIGHTNING.

Fast fingertip motion summons branching electric arcs.  Sparks break off
and fall; with two hands a live arc connects the fingertips.  Strong
arcs flash the screen.
"""

from __future__ import annotations

import math
import random

from ..physics.particles import ParticleSystem
from ..rendering.renderer import SID_DOT, SID_SPARK
from .base import World


class LightningWorld(World):
    number = 2
    key = "lightning"
    name = "LIGHTNING"
    audio_key = "storm"

    def __init__(self, env):
        super().__init__(env)
        self.arcs: list[dict] = []
        self.sparks = ParticleSystem(700)
        self.flash = 0.0
        self.env_hands = []
        self._crackle_cd = 1.0
        self._far_flash = 0.0
        self._clouds: list[dict] = []
        for i in range(7):
            self._clouds.append({
                "x": env.w * random.random(),
                "y": env.h * (0.15 + 0.65 * random.random()),
                "size": env.w * random.uniform(0.22, 0.42),
                "speed": random.uniform(4.0, 12.0),
                "drift": random.choice([-1.0, 1.0]),
            })

    def reset(self) -> None:
        self.arcs.clear()
        self.sparks.reset()
        self.flash = 0.0
        self.env_hands = []

    def on_enter(self) -> None:
        self.env.sounds.set_ambience(self.audio_key)

    # ------------------------------------------------------------------ sim
    def _make_arc(self, x: float, y: float, intensity: float) -> dict:
        angle = random.uniform(-math.pi * 0.82, -math.pi * 0.18)
        reach = random.uniform(0.9, 1.6) * (110.0 + 220.0 * intensity)
        tx = x + math.cos(angle) * reach
        ty = y + math.sin(angle) * reach
        amp = random.uniform(0.18, 0.32) * reach

        def branch(p0, p1, depth: int, amp: float, pts: list):
            if depth <= 0 or random.random() < 0.22:
                pts.append(p1)
                return
            mx = (p0[0] + p1[0]) * 0.5 + random.uniform(-amp, amp)
            my = (p0[1] + p1[1]) * 0.5 + random.uniform(-amp, amp)
            branch(p0, (mx, my), depth - 1, amp * 0.55, pts)
            branch((mx, my), p1, depth - 1, amp * 0.55, pts)

        pts = [(x, y)]
        branch((x, y), (tx, ty), 4, amp, pts)
        sub = None
        if random.random() < 0.5:
            j = random.randint(1, max(1, len(pts) - 2))
            sx, sy = pts[j]
            sa = random.uniform(0, math.tau)
            sl = random.uniform(40, 130) * intensity
            sub_pts = [(sx, sy)]
            branch((sx, sy), (sx + math.cos(sa) * sl, sy + math.sin(sa) * sl),
                   3, sl * 0.3, sub_pts)
            sub = sub_pts
        life = random.uniform(0.14, 0.34) + 0.1 * intensity
        return {"pts": pts, "sub": sub, "width": random.uniform(1.6, 3.0),
                "life": life, "max_life": life}

    def _spawn_sparks(self, pts, n: int, intensity: float) -> None:
        for _ in range(n):
            p0 = random.choice(pts[:-1])
            p1 = pts[pts.index(p0) + 1] if p0 in pts[:-1] else pts[-1]
            a = random.random()
            sx = p0[0] + (p1[0] - p0[0]) * a
            sy = p0[1] + (p1[1] - p0[1]) * a
            ang = random.uniform(0, math.tau)
            sp = random.uniform(40, 380) * intensity
            self.sparks.spawn(
                sx, sy, math.cos(ang) * sp, math.sin(ang) * sp - 40.0,
                random.uniform(2.0, 5.5),
                random.choice([(0.7, 0.9, 1.0), (0.45, 0.7, 1.0), (1.0, 1.0, 1.0)]),
                random.uniform(0.25, 0.8),
                sprite=SID_SPARK, gravity=420.0, drag=1.4,
                rot_speed=0.0,
            )
            self.sparks.particles[-1].rot = math.atan2(
                self.sparks.particles[-1].vy, self.sparks.particles[-1].vx)

    def update(self, dt: float, hands, events) -> None:
        super().update(dt, hands, events)
        self.env_hands = hands
        self._crackle_cd -= dt
        self.flash *= math.exp(-5.0 * dt)
        self._far_flash *= math.exp(-3.0 * dt)

        spawn_prob = 0.015
        max_speed = 0.0
        for hand in hands:
            max_speed = max(max_speed, hand.speed)
            spawn_prob += min(0.10, hand.speed / 9000.0)
        if random.random() < spawn_prob * 60.0 * dt:
            hand = max(hands, key=lambda h: h.speed) if hands else None
            if hand:
                intensity = min(1.6, 0.35 + hand.speed / 1400.0)
                arc = self._make_arc(hand.index_tip[0], hand.index_tip[1], intensity)
                self.arcs.append(arc)
                self._spawn_sparks(arc["pts"], random.randint(6, 14), intensity)
                if arc["sub"]:
                    self._spawn_sparks(arc["sub"], 3, intensity)
                self.flash = min(0.42, self.flash + 0.045 + 0.045 * intensity)
                self.env.sounds.one_shot("crackle", min(1.0, 0.25 + intensity * 0.4))

        if len(hands) >= 2 and random.random() < dt * 30.0:
            a = hands[0].index_tip
            b = hands[1].index_tip
            connect = self._make_arc(a[0], a[1], 0.8)
            connect["pts"] = self._link(a, b)
            connect["sub"] = None
            connect["life"] = 0.16
            connect["max_life"] = 0.16
            connect["width"] = 3.2
            self.arcs.append(connect)
            self._spawn_sparks(connect["pts"], 8, 1.0)
            self.flash = min(0.5, self.flash + 0.09)
            self.env.sounds.one_shot("crackle", 0.8)

        if self._crackle_cd <= 0.0 and max_speed > 260.0:
            self.env.sounds.one_shot("crackle", min(1.0, 0.2 + max_speed / 3000.0))
            self._crackle_cd = random.uniform(0.7, 2.2)

        if self._crackle_cd <= -2.0:
            self._crackle_cd = random.uniform(0.0, 1.0)

        if random.random() < dt * 0.25:
            self._far_flash = 1.0

        for arc in self.arcs:
            arc["life"] -= dt
        self.arcs = [a for a in self.arcs if a["life"] > 0.0]
        self.sparks.update(dt)

        for c in self._clouds:
            c["x"] += c["speed"] * c["drift"] * dt
            if c["x"] < -c["size"]:
                c["x"] = self.w + c["size"]
            elif c["x"] > self.w + c["size"]:
                c["x"] = -c["size"]

    @staticmethod
    def _link(a, b):
        pts = [a]
        n = 9
        for i in range(1, n):
            t = i / n
            mx = a[0] + (b[0] - a[0]) * t + random.uniform(-18, 18)
            my = a[1] + (b[1] - a[1]) * t + random.uniform(-18, 18)
            pts.append((mx, my))
        pts.append(b)
        return pts

    # ------------------------------------------------------------------ draw
    def render_background(self, r) -> None:
        w, h = self.w, self.h
        r.rect(0, 0, w, h, (0.012, 0.016, 0.045), 1.0, additive=False)
        r.draw_sprite(SID_DOT, w * 0.8, h * 0.15, w * 1.3, (0.015, 0.02, 0.07), 0.9, additive=False)
        for c in self._clouds:
            r.draw_sprite(SID_DOT, c["x"], c["y"], c["size"], (0.05, 0.07, 0.13), 0.55, additive=False)
        if self._far_flash > 0.02:
            r.rect(0, 0, w, h, (0.55, 0.72, 1.0), min(0.10, self._far_flash * 0.06), additive=True)

    def render(self, r) -> None:
        w, h = self.w, self.h
        for arc in self.arcs:
            a = max(0.0, arc["life"] / arc["max_life"])
            pts = arc["pts"]
            r.polyline(pts, arc["width"] * 3.0, (0.30, 0.62, 1.0), a * 0.30,
                       additive=True, glow=2.2)
            r.polyline(pts, arc["width"], (0.82, 0.93, 1.0), a * 0.92, additive=True)
            if arc["sub"]:
                r.polyline(arc["sub"], arc["width"] * 2.2, (0.30, 0.62, 1.0),
                           a * 0.22, additive=True, glow=1.6)
                r.polyline(arc["sub"], arc["width"] * 0.8, (0.82, 0.93, 1.0),
                           a * 0.8, additive=True)

        self.sparks.render(r)

        for hand in self.env_hands:
            x, y = hand.index_tip
            r.circle(x, y, 26, (0.25, 0.55, 1.0), 0.45, additive=True)
            r.circle(x, y, 10, (0.9, 0.97, 1.0), 0.7, additive=True)

        if self.flash > 0.01:
            r.rect(0, 0, w, h, (0.62, 0.82, 1.0), min(0.30, self.flash), additive=True)
