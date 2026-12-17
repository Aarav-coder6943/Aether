"""MediaPipe hand tracking, isolated in its own thread.

The tracker continuously grabs webcam frames, runs MediaPipe Hands and
publishes a "latest wins" snapshot.  Rendering never blocks on the
camera: if a frame is slow, the previous result is simply reused.
"""

from __future__ import annotations

import time

import cv2
from PySide6.QtCore import QMutex, QThread


class HandTracker(QThread):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        cam = cfg["camera"]
        self.camera_id = int(cam["id"])
        self.cam_w = int(cam["width"])
        self.cam_h = int(cam["height"])
        self.max_hands = int(cam["max_hands"])
        self.reopen_delay = float(cam.get("reopen_delay_s", 2.0))
        self._mutex = QMutex()
        self._state = {
            "hands": [],
            "fps": 0.0,
            "available": False,
            "error": "",
        }
        self._stop_flag = False

    def run(self) -> None:
        mp = self._import_mediapipe()
        if mp is None:
            self._set_error("mediapipe not available")
            return
        hands = mp.solutions.hands.Hands(
            static_image_mode=False,
            max_num_hands=self.max_hands,
            model_complexity=1,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        cap = cv2.VideoCapture(self.camera_id)
        if self.cam_w:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.cam_w)
        if self.cam_h:
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.cam_h)
        if not cap.isOpened():
            self._set_error(f"cannot open camera {self.camera_id}")
            return

        fail_streak = 0
        frame_count = 0
        fps_ema = 30.0
        t_last = time.perf_counter()
        while not self._stop_flag:
            ok, frame = cap.read()
            if not ok:
                fail_streak += 1
                if fail_streak > 8:
                    self._set_available(False)
                    cap.release()
                    time.sleep(self.reopen_delay)
                    cap = cv2.VideoCapture(self.camera_id)
                    fail_streak = 0
                else:
                    time.sleep(0.05)
                continue
            fail_streak = 0
            try:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = hands.process(rgb)
            except Exception:
                time.sleep(0.05)
                continue

            out = []
            if results.multi_hand_landmarks:
                labels = results.multi_handedness or []
                for i, lm in enumerate(results.multi_hand_landmarks):
                    side = "?"
                    if i < len(labels) and labels[i].classification:
                        side = labels[i].classification[0].label
                    pts = [(p.x, p.y) for p in lm.landmark]
                    out.append({"pts": pts, "side": side})

            frame_count += 1
            now = time.perf_counter()
            if now - t_last >= 1.0:
                fps = frame_count / (now - t_last)
                fps_ema = fps_ema * 0.7 + fps * 0.3
                frame_count = 0
                t_last = now
            self._publish(out, fps_ema)

        try:
            cap.release()
            hands.close()
        except Exception:
            pass

    # ------------------------------------------------------------------ util
    @staticmethod
    def _import_mediapipe():
        try:
            import mediapipe as mp
            return mp
        except Exception as exc:  # pragma: no cover
            print(f"[aether] mediapipe import failed: {exc}")
            return None

    def _publish(self, hands, fps: float) -> None:
        self._mutex.lock()
        self._state["hands"] = hands
        self._state["fps"] = fps
        self._state["available"] = True
        self._state["error"] = ""
        self._mutex.unlock()

    def _set_error(self, msg: str) -> None:
        self._mutex.lock()
        self._state["available"] = False
        self._state["error"] = msg
        self._mutex.unlock()

    def _set_available(self, flag: bool) -> None:
        self._mutex.lock()
        self._state["available"] = flag
        self._mutex.unlock()

    def latest(self):
        self._mutex.lock()
        state = (
            list(self._state["hands"]),
            float(self._state["fps"]),
            bool(self._state["available"]),
            str(self._state["error"]),
        )
        self._mutex.unlock()
        return state

    def shutdown(self) -> None:
        self._stop_flag = True
        self.wait(4000)
