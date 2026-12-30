"""
V-Mimic v10.1 — Pointing at the station with a webcam
-----------------------------------------------------
webcam picture -> index fingertip (MediaPipe, on this machine) -> place on the robot's table -> item or tray.

Four corners tie the webcam picture to the "mat": the part of the table that staff point at. The mat has the
proportions of the frame on the printable A3 sheet (390 x 267 mm) and the same orientation as the station's
overhead picture (right = +y, down = +x).
A place counts only after the fingertip has stayed there for HOLD_S. When two items are about equally close,
both are returned, so the caller can ask instead of guessing.

Webcam pictures are used once in memory and are never written to disk.
"""

from __future__ import annotations

import math
import threading
from collections import deque
from dataclasses import dataclass
from typing import Any, Sequence

import cv2
import numpy as np

XY = tuple[float, float]

MAT_X = (-0.12, 0.315)  # metres on the table, top to bottom of the mat
MAT_Y = (-0.318, 0.318)  # metres on the table, left to right of the mat

# Mat corners (top-left, top-right, bottom-right, bottom-left) as fractions of the webcam picture when the
# webcam faces the user, who moves a finger in the air. Left and right are swapped, like in a mirror.
FRONT_CORNERS: tuple[XY, XY, XY, XY] = ((0.85, 0.10), (0.15, 0.10), (0.15, 0.68), (0.85, 0.68))

HOLD_S = 0.35
HOLD_RADIUS_M = 0.028
MAX_GAP_S = 0.6  # a longer pause between fingertip sightings starts a new hold
MAX_OUTLIER_STREAK = 1  # tolerate 1 noisy MediaPipe jitter frame without wiping an active hold

ITEM_REACH_M = 0.045
TRAY_RADIUS_M = 0.070
TRAY_REACH_M = 0.032
CLOSE_CALL_M = 0.012  # two items whose distances differ by less than this are both returned


@dataclass(frozen=True)
class Hold:
    start: float
    end: float
    xy: XY


def mat_to_table(a: float, b: float) -> XY:
    return MAT_X[0] + b * (MAT_X[1] - MAT_X[0]), MAT_Y[0] + a * (MAT_Y[1] - MAT_Y[0])


def table_to_mat(x: float, y: float) -> XY:
    return (y - MAT_Y[0]) / (MAT_Y[1] - MAT_Y[0]), (x - MAT_X[0]) / (MAT_X[1] - MAT_X[0])


def table_to_overhead(x: float, y: float) -> XY:
    """Table place as fractions of the station's overhead picture (`overhead_cam`: 0.86 m high, fovy 48 deg, 4:3)."""
    k = 0.5 / math.tan(math.radians(24.0)) / 0.86
    return 0.5 + k * y * 3 / 4, 0.5 + k * (x - 0.09)


class PointingTracker:
    """Turns fingertip sightings into places on the table and remembers where the finger stayed still."""

    def __init__(self, corners: Sequence[XY] = FRONT_CORNERS) -> None:
        self.holds: deque[Hold] = deque(maxlen=40)
        self.set_corners(corners)

    def set_corners(self, corners: Sequence[XY]) -> None:
        quad = np.asarray(corners, dtype=np.float32)
        if quad.shape != (4, 2) or not cv2.isContourConvex(quad) or cv2.contourArea(quad) < 0.03:
            raise ValueError("Bốn góc phải theo thứ tự 1-2-3-4 quanh tấm lót và không quá sát nhau.")
        self._to_mat = cv2.getPerspectiveTransform(quad, np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=np.float32))
        self.clear()

    def clear(self) -> None:
        self.holds.clear()
        self.xy: XY | None = None
        self._still: list[tuple[float, XY]] = []
        self._outlier_streak: int = 0

    def update(self, t: float, tip: XY | None) -> None:
        """`tip` is the fingertip as fractions of the webcam picture; None when no pointing hand is seen."""
        self.xy = None
        if tip is None:
            return
        a, b = cv2.perspectiveTransform(np.array([[tip]], dtype=np.float32), self._to_mat)[0, 0]
        if not (-0.08 <= a <= 1.08 and -0.08 <= b <= 1.08):
            self._still = []
            self._outlier_streak = 0
            return
        self.xy = mat_to_table(float(a), float(b))

        if self._still:
            centre = np.mean([p for _, p in self._still], axis=0)
            if t - self._still[-1][0] > MAX_GAP_S:
                self._still = []
                self._outlier_streak = 0
            elif math.dist(centre, self.xy) > HOLD_RADIUS_M:
                # Tolerate 1 isolated MediaPipe jitter frame before resetting an active hold
                if len(self._still) >= 2 and self._outlier_streak < MAX_OUTLIER_STREAK:
                    self._outlier_streak += 1
                    return
                self._still = []
                self._outlier_streak = 0
            else:
                self._outlier_streak = 0
        self._still.append((t, self.xy))
        start = self._still[0][0]
        if t - start >= HOLD_S:
            x, y = np.median([p for _, p in self._still], axis=0)
            if self.holds and self.holds[-1].start == start:
                self.holds.pop()
            self.holds.append(Hold(start, t, (float(x), float(y))))


def items_at(xy: XY, objects: dict[str, dict[str, Any]]) -> list[str]:
    """Items the finger is on: none, one, or two when it is a close call."""
    near = sorted(
        (max(0.0, math.dist(xy, o["pos_xyz"][:2]) - 0.5 * min(o["dims_xyz"][:2])), oid) for oid, o in objects.items()
    )
    near = [n for n in near if n[0] <= ITEM_REACH_M]
    return [oid for d, oid in near[:2] if d - near[0][0] < CLOSE_CALL_M]


def tray_at(xy: XY, trays: dict[str, dict[str, Any]]) -> str | None:
    if not trays:
        return None
    best: tuple[float, str] | None = None
    for tid, tr in trays.items():
        tx, ty = float(tr["pos"][0]), float(tr["pos"][1])
        half = tr.get("half_xy")
        if isinstance(half, (list, tuple)) and len(half) == 2:
            hx, hy = float(half[0]), float(half[1])
            dx = max(0.0, abs(xy[0] - tx) - hx)
            dy = max(0.0, abs(xy[1] - ty) - hy)
            edge_dist = math.hypot(dx, dy)
            if edge_dist <= TRAY_REACH_M and (best is None or edge_dist < best[0]):
                best = (edge_dist, tid)
        else:
            d = math.dist(xy, (tx, ty))
            if d <= TRAY_RADIUS_M + TRAY_REACH_M:
                edge_dist = max(0.0, d - TRAY_RADIUS_M)
                if best is None or edge_dist < best[0]:
                    best = (edge_dist, tid)
    return best[1] if best is not None else None


# Wrist-to-tip over wrist-to-middle-joint of the index finger: about 1.3-1.4 when stretched out.
# Slightly relaxed to 1.15 so edge-of-mat tray reaches do not drop out under perspective foreshortening.
STRETCHED = 1.15


class FingertipFinder:
    """Index fingertip in a JPEG picture, using MediaPipe Hands on this machine."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hands: Any = None

    def find(self, jpeg: bytes) -> XY | None:
        bgr = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR) if jpeg else None
        if bgr is None:
            raise ValueError("Không đọc được ảnh webcam.")
        with self._lock:
            if self._hands is None:
                import mediapipe as mp

                self._hands = mp.solutions.hands.Hands(
                    static_image_mode=False,
                    max_num_hands=1,
                    model_complexity=1,
                    min_detection_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
            found = self._hands.process(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).multi_hand_landmarks
        if not found:
            return None
        h, w = bgr.shape[:2]
        wrist, knuckle, tip = (np.array([lm.x * w, lm.y * h]) for lm in (found[0].landmark[i] for i in (0, 6, 8)))
        if np.linalg.norm(tip - wrist) < STRETCHED * np.linalg.norm(knuckle - wrist):
            return None
        return float(tip[0] / w), float(tip[1] / h)
