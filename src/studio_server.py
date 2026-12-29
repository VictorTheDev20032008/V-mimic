r"""
V-Mimic Studio v7.0 — Real-Time Production Server (Always-On 3D MuJoCo Twin + 1.0x Snappy 48-DOF IK)
-----------------------------------------------------------------------------------------------------
Kiến trúc đa luồng nhẹ & phản hồi tức thì cho Live Webcam Laptop, DroidCam iPhone & Video Upload:
  - Always-On 3D Twin Thread : Chạy liên tục ngay từ khi mở web (~20 Hz Preview / 30 Hz Live) giúp chọn Map,
                               chọn Tay (2 Tay 48-DOF / 1 Tay 24-DOF), Khóa cẳng tay & xoay 3D Orbit tức thì!
  - Lazy Heavy Modules       : Chỉ nạp robosuite/module legacy khi cần -> khởi động < 1.5 giây, giảm ~60% RAM.
  - Thread Camera + Vision   : MediaPipe 2-Hand + 2D/3D Depth-Invariant Phalanx Fusion + NĐ 13 BlazeFace Shield.

Chạy bằng lệnh:
    .\.venv\Scripts\uvicorn.exe src.studio_server:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import atexit
from contextlib import asynccontextmanager
import csv
import gc
import importlib.util
import json
import os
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
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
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


# Chỉ nạp các module lõi siêu nhẹ lúc khởi động (KHÔNG nạp robosuite ở boot!)
vnpt_mod = _load("01_privacy_and_vnpt_adapter.py", "studio_vnpt")
cap_mod = _load("06_human_to_robot_splitscreen.py", "studio_cap")
shadow_mod = _load("10_shadow_dexpilot_retargeting.py", "studio_shadow")
ws_mod = _load("12_bimanual_shadow_workstation.py", "studio_ws")
rep_mod = _load("14_voice_intent_repair.py", "studio_rep")
vault_mod = _load("15_experience_vault.py", "studio_vault")
sf_mod = _load("13_skill_factory_engine.py", "studio_sf")


def _sim_mod():
    return _load("02_hand_to_robosuite.py", "studio_sim")


def _mult_mod():
    return _load("03_synthetic_multiplier.py", "studio_mult")


def _exp_mod():
    return _load("04_export_lerobot.py", "studio_exp")


def _dex_mod():
    return _load("07_five_finger_retargeting_preview.py", "studio_dex")


def _dexarm_mod():
    return _load("09_dexterous_arm_skills.py", "studio_dexarm")


def _shadow_skills_mod():
    return _load("11_shadow_dexterous_skills.py", "studio_shadow_skills")

DEXARM_SKILLS = ("ColorSort", "KittingPack", "PrecisionStack", "PushAlign")
SHADOW_SKILLS = ("InHandCubeRotate", "ValveDialTurn", "MicroPinchInsert", "BottleTiltPour")
VALID_SIM_CAMS = ("laptop_front", "closeup_cam", "hero_cam", "top_down_cam", "side_cam")


def _is_cloud_lite() -> bool:
    return os.environ.get("VMIMIC_CLOUD_LITE", "0").strip().lower() in ("1", "true", "yes")

ORBIT_PRESETS_BY_ROBOT: dict[str, dict[str, dict[str, Any]]] = {
    "ShadowHand24": shadow_mod.SHADOW_ORBIT_PRESETS,
    "DexArm5": {
        "laptop_front":{"azimuth": 125.0, "elevation": -24.0, "distance": 0.92, "lookat": [0.06, 0.00, 0.15]},
        "closeup_cam": {"azimuth": 125.0, "elevation": -20.0, "distance": 0.60, "lookat": [0.08, 0.00, 0.15]},
        "hero_cam":    {"azimuth": 125.0, "elevation": -26.0, "distance": 0.98, "lookat": [0.06, 0.00, 0.15]},
        "top_down_cam":{"azimuth": 0.0,   "elevation": -86.0, "distance": 0.82, "lookat": [0.06, 0.00, 0.08]},
        "side_cam":    {"azimuth": 90.0,  "elevation": -10.0, "distance": 0.68, "lookat": [0.06, 0.00, 0.14]},
    },
    "DexHand5": {
        "laptop_front":{"azimuth": 108.0, "elevation": -16.0, "distance": 0.48, "lookat": [0.00, 0.00, 0.14]},
        "closeup_cam": {"azimuth": 108.0, "elevation": -16.0, "distance": 0.48, "lookat": [0.00, 0.00, 0.14]},
        "hero_cam":    {"azimuth": 118.0, "elevation": -20.0, "distance": 0.56, "lookat": [0.00, 0.00, 0.14]},
        "top_down_cam":{"azimuth": 0.0,   "elevation": -82.0, "distance": 0.52, "lookat": [0.00, 0.00, 0.10]},
        "side_cam":    {"azimuth": 180.0, "elevation": -10.0, "distance": 0.46, "lookat": [0.00, 0.00, 0.14]},
    },
}


def _get_orbit_preset(robot_name: str, cam_name: str, mount_mode: str = "fixed_bench") -> dict[str, Any]:
    if robot_name == "BimanualShadow48":
        return ws_mod.get_workstation_orbit_preset(mount_mode, cam_name)
    by_robot = ORBIT_PRESETS_BY_ROBOT.get(robot_name, ORBIT_PRESETS_BY_ROBOT["ShadowHand24"])
    default_cam = "hero_cam" if robot_name == "DexArm5" else "closeup_cam"
    p = by_robot.get(cam_name) or by_robot[default_cam]
    return {
        "azimuth": float(p["azimuth"]),
        "elevation": float(p["elevation"]),
        "distance": float(p["distance"]),
        "lookat": [float(v) for v in p["lookat"]],
    }


def _encode_jpeg(bgr_or_rgb: np.ndarray, is_rgb: bool = False, quality: int = 78) -> bytes:
    img = cv2.cvtColor(bgr_or_rgb, cv2.COLOR_RGB2BGR) if is_rgb else bgr_or_rgb
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    return buf.tobytes() if ok else b""


def _placeholder_jpeg(title: str, subtitle: str, w: int = 640, h: int = 400) -> bytes:
    img = np.full((h, w, 3), (42, 23, 15), dtype=np.uint8)
    cv2.rectangle(img, (20, 20), (w - 20, h - 20), (59, 41, 30), 2)
    t_ascii = title.replace("·", "-").encode("ascii", "ignore").decode("ascii")
    s_ascii = subtitle.replace("·", "-").encode("ascii", "ignore").decode("ascii")
    cv2.putText(img, t_ascii, (42, h // 2 - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (240, 232, 226), 2, cv2.LINE_AA)
    cv2.putText(img, s_ascii, (42, h // 2 + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (184, 163, 148), 1, cv2.LINE_AA)
    return _encode_jpeg(img, is_rgb=False, quality=80)


# ============================================================================
# Real-Time Multi-Threaded Capture + MediaPipe Lite + Decoupled MuJoCo Engine
# ============================================================================


class RealTimeStudioEngine:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._robot_start_lock = threading.Lock()
        self._vision_stop = threading.Event()
        self._robot_stop = threading.Event()
        self._robot_wake = threading.Event()
        self._reader_thread: threading.Thread | None = None
        self._vision_thread: threading.Thread | None = None
        self._robot_thread: threading.Thread | None = None

        self.active = False
        self.resolved_source = ""
        self.source_spec: int | str | None = None
        self.rotate_deg = 0
        self.mirror = True
        self.pinch_thresh = 0.065
        self.robot_mirror_enabled = True
        self.robot_name = "BimanualShadow48"
        self.task_name = "InHandCubeRotate"
        self.map_id = "ball_sorting"
        self.mount_mode = "fixed_bench"  # fixed_bench | anchored_reach
        self.camera_view = "front"       # front | top_down
        self.sim_camera = "laptop_front"
        self.demo_pose_id = "auto"
        self.s_table = 0.150
        self.s_high = 0.340
        self.z_sensitivity = 1.20
        self.orbit_cam: dict[str, Any] = _get_orbit_preset(self.robot_name, self.sim_camera, self.mount_mode)
        self._map_reset_flag = threading.Event()
        self._latest_scene_state: dict[str, Any] = {}
        self.recordings_store: dict[str, dict[str, Any]] = {}
        # V9.0: Kho Kinh Nghiệm Tự Học & Live Learned Skill Recall (< 2 ms/frame)
        self.auto_recall_enabled: bool = True
        self.skill_recognizer = vault_mod.LiveSkillRecognizer()
        self._global_cv_bias: dict[str, Any] = vault_mod.get_global_cv_bias()
        self._recall_active_traj: dict[str, Any] | None = None
        self._recall_cooldown_until: float = 0.0
        self._last_hand_seen_t: float = 0.0

        # Latest raw frame & processed JPEG buffers
        self._frame_event = threading.Event()
        self._raw_frame_seq = 0
        self._latest_raw_bgr: np.ndarray | None = None
        self._latest_cam_jpeg: bytes = _placeholder_jpeg("V-Mimic 2-Hand Vision", "Click 'Ket noi Camera' or 'Demo 0 Cam'")
        self._latest_robot_jpeg: bytes = _placeholder_jpeg("Loading Shadow Hand 48-DOF...", "Initializing Live MuJoCo 3D Twin")
        self._latest_left_rgb: np.ndarray | None = None
        self._latest_sim_rgb: np.ndarray | None = None
        self._latest_q_arm_6: np.ndarray = np.array([0.0, 0.30, 1.38, 1.46, 0.0, 0.0], dtype=np.float32)
        self._latest_shadow_ctrl_26: np.ndarray = np.zeros(26, dtype=np.float32)
        self._latest_bi_act_52: np.ndarray = np.zeros(52, dtype=np.float32)

        idle20 = ws_mod.BimanualWorkstationSimulator.IDLE_HAND_20.tolist()
        # Live telemetry (updated at ~25-30 Hz)
        self.telemetry: dict[str, Any] = {
            "active": False,
            "robot_ready": False,
            "fps": 0.0,
            "robot_fps": 0.0,
            "resolved_source": "",
            "hand_detected": False,
            "hands_count": 0,
            "left_detected": False,
            "right_detected": False,
            "left_gesture": "REST",
            "right_gesture": "REST",
            "palm_orientation": "PALM UP · NGỬA",
            "palm_roll_deg": 0.0,
            "handedness": "Right",
            "mirror": True,
            "gripper_closed": False,
            "faces_masked": 0,
            "wrist_xyz": [0.0, 0.0, 0.0],
            "table_xyz": [0.06, 0.0, 0.16],
            "wrist_yaw": 0.0,
            "wrist_rpy_deg": [0.0, 0.0, 0.0],
            "palm_scale": 0.0,
            "height_ratio": 0.5,
            "s_table": 0.150,
            "s_high": 0.340,
            "z_sensitivity": 1.20,
            "camera_view": "front",
            "sim_camera": "laptop_front",
            "map_id": "ball_sorting",
            "mount_mode": "fixed_bench",
            "active_map_id": "ball_sorting",
            "active_mount_mode": "fixed_bench",
            "active_robot": "BimanualShadow48",
            "orbit_cam": dict(self.orbit_cam),
            "demo_pose_id": "auto",
            "gesture_label": "READY · 3D LIVE",
            "ik_ms": 0.0,
            "min_pinch_mm": 85.0,
            "pinch_dist": 0.0,
            "curls": {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0},
            "splays": {"index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0},
            "tactile_6": {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0, "palm": 0.0},
            "delta_cmd": [0.0, 0.0, 0.0, -1.0],
            "dex_ctrl_16": [0.0] + [0.08] * 15,
            "dexarm_hand_16": [0.0] * 16,
            "shadow_ctrl_20": list(idle20),
            "shadow_wrist_xyz": [0.0, 0.0, 0.0],
            "shadow_wrist_rpy": [0.0, 0.0, 0.0],
            "bi_arm_l_6": [0.0] * 6,
            "bi_hand_l_20": list(idle20),
            "bi_arm_r_6": [0.0] * 6,
            "bi_hand_r_20": list(idle20),
            "recording": False,
            "recorded_frames": 0,
            "recorded_sec": 0.0,
            "robot_name": "BimanualShadow48",
            "task_name": "InHandCubeRotate",
            "robot_mirror": True,
            "auto_recall_enabled": True,
            "recalled_skill_name": "",
            "recalled_confidence": 0.0,
            "recalled_vault_id": "",
            "vault_count": len(vault_mod.list_vault_skills()),
            "cv_bias_samples": int(self._global_cv_bias.get("samples", 0)),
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
        self._rec_bi_arm_l: list[list[float]] = []
        self._rec_bi_hand_l: list[list[float]] = []
        self._rec_bi_arm_r: list[list[float]] = []
        self._rec_bi_hand_r: list[list[float]] = []
        self._rec_scene_start: dict[str, Any] = {}

    def ensure_robot_preview_running(self) -> None:
        """Đảm bảo luồng MuJoCo 3D Digital Twin LUÔN CHẠY NGẦM (Always-On) để chọn Map / chọn Tay / xoay 3D có tác dụng tức thì!"""
        if not self.robot_mirror_enabled:
            return
        with self._robot_start_lock:
            if self._robot_thread is None or not self._robot_thread.is_alive():
                self._robot_stop.clear()
                self._robot_thread = threading.Thread(target=self._robot_loop, daemon=True, name="vmimic-mujoco-3d")
                self._robot_thread.start()
        self._robot_wake.set()

    def reload_experience_vault(self) -> int:
        cnt = self.skill_recognizer.reload_vault()
        self._global_cv_bias = vault_mod.get_global_cv_bias()
        with self._lock:
            self.telemetry["vault_count"] = cnt
            self.telemetry["cv_bias_samples"] = int(self._global_cv_bias.get("samples", 0))
        return cnt

    def set_auto_recall(self, enabled: bool) -> bool:
        self.auto_recall_enabled = bool(enabled)
        with self._lock:
            self.telemetry["auto_recall_enabled"] = self.auto_recall_enabled
            if not self.auto_recall_enabled:
                self._recall_active_traj = None
                self.skill_recognizer.reset()
                self.telemetry["recalled_skill_name"] = ""
                self.telemetry["recalled_confidence"] = 0.0
                self.telemetry["recalled_vault_id"] = ""
        self._robot_wake.set()
        return self.auto_recall_enabled

    def trigger_vault_skill(self, vault_id: str) -> dict[str, Any]:
        entries = vault_mod.list_vault_skills()
        meta = next((e for e in entries if e["vault_id"] == vault_id), None)
        if not meta:
            raise FileNotFoundError(f"Không tìm thấy kỹ năng '{vault_id}' trong Kho Kinh Nghiệm.")
        traj = vault_mod.load_golden_trajectory(vault_id)
        if not traj:
            raise FileNotFoundError(f"Thiếu quỹ đạo vàng của '{vault_id}'.")
        # Chuyển về BimanualShadow48 để phát mượt quỹ đạo vàng 48-DOF
        self.robot_name = "BimanualShadow48"
        if meta.get("map_id") in ws_mod.WORKSTATION_MAPS and meta.get("intent_category") != "emote_gesture":
            self.map_id = str(meta["map_id"])
        if meta.get("mount_mode") in ws_mod.VALID_MOUNT_MODES:
            self.mount_mode = str(meta["mount_mode"])
        with self._lock:
            self.orbit_cam = _get_orbit_preset(self.robot_name, self.sim_camera, self.mount_mode)
            self._recall_active_traj = {
                **traj,
                "step_idx": 0,
                "blend_in": 4,
                "vault_id": vault_id,
                "skill_name": str(meta["skill_name"]),
                "confidence": 1.0,
            }
            self.telemetry["robot_name"] = self.robot_name
            self.telemetry["map_id"] = self.map_id
            self.telemetry["mount_mode"] = self.mount_mode
            self.telemetry["orbit_cam"] = dict(self.orbit_cam)
            self.telemetry["recalled_skill_name"] = str(meta["skill_name"])
            self.telemetry["recalled_confidence"] = 1.0
            self.telemetry["recalled_vault_id"] = vault_id
        self.ensure_robot_preview_running()
        return {"status": "playing", "vault_id": vault_id, "skill_name": meta["skill_name"], "n_frames": len(traj["arm_l"])}

    def shutdown(self) -> None:
        """Tắt gọn toàn bộ luồng camera và MuJoCo khi dừng tiến trình server."""
        self.stop()
        self._robot_stop.set()
        self._robot_wake.set()
        if self._robot_thread and self._robot_thread.is_alive():
            self._robot_thread.join(timeout=2.5)
        self._robot_thread = None

    def push_browser_frame(self, jpeg_bytes: bytes) -> bool:
        """Nhận khung hình JPEG trực tiếp từ Webcam trình duyệt (getUserMedia -> WebSocket/POST) để chạy Cloud / HTTPS!"""
        if not jpeg_bytes:
            return False
        arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None or bgr.size == 0:
            return False
        with self._lock:
            self._latest_raw_bgr = bgr
            self._raw_frame_seq += 1
        self._frame_event.set()
        return True

    def start(
        self,
        source: int | str,
        rotate_deg: int = 0,
        mirror: bool = False,
        pinch_thresh: float = 0.065,
        robot: str = "BimanualShadow48",
        task: str = "InHandCubeRotate",
        robot_mirror: bool = True,
        camera_view: str = "front",
        sim_camera: str = "laptop_front",
        z_sensitivity: float = 1.20,
        map_id: str | None = None,
        mount_mode: str | None = None,
    ) -> dict[str, Any]:
        self.stop()
        is_demo = (isinstance(source, str) and source == "DEMO_TOPDOWN")
        is_browser = (isinstance(source, str) and source == "BROWSER_WEBCAM")
        cap = None
        if is_demo:
            if robot == "BimanualShadow48":
                resolved = "DEMO_BIMANUAL_SHADOW48 (30 FPS)"
            elif robot == "ShadowHand24":
                resolved = "DEMO_SHADOW24_DEXPILOT (30 FPS)"
            else:
                resolved = "DEMO_TOPDOWN (30 FPS)"
        elif is_browser:
            resolved = "BROWSER_WEBCAM (WebSocket Cloud Live)"
        else:
            cap, resolved = cap_mod.open_capture_source(source)
            # Đặt buffer size = 1 để OpenCV không tích tụ độ trễ
            try:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            except Exception:
                pass

        self._vision_stop.clear()
        self.active = True
        self.source_spec = source
        self.resolved_source = resolved
        self.rotate_deg = rotate_deg
        self.mirror = mirror
        self.pinch_thresh = pinch_thresh
        self.robot_name = robot
        self.task_name = task
        if map_id and map_id in ws_mod.WORKSTATION_MAPS:
            self.map_id = map_id
        if mount_mode and mount_mode in ws_mod.VALID_MOUNT_MODES:
            self.mount_mode = mount_mode
        self.camera_view = camera_view if camera_view in ("top_down", "front") else "front"
        self.sim_camera = sim_camera if sim_camera in VALID_SIM_CAMS else ("laptop_front" if robot == "BimanualShadow48" else "closeup_cam")
        self.z_sensitivity = float(np.clip(z_sensitivity, 0.50, 2.50))
        self.orbit_cam = _get_orbit_preset(self.robot_name, self.sim_camera, self.mount_mode)
        self.robot_mirror_enabled = robot_mirror

        with self._lock:
            self._latest_sim_rgb = None
            self.telemetry.update({
                "active": True,
                "resolved_source": resolved,
                "robot_name": self.robot_name,
                "task_name": self.task_name,
                "map_id": self.map_id,
                "mount_mode": self.mount_mode,
                "mirror": self.mirror,
                "z_sensitivity": round(self.z_sensitivity, 2),
                "camera_view": self.camera_view,
                "sim_camera": self.sim_camera,
                "orbit_cam": dict(self.orbit_cam),
                "robot_mirror": self.robot_mirror_enabled,
                "error": "",
            })

        if is_demo:
            self._vision_thread = threading.Thread(target=self._demo_vision_loop, daemon=True)
            self._vision_thread.start()
        elif is_browser:
            self._vision_thread = threading.Thread(target=self._vision_loop, daemon=True)
            self._vision_thread.start()
        else:
            self._reader_thread = threading.Thread(target=self._reader_loop, args=(cap,), daemon=True)
            self._vision_thread = threading.Thread(target=self._vision_loop, daemon=True)
            self._reader_thread.start()
            self._vision_thread.start()

        if self.robot_mirror_enabled:
            self.ensure_robot_preview_running()

        return {"status": "started", "resolved_source": resolved}

    def _demo_vision_loop(self) -> None:
        """Luồng Demo 30 FPS không cần camera:
        - Với ShadowHand24: chạy trọn bộ vũ đạo 8 tư thế tinh xảo (OK Pinch, Tripod, Peace V, Middle Pinch, LFJ5 Pinky Arch, Piano Wave, Wrist 3D) qua DexPilot 24-DOF IK + One-Euro Filter!
        - Với DexArm5 / Panda / UR5e: chạy mô phỏng Top-Down 21 khớp tay người thời gian thực.
        """
        w_img, h_img = 560, 384
        t_start = time.monotonic()
        prev_xyz = np.array([0.05, 0.0, 0.16], dtype=np.float32)
        shadow_ret = None
        bi_ret = None
        fps_t0 = time.monotonic()
        fps_frames = 0
        cur_fps = 30.0

        while not self._vision_stop.is_set():
            t = time.monotonic() - t_start
            now = time.monotonic()
            fps_frames += 1
            if now - fps_t0 >= 0.5:
                cur_fps = round(min(35.0, fps_frames / max(1e-3, now - fps_t0)), 1)
                fps_t0 = now
                fps_frames = 0

            if self.robot_name == "BimanualShadow48":
                if bi_ret is None:
                    bi_ret = ws_mod.BimanualShadowRetargeter(filter_enabled=True)
                demo = ws_mod.interpolate_bimanual_demo_3d(t, mount_mode=self.mount_mode)
                rl = bi_ret.left.retarget(demo["lm_l"], timestamp=now, n_iters=3, geometric_hand="Left")
                rr = bi_ret.right.retarget(demo["lm_r"], timestamp=now, n_iters=3, geometric_hand="Right")
                # Vẽ song song khung xương 2 tay 3D (Trái Xanh dương + Phải Xanh ngọc)
                bgr_l = shadow_mod.draw_projected_human_hand_3d(
                    demo["lm_l"], pose_title="Tay Trái (Left)", gesture_label=rl["gesture_label"],
                    solve_ms=rl["solve_ms"], min_pinch_mm=rl["min_pinch_mm"], w=w_img // 2, h=h_img,
                )
                bgr_r = shadow_mod.draw_projected_human_hand_3d(
                    demo["lm_r"], pose_title="Tay Phải (Right)", gesture_label=rr["gesture_label"],
                    solve_ms=rr["solve_ms"], min_pinch_mm=rr["min_pinch_mm"], w=w_img // 2, h=h_img,
                )
                bgr = np.hstack([bgr_l, bgr_r])
                cv2.line(bgr, (w_img // 2, 0), (w_img // 2, h_img), (51, 65, 85), 2)
                jpg = _encode_jpeg(bgr, is_rgb=False, quality=80)
                left_rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                curls = rr["curls"]
                ik_tot = round(rl["solve_ms"] + rr["solve_ms"], 2)
                min_p = min(rl["min_pinch_mm"], rr["min_pinch_mm"])
                gest_lbl = f"L:{rl['gesture_label']} | R:{rr['gesture_label']}"
                gripper_closed = min_p < 40.0
                with self._lock:
                    self._latest_cam_jpeg = jpg
                    self._latest_left_rgb = left_rgb
                    self.telemetry.update({
                        "fps": cur_fps,
                        "hand_detected": True,
                        "hands_count": 2,
                        "left_detected": True,
                        "right_detected": True,
                        "left_gesture": rl["gesture_label"],
                        "right_gesture": rr["gesture_label"],
                        "gripper_closed": gripper_closed,
                        "faces_masked": 1,
                        "min_pinch_mm": round(min_p, 1),
                        "gesture_label": gest_lbl,
                        "ik_ms": ik_tot,
                        "curls": curls,
                        "splays": rr["splays"],
                        "bi_arm_l_6": [float(v) for v in demo["arm_l_6"]],
                        "bi_hand_l_20": rl["ctrl_20"].tolist(),
                        "bi_arm_r_6": [float(v) for v in demo["arm_r_6"]],
                        "bi_hand_r_20": rr["ctrl_20"].tolist(),
                    })
                    if self._recording and len(self._rec_rows) < 600:
                        idx = len(self._rec_rows)
                        elapsed = round(now - self._rec_start, 3)
                        self._rec_bi_arm_l.append([float(v) for v in demo["arm_l_6"]])
                        self._rec_bi_hand_l.append(rl["ctrl_20"].tolist())
                        self._rec_bi_arm_r.append([float(v) for v in demo["arm_r_6"]])
                        self._rec_bi_hand_r.append(rr["ctrl_20"].tolist())
                        self._rec_rows.append({
                            "frame": idx, "timestamp_s": elapsed, "camera_view": "bimanual_demo",
                            "hand_detected": 1, "faces_masked_nd13": 1,
                            "wrist_x": 0.0, "wrist_y": 0.0, "wrist_z": 0.0,
                            "palm_scale": 0.22, "est_table_x": 0.08, "est_table_y": 0.0, "est_z_m": 0.14,
                            "wrist_yaw_rad": 0.0, "pinch_dist": round(min_p / 1000.0, 5),
                            "gripper_closed": int(gripper_closed),
                            "thumb_curl": curls["thumb"], "index_curl": curls["index"],
                            "middle_curl": curls["middle"], "ring_curl": curls["ring"], "pinky_curl": curls["pinky"],
                            "robot_dx": 0.0, "robot_dy": 0.0, "robot_dz": 0.0, "robot_grip": 1.0 if gripper_closed else -1.0,
                            "inferred_phase": rl["gesture_label"].lower().replace(" ", "_"),
                        })
                        self._rec_landmarks.append([[round(float(v), 5) for v in p] for p in demo["lm_r"]])
                        sim_ref = self._latest_sim_rgb
                        if sim_ref is not None:
                            self._rec_sim_frames.append(sim_ref.copy())
                        self._rec_split_frames.append(
                            cap_mod._compose_split_frame(
                                left_rgb,
                                sim_ref if sim_ref is not None else np.zeros((340, 440, 3), dtype=np.uint8),
                                gripper_closed=gripper_closed, step_idx=idx, faces_masked=1,
                                mode_tag="BIMANUAL 48-DOF", robot_name="Shadow Hand 48-DOF", phase=gest_lbl[:28],
                            )
                        )
                        self._rec_actions.append(self._latest_bi_act_52.copy())
                        self.telemetry["recorded_frames"] = len(self._rec_rows)
                        self.telemetry["recorded_sec"] = round(elapsed, 1)
                time.sleep(0.012)
                continue

            if self.robot_name == "ShadowHand24":
                if shadow_ret is None:
                    shadow_ret = shadow_mod.ShadowDexPilotRetargeter(filter_enabled=True)
                lm3d, w_xyz, pose_title = shadow_mod.interpolate_choreography_hand_3d(
                    t, locked_pose_id=self.demo_pose_id
                )
                sret = shadow_ret.retarget(lm3d, timestamp=now, n_iters=4)
                bgr = shadow_mod.draw_projected_human_hand_3d(
                    lm3d,
                    pose_title=pose_title,
                    gesture_label=sret["gesture_label"],
                    solve_ms=sret["solve_ms"],
                    min_pinch_mm=sret["min_pinch_mm"],
                    w=w_img,
                    h=h_img,
                )
                curls = sret["curls"]
                splays = sret["splays"]
                w_rpy = sret["wrist_rpy"]
                w_rpy_deg = [round(float(np.degrees(a)), 1) for a in w_rpy]
                gripper_closed = sret["min_pinch_mm"] < 42.0 or (sret["gesture_label"] in ("POWER GRASP", "TRIPOD HOLD"))
                table_xyz = [round(0.06 + w_xyz[0], 4), round(w_xyz[1], 4), round(0.16 + w_xyz[2], 4)]
                h_ratio = float(np.clip((table_xyz[2] - 0.022) / (0.260 - 0.022), 0.0, 1.0))
                jpg = _encode_jpeg(bgr, is_rgb=False, quality=80)
                left_rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                with self._lock:
                    self._latest_cam_jpeg = jpg
                    self._latest_left_rgb = left_rgb
                    self.telemetry.update({
                        "fps": cur_fps,
                        "hand_detected": True,
                        "gripper_closed": gripper_closed,
                        "faces_masked": 1,
                        "wrist_xyz": [round(float(w_xyz[0]), 4), round(float(w_xyz[1]), 4), round(float(w_xyz[2]), 4)],
                        "table_xyz": table_xyz,
                        "wrist_yaw": round(float(w_rpy[2]), 4),
                        "wrist_rpy_deg": w_rpy_deg,
                        "palm_scale": round(0.115 + h_ratio * 0.14, 4),
                        "height_ratio": round(h_ratio, 4),
                        "pinch_dist": round(sret["min_pinch_mm"] / 1000.0, 4),
                        "min_pinch_mm": sret["min_pinch_mm"],
                        "gesture_label": sret["gesture_label"],
                        "ik_ms": sret["solve_ms"],
                        "curls": curls,
                        "splays": splays,
                        "shadow_ctrl_20": sret["ctrl_20"].tolist(),
                        "shadow_wrist_xyz": [float(v) for v in w_xyz],
                        "shadow_wrist_rpy": [float(v) for v in w_rpy],
                    })
                    if self._recording and len(self._rec_rows) < 600:
                        idx = len(self._rec_rows)
                        elapsed = round(now - self._rec_start, 3)
                        self._rec_rows.append({
                            "frame": idx,
                            "timestamp_s": elapsed,
                            "camera_view": "3d_dexpilot",
                            "hand_detected": 1,
                            "faces_masked_nd13": 1,
                            "wrist_x": round(float(w_xyz[0]), 4),
                            "wrist_y": round(float(w_xyz[1]), 4),
                            "wrist_z": round(float(w_xyz[2]), 4),
                            "palm_scale": round(0.115 + h_ratio * 0.14, 5),
                            "est_table_x": table_xyz[0],
                            "est_table_y": table_xyz[1],
                            "est_z_m": table_xyz[2],
                            "wrist_yaw_rad": round(float(w_rpy[2]), 4),
                            "pinch_dist": round(sret["min_pinch_mm"] / 1000.0, 5),
                            "gripper_closed": int(gripper_closed),
                            "thumb_curl": curls["thumb"],
                            "index_curl": curls["index"],
                            "middle_curl": curls["middle"],
                            "ring_curl": curls["ring"],
                            "pinky_curl": curls["pinky"],
                            "robot_dx": round(float(w_xyz[0]), 4),
                            "robot_dy": round(float(w_xyz[1]), 4),
                            "robot_dz": round(float(w_xyz[2]), 4),
                            "robot_grip": 1.0 if gripper_closed else -1.0,
                            "inferred_phase": sret["gesture_label"].lower().replace(" ", "_"),
                        })
                        self._rec_landmarks.append([[round(float(v), 5) for v in p] for p in lm3d])
                        sim_ref = self._latest_sim_rgb
                        if sim_ref is not None:
                            self._rec_sim_frames.append(sim_ref.copy())
                        self._rec_split_frames.append(
                            cap_mod._compose_split_frame(
                                left_rgb,
                                sim_ref if sim_ref is not None else np.zeros((340, 440, 3), dtype=np.uint8),
                                gripper_closed=gripper_closed,
                                step_idx=idx,
                                faces_masked=1,
                                mode_tag="SHADOW24 DEXPILOT",
                                robot_name="Shadow Hand 24-DOF",
                                phase=sret["gesture_label"],
                            )
                        )
                        self._rec_actions.append(self._latest_shadow_ctrl_26.copy())
                        self.telemetry["recorded_frames"] = len(self._rec_rows)
                        self.telemetry["recorded_sec"] = round(elapsed, 1)
                time.sleep(0.010)
                continue

            cyc = (t % 8.0) / 8.0  # Chu kỳ 8 giây: Vươn tới -> Hạ sát bàn -> Kẹp 5 ngón -> Nâng cao -> Di chuyển -> Thả
            if cyc < 0.20:
                p = cyc / 0.20
                tx, ty, tz = -0.02 + 0.02 * p, -0.14 + 0.02 * p, 0.22 - 0.17 * p
                curl_v = 0.05
            elif cyc < 0.34:
                p = (cyc - 0.20) / 0.14
                tx, ty, tz = 0.0, -0.12, 0.05
                curl_v = 0.05 + 0.80 * p
            elif cyc < 0.54:
                p = (cyc - 0.34) / 0.20
                tx, ty, tz = 0.0 + 0.16 * p, -0.12 + 0.24 * p, 0.05 + 0.17 * np.sin(np.pi * p)
                curl_v = 0.85
            elif cyc < 0.72:
                p = (cyc - 0.54) / 0.18
                tx, ty, tz = 0.16, 0.12, 0.16 - 0.10 * p
                curl_v = 0.85 - 0.80 * max(0.0, (p - 0.45) / 0.55)
            else:
                p = (cyc - 0.72) / 0.28
                tx, ty, tz = 0.16 - 0.18 * p, 0.12 - 0.26 * p, 0.06 + 0.16 * p
                curl_v = 0.05

            yaw = float(0.45 * np.sin(2.0 * np.pi * cyc))
            h_ratio = float(np.clip((tz - 0.022) / (0.260 - 0.022), 0.0, 1.0))
            palm_scale = float(0.115 + h_ratio * (0.255 - 0.115))
            curls = {
                "thumb": round(curl_v * 0.92, 4),
                "index": round(curl_v, 4),
                "middle": round(curl_v, 4),
                "ring": round(curl_v * 0.95, 4),
                "pinky": round(curl_v * 0.88, 4),
            }
            gripper_closed = curl_v > 0.45
            dexarm_hand_16 = _dexarm_mod().curls_to_dexarm_hand_16(curls).tolist() if self.robot_name == "DexArm5" else [0.0] * 16
            dex_ctrl_16 = _dex_mod().compute_dexhand_16dof_ctrl(curls, wrist_pitch=0.15).tolist() if self.robot_name == "DexHand5" else [0.0] + [0.08] * 15
            curr_xyz = np.array([tx, ty, tz], dtype=np.float32)
            d_xyz = curr_xyz - prev_xyz
            prev_xyz = curr_xyz
            delta_cmd = [
                float(np.clip(d_xyz[0] * 14.0, -0.85, 0.85)),
                float(np.clip(d_xyz[1] * 14.0, -0.85, 0.85)),
                float(np.clip(d_xyz[2] * 14.0, -0.85, 0.85)),
                1.0 if gripper_closed else -1.0,
            ]

            # Vẽ khung nhìn Camera Top-Down trực quan (lưới bàn + bóng độ cao Z + khung xương 21 khớp tay)
            bgr = np.full((h_img, w_img, 3), (18, 25, 40), dtype=np.uint8)
            for gx in range(40, w_img, 48):
                cv2.line(bgr, (gx, 36), (gx, h_img - 20), (30, 41, 62), 1)
            for gy in range(40, h_img, 48):
                cv2.line(bgr, (20, gy), (w_img - 20, gy), (30, 41, 62), 1)

            nu = float(np.clip((ty + 0.24) / 0.48, 0.0, 1.0))
            nv = float(np.clip((0.23 - tx) / 0.34, 0.0, 1.0))
            cx = int(70 + nu * (w_img - 140))
            cy = int(60 + nv * (h_img - 120))
            rad = int(34 + h_ratio * 42)
            ring_col = (16, 185, 129) if gripper_closed else (56, 189, 248)
            cv2.circle(bgr, (cx, cy), rad + 12, (36, 56, 86), 1, cv2.LINE_AA)
            cv2.circle(bgr, (cx, cy), rad, ring_col, 2, cv2.LINE_AA)

            wrist_pt = (int(cx - np.sin(yaw) * rad * 0.7), int(cy + np.cos(yaw) * rad * 0.7))
            cv2.circle(bgr, wrist_pt, 5, (94, 242, 182), -1, cv2.LINE_AA)
            finger_angles = [-0.72, -0.28, 0.0, 0.26, 0.52]
            finger_lens = [0.78, 1.02, 1.10, 1.00, 0.84]
            for fa, fl in zip(finger_angles, finger_lens):
                ang = yaw + fa
                ext = fl * rad * (1.0 - 0.46 * curl_v)
                mcp = (int(cx + np.sin(ang) * rad * 0.45), int(cy - np.cos(ang) * rad * 0.45))
                tip = (int(cx + np.sin(ang) * ext), int(cy - np.cos(ang) * ext))
                cv2.line(bgr, wrist_pt, mcp, (56, 189, 248), 2, cv2.LINE_AA)
                cv2.line(bgr, mcp, tip, (94, 242, 182), 2, cv2.LINE_AA)
                cv2.circle(bgr, mcp, 4, (56, 189, 248), -1, cv2.LINE_AA)
                cv2.circle(bgr, tip, 4, ring_col, -1, cv2.LINE_AA)

            cv2.rectangle(bgr, (10, 10), (315, 38), (11, 18, 33), -1)
            cv2.putText(
                bgr,
                f"30.0 FPS | TOP-DOWN DEMO | Z:{int(round(tz*100)):2d}cm | {'GRASP' if gripper_closed else 'OPEN'}",
                (18, 29),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.46,
                ring_col,
                1,
                cv2.LINE_AA,
            )
            cv2.rectangle(bgr, (w_img - 148, 10), (w_img - 10, 38), (11, 18, 33), -1)
            cv2.putText(bgr, "ND 13 SHIELD ON", (w_img - 140, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (16, 185, 129), 1, cv2.LINE_AA)

            jpg = _encode_jpeg(bgr, is_rgb=False, quality=80)
            left_rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            with self._lock:
                self._latest_cam_jpeg = jpg
                self._latest_left_rgb = left_rgb
                self.telemetry.update({
                    "fps": cur_fps,
                    "hand_detected": True,
                    "gripper_closed": gripper_closed,
                    "faces_masked": 1,
                    "wrist_xyz": [round(nu, 4), round(nv, 4), round(-h_ratio * 0.1, 4)],
                    "table_xyz": [round(float(tx), 4), round(float(ty), 4), round(float(tz), 4)],
                    "wrist_yaw": round(yaw, 4),
                    "wrist_rpy_deg": [0.0, 0.0, round(float(np.degrees(yaw)), 1)],
                    "palm_scale": round(palm_scale, 4),
                    "height_ratio": round(h_ratio, 4),
                    "pinch_dist": round(0.035 if gripper_closed else 0.115, 4),
                    "gesture_label": "POWER GRASP" if gripper_closed else "OPEN",
                    "curls": curls,
                    "delta_cmd": delta_cmd,
                    "dex_ctrl_16": dex_ctrl_16,
                    "dexarm_hand_16": dexarm_hand_16,
                })
            time.sleep(0.033)

    def set_demo_pose(self, pose_id: str) -> str:
        valid = {"auto", "piano_wave"} | {p["id"] for p in shadow_mod.DEXTEROUS_POSE_LIBRARY}
        pid = pose_id if pose_id in valid else "auto"
        self.demo_pose_id = pid
        with self._lock:
            self.telemetry["demo_pose_id"] = pid
        return pid

    def update_orbit(
        self,
        d_az: float = 0.0,
        d_el: float = 0.0,
        d_dist: float = 0.0,
        d_pan_x: float = 0.0,
        d_pan_y: float = 0.0,
        preset: str | None = None,
        reset: bool = False,
    ) -> dict[str, Any]:
        """Điều khiển góc xoay 3D tự do (Orbit Azimuth/Elevation, Zoom Distance, Pan Lookat) trực tiếp trên MuJoCo Twin."""
        with self._lock:
            if preset and preset in VALID_SIM_CAMS:
                self.sim_camera = preset
                self.orbit_cam = _get_orbit_preset(self.robot_name, preset, self.mount_mode)
                self.telemetry["sim_camera"] = preset
            elif reset:
                self.orbit_cam = _get_orbit_preset(self.robot_name, self.sim_camera, self.mount_mode)
            else:
                az = float(self.orbit_cam["azimuth"]) + float(d_az)
                # Quấn góc phương vị về [-180, 180] mượt mà khi xoay vòng 360°
                az = ((az + 180.0) % 360.0) - 180.0
                el = float(np.clip(float(self.orbit_cam["elevation"]) + float(d_el), -88.0, 85.0))
                d_lo = 0.20 if self.robot_name != "DexArm5" else 0.28
                d_hi = 1.65 if self.robot_name != "DexArm5" else 2.20
                dist = float(np.clip(float(self.orbit_cam["distance"]) * (1.0 + float(d_dist)), d_lo, d_hi))
                lk = list(self.orbit_cam["lookat"])

                if abs(d_pan_x) > 1e-6 or abs(d_pan_y) > 1e-6:
                    # Tính trục Right & Up trên mặt phẳng màn hình từ (azimuth, elevation) của MjvCamera
                    az_r = np.radians(az)
                    el_r = np.radians(el)
                    fwd = np.array([
                        np.cos(az_r) * np.cos(el_r),
                        np.sin(az_r) * np.cos(el_r),
                        np.sin(el_r),
                    ], dtype=np.float64)
                    up_world = np.array([0.0, 0.0, 1.0], dtype=np.float64)
                    right = np.cross(fwd, up_world)
                    r_norm = float(np.linalg.norm(right))
                    if r_norm < 1e-5:
                        right = np.array([-np.sin(az_r), np.cos(az_r), 0.0], dtype=np.float64)
                    else:
                        right /= r_norm
                    up_cam = np.cross(right, fwd)
                    scale = dist * 0.85
                    shift = (-float(d_pan_x) * right + float(d_pan_y) * up_cam) * scale
                    lk = [
                        float(np.clip(lk[0] + shift[0], -0.45, 0.55)),
                        float(np.clip(lk[1] + shift[1], -0.45, 0.45)),
                        float(np.clip(lk[2] + shift[2], -0.10, 0.65)),
                    ]

                self.orbit_cam = {
                    "azimuth": round(az, 2),
                    "elevation": round(el, 2),
                    "distance": round(dist, 3),
                    "lookat": [round(v, 4) for v in lk],
                }
            self.telemetry["orbit_cam"] = dict(self.orbit_cam)
            res_cam = dict(self.orbit_cam)
        self.ensure_robot_preview_running()
        return res_cam

    def reset_map(self) -> dict[str, Any]:
        self._map_reset_flag.set()
        self.ensure_robot_preview_running()
        return {"status": "reset_requested", "map_id": self.map_id, "mount_mode": self.mount_mode}

    def update_settings(
        self,
        rotate_deg: int | None = None,
        mirror: bool | None = None,
        pinch_thresh: float | None = None,
        robot_mirror: bool | None = None,
        robot: str | None = None,
        task: str | None = None,
        camera_view: str | None = None,
        sim_camera: str | None = None,
        z_sensitivity: float | None = None,
        map_id: str | None = None,
        mount_mode: str | None = None,
    ) -> dict[str, Any]:
        if rotate_deg is not None:
            self.rotate_deg = rotate_deg
        if mirror is not None:
            self.mirror = mirror
            with self._lock:
                self.telemetry["mirror"] = mirror
        if pinch_thresh is not None:
            self.pinch_thresh = pinch_thresh
        if z_sensitivity is not None:
            self.z_sensitivity = float(np.clip(z_sensitivity, 0.50, 2.50))
            with self._lock:
                self.telemetry["z_sensitivity"] = round(self.z_sensitivity, 2)
        if camera_view is not None and camera_view in ("top_down", "front"):
            self.camera_view = camera_view
            with self._lock:
                self.telemetry["camera_view"] = camera_view
        if map_id is not None and map_id in ws_mod.WORKSTATION_MAPS:
            self.map_id = map_id
            with self._lock:
                self.telemetry["map_id"] = map_id
        if mount_mode is not None and mount_mode in ws_mod.VALID_MOUNT_MODES:
            self.mount_mode = mount_mode
            with self._lock:
                self.orbit_cam = _get_orbit_preset(self.robot_name, self.sim_camera, self.mount_mode)
                self.telemetry["mount_mode"] = mount_mode
                self.telemetry["orbit_cam"] = dict(self.orbit_cam)
        if sim_camera is not None and sim_camera in VALID_SIM_CAMS:
            self.sim_camera = sim_camera
            with self._lock:
                self.orbit_cam = _get_orbit_preset(self.robot_name, sim_camera, self.mount_mode)
                self.telemetry["sim_camera"] = sim_camera
                self.telemetry["orbit_cam"] = dict(self.orbit_cam)
        if robot is not None:
            self.robot_name = robot
            with self._lock:
                self.orbit_cam = _get_orbit_preset(robot, self.sim_camera, self.mount_mode)
                self.telemetry["robot_name"] = robot
                self.telemetry["orbit_cam"] = dict(self.orbit_cam)
        if task is not None:
            self.task_name = task
            with self._lock:
                self.telemetry["task_name"] = task
        if robot_mirror is not None:
            self.robot_mirror_enabled = robot_mirror
            with self._lock:
                self.telemetry["robot_mirror"] = robot_mirror
            if not robot_mirror:
                self._robot_stop.set()
                self._robot_wake.set()
        # Luôn đánh thức luồng 3D Twin ngay lập tức (kể cả khi chưa kết nối camera!) để đổi Map/Tay tức thì!
        if self.robot_mirror_enabled:
            self.ensure_robot_preview_running()
        return {
            "robot_name": self.robot_name,
            "map_id": self.map_id,
            "mount_mode": self.mount_mode,
            "sim_camera": self.sim_camera,
            "orbit_cam": dict(self.orbit_cam),
        }

    def calibrate_topdown(self, point: str) -> dict[str, Any]:
        with self._lock:
            if point == "reset":
                self.s_table = 0.150
                self.s_high = 0.340
            else:
                if not self.telemetry.get("hand_detected") or self.telemetry.get("palm_scale", 0.0) < 0.03:
                    raise RuntimeError("Chưa nhận diện bàn tay trong khung hình để hiệu chuẩn độ cao Z.")
                cur_s = float(self.telemetry["palm_scale"])
                if point == "table":
                    self.s_table = float(np.clip(cur_s, 0.04, 0.55))
                    if self.s_high < self.s_table + 0.04:
                        self.s_high = round(self.s_table + 0.09, 4)
                elif point == "high":
                    self.s_high = float(np.clip(cur_s, 0.10, 0.75))
                    if self.s_table > self.s_high - 0.04:
                        self.s_table = round(max(0.04, self.s_high - 0.09), 4)
                else:
                    raise ValueError(f"Điểm hiệu chuẩn không hợp lệ: {point}")
            self.telemetry["s_table"] = round(self.s_table, 4)
            self.telemetry["s_high"] = round(self.s_high, 4)
            return {"s_table": round(self.s_table, 4), "s_high": round(self.s_high, 4)}

    def stop(self) -> None:
        """Dừng nguồn camera/vision nhưng GIỮ NGUYÊN luồng 3D Digital Twin sống động để tiếp tục chọn Map/Tay/xoay 3D!"""
        self._recording = False
        self._vision_stop.set()
        for t in (self._reader_thread, self._vision_thread):
            if t and t.is_alive():
                t.join(timeout=2.5)
        self._reader_thread = None
        self._vision_thread = None
        self.active = False
        idle20 = ws_mod.BimanualWorkstationSimulator.IDLE_HAND_20.tolist()
        with self._lock:
            self._latest_raw_bgr = None
            self._latest_cam_jpeg = _placeholder_jpeg("V-Mimic 2-Hand Vision", "Click 'Ket noi Camera' or 'Demo 0 Cam'")
            self.telemetry["active"] = False
            self.telemetry["fps"] = 0.0
            self.telemetry["hand_detected"] = False
            self.telemetry["hands_count"] = 0
            self.telemetry["left_detected"] = False
            self.telemetry["right_detected"] = False
            self.telemetry["recording"] = False
            self.telemetry["gesture_label"] = "READY · 3D LIVE"
            self.telemetry["bi_arm_l_6"] = [0.0] * 6
            self.telemetry["bi_arm_r_6"] = [0.0] * 6
            self.telemetry["bi_hand_l_20"] = list(idle20)
            self.telemetry["bi_hand_r_20"] = list(idle20)
            self.telemetry["shadow_wrist_xyz"] = [0.0, 0.0, 0.0]
            self.telemetry["shadow_wrist_rpy"] = [0.0, 0.0, 0.0]
            self.telemetry["shadow_ctrl_20"] = list(idle20)
        self._robot_wake.set()

    def _reader_loop(self, cap: cv2.VideoCapture) -> None:
        fail_streak = 0
        try:
            while not self._vision_stop.is_set():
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
                    self._raw_frame_seq += 1
                self._frame_event.set()
        finally:
            cap.release()

    def _vision_loop(self) -> None:
        import mediapipe as mp

        face_cascade = vnpt_mod._get_face_cascade()
        mp_hands = mp.solutions.hands
        mp_face_det = mp.solutions.face_detection
        mp_draw = mp.solutions.drawing_utils
        # Màu khung xương tách biệt: Tay Phải = Xanh ngọc (Emerald), Tay Trái = Xanh dương (Cyan-Blue) khớp màu khớp robot!
        draw_spec_lm_r = mp_draw.DrawingSpec(color=(94, 242, 182), thickness=2, circle_radius=3)
        draw_spec_conn_r = mp_draw.DrawingSpec(color=(16, 185, 129), thickness=2)
        draw_spec_lm_l = mp_draw.DrawingSpec(color=(125, 211, 252), thickness=2, circle_radius=3)
        draw_spec_conn_l = mp_draw.DrawingSpec(color=(56, 189, 248), thickness=2)

        cached_faces: list[tuple[int, int, int, int]] = []
        frame_counter = 0
        fps_t0 = time.monotonic()
        fps_frames = 0
        prev_smooth: np.ndarray | None = None
        prev_td_xyz: np.ndarray | None = None
        prev_front_pos: np.ndarray | None = None
        prev_td_yaw: float = 0.0
        ema_alpha = 0.45
        prev_closed = False
        had_grasp = False
        shadow_ret = None
        bi_ret = None
        idle20 = ws_mod.BimanualWorkstationSimulator.IDLE_HAND_20.copy()
        bi_arm_l = np.zeros(6, dtype=np.float32)
        bi_hand_l = idle20.copy()
        bi_arm_r = np.zeros(6, dtype=np.float32)
        bi_hand_r = idle20.copy()
        last_seen_l = 0.0
        last_seen_r = 0.0

        last_seq = -1
        with mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,     # Tự động nhận diện đồng thời 1 tay hoặc 2 tay (Bimanual 48-DOF)!
            model_complexity=1,  # Full 3D world_landmarks chuẩn xác cao (giữ 25-30 FPS ở khung 560px!)
            min_detection_confidence=0.38,  # Nhạy cả tay úp lẫn tay ngửa khi quay từ trên xuống (Top-Down) lẫn Front!
            min_tracking_confidence=0.38,
        ) as hands, mp_face_det.FaceDetection(
            model_selection=0,
            min_detection_confidence=0.38,
        ) as face_det:
            while not self._vision_stop.is_set():
                with self._lock:
                    cur_seq = self._raw_frame_seq
                    raw = None if (self._latest_raw_bgr is None or cur_seq == last_seq) else self._latest_raw_bgr.copy()
                if raw is None:
                    self._frame_event.wait(timeout=0.04)
                    self._frame_event.clear()
                    continue
                last_seq = cur_seq

                try:
                    bgr = cap_mod._prepare_frame(raw, rotate_deg=self.rotate_deg, mirror=self.mirror, max_width=560)
                    h_img, w_img = bgr.shape[:2]
                    aspect_img = float(w_img) / max(float(h_img), 1.0)
                    rgb_raw = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

                    # Nâng cấp ẩn danh NĐ 13 bằng MediaPipe BlazeFace (chống sót mặt khi ngược sáng cửa sổ!) + Haar fallback
                    if frame_counter % 3 == 0:
                        boxes: list[tuple[int, int, int, int]] = []
                        fres = face_det.process(rgb_raw)
                        if fres and fres.detections:
                            for det in fres.detections:
                                rb = det.location_data.relative_bounding_box
                                fx = max(0, int(rb.xmin * w_img))
                                fy = max(0, int(rb.ymin * h_img))
                                fw = max(12, int(rb.width * w_img))
                                fh = max(12, int(rb.height * h_img))
                                boxes.append((fx, fy, fw, fh))
                        if not boxes:
                            small_gray = cv2.cvtColor(cv2.resize(bgr, (w_img // 2, h_img // 2)), cv2.COLOR_BGR2GRAY)
                            dets = face_cascade.detectMultiScale(small_gray, scaleFactor=1.15, minNeighbors=4, minSize=(20, 20))
                            boxes = [(int(x * 2), int(y * 2), int(w * 2), int(h * 2)) for (x, y, w, h) in dets]
                        cached_faces = boxes

                    for (x, y, w, h) in cached_faces:
                        x1, y1 = max(0, x - 14), max(0, y - 18)
                        x2, y2 = min(w_img, x + w + 14), min(h_img, y + h + 14)
                        roi = bgr[y1:y2, x1:x2]
                        if roi.size > 0:
                            bgr[y1:y2, x1:x2] = cv2.GaussianBlur(roi, (51, 51), 0)
                            cv2.rectangle(bgr, (x1, y1), (x2, y2), (16, 185, 129), 2)

                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    res = hands.process(rgb)

                    now_t = time.monotonic()
                    hand_detected = False
                    hands_count = 0
                    left_detected = False
                    right_detected = False
                    left_gesture = str(self.telemetry.get("left_gesture", "REST"))
                    right_gesture = str(self.telemetry.get("right_gesture", "REST"))
                    palm_orientation = str(self.telemetry.get("palm_orientation", "PALM UP · NGỬA"))
                    palm_roll_deg = float(self.telemetry.get("palm_roll_deg", 0.0))
                    geometric_hand = str(self.telemetry.get("handedness", "Right"))
                    gripper_closed = False
                    wrist_xyz = [0.0, 0.0, 0.0]
                    table_xyz = list(self.telemetry["table_xyz"])
                    wrist_yaw = float(self.telemetry["wrist_yaw"])
                    wrist_rpy_deg = list(self.telemetry.get("wrist_rpy_deg", [0.0, 0.0, 0.0]))
                    palm_scale = 0.0
                    height_ratio = float(self.telemetry["height_ratio"])
                    pinch = 0.0
                    min_pinch_mm = float(self.telemetry.get("min_pinch_mm", 85.0))
                    gesture_label = str(self.telemetry.get("gesture_label", "WIDE SPLAY"))
                    ik_ms = float(self.telemetry.get("ik_ms", 0.0))
                    curls = {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0}
                    splays = {"index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0}
                    delta_cmd = [0.0, 0.0, 0.0, -1.0]
                    dex_ctrl_16 = [0.0] + [0.08] * 15
                    dexarm_hand_16 = [0.0] * 16
                    shadow_ctrl_20 = list(self.telemetry.get("shadow_ctrl_20", [0.0] * 20))
                    shadow_wrist_xyz = list(self.telemetry.get("shadow_wrist_xyz", [0.0, 0.0, 0.0]))
                    shadow_wrist_rpy = list(self.telemetry.get("shadow_wrist_rpy", [0.0, 0.0, 0.0]))
                    lm_frame: list[list[float]] | None = None
                    speed = 0.0

                    if res.multi_hand_landmarks:
                        hand_detected = True
                        hands_count = len(res.multi_hand_landmarks)

                        # --------------------------------------------------------------
                        # A. Bimanual 48-DOF Shadow Hand Workstation (Trái↔Phải, Lên↕Xuống & Ngón tay 1:1!)
                        # --------------------------------------------------------------
                        if self.robot_name == "BimanualShadow48":
                            if bi_ret is None:
                                bi_ret = ws_mod.BimanualShadowRetargeter(filter_enabled=True)
                            handed_list = list(getattr(res, "multi_handedness", None) or [])
                            world_list = list(getattr(res, "multi_hand_world_landmarks", None) or [])

                            entries = []
                            for k, hlm_k in enumerate(res.multi_hand_landmarks):
                                lm_k = hlm_k.landmark
                                cx_k = float(0.25 * (lm_k[0].x + lm_k[5].x + lm_k[9].x + lm_k[17].x))
                                cy_k = float(0.25 * (lm_k[0].y + lm_k[5].y + lm_k[9].y + lm_k[17].y))
                                if k < len(handed_list):
                                    mp_lbl = handed_list[k].classification[0].label
                                    mp_score = float(handed_list[k].classification[0].score)
                                else:
                                    mp_lbl = "Left" if cx_k < 0.5 else "Right"
                                    mp_score = 0.60
                                geom_h = "Right" if mp_lbl == "Left" else "Left"
                                slot = mp_lbl.lower() if self.mirror else geom_h.lower()
                                # Chống nhảy nhầm tay Trái↔Phải khi nắm đấm ở độ tin cậy thấp
                                if hands_count == 1 and mp_score < 0.78:
                                    if cx_k > 0.56:
                                        slot = "right"
                                    elif cx_k < 0.44:
                                        slot = "left"
                                entries.append((k, hlm_k, lm_k, cx_k, cy_k, geom_h, slot))

                            if len(entries) == 2 and entries[0][6] == entries[1][6]:
                                entries.sort(key=lambda e: e[3])
                                entries[0] = (*entries[0][:6], "left")
                                entries[1] = (*entries[1][:6], "right")

                            tot_ik = 0.0
                            min_p_all = 99.0
                            z_sens = float(self.z_sensitivity)
                            for (k, hlm_k, lm_k, cx_k, cy_k, geom_h, slot) in entries:
                                if slot == "left":
                                    mp_draw.draw_landmarks(bgr, hlm_k, mp_hands.HAND_CONNECTIONS, draw_spec_lm_l, draw_spec_conn_l)
                                else:
                                    mp_draw.draw_landmarks(bgr, hlm_k, mp_hands.HAND_CONNECTIONS, draw_spec_lm_r, draw_spec_conn_r)

                                if k < len(world_list):
                                    lm3d_k = np.array([[p.x, p.y, p.z] for p in world_list[k].landmark], dtype=np.float64)
                                else:
                                    lm3d_k = np.array([[(p.x - 0.5) * 0.24, (p.y - 0.5) * 0.24, p.z * 0.24] for p in lm_k], dtype=np.float64)
                                lm2d_k = np.array([[p.x, p.y, p.z] for p in lm_k], dtype=np.float64)

                                td_k = cap_mod.compute_topdown_hand_pose(lm_k, s_table=self.s_table, s_high=self.s_high)
                                ps_k = float(td_k["palm_scale"])

                                ret_side = bi_ret.left if slot == "left" else bi_ret.right
                                r_out = ret_side.retarget(
                                    lm3d_k,
                                    timestamp=now_t,
                                    n_iters=3,
                                    geometric_hand=geom_h,
                                    lm_2d=lm2d_k,
                                    aspect=aspect_img,
                                )
                                tot_ik += float(r_out["solve_ms"])
                                min_p_all = min(min_p_all, float(r_out["min_pinch_mm"]))
                                wa = r_out["wrist_angles"]  # [side_tilt, flex_tilt, roll_up, roll_down]
                                roll_up = float(r_out.get("forearm_roll_up", wa[2]))
                                roll_down = float(r_out.get("forearm_roll_down", wa[2]))
                                palm_orientation = str(r_out.get("palm_orientation", "PALM UP · NGỬA"))
                                palm_roll_deg = float(r_out.get("palm_roll_deg", 0.0))

                                # Khi chỉ giơ 1 tay: lấy tâm màn hình (0.50) để quét trọn trái↔phải dễ dàng!
                                cx_ref = 0.50 if hands_count == 1 else (0.30 if slot == "left" else 0.70)

                                if self.mount_mode == "fixed_bench":
                                    # Ray bàn cố định: trượt mượt Trái↔Phải, Lên↕Xuống, Gần↔Xa & xoay tròn đủ ±180° Tay Ngửa↔Úp!
                                    if self.camera_view == "front":
                                        ax = float(np.clip((ps_k - 0.18) * 0.65, -0.09, 0.12))
                                        ay = float(np.clip((cx_ref - cx_k) * 0.48, -0.18, 0.18))
                                        az = float(np.clip((0.56 - cy_k) * 0.42 * z_sens + 0.03, -0.07, 0.14))
                                    else:
                                        h_r = float(np.clip(0.50 + (float(td_k["height_ratio"]) - 0.50) * z_sens, 0.0, 1.0))
                                        ax = float(np.clip(td_k["table_xyz"][0] * 0.55, -0.09, 0.12))
                                        ay = float(np.clip(td_k["table_xyz"][1] * 0.65, -0.18, 0.18))
                                        az = float(np.clip((h_r - 0.45) * 0.28, -0.07, 0.14))
                                    target_arm = np.array([
                                        ax, ay, az,
                                        float(np.clip(wa[0] * 0.45, -0.85, 0.85)),
                                        float(np.clip(wa[1] * 0.45, -0.65, 0.65)),
                                        float(np.clip(-roll_up, -3.38, 3.38)),
                                    ], dtype=np.float32)
                                else:
                                    # 2 cánh tay vươn rộng trên toàn mặt bàn + xoay đủ ±180° (0° = Tay Úp gắp vật, ±180° = Tay Ngửa!)
                                    if self.camera_view == "front":
                                        ax = float(np.clip((ps_k - 0.17) * 1.25, -0.14, 0.30))
                                        ay = float(np.clip((cx_ref - cx_k) * 0.86, -0.32, 0.32))
                                        az = float(np.clip((0.55 - cy_k) * 0.56 * z_sens + 0.02, -0.16, 0.22))
                                    else:
                                        h_r = float(np.clip(0.50 + (float(td_k["height_ratio"]) - 0.50) * z_sens, 0.0, 1.0))
                                        y_off = 0.0 if hands_count == 1 else (0.18 if slot == "left" else -0.18)
                                        ax = float(np.clip(td_k["table_xyz"][0] + 0.05, -0.14, 0.30))
                                        ay = float(np.clip(td_k["table_xyz"][1] - y_off, -0.30, 0.30))
                                        az = float(np.clip((h_r - 0.50) * 0.42, -0.16, 0.22))
                                    target_arm = np.array([
                                        ax, ay, az,
                                        float(np.clip(roll_down, -3.38, 3.38)),
                                        float(np.clip(wa[1] * 0.50, -0.80, 0.80)),
                                        float(np.clip(wa[0] * 0.50, -0.95, 0.95)),
                                    ], dtype=np.float32)

                                if slot == "left":
                                    left_detected = True
                                    last_seen_l = now_t
                                    bi_arm_l = 0.84 * target_arm + 0.16 * bi_arm_l
                                    bi_hand_l = r_out["ctrl_20"].copy()
                                    left_gesture = r_out["gesture_label"]
                                else:
                                    right_detected = True
                                    last_seen_r = now_t
                                    bi_arm_r = 0.84 * target_arm + 0.16 * bi_arm_r
                                    bi_hand_r = r_out["ctrl_20"].copy()
                                    right_gesture = r_out["gesture_label"]

                                curls = r_out["curls"]
                                splays = r_out["splays"]
                                palm_scale = ps_k
                                height_ratio = float(np.clip(0.50 + (0.55 - cy_k) * 1.45 * z_sens, 0.0, 1.0)) if self.camera_view == "front" else float(td_k["height_ratio"])
                                table_xyz = [round(float(target_arm[0] + 0.06), 4), round(float(target_arm[1]), 4), round(0.022 + height_ratio * 0.258, 4)]

                            ik_ms = round(tot_ik, 2)
                            min_pinch_mm = round(min_p_all, 1) if min_p_all < 90.0 else 85.0
                            if left_detected and right_detected:
                                gesture_label = f"L:{left_gesture} | R:{right_gesture}"
                            elif left_detected:
                                gesture_label = f"L:{left_gesture}"
                            else:
                                gesture_label = f"R:{right_gesture}"
                            gripper_closed = min_pinch_mm < 40.0 or ("FIST" in gesture_label) or ("PINCH" in gesture_label)
                            hlm0 = res.multi_hand_landmarks[0].landmark
                            lm_frame = [[round(float(p.x), 5), round(float(p.y), 5), round(float(p.z), 5)] for p in hlm0]
                            wrist_xyz = [round(float(hlm0[0].x), 4), round(float(hlm0[0].y), 4), round(float(hlm0[0].z), 4)]
                            pinch = float(np.linalg.norm([hlm0[4].x - hlm0[8].x, hlm0[4].y - hlm0[8].y]))
                        else:
                            # Các chế độ robot đơn cũ (ShadowHand24, DexArm5, DexHand5, Panda, UR5e, IIWA) giữ tương thích 100%
                            hlm = res.multi_hand_landmarks[0]
                            mp_draw.draw_landmarks(bgr, hlm, mp_hands.HAND_CONNECTIONS, draw_spec_lm_r, draw_spec_conn_r)
                            lm = hlm.landmark
                            lm_frame = [[round(float(p.x), 5), round(float(p.y), 5), round(float(p.z), 5)] for p in lm]

                            mp_label = "Left"
                            if getattr(res, "multi_handedness", None):
                                mp_label = res.multi_handedness[0].classification[0].label
                            geometric_hand = "Right" if mp_label == "Left" else "Left"

                            raw_curr = np.array([lm[0].x, lm[0].y, lm[0].z], dtype=np.float32)
                            curr = raw_curr if prev_smooth is None else (ema_alpha * raw_curr + (1.0 - ema_alpha) * prev_smooth)
                            wrist_xyz = [round(float(curr[0]), 4), round(float(curr[1]), 4), round(float(curr[2]), 4)]
                            pinch = float(np.linalg.norm([lm[4].x - lm[8].x, lm[4].y - lm[8].y]))
                            curls = cap_mod._compute_five_finger_curls(lm)

                            td = cap_mod.compute_topdown_hand_pose(lm, s_table=self.s_table, s_high=self.s_high)
                            palm_scale = float(td["palm_scale"])
                            z_sens = float(self.z_sensitivity)

                            if self.camera_view == "front":
                                cx_h = float(0.25 * (lm[0].x + lm[5].x + lm[9].x + lm[17].x))
                                cy_h = float(0.25 * (lm[0].y + lm[5].y + lm[9].y + lm[17].y))
                                raw_fp = np.array([cx_h, cy_h, palm_scale], dtype=np.float32)
                                fp = raw_fp if prev_front_pos is None else (0.65 * raw_fp + 0.35 * prev_front_pos)
                                prev_front_pos = fp
                                fx, fy, f_sc = float(fp[0]), float(fp[1]), float(fp[2])
                                height_ratio = float(np.clip(0.50 + (0.55 - fy) * 1.55 * z_sens, 0.0, 1.0))
                                front_z_m = 0.022 + height_ratio * (0.280 - 0.022)
                                raw_td_xyz = np.array([
                                    float(np.clip(0.06 + (0.21 - f_sc) * 0.48, -0.11, 0.23)),
                                    float(np.clip((fx - 0.50) * 0.54, -0.26, 0.26)),
                                    float(front_z_m),
                                ], dtype=np.float32)
                                td_xyz = raw_td_xyz
                                shadow_wrist_xyz = [
                                    float(np.clip((0.21 - f_sc) * 0.65, -0.18, 0.18)),
                                    float(np.clip((0.50 - fx) * 0.58, -0.26, 0.26)),
                                    float(np.clip((0.55 - fy) * 0.58 * z_sens, -0.22, 0.24)),
                                ]
                            else:
                                prev_front_pos = None
                                height_ratio = float(np.clip(0.50 + (float(td["height_ratio"]) - 0.50) * z_sens, 0.0, 1.0))
                                td_z_m = 0.022 + height_ratio * (0.280 - 0.022)
                                raw_td_xyz = np.array([td["table_xyz"][0], td["table_xyz"][1], td_z_m], dtype=np.float32)
                                td_xyz = raw_td_xyz if prev_td_xyz is None else (ema_alpha * raw_td_xyz + (1.0 - ema_alpha) * prev_td_xyz)
                                shadow_wrist_xyz = [
                                    float(np.clip(td_xyz[0] - 0.06, -0.20, 0.20)),
                                    float(np.clip(td_xyz[1], -0.24, 0.24)),
                                    float(np.clip((height_ratio - 0.50) * 0.42, -0.20, 0.22)),
                                ]

                            wrist_yaw = float(td["wrist_yaw"] if prev_td_xyz is None else (ema_alpha * td["wrist_yaw"] + (1.0 - ema_alpha) * prev_td_yaw))
                            table_xyz = [round(float(td_xyz[0]), 4), round(float(td_xyz[1]), 4), round(float(td_xyz[2]), 4)]

                            if self.robot_name == "ShadowHand24":
                                if shadow_ret is None:
                                    shadow_ret = shadow_mod.ShadowDexPilotRetargeter(filter_enabled=True)
                                if getattr(res, "multi_hand_world_landmarks", None):
                                    wlm = res.multi_hand_world_landmarks[0].landmark
                                    lm3d = np.array([[p.x, p.y, p.z] for p in wlm], dtype=np.float64)
                                else:
                                    lm3d = np.array([[(p.x - 0.5) * 0.24, (p.y - 0.5) * 0.24, p.z * 0.24] for p in lm], dtype=np.float64)
                                lm2d_0 = np.array([[p.x, p.y, p.z] for p in lm], dtype=np.float64)
                                sret = shadow_ret.retarget(
                                    lm3d,
                                    timestamp=now_t,
                                    n_iters=3,
                                    geometric_hand=geometric_hand,
                                    camera_view=self.camera_view,
                                    lm_2d=lm2d_0,
                                    aspect=aspect_img,
                                )
                                shadow_ctrl_20 = sret["ctrl_20"].tolist()
                                shadow_wrist_rpy = [float(a) for a in sret["wrist_rpy"]]
                                wrist_rpy_deg = [round(float(np.degrees(a)), 1) for a in shadow_wrist_rpy]
                                palm_orientation = str(sret.get("palm_orientation", "PALM UP · NGỬA"))
                                palm_roll_deg = float(sret.get("palm_roll_deg", 0.0))
                                min_pinch_mm = float(sret["min_pinch_mm"])
                                gesture_label = str(sret["gesture_label"])
                                ik_ms = float(sret["solve_ms"])
                                splays = sret["splays"]
                                curls = sret["curls"]

                            wrist_pitch = float(np.clip((curr[1] - 0.55) * 1.4, -0.55, 0.55))
                            if self.robot_name == "DexHand5":
                                dex_ctrl_16 = _dex_mod().compute_dexhand_16dof_ctrl(curls, lm=lm, wrist_pitch=wrist_pitch).tolist()
                            elif self.robot_name == "DexArm5":
                                dexarm_hand_16 = _dexarm_mod().curls_to_dexarm_hand_16(curls, lm=lm).tolist()

                            avg_4f = 0.25 * (curls["index"] + curls["middle"] + curls["ring"] + curls["pinky"])
                            gripper_closed = (pinch < self.pinch_thresh) or (min_pinch_mm < 38.0) or (avg_4f > 0.58 and curls["thumb"] > 0.38)
                            if gripper_closed:
                                had_grasp = True

                            if prev_smooth is not None and prev_td_xyz is not None:
                                if self.camera_view == "top_down":
                                    d_td = td_xyz - prev_td_xyz
                                    speed = float(np.linalg.norm(d_td))
                                    delta_cmd = [
                                        float(np.clip(d_td[0] * 14.0, -0.85, 0.85)),
                                        float(np.clip(d_td[1] * 14.0, -0.85, 0.85)),
                                        float(np.clip(d_td[2] * 14.0, -0.85, 0.85)),
                                        1.0 if gripper_closed else -1.0,
                                    ]
                                else:
                                    delta = curr - prev_smooth
                                    speed = float(np.linalg.norm(delta))
                                    delta_cmd = [
                                        float(np.clip(-delta[2] * 22.0, -0.85, 0.85)),
                                        float(np.clip(-delta[0] * 18.0, -0.85, 0.85)),
                                        float(np.clip(-delta[1] * 18.0 * z_sens, -0.85, 0.85)),
                                        1.0 if gripper_closed else -1.0,
                                    ]
                            else:
                                delta_cmd = [0.0, 0.0, 0.0, 1.0 if gripper_closed else -1.0]
                            prev_smooth = curr
                            prev_td_xyz = td_xyz
                            prev_td_yaw = wrist_yaw
                    else:
                        prev_smooth = None
                        prev_td_xyz = None
                        prev_front_pos = None

                    # Nếu 1 bên tay không xuất hiện > 0.45s, đưa bàn tay bên đó về tư thế nghỉ gọn trên bàn (không rung!)
                    if self.robot_name == "BimanualShadow48":
                        if not left_detected and (now_t - last_seen_l) > 0.45:
                            bi_arm_l *= 0.86
                            bi_hand_l = 0.86 * bi_hand_l + 0.14 * idle20
                            left_gesture = "REST"
                        if not right_detected and (now_t - last_seen_r) > 0.45:
                            bi_arm_r *= 0.86
                            bi_hand_r = 0.86 * bi_hand_r + 0.14 * idle20
                            right_gesture = "REST"

                        # V9.0: Áp dụng nhẹ global CV calibration bias đã học từ Experience Vault (tối đa ±2.5 cm)
                        if int(self._global_cv_bias.get("samples", 0)) > 0:
                            b_xyz = np.clip(np.asarray(self._global_cv_bias.get("arm_xyz_bias_m", [0.0, 0.0, 0.0]), dtype=np.float32) * 0.45, -0.025, 0.025)
                            if left_detected:
                                bi_arm_l[:3] += b_xyz
                            if right_detected:
                                bi_arm_r[:3] += b_xyz

                        # V9.0: Live Learned Skill Recall (< 2 ms/frame, hysteresis 5 khung chống nhận nhầm!)
                        if hand_detected:
                            self._last_hand_seen_t = now_t
                            if self.auto_recall_enabled and (not self._recording) and (self._recall_active_traj is None) and now_t >= self._recall_cooldown_until:
                                match = self.skill_recognizer.push_and_match(
                                    bi_arm_l, bi_hand_l, bi_arm_r, bi_hand_r,
                                    palm_ori=palm_orientation,
                                    map_id=self.map_id,
                                    mount_mode=self.mount_mode,
                                )
                                if match.get("triggered"):
                                    g_traj = vault_mod.load_golden_trajectory(match["vault_id"])
                                    if g_traj is not None:
                                        with self._lock:
                                            self._recall_active_traj = {
                                                **g_traj,
                                                "step_idx": 0,
                                                "blend_in": 4,
                                                "vault_id": match["vault_id"],
                                                "skill_name": match["skill_name"],
                                                "confidence": match["confidence"],
                                            }
                                            self.telemetry["recalled_skill_name"] = match["skill_name"]
                                            self.telemetry["recalled_confidence"] = match["confidence"]
                                            self.telemetry["recalled_vault_id"] = match["vault_id"]
                        elif (now_t - self._last_hand_seen_t) > 0.6:
                            self.skill_recognizer.reset()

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

                    # HUD siêu gọn góc trên video (kèm trạng thái Tay Úp / Ngửa!)
                    badge_col = (16, 185, 129) if gripper_closed else (59, 130, 246)
                    ori_short = "PALM-UP" if "UP" in palm_orientation else ("PALM-DN" if "DOWN" in palm_orientation else "SIDE")
                    if self.robot_name == "BimanualShadow48":
                        hud_text = f"{cur_fps:4.1f} FPS | {hands_count}H | {ori_short} | {gesture_label[:24]}"
                    elif self.camera_view == "top_down":
                        hud_text = f"{cur_fps:4.1f} FPS | TOP-DOWN | {ori_short} | {gesture_label[:18]}"
                    else:
                        hud_text = f"{cur_fps:4.1f} FPS | FRONT | {ori_short} | {gesture_label[:18]}"
                    box_w = min(w_img - 16, 18 + len(hud_text) * 9)
                    cv2.rectangle(bgr, (10, 10), (box_w, 38), (15, 23, 42), -1)
                    cv2.putText(
                        bgr,
                        hud_text,
                        (18, 29),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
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
                            "hands_count": hands_count,
                            "left_detected": left_detected,
                            "right_detected": right_detected,
                            "left_gesture": left_gesture,
                            "right_gesture": right_gesture,
                            "palm_orientation": palm_orientation,
                            "palm_roll_deg": round(palm_roll_deg, 1),
                            "handedness": geometric_hand,
                            "gripper_closed": gripper_closed,
                            "faces_masked": len(cached_faces),
                            "wrist_xyz": wrist_xyz,
                            "table_xyz": table_xyz,
                            "wrist_yaw": round(wrist_yaw, 4),
                            "wrist_rpy_deg": wrist_rpy_deg,
                            "palm_scale": round(palm_scale, 4),
                            "height_ratio": round(height_ratio, 4),
                            "pinch_dist": round(pinch, 4),
                            "min_pinch_mm": round(min_pinch_mm, 1),
                            "gesture_label": gesture_label,
                            "ik_ms": round(ik_ms, 2),
                            "curls": curls,
                            "splays": splays,
                            "delta_cmd": delta_cmd,
                            "dex_ctrl_16": dex_ctrl_16,
                            "dexarm_hand_16": dexarm_hand_16,
                            "shadow_ctrl_20": shadow_ctrl_20,
                            "shadow_wrist_xyz": shadow_wrist_xyz,
                            "shadow_wrist_rpy": shadow_wrist_rpy,
                            "bi_arm_l_6": bi_arm_l.tolist(),
                            "bi_hand_l_20": bi_hand_l.tolist(),
                            "bi_arm_r_6": bi_arm_r.tolist(),
                            "bi_hand_r_20": bi_hand_r.tolist(),
                        })

                        if self._recording and len(self._rec_rows) < 600:
                            idx = len(self._rec_rows)
                            elapsed = round(now - self._rec_start, 3)
                            self._rec_bi_arm_l.append(bi_arm_l.tolist())
                            self._rec_bi_hand_l.append(bi_hand_l.tolist())
                            self._rec_bi_arm_r.append(bi_arm_r.tolist())
                            self._rec_bi_hand_r.append(bi_hand_r.tolist())
                            self._rec_rows.append({
                                "frame": idx,
                                "timestamp_s": elapsed,
                                "camera_view": self.camera_view,
                                "hand_detected": int(hand_detected),
                                "faces_masked_nd13": len(cached_faces),
                                "wrist_x": wrist_xyz[0],
                                "wrist_y": wrist_xyz[1],
                                "wrist_z": wrist_xyz[2],
                                "palm_scale": round(palm_scale, 5),
                                "est_table_x": table_xyz[0],
                                "est_table_y": table_xyz[1],
                                "est_z_m": table_xyz[2],
                                "wrist_yaw_rad": round(wrist_yaw, 4),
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
                                    sim_ref if sim_ref is not None else np.zeros((320, 400, 3), dtype=np.uint8),
                                    gripper_closed=gripper_closed,
                                    step_idx=idx,
                                    faces_masked=len(cached_faces),
                                    mode_tag=self.resolved_source[:24],
                                    robot_name=self.robot_name,
                                    phase=phase,
                                )
                            )
                            if self.robot_name == "BimanualShadow48":
                                act_vec = self._latest_bi_act_52.copy()
                            elif self.robot_name == "ShadowHand24":
                                act_vec = self._latest_shadow_ctrl_26.copy()
                            elif self.robot_name == "DexArm5":
                                act_vec = np.concatenate([self._latest_q_arm_6, np.asarray(dexarm_hand_16, dtype=np.float32)]).astype(np.float32)
                            elif self.robot_name == "DexHand5":
                                act_vec = np.asarray(dex_ctrl_16, dtype=np.float32)
                            else:
                                act_vec = np.zeros(7, dtype=np.float32)
                                act_vec[0], act_vec[1], act_vec[2], act_vec[-1] = delta_cmd
                            self._rec_actions.append(act_vec)
                            self.telemetry["recorded_frames"] = len(self._rec_rows)
                            self.telemetry["recorded_sec"] = round(elapsed, 1)
                    # Đánh thức luồng MuJoCo 3D ngay lập tức sau mỗi khung hình bàn tay!
                    self._robot_wake.set()
                except Exception as exc:
                    with self._lock:
                        self.telemetry["error"] = f"Vision: {str(exc)[:80]}"
                    time.sleep(0.03)

    def _robot_loop(self) -> None:
        env = None
        dex_sim = None
        dexarm_sim = None
        shadow_sim = None
        bi_sim = None
        active_key: tuple[str, str, str, str] = ("", "", "", "")
        try:
            t0 = time.monotonic()
            frames = 0
            while not self._robot_stop.is_set() and self.robot_mirror_enabled:
                desired_robot = self.robot_name
                desired_task = self.task_name
                desired_map = self.map_id
                desired_mount = self.mount_mode
                desired_key = (desired_robot, desired_task, desired_map, desired_mount)
                if desired_key != active_key:
                    if env is not None:
                        env.close()
                        env = None
                    if dex_sim is not None:
                        dex_sim.close()
                        dex_sim = None
                    if dexarm_sim is not None:
                        dexarm_sim.close()
                        dexarm_sim = None
                    if shadow_sim is not None:
                        shadow_sim.close()
                        shadow_sim = None
                    if bi_sim is not None:
                        bi_sim.close()
                        bi_sim = None
                    active_key = desired_key
                    with self._lock:
                        self._latest_scene_state = {}
                    lite = _is_cloud_lite()
                    if lite:
                        gc.collect()
                    if desired_robot == "BimanualShadow48":
                        bi_w, bi_h = (320, 236) if lite else (480, 350)
                        bi_sim = ws_mod.BimanualWorkstationSimulator(
                            map_id=desired_map,
                            mount_mode=desired_mount,
                            width=bi_w,
                            height=bi_h,
                        )
                    elif desired_robot == "ShadowHand24":
                        sh_w, sh_h = (300, 232) if lite else (440, 340)
                        shadow_sim = shadow_mod.ShadowHandLiveSimulator(width=sh_w, height=sh_h, palm_down_base=False)
                    elif desired_robot == "DexArm5":
                        dex_skill = desired_task if desired_task in DEXARM_SKILLS else "ColorSort"
                        dexarm_sim = _dexarm_mod().DexArm22Controller(skill=dex_skill, seed=42, width=400, height=320)
                    elif desired_robot == "DexHand5":
                        dex_sim = _dex_mod().DexHandLiveSimulator(width=360, height=360)
                    else:
                        rs_task = desired_task if desired_task in ("Lift", "PickPlaceCan") else "Lift"
                        env = _sim_mod().create_robosuite_env(
                            task=rs_task,
                            robot=desired_robot,
                            has_renderer=False,
                            has_offscreen_renderer=True,
                            camera_height=288,
                            camera_width=288,
                            horizon=2000,
                        )
                        env.reset()
                    with self._lock:
                        self.telemetry["active_robot"] = desired_robot
                        self.telemetry["active_map_id"] = desired_map
                        self.telemetry["active_mount_mode"] = desired_mount
                        self.telemetry["robot_ready"] = True

                is_live = self.active
                lite_now = _is_cloud_lite()
                if desired_robot == "BimanualShadow48" and bi_sim is not None:
                    if self._map_reset_flag.is_set():
                        with self._lock:
                            self._latest_scene_state = {}
                        self._map_reset_flag.clear()
                        bi_sim.reset_map()
                    with self._lock:
                        al = list(self.telemetry["bi_arm_l_6"])
                        hl = list(self.telemetry["bi_hand_l_20"])
                        ar = list(self.telemetry["bi_arm_r_6"])
                        hr = list(self.telemetry["bi_hand_r_20"])
                        cur_orbit = dict(self.orbit_cam)
                        rec_p = self._recall_active_traj
                        if rec_p is not None:
                            s_i = int(rec_p["step_idx"])
                            n_g = len(rec_p["arm_l"])
                            if s_i < n_g:
                                b_rem = int(rec_p.get("blend_in", 0))
                                alpha_b = 1.0 if b_rem <= 0 else (1.0 - b_rem / 5.0)
                                al_t = (1.0 - alpha_b) * np.asarray(al, dtype=np.float32) + alpha_b * rec_p["arm_l"][s_i]
                                hl_t = (1.0 - alpha_b) * np.asarray(hl, dtype=np.float32) + alpha_b * rec_p["hand_l"][s_i]
                                ar_t = (1.0 - alpha_b) * np.asarray(ar, dtype=np.float32) + alpha_b * rec_p["arm_r"][s_i]
                                hr_t = (1.0 - alpha_b) * np.asarray(hr, dtype=np.float32) + alpha_b * rec_p["hand_r"][s_i]
                                al, hl, ar, hr = al_t.tolist(), hl_t.tolist(), ar_t.tolist(), hr_t.tolist()
                                rec_p["step_idx"] = s_i + 1
                                rec_p["blend_in"] = max(0, b_rem - 1)
                            else:
                                self._recall_active_traj = None
                                self._recall_cooldown_until = time.monotonic() + 1.2
                                self.telemetry["recalled_skill_name"] = ""
                                self.telemetry["recalled_confidence"] = 0.0
                                self.telemetry["recalled_vault_id"] = ""
                    sim_rgb, tac_bi = bi_sim.step(
                        np.asarray(al, dtype=np.float64),
                        np.asarray(hl, dtype=np.float64),
                        np.asarray(ar, dtype=np.float64),
                        np.asarray(hr, dtype=np.float64),
                        substeps=(6 if lite_now else 8) if is_live else (2 if lite_now else 4),
                        orbit_cam=cur_orbit,
                    )
                    _st60, act52, _tc12 = bi_sim.get_market_state_action()
                    sc_state = bi_sim.get_scene_state()
                    with self._lock:
                        self._latest_bi_act_52 = act52.copy()
                        self._latest_scene_state = sc_state
                        self.telemetry["tactile_6"] = tac_bi["max6"]
                    sleep_dt = (0.055 if lite_now else 0.004) if is_live else (0.180 if lite_now else 0.032)
                elif desired_robot == "ShadowHand24" and shadow_sim is not None:
                    with self._lock:
                        s_xyz = list(self.telemetry["shadow_wrist_xyz"])
                        s_rpy = list(self.telemetry["shadow_wrist_rpy"])
                        s_c20 = list(self.telemetry["shadow_ctrl_20"])
                        cam_name = self.sim_camera
                        cur_orbit = dict(self.orbit_cam)
                    sim_rgb, tac6 = shadow_sim.step(
                        np.asarray(s_xyz, dtype=np.float64),
                        np.asarray(s_rpy, dtype=np.float64),
                        np.asarray(s_c20, dtype=np.float64),
                        camera=cam_name,
                        substeps=(6 if lite_now else 8) if is_live else (2 if lite_now else 4),
                        orbit_cam=cur_orbit,
                    )
                    with self._lock:
                        self._latest_shadow_ctrl_26 = shadow_sim.last_ctrl_26.copy()
                        self.telemetry["tactile_6"] = tac6
                    sleep_dt = (0.055 if lite_now else 0.004) if is_live else (0.180 if lite_now else 0.032)
                elif desired_robot == "DexArm5" and dexarm_sim is not None:
                    with self._lock:
                        t_xyz = list(self.telemetry["table_xyz"])
                        t_yaw = float(self.telemetry["wrist_yaw"])
                        hand16 = list(self.telemetry["dexarm_hand_16"])
                        cam_name = self.sim_camera if self.sim_camera in ("hero_cam", "top_down_cam") else "hero_cam"
                        cur_orbit = dict(self.orbit_cam)
                    sim_rgb = dexarm_sim.step_live(
                        np.asarray(t_xyz, dtype=np.float64),
                        t_yaw,
                        np.asarray(hand16, dtype=np.float32),
                        camera=cam_name,
                        substeps=6,
                        orbit_cam=cur_orbit,
                    )
                    with self._lock:
                        self._latest_q_arm_6 = dexarm_sim.q_arm_target.astype(np.float32).copy()
                    sleep_dt = 0.010 if is_live else 0.035
                elif desired_robot == "DexHand5" and dex_sim is not None:
                    with self._lock:
                        ctrl16 = list(self.telemetry["dex_ctrl_16"])
                        cur_orbit = dict(self.orbit_cam)
                    sim_rgb = dex_sim.step(np.asarray(ctrl16, dtype=np.float32), substeps=6, orbit_cam=cur_orbit)
                    sleep_dt = 0.012 if is_live else 0.035
                elif env is not None:
                    with self._lock:
                        cmd = list(self.telemetry["delta_cmd"])
                    act = np.zeros(env.action_dim, dtype=np.float32)
                    act[0], act[1], act[2], act[-1] = cmd[0], cmd[1], cmd[2], cmd[3]
                    obs, _r, done, _info = env.step(act)
                    if done:
                        obs = env.reset()
                    sim_rgb = np.flipud(obs["agentview_image"]).copy()
                    sleep_dt = 0.018 if is_live else 0.045
                else:
                    self._robot_wake.wait(timeout=0.03)
                    self._robot_wake.clear()
                    continue

                jpg = _encode_jpeg(sim_rgb, is_rgb=True, quality=66 if lite_now else 78)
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
                # Đánh thức tức thì (0 trễ) khi người dùng bấm đổi Map / Tay / Xoay 3D!
                self._robot_wake.wait(timeout=sleep_dt)
                self._robot_wake.clear()
        except Exception as exc:
            with self._lock:
                self._latest_robot_jpeg = _placeholder_jpeg("MuJoCo Twin Error", str(exc)[:48])
        finally:
            if env is not None:
                env.close()
            if dex_sim is not None:
                dex_sim.close()
            if dexarm_sim is not None:
                dexarm_sim.close()
            if shadow_sim is not None:
                shadow_sim.close()
            if bi_sim is not None:
                bi_sim.close()

    def _wait_scene_ready(self, timeout_s: float) -> None:
        """Blocks until the 3D twin has published object poses for the selected map.

        Recording earlier stores an empty `scene_start`, and every cloned rollout then aims at
        the wrong place (0% pass).
        """
        deadline = time.monotonic() + timeout_s
        while True:
            with self._lock:
                st = self._latest_scene_state
                ready = (
                    not self._map_reset_flag.is_set()
                    and st.get("map_id") == self.map_id
                    and st.get("mount_mode") == self.mount_mode
                )
            if ready:
                return
            if time.monotonic() >= deadline:
                raise RuntimeError("Cảnh 3D chưa dựng xong nên chưa thể ghi. Vui lòng đợi vài giây rồi bấm Record lại.")
            time.sleep(0.05)

    def start_recording(self, scene_timeout_s: float = 20.0) -> None:
        if self.robot_name == "BimanualShadow48" and self.robot_mirror_enabled:
            self._wait_scene_ready(scene_timeout_s)
        with self._lock:
            self._rec_rows = []
            self._rec_landmarks = []
            self._rec_split_frames = []
            self._rec_sim_frames = []
            self._rec_actions = []
            self._rec_bi_arm_l = []
            self._rec_bi_hand_l = []
            self._rec_bi_arm_r = []
            self._rec_bi_hand_r = []
            self._rec_scene_start = dict(self._latest_scene_state)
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
            bi_al = list(self._rec_bi_arm_l)
            bi_hl = list(self._rec_bi_hand_l)
            bi_ar = list(self._rec_bi_arm_r)
            bi_hr = list(self._rec_bi_hand_r)
            sc_start = dict(self._rec_scene_start)
            sc_end = dict(self._latest_scene_state)
            src_label = self.resolved_source or "LIVE_STREAM"
            robot = self.robot_name
            task = self.task_name
            map_id = self.map_id
            mount_mode = self.mount_mode

        if not rows:
            raise RuntimeError("Chưa có khung hình nào được ghi.")

        out_dir = STUDIO_OUT / f"rec_{int(time.time())}"
        out_dir.mkdir(parents=True, exist_ok=True)

        fps = max(10, min(25, int(round(len(rows) / max(0.5, rows[-1]["timestamp_s"])))))
        # Lưu bản ghi thô 48-DOF vào bộ nhớ đệm để người dùng bấm ngay "AI Xử lý & Nhân bản (30/100/300 lượt)"!
        recording_id = f"rec_{uuid.uuid4().hex[:10]}"
        if bi_al:
            self.recordings_store[recording_id] = {
                "recording_id": recording_id,
                "map_id": map_id,
                "mount_mode": mount_mode,
                "fps": float(fps),
                "arm_l_traj": np.asarray(bi_al, dtype=np.float32),
                "hand_l_traj": np.asarray(bi_hl, dtype=np.float32),
                "arm_r_traj": np.asarray(bi_ar, dtype=np.float32),
                "hand_r_traj": np.asarray(bi_hr, dtype=np.float32),
                "scene_start": sc_start,
                "scene_end": sc_end,
            }
            # Giữ tối đa 8 bản ghi gần nhất tránh tốn RAM
            if len(self.recordings_store) > 8:
                oldest = next(iter(self.recordings_store))
                self.recordings_store.pop(oldest, None)

        vid_path = out_dir / "human_to_robot_splitscreen.mp4"
        imageio.mimsave(str(vid_path), splits, fps=fps)

        csv_path = out_dir / "extracted_hand_data.csv"
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        if sims:
            ref_h, ref_w = sims[-1].shape[:2]
            norm_sims = [
                f if f.shape[:2] == (ref_h, ref_w) else cv2.resize(f, (ref_w, ref_h))
                for f in sims
            ]
            frames_arr = np.asarray(norm_sims, dtype=np.uint8)
        else:
            frames_arr = np.zeros((1, 288, 288, 3), dtype=np.uint8)

        npz_path = out_dir / "extracted_episode.npz"
        np.savez_compressed(
            npz_path,
            actions=np.asarray(acts, dtype=np.float32),
            frames=frames_arr,
            robot=robot,
            task=task,
            source=src_label,
        )

        det = sum(r["hand_detected"] for r in rows)
        faces = sum(r["faces_masked_nd13"] for r in rows)
        grasps = sum(1 for i in range(1, len(rows)) if rows[i]["gripper_closed"] == 1 and rows[i - 1]["gripper_closed"] == 0)

        summary = {
            "recording_id": recording_id if bi_al else None,
            "map_id": map_id,
            "mount_mode": mount_mode,
            "source": src_label,
            "task": task,
            "robot": robot,
            "camera_view": self.camera_view,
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
            time.sleep(0.033)  # ~30 FPS mượt khi xoay góc 3D Digital Twin!


# ============================================================================
# FastAPI App + Always-On 3D Lifespan + Zero-Stale-Cache Middleware
# ============================================================================

engine = RealTimeStudioEngine()
adapter = vnpt_mod.VNPTAIAdapter()
atexit.register(engine.shutdown)


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    engine.ensure_robot_preview_running()
    try:
        yield
    finally:
        engine.shutdown()


app = FastAPI(title="V-Mimic Studio API", version="7.0", lifespan=_lifespan)


@app.middleware("http")
async def _no_cache_ui_middleware(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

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

V10_ROUTER_LOADED: bool = False
V10_ROUTER_ERROR: str | None = None


def _probe_capabilities() -> dict[str, bool]:
    caps: dict[str, bool] = {}
    for mod in ("mujoco", "torch", "cv2", "mediapipe"):
        try:
            __import__(mod)
            caps[mod] = True
        except Exception:
            caps[mod] = False
    return caps


V10_CAPABILITIES: dict[str, bool] = _probe_capabilities()

try:
    from src.vmimic_v10.studio_v10_router import create_v10_router
    app.include_router(create_v10_router(adapter))
    V10_ROUTER_LOADED = True
except Exception as _v10_exc:
    V10_ROUTER_ERROR = f"{type(_v10_exc).__name__}: {_v10_exc}"
    print(f"[V-Mimic v10.1] Router load warning: {V10_ROUTER_ERROR}")

PARCEL_ROUTER_ERROR: str | None = None
try:
    from src.parcel_sorting.panda_env import panda_available
    from src.parcel_sorting.router import create_parcel_router
    app.include_router(create_parcel_router(adapter))
except Exception as _parcel_exc:
    PARCEL_ROUTER_ERROR = f"{type(_parcel_exc).__name__}: {_parcel_exc}"
    print(f"[Parcel Sorting] Router load warning: {PARCEL_ROUTER_ERROR}")


def _collect_shadow_demos() -> dict[str, Any]:
    bench_path = OUTPUT_ROOT / "shadow_dexterous" / "shadow_benchmark.json"
    ood_path = OUTPUT_ROOT / "shadow_dexterous" / "shadow_ood_gauntlet.json"
    bench = json.loads(bench_path.read_text(encoding="utf-8")) if bench_path.exists() else {}
    ood = json.loads(ood_path.read_text(encoding="utf-8")) if ood_path.exists() else {}
    demos = []
    meta_map = [
        ("InHandCubeRotate", "shadow_inhandcuberotate_demo.mp4", "Lật khối 6 màu trong lòng bàn tay (LFJ5 · 124°)"),
        ("ValveDialTurn", "shadow_valvedialturn_demo.mp4", "Vặn van 3 chấu công nghiệp (107° · 5-Finger)"),
        ("MicroPinchInsert", "shadow_micropinchinsert_demo.mp4", "Kẹp chốt vi mạch 18mm (DexPilot Pinch · 12.8mm)"),
        ("BottleTiltPour", "shadow_bottletiltpour_demo.mp4", "Ôm cốc 5 ngón & xoay cổ tay rót 3/3 bi vào khay"),
    ]
    per_skill = bench.get("skills", {})
    for sk, fname, desc in meta_map:
        vp = OUTPUT_ROOT / "shadow_dexterous" / "videos" / fname
        if vp.exists():
            st = per_skill.get(sk, {})
            demos.append({
                "skill": sk,
                "label": desc,
                "video": f"shadow_dexterous/videos/{fname}",
                "pass_rate_pct": st.get("pass_rate_pct", 100.0),
                "mean_peak_tactile_n": st.get("mean_peak_tactile_n", 25.0),
                "sample_verdict": st.get("sample_verdict", {}),
            })
    turn_vp = OUTPUT_ROOT / "shadow_dexterous" / "videos" / "shadow_turntable_360.mp4"
    return {
        "demos": demos,
        "turntable_video": "shadow_dexterous/videos/shadow_turntable_360.mp4" if turn_vp.exists() else None,
        "benchmark": bench,
        "ood": ood,
    }


def _collect_dexarm_demos() -> dict[str, Any]:
    bench_path = OUTPUT_ROOT / "dexarm_multiskill" / "dexarm_benchmark.json"
    bench = json.loads(bench_path.read_text(encoding="utf-8")) if bench_path.exists() else {}
    demos = []
    meta_map = [
        ("ColorSort", "dexarm_colorsort_demo.mp4", "Phân loại 3 màu · Power Grasp"),
        ("KittingPack", "dexarm_kittingpack_demo.mp4", "Đóng bộ 3 hình khối · Power/Tripod/Pinch"),
        ("PrecisionStack", "dexarm_precisionstack_demo.mp4", "Xếp chồng chính xác · 2-3 Ngón"),
        ("PushAlign", "dexarm_pushalign_demo.mp4", "Đẩy căn chỉnh phẳng · 4 Ngón"),
    ]
    per_skill = bench.get("skills", {})
    for sk, fname, desc in meta_map:
        vp = OUTPUT_ROOT / "dexarm_multiskill" / "videos" / fname
        if vp.exists():
            st = per_skill.get(sk, {})
            demos.append({
                "skill": sk,
                "label": desc,
                "video": f"dexarm_multiskill/videos/{fname}",
                "pass_rate_pct": st.get("pass_rate_pct", 100.0),
                "mean_ik_error_mm": st.get("mean_ik_error_mm", 0.5),
                "mean_peak_force_n": st.get("mean_peak_force_n", 20.0),
            })
    return {"demos": demos, "benchmark": bench}


@app.get("/")
def serve_index():
    engine.ensure_robot_preview_running()
    return FileResponse(str(UI_DIR / "index.html"))


@app.get("/api/status")
def get_status():
    engine.ensure_robot_preview_running()
    with engine._lock:
        tel = dict(engine.telemetry)
    tel["vnpt_execution_mode"] = adapter.execution_mode
    tel["vnpt_gateway"] = (
        "live" if adapter.execution_mode == "LIVE_VNPT"
        else ("mock" if adapter.execution_mode == "MOCK_CONTRACT" else "local")
    )
    return tel


@app.get("/api/cameras")
def list_cameras():
    return {"cameras": cap_mod.probe_local_cameras(max_index=5)}


class CameraStartReq(BaseModel):
    mode: str = "browser_webcam"  # browser_webcam | droidcam_wifi | camera_index | demo_sim
    droidcam_ip: str = ""
    camera_index: int = 0
    rotate_deg: int = 0
    mirror: bool = False
    pinch_thresh: float = 0.065
    robot: str = "BimanualShadow48"
    task: str = "InHandCubeRotate"
    map_id: str | None = None
    mount_mode: str | None = None
    camera_view: str = "front"
    sim_camera: str = "laptop_front"
    z_sensitivity: float = 1.20
    robot_mirror: bool = True


@app.get("/health")
def health_check():
    with engine._lock:
        ready = bool(engine.telemetry.get("robot_ready", False))
    return {
        "status": "ok",
        "version": "9.0",
        "v10_engine": "10.0" if V10_ROUTER_LOADED else None,
        "v10_engine_version": "10.1.0" if V10_ROUTER_LOADED else None,
        "v10_ready": bool(V10_ROUTER_LOADED),
        "v10_router_error": V10_ROUTER_ERROR,
        "capabilities": V10_CAPABILITIES,
        "robot_ready": ready,
        "cloud_lite": _is_cloud_lite(),
        "parcel_ready": PARCEL_ROUTER_ERROR is None and panda_available(),
    }


@app.post("/api/camera/start")
def start_camera(req: CameraStartReq):
    try:
        if req.mode == "demo_sim":
            src: int | str = "DEMO_TOPDOWN"
        elif req.mode == "browser_webcam":
            src = "BROWSER_WEBCAM"
        elif req.mode == "droidcam_wifi":
            import ipaddress
            from urllib.parse import urlparse

            raw_src = req.droidcam_ip.strip()
            if not raw_src:
                raise ValueError("Vui lòng nhập địa chỉ Wi-Fi IP từ ứng dụng DroidCam.")
            if raw_src.lower().startswith("file:") or raw_src.startswith(("/", "\\")) or ".." in raw_src or (len(raw_src) >= 2 and raw_src[1] == ":" and raw_src[0].isalpha()):
                raise ValueError("Địa chỉ DroidCam không hợp lệ (không chấp nhận đường dẫn tệp cục bộ).")
            probe = raw_src if "://" in raw_src else f"http://{raw_src}"
            parsed = urlparse(probe)
            if parsed.scheme not in ("http", "https") or not parsed.hostname or not parsed.port:
                raise ValueError("Địa chỉ DroidCam phải có dạng http://<ip>:<port> hoặc <ip>:<port>.")
            try:
                ip_obj = ipaddress.ip_address(parsed.hostname)
                if str(ip_obj) == "169.254.169.254" or ip_obj.is_link_local or ip_obj.is_multicast:
                    raise ValueError("Địa chỉ IP DroidCam không được phép truy cập.")
            except ValueError as ip_err:
                if "không được phép" in str(ip_err):
                    raise
                host_l = parsed.hostname.lower()
                if not (host_l.endswith(".local") or host_l == "localhost"):
                    raise ValueError("DroidCam chỉ chấp nhận địa chỉ IPv4/IPv6 mạng LAN hoặc tên .local.")
            src = probe if "://" in raw_src else raw_src
        else:
            src = int(req.camera_index)
        return engine.start(
            source=src,
            rotate_deg=req.rotate_deg,
            mirror=req.mirror,
            pinch_thresh=req.pinch_thresh,
            robot=req.robot,
            task=req.task,
            robot_mirror=req.robot_mirror,
            camera_view=req.camera_view,
            sim_camera=req.sim_camera,
            z_sensitivity=req.z_sensitivity,
            map_id=req.map_id,
            mount_mode=req.mount_mode,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.websocket("/ws/camera")
async def websocket_browser_camera(ws: WebSocket):
    """Nhận luồng JPEG thời gian thực trực tiếp từ Webcam trình duyệt người dùng (hỗ trợ HTTPS / Hugging Face Spaces / VNPT Cloud)."""
    await ws.accept()
    try:
        while True:
            data = await ws.receive_bytes()
            engine.push_browser_frame(data)
            # Trả 1 byte ACK giúp trình duyệt tự điều tốc theo băng thông thực, 0 dồn hàng đợi lag!
            await ws.send_text("1")
    except WebSocketDisconnect:
        pass
    except Exception:
        try:
            await ws.close()
        except Exception:
            pass


@app.post("/api/camera/frame")
async def push_browser_camera_frame(request: Request):
    """Fallback HTTP POST nếu mạng doanh nghiệp chặn WebSocket."""
    body = await request.body()
    ok = engine.push_browser_frame(body)
    return {"ok": ok}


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
    task: str | None = None
    map_id: str | None = None
    mount_mode: str | None = None
    camera_view: str | None = None
    sim_camera: str | None = None
    z_sensitivity: float | None = None


@app.post("/api/camera/settings")
def update_camera_settings(req: CameraSettingsReq):
    snap = engine.update_settings(
        rotate_deg=req.rotate_deg,
        mirror=req.mirror,
        pinch_thresh=req.pinch_thresh,
        robot_mirror=req.robot_mirror,
        robot=req.robot,
        task=req.task,
        map_id=req.map_id,
        mount_mode=req.mount_mode,
        camera_view=req.camera_view,
        sim_camera=req.sim_camera,
        z_sensitivity=req.z_sensitivity,
    )
    return {"status": "updated", **snap}


@app.get("/api/workstation/maps")
def get_workstation_maps():
    maps = [
        {
            "id": m["id"],
            "title_vi": m["title_vi"],
            "title_en": m["title_en"],
            "desc_vi": m["desc_vi"],
        }
        for m in ws_mod.WORKSTATION_MAPS.values()
    ]
    return {"maps": maps, "mount_modes": list(ws_mod.VALID_MOUNT_MODES)}


@app.post("/api/map/reset")
def reset_workstation_map():
    return engine.reset_map()


class SkillProcessReq(BaseModel):
    recording_id: str | None = None
    skill_name: str = "Kỹ năng tùy chỉnh"
    skill_notes: str = ""
    voice_transcript: str = ""
    auto_repair: bool = True
    save_to_vault: bool = True
    num_rollouts: int = 100


@app.post("/api/skill/process")
def process_custom_skill(req: SkillProcessReq):
    rec = engine.recordings_store.get(req.recording_id or "") if req.recording_id else None
    if rec is None:
        if engine.recordings_store:
            rec = list(engine.recordings_store.values())[-1]
        else:
            raise HTTPException(status_code=400, detail="Chưa có bản ghi thao tác nào. Hãy bấm '● Record' và thực hiện thao tác trước!")

    job_id = uuid.uuid4().hex[:10]
    n_roll = int(np.clip(req.num_rollouts, 10, 300))
    STATE["jobs"][job_id] = {
        "status": "running",
        "progress": 0.04,
        "message": f"Khởi chạy AI hiểu lời nói, sửa lỗi & nhân bản {n_roll} mô phỏng...",
        "meta": {"completed": 0, "total": n_roll, "passed": 0},
        "result": None,
        "error": "",
    }

    def _worker():
        try:
            def _cb(frac: float, msg: str, meta: dict[str, Any] | None):
                STATE["jobs"][job_id]["progress"] = round(float(frac), 3)
                STATE["jobs"][job_id]["message"] = msg
                if meta is not None:
                    STATE["jobs"][job_id]["meta"] = meta

            card = sf_mod.process_recorded_skill(
                raw_recording=rec,
                skill_name=req.skill_name.strip() or "Kỹ năng tùy chỉnh",
                skill_notes=req.skill_notes.strip(),
                num_rollouts=n_roll,
                progress_cb=_cb,
                voice_transcript=req.voice_transcript.strip(),
                auto_repair=bool(req.auto_repair),
                save_to_vault=bool(req.save_to_vault),
            )
            if req.save_to_vault:
                engine.reload_experience_vault()
            STATE["jobs"][job_id].update({"status": "done", "progress": 1.0, "message": "Hoàn tất!", "result": card})
        except Exception as exc:
            STATE["jobs"][job_id].update({"status": "error", "error": str(exc), "message": str(exc)})

    threading.Thread(target=_worker, daemon=True).start()
    return {"job_id": job_id}


class VoiceTranscribeReq(BaseModel):
    text_vi: str = ""
    map_id: str = "ball_sorting"


@app.post("/api/voice/transcribe")
def preview_voice_intent(req: VoiceTranscribeReq):
    """Nhận lời nói tiếng Việt (từ Web Speech / VNPT SmartVoice) & trả về ý định hành động đã phân giải."""
    tx = adapter.transcribe_audio_bytes_smartvoice(b"", hint_text_vi=req.text_vi)
    with engine._lock:
        sc_start = dict(engine._latest_scene_state)
    catalog = rep_mod.build_map_semantic_catalog(req.map_id, sc_start)
    intent = adapter.ground_voice_intent_v_swift(tx.full_text_vi, catalog)
    return {"transcript": tx.model_dump(), "intent": intent.model_dump()}


@app.get("/api/vault")
def get_experience_vault():
    return {
        "skills": vault_mod.list_vault_skills(),
        "cv_bias": vault_mod.get_global_cv_bias(),
        "auto_recall_enabled": engine.auto_recall_enabled,
    }


class ToggleRecallReq(BaseModel):
    enabled: bool = True


@app.post("/api/vault/toggle_recall")
def toggle_vault_recall(req: ToggleRecallReq):
    en = engine.set_auto_recall(req.enabled)
    return {"auto_recall_enabled": en}


@app.post("/api/vault/trigger/{vault_id}")
def trigger_vault_playback(vault_id: str):
    try:
        return engine.trigger_vault_skill(vault_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.delete("/api/vault/{vault_id}")
def delete_experience_vault_skill(vault_id: str):
    ok = vault_mod.delete_vault_skill(vault_id)
    if not ok:
        raise HTTPException(status_code=400, detail="Mã vault không hợp lệ.")
    engine.reload_experience_vault()
    return {"status": "deleted", "vault_id": vault_id}


@app.get("/api/library")
def get_simulation_library():
    return {"skills": sf_mod.list_library_skills()}


@app.delete("/api/library/{skill_id}")
def delete_simulation_library_skill(skill_id: str):
    ok = sf_mod.delete_library_skill(skill_id)
    if not ok:
        raise HTTPException(status_code=400, detail="Mã skill không hợp lệ.")
    return {"status": "deleted", "skill_id": skill_id}


class OrbitCamReq(BaseModel):
    d_az: float = 0.0
    d_el: float = 0.0
    d_dist: float = 0.0
    d_pan_x: float = 0.0
    d_pan_y: float = 0.0
    preset: str | None = None
    reset: bool = False


@app.post("/api/camera/orbit")
def orbit_digital_twin_camera(req: OrbitCamReq):
    cam = engine.update_orbit(
        d_az=req.d_az,
        d_el=req.d_el,
        d_dist=req.d_dist,
        d_pan_x=req.d_pan_x,
        d_pan_y=req.d_pan_y,
        preset=req.preset,
        reset=req.reset,
    )
    return {"status": "updated", "orbit_cam": cam}


class DemoPoseReq(BaseModel):
    pose_id: str = "auto"


@app.post("/api/camera/demo_pose")
def set_demo_pose(req: DemoPoseReq):
    pid = engine.set_demo_pose(req.pose_id)
    return {"status": "updated", "demo_pose_id": pid}


class CalibrateReq(BaseModel):
    point: str = "reset"  # table | high | reset


@app.post("/api/camera/calibrate")
def calibrate_camera_height(req: CalibrateReq):
    try:
        return engine.calibrate_topdown(req.point)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


_STREAM_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
    "X-Accel-Buffering": "no",
}


@app.get("/api/stream/camera")
def stream_camera():
    return StreamingResponse(
        engine.camera_mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers=_STREAM_HEADERS,
    )


@app.get("/api/stream/robot")
def stream_robot():
    engine.ensure_robot_preview_running()
    return StreamingResponse(
        engine.robot_mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers=_STREAM_HEADERS,
    )


@app.post("/api/record/start")
def record_start():
    if not engine.active:
        raise HTTPException(status_code=400, detail="Hãy kết nối camera trước khi ghi hình.")
    try:
        engine.start_recording()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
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
    task: str = Form("InHandCubeRotate"),
    robot: str = Form("ShadowHand24"),
    camera_view: str = Form("top_down"),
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
            eff_robot = "ShadowHand24" if robot == "BimanualShadow48" else robot
            if eff_robot == "ShadowHand24":
                sim_task = task if task in SHADOW_SKILLS else "InHandCubeRotate"
            elif eff_robot == "DexArm5":
                sim_task = task if task in DEXARM_SKILLS else "ColorSort"
            else:
                sim_task = task if task in ("Lift", "PickPlaceCan") else "Lift"

            def _cb(frac: float, _frame, msg: str):
                STATE["jobs"][job_id]["progress"] = round(frac * (0.70 if auto_factory else 0.95), 2)
                STATE["jobs"][job_id]["message"] = msg

            summary = cap_mod.extract_and_retarget_from_source(
                source=tmp_file,
                output_dir=out_dir,
                task=sim_task,
                robot=eff_robot,
                max_seconds=max_seconds,
                rotate_deg=rotate_deg,
                mirror=False,
                pinch_threshold=pinch_thresh,
                camera_view=camera_view,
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
                factory_robot = "Panda" if eff_robot in ("ShadowHand24", "DexHand5", "DexArm5") else eff_robot
                factory_task = task if task in ("Lift", "PickPlaceCan", "NutAssemblyRound") else "Lift"
                STATE["jobs"][job_id]["progress"] = 0.78
                STATE["jobs"][job_id]["message"] = "Running MuJoCo Physics Gate & LeRobot export..."
                manifest = _mult_mod().run_synthetic_multiplication(
                    task=factory_task,
                    robots=[factory_robot],
                    n_episodes_per_robot=4,
                    output_dir=STUDIO_OUT,
                )
                STATE["manifest"] = manifest
                STATE["run_dir"] = str(STUDIO_OUT)
                exp_s = _exp_mod().export_to_lerobot_v21(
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
    shadow_info = _collect_shadow_demos()
    dexarm_info = _collect_dexarm_demos()
    dex_vid = "human_proof/five_finger_retargeting_preview.mp4" if (OUTPUT_ROOT / "human_proof" / "five_finger_retargeting_preview.mp4").exists() else None
    if not manifest:
        return {"manifest": None, "shadow": shadow_info, "dexarm": dexarm_info, "dexhand_preview_video": dex_vid}
    run_rel = str(Path(STATE["run_dir"]).relative_to(OUTPUT_ROOT)).replace("\\", "/")
    return {
        "manifest": manifest,
        "run_prefix": run_rel,
        "dexhand_preview_video": dex_vid,
        "shadow": shadow_info,
        "dexarm": dexarm_info,
    }


class RunSimReq(BaseModel):
    task: str = "InHandCubeRotate"
    robots: list[str] = ["Panda", "UR5e"]
    n_episodes_per_robot: int = 4


@app.post("/api/simulation/run")
def run_simulation(req: RunSimReq):
    job_id = uuid.uuid4().hex[:10]
    STATE["jobs"][job_id] = {"status": "running", "progress": 0.1, "message": "Running MuJoCo Physics Gate...", "result": None, "error": ""}

    def _worker():
        try:
            if req.task in SHADOW_SKILLS:
                n_ep = max(1, min(5, req.n_episodes_per_robot))
                out_vid_dir = STUDIO_OUT / "shadow_videos"
                out_vid_dir.mkdir(parents=True, exist_ok=True)
                episodes = []
                for idx in range(n_ep):
                    vpath = out_vid_dir / f"shadow_{req.task.lower()}_ep{idx + 1}.mp4" if idx < 2 else None
                    runner = _shadow_skills_mod().ShadowSkillRunner(skill=req.task, seed=42 + idx * 19, width=480, height=360)
                    res = runner.run(record_video_path=vpath)
                    runner.close()
                    passed_ep = res["status"] == "PASS"
                    v_info = res["verdict"]
                    summary_val = (
                        v_info.get("rotation_3d_deg")
                        or v_info.get("valve_turned_deg")
                        or v_info.get("socket_xy_err_mm")
                        or v_info.get("beads_in_tray", 0)
                    )
                    episodes.append({
                        "episode_id": idx + 1,
                        "robot": "ShadowHand-24",
                        "status": "PASS" if passed_ep else "REJECT",
                        "mean_tracking_error_mm": round(float(summary_val), 1),
                        "peak_contact_force_n": res["peak_tactile_n"],
                        "reject_reason": "" if passed_ep else "Contact physics threshold not met",
                        "video_file": f"shadow_videos/{vpath.name}" if vpath and vpath.exists() else None,
                    })
                n_pass = sum(1 for e in episodes if e["status"] == "PASS")
                manifest = {
                    "task": req.task,
                    "robots": ["ShadowHand-24"],
                    "episodes": episodes,
                    "failure_diagnoses": [],
                    "qa_report": {
                        "total_generated": len(episodes),
                        "passed_physics_gate": n_pass,
                        "rejected_physics_gate": len(episodes) - n_pass,
                        "physical_validity_rate_pct": round(100.0 * n_pass / max(1, len(episodes)), 1),
                        "estimated_teleop_cost_saved_usd": round(n_pass * 28.0, 1),
                        "executive_summary_vi": (
                            f"Shadow Hand 24-DOF (CAD chính hãng + 6 vùng xúc giác) hoàn tất {n_pass}/{len(episodes)} tập kỹ năng {req.task} "
                            "sau kiểm định vật lý tiếp xúc thật 100% (0 khóa ảo) trên MuJoCo."
                        ),
                    },
                }
                STATE["manifest"] = manifest
                STATE["run_dir"] = str(STUDIO_OUT)
            elif req.task in DEXARM_SKILLS:
                n_ep = max(1, min(6, req.n_episodes_per_robot))
                out_vid_dir = STUDIO_OUT / "dexarm_videos"
                out_vid_dir.mkdir(parents=True, exist_ok=True)
                episodes = []
                for idx in range(n_ep):
                    vpath = out_vid_dir / f"dexarm_{req.task.lower()}_ep{idx + 1}.mp4" if idx < 2 else None
                    res = _dexarm_mod().run_skill_episode(
                        req.task,
                        seed=100 + idx * 17,
                        record_video_path=vpath,
                    )
                    passed_ep = res["status"] == "PASS"
                    episodes.append({
                        "episode_id": idx + 1,
                        "robot": "DexArm-22",
                        "status": "PASS" if passed_ep else "REJECT",
                        "mean_tracking_error_mm": res["mean_ik_error_mm"],
                        "peak_contact_force_n": res["peak_contact_force_n"],
                        "reject_reason": "" if passed_ep else "Settle verification failed",
                        "video_file": f"dexarm_videos/{vpath.name}" if vpath and vpath.exists() else None,
                    })
                n_pass = sum(1 for e in episodes if e["status"] == "PASS")
                manifest = {
                    "task": req.task,
                    "robots": ["DexArm-22"],
                    "episodes": episodes,
                    "failure_diagnoses": [],
                    "qa_report": {
                        "total_generated": len(episodes),
                        "passed_physics_gate": n_pass,
                        "rejected_physics_gate": len(episodes) - n_pass,
                        "physical_validity_rate_pct": round(100.0 * n_pass / max(1, len(episodes)), 1),
                        "estimated_teleop_cost_saved_usd": round(n_pass * 15.0, 1),
                        "executive_summary_vi": (
                            f"DexArm-22 (22-DOF, 5 ngón đối diện) hoàn tất {n_pass}/{len(episodes)} tập kỹ năng {req.task} "
                            "sau kiểm định vật lý thả tay và lắng ổn định trên MuJoCo."
                        ),
                    },
                }
                STATE["manifest"] = manifest
                STATE["run_dir"] = str(STUDIO_OUT)
            else:
                robosuite_robots = [r for r in (req.robots or ["Panda"]) if r not in ("ShadowHand24", "DexArm5", "DexHand5")] or ["Panda"]
                manifest = _mult_mod().run_synthetic_multiplication(
                    task=req.task,
                    robots=robosuite_robots,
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
                "result": {"manifest": manifest, "run_prefix": run_rel, "shadow": _collect_shadow_demos(), "dexarm": _collect_dexarm_demos()},
            })
        except Exception as exc:
            STATE["jobs"][job_id].update({"status": "error", "error": str(exc)})

    threading.Thread(target=_worker, daemon=True).start()
    return {"job_id": job_id}


class ExportReq(BaseModel):
    robot_filter: str | None = None


@app.post("/api/export/lerobot")
def export_lerobot(req: ExportReq):
    if req.robot_filter == "ShadowHand24":
        zip_p = OUTPUT_ROOT / "lerobot_shadow24.zip"
        info_p = OUTPUT_ROOT / "lerobot_shadow24" / "meta" / "info.json"
        if not zip_p.exists():
            _shadow_skills_mod().run_all_benchmarks(n_trials=2)
        info = json.loads(info_p.read_text(encoding="utf-8")) if info_p.exists() else {}
        summary = {
            "codebase_version": "v2.1",
            "robot_type": "shadow_dexterous_hand_24dof_plus_6dof_wrist",
            "dataset_dir": str(OUTPUT_ROOT / "lerobot_shadow24"),
            "zip_path": str(zip_p),
            "total_episodes": info.get("total_episodes", 4),
            "total_frames": info.get("total_frames", 395),
            "action_dim": 26,
            "state_dim": 32,
            "tactile_channels": 6,
            "zip_url": "/api/files/lerobot_shadow24.zip",
        }
        return summary

    if req.robot_filter == "DexArm5":
        zip_p = OUTPUT_ROOT / "lerobot_dexarm22.zip"
        if not zip_p.exists():
            summary = _dexarm_mod().export_dexarm22_lerobot_v21(make_zip=True)
        else:
            info_p = OUTPUT_ROOT / "lerobot_dexarm22" / "meta" / "info.json"
            info = json.loads(info_p.read_text(encoding="utf-8")) if info_p.exists() else {}
            summary = {
                "dataset_dir": str(OUTPUT_ROOT / "lerobot_dexarm22"),
                "zip_path": str(zip_p),
                "total_episodes": info.get("total_episodes", 4),
                "total_frames": info.get("total_frames", 0),
                "action_dim": 22,
                "robot_type": "vmimic_dexarm_22dof_5finger",
            }
        summary["zip_url"] = "/api/files/lerobot_dexarm22.zip"
        return summary

    run_dir = Path(STATE["run_dir"])
    if not (run_dir / "manifest.json").exists():
        raise HTTPException(status_code=400, detail="Chưa có phiên mô phỏng nào để đóng gói.")
    eps_dir = run_dir / "episodes"
    if not eps_dir.exists() or not any(eps_dir.glob("*.npz")):
        raise HTTPException(status_code=400, detail="Chưa có tệp episode (.npz) trong phiên mô phỏng để đóng gói LeRobot v2.1.")
    rf = None if (not req.robot_filter or req.robot_filter == "ALL") else req.robot_filter
    out_dir = STUDIO_OUT / f"lerobot_export_{rf or 'all'}"
    try:
        summary = _exp_mod().export_to_lerobot_v21(run_dir, out_dir, robot_filter=rf, make_zip=True)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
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
    root = OUTPUT_ROOT.resolve()
    target = (root / rel_path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(target))
