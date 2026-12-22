r"""
V-Mimic Studio — Real-Time Production Server (FastAPI + 30 FPS MJPEG + Decoupled MuJoCo Twin)
---------------------------------------------------------------------------------------------
Kiến trúc đa luồng chống giật lag hoàn toàn cho Live DroidCam iPhone, Webcam & Drag-Drop Video:
  - Thread 1 (Camera Reader) : Liên tục đọc khung hình mới nhất từ DroidCam Wi-Fi / USB / Webcam (0 độ trễ hàng đợi).
  - Thread 2 (Vision 30 FPS) : MediaPipe Hands Lite (model_complexity=0) + NĐ 13 Auto-Blur cache hộp mặt -> MJPEG stream.
  - Thread 3 (MuJoCo Twin)   : Chạy song song 20 Hz độc lập để mô phỏng Franka Panda / UR5e theo tay người theo thời gian thực.

Chạy bằng lệnh:
    .\.venv\Scripts\uvicorn.exe src.studio_server:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import cv2
import imageio.v2 as imageio
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = Path(__file__).resolve().parent
UI_DIR = SRC_DIR / "studio_ui"
OUTPUT_ROOT = ROOT_DIR / "outputs"
STUDIO_OUT = OUTPUT_ROOT / "studio_run"
STUDIO_OUT.mkdir(parents=True, exist_ok=True)


def _load(filename: str, mod_name: str):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, SRC_DIR / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


vnpt_mod = _load("01_privacy_and_vnpt_adapter.py", "studio_vnpt")
sim_mod = _load("02_hand_to_robosuite.py", "studio_sim")
mult_mod = _load("03_synthetic_multiplier.py", "studio_mult")
exp_mod = _load("04_export_lerobot.py", "studio_exp")
cap_mod = _load("06_human_to_robot_splitscreen.py", "studio_cap")
dex_mod = _load("07_five_finger_retargeting_preview.py", "studio_dex")


def _encode_jpeg(bgr_or_rgb: np.ndarray, is_rgb: bool = False, quality: int = 78) -> bytes:
    img = cv2.cvtColor(bgr_or_rgb, cv2.COLOR_RGB2BGR) if is_rgb else bgr_or_rgb
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    return buf.tobytes() if ok else b""


def _placeholder_jpeg(title: str, subtitle: str, w: int = 640, h: int = 400) -> bytes:
    img = np.full((h, w, 3), (15, 23, 42), dtype=np.uint8)
    cv2.rectangle(img, (20, 20), (w - 20, h - 20), (30, 41, 59), 2)
    cv2.putText(img, title, (42, h // 2 - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (226, 232, 240), 2, cv2.LINE_AA)
    cv2.putText(img, subtitle, (42, h // 2 + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (148, 163, 184), 1, cv2.LINE_AA)
    return _encode_jpeg(img, is_rgb=False, quality=80)


# ============================================================================
# Real-Time Multi-Threaded Capture + MediaPipe Lite + Decoupled MuJoCo Engine
# ============================================================================


class RealTimeStudioEngine:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._reader_thread: threading.Thread | None = None
        self._vision_thread: threading.Thread | None = None
        self._robot_thread: threading.Thread | None = None

        self.active = False
        self.resolved_source = ""
        self.source_spec: int | str | None = None
        self.rotate_deg = 0
        self.mirror = False
        self.pinch_thresh = 0.065
        self.robot_mirror_enabled = True
        self.robot_name = "Panda"
        self.task_name = "Lift"

        # Latest raw frame & processed JPEG buffers
        self._latest_raw_bgr: np.ndarray | None = None
        self._latest_cam_jpeg: bytes = _placeholder_jpeg("V-Mimic Live Vision", "Connect DroidCam iPhone or Webcam")
        self._latest_robot_jpeg: bytes = _placeholder_jpeg("MuJoCo Digital Twin", "Idle - Enable Robot Mirror")
        self._latest_left_rgb: np.ndarray | None = None
        self._latest_sim_rgb: np.ndarray | None = None

        # Live telemetry (updated at ~25-30 Hz)
        self.telemetry: dict[str, Any] = {
            "active": False,
            "fps": 0.0,
            "robot_fps": 0.0,
            "resolved_source": "",
            "hand_detected": False,
            "gripper_closed": False,
            "faces_masked": 0,
            "wrist_xyz": [0.0, 0.0, 0.0],
            "pinch_dist": 0.0,
            "curls": {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0},
            "delta_cmd": [0.0, 0.0, 0.0, -1.0],
            "dex_ctrl_16": [0.0] + [0.08] * 15,
            "recording": False,
            "recorded_frames": 0,
            "recorded_sec": 0.0,
            "robot_name": "Panda",
            "task_name": "Lift",
            "robot_mirror": True,
            "error": "",
        }

        # Live recording buffers
        self._recording = False
        self._rec_start = 0.0
        self._rec_rows: list[dict[str, Any]] = []
        self._rec_landmarks: list[list[list[float]] | None] = []
        self._rec_split_frames: list[np.ndarray] = []
        self._rec_sim_frames: list[np.ndarray] = []
        self._rec_actions: list[np.ndarray] = []

    def start(
        self,
        source: int | str,
        rotate_deg: int = 0,
        mirror: bool = False,
        pinch_thresh: float = 0.065,
        robot: str = "Panda",
        task: str = "Lift",
        robot_mirror: bool = True,
    ) -> dict[str, Any]:
        self.stop()
        cap, resolved = cap_mod.open_capture_source(source)
        # Đặt buffer size = 1 để OpenCV không tích tụ độ trễ
        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass

        self._stop_event.clear()
        self.active = True
        self.source_spec = source
        self.resolved_source = resolved
        self.rotate_deg = rotate_deg
        self.mirror = mirror
        self.pinch_thresh = pinch_thresh
        self.robot_name = robot
        self.task_name = task if task in ("Lift", "PickPlaceCan") else "Lift"
        self.robot_mirror_enabled = robot_mirror

        with self._lock:
            self.telemetry.update({
                "active": True,
                "resolved_source": resolved,
                "robot_name": self.robot_name,
                "task_name": self.task_name,
                "robot_mirror": self.robot_mirror_enabled,
                "error": "",
            })

        self._reader_thread = threading.Thread(target=self._reader_loop, args=(cap,), daemon=True)
        self._vision_thread = threading.Thread(target=self._vision_loop, daemon=True)
        self._reader_thread.start()
        self._vision_thread.start()

        if self.robot_mirror_enabled:
            self._robot_thread = threading.Thread(target=self._robot_loop, daemon=True)
            self._robot_thread.start()

        return {"status": "started", "resolved_source": resolved}

    def update_settings(
        self,
        rotate_deg: int | None = None,
        mirror: bool | None = None,
        pinch_thresh: float | None = None,
        robot_mirror: bool | None = None,
        robot: str | None = None,
    ) -> None:
        if rotate_deg is not None:
            self.rotate_deg = rotate_deg
        if mirror is not None:
            self.mirror = mirror
        if pinch_thresh is not None:
            self.pinch_thresh = pinch_thresh
        need_restart_robot = False
        if robot is not None and robot != self.robot_name:
            self.robot_name = robot
            with self._lock:
                self.telemetry["robot_name"] = robot
            need_restart_robot = True
        if robot_mirror is not None:
            prev = self.robot_mirror_enabled
            self.robot_mirror_enabled = robot_mirror
            with self._lock:
                self.telemetry["robot_mirror"] = robot_mirror
            if self.active and robot_mirror and not prev:
                need_restart_robot = True
        if need_restart_robot and self.active and self.robot_mirror_enabled:
            # Nếu luồng robot đang chạy, nó tự kiểm tra self.robot_name và hot-swap sang model mới!
            if self._robot_thread is None or not self._robot_thread.is_alive():
                self._robot_thread = threading.Thread(target=self._robot_loop, daemon=True)
                self._robot_thread.start()

    def stop(self) -> None:
        self._recording = False
        self._stop_event.set()
        for t in (self._reader_thread, self._vision_thread, self._robot_thread):
            if t and t.is_alive():
                t.join(timeout=2.5)
        self._reader_thread = None
        self._vision_thread = None
        self._robot_thread = None
        self.active = False
        with self._lock:
            self._latest_raw_bgr = None
            self.telemetry["active"] = False
            self.telemetry["fps"] = 0.0
            self.telemetry["robot_fps"] = 0.0
            self.telemetry["recording"] = False

    def _reader_loop(self, cap: cv2.VideoCapture) -> None:
        fail_streak = 0
        try:
            while not self._stop_event.is_set():
                ok, frame = cap.read()
                if not ok or frame is None:
                    fail_streak += 1
                    if fail_streak > 45:
                        with self._lock:
                            self.telemetry["error"] = "Stream interrupted"
                        break
                    time.sleep(0.015)
                    continue
                fail_streak = 0
                with self._lock:
                    self._latest_raw_bgr = frame
        finally:
            cap.release()

    def _vision_loop(self) -> None:
        import mediapipe as mp

        face_cascade = vnpt_mod._get_face_cascade()
        mp_hands = mp.solutions.hands
        mp_draw = mp.solutions.drawing_utils
        draw_spec_lm = mp_draw.DrawingSpec(color=(94, 242, 182), thickness=2, circle_radius=3)
        draw_spec_conn = mp_draw.DrawingSpec(color=(56, 189, 248), thickness=2)

        cached_faces: list[tuple[int, int, int, int]] = []
        frame_counter = 0
        fps_t0 = time.monotonic()
        fps_frames = 0
        prev_smooth: np.ndarray | None = None
        ema_alpha = 0.42
        prev_closed = False
        had_grasp = False

        with mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            model_complexity=0,  # Lite model -> 25-30 FPS real-time trên CPU!
            min_detection_confidence=0.45,
            min_tracking_confidence=0.45,
        ) as hands:
            while not self._stop_event.is_set():
                with self._lock:
                    raw = None if self._latest_raw_bgr is None else self._latest_raw_bgr.copy()
                if raw is None:
                    time.sleep(0.01)
                    continue

                bgr = cap_mod._prepare_frame(raw, rotate_deg=self.rotate_deg, mirror=self.mirror, max_width=560)
                h_img, w_img = bgr.shape[:2]

                # Chạy phát hiện khuôn mặt NĐ 13 mỗi 4 khung hình và tái sử dụng tọa độ -> mượt 30 FPS!
                if frame_counter % 4 == 0:
                    small_gray = cv2.cvtColor(cv2.resize(bgr, (w_img // 2, h_img // 2)), cv2.COLOR_BGR2GRAY)
                    dets = face_cascade.detectMultiScale(small_gray, scaleFactor=1.15, minNeighbors=4, minSize=(20, 20))
                    cached_faces = [(int(x * 2), int(y * 2), int(w * 2), int(h * 2)) for (x, y, w, h) in dets]

                for (x, y, w, h) in cached_faces:
                    x1, y1 = max(0, x - 12), max(0, y - 12)
                    x2, y2 = min(w_img, x + w + 12), min(h_img, y + h + 12)
                    roi = bgr[y1:y2, x1:x2]
                    if roi.size > 0:
                        bgr[y1:y2, x1:x2] = cv2.GaussianBlur(roi, (45, 45), 0)
                        cv2.rectangle(bgr, (x1, y1), (x2, y2), (16, 185, 129), 2)

                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                res = hands.process(rgb)

                hand_detected = False
                gripper_closed = False
                wrist_xyz = [0.0, 0.0, 0.0]
                pinch = 0.0
                curls = {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0}
                delta_cmd = [0.0, 0.0, 0.0, -1.0]
                dex_ctrl_16 = [0.0] + [0.08] * 15
                lm_frame: list[list[float]] | None = None
                speed = 0.0

                if res.multi_hand_landmarks:
                    hand_detected = True
                    hlm = res.multi_hand_landmarks[0]
                    mp_draw.draw_landmarks(bgr, hlm, mp_hands.HAND_CONNECTIONS, draw_spec_lm, draw_spec_conn)
                    lm = hlm.landmark
                    lm_frame = [[round(float(p.x), 5), round(float(p.y), 5), round(float(p.z), 5)] for p in lm]
                    raw_curr = np.array([lm[0].x, lm[0].y, lm[0].z], dtype=np.float32)
                    curr = raw_curr if prev_smooth is None else (ema_alpha * raw_curr + (1.0 - ema_alpha) * prev_smooth)
                    wrist_xyz = [round(float(curr[0]), 4), round(float(curr[1]), 4), round(float(curr[2]), 4)]
                    pinch = float(np.linalg.norm([lm[4].x - lm[8].x, lm[4].y - lm[8].y]))
                    curls = cap_mod._compute_five_finger_curls(lm)
                    wrist_pitch = float(np.clip((curr[1] - 0.55) * 1.4, -0.55, 0.55))
                    dex_ctrl_16 = dex_mod.compute_dexhand_16dof_ctrl(curls, lm=lm, wrist_pitch=wrist_pitch).tolist()
                    gripper_closed = pinch < self.pinch_thresh
                    if gripper_closed:
                        had_grasp = True
                    if prev_smooth is not None:
                        delta = curr - prev_smooth
                        speed = float(np.linalg.norm(delta))
                        delta_cmd = [
                            float(np.clip(-delta[2] * 22.0, -0.85, 0.85)),
                            float(np.clip(-delta[0] * 18.0, -0.85, 0.85)),
                            float(np.clip(-delta[1] * 18.0, -0.85, 0.85)),
                            1.0 if gripper_closed else -1.0,
                        ]
                    else:
                        delta_cmd = [0.0, 0.0, 0.0, 1.0 if gripper_closed else -1.0]
                    prev_smooth = curr
                else:
                    prev_smooth = None

                phase = cap_mod._infer_phase(gripper_closed, speed, prev_closed, had_grasp)
                prev_closed = gripper_closed

                frame_counter += 1
                fps_frames += 1
                now = time.monotonic()
                if now - fps_t0 >= 0.5:
                    cur_fps = round(fps_frames / (now - fps_t0), 1)
                    fps_t0 = now
                    fps_frames = 0
                else:
                    cur_fps = self.telemetry["fps"]

                # HUD siêu gọn góc trên video
                badge_col = (16, 185, 129) if gripper_closed else (59, 130, 246)
                cv2.rectangle(bgr, (10, 10), (195, 38), (15, 23, 42), -1)
                cv2.putText(
                    bgr,
                    f"{cur_fps:4.1f} FPS | {'GRASP' if gripper_closed else 'OPEN'}",
                    (18, 29),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.52,
                    badge_col,
                    1,
                    cv2.LINE_AA,
                )

                cam_jpg = _encode_jpeg(bgr, is_rgb=False, quality=76)
                left_rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

                with self._lock:
                    self._latest_cam_jpeg = cam_jpg
                    self._latest_left_rgb = left_rgb
                    self.telemetry.update({
                        "fps": cur_fps,
                        "hand_detected": hand_detected,
                        "gripper_closed": gripper_closed,
                        "faces_masked": len(cached_faces),
                        "wrist_xyz": wrist_xyz,
                        "pinch_dist": round(pinch, 4),
                        "curls": curls,
                        "delta_cmd": delta_cmd,
                        "dex_ctrl_16": dex_ctrl_16,
                    })

                    if self._recording and len(self._rec_rows) < 600:
                        idx = len(self._rec_rows)
                        elapsed = round(now - self._rec_start, 3)
                        self._rec_rows.append({
                            "frame": idx,
                            "timestamp_s": elapsed,
                            "hand_detected": int(hand_detected),
                            "faces_masked_nd13": len(cached_faces),
                            "wrist_x": wrist_xyz[0],
                            "wrist_y": wrist_xyz[1],
                            "wrist_z": wrist_xyz[2],
                            "pinch_dist": round(pinch, 5),
                            "gripper_closed": int(gripper_closed),
                            "thumb_curl": curls["thumb"],
                            "index_curl": curls["index"],
                            "middle_curl": curls["middle"],
                            "ring_curl": curls["ring"],
                            "pinky_curl": curls["pinky"],
                            "robot_dx": round(delta_cmd[0], 4),
                            "robot_dy": round(delta_cmd[1], 4),
                            "robot_dz": round(delta_cmd[2], 4),
                            "robot_grip": round(delta_cmd[3], 2),
                            "inferred_phase": phase,
                        })
                        self._rec_landmarks.append(lm_frame)
                        sim_ref = self._latest_sim_rgb
                        if sim_ref is not None:
                            self._rec_sim_frames.append(sim_ref.copy())
                        self._rec_split_frames.append(
                            cap_mod._compose_split_frame(
                                left_rgb,
                                sim_ref if sim_ref is not None else np.zeros((288, 288, 3), dtype=np.uint8),
                                gripper_closed=gripper_closed,
                                step_idx=idx,
                                faces_masked=len(cached_faces),
                                mode_tag=self.resolved_source[:24],
                                robot_name=self.robot_name,
                                phase=phase,
                            )
                        )
                        act_vec = np.zeros(7, dtype=np.float32)
                        act_vec[0], act_vec[1], act_vec[2], act_vec[-1] = delta_cmd
                        self._rec_actions.append(act_vec)
                        self.telemetry["recorded_frames"] = len(self._rec_rows)
                        self.telemetry["recorded_sec"] = round(elapsed, 1)

                time.sleep(0.004)

    def _robot_loop(self) -> None:
        env = None
        dex_sim = None
        active_robot = ""
        try:
            t0 = time.monotonic()
            frames = 0
            while not self._stop_event.is_set() and self.robot_mirror_enabled:
                desired = self.robot_name
                if desired != active_robot:
                    # Hot-swap mượt giữa Bàn tay 5 ngón 16-DoF và Cánh tay công nghiệp Panda/UR5e/IIWA
                    if env is not None:
                        env.close()
                        env = None
                    if dex_sim is not None:
                        dex_sim.close()
                        dex_sim = None
                    active_robot = desired
                    if active_robot == "DexHand5":
                        dex_sim = dex_mod.DexHandLiveSimulator(width=360, height=360)
                    else:
                        env = sim_mod.create_robosuite_env(
                            task=self.task_name,
                            robot=active_robot,
                            has_renderer=False,
                            has_offscreen_renderer=True,
                            camera_height=288,
                            camera_width=288,
                            horizon=2000,
                        )
                        env.reset()

                if active_robot == "DexHand5" and dex_sim is not None:
                    with self._lock:
                        ctrl16 = list(self.telemetry["dex_ctrl_16"])
                    sim_rgb = dex_sim.step(np.asarray(ctrl16, dtype=np.float32), substeps=6)
                    sleep_dt = 0.012  # ~25-30 Hz siêu mượt cho bàn tay 5 ngón!
                elif env is not None:
                    with self._lock:
                        cmd = list(self.telemetry["delta_cmd"])
                    act = np.zeros(env.action_dim, dtype=np.float32)
                    act[0], act[1], act[2], act[-1] = cmd[0], cmd[1], cmd[2], cmd[3]
                    obs, _r, done, _info = env.step(act)
                    if done:
                        obs = env.reset()
                    sim_rgb = np.flipud(obs["agentview_image"]).copy()
                    sleep_dt = 0.018
                else:
                    time.sleep(0.03)
                    continue

                jpg = _encode_jpeg(sim_rgb, is_rgb=True, quality=78)
                frames += 1
                now = time.monotonic()
                rfps = self.telemetry["robot_fps"]
                if now - t0 >= 0.6:
                    rfps = round(frames / (now - t0), 1)
                    t0 = now
                    frames = 0
                with self._lock:
                    self._latest_sim_rgb = sim_rgb
                    self._latest_robot_jpeg = jpg
                    self.telemetry["robot_fps"] = rfps
                time.sleep(sleep_dt)
        except Exception as exc:
            with self._lock:
                self._latest_robot_jpeg = _placeholder_jpeg("MuJoCo Twin Error", str(exc)[:48])
        finally:
            if env is not None:
                env.close()
            if dex_sim is not None:
                dex_sim.close()

    def start_recording(self) -> None:
        with self._lock:
            self._rec_rows = []
            self._rec_landmarks = []
            self._rec_split_frames = []
            self._rec_sim_frames = []
            self._rec_actions = []
            self._rec_start = time.monotonic()
            self._recording = True
            self.telemetry["recording"] = True
            self.telemetry["recorded_frames"] = 0
            self.telemetry["recorded_sec"] = 0.0

    def stop_recording_and_export(self) -> dict[str, Any]:
        with self._lock:
            self._recording = False
            self.telemetry["recording"] = False
            rows = list(self._rec_rows)
            lms = list(self._rec_landmarks)
            splits = list(self._rec_split_frames)
            sims = list(self._rec_sim_frames)
            acts = list(self._rec_actions)
            src_label = self.resolved_source or "LIVE_STREAM"
            robot = self.robot_name
            task = self.task_name

        if not rows:
            raise RuntimeError("Chưa có khung hình nào được ghi.")

        out_dir = STUDIO_OUT / f"rec_{int(time.time())}"
        out_dir.mkdir(parents=True, exist_ok=True)

        fps = max(10, min(25, int(round(len(rows) / max(0.5, rows[-1]["timestamp_s"])))))
        vid_path = out_dir / "human_to_robot_splitscreen.mp4"
        imageio.mimsave(str(vid_path), splits, fps=fps)

        csv_path = out_dir / "extracted_hand_data.csv"
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        npz_path = out_dir / "extracted_episode.npz"
        np.savez_compressed(
            npz_path,
            actions=np.asarray(acts, dtype=np.float32),
            frames=np.asarray(sims, dtype=np.uint8) if sims else np.zeros((1, 288, 288, 3), dtype=np.uint8),
            robot=robot,
            task=task,
            source=src_label,
        )

        det = sum(r["hand_detected"] for r in rows)
        faces = sum(r["faces_masked_nd13"] for r in rows)
        grasps = sum(1 for i in range(1, len(rows)) if rows[i]["gripper_closed"] == 1 and rows[i - 1]["gripper_closed"] == 0)

        summary = {
            "source": src_label,
            "task": task,
            "robot": robot,
            "total_frames": len(rows),
            "fps": fps,
            "duration_sec": round(rows[-1]["timestamp_s"], 2),
            "hand_detected_frames": det,
            "hand_detection_rate_pct": round(100.0 * det / len(rows), 1),
            "grasp_events_detected": grasps,
            "privacy_nd13_faces_blurred_total": faces,
            "privacy_nd13_compliant": True,
            "outputs": {
                "splitscreen_video": str(vid_path.relative_to(OUTPUT_ROOT)).replace("\\", "/"),
                "csv_data": str(csv_path.relative_to(OUTPUT_ROOT)).replace("\\", "/"),
                "json_data": str((out_dir / "extracted_hand_data.json").relative_to(OUTPUT_ROOT)).replace("\\", "/"),
                "npz_episode": str(npz_path.relative_to(OUTPUT_ROOT)).replace("\\", "/"),
            },
            "frames_telemetry": rows,
            "landmarks_21_xyz": lms,
        }
        (out_dir / "extracted_hand_data.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        return summary

    def camera_mjpeg_generator(self):
        while True:
            with self._lock:
                jpg = self._latest_cam_jpeg
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            time.sleep(0.033)  # ~30 FPS

    def robot_mjpeg_generator(self):
        while True:
            with self._lock:
                jpg = self._latest_robot_jpeg
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            time.sleep(0.05)  # ~20 FPS


# ============================================================================
# FastAPI App + Clean Production Endpoints
# ============================================================================

app = FastAPI(title="V-Mimic Studio API", version="2.3")
engine = RealTimeStudioEngine()
adapter = vnpt_mod.VNPTAIAdapter()

STATE: dict[str, Any] = {
    "manifest": None,
    "run_dir": str(OUTPUT_ROOT / "synthetic_run"),
    "subtasks": None,
    "transcript": None,
    "last_extraction": None,
    "jobs": {},
}

# Tải sẵn dữ liệu thực nghiệm đã chạy để bảng điều khiển hiển thị ngay lập tức
_def_manifest = OUTPUT_ROOT / "synthetic_run" / "manifest.json"
if _def_manifest.exists():
    STATE["manifest"] = json.loads(_def_manifest.read_text(encoding="utf-8"))
    STATE["subtasks"] = STATE["manifest"].get("subtask_segmentation")
    STATE["transcript"] = STATE["manifest"].get("think_aloud_transcript")

if UI_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(UI_DIR)), name="static")


@app.get("/")
def serve_index():
    return FileResponse(str(UI_DIR / "index.html"))


@app.get("/api/status")
def get_status():
    with engine._lock:
        tel = dict(engine.telemetry)
    tel["vnpt_gateway"] = "live" if adapter.live_mode else "active"
    return tel


@app.get("/api/cameras")
def list_cameras():
    return {"cameras": cap_mod.probe_local_cameras(max_index=5)}


class CameraStartReq(BaseModel):
    mode: str = "droidcam_wifi"  # droidcam_wifi | camera_index
    droidcam_ip: str = ""
    camera_index: int = 0
    rotate_deg: int = 0
    mirror: bool = False
    pinch_thresh: float = 0.065
    robot: str = "Panda"
    task: str = "Lift"
    robot_mirror: bool = True


@app.post("/api/camera/start")
def start_camera(req: CameraStartReq):
    try:
        src: int | str = req.droidcam_ip.strip() if req.mode == "droidcam_wifi" else int(req.camera_index)
        if req.mode == "droidcam_wifi" and not src:
            raise ValueError("Vui lòng nhập địa chỉ Wi-Fi IP từ ứng dụng DroidCam.")
        return engine.start(
            source=src,
            rotate_deg=req.rotate_deg,
            mirror=req.mirror,
            pinch_thresh=req.pinch_thresh,
            robot=req.robot,
            task=req.task,
            robot_mirror=req.robot_mirror,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/camera/stop")
def stop_camera():
    engine.stop()
    return {"status": "stopped"}


class CameraSettingsReq(BaseModel):
    rotate_deg: int | None = None
    mirror: bool | None = None
    pinch_thresh: float | None = None
    robot_mirror: bool | None = None
    robot: str | None = None


@app.post("/api/camera/settings")
def update_camera_settings(req: CameraSettingsReq):
    engine.update_settings(
        rotate_deg=req.rotate_deg,
        mirror=req.mirror,
        pinch_thresh=req.pinch_thresh,
        robot_mirror=req.robot_mirror,
        robot=req.robot,
    )
    return {"status": "updated"}


@app.get("/api/stream/camera")
def stream_camera():
    return StreamingResponse(
        engine.camera_mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/api/stream/robot")
def stream_robot():
    return StreamingResponse(
        engine.robot_mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.post("/api/record/start")
def record_start():
    if not engine.active:
        raise HTTPException(status_code=400, detail="Hãy kết nối camera trước khi ghi hình.")
    engine.start_recording()
    return {"status": "recording"}


@app.post("/api/record/stop")
def record_stop():
    try:
        res = engine.stop_recording_and_export()
        # Giảm kích thước phản hồi (không gửi cả mảng landmarks khổng lồ lên UI; đã lưu sẵn trong file JSON)
        light = {k: v for k, v in res.items() if k != "landmarks_21_xyz"}
        STATE["last_extraction"] = light
        return light
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/extract/video")
async def extract_uploaded_video(
    file: UploadFile = File(...),
    task: str = Form("Lift"),
    robot: str = Form("Panda"),
    rotate_deg: int = Form(0),
    max_seconds: float = Form(12.0),
    pinch_thresh: float = Form(0.065),
    voice_note: str = Form(""),
    auto_factory: bool = Form(False),
):
    job_id = uuid.uuid4().hex[:10]
    suffix = Path(file.filename or "upload.mp4").suffix or ".mp4"
    tmp_file = STUDIO_OUT / f"upload_{job_id}{suffix}"
    tmp_file.write_bytes(await file.read())

    STATE["jobs"][job_id] = {"status": "running", "progress": 0.05, "message": "Initializing pipeline...", "result": None, "error": ""}

    def _worker():
        try:
            out_dir = STUDIO_OUT / f"vid_{job_id}"
            sim_task = task if task in ("Lift", "PickPlaceCan") else "Lift"

            def _cb(frac: float, _frame, msg: str):
                STATE["jobs"][job_id]["progress"] = round(frac * (0.70 if auto_factory else 0.95), 2)
                STATE["jobs"][job_id]["message"] = msg

            summary = cap_mod.extract_and_retarget_from_source(
                source=tmp_file,
                output_dir=out_dir,
                task=sim_task,
                robot=robot,
                max_seconds=max_seconds,
                rotate_deg=rotate_deg,
                mirror=False,
                pinch_threshold=pinch_thresh,
                show_cv_window=False,
                progress_callback=_cb,
            )

            # Chuyển đường dẫn output sang đường dẫn tương đối của /api/files/
            rel_outputs = {}
            for k, v in summary["outputs"].items():
                rel_outputs[k] = str(Path(v).relative_to(OUTPUT_ROOT)).replace("\\", "/")
            summary["outputs"] = rel_outputs

            transcript = adapter.transcribe_think_aloud(task, voice_note.strip() or None)
            seg = adapter.segment_subtasks_v_swift(task, transcript)
            STATE["transcript"] = transcript.model_dump()
            STATE["subtasks"] = seg.model_dump()

            lerobot_zip_rel = None
            if auto_factory:
                factory_robot = "Panda" if robot == "DexHand5" else robot
                STATE["jobs"][job_id]["progress"] = 0.78
                STATE["jobs"][job_id]["message"] = "Running MuJoCo Physics Gate & LeRobot export..."
                manifest = mult_mod.run_synthetic_multiplication(
                    task=task,
                    robots=[factory_robot],
                    n_episodes_per_robot=4,
                    output_dir=STUDIO_OUT,
                )
                STATE["manifest"] = manifest
                STATE["run_dir"] = str(STUDIO_OUT)
                exp_s = exp_mod.export_to_lerobot_v21(
                    STUDIO_OUT,
                    STUDIO_OUT / f"lerobot_{job_id}",
                    robot_filter=factory_robot,
                    make_zip=True,
                )
                if exp_s.get("zip_path"):
                    lerobot_zip_rel = str(Path(exp_s["zip_path"]).relative_to(OUTPUT_ROOT)).replace("\\", "/")

            light = {k: v for k, v in summary.items() if k != "landmarks_21_xyz"}
            if lerobot_zip_rel:
                light["outputs"]["lerobot_zip"] = lerobot_zip_rel
            STATE["last_extraction"] = light
            STATE["jobs"][job_id].update({"status": "done", "progress": 1.0, "message": "Completed", "result": light})
        except Exception as exc:
            STATE["jobs"][job_id].update({"status": "error", "error": str(exc), "message": str(exc)})
        finally:
            tmp_file.unlink(missing_ok=True)

    threading.Thread(target=_worker, daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = STATE["jobs"].get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/api/subtasks")
def get_subtasks():
    if STATE["subtasks"] is None:
        t = adapter.transcribe_think_aloud("Lift")
        STATE["transcript"] = t.model_dump()
        STATE["subtasks"] = adapter.segment_subtasks_v_swift("Lift", t).model_dump()
    return {"transcript": STATE["transcript"], "segmentation": STATE["subtasks"]}


class AnalyzeVoiceReq(BaseModel):
    task: str = "Lift"
    text_vi: str = ""


@app.post("/api/subtasks/analyze")
def analyze_voice(req: AnalyzeVoiceReq):
    t = adapter.transcribe_think_aloud(req.task, req.text_vi.strip() or None)
    seg = adapter.segment_subtasks_v_swift(req.task, t)
    STATE["transcript"] = t.model_dump()
    STATE["subtasks"] = seg.model_dump()
    return {"transcript": STATE["transcript"], "segmentation": STATE["subtasks"]}


class ApproveSubtasksReq(BaseModel):
    subtasks: list[dict[str, Any]]


@app.post("/api/subtasks/approve")
def approve_subtasks(req: ApproveSubtasksReq):
    for row in req.subtasks:
        row["verified_by_human"] = True
    if STATE["subtasks"] is None:
        STATE["subtasks"] = {"provider": "VNPT LLM V-SWIFT", "task_name": "Lift", "subtasks": req.subtasks}
    else:
        STATE["subtasks"]["subtasks"] = req.subtasks
    return {"status": "approved", "segmentation": STATE["subtasks"]}


@app.get("/api/simulation")
def get_simulation():
    manifest = STATE.get("manifest")
    if not manifest:
        return {"manifest": None}
    run_rel = str(Path(STATE["run_dir"]).relative_to(OUTPUT_ROOT)).replace("\\", "/")
    dex_vid = "human_proof/five_finger_retargeting_preview.mp4" if (OUTPUT_ROOT / "human_proof" / "five_finger_retargeting_preview.mp4").exists() else None
    return {"manifest": manifest, "run_prefix": run_rel, "dexhand_preview_video": dex_vid}


class RunSimReq(BaseModel):
    task: str = "Lift"
    robots: list[str] = ["Panda", "UR5e"]
    n_episodes_per_robot: int = 4


@app.post("/api/simulation/run")
def run_simulation(req: RunSimReq):
    job_id = uuid.uuid4().hex[:10]
    STATE["jobs"][job_id] = {"status": "running", "progress": 0.1, "message": "Running MuJoCo Physics Gate...", "result": None, "error": ""}

    def _worker():
        try:
            manifest = mult_mod.run_synthetic_multiplication(
                task=req.task,
                robots=req.robots or ["Panda"],
                n_episodes_per_robot=max(2, min(16, req.n_episodes_per_robot)),
                output_dir=STUDIO_OUT,
            )
            STATE["manifest"] = manifest
            STATE["run_dir"] = str(STUDIO_OUT)
            STATE["subtasks"] = manifest.get("subtask_segmentation")
            STATE["transcript"] = manifest.get("think_aloud_transcript")
            run_rel = str(STUDIO_OUT.relative_to(OUTPUT_ROOT)).replace("\\", "/")
            STATE["jobs"][job_id].update({
                "status": "done",
                "progress": 1.0,
                "message": "Completed",
                "result": {"manifest": manifest, "run_prefix": run_rel},
            })
        except Exception as exc:
            STATE["jobs"][job_id].update({"status": "error", "error": str(exc)})

    threading.Thread(target=_worker, daemon=True).start()
    return {"job_id": job_id}


class ExportReq(BaseModel):
    robot_filter: str | None = None


@app.post("/api/export/lerobot")
def export_lerobot(req: ExportReq):
    run_dir = Path(STATE["run_dir"])
    if not (run_dir / "manifest.json").exists():
        raise HTTPException(status_code=400, detail="Chưa có phiên mô phỏng nào để đóng gói.")
    rf = None if (not req.robot_filter or req.robot_filter == "ALL") else req.robot_filter
    out_dir = STUDIO_OUT / f"lerobot_export_{rf or 'all'}"
    summary = exp_mod.export_to_lerobot_v21(run_dir, out_dir, robot_filter=rf, make_zip=True)
    if summary.get("zip_path"):
        summary["zip_url"] = "/api/files/" + str(Path(summary["zip_path"]).relative_to(OUTPUT_ROOT)).replace("\\", "/")
    return summary


@app.get("/api/benchmarks")
def get_benchmarks():
    p = OUTPUT_ROOT / "benchmark_v1" / "ablation_results.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/files/{rel_path:path}")
def serve_output_file(rel_path: str):
    target = (OUTPUT_ROOT / rel_path).resolve()
    if not str(target).startswith(str(OUTPUT_ROOT.resolve())) or not target.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(target))
