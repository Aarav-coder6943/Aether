"""The glassmorphism HUD: title block, world badge, buttons, idle screen,
transition overlays and debug readout.  Always painted with QPainter on
top of the world layer.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
)

from ..utils.mathx import ease_out_cubic


class Overlay:
    def __init__(self, cfg, width: int, height: int):
        self.w = width
        self.h = height
        self.cfg = cfg
        self.title_pop = 1.0
        self._t = 0.0
        self._build_fonts()
        self.next_rect, self.reset_rect = QRectF(), QRectF()
        self._layout()

    def _build_fonts(self) -> None:
        f = QFont("Segoe UI")
        self.font_title = QFont(f)
        self.font_title.setPointSize(40)
        self.font_title.setWeight(QFont.Weight.Bold)
        self.font_title.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 14)
        self.font_subtitle = QFont(f)
        self.font_subtitle.setPointSize(11)
        self.font_subtitle.setWeight(QFont.Weight.DemiBold)
        self.font_subtitle.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 6)
        self.font_badge = QFont(f)
        self.font_badge.setPointSize(12)
        self.font_badge.setWeight(QFont.Weight.DemiBold)
        self.font_badge.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 5)
        self.font_button = QFont(f)
        self.font_button.setPointSize(16)
        self.font_button.setWeight(QFont.Weight.Bold)
        self.font_button.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3)
        self.font_small = QFont(f)
        self.font_small.setPointSize(9)
        self.font_big = QFont(f)
        self.font_big.setPointSize(62)
        self.font_big.setWeight(QFont.Weight.Bold)
        self.font_big.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 10)
        self.font_big_small = QFont(f)
        self.font_big_small.setPointSize(14)
        self.font_big_small.setWeight(QFont.Weight.DemiBold)
        self.font_big_small.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 8)
        self.font_idle = QFont(f)
        self.font_idle.setPointSize(24)
        self.font_idle.setWeight(QFont.Weight.Bold)
        self.font_idle.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 10)
        self.font_idle_sub = QFont(f)
        self.font_idle_sub.setPointSize(11)
        self.font_idle_sub.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 4)
        self.font_debug = QFont("Consolas")
        self.font_debug.setPointSize(10)

    def _layout(self) -> None:
        s = min(self.w / 1280.0, self.h / 720.0)
        bw, bh = 300 * s, 78 * s
        self.next_rect = QRectF(self.w - bw - 36 * s, self.h - bh - 30 * s, bw, bh)
        rw, rh = 150 * s, 56 * s
        self.reset_rect = QRectF(30 * s, self.h - rh - 34 * s, rw, rh)

    # ------------------------------------------------------------------ API
    def resize(self, width: int, height: int) -> None:
        self.w = width
        self.h = height
        self._layout()

    def update(self, dt: float, world_changed: bool = False) -> None:
        self._t += dt
        if world_changed:
            self.title_pop = 1.0
        self.title_pop = max(0.0, self.title_pop - dt * 1.6)

    def hit_test(self, x: float, y: float):
        if self.next_rect.contains(x, y):
            return "next"
        if self.reset_rect.contains(x, y):
            return "reset"
        return None

    # ------------------------------------------------------------------ draw
    def paint(self, p: QPainter, state: dict) -> None:
        info = state["info"]
        transition = info.get("transition")

        if transition is not None:
            self._paint_transition(p, transition)
            return

        self._paint_hud(p, info, state)
        self._paint_idle(p, state)

        if state.get("debug"):
            self._paint_debug(p, state)

    # ------------------------------------------------------------------ HUD
    def _paint_hud(self, p: QPainter, info: dict, state: dict) -> None:
        w, h = self.w, self.h
        s = min(w / 1280.0, h / 720.0)
        pop = ease_out_cubic(1.0 - self.title_pop) if self.title_pop > 0 else 1.0
        alpha = 255 * (0.35 + 0.65 * pop)
        scale = 1.0 + (1.0 - pop) * 0.04

        p.save()
        p.translate(w / 2, 0)
        p.scale(scale, scale)
        p.translate(-w / 2, 0)

        # --- glow + title
        glow = QRadialGradient(QPointF(w / 2, 46 * s), 420 * s)
        glow.setColorAt(0.0, QColor(40, 130, 220, int(36 * pop)))
        glow.setColorAt(1.0, QColor(40, 130, 220, 0))
        p.fillRect(QRectF(w / 2 - 420 * s, 0, 840 * s, 120 * s), glow)

        grad = QLinearGradient(w / 2 - 180 * s, 0, w / 2 + 180 * s, 0)
        grad.setColorAt(0.0, QColor(90, 205, 255, alpha))
        grad.setColorAt(0.5, QColor(255, 255, 255, alpha))
        grad.setColorAt(1.0, QColor(70, 160, 255, alpha))
        self._text(p, "AETHER", self.font_title, grad, w / 2, 44 * s, center=True)
        self._text(p, "INTERACTIVE MOTION PLAYGROUND", self.font_subtitle,
                   QColor(150, 200, 235, int(alpha * 0.8)), w / 2, 96 * s, center=True)

        # --- world badge
        label = f"WORLD {info['index'] + 1} / {info['count']}"
        badge = QRectF(w / 2 - 260 * s, 128 * s, 520 * s, 44 * s)
        pulse = 0.5 + 0.5 * math.sin(self._t * 1.8)
        self._glass(p, badge, 22 * s, fill=(0.07, 0.15, 0.27, 0.40),
                    border=(0.45, 0.80, 1.0, 0.16 + 0.10 * pulse), glow=0.0)
        dot = QColor(90, 200, 255, int(255 * (0.6 + 0.4 * pulse)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dot)
        p.drawEllipse(QPointF(badge.center().x() - 178 * s, badge.center().y()), 4 * s, 4 * s)
        self._text(p, label, self.font_badge, QColor(170, 210, 240, alpha),
                   badge.center().x() - 40 * s, badge.center().y(), center=True)
        self._text(p, info["name"], self.font_badge,
                   QColor(110, 220, 255, alpha), badge.center().x() + 108 * s,
                   badge.center().y(), center=True)

        # --- NEXT WORLD button
        nx, ny = self.next_rect.x(), self.next_rect.y()
        nw, nh = self.next_rect.width(), self.next_rect.height()
        hover = 0.0
        self._glass(p, QRectF(nx - 6, ny - 6, nw + 12, nh + 12), 40 * s,
                    fill=(0.08, 0.18, 0.32, 0.28), border=(0.5, 0.85, 1.0, 0.10),
                    glow=0.10 * pulse)
        self._glass(p, self.next_rect, 36 * s,
                    fill=(0.09, 0.20, 0.36, 0.62),
                    border=(0.55, 0.90, 1.0, 0.35 + 0.2 * pulse))
        arrow_grad = QLinearGradient(nx, ny, nx + nw, ny)
        arrow_grad.setColorAt(0.0, QColor(150, 225, 255))
        arrow_grad.setColorAt(1.0, QColor(90, 180, 255))
        self._text(p, "NEXT WORLD", self.font_button, arrow_grad,
                   self.next_rect.center().x() - 34 * s, self.next_rect.center().y(),
                   center=True)
        self._text(p, "→", self.font_button, QColor(255, 255, 255, 230),
                   self.next_rect.center().x() + 108 * s, self.next_rect.center().y(),
                   center=True)

        # --- progress dots
        dot_r = 4 * s
        total = 5
        spacing = 22 * s
        start_x = self.next_rect.center().x() - (total - 1) * spacing / 2.0
        for i in range(total):
            cx = start_x + i * spacing
            cy = self.next_rect.y() - 26 * s
            on = i == info["index"]
            c = QColor(110, 220, 255, 230) if on else QColor(120, 170, 210, 90)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            r = dot_r * (1.6 if on else 1.0)
            p.drawEllipse(QPointF(cx, cy), r, r)

        # --- RESET button
        self._glass(p, self.reset_rect, 28 * s,
                    fill=(0.07, 0.15, 0.26, 0.45),
                    border=(0.45, 0.75, 1.0, 0.18))
        self._text(p, "⟳ RESET", self.font_button, QColor(160, 205, 235, 200),
                   self.reset_rect.center().x(), self.reset_rect.center().y(), center=True)

        p.restore()

    # ------------------------------------------------------------- transition
    def _paint_transition(self, p: QPainter, transition: dict) -> None:
        w, h = self.w, self.h
        cover = transition["cover_alpha"]
        if cover > 0.001:
            grad = QLinearGradient(0, 0, 0, h)
            grad.setColorAt(0.0, QColor(205, 235, 255, int(255 * cover)))
            grad.setColorAt(1.0, QColor(140, 185, 255, int(255 * cover)))
            p.fillRect(QRectF(0, 0, w, h), grad)
            glow = QRadialGradient(QPointF(w / 2, h / 2), min(w, h) * 0.7)
            glow.setColorAt(0.0, QColor(255, 255, 255, int(120 * cover)))
            glow.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.fillRect(QRectF(0, 0, w, h), glow)

        tp = transition["title_progress"]
        if tp > 0.001:
            s = min(w / 1280.0, h / 720.0)
            ease = ease_out_cubic(tp)
            scale = 0.72 + (1.0 - ease) * 0.28 + ease * 0.02
            alpha = int(255 * min(1.0, tp * 1.6))
            p.save()
            p.translate(w / 2, h / 2)
            p.scale(scale, scale)
            self._text(p, f"WORLD {transition['to_index'] + 1} / 5", self.font_big_small,
                       QColor(60, 120, 220, alpha), 0, -70 * s, center=True)
            name = transition["to_name"]
            glow_col = QColor(120, 210, 255, int(alpha * 0.35))
            for dx, dy in ((-3, 3), (3, 3), (0, 5)):
                self._text(p, name, self.font_big, glow_col, dx, dy, center=True)
            self._text(p, name, self.font_big, QColor(250, 252, 255, alpha), 0, 0,
                       center=True)
            p.restore()

    # ----------------------------------------------------------------- idle
    def _paint_idle(self, p: QPainter, state: dict) -> None:
        frac = state.get("idle_fraction", 0.0)
        if frac <= 0.01:
            return
        a = min(1.0, frac * 1.6)
        w, h = self.w, self.h
        p.fillRect(QRectF(0, 0, w, h), QColor(2, 6, 14, int(120 * a)))

        s = min(w / 1280.0, h / 720.0)
        t = self._t
        cx, cy = w / 2, h * 0.42

        ring = QRadialGradient(QPointF(cx, cy), 190 * s)
        ring.setColorAt(0.0, QColor(70, 170, 255, int(50 * a)))
        ring.setColorAt(1.0, QColor(70, 170, 255, 0))
        p.fillRect(QRectF(cx - 190 * s, cy - 190 * s, 380 * s, 380 * s), ring)

        for i in range(10):
            ph = (i * 1.618 + t * 0.4) % 1.0
            ang = i * 2.399963
            px = cx + math.cos(ang) * (150 + 60 * ph) * s
            py = cy + math.sin(ang) * (60 + 40 * ph) * s
            c = QColor(110, 200, 255, int(90 * a * (1.0 - ph)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(QPointF(px, py), 2.4 * s, 2.4 * s)

        self._draw_hand_icon(p, cx, cy, t, a, 1.0)
        pulse = 0.5 + 0.5 * math.sin(t * 1.6)
        p.setPen(QPen(QColor(110, 200, 255, int(90 * a * (0.4 + 0.6 * pulse))), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), (110 + 8 * pulse) * s, (110 + 8 * pulse) * s)

        self._text(p, "WAVE TO BEGIN", self.font_idle,
                   QColor(150, 225, 255, int(255 * a)), cx, cy + 190 * s, center=True)
        self._text(p, "Raise your hand to enter", self.font_idle_sub,
                   QColor(130, 180, 220, int(180 * a)), cx, cy + 226 * s, center=True)

    def _draw_hand_icon(self, p: QPainter, cx: float, cy: float, t: float,
                        a: float, scale: float) -> None:
        s = min(self.w / 1280.0, self.h / 720.0) * scale
        p.save()
        p.translate(cx, cy)
        p.rotate(math.sin(t * 2.3) * 0.30)
        col = QColor(140, 210, 255, int(235 * a))
        pen = QPen(col, 2.4 * s)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(QColor(140, 210, 255, int(60 * a)))
        # fingers
        for fx, fh in ((-26, 52), (-11, 60), (4, 58), (19, 46)):
            p.drawRoundedRect(QRectF(fx * s, -66 * s, 13 * s, fh * s), 6.5 * s, 6.5 * s)
        # thumb
        p.save()
        p.translate(-34 * s, -12 * s)
        p.rotate(-28)
        p.drawRoundedRect(QRectF(0, 0, 34 * s, 13 * s), 6.5 * s, 6.5 * s)
        p.restore()
        # palm
        p.drawRoundedRect(QRectF(-34 * s, -22 * s, 68 * s, 78 * s), 24 * s, 24 * s)
        p.restore()

    # ---------------------------------------------------------------- debug
    def _paint_debug(self, p: QPainter, state: dict) -> None:
        fps = state.get("fps", 0.0)
        hands = state.get("hands", 0)
        backend = state.get("backend", "?")
        lines = [
            f"fps   {fps:5.1f}",
            f"hands {hands}",
            f"mode  {backend}",
        ]
        y = 18
        for line in lines:
            p.setPen(QColor(140, 200, 235, 190))
            p.setFont(self.font_debug)
            p.drawText(12, y, line)
            y += 16

    # --------------------------------------------------------------- helpers
    def _text(self, p: QPainter, text: str, font: QFont, color, x: float, y: float,
              center: bool = False):
        p.setFont(font)
        if isinstance(color, QColor):
            p.setPen(color)
        else:
            p.setPen(QPen(color, 1))
        if center:
            fm = QFontMetricsF(font)
            rect = fm.boundingRect(text)
            p.drawText(QPointF(x - rect.width() / 2.0, y - (rect.top() + rect.height() / 2.0)), text)
        else:
            p.drawText(QPointF(x, y), text)

    def _glass(self, p: QPainter, rect: QRectF, radius: float, fill=(0.08, 0.16, 0.28, 0.45),
               border=(0.4, 0.75, 1.0, 0.28), glow: float = 0.0):
        if glow > 0:
            g = QRadialGradient(rect.center(), rect.width() * 0.6)
            g.setColorAt(0.0, QColor(60, 170, 255, int(255 * glow)))
            g.setColorAt(1.0, QColor(60, 170, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(rect.center(), rect.width() * 0.6, rect.height() * 0.6)
        p.setPen(QPen(QColor(int(border[0] * 255), int(border[1] * 255),
                             int(border[2] * 255), int(border[3] * 255)), 1.2))
        p.setBrush(QColor(int(fill[0] * 255), int(fill[1] * 255),
                          int(fill[2] * 255), int(fill[3] * 255)))
        p.drawRoundedRect(rect, radius, radius)
