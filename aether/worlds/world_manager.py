"""World orchestration and full-screen animated transitions.

Transition choreography (1.5 s):
  Phase A (0.0-0.35)  : current world zooms in while a bright flash rises
  Phase B (0.35-0.65) : cover is opaque, world swaps, particle explosion
                        + the new world's title animates in
  Phase C (0.65-1.0)  : cover fades out, camera settles back to 1.0
"""

from __future__ import annotations

import math
import random

from ..core.input_state import EVENT_SWIPE_RIGHT
from ..physics.particles import ParticleSystem
from ..rendering.renderer import SID_DOT, SID_STAR
from ..utils.mathx import clamp, smoothstep
from .base import WorldEnv


class Transition:
    def __init__(self, to_index: int, t0: float, duration: float = 1.5):
        self.to_index = to_index
        self.t0 = t0
        self.duration = duration

    def p(self, t: float) -> float:
        return clamp((t - self.t0) / self.duration, 0.0, 1.0)

    def zoom(self, t: float) -> float:
        return 1.0 + 0.13 * math.sin(math.pi * self.p(t))

    def cover_alpha(self, t: float) -> float:
        p = self.p(t)
        if p < 0.35:
            return smoothstep(0.0, 0.32, p)
        if p < 0.65:
            return 1.0
        return 1.0 - smoothstep(0.65, 1.0, p)

    def title_progress(self, t: float) -> float:
        p = self.p(t)
        if p < 0.55:
            return 0.0
        return smoothstep(0.55, 0.95, p)


class WorldManager:
    def __init__(self, env: WorldEnv, world_classes: list):
        self.env = env
        self.worlds = [cls(env) for cls in world_classes]
        self.count = len(self.worlds)
        self.index = clamp(int(env.cfg["worlds"]["start_index"]), 0, self.count - 1)
        self.current = self.worlds[self.index]
        self.current.on_enter()
        self.transition: Transition | None = None
        self.swap_done = True
        self.time = 0.0
        self.fx = ParticleSystem(700)
        self.explosion_t = 0.0

    # ------------------------------------------------------------------ sim
    def update(self, dt: float, hands, events) -> None:
        self.time += dt
        for ev_type, ev in events:
            if ev_type == EVENT_SWIPE_RIGHT:
                self.next()
                break

        if self.transition is not None:
            p = self.transition.p(self.time)
            if not self.swap_done and p >= 0.5:
                self._do_swap()
            if self.swap_done:
                self.current.update(dt, hands, events)
            if p >= 1.0:
                self.transition = None
                self.fx.reset()
                return
            self.fx.update(dt)
            self.explosion_t += dt
        else:
            self.current.update(dt, hands, events)

    def _do_swap(self) -> None:
        self.current.on_exit()
        self.index = self.transition.to_index
        self.current = self.worlds[self.index]
        self.current.on_enter()
        self.swap_done = True
        cx, cy = self.env.w / 2, self.env.h / 2
        self.fx.burst(
            cx, cy, 150,
            ((0.25, 1.0), (0.45, 1.0), (0.6, 1.0)),
            140, 1500, 3.0, 9.0, 0.7, 1.5,
            sprite=SID_STAR, alpha=1.0, gravity=60.0, drag=1.8,
        )
        self.fx.burst(
            cx, cy, 60,
            ((0.55, 1.0), (0.7, 1.0), (0.85, 1.0)),
            40, 420, 6.0, 16.0, 0.9, 1.8,
            sprite=SID_DOT, alpha=0.9, gravity=-10.0, drag=1.2,
        )
        self.explosion_t = 0.0

    def next(self) -> None:
        if self.transition is not None:
            return
        self._start(self.index + 1)

    def prev(self) -> None:
        if self.transition is not None:
            return
        self._start(self.index - 1)

    def goto(self, i: int) -> None:
        if self.transition is not None:
            return
        self._start(i % self.count)

    def _start(self, to_index: int) -> None:
        to_index = to_index % self.count
        if to_index == self.index:
            return
        self.transition = Transition(to_index, self.time, self.env.cfg["worlds"]["transition_seconds"])
        self.swap_done = False

    def reset_current(self) -> None:
        self.current.reset()

    # ------------------------------------------------------------------ info
    def camera(self):
        if self.transition is not None:
            return (self.transition.zoom(self.time), self.env.w / 2, self.env.h / 2)
        return (1.0, self.env.w / 2, self.env.h / 2)

    def ui_info(self) -> dict:
        info = {
            "index": self.index,
            "count": self.count,
            "name": self.current.name,
            "transition": None,
        }
        if self.transition is not None:
            info["transition"] = {
                "to_name": self.worlds[self.transition.to_index].name,
                "to_index": self.transition.to_index,
                "p": self.transition.p(self.time),
                "cover_alpha": self.transition.cover_alpha(self.time),
                "title_progress": self.transition.title_progress(self.time),
            }
        return info

    # ------------------------------------------------------------------ draw
    def render_background(self, r) -> None:
        if self.transition is not None and not self.swap_done:
            self.worlds[self.transition.to_index].render_background(r)
        else:
            self.current.render_background(r)

    def render(self, r) -> None:
        if self.transition is not None and not self.swap_done:
            self.worlds[self.transition.to_index].render(r)
        else:
            self.current.render(r)

    def render_fx(self, r) -> None:
        if self.transition is None:
            return
        self.fx.render(r)
        if self.explosion_t < 0.55:
            k = self.explosion_t / 0.55
            radius = 40 + k * 1600
            r.ring(self.env.w / 2, self.env.h / 2, radius, (0.85, 0.95, 1.0),
                   (1.0 - k) * 0.7, additive=True)
            r.ring(self.env.w / 2, self.env.h / 2, radius * 0.7, (0.6, 0.8, 1.0),
                   (1.0 - k) * 0.4, additive=True)
