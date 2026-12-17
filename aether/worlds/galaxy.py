"""WORLD 3 — GALAXY.

Pinch to create stars.  Nearby stars link into constellations.  Hold
still and the stars around your hand start to orbit.  A fast open hand
triggers a colorful supernova.
"""

from __future__ import annotations

import colorsys
import math
import random

from ..core.input_state import EVENT_OPEN_FAST, EVENT_PINCH_ON
from ..physics.particles import ParticleSystem
from ..rendering.renderer import SID_DOT, SID_RING, SID_STAR
from .base import World

MAX_STARS = 150
LINK_RADIUS = 175


def _star_color(hue: float):
    h = hue % 1.0
    if random.random() < 0.12:
        return (1.0, 1.0, 1.0)
    return colorsys.hsv_to_rgb(h, 0.45, 1.0)


class GalaxyWorld(World):
    number = 3
    key = "galaxy"
    name = "GALAXY"
    audio_key = "space"

    def __init__(self, env):
        super().__init__(env)
        self.stars: list[dict] = []
        self.fx = ParticleSystem(500)
        self.shocks: list[dict] = []
        self.flash = 0.0
        self.env_hands = []
        self._pinch_hold: dict[int, float] = {}
        self._still_time: dict[int, float] = {}
        self._orbit_hands: dict[int, tuple] = {}
        rng = random.Random(42)
        self.bg = [
            {
                "x": rng.uniform(0, 1), "y": rng.uniform(0, 1),
                "size": rng.uniform(1.0, 3.2), "phase": rng.uniform(0, 6.28),
                "rate": rng.uniform(0.5, 2.0),
            }
            for _ in range(90)
        ]
        self.nebulae = [
            {"x": rng.uniform(0, 1), "y": rng.uniform(0, 1),
             "size": rng.uniform(0.35, 0.7), "hue": rng.choice([0.55, 0.6, 0.68, 0.75]),
             "phase": rng.uniform(0, 6.28)}
            for _ in range(5)
        ]

    def reset(self) -> None:
        self.stars.clear()
        self.fx.reset()
        self.shocks.clear()
        self.flash = 0.0
        self._pinch_hold.clear()
        self._still_time.clear()

    def on_enter(self) -> None:
        self.env.sounds.set_ambience(self.audio_key)

    # ------------------------------------------------------------------ sim
    def _spawn_stars(self, x: float, y: float, n: int, spread: float = 60.0) -> None:
        for _ in range(n):
            if len(self.stars) >= MAX_STARS:
                return
            self.stars.append({
                "x": x + random.uniform(-spread, spread),
                "y": y + random.uniform(-spread, spread),
                "vx": random.uniform(-24, 24),
                "vy": random.uniform(-24, 24),
                "size": random.uniform(3.0, 9.0),
                "hue": random.uniform(0.52, 0.78),
                "color": None,
                "phase": random.uniform(0, 6.28),
                "rate": random.uniform(1.0, 3.0),
            })
            self.stars[-1]["color"] = _star_color(self.stars[-1]["hue"])

    def update(self, dt: float, hands, events) -> None:
        super().update(dt, hands, events)
        self.env_hands = hands
        self.flash *= math.exp(-2.8 * dt)
        self._orbit_hands.clear()

        for ev_type, ev in events:
            if ev_type == EVENT_PINCH_ON:
                self._spawn_stars(ev["x"], ev["y"], random.randint(3, 7))
                self.env.sounds.one_shot("blip", 0.7)
            elif ev_type == EVENT_OPEN_FAST:
                self._supernova(ev["x"], ev["y"], ev["speed"])

        for hand in hands:
            hid = hand.id
            if hand.pinch:
                self._pinch_hold[hid] = self._pinch_hold.get(hid, 0.0) + dt
                if self._pinch_hold[hid] > 0.18:
                    self._spawn_stars(hand.index_tip[0], hand.index_tip[1], 1, 14)
                    self._pinch_hold[hid] = 0.0
            else:
                self._pinch_hold[hid] = 0.0

            if hand.speed < 46.0:
                self._still_time[hid] = self._still_time.get(hid, 0.0) + dt
            else:
                self._still_time[hid] = 0.0
            if self._still_time.get(hid, 0.0) > 0.75 and hand.open:
                self._orbit_hands[hid] = hand.palm

        self._update_stars(dt)
        self.fx.update(dt)
        for shock in self.shocks:
            shock["age"] += dt
        self.shocks = [s for s in self.shocks if s["age"] < 1.1]

    def _update_stars(self, dt: float) -> None:
        for s in self.stars:
            s["vx"] *= 0.975
            s["vy"] *= 0.975
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
            s["phase"] += s["rate"] * dt
            if s["x"] < 6:
                s["x"], s["vx"] = 6, abs(s["vx"])
            elif s["x"] > self.w - 6:
                s["x"], s["vx"] = self.w - 6, -abs(s["vx"])
            if s["y"] < 6:
                s["y"], s["vy"] = 6, abs(s["vy"])
            elif s["y"] > self.h - 6:
                s["y"], s["vy"] = self.h - 6, -abs(s["vy"])

        for palm in self._orbit_hands.values():
            px, py = palm
            for s in self.stars:
                dx, dy = s["x"] - px, s["y"] - py
                d = math.hypot(dx, dy)
                if d > 330.0 or d < 1e-6:
                    continue
                k = 1.0 - d / 330.0
                wx = 0.85 * k
                tx = -dy / d
                ty = dx / d
                s["vx"] += (tx * wx - s["vx"] * 0.02) * k * 2.4 * dt * 60
                s["vy"] += (ty * wx - s["vy"] * 0.02) * k * 2.4 * dt * 60
                s["vx"] -= dx / d * s["vx"] * 0.002 * k
                s["vy"] -= dy / d * s["vy"] * 0.002 * k

    def _supernova(self, x: float, y: float, speed: float) -> None:
        strength = min(1.4, 0.6 + speed / 900.0)
        self.shocks.append({"x": x, "y": y, "age": 0.0, "strength": strength})
        self.fx.burst(
            x, y, int(60 * strength), ((0.3, 1.0), (0.2, 0.9), (0.5, 1.0)),
            120, 820 * strength, 3.0, 10.0, 1.2, 2.6,
            sprite=SID_STAR, alpha=1.0, gravity=30.0, drag=1.6,
        )
        for s in self.stars:
            dx, dy = s["x"] - x, s["y"] - y
            d = math.hypot(dx, dy)
            if d < 620.0 and d > 1e-6:
                push = (1.0 - d / 620.0) * 620.0 * strength
                s["vx"] += dx / d * push
                s["vy"] += dy / d * push
        self.flash = min(0.5, self.flash + 0.16)
        self.env.sounds.one_shot("boom", min(1.0, 0.5 + strength * 0.4))
        self.env.sounds.one_shot("chime", 0.35)

    # ------------------------------------------------------------------ draw
    def render_background(self, r) -> None:
        w, h = self.w, self.h
        r.rect(0, 0, w, h, (0.008, 0.01, 0.03), 1.0, additive=False)
        for neb in self.nebulae:
            drift_x = math.sin(self.t * 0.02 + neb["phase"]) * w * 0.04
            drift_y = math.cos(self.t * 0.015 + neb["phase"] * 1.7) * h * 0.03
            rgb = colorsys.hsv_to_rgb(neb["hue"], 0.6, 1.0)
            r.draw_sprite(SID_DOT, neb["x"] * w + drift_x, neb["y"] * h + drift_y,
                          neb["size"] * w, (rgb[0] * 0.35, rgb[1] * 0.45, rgb[2] * 0.75), 0.10,
                          additive=True)
        drift = (self.t * 6.0) % h
        for s in self.bg:
            y = (s["y"] * h + drift) % h
            tw = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(s["phase"] + self.t * s["rate"]))
            r.draw_sprite(SID_DOT, s["x"] * w, y, s["size"] * 6.0,
                          (0.5, 0.65, 1.0), tw * 0.35, additive=True)

    def render(self, r) -> None:
        # constellation links (batched into a single stroked path)
        stars = self.stars
        links = []
        for i in range(len(stars)):
            a = stars[i]
            for j in range(i + 1, len(stars)):
                b = stars[j]
                dx = a["x"] - b["x"]
                dy = a["y"] - b["y"]
                if dx * dx + dy * dy > LINK_RADIUS * LINK_RADIUS:
                    continue
                links.append([(a["x"], a["y"]), (b["x"], b["y"])])
        if links:
            pulse = 0.55 + 0.45 * math.sin(self.t * 1.4)
            r.polylines(links, 1.2, (0.45, 0.65, 1.0), pulse * 0.30,
                        additive=True, glow=1.8)

        for s in stars:
            tw = 0.65 + 0.35 * math.sin(s["phase"])
            r.draw_sprite(SID_STAR, s["x"], s["y"], s["size"] * 5.0,
                          s["color"], tw, s["phase"] * 0.7, additive=True)

        for palm in self._orbit_hands.values():
            r.ring(palm[0], palm[1], 130, (0.4, 0.7, 1.0), 0.10, additive=True)
            r.ring(palm[0], palm[1], 90, (0.4, 0.7, 1.0), 0.08, additive=True)

        for shock in self.shocks:
            t = shock["age"] / 1.1
            radius = 30 + t * 900 * shock["strength"]
            alpha = (1.0 - t) * 0.6
            r.ring(shock["x"], shock["y"], radius, (0.8, 0.9, 1.0), alpha, additive=True)
            r.circle(shock["x"], shock["y"], 40 + t * 300, (1.0, 0.9, 0.7), alpha * 0.5, additive=True)

        self.fx.render(r)

        for hand in self.env_hands:
            x, y = hand.index_tip
            if hand.pinch:
                r.circle(x, y, 20, (0.9, 0.95, 1.0), 0.5, additive=True)
            else:
                r.circle(x, y, 14, (0.5, 0.75, 1.0), 0.28, additive=True)

        if self.flash > 0.01:
            r.rect(0, 0, self.w, self.h, (1.0, 0.95, 0.85), min(0.22, self.flash), additive=True)
