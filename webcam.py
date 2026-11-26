"""Head tracking from any webcam using MediaPipe Face Mesh. Works with any headphones (or none)."""
from __future__ import annotations

import math
import sys
import time

from .base import Sample, Source

# Face Mesh landmark indices
NOSE, CHEEK_A, CHEEK_B, FOREHEAD, CHIN = 1, 234, 454, 10, 152


def head_angles(lm, scale: float = 150.0):
    """Approximate (yaw, pitch, roll) in degrees from face landmarks of a mirrored frame.

    These are proxies, not calibrated angles: the pointer uses velocity mapping, so only
    relative changes matter. Tune `sensitivity` to taste.
    """
    nose, a, b, top, chin = lm[NOSE], lm[CHEEK_A], lm[CHEEK_B], lm[FOREHEAD], lm[CHIN]
    left, right = (a, b) if a.x <= b.x else (b, a)
    width = max(right.x - left.x, 1e-6)
    height = max(chin.y - top.y, 1e-6)
    yaw = ((nose.x - (left.x + right.x) / 2) / width) * scale
    pitch = -((nose.y - (top.y + chin.y) / 2) / height) * scale
    roll = math.degrees(math.atan2(right.y - left.y, right.x - left.x))
    return yaw, pitch, roll


class WebcamSource(Source):
    ALPHA = 0.6  # light smoothing of the raw angles

    def _run(self):
        try:
            import cv2
            import mediapipe as mp
        except ImportError as exc:
            self.error = ("Webcam mode needs: pip install opencv-python mediapipe==0.10.14 "
                          f"({exc})")
            return
        c = self.cfg
        backend = cv2.CAP_DSHOW if sys.platform == "win32" else 0
        cap = cv2.VideoCapture(c.camera_index, backend)
        if not cap.isOpened():
            self.error = f"Could not open camera {c.camera_index}. Try --camera 1."
            return
        mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1, refine_landmarks=False,
            min_detection_confidence=0.5, min_tracking_confidence=0.5)
        smooth = None
        try:
            while not self.stop_event.is_set():
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.01)
                    continue
                frame = cv2.flip(frame, 1)  # mirror: turning right moves the nose right
                res = mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                if res.multi_face_landmarks:
                    lm = res.multi_face_landmarks[0].landmark
                    raw = head_angles(lm, c.webcam_scale)
                    smooth = raw if smooth is None else tuple(
                        self.ALPHA * r + (1 - self.ALPHA) * s for r, s in zip(raw, smooth))
                    self.push(Sample(time.monotonic(), *smooth))
                    if c.preview:
                        h, w = frame.shape[:2]
                        cv2.circle(frame, (int(lm[NOSE].x * w), int(lm[NOSE].y * h)), 5, (0, 255, 0), -1)
                else:
                    smooth = None
                if c.preview:
                    cv2.imshow("HeadCursor preview (Esc closes)", frame)
                    if cv2.waitKey(1) & 0xFF == 27:
                        c.preview = False
                        cv2.destroyAllWindows()
        finally:
            cap.release()
            mesh.close()
            if c.preview:
                cv2.destroyAllWindows()
