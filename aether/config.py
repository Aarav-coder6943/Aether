"""Central configuration for Aether.

Values can be overridden at runtime via a JSON file passed with
``--config path.json`` on the command line.  The JSON only needs to
contain the keys the user wants to change; a shallow merge is applied
per top-level section.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field


DEFAULTS = {
    "window": {
        "width": 1280,
        "height": 720,
        "fullscreen": False,
        "title": "AETHER",
    },
    "camera": {
        "id": 0,
        "width": 640,
        "height": 480,
        "max_hands": 2,
        "reopen_delay_s": 2.0,
    },
    "render": {
        "backend": "auto",          # "auto" | "gl" | "raster"
        "target_fps": 60,
        "msaa": 4,
        "use_gpu_preview": False,
    },
    "worlds": {
        "start_index": 0,
        "transition_seconds": 1.5,
    },
    "gesture": {
        "swipe_distance_frac": 0.24,   # fraction of window width
        "swipe_min_speed": 620,        # px/s
        "pinch_px": 30,
        "open_speed": 300,             # px/s needed for a "fast open"
        "idle_seconds": 2.4,
        "cooldown_s": 1.4,
    },
    "water": {
        "grid_width": 400,
        "grid_height": 230,
    },
    "particles": {
        "gravity_count": 380,
    },
    "audio": {
        "enabled": True,
        "master_volume": 0.75,
        "ambience_volume": 0.22,
        "cache_dir": "assets/generated",
    },
    "debug": {
        "show_fps": False,
        "show_hands": False,
    },
    "mouse_fallback": True,
    "idle": {
        "world_reset_on_idle": False,
    },
}


@dataclass
class Config:
    """Merged configuration tree with attribute access."""

    data: dict = field(default_factory=lambda: copy.deepcopy(DEFAULTS))

    def __getitem__(self, key: str):
        return self.data[key]

    def __getattr__(self, name: str):
        data = self.__dict__.get("data", {})
        if name in data:
            return data[name]
        raise AttributeError(name)

    def merge(self, other: dict) -> None:
        for section, values in other.items():
            if not isinstance(values, dict):
                self.data[section] = values
                continue
            base = self.data.setdefault(section, {})
            if not isinstance(base, dict):
                base = self.data[section] = {}
            base.update(values)

    def load_json(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as fh:
            self.merge(json.load(fh))


def load_config(path: str | None = None) -> Config:
    cfg = Config()
    if path:
        cfg.load_json(path)
    return cfg
