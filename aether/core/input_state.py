"""Input state: maps raw MediaPipe landmarks to the screen, smooths them,
and derives gestures (pinch, open hand, swipe) plus a shared event queue.
"""

from __future__ import annotations

import math
import time

from ..utils.filters import OneEuroFilter, VelocityTracker

EVENT_SWIPE_RIGHT = "swipe_right"
EVENT_PINCH_ON = "pinch_on"
EVENT_PINCH_OFF = "pinch_off"
EVENT_OPEN = "open"
EVENT_OPEN_FAST = "open_fast"
EVENT_HAND_ON = "hand_on"
EVENT_HAND_OFF = "hand_off"

FINGER_INDEX = 8
FINGER_TIPS = [8, 12, 16, 20]
FINGER_PIPS = [6, 10, 14, 18]


class HandState:
    """A smoothed, screen-space hand."""

    __slots__ = (
        "id", "side", "pts", "palm", "wrist", "index_tip", "thumb_tip",
        "finger_tips", "finger_pips", "extended", "extended_count",
        "open", "pinch", "pinch_dist", "speed", "vx", "vy", "seen_for",
    )

    def __init__(self):
        self.id = 0
        self.side = "?"
        self.pts = [(0.0, 0.0)] * 21
        self.palm = (0.0, 0.0)
        self.wrist = (0.0, 0.0)
        self.index_tip = (0.0, 0.0)
        self.thumb_tip = (0.0, 0.0)
        self.finger_tips = [(0.0, 0.0)] * 4
        self.finger_pips = [(0.0, 0.0)] * 4
        self.extended = [False] * 4
        self.extended_count = 0
        self.open = False
        self.pinch = False
        self.pinch_dist = 0.0
        self.speed = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.seen_for = 0.0


class SyntheticHand:
    """Builds a plausible 21-point hand from a mouse cursor (dev fallback)."""

    @staticmethod
    def build(px: float, py: float, pinch: bool = False) -> dict:
        s = 1.0
        pts = [
            (px, py + 0.09 * s),                      # 0 wrist
            (px - 0.045 * s, py + 0.02 * s),
            (px - 0.060 * s, py - 0.005 * s),
            (px - 0.070 * s, py - 0.030 * s),
            (px - 0.075 * s, py - 0.050 * s),         # 4 thumb tip
            (px - 0.020 * s, py + 0.005 * s),         # 5 mcp index
            (px - 0.028 * s, py - 0.035 * s),
            (px - 0.026 * s, py - 0.055 * s),
            (px - 0.024 * s, py - 0.075 * s),         # 8 index tip
            (px, py + 0.005 * s),                     # 9 mcp middle
            (px, py - 0.040 * s),
            (px, py - 0.060 * s),
            (px, py - 0.080 * s),                     # 12 middle tip
            (px + 0.020 * s, py + 0.005 * s),         # 13 mcp ring
            (px + 0.028 * s, py - 0.035 * s),
            (px + 0.026 * s, py - 0.055 * s),
            (px + 0.024 * s, py - 0.075 * s),         # 16 ring tip
            (px + 0.038 * s, py + 0.010 * s),         # 17 mcp pinky
            (px + 0.044 * s, py - 0.020 * s),
            (px + 0.043 * s, py - 0.040 * s),
            (px + 0.041 * s, py - 0.060 * s),         # 20 pinky tip
        ]
        if pinch:
            pts[4] = (px - 0.012 * s, py - 0.020 * s)
            pts[8] = (px - 0.012 * s, py - 0.034 * s)
        return {"pts": pts, "side": "mouse"}


class InputState:
    def __init__(self, cfg, width: int, height: int):
        self.cfg = cfg
        self.w = width
        self.h = height
        cam = cfg["camera"]
        self.cam_w = max(1, int(cam["width"]))
        self.cam_h = max(1, int(cam["height"]))
        g = cfg["gesture"]
        self.swipe_dist = float(g["swipe_distance_frac"]) * width
        self.swipe_speed = float(g["swipe_min_speed"])
        self.pinch_px = float(g["pinch_px"])
        self.open_speed = float(g["open_speed"])
        self.idle_seconds = float(g["idle_seconds"])
        self.cooldown = float(g["cooldown_s"])

        scale = min(width / self.cam_w, height / self.cam_h)
        self._ox = (width - self.cam_w * scale) / 2.0
        self._oy = (height - self.cam_h * scale) / 2.0
        self._scale = scale

        self.hands: list[HandState] = []
        self.events: list[tuple[str, dict]] = []
        self.hand_present = False
        self.idle_time = 0.0
        self.idle_fraction = 0.0

        self._filters: dict[int, list] = {}
        self._vel: dict[int, VelocityTracker] = {}
        self._prev_pos: dict[int, tuple[float, float]] = {}
        self._pinch_state: dict[int, bool] = {}
        self._open_state: dict[int, bool] = {}
        self._swipe_accum: dict[int, float] = {}
        self._swipe_cooldown = 0.0
        self._seen_since: dict[int, float] = {}
        self._used_ids: set[int] = set()
        self._prev_abs: dict[int, tuple[float, float]] = {}
        self._t = 0.0

    # ------------------------------------------------------------------ API
    def reset(self) -> None:
        self.hands = []
        self.events = []
        self._filters.clear()
        self._vel.clear()
        self._prev_pos.clear()
        self._pinch_state.clear()
        self._open_state.clear()
        self._swipe_accum.clear()
        self._seen_since.clear()

    def update(self, raw_hands, dt: float) -> None:
        self._t += dt
        self.events = []
        self.hands = []
        self._swipe_cooldown = max(0.0, self._swipe_cooldown - dt)
        self._used_ids = set()

        for raw in raw_hands:
            pts = raw["pts"]
            hand_id = self._assign_id(pts)
            seen_since = self._seen_since.setdefault(hand_id, self._t)
            hs = self._build_hand(hand_id, raw.get("side", "?"), pts, dt)
            if hs is None:
                continue
            hs.seen_for = self._t - seen_since
            self._update_gestures(hs)
            self.hands.append(hs)

        was_present = self.hand_present
        self.hand_present = len(self.hands) > 0
        if self.hand_present:
            self.idle_time = 0.0
        else:
            self.idle_time += dt
        self.idle_fraction = min(1.0, self.idle_time / self.idle_seconds)

        if self.hand_present and not was_present:
            self.events.append((EVENT_HAND_ON, {"hands": len(self.hands)}))
        elif was_present and not self.hand_present:
            self.events.append((EVENT_HAND_OFF, {}))

        self.hands.sort(key=lambda h: h.id)

    def _assign_id(self, pts) -> int:
        palm = self._map(pts[9][0], pts[9][1])
        best, best_d = None, 1e18
        for hid, prev in self._prev_pos.items():
            d = math.hypot(palm[0] - prev[0], palm[1] - prev[1])
            if d < best_d:
                best, best_d = hid, d
        if best is not None and best_d < 260.0 and best not in self._used_ids:
            self._used_ids.add(best)
            return best
        for hid in (0, 1):
            if hid not in self._used_ids:
                self._used_ids.add(hid)
                return hid
        return 0

    def _map(self, nx: float, ny: float):
        x = (1.0 - nx) * self.cam_w * self._scale + self._ox
        y = ny * self.cam_h * self._scale + self._oy
        return x, y

    def _build_hand(self, hand_id: int, side: str, pts, dt: float) -> HandState | None:
        filt = self._filters.get(hand_id)
        if filt is None:
            filt = [[OneEuroFilter(1.2, 0.05), OneEuroFilter(1.2, 0.05)] for _ in range(21)]
            self._filters[hand_id] = filt
        mapped = []
        for i in range(21):
            x, y = self._map(pts[i][0], pts[i][1])
            x = filt[i][0](x, self._t)
            y = filt[i][1](y, self._t)
            mapped.append((x, y))
        self._prev_pos[hand_id] = self._map(pts[9][0], pts[9][1])

        vel = self._vel.setdefault(hand_id, VelocityTracker(0.2))
        prev = self._prev_abs.get(hand_id, mapped[8])
        vel.update(mapped[8][0], mapped[8][1], prev[0], prev[1], dt)
        self._prev_abs[hand_id] = mapped[8]

        hs = HandState()
        hs.id = hand_id
        hs.side = side
        hs.pts = mapped
        hs.wrist = mapped[0]
        hs.palm = ((mapped[0][0] + mapped[9][0]) * 0.5, (mapped[0][1] + mapped[9][1]) * 0.5)
        hs.index_tip = mapped[8]
        hs.thumb_tip = mapped[4]
        hs.finger_tips = [mapped[i] for i in FINGER_TIPS]
        hs.finger_pips = [mapped[i] for i in FINGER_PIPS]
        hs.extended = [
            tip[1] < pip[1] - 16.0 for tip, pip in zip(hs.finger_tips, hs.finger_pips)
        ]
        hs.extended_count = sum(hs.extended)
        hs.open = hs.extended_count >= 4
        hs.pinch_dist = math.hypot(hs.thumb_tip[0] - hs.index_tip[0],
                                   hs.thumb_tip[1] - hs.index_tip[1])
        hs.pinch = hs.pinch_dist < self.pinch_px
        hs.speed = vel.speed
        hs.vx = vel.vx
        hs.vy = vel.vy
        return hs

    def _update_gestures(self, hs: HandState) -> None:
        hid = hs.id
        was_pinch = self._pinch_state.get(hid, False)
        was_open = self._open_state.get(hid, False)
        self._pinch_state[hid] = hs.pinch
        self._open_state[hid] = hs.open
        pos = hs.index_tip
        ev = {"hand": hid, "x": pos[0], "y": pos[1], "speed": hs.speed}

        if hs.pinch and not was_pinch:
            self.events.append((EVENT_PINCH_ON, dict(ev)))
        elif not hs.pinch and was_pinch:
            self.events.append((EVENT_PINCH_OFF, dict(ev)))

        if hs.open and not was_open:
            self.events.append((EVENT_OPEN, dict(ev)))
            if hs.speed > self.open_speed:
                self.events.append((EVENT_OPEN_FAST, dict(ev)))

        if hs.open:
            self._swipe_accum[hid] = self._swipe_accum.get(hid, 0.0)
            if hs.vx > self.swipe_speed * 0.5:
                self._swipe_accum[hid] += hs.vx * 0.016
        else:
            self._swipe_accum[hid] = max(0.0, self._swipe_accum.get(hid, 0.0) - 30.0)

        if (self._swipe_accum.get(hid, 0.0) > self.swipe_dist
                and self._swipe_cooldown <= 0.0):
            self.events.append((EVENT_SWIPE_RIGHT, dict(ev)))
            self._swipe_accum[hid] = 0.0
            self._swipe_cooldown = self.cooldown
