"""Playback engine.

Loads the procedurally generated WAV assets into QSoundEffect objects:
five seamless ambient loops that crossfade when the world changes, plus
randomized one-shot variants (crackles, chimes, splashes, ...).
"""

from __future__ import annotations

import os
import random

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtMultimedia import QSoundEffect

from . import synth

LOOPS = {
    "water": "water_loop.wav",
    "storm": "storm_loop.wav",
    "space": "space_loop.wav",
    "magic": "magic_loop.wav",
    "gravity": "gravity_loop.wav",
}


class SoundEngine:
    def __init__(self, cfg, cache_dir: str | None = None):
        audio_cfg = cfg["audio"]
        self.enabled = bool(audio_cfg["enabled"])
        self.master = float(audio_cfg["master_volume"])
        self.ambience = float(audio_cfg["ambience_volume"])
        self.cache_dir = cache_dir or str(audio_cfg["cache_dir"])
        self._loops: dict[str, QSoundEffect] = {}
        self._shots: dict[str, list[QSoundEffect]] = {}
        self._targets: dict[str, float] = {}
        self._ramp = QTimer()
        self._ramp.setInterval(50)
        self._ramp.timeout.connect(self._tick)

        if self.enabled:
            try:
                synth.generate_missing(self.cache_dir)
                self._load()
            except Exception as exc:  # pragma: no cover - audio is best effort
                print(f"[aether] audio disabled: {exc}")
                self.enabled = False

    def _load(self) -> None:
        for key, name in LOOPS.items():
            sf = QSoundEffect()
            sf.setSource(QUrl.fromLocalFile(os.path.join(self.cache_dir, name)))
            sf.setLoopCount(-1)
            sf.setVolume(0.0)
            sf.play()
            self._loops[key] = sf
            self._targets[key] = 0.0
        variants = {
            "splash": ["splash.wav"],
            "crackle": [f"crackle_{i}.wav" for i in range(1, 7)],
            "chime": [f"chime_{i}.wav" for i in range(1, 9)],
            "boom": ["boom.wav"],
            "whoosh": ["whoosh.wav", "whoosh.wav"],
            "blip": [f"blip_{i}.wav" for i in range(1, 5)],
            "sparkle": [f"sparkle_{i}.wav" for i in range(1, 5)],
        }
        for key, files in variants.items():
            group = []
            for name in files:
                sf = QSoundEffect()
                sf.setSource(QUrl.fromLocalFile(os.path.join(self.cache_dir, name)))
                group.append(sf)
            self._shots[key] = group

    # ------------------------------------------------------------------ API
    def set_ambience(self, key: str) -> None:
        if not self.enabled:
            return
        for k in self._targets:
            self._targets[k] = 1.0 if k == key else 0.0
        if not self._ramp.isActive():
            self._ramp.start()

    def _tick(self) -> None:
        for key, sf in self._loops.items():
            target = self._targets.get(key, 0.0)
            cur = sf.volume()
            nxt = cur + (target - cur) * 0.35
            if abs(nxt - target) < 0.004:
                nxt = target
            sf.setVolume(max(0.0, min(1.0, nxt * self.ambience * self.master)))
        if all(abs(self._loops[k].volume() - self._targets[k] * self.ambience * self.master) < 0.005
               for k in self._targets):
            self._ramp.stop()

    def one_shot(self, key: str, volume: float = 1.0) -> None:
        if not self.enabled:
            return
        group = self._shots.get(key)
        if not group:
            return
        sf = random.choice(group)
        sf.setVolume(max(0.0, min(1.0, volume * self.master)))
        sf.play()

    def set_master(self, volume: float) -> None:
        self.master = volume

    def shutdown(self) -> None:
        self._ramp.stop()
        for sf in list(self._loops.values()) + [
            s for group in self._shots.values() for s in group
        ]:
            try:
                sf.stop()
            except Exception:
                pass
