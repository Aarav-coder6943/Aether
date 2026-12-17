"""AETHER — Interactive Motion Playground.

Entry point.  Run:  python main.py  [--config config.json] [--debug] [--raster]
"""

from __future__ import annotations

import argparse
import os
import sys

os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")


def main() -> int:
    parser = argparse.ArgumentParser(description="Aether — interactive motion playground")
    parser.add_argument("--config", type=str, default=None, help="JSON config override file")
    parser.add_argument("--debug", action="store_true", help="show FPS / hand debug HUD")
    parser.add_argument("--raster", action="store_true", help="force CPU raster rendering")
    parser.add_argument("--gl", action="store_true", help="force OpenGL rendering")
    parser.add_argument("--fullscreen", action="store_true", help="start in fullscreen")
    parser.add_argument("--no-audio", action="store_true", help="disable all sound")
    args = parser.parse_args()

    from PySide6.QtCore import QCoreApplication, Qt
    from PySide6.QtGui import QSurfaceFormat
    from PySide6.QtWidgets import QApplication

    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)

    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
    fmt.setDepthBufferSize(24)
    fmt.setSamples(int(os.environ.get("AETHER_MSAA", "4")))
    fmt.setSwapInterval(1)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication(sys.argv)

    from aether.audio.sound_engine import SoundEngine
    from aether.config import load_config
    from aether.core.app import AetherApp

    cfg = load_config(args.config)
    if args.debug:
        cfg["debug"]["show_fps"] = True
    if args.raster:
        cfg["render"]["backend"] = "raster"
    if args.gl:
        cfg["render"]["backend"] = "gl"
    if args.fullscreen:
        cfg["window"]["fullscreen"] = True
    if args.no_audio:
        cfg["audio"]["enabled"] = False

    sounds = SoundEngine(cfg)
    window = AetherApp(cfg, sounds)
    rc = app.exec()
    sounds.shutdown()
    return rc


if __name__ == "__main__":
    sys.exit(main())
