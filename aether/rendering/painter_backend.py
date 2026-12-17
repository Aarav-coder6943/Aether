"""Raster (QPainter) renderer backend — the always-available fallback.

Draws into a full-resolution ARGB layer.  Additive blending
(``CompositionMode_Plus``) produces a genuine glow effect when soft
sprites overlap.  Composition mode is switched as rarely as possible:
switching modes per primitive is the single most expensive operation in
the raster engine, so draws are batched per mode.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from .renderer import SID_SOLID, build_atlas, make_sprite_pixmaps


def _qcolor(color, alpha: float) -> QColor:
    r, g, b = color
    a = max(0.0, min(1.0, alpha)) * 255.0
    return QColor(int(r * 255), int(g * 255), int(b * 255), int(a))


class PainterBackend:
    """Renderer implementation based on QPainter (CPU rasterization)."""

    def __init__(self, width: int, height: int):
        self.w = width
        self.h = height
        self.cam_scale = 1.0
        self.cam_cx = width / 2
        self.cam_cy = height / 2
        self.layer = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
        self.p = QPainter()
        self.pixmaps: dict[int, QPixmap] = {}
        for sid, arr in make_sprite_pixmaps(build_atlas()).items():
            img = QImage(arr.tobytes(), arr.shape[1], arr.shape[0], arr.shape[1] * 4,
                         QImage.Format.Format_RGBA8888)
            self.pixmaps[sid] = QPixmap.fromImage(img).copy()
        self.solid_pixmap = self.pixmaps[SID_SOLID]
        self._active = False
        self._mode = None

    # ------------------------------------------------------------------ API
    def set_camera(self, scale: float = 1.0, cx: float | None = None, cy: float | None = None) -> None:
        self.cam_scale = scale
        self.cam_cx = self.w / 2 if cx is None else cx
        self.cam_cy = self.h / 2 if cy is None else cy

    def begin_frame(self) -> None:
        self.p.begin(self.layer)
        self.p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        self.p.fillRect(self.layer.rect(), Qt.GlobalColor.transparent)
        self.p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        self.p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self.p.save()
        self.p.translate(self.cam_cx, self.cam_cy)
        self.p.scale(self.cam_scale, self.cam_scale)
        self.p.translate(-self.cam_cx, -self.cam_cy)
        self._mode = QPainter.CompositionMode.CompositionMode_SourceOver
        self._active = True

    def end_frame(self):
        if self._active:
            self.p.restore()
            self.p.end()
            self._active = False
        return self.layer

    def _set_mode(self, additive: bool) -> None:
        mode = (QPainter.CompositionMode.CompositionMode_Plus if additive
                else QPainter.CompositionMode.CompositionMode_SourceOver)
        if mode is not self._mode:
            self.p.setCompositionMode(mode)
            self._mode = mode

    def draw_sprite(self, sid, x, y, size, color=(1.0, 1.0, 1.0), alpha=1.0, rotation=0.0, additive=True):
        if not self._active:
            return
        self._set_mode(additive)
        self.p.save()
        self.p.translate(x, y)
        if rotation:
            self.p.rotate(rotation * 57.29578)
        self.p.scale(size / 128.0, size / 128.0)
        self.p.setOpacity(max(0.0, min(1.0, alpha)))
        self.p.drawPixmap(QPointF(-0.5, -0.5), self.pixmaps[sid])
        self.p.restore()

    def _stroke(self, path: QPainterPath, width: float, color, alpha: float) -> None:
        pen = QPen(_qcolor(color, alpha), max(width, 1.0))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        self.p.setPen(pen)
        self.p.strokePath(path, pen)

    def polyline(self, pts, width, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, glow=1.0):
        if not self._active or len(pts) < 2:
            return
        self._set_mode(additive)
        path = QPainterPath()
        path.moveTo(pts[0][0], pts[0][1])
        for x, y in pts[1:]:
            path.lineTo(x, y)
        if glow > 1.0:
            self._stroke(path, width * glow, color, alpha * 0.30)
        self._stroke(path, width, color, alpha)

    def polylines(self, segments, width, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, glow=1.0):
        if not self._active or not segments:
            return
        self._set_mode(additive)
        path = QPainterPath()
        for pts in segments:
            if len(pts) < 2:
                continue
            path.moveTo(pts[0][0], pts[0][1])
            for x, y in pts[1:]:
                path.lineTo(x, y)
        if glow > 1.0:
            self._stroke(path, width * glow, color, alpha * 0.30)
        self._stroke(path, width, color, alpha)

    def rect(self, x, y, w, h, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, radius=0.0):
        if not self._active:
            return
        self._set_mode(additive)
        self.p.setBrush(_qcolor(color, alpha))
        self.p.setPen(Qt.PenStyle.NoPen)
        if radius > 0:
            self.p.drawRoundedRect(QRectF(x, y, w, h), radius, radius)
        else:
            self.p.drawRect(QRectF(x, y, w, h))

    def circle(self, x, y, radius, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True):
        self.draw_sprite(1, x, y, radius * 2.2, color, alpha, additive=additive)

    def ring(self, x, y, radius, color=(1.0, 1.0, 1.0), alpha=1.0, additive=True, width=None):
        self.draw_sprite(4, x, y, radius * 2.3, color, alpha, additive=additive)

    def image(self, arr, x, y, w, h):
        if not self._active or arr is None:
            return
        img = QImage(arr.tobytes(), arr.shape[1], arr.shape[0], arr.shape[1] * 3,
                     QImage.Format.Format_RGB888)
        img = img.copy()
        self._set_mode(False)
        self.p.drawImage(QRectF(x, y, w, h), img)

    def solid_px(self) -> QPixmap:
        return self.solid_pixmap
