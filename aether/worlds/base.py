"""World base classes and shared environment."""

from __future__ import annotations


class WorldEnv:
    """Everything a world needs, injected at construction time."""

    def __init__(self, cfg, width: int, height: int, sounds):
        self.cfg = cfg
        self.w = width
        self.h = height
        self.sounds = sounds


class World:
    """Interface every interactive world implements."""

    number = 0
    key = "world"
    name = "WORLD"
    audio_key = "space"

    def __init__(self, env: WorldEnv):
        self.env = env
        self.t = 0.0

    @property
    def w(self) -> int:
        return self.env.w

    @property
    def h(self) -> int:
        return self.env.h

    def on_enter(self) -> None:
        pass

    def on_exit(self) -> None:
        pass

    def reset(self) -> None:
        pass

    def update(self, dt: float, hands, events) -> None:
        self.t += dt

    def render_background(self, r) -> None:
        pass

    def render(self, r) -> None:
        pass
