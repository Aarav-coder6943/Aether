"""Headless smoke test for Aether.

Runs hundreds of simulated frames through every world — including
transitions, pinches, swipes, supernovas and black holes — with the
raster backend and offscreen platform, and fails loudly on any error.

Usage:  python scripts/smoke.py
"""

from __future__ import annotations

import math
import os
import random
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["AETHER_MSAA"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402


def synthetic_hand(px, py, pinch=False, s=1.0):
    pts = [
        (px, py + 0.09 * s), (px - 0.045 * s, py + 0.02 * s),
        (px - 0.060 * s, py - 0.005 * s), (px - 0.070 * s, py - 0.030 * s),
        (px - 0.075 * s, py - 0.050 * s),
        (px - 0.020 * s, py + 0.005 * s), (px - 0.028 * s, py - 0.035 * s),
        (px - 0.026 * s, py - 0.055 * s), (px - 0.024 * s, py - 0.075 * s),
        (px, py + 0.005 * s), (px, py - 0.040 * s), (px, py - 0.060 * s),
        (px, py - 0.080 * s),
        (px + 0.020 * s, py + 0.005 * s), (px + 0.028 * s, py - 0.035 * s),
        (px + 0.026 * s, py - 0.055 * s), (px + 0.024 * s, py - 0.075 * s),
        (px + 0.038 * s, py + 0.010 * s), (px + 0.044 * s, py - 0.020 * s),
        (px + 0.043 * s, py - 0.040 * s), (px + 0.041 * s, py - 0.060 * s),
    ]
    if pinch:
        pts[4] = (px - 0.012 * s, py - 0.020 * s)
        pts[8] = (px - 0.012 * s, py - 0.034 * s)
    return {"pts": pts, "side": "test"}


def main() -> int:
    app = QApplication(sys.argv)
    from PySide6.QtGui import QImage, QPainter

    from aether.audio.sound_engine import SoundEngine
    from aether.config import load_config
    from aether.core.app import _Logic
    from aether.core.input_state import EVENT_PINCH_ON, InputState
    from aether.rendering.painter_backend import PainterBackend

    def say(msg):
        print(msg, flush=True)

    cfg = load_config()
    cfg["audio"]["enabled"] = False
    cfg["window"]["width"] = 960
    cfg["window"]["height"] = 540

    sounds = SoundEngine(cfg)
    logic = _Logic(cfg, sounds, 960, 540)
    logic.renderer = PainterBackend(960, 540)
    canvas = QImage(960, 540, QImage.Format.Format_ARGB32_Premultiplied)
    say("setup ok")

    # ---------------- 1. water physics sanity -------------------------------
    from aether.physics.water import WaterSurface
    water = WaterSurface(400, 230)
    for i in range(900):
        water.step(1 / 60)
        if i % 120 == 0:
            water.disturb(200, 115, 1.0)
    h = water.h1
    assert not math.isnan(float(h.min())) and abs(float(h.max())) < 5.0, "water unstable"
    img = water.render()
    assert img.shape == (230, 400, 3) and img.dtype.kind == "u", "water render bad"
    say("water ok")

    # ---------------- 2. gesture unit test ----------------------------------
    inp = InputState(cfg, 960, 540)
    hand = synthetic_hand(0.5, 0.4)
    inp.update([hand], 1 / 60)
    assert len(inp.hands) == 1 and inp.hands[0].open, "open hand not detected"

    pinch_hand = synthetic_hand(0.5, 0.4, pinch=True)
    inp.update([pinch_hand], 1 / 60)
    events = {e[0] for e in inp.events}
    assert EVENT_PINCH_ON in events, "pinch not detected"
    say("gestures ok")

    # ---------------- 3. full simulation ------------------------------------
    rng = random.Random(7)
    t = 0.0
    frames = 0
    modes = [
        ("drift", 0.0),
        ("fast", 0.0),
        ("pinch", 0.0),
        ("swipe", 0.0),
        ("none", 0.0),
    ]
    for step in range(1500):
        dt = 1 / 60
        mode, phase = modes[step // 300]
        px = 0.5 + 0.18 * math.sin(t * (4.0 if mode == "fast" else 0.7))
        py = 0.42 + 0.10 * math.cos(t * (5.0 if mode == "fast" else 0.6))
        raw = []
        if mode != "none":
            raw.append(synthetic_hand(px, py, pinch=(mode == "pinch")))
            if mode == "swipe":
                raw.append(synthetic_hand(px + 0.2, py + 0.1))
        if mode == "fast":
            px2 = 0.65 + 0.1 * math.sin(t * 7.0)
            raw.append(synthetic_hand(px2, py))
        logic.input.update(raw, dt)
        logic.manager.update(dt, logic.input.hands, logic.input.events)
        if step % 300 == 0:
            say(f"frame {step} world {logic.manager.index} transition {logic.manager.transition is not None} hands {len(logic.input.hands)}")

        p = QPainter(canvas)
        logic.renderer.begin_frame()
        logic.manager.render_background(logic.renderer)
        logic.manager.render(logic.renderer)
        logic.manager.render_fx(logic.renderer)
        logic.renderer.end_frame()
        state = {
            "info": logic.manager.ui_info(),
            "idle_fraction": logic.input.idle_fraction,
            "fps": 60.0,
            "hands": len(logic.input.hands),
            "debug": True,
            "backend": "Raster",
        }
        logic.overlay.paint(p, state)
        p.end()
        frames += 1
        t += dt
        if step % 300 == 150:
            logic.manager.next()
        if step % 600 == 450:
            logic.manager.reset_current()

    # ---------------- 4. audio synthesis ------------------------------------
    import tempfile
    from aether.audio import synth
    tmp = tempfile.mkdtemp(prefix="aether_assets_")
    synth.generate_missing(tmp)
    names = synth.all_asset_names(tmp)
    for n in names:
        assert os.path.exists(n) and os.path.getsize(n) > 0, f"missing asset {n}"

    logic.tracker = None
    print(f"OK: {frames} frames simulated, all 5 worlds + transitions, "
          f"water stable, {len(names)} audio assets generated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
