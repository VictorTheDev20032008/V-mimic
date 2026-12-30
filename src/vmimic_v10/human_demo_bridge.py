"""
V-Mimic v10.3 — Human Camera / Video to Object-Centric Skill Bridge
-------------------------------------------------------------------
Bridges real factory/counter human demonstrations (Live Webcam OR Short Video Upload)
into the v10.2 MuJoCo station honestly without claiming 2D RGB measures Newtons:
  1. On-device face blurring (`Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP`); zero raw
     video/frames are persisted to disk (`raw_frames_persisted=False`).
  2. MediaPipe Hands pinch-pick -> travel -> release detection mapped through the
     calibrated 4-corner tabletop homography (`PointingTracker`) to extract
     object-centric task intent `(picked_obj_id, target_tray_id)` + coarse approach path.
  3. Hands off physical IK, contact force limits (`PFL <= 22/38 N`), 5-trial safety
     validation, and `VerifiedSkillVault` admission to MuJoCo v10.2.
"""

from __future__ import annotations

import math
import os
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

from .pointing import FRONT_CORNERS, XY, items_at, mat_to_table, tray_at
from .station_commands import item_label, tray_label

MAX_UPLOAD_VIDEO_BYTES = 25 * 1024 * 1024  # 25 MB cap
ALLOWED_VIDEO_EXTS = frozenset({".mp4", ".webm", ".mov", ".avi", ".mkv"})
MAX_PROCESSED_FRAMES = 240  # ~20s @ 12 fps

PINCH_CLOSE_RATIO = 0.48
PINCH_OPEN_RATIO = 0.62
MIN_PINCH_HOLD_S = 0.18
MIN_TRAVEL_M = 0.035


@dataclass
class PinchFrameSample:
    t: float
    norm_xy: XY
    table_xy: XY
    pinch_ratio: float
    is_pinched: bool


@dataclass
class HumanDemoIntent:
    status: str  # "extracted" | "needs_review" | "error"
    source: str  # "human_webcam_demo" | "human_video_upload"
    message_vi: str
    picked_obj_id: str | None = None
    target_tray_id: str | None = None
    pick_xy: list[float] | None = None
    release_xy: list[float] | None = None
    frames_processed: int = 0
    hand_frames_detected: int = 0
    faces_blurred_count: int = 0
    extraction_ms: float = 0.0
    trajectory_xy: list[list[float]] = field(default_factory=list)
    ambiguous_candidates: list[str] = field(default_factory=list)
    extraction_method: str = "MEDIAPIPE_PINCH_OBJECT_CENTRIC"
    embodiment_bridge: str = "OKAMI_OBJECT_CENTRIC_INTENT"
    force_from_2d_video: bool = False
    raw_frames_persisted: bool = False
    legal_framework: str = "Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "source": self.source,
            "message_vi": self.message_vi,
            "picked_obj_id": self.picked_obj_id,
            "target_tray_id": self.target_tray_id,
            "pick_xy": self.pick_xy,
            "release_xy": self.release_xy,
            "frames_processed": self.frames_processed,
            "hand_frames_detected": self.hand_frames_detected,
            "faces_blurred_count": self.faces_blurred_count,
            "extraction_ms": round(self.extraction_ms, 2),
            "trajectory_xy": self.trajectory_xy,
            "ambiguous_candidates": self.ambiguous_candidates,
            "extraction_method": self.extraction_method,
            "embodiment_bridge": self.embodiment_bridge,
            "force_from_2d_video": self.force_from_2d_video,
            "raw_frames_persisted": self.raw_frames_persisted,
            "legal_framework": self.legal_framework,
        }


class OnDeviceFaceBlurrer:
    """Fast local OpenCV Haar face blurrer (zero cloud upload, zero frame persistence)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cascade: Any = None
        self._init_done = False

    def _ensure_cascade(self) -> None:
        if self._init_done:
            return
        self._init_done = True
        try:
            xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
            if xml.exists():
                c = cv2.CascadeClassifier(str(xml))
                if not c.empty():
                    self._cascade = c
        except Exception:
            self._cascade = None

    def blur_bgr(self, bgr: np.ndarray) -> tuple[np.ndarray, int]:
        with self._lock:
            self._ensure_cascade()
            cascade = self._cascade
        if cascade is None or bgr is None or bgr.size == 0:
            return bgr, 0
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, scaleFactor=1.18, minNeighbors=4, minSize=(28, 28))
        if len(faces) == 0:
            return bgr, 0
        out = bgr.copy()
        for x, y, w, h in faces:
            roi = out[y : y + h, x : x + w]
            if roi.size > 0:
                k = max(15, (min(w, h) // 3) | 1)
                out[y : y + h, x : x + w] = cv2.GaussianBlur(roi, (k, k), 0)
        return out, int(len(faces))


class MediaPipePinchDetector:
    """Extracts normalized pinch midpoint & thumb-index ratio from BGR frames locally."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hands: Any = None

    def detect_bgr(self, bgr: np.ndarray) -> tuple[XY, float] | None:
        with self._lock:
            if self._hands is None:
                import mediapipe as mp

                self._hands = mp.solutions.hands.Hands(
                    static_image_mode=False,
                    max_num_hands=1,
                    model_complexity=1,
                    min_detection_confidence=0.45,
                    min_tracking_confidence=0.45,
                )
            res = self._hands.process(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
        found = res.multi_hand_landmarks
        if not found:
            return None
        lms = found[0].landmark
        wrist = np.array([lms[0].x, lms[0].y], dtype=np.float64)
        mid_mcp = np.array([lms[9].x, lms[9].y], dtype=np.float64)
        thumb_tip = np.array([lms[4].x, lms[4].y], dtype=np.float64)
        index_tip = np.array([lms[8].x, lms[8].y], dtype=np.float64)
        palm_w = max(float(np.linalg.norm(mid_mcp - wrist)), 1e-4)
        pinch_ratio = float(np.linalg.norm(thumb_tip - index_tip) / palm_w)
        mid_xy = 0.5 * (thumb_tip + index_tip)
        return (float(mid_xy[0]), float(mid_xy[1])), pinch_ratio


def compute_homography(corners: Sequence[XY] = FRONT_CORNERS) -> np.ndarray:
    quad = np.asarray(corners, dtype=np.float32)
    if quad.shape != (4, 2) or not cv2.isContourConvex(quad) or cv2.contourArea(quad) < 0.03:
        quad = np.asarray(FRONT_CORNERS, dtype=np.float32)
    return cv2.getPerspectiveTransform(quad, np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=np.float32))


def project_norm_to_table(norm_xy: XY, homography: np.ndarray) -> XY | None:
    a, b = cv2.perspectiveTransform(np.array([[norm_xy]], dtype=np.float32), homography)[0, 0]
    if not (-0.12 <= float(a) <= 1.12 and -0.12 <= float(b) <= 1.12):
        return None
    return mat_to_table(float(a), float(b))


def extract_pinch_intent_from_samples(
    samples: Sequence[PinchFrameSample],
    scene_objects: dict[str, dict[str, Any]],
    scene_trays: dict[str, dict[str, Any]],
    *,
    source: str = "human_webcam_demo",
    frames_processed: int = 0,
    faces_blurred_count: int = 0,
    extraction_ms: float = 0.0,
    item_labels: dict[str, str] | None = None,
) -> HumanDemoIntent:
    """
    Deterministic hysteresis pinch-pick -> travel -> release intent extractor.
    Never guesses blindly when no clear pick/release or ambiguous overlap occurs.
    """
    if not samples:
        return HumanDemoIntent(
            status="needs_review",
            source=source,
            message_vi=(
                "Chưa phát hiện bàn tay thao tác trong khung hình. Hãy đưa bàn tay vào vùng làm việc, "
                "nhúm ngón trỏ–ngón cái tại sản phẩm rồi di chuyển và thả tại khay đích."
            ),
            frames_processed=frames_processed,
            hand_frames_detected=0,
            faces_blurred_count=faces_blurred_count,
            extraction_ms=extraction_ms,
        )

    # Hysteresis state machine to extract pinch segments
    pinched = False
    seg_start_idx: int | None = None
    segments: list[tuple[int, int]] = []

    for i, smp in enumerate(samples):
        if not pinched and smp.pinch_ratio <= PINCH_CLOSE_RATIO:
            pinched = True
            seg_start_idx = i
        elif pinched and smp.pinch_ratio >= PINCH_OPEN_RATIO:
            pinched = False
            if seg_start_idx is not None:
                dur = samples[i].t - samples[seg_start_idx].t
                if dur >= MIN_PINCH_HOLD_S:
                    segments.append((seg_start_idx, i))
            seg_start_idx = None

    # Fallback: if clip ended while still pinched and traveled significantly, treat last sample as release
    if pinched and seg_start_idx is not None and len(samples) - 1 > seg_start_idx:
        dur = samples[-1].t - samples[seg_start_idx].t
        dist = math.dist(samples[seg_start_idx].table_xy, samples[-1].table_xy)
        if dur >= MIN_PINCH_HOLD_S and dist >= MIN_TRAVEL_M:
            segments.append((seg_start_idx, len(samples) - 1))

    # Pick the longest-travel valid segment
    best_seg: tuple[int, int] | None = None
    best_dist = 0.0
    for s_i, e_i in segments:
        d = math.dist(samples[s_i].table_xy, samples[e_i].table_xy)
        if d >= MIN_TRAVEL_M and d > best_dist:
            best_dist = d
            best_seg = (s_i, e_i)

    if best_seg is None:
        return HumanDemoIntent(
            status="needs_review",
            source=source,
            message_vi=(
                f"Đã thấy bàn tay ({len(samples)} khung hình), nhưng chưa bắt được cặp động tác "
                "nhúm gắp -> di chuyển (>= 3,5 cm) -> thả tay rõ ràng. Hãy thử làm chậm và rõ hơn."
            ),
            frames_processed=frames_processed,
            hand_frames_detected=len(samples),
            faces_blurred_count=faces_blurred_count,
            extraction_ms=extraction_ms,
            trajectory_xy=[[round(s.table_xy[0], 4), round(s.table_xy[1], 4)] for s in samples[:40]],
        )

    s_i, e_i = best_seg
    # Anchor pick at pinch-onset (smooth with s_i+1 only while still pinched & stationary)
    pick_pts = [samples[s_i].table_xy]
    if s_i + 1 < e_i and math.dist(samples[s_i].table_xy, samples[s_i + 1].table_xy) <= 0.02:
        pick_pts.append(samples[s_i + 1].table_xy)
    # Anchor release at pinch-open (smooth with e_i+1 only if already open & stationary)
    rel_pts = [samples[e_i].table_xy]
    if e_i + 1 < len(samples) and math.dist(samples[e_i].table_xy, samples[e_i + 1].table_xy) <= 0.02:
        rel_pts.append(samples[e_i + 1].table_xy)
    pick_xy = (
        float(np.median([p[0] for p in pick_pts])),
        float(np.median([p[1] for p in pick_pts])),
    )
    release_xy = (
        float(np.median([p[0] for p in rel_pts])),
        float(np.median([p[1] for p in rel_pts])),
    )

    # Subsample up to 24 points along the human trajectory for visualization/audit
    seg_samples = samples[s_i : e_i + 1]
    step = max(1, len(seg_samples) // 24)
    traj = [[round(seg_samples[k].table_xy[0], 4), round(seg_samples[k].table_xy[1], 4)] for k in range(0, len(seg_samples), step)]

    hit_items = items_at(pick_xy, scene_objects)
    hit_tray = tray_at(release_xy, scene_trays)

    if len(hit_items) > 1:
        lbls = ", ".join(item_label(o, item_labels) for o in hit_items)
        return HumanDemoIntent(
            status="needs_review",
            source=source,
            message_vi=f"Điểm nhúm tay nằm giữa 2 sản phẩm ({lbls}). Anh/chị vui lòng chọn rõ 1 sản phẩm trước khi kiểm định.",
            pick_xy=[round(pick_xy[0], 4), round(pick_xy[1], 4)],
            release_xy=[round(release_xy[0], 4), round(release_xy[1], 4)],
            target_tray_id=hit_tray,
            frames_processed=frames_processed,
            hand_frames_detected=len(samples),
            faces_blurred_count=faces_blurred_count,
            extraction_ms=extraction_ms,
            trajectory_xy=traj,
            ambiguous_candidates=list(hit_items),
        )

    if not hit_items:
        return HumanDemoIntent(
            status="needs_review",
            source=source,
            message_vi=(
                "Chưa khớp được điểm nhúm tay với sản phẩm nào trên bàn (sai lệch vượt vùng nhận diện). "
                "Hãy đặt tay đúng vị trí món hàng hoặc căn lại 4 góc tấm lót A3."
            ),
            pick_xy=[round(pick_xy[0], 4), round(pick_xy[1], 4)],
            release_xy=[round(release_xy[0], 4), round(release_xy[1], 4)],
            target_tray_id=hit_tray,
            frames_processed=frames_processed,
            hand_frames_detected=len(samples),
            faces_blurred_count=faces_blurred_count,
            extraction_ms=extraction_ms,
            trajectory_xy=traj,
        )

    if hit_tray is None:
        oid = hit_items[0]
        return HumanDemoIntent(
            status="needs_review",
            source=source,
            message_vi=(
                f"Đã nhận diện tay nhúm {item_label(oid, item_labels)}, nhưng điểm thả tay chưa rơi vào khay đích nào. "
                "Hãy thả tay rõ trong vùng Khay Đỏ hoặc Khay Xanh."
            ),
            picked_obj_id=oid,
            pick_xy=[round(pick_xy[0], 4), round(pick_xy[1], 4)],
            release_xy=[round(release_xy[0], 4), round(release_xy[1], 4)],
            frames_processed=frames_processed,
            hand_frames_detected=len(samples),
            faces_blurred_count=faces_blurred_count,
            extraction_ms=extraction_ms,
            trajectory_xy=traj,
        )

    oid = hit_items[0]
    return HumanDemoIntent(
        status="extracted",
        source=source,
        message_vi=(
            f"Đã trích xuất ý định thao tác từ camera: gắp {item_label(oid, item_labels)} → đặt vào {tray_label(hit_tray)} "
            f"(đã làm mờ {faces_blurred_count} khuôn mặt tại chỗ; MuJoCo sẽ tính động học ngược & kiểm định lực an toàn)."
        ),
        picked_obj_id=oid,
        target_tray_id=hit_tray,
        pick_xy=[round(pick_xy[0], 4), round(pick_xy[1], 4)],
        release_xy=[round(release_xy[0], 4), round(release_xy[1], 4)],
        frames_processed=frames_processed,
        hand_frames_detected=len(samples),
        faces_blurred_count=faces_blurred_count,
        extraction_ms=extraction_ms,
        trajectory_xy=traj,
    )


class HumanDemoRecorder:
    """Thread-safe live webcam demonstration recorder (in-memory only, zero frame storage)."""

    def __init__(
        self,
        blurrer: OnDeviceFaceBlurrer | None = None,
        detector: MediaPipePinchDetector | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._blurrer = blurrer or OnDeviceFaceBlurrer()
        self._detector = detector or MediaPipePinchDetector()
        self._active = False
        self._started_t = 0.0
        self._frames = 0
        self._faces = 0
        self._samples: list[PinchFrameSample] = []
        self._homography = compute_homography(FRONT_CORNERS)

    def start(self, corners: Sequence[XY] | None = None) -> dict[str, Any]:
        with self._lock:
            self._active = True
            self._started_t = time.monotonic()
            self._frames = 0
            self._faces = 0
            self._samples = []
            self._homography = compute_homography(corners if corners is not None else FRONT_CORNERS)
        return {"recording": True, "raw_frames_persisted": False}

    def push_jpeg(self, jpeg: bytes, t: float | None = None) -> dict[str, Any]:
        bgr = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR) if jpeg else None
        if bgr is None:
            raise ValueError("Không đọc được khung hình JPEG từ webcam.")
        blurred, n_faces = self._blurrer.blur_bgr(bgr)
        det = self._detector.detect_bgr(blurred)
        now = time.monotonic() if t is None else float(t)

        with self._lock:
            if not self._active:
                self._active = True
                self._started_t = now
            self._frames += 1
            self._faces += n_faces
            pinched = False
            table_xy: XY | None = None
            ratio: float | None = None
            if det is not None:
                norm_xy, ratio = det
                table_xy = project_norm_to_table(norm_xy, self._homography)
                if table_xy is not None:
                    pinched = ratio <= PINCH_CLOSE_RATIO
                    if len(self._samples) < MAX_PROCESSED_FRAMES:
                        self._samples.append(
                            PinchFrameSample(
                                t=now,
                                norm_xy=norm_xy,
                                table_xy=table_xy,
                                pinch_ratio=ratio,
                                is_pinched=pinched,
                            )
                        )
            return {
                "frames_processed": self._frames,
                "hand_frames_detected": len(self._samples),
                "faces_blurred_total": self._faces,
                "hand_seen": table_xy is not None,
                "pinched": pinched,
                "pinch_ratio": round(ratio, 3) if ratio is not None else None,
                "table_xy": [round(table_xy[0], 4), round(table_xy[1], 4)] if table_xy is not None else None,
            }

    def finish(
        self,
        scene_objects: dict[str, dict[str, Any]],
        scene_trays: dict[str, dict[str, Any]],
        item_labels: dict[str, str] | None = None,
    ) -> HumanDemoIntent:
        t0 = time.perf_counter()
        with self._lock:
            self._active = False
            samples = list(self._samples)
            frames = self._frames
            faces = self._faces
            self._samples = []
            self._frames = 0
            self._faces = 0
        return extract_pinch_intent_from_samples(
            samples,
            scene_objects,
            scene_trays,
            source="human_webcam_demo",
            frames_processed=frames,
            faces_blurred_count=faces,
            extraction_ms=(time.perf_counter() - t0) * 1000.0,
            item_labels=item_labels,
        )


def extract_intent_from_video_bytes(
    video_bytes: bytes,
    filename: str,
    scene_objects: dict[str, dict[str, Any]],
    scene_trays: dict[str, dict[str, Any]],
    *,
    corners: Sequence[XY] | None = None,
    item_labels: dict[str, str] | None = None,
    blurrer: OnDeviceFaceBlurrer | None = None,
    detector: MediaPipePinchDetector | None = None,
) -> HumanDemoIntent:
    """
    Processes an uploaded short worker video (<= 25 MB) strictly in a temporary
    file that is deleted in `finally`, blurring faces on-device before MediaPipe
    pinch-pick/release extraction.
    """
    t0 = time.perf_counter()
    if not video_bytes:
        raise ValueError("Tệp video rỗng.")
    if len(video_bytes) > MAX_UPLOAD_VIDEO_BYTES:
        raise ValueError("Video vượt giới hạn 25 MB. Hãy cắt đoạn thao tác ngắn 5–15 giây.")
    ext = Path(filename or "demo.mp4").suffix.lower() or ".mp4"
    if ext not in ALLOWED_VIDEO_EXTS:
        raise ValueError(f"Định dạng video '{ext}' chưa hỗ trợ. Hãy dùng .mp4, .webm hoặc .mov.")

    bl = blurrer or OnDeviceFaceBlurrer()
    det = detector or MediaPipePinchDetector()
    hom = compute_homography(corners if corners is not None else FRONT_CORNERS)

    tmp_path = ""
    frames_processed = 0
    faces_total = 0
    samples: list[PinchFrameSample] = []

    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
            tf.write(video_bytes)
            tmp_path = tf.name

        cap = cv2.VideoCapture(tmp_path)
        if not cap.isOpened():
            raise ValueError("Không mở được tệp video. Kiểm tra codec (MP4 H.264 / WebM).")
        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 20.0)
            if not (1.0 <= fps <= 120.0):
                fps = 20.0
            stride = max(1, int(round(fps / 12.0)))
            raw_idx = 0
            while frames_processed < MAX_PROCESSED_FRAMES:
                ok, frame = cap.read()
                if not ok:
                    break
                if raw_idx % stride == 0:
                    frames_processed += 1
                    blurred, n_f = bl.blur_bgr(frame)
                    faces_total += n_f
                    found = det.detect_bgr(blurred)
                    if found is not None:
                        norm_xy, ratio = found
                        txy = project_norm_to_table(norm_xy, hom)
                        if txy is not None:
                            samples.append(
                                PinchFrameSample(
                                    t=raw_idx / fps,
                                    norm_xy=norm_xy,
                                    table_xy=txy,
                                    pinch_ratio=ratio,
                                    is_pinched=ratio <= PINCH_CLOSE_RATIO,
                                )
                            )
                raw_idx += 1
        finally:
            cap.release()
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    return extract_pinch_intent_from_samples(
        samples,
        scene_objects,
        scene_trays,
        source="human_video_upload",
        frames_processed=frames_processed,
        faces_blurred_count=faces_total,
        extraction_ms=(time.perf_counter() - t0) * 1000.0,
        item_labels=item_labels,
    )
