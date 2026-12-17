"""Application host: viewport widgets, render loop, camera thread,
keyboard/mouse routing and the adaptive frame timer.
"""

from __future__ import annotations

import time

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QKeyEvent, QPainter
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from ..core.hand_tracker import HandTracker
from ..core.input_state import EVENT_OPEN, EVENT_OPEN_FAST, InputState, SyntheticHand
from ..rendering.overlay import Overlay
from ..rendering.painter_backend import PainterBackend
from ..worlds import WORLD_CLASSES
from ..worlds.base import WorldEnv
from ..worlds.world_manager import WorldManager


class _Logic:
    """Shared frame logic for both viewport flavours."""

    def __init__(self, cfg, sounds, width, height):
        self.cfg = cfg
        self.env = WorldEnv(cfg, width, height, sounds)
        self.overlay = Overlay(cfg, width, height)
        self.input = InputState(cfg, width, height)
        self.manager = WorldManager(self.env, WORLD_CLASSES)
        self.renderer = None
        self.tracker = None
        self._last_index = self.manager.index
        self._fps = 30.0
        self._last_t = time.monotonic()
        self._mouse = QPoint(width // 2, height // 2)
        self._mouse_pinch = False
        self._mouse_open = False
        self._rmb_pressed = False
        self.camera_error = ""

    def resize(self, width: int, height: int) -> None:
        self.env.w = width
        self.env.h = height
        self.overlay.resize(width, height)
        self.input = InputState(self.cfg, width, height)

    def frame(self, p: QPainter) -> None:
        now = time.monotonic()
        dt = min(max(now - self._last_t, 0.0), 0.1)
        self._last_t = now
        if dt > 0:
            self._fps = self._fps * 0.9 + (1.0 / dt) * 0.1

        raw_hands = []
        if self.tracker is not None:
            hands, cam_fps, avail, err = self.tracker.latest()
            if avail:
                raw_hands = hands
            elif self.cfg["mouse_fallback"]:
                raw_hands = self._synthetic_hands()
        elif self.cfg["mouse_fallback"]:
            raw_hands = self._synthetic_hands()

        self.input.update(raw_hands, dt)
        self.manager.update(dt, self.input.hands, self.input.events)

        world_changed = self.manager.index != self._last_index
        self._last_index = self.manager.index
        self.overlay.update(dt, world_changed)

        r = self.renderer
        if r is None:
            return
        r.set_camera(*self.manager.camera())
        r.begin_frame()
        self.manager.render_background(r)
        self.manager.render(r)
        self.manager.render_fx(r)
        layer = r.end_frame()
        if layer is not None:
            p.drawImage(0, 0, layer)

        state = {
            "info": self.manager.ui_info(),
            "idle_fraction": self.input.idle_fraction,
            "fps": self._fps,
            "hands": len(self.input.hands),
            "debug": self.cfg["debug"]["show_fps"] or self.cfg["debug"]["show_hands"],
            "backend": "Raster" if layer is not None else "OpenGL",
        }
        self.overlay.paint(p, state)

    def _synthetic_hands(self):
        mx, my = self._mouse.x(), self._mouse.y()
        hand = SyntheticHand.build(
            mx / self.env.w, my / self.env.h,
            pinch=self._mouse_pinch,
        )
        return [hand]

    # ------------------------------------------------------------- input hooks
    def mouse_move(self, x: int, y: int) -> None:
        self._mouse = QPoint(x, y)

    def mouse_press(self, x: int, y: int, button) -> None:
        self._mouse = QPoint(x, y)
        if button == Qt.MouseButton.LeftButton:
            self._mouse_pinch = True
        elif button == Qt.MouseButton.RightButton:
            self._rmb_pressed = True
            self._mouse_open = True

    def mouse_release(self, button) -> None:
        if button == Qt.MouseButton.LeftButton:
            self._mouse_pinch = False
        elif button == Qt.MouseButton.RightButton:
            self._rmb_pressed = False
            if self._mouse_open:
                x, y = self._mouse.x(), self._mouse.y()
                self.input.events.append((EVENT_OPEN, {"hand": 0, "x": x, "y": y, "speed": 900.0}))
                self.input.events.append((EVENT_OPEN_FAST, {"hand": 0, "x": x, "y": y, "speed": 900.0}))
                self._mouse_open = False

    def ui_click(self, x: int, y: int) -> None:
        action = self.overlay.hit_test(x, y)
        if action == "next":
            self.manager.next()
        elif action == "reset":
            self.manager.reset_current()

    def key(self, key: int) -> bool:
        if key in (Qt.Key.Key_Escape, Qt.Key.Key_Q):
            QApplication.instance().quit()
            return True
        if key in (Qt.Key.Key_Right, Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.manager.next()
            return True
        if key == Qt.Key.Key_Left:
            self.manager.prev()
            return True
        if key == Qt.Key.Key_R:
            self.manager.reset_current()
            return True
        if key == Qt.Key.Key_F:
            self.cfg["debug"]["show_fps"] = not self.cfg["debug"]["show_fps"]
            return True
        for i in range(1, 6):
            if key == getattr(Qt.Key, f"Key_{i}"):
                self.manager.goto(i - 1)
                return True
        return False


class RasterViewport(QWidget):
    def __init__(self, cfg, sounds, logic: _Logic):
        super().__init__()
        self.logic = logic
        self.logic.renderer = PainterBackend(self.width(), self.height())
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        self.logic.frame(p)
        p.end()

    def resizeEvent(self, event) -> None:
        self.logic.resize(self.width(), self.height())
        self.logic.renderer = PainterBackend(self.width(), self.height())
        super().resizeEvent(event)

    def mouseMoveEvent(self, event) -> None:
        self.logic.mouse_move(event.position().x(), event.position().y())

    def mousePressEvent(self, event) -> None:
        self.logic.mouse_press(event.position().x(), event.position().y(), event.button())
        self.logic.ui_click(event.position().x(), event.position().y())

    def mouseReleaseEvent(self, event) -> None:
        self.logic.mouse_release(event.button())

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self.logic.key(event.key()):
            super().keyPressEvent(event)


class GLViewport(QOpenGLWidget):
    def __init__(self, cfg, sounds, logic: _Logic):
        super().__init__()
        self.logic = logic
        self._gl_ok = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

    def initializeGL(self) -> None:
        try:
            import moderngl
            ctx = moderngl.create_context(require=330)
            from ..rendering.gl_backend import GLBackend
            self.logic.renderer = GLBackend(self.width(), self.height(), ctx)
            self._gl_ok = True
        except Exception as exc:  # pragma: no cover - driver dependent
            print(f"[aether] OpenGL backend unavailable ({exc}); using raster.")
            self._gl_ok = False
            self.logic.renderer = PainterBackend(self.width(), self.height())

    def paintGL(self) -> None:
        if self.logic.renderer is None:
            self.logic.renderer = PainterBackend(self.width(), self.height())
        p = QPainter(self)
        self.logic.frame(p)
        p.end()

    def resizeGL(self, width: int, height: int) -> None:
        self.logic.resize(width, height)
        if self._gl_ok:
            self.logic.renderer.w = width
            self.logic.renderer.h = height

    def mouseMoveEvent(self, event) -> None:
        self.logic.mouse_move(event.position().x(), event.position().y())

    def mousePressEvent(self, event) -> None:
        self.logic.mouse_press(event.position().x(), event.position().y(), event.button())
        self.logic.ui_click(event.position().x(), event.position().y())

    def mouseReleaseEvent(self, event) -> None:
        self.logic.mouse_release(event.button())

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self.logic.key(event.key()):
            super().keyPressEvent(event)


class AetherApp(QWidget):
    def __init__(self, cfg, sounds):
        super().__init__()
        self.cfg = cfg
        win = cfg["window"]
        self.setWindowTitle(win["title"])
        self.resize(int(win["width"]), int(win["height"]))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.logic = _Logic(cfg, sounds, int(win["width"]), int(win["height"]))
        backend = cfg["render"]["backend"]
        use_gl = backend == "gl" or (backend == "auto" and self._probe_gl())
        self.viewport = GLViewport(cfg, sounds, self.logic) if use_gl else RasterViewport(cfg, sounds, self.logic)
        self._gl_mode = use_gl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.viewport)

        self.tracker = HandTracker(cfg)
        self.logic.tracker = self.tracker
        self.tracker.start()

        target = int(cfg["render"]["target_fps"])
        self._budget = 1000.0 / max(target, 1)
        self._last_frame_ms = 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(int(self._budget))
        self.timer.timeout.connect(self._tick)
        self.timer.start()

        if win["fullscreen"]:
            self.showFullScreen()
        else:
            self.show()

        self._start_ms = time.monotonic()

    @staticmethod
    def _probe_gl() -> bool:
        try:
            import moderngl
            with moderngl.create_standalone_context(require=330):
                return True
        except Exception:
            return False

    def _tick(self) -> None:
        self.viewport.update()
        t0 = time.monotonic()
        dt = t0 - self._start_ms
        self._start_ms = t0
        self._last_frame_ms = dt * 1000.0
        if self._last_frame_ms > self._budget * 2.2 and self.timer.interval() < 48:
            self.timer.setInterval(min(48, int(self._last_frame_ms)))

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_F11:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.showFullScreen()
            return
        if not self.logic.key(event.key()):
            super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        try:
            self.timer.stop()
            self.tracker.shutdown()
        except Exception:
            pass
        event.accept()
