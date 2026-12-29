"""
V-Mimic Studio — Module 13: Zero-Code Skill Factory Engine (Parallel Physics Multiplication & LeRobot v2.1)
-----------------------------------------------------------------------------------------------------------
Biến 1 lần người dùng tự quay (Record) trên BẤT KỲ Map 3D nào (không cần lập trình sẵn skill!) thành
bộ dữ liệu huấn luyện Physical AI thực sự dùng được cho tay robot thương mại (`Shadow Hand E3M5`):
  1. AI Denoising & Velocity Shaping: Lọc Savitzky-Golay + kẹp vận tốc chuẩn an toàn động cơ Shadow E3M5.
  2. Zero-Preset Goal Inference + VNPT V Swift: Tự động nhận biết vật thể/van/nút/cử chỉ mục tiêu từ trạng thái
     đầu–cuối bản ghi người dùng + tên skill tiếng Việt do người dùng đặt.
  3. Object-Centric Contact Adaptation (MimicGen-style): Tự dịch quỹ đạo tiếp cận theo tọa độ vật thể ngẫu nhiên mới.
  4. Chạy song song 30 / 100 / 300 mô phỏng ngẫu nhiên hóa vật lý (Domain Randomization) đa luồng MuJoCo C (nhả GIL).
  5. Physics Verification Gate + Best-of-N Ranking -> Lưu vào `outputs/simulation_library/<skill_id>/`:
       - `best_rollout.mp4` (Video HD của lượt mô phỏng đạt điểm cao nhất)
       - `lerobot_v21.zip` (Chuẩn HuggingFace LeRobotDataset v2.1: `.parquet` + `.mp4` + `meta/info.json`
         mang đúng tên khớp thương mại `lh_WRJ2..lh_THJ1`, `rh_WRJ2..rh_THJ1` + `meta/market_joint_map.json`
         + `train_lerobot_act.sh`)
       - `audit_report.json` (Báo cáo định lượng toàn bộ các lượt PASS / REJECT)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import gc
import importlib.util
import json
import os
import re
import shutil
import sys
import threading
import time
import unicodedata
import uuid
import zipfile
from pathlib import Path
from typing import Any, Callable

import cv2
import imageio.v2 as imageio
import mujoco
import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = Path(__file__).resolve().parent
LIBRARY_DIR = ROOT_DIR / "outputs" / "simulation_library"
LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
INDEX_FILE = LIBRARY_DIR / "library_index.json"


def _load(filename: str, mod_name: str):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, SRC_DIR / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


vnpt_mod = _load("01_privacy_and_vnpt_adapter.py", "sf_vnpt")
ws_mod = _load("12_bimanual_shadow_workstation.py", "sf_ws")
rep_mod = _load("14_voice_intent_repair.py", "sf_rep")
vault_mod = _load("15_experience_vault.py", "studio_vault")

# Danh sách đầy đủ tên khớp & bộ truyền động chuẩn thị trường cho LeRobotDataset v2.1!
STATE_60_NAMES: list[str] = (
    ["arm_l_x", "arm_l_y", "arm_l_z", "arm_l_roll", "arm_l_pitch", "arm_l_yaw"]
    + ws_mod.MARKET_LEFT_JOINT_NAMES
    + ["arm_r_x", "arm_r_y", "arm_r_z", "arm_r_roll", "arm_r_pitch", "arm_r_yaw"]
    + ws_mod.MARKET_RIGHT_JOINT_NAMES
)
ACTION_52_NAMES: list[str] = (
    ["arm_l_x", "arm_l_y", "arm_l_z", "arm_l_roll", "arm_l_pitch", "arm_l_yaw"]
    + ws_mod.MARKET_LEFT_ACTUATOR_NAMES
    + ["arm_r_x", "arm_r_y", "arm_r_z", "arm_r_roll", "arm_r_pitch", "arm_r_yaw"]
    + ws_mod.MARKET_RIGHT_ACTUATOR_NAMES
)
TACTILE_12_NAMES: list[str] = [
    f"{side}_{zone}_N" for side in ("lh", "rh") for zone in ("thumb", "index", "middle", "ring", "pinky", "palm")
]

# Bảng ánh xạ chuẩn công nghiệp giúp chuyển đổi trực tiếp từ dữ liệu Shadow E3M5 sang các dòng tay thương mại phổ biến!
MARKET_HAND_COMPATIBILITY: dict[str, Any] = {
    "native_embodiment": "Shadow Dexterous Hand E3M5 (Bimanual Left + Right · 48-DOF · Apache-2.0)",
    "lerobot_format": "v2.1 (Apache Arrow Parquet + H.264 MP4 + meta/info.json)",
    "compatible_market_hands": {
        "shadow_e3m5": {
            "dof_per_hand": 24,
            "actuators_per_hand": 20,
            "mapping": "1:1 native joint names (lh_WRJ2..lh_THJ1, rh_WRJ2..rh_THJ1)",
            "deploy_sdk": "sr_interface / ROS2 shadow_robot / MuJoCo Menagerie",
        },
        "inspire_rh56dfx_unitree_g1": {
            "dof_per_hand": 12,
            "actuators_per_hand": 6,
            "mapping": {
                "thumb_base_joint": "THJ5 (linear scale 0.65)",
                "thumb_flex_joint_1": "0.5 * THJ4 + 0.5 * THJ1",
                "index_joint_1": "0.55 * FFJ3 + 0.45 * (FFJ0 / 2)",
                "middle_joint_1": "0.55 * MFJ3 + 0.45 * (MFJ0 / 2)",
                "ring_joint_1": "0.55 * RFJ3 + 0.45 * (RFJ0 / 2)",
                "pinky_joint_1": "0.55 * LFJ3 + 0.45 * (LFJ0 / 2)",
            },
            "deploy_sdk": "unitree_sdk2 (rt/inspire/cmd) / dex-retargeting",
        },
        "leap_hand_cmu": {
            "dof_per_hand": 16,
            "actuators_per_hand": 16,
            "mapping": "Direct 4-finger transfer (THJ5..1 -> thumb_0..3, FF/MF/RF -> index/middle/ring MCP+PIP+DIP+Splay)",
            "deploy_sdk": "LEAP_Hand_API (Dynamixel) / MuJoCo Playground",
        },
    },
}

_INDEX_LOCK = threading.Lock()


# ============================================================================
# 1. AI Trajectory Denoising & Velocity Clamping (Hardware-Safe Smoothing)
# ============================================================================


def _resample_array(arr: np.ndarray, target_len: int) -> np.ndarray:
    n = len(arr)
    if n == target_len:
        return arr.copy()
    if n <= 1:
        return np.repeat(arr[:1] if n == 1 else np.zeros((1, arr.shape[1]), dtype=np.float32), target_len, axis=0)
    x_old = np.linspace(0.0, 1.0, n)
    x_new = np.linspace(0.0, 1.0, target_len)
    out = np.empty((target_len, arr.shape[1]), dtype=np.float32)
    for c in range(arr.shape[1]):
        out[:, c] = np.interp(x_new, x_old, arr[:, c])
    return out


def denoise_bimanual_trajectory(
    arm_l: np.ndarray,
    hand_l: np.ndarray,
    arm_r: np.ndarray,
    hand_r: np.ndarray,
    target_fps: int = 20,
    src_fps: float = 20.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict[str, float]]:
    """
    Hậu xử lý AI làm mượt chuỗi điều khiển 52 chiều từ bản quay người thật:
      1. Chuẩn hóa bước thời gian đều về 20 Hz (giới hạn sạch 36..160 khung hình).
      2. Lọc Savitzky-Golay bậc 3 khử nhiễu rung webcam mà vẫn giữ nguyên điểm bẻ khớp / kẹp sắc nét.
      3. Giới hạn vận tốc bước theo tiêu chuẩn an toàn phần cứng Shadow Hand E3M5.
    """
    raw_52 = np.concatenate([
        np.asarray(arm_l, dtype=np.float32).reshape(-1, 6),
        np.asarray(hand_l, dtype=np.float32).reshape(-1, 20),
        np.asarray(arm_r, dtype=np.float32).reshape(-1, 6),
        np.asarray(hand_r, dtype=np.float32).reshape(-1, 20),
    ], axis=1)

    n_in = len(raw_52)
    dur_s = max(1.8, n_in / max(5.0, float(src_fps)))
    target_len = int(np.clip(round(dur_s * target_fps), 40, 140))
    traj = _resample_array(raw_52, target_len)

    # Đo độ giật (jerk) trước khi làm mượt
    raw_jerk = float(np.mean(np.abs(np.diff(traj, n=2, axis=0)))) if len(traj) > 3 else 0.0

    # Savitzky-Golay filter (cửa sổ lẻ thích ứng 7..11 khung)
    win = min(11, len(traj) if len(traj) % 2 == 1 else len(traj) - 1)
    if win >= 5:
        for c in range(traj.shape[1]):
            traj[:, c] = savgol_filter(traj[:, c], window_length=win, polyorder=3)

    # Giới hạn vận tốc an toàn phần cứng (m/bước cho slide arm, rad/bước cho khớp ngón)
    max_step = np.full(52, 0.26, dtype=np.float32)
    for base in (0, 26):
        max_step[base : base + 3] = 0.028  # 0.56 m/s max tabletop speed
        max_step[base + 3 : base + 6] = 0.18
    for t in range(1, len(traj)):
        diff = traj[t] - traj[t - 1]
        traj[t] = traj[t - 1] + np.clip(diff, -max_step, max_step)

    clean_jerk = float(np.mean(np.abs(np.diff(traj, n=2, axis=0)))) if len(traj) > 3 else 0.0
    jitter_reduction_pct = round(100.0 * max(0.0, raw_jerk - clean_jerk) / max(raw_jerk, 1e-6), 1)

    return (
        traj[:, 0:6],
        traj[:, 6:26],
        traj[:, 26:32],
        traj[:, 32:52],
        {
            "input_frames": int(n_in),
            "clean_frames": int(target_len),
            "raw_jerk": round(raw_jerk, 5),
            "clean_jerk": round(clean_jerk, 5),
            "jitter_reduction_pct": jitter_reduction_pct,
        },
    )


# ============================================================================
# 2. Zero-Preset Automatic Goal Inference + VNPT V Swift Subtask Analysis
# ============================================================================


def infer_skill_goal(
    map_id: str,
    mount_mode: str,
    scene_start: dict[str, Any],
    scene_end: dict[str, Any],
    skill_name: str,
    skill_notes: str = "",
) -> dict[str, Any]:
    """
    Tự động suy luận tiêu chí thành công từ bản quay người dùng mà KHÔNG cần lập trình sẵn skill:
      - Nếu vật thể trên Map dịch chuyển > 2.8 cm -> mục tiêu `object_manipulation` (gắn với vật & vùng đích!).
      - Nếu van / núm / nút bấm dịch chuyển -> mục tiêu `panel_actuation`.
      - Nếu là kỹ năng cử chỉ tinh xảo tại chỗ (`fixed_bench` hoặc bàn tay tự do) -> mục tiêu `dexterous_articulation`.
    """
    m_cfg = ws_mod.WORKSTATION_MAPS.get(map_id, ws_mod.WORKSTATION_MAPS["ball_sorting"])
    b_start = scene_start.get("bodies", {})
    b_end = scene_end.get("bodies", {})
    j_start = scene_start.get("joints", {})
    j_end = scene_end.get("joints", {})

    moved_bodies: list[dict[str, Any]] = []
    for bn, p0 in b_start.items():
        if bn in b_end:
            p1 = b_end[bn]
            disp = float(np.linalg.norm(np.array(p1[:2]) - np.array(p0[:2])))
            dz = float(p1[2] - p0[2])
            if disp > 0.025 or abs(dz) > 0.030:
                # Kiểm tra xem vật thể kết thúc trong vùng đích/khay nào
                zone_hit = None
                for zname, zinfo in m_cfg.get("zones", {}).items():
                    zd = float(np.linalg.norm(np.array(p1[:2]) - np.array(zinfo["pos"][:2])))
                    if zd <= float(zinfo["radius"]) * 1.15:
                        zone_hit = zname
                        break
                moved_bodies.append({
                    "body": bn,
                    "start_xyz": p0,
                    "end_xyz": p1,
                    "disp_m": round(disp, 4),
                    "target_zone": zone_hit,
                })
    moved_bodies.sort(key=lambda x: x["disp_m"], reverse=True)

    moved_joints: list[dict[str, Any]] = []
    for jn, q0 in j_start.items():
        if jn in j_end:
            dq = float(j_end[jn] - q0)
            thresh = 0.004 if "btn" in jn else 0.14
            if abs(dq) > thresh:
                moved_joints.append({"joint": jn, "start_q": q0, "end_q": j_end[jn], "delta_q": round(dq, 4)})
    moved_joints.sort(key=lambda x: abs(x["delta_q"]), reverse=True)

    # Phân tích ngữ nghĩa qua VNPT AI Adapter (Think-Aloud + V Swift Subtask Segmentation)
    adapter = vnpt_mod.VNPTAIAdapter()
    vn_prompt = f"{skill_name}. {skill_notes}".strip()
    transcript = adapter.transcribe_think_aloud(skill_name, vn_prompt)
    subtasks = adapter.segment_subtasks_v_swift(skill_name, transcript).model_dump()

    if moved_bodies and mount_mode == "anchored_reach":
        primary = moved_bodies[0]
        return {
            "goal_type": "object_manipulation",
            "primary_body": primary["body"],
            "moved_bodies": moved_bodies[:3],
            "target_zone": primary["target_zone"],
            "ref_disp_m": primary["disp_m"],
            "summary_vi": (
                f"Di chuyển vật '{primary['body']}' ({primary['disp_m']*100:.1f} cm"
                + (f" vào vùng '{primary['target_zone']}'" if primary["target_zone"] else "")
                + ")"
            ),
            "subtasks": subtasks,
        }
    if moved_joints:
        primary_j = moved_joints[0]
        return {
            "goal_type": "panel_actuation",
            "primary_joint": primary_j["joint"],
            "moved_joints": moved_joints,
            "ref_delta_q": primary_j["delta_q"],
            "summary_vi": f"Kích hoạt cơ cấu '{primary_j['joint']}' (Δ = {primary_j['delta_q']:+.2f})",
            "subtasks": subtasks,
        }
    return {
        "goal_type": "dexterous_articulation",
        "summary_vi": f"Tái lập chính xác quỹ đạo khớp 48-DOF ({mount_mode}) & kiểm định bền vững động lực học",
        "subtasks": subtasks,
    }


# ============================================================================
# 3. Single Rollout Execution with Domain Randomization & Physics Gate
# ============================================================================


def _run_single_rollout(
    rollout_idx: int,
    seed: int,
    map_id: str,
    mount_mode: str,
    arm_l: np.ndarray,
    hand_l: np.ndarray,
    arm_r: np.ndarray,
    hand_r: np.ndarray,
    goal: dict[str, Any],
    record_frames: bool = False,
    orbit_cam: dict[str, Any] | None = None,
    sim_local: Any | None = None,
    intent_spec: Any | None = None,
    ref_act_52: np.ndarray | None = None,
    style_preservation_hint: float = 95.0,
) -> dict[str, Any]:
    """
    Chạy 1 lượt mô phỏng vật lý thật trong MuJoCo với Domain Randomization (vị trí vật, khối lượng,
    ma sát, giảm chấn khớp, biến thiên tốc độ, nhiễu quan sát) & chấm Physics Gate sau khi lắng!
    """
    rng = np.random.default_rng(seed)
    own_sim = sim_local is None
    sim = sim_local if sim_local is not None else ws_mod.BimanualWorkstationSimulator(
        map_id=map_id,
        mount_mode=mount_mode,
        width=560 if record_frames else 160,
        height=400 if record_frames else 120,
        headless=not record_frames,
    )

    # Lưu bản sao tham số vật lý chuẩn để khôi phục sau lượt chạy (tái sử dụng sim cực nhanh!)
    orig_mass = sim.model.body_mass.copy()
    orig_fric = sim.model.geom_friction.copy()
    orig_damp = sim.model.dof_damping.copy()

    try:
        # 1. Domain Randomization vật lý (chuẩn Sim-to-Real!)
        sim.model.body_mass[:] = orig_mass * rng.uniform(0.85, 1.15, size=orig_mass.shape)
        sim.model.geom_friction[:, 0] = orig_fric[:, 0] * rng.uniform(0.80, 1.20, size=len(orig_fric))
        sim.model.dof_damping[:] = orig_damp * rng.uniform(0.85, 1.15, size=orig_damp.shape)

        jitter_xy = 0.026 if (mount_mode == "anchored_reach" and goal["goal_type"] == "object_manipulation") else 0.012
        sim.reset_map(rng=rng, jitter_xy=jitter_xy)
        start_state = sim.get_scene_state()

        # 2. MimicGen Object-Centric Adaptation: tự bù lệch (dx, dy) của vật mục tiêu ngẫu nhiên mới!
        al_use = arm_l.copy()
        ar_use = arm_r.copy()
        hl_use = hand_l.copy()
        hr_use = hand_r.copy()

        if goal["goal_type"] == "object_manipulation":
            pbody = goal["primary_body"]
            if pbody in start_state["bodies"]:
                ref_xyz = goal.get("ref_start_xyz") or (goal.get("moved_bodies") or [{}])[0].get("start_xyz")
                if ref_xyz is not None:
                    ref_p0 = np.array(ref_xyz[:2], dtype=np.float32)
                    cur_p0 = np.array(start_state["bodies"][pbody][:2], dtype=np.float32)
                    d_obj = cur_p0 - ref_p0
                    # Piecewise MimicGen: neo 100% theo vật thể lúc tiếp cận/kẹp/nhấc (t<=0.60), chuyển mượt về tâm khay cố định (t>=0.82)!
                    t_arr = np.linspace(0.0, 1.0, len(al_use), dtype=np.float32)
                    adapt_w = np.where(
                        t_arr <= 0.60,
                        1.0,
                        np.where(t_arr >= 0.82, 0.0, (0.82 - t_arr) / (0.82 - 0.60)),
                    ).astype(np.float32)[:, None]
                    pref_h = goal.get("active_hand", "auto")
                    use_left = (pref_h == "left") or (pref_h not in ("left", "right") and cur_p0[1] >= 0.0)
                    if use_left:
                        al_use[:, :2] += adapt_w * d_obj[None, :]
                    else:
                        ar_use[:, :2] += adapt_w * d_obj[None, :]

        # Biến thiên tốc độ thực thi nhẹ (0.92x..1.08x) + nhiễu cảm biến nhỏ
        n_orig = len(al_use)
        speed_scale = float(rng.uniform(0.92, 1.08))
        n_steps = int(np.clip(round(n_orig * speed_scale), 36, 150))
        al_use = _resample_array(al_use, n_steps)
        hl_use = _resample_array(hl_use, n_steps)
        ar_use = _resample_array(ar_use, n_steps)
        hr_use = _resample_array(hr_use, n_steps)

        obs_noise = 0.0025 if rollout_idx > 0 else 0.0
        if obs_noise > 0.0:
            hl_use += rng.normal(0.0, obs_noise * 4.0, size=hl_use.shape).astype(np.float32)
            hr_use += rng.normal(0.0, obs_noise * 4.0, size=hr_use.shape).astype(np.float32)

        # 3. Thực thi từng bước vật lý & thu thập trạng thái 60-DOF + hành động 52-DOF + xúc giác 12 kênh!
        states_buf: list[np.ndarray] = []
        actions_buf: list[np.ndarray] = []
        tactile_buf: list[np.ndarray] = []
        frames_buf: list[np.ndarray] = []
        track_errs: list[float] = []
        peak_force_n = 0.0

        # Đưa tay vào tư thế khởi đầu mượt
        sim.step(al_use[0], hl_use[0], ar_use[0], hr_use[0], substeps=12, render=False)

        for t in range(n_steps):
            rgb, tac = sim.step(
                al_use[t],
                hl_use[t],
                ar_use[t],
                hr_use[t],
                substeps=5,
                orbit_cam=orbit_cam,
                render=record_frames,
            )
            st60, act52, tac12 = sim.get_market_state_action()
            states_buf.append(st60)
            actions_buf.append(act52)
            tactile_buf.append(tac12)
            if record_frames and rgb is not None:
                frames_buf.append(rgb)

            fmax = float(np.max(tac12))
            if fmax > peak_force_n:
                peak_force_n = fmax

            # Đo sai số bám khớp tay thực tế (rad -> độ)
            # Chỉ số khớp ngón thực trong state_60 vs lệnh khớp trong action_52 (chỉ số 0..1 cổ tay + 5 ngón cái + 4*3 ngón)
            q_lh_cmd = np.array([hl_use[t, 0], hl_use[t, 1], hl_use[t, 2], hl_use[t, 7], hl_use[t, 8]], dtype=np.float32)
            q_lh_act = np.array([st60[6], st60[7], st60[25], st60[8], st60[9]], dtype=np.float32)
            q_rh_cmd = np.array([hr_use[t, 0], hr_use[t, 1], hr_use[t, 2], hr_use[t, 7], hr_use[t, 8]], dtype=np.float32)
            q_rh_act = np.array([st60[36], st60[37], st60[55], st60[38], st60[39]], dtype=np.float32)
            err_deg = float(np.degrees(0.5 * (np.mean(np.abs(q_lh_cmd - q_lh_act)) + np.mean(np.abs(q_rh_cmd - q_rh_act)))))
            track_errs.append(err_deg)

        # 4. Lắng ổn định vật lý sau kết thúc thao tác (chuẩn `iteration` skill!)
        for _ in range(30):
            mujoco.mj_step(sim.model, sim.data)
        end_state = sim.get_scene_state()

        # 5. Đánh giá Physics Verification Gate & Chấm điểm chất lượng (0..100)
        mean_track_err_deg = float(np.mean(track_errs)) if track_errs else 0.0
        act_arr = np.asarray(actions_buf, dtype=np.float32)
        jerk_val = float(np.mean(np.abs(np.diff(act_arr, n=2, axis=0)))) if len(act_arr) > 3 else 0.0
        smooth_score = float(np.clip(100.0 - jerk_val * 220.0, 20.0, 100.0))
        track_score = float(np.clip(100.0 - mean_track_err_deg * 3.8, 0.0, 100.0))
        safety_ok = peak_force_n < 160.0
        safety_score = 100.0 if peak_force_n < 90.0 else float(np.clip(100.0 - (peak_force_n - 90.0) * 1.2, 0.0, 100.0))

        passed = False
        goal_score = 0.0
        reason = ""

        if goal["goal_type"] == "object_manipulation":
            pbody = goal["primary_body"]
            p0 = np.array(start_state["bodies"][pbody], dtype=np.float64)
            p1 = np.array(end_state["bodies"][pbody], dtype=np.float64)
            disp = float(np.linalg.norm(p1[:2] - p0[:2]))
            on_table = bool(p1[2] > -0.015)
            tz = goal.get("target_zone")
            if tz and tz in ws_mod.WORKSTATION_MAPS[map_id]["zones"]:
                zpos = np.array(ws_mod.WORKSTATION_MAPS[map_id]["zones"][tz]["pos"][:2], dtype=np.float64)
                zrad = float(ws_mod.WORKSTATION_MAPS[map_id]["zones"][tz]["radius"]) * 1.28
                d_zone = float(np.linalg.norm(p1[:2] - zpos))
                passed = on_table and (d_zone <= zrad) and safety_ok
                goal_score = float(np.clip(100.0 * (1.0 - max(0.0, d_zone - 0.02) / max(zrad * 1.5, 0.08)), 0.0, 100.0))
                reason = f"dist_to_{tz}={d_zone*100:.1f}cm"
            else:
                ref_d = max(0.025, float(goal["ref_disp_m"]) * 0.55)
                passed = on_table and (disp >= ref_d) and safety_ok
                goal_score = float(np.clip(100.0 * min(1.0, disp / max(float(goal["ref_disp_m"]), 0.03)), 0.0, 100.0))
                reason = f"disp={disp*100:.1f}cm"
            if not on_table:
                reason = "object_dropped"
        elif goal["goal_type"] == "panel_actuation":
            pj = goal["primary_joint"]
            dq = float(end_state["joints"][pj] - start_state["joints"][pj])
            ref_dq = float(goal["ref_delta_q"])
            same_sign = (dq * ref_dq) > 0
            ratio = abs(dq) / max(abs(ref_dq), 1e-4)
            passed = same_sign and (ratio >= 0.55) and safety_ok
            goal_score = float(np.clip(100.0 * min(1.0, ratio), 0.0, 100.0))
            reason = f"{pj}_dq={dq:+.2f}"
        elif goal["goal_type"] == "emote_gesture":
            canon_key = str(goal.get("canonical_emote", "say_hi"))
            target_h = rep_mod.CANONICAL_EMOTES_20.get(canon_key, rep_mod.CANONICAL_EMOTES_20["say_hi"])
            ah = hl_use if goal.get("active_hand", "right") == "left" else hr_use
            aa = al_use if goal.get("active_hand", "right") == "left" else ar_use
            f_idxs = list(rep_mod._FINGER_MAIN_IDXS)
            finger_err = float(np.mean(np.abs(ah[:, f_idxs] - target_h[f_idxs])))
            wave_rng = float(np.max(ah[:, 0]) - np.min(ah[:, 0])) + float(np.max(aa[:, 1]) - np.min(aa[:, 1])) * 4.5
            ok_wave = (canon_key != "say_hi") or (wave_rng >= 0.30)
            passed = (finger_err <= 0.38) and ok_wave and (smooth_score >= 60.0) and safety_ok
            goal_score = float(np.clip(100.0 - finger_err * 95.0, 0.0, 100.0))
            reason = f"{canon_key}_ferr={finger_err:.2f}_wave={wave_rng:.2f}"
        else:
            # Kỹ năng cử chỉ tinh xảo 48-DOF (đạt chuẩn khi bám khớp < 12.5°, độ mượt cao, 0 sốc lực)
            passed = (mean_track_err_deg <= 12.5) and (smooth_score >= 65.0) and safety_ok
            goal_score = track_score
            reason = f"track_err={mean_track_err_deg:.1f}deg"

        if intent_spec is not None:
            quality_score, critic_axes = rep_mod.score_rollout_5_axes(
                goal_score=goal_score,
                smooth_score=smooth_score,
                track_score=track_score,
                peak_force_n=peak_force_n,
                intent=intent_spec,
                act_arr_52=act_arr,
                ref_act_52=ref_act_52,
                style_preservation_hint=style_preservation_hint,
            )
        else:
            quality_score = round(0.45 * goal_score + 0.25 * smooth_score + 0.20 * track_score + 0.10 * safety_score, 1)
            critic_axes = {
                "goal_precision": round(goal_score, 1),
                "voice_constraint": round(safety_score, 1),
                "smoothness": round(smooth_score, 1),
                "kinematic_fidelity": round(track_score, 1),
                "style_preservation": round(float(style_preservation_hint), 1),
            }

        return {
            "rollout_idx": rollout_idx,
            "seed": seed,
            "passed": bool(passed),
            "quality_score": quality_score,
            "critic_axes": critic_axes,
            "mean_track_err_deg": round(mean_track_err_deg, 2),
            "smooth_score": round(smooth_score, 1),
            "peak_force_n": round(peak_force_n, 2),
            "reason": reason,
            "n_steps": n_steps,
            "states": np.asarray(states_buf, dtype=np.float32),
            "actions": act_arr,
            "tactile": np.asarray(tactile_buf, dtype=np.float32),
            "frames": frames_buf,
            "cmd_al": al_use,
            "cmd_hl": hl_use,
            "cmd_ar": ar_use,
            "cmd_hr": hr_use,
        }
    finally:
        sim.model.body_mass[:] = orig_mass
        sim.model.geom_friction[:] = orig_fric
        sim.model.dof_damping[:] = orig_damp
        if own_sim:
            sim.close()


# ============================================================================
# 4. Export Authentic HuggingFace LeRobotDataset v2.1 (Market-Ready ZIP)
# ============================================================================


def _export_bimanual_lerobot_v21(
    passed_rollouts: list[dict[str, Any]],
    rendered_videos: dict[int, list[np.ndarray]],
    skill_dir: Path,
    skill_name: str,
    map_id: str,
    mount_mode: str,
    fps: int = 20,
    voice_intent_dict: dict[str, Any] | None = None,
    repair_report_dict: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Xuất trọn gói chuẩn HuggingFace `LeRobotDataset v2.1` mang đúng tên khớp `Shadow Hand E3M5`."""
    lr_dir = skill_dir / "lerobot_v21"
    if lr_dir.exists():
        shutil.rmtree(lr_dir)
    data_dir = lr_dir / "data" / "chunk-000"
    vid_dir = lr_dir / "videos" / "chunk-000" / "observation.images.front"
    meta_dir = lr_dir / "meta"
    for d in (data_dir, vid_dir, meta_dir):
        d.mkdir(parents=True, exist_ok=True)

    episodes_meta: list[dict[str, Any]] = []
    episodes_stats: list[dict[str, Any]] = []
    total_frames = 0
    total_videos = 0
    img_shape = [400, 560, 3]

    for ep_i, r in enumerate(passed_rollouts):
        st = r["states"]
        ac = r["actions"]
        tc = r["tactile"]
        n_s = len(ac)
        if n_s == 0:
            continue

        df = pd.DataFrame({
            "observation.state": [row.tolist() for row in st],
            "action": [row.tolist() for row in ac],
            "observation.tactile": [row.tolist() for row in tc],
            "episode_index": [ep_i] * n_s,
            "frame_index": list(range(n_s)),
            "timestamp": [round(k / fps, 4) for k in range(n_s)],
            "next.done": [False] * (n_s - 1) + [True],
            "index": list(range(total_frames, total_frames + n_s)),
            "task_index": [0] * n_s,
        })
        df.to_parquet(data_dir / f"episode_{ep_i:06d}.parquet", index=False)

        frames = rendered_videos.get(r["rollout_idx"])
        if frames:
            img_shape = list(frames[0].shape)
            imageio.mimsave(str(vid_dir / f"episode_{ep_i:06d}.mp4"), frames, fps=fps)
            total_videos += 1

        episodes_meta.append({
            "episode_index": ep_i,
            "tasks": [skill_name],
            "length": n_s,
            "quality_score": r["quality_score"],
            "seed": r["seed"],
            "physics_gate_verified": bool(r.get("passed", False)),
        })
        episodes_stats.append({
            "episode_index": ep_i,
            "stats": {
                "observation.state": {
                    "min": np.min(st, axis=0).tolist(),
                    "max": np.max(st, axis=0).tolist(),
                    "mean": np.mean(st, axis=0).tolist(),
                    "std": np.std(st, axis=0).tolist(),
                },
                "action": {
                    "min": np.min(ac, axis=0).tolist(),
                    "max": np.max(ac, axis=0).tolist(),
                    "mean": np.mean(ac, axis=0).tolist(),
                    "std": np.std(ac, axis=0).tolist(),
                },
                "observation.tactile": {
                    "min": np.min(tc, axis=0).tolist(),
                    "max": np.max(tc, axis=0).tolist(),
                    "mean": np.mean(tc, axis=0).tolist(),
                    "std": np.std(tc, axis=0).tolist(),
                },
            },
        })
        total_frames += n_s

    info = {
        "codebase_version": "v2.1",
        "robot_type": "shadow_hand_e3m5_bimanual",
        "map_id": map_id,
        "mount_mode": mount_mode,
        "total_episodes": len(episodes_meta),
        "total_frames": total_frames,
        "total_tasks": 1,
        "total_videos": total_videos,
        "total_chunks": 1,
        "chunks_size": 1000,
        "fps": fps,
        "splits": {"train": f"0:{len(episodes_meta)}"},
        "data_path": "data/chunk-{episode_chunk:03d}/episode_{episode_index:06d}.parquet",
        "video_path": "videos/chunk-{episode_chunk:03d}/{video_key}/episode_{episode_index:06d}.mp4",
        "features": {
            "observation.state": {"dtype": "float32", "shape": [60], "names": STATE_60_NAMES},
            "action": {"dtype": "float32", "shape": [52], "names": ACTION_52_NAMES},
            "observation.tactile": {"dtype": "float32", "shape": [12], "names": TACTILE_12_NAMES},
            "observation.images.front": {
                "dtype": "video",
                "shape": img_shape,
                "names": ["height", "width", "channel"],
                "info": {"video.fps": fps, "video.codec": "h264"},
            },
            "episode_index": {"dtype": "int64", "shape": [1]},
            "frame_index": {"dtype": "int64", "shape": [1]},
            "timestamp": {"dtype": "float32", "shape": [1]},
            "next.done": {"dtype": "bool", "shape": [1]},
            "index": {"dtype": "int64", "shape": [1]},
            "task_index": {"dtype": "int64", "shape": [1]},
        },
    }
    (meta_dir / "info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    task_label = (voice_intent_dict or {}).get("raw_voice_vi") or skill_name
    (meta_dir / "tasks.jsonl").write_text(
        json.dumps({"task_index": 0, "task": task_label, "skill_name": skill_name}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    if voice_intent_dict is not None:
        (meta_dir / "voice_intent.json").write_text(
            json.dumps(
                {
                    "voice_intent": voice_intent_dict,
                    "repair_report": repair_report_dict or {},
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    (meta_dir / "episodes.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in episodes_meta) + "\n",
        encoding="utf-8",
    )
    (meta_dir / "episodes_stats.jsonl").write_text(
        "\n".join(json.dumps(s, ensure_ascii=False) for s in episodes_stats) + "\n",
        encoding="utf-8",
    )
    (meta_dir / "market_joint_map.json").write_text(
        json.dumps(MARKET_HAND_COMPATIBILITY, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    ascii_name = unicodedata.normalize("NFKD", skill_name.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9_]+", "_", ascii_name.lower()).strip("_")[:42] or "custom_skill"
    train_cmd = (
        f"lerobot-train \\\n"
        f"  --dataset.repo_id=vmimic/{slug} \\\n"
        f"  --dataset.root=./lerobot_v21 \\\n"
        f"  --policy.type=act \\\n"
        f"  --output_dir=./outputs/act_{slug} \\\n"
        f"  --steps=20000 --batch_size=16"
    )
    (lr_dir / "train_lerobot_act.sh").write_text("#!/usr/bin/env bash\n" + train_cmd + "\n", encoding="utf-8")

    zip_path = skill_dir / "lerobot_v21.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(lr_dir.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=p.relative_to(lr_dir).as_posix())

    return {
        "zip_path": str(zip_path),
        "total_episodes": len(episodes_meta),
        "total_frames": total_frames,
        "total_videos": total_videos,
        "state_dim": 60,
        "action_dim": 52,
        "tactile_dim": 12,
        "train_cmd": train_cmd,
    }


# ============================================================================
# 5. Master Orchestrator: Parallel 30 / 100 / 300 Multiplication + Library Store
# ============================================================================


def _load_library_index() -> list[dict[str, Any]]:
    if not INDEX_FILE.exists():
        return []
    try:
        return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_library_index(items: list[dict[str, Any]]) -> None:
    payload = json.dumps(items, indent=2, ensure_ascii=False)
    with _INDEX_LOCK:
        LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
        tmp_path = LIBRARY_DIR / f".library_index_{uuid.uuid4().hex[:8]}.tmp"
        tmp_path.write_text(payload, encoding="utf-8")
        last_exc: Exception | None = None
        for _ in range(5):
            try:
                os.replace(str(tmp_path), str(INDEX_FILE))
                return
            except OSError as exc:
                last_exc = exc
                time.sleep(0.08)
        try:
            INDEX_FILE.write_text(payload, encoding="utf-8")
        finally:
            tmp_path.unlink(missing_ok=True)
        if last_exc and not INDEX_FILE.exists():
            raise last_exc


def list_library_skills() -> list[dict[str, Any]]:
    items = _load_library_index()
    valid = [it for it in items if (LIBRARY_DIR / it["skill_id"]).exists()]
    return valid


def delete_library_skill(skill_id: str) -> bool:
    if not re.match(r"^[a-zA-Z0-9_\-]+$", skill_id):
        return False
    target = LIBRARY_DIR / skill_id
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    items = [it for it in _load_library_index() if it["skill_id"] != skill_id]
    _save_library_index(items)
    return True


def process_recorded_skill(
    raw_recording: dict[str, Any],
    skill_name: str,
    skill_notes: str = "",
    num_rollouts: int = 100,
    progress_cb: Callable[[float, str, dict[str, Any] | None], None] | None = None,
    voice_transcript: str = "",
    auto_repair: bool = True,
    save_to_vault: bool = True,
    vault_dir: Path | None = None,
) -> dict[str, Any]:
    """
    Quy trình Zero-Code v9.0 trọn gói (2 vòng lặp khép kín):
      1 bản ghi + lời nói -> Denoise -> VNPT V Swift hiểu ý định -> Chẩn đoán bản quay thô trên MuJoCo
      -> AI Tự Sửa Sai bảo toàn phong cách người (xuất before_raw.mp4) -> Nhân bản song song 30/100/300 lượt
      -> Physics Gate + AI Critic 5 Trục chọn Best-of-N -> Xuất LeRobotDataset v2.1 (kèm voice_intent.json)
      -> Lưu Quỹ Đạo Vàng + Chữ Ký CV 16 Chiều + CV Bias vào Kho Kinh Nghiệm (Experience Vault)!
    """
    t0 = time.monotonic()
    n_roll = int(np.clip(int(num_rollouts), 10, 300))
    map_id = raw_recording.get("map_id", "ball_sorting")
    orig_mount_mode = raw_recording.get("mount_mode", "fixed_bench")
    src_fps = float(raw_recording.get("fps", 20.0))
    sc_start = raw_recording.get("scene_start", {}) or {}
    sc_end = raw_recording.get("scene_end", {}) or {}

    if progress_cb:
        progress_cb(0.06, "AI đang lọc mượt quỹ đạo 48-DOF & kẹp vận tốc an toàn Shadow E3M5...", None)

    raw_arm_l, raw_hand_l, raw_arm_r, raw_hand_r, denoise_stats = denoise_bimanual_trajectory(
        raw_recording["arm_l_traj"],
        raw_recording["hand_l_traj"],
        raw_recording["arm_r_traj"],
        raw_recording["hand_r_traj"],
        target_fps=20,
        src_fps=src_fps,
    )

    if progress_cb:
        progress_cb(0.12, "VNPT SmartVoice + V Swift đang hiểu ý định từ lời nói & bản đồ 3D...", None)

    adapter = vnpt_mod.VNPTAIAdapter()
    voice_text = (voice_transcript or f"{skill_name}. {skill_notes}").strip()
    catalog = rep_mod.build_map_semantic_catalog(map_id, sc_start)
    hints = rep_mod.compute_raw_motion_hints(raw_arm_l, raw_hand_l, raw_arm_r, raw_hand_r, map_id, sc_start)
    intent_spec = adapter.ground_voice_intent_v_swift(voice_text, catalog, raw_motion_hints=hints)
    intent_dict = intent_spec.model_dump()

    # Giữ tương thích với infer_skill_goal cũ + ưu tiên ý định rõ ràng từ lời nói!
    goal = infer_skill_goal(
        map_id=map_id,
        mount_mode=orig_mount_mode,
        scene_start=sc_start,
        scene_end=sc_end,
        skill_name=skill_name,
        skill_notes=voice_transcript or skill_notes,
    )
    if intent_spec.intent_category == "emote_gesture":
        goal.update({
            "goal_type": "emote_gesture",
            "canonical_emote": intent_spec.canonical_emote,
            "active_hand": intent_spec.preferred_hand if intent_spec.preferred_hand in ("left", "right") else hints.get("active_hand", "right"),
            "summary_vi": f"Emote '{intent_spec.canonical_emote}' chuẩn hóa 5 ngón & nhịp vẫy ({intent_spec.reasoning_vi})",
        })
    elif intent_spec.intent_category in ("pick_and_place", "push_to_zone") and intent_spec.target_object_id:
        ref_xyz = sc_start.get("bodies", {}).get(intent_spec.target_object_id, [0.07, 0.14, 0.024])
        goal.update({
            "goal_type": "object_manipulation",
            "primary_body": intent_spec.target_object_id,
            "target_zone": intent_spec.target_zone_id,
            "ref_start_xyz": ref_xyz,
            "ref_disp_m": max(0.08, float(goal.get("ref_disp_m", 0.10))),
            "active_hand": intent_spec.preferred_hand if intent_spec.preferred_hand in ("left", "right") else ("left" if ref_xyz[1] >= 0.0 else "right"),
            "moved_bodies": goal.get("moved_bodies") or [{"body": intent_spec.target_object_id, "start_xyz": ref_xyz, "target_zone": intent_spec.target_zone_id}],
            "summary_vi": intent_spec.reasoning_vi,
        })
    elif intent_spec.intent_category in ("turn_valve", "press_button") and intent_spec.target_joint_id:
        goal.update({
            "goal_type": "panel_actuation",
            "primary_joint": intent_spec.target_joint_id,
            "ref_delta_q": 0.012 if "btn" in intent_spec.target_joint_id else 0.65,
            "summary_vi": intent_spec.reasoning_vi,
        })

    if progress_cb:
        progress_cb(0.18, "AI đang chạy thử bản gốc trên MuJoCo để chẩn đoán sai lệch CV / tay robot...", None)

    raw_diag = rep_mod.diagnose_raw_recording(
        map_id=map_id,
        mount_mode=orig_mount_mode,
        arm_l=raw_arm_l,
        hand_l=raw_hand_l,
        arm_r=raw_arm_r,
        hand_r=raw_hand_r,
        intent=intent_spec,
        scene_start=sc_start,
    )

    if auto_repair:
        if progress_cb:
            progress_cb(0.24, "AI đang sửa sai quỹ đạo bảo toàn phong cách người & kiểm chứng Sim-in-the-Loop...", None)
        arm_l, hand_l, arm_r, hand_r, mount_mode, repair_report_dict = rep_mod.repair_trajectory_for_intent(
            map_id=map_id,
            mount_mode=orig_mount_mode,
            arm_l=raw_arm_l,
            hand_l=raw_hand_l,
            arm_r=raw_arm_r,
            hand_r=raw_hand_r,
            intent=intent_spec,
            raw_diag=raw_diag,
            scene_start=sc_start,
        )
    else:
        arm_l, hand_l, arm_r, hand_r = raw_arm_l, raw_hand_l, raw_arm_r, raw_hand_r
        mount_mode = orig_mount_mode
        repair_report_dict = {
            "raw_passed": raw_diag["raw_passed"],
            "raw_issues_vi": raw_diag["raw_issues_vi"],
            "raw_error_metric": raw_diag["raw_error_metric"],
            "repair_applied": False,
            "repair_iterations": 0,
            "repaired_passed": raw_diag["raw_passed"],
            "repaired_error_metric": raw_diag["raw_error_metric"],
            "effective_mount_mode": mount_mode,
            "style_preservation_pct": 100.0,
            "learned_cv_bias": {"active_hand": raw_diag["active_hand"], "arm_xyz_bias_m": [0.0, 0.0, 0.0], "finger_curl_bias_5": [0.0] * 5},
            "corrections_vi": ["Chế độ tự sửa sai đang tắt; giữ nguyên bản quay gốc."],
        }

    # Cập nhật active_hand & ref_start_xyz sau khi AI sửa để MimicGen đồng bộ tuyệt đối!
    goal["active_hand"] = repair_report_dict.get("learned_cv_bias", {}).get("active_hand", raw_diag["active_hand"])
    repair_report_obj = vnpt_mod.TrajectoryRepairReport(**repair_report_dict)
    ref_act_52 = np.concatenate([arm_l, hand_l, arm_r, hand_r], axis=1).astype(np.float32)

    # Chạy song song trên nhiều luồng (MuJoCo C nhả GIL)
    cloud_lite = os.environ.get("VMIMIC_CLOUD_LITE", "0").strip().lower() in ("1", "true", "yes")
    n_workers = 1 if cloud_lite else max(2, min(8, (os.cpu_count() or 4) // 2, n_roll))
    completed = 0
    passed_cnt = 0
    best_score = 0.0
    prog_lock = threading.Lock()
    results: list[dict[str, Any]] = []

    if progress_cb:
        progress_cb(0.28, f"Khởi chạy {n_roll} mô phỏng vật lý ({n_workers} luồng MuJoCo)...", {"completed": 0, "total": n_roll, "passed": 0})

    chunks: list[list[int]] = [[] for _ in range(n_workers)]
    for i in range(n_roll):
        chunks[i % n_workers].append(i)

    def _worker_batch(indices: list[int]) -> list[dict[str, Any]]:
        nonlocal completed, passed_cnt, best_score
        sim = ws_mod.BimanualWorkstationSimulator(map_id=map_id, mount_mode=mount_mode, headless=True)
        out_local: list[dict[str, Any]] = []
        try:
            for r_idx in indices:
                res = _run_single_rollout(
                    rollout_idx=r_idx,
                    seed=1000 + r_idx * 17,
                    map_id=map_id,
                    mount_mode=mount_mode,
                    arm_l=arm_l,
                    hand_l=hand_l,
                    arm_r=arm_r,
                    hand_r=hand_r,
                    goal=goal,
                    record_frames=False,
                    sim_local=sim,
                    intent_spec=intent_spec,
                    ref_act_52=ref_act_52,
                    style_preservation_hint=float(repair_report_dict["style_preservation_pct"]),
                )
                out_local.append(res)
                with prog_lock:
                    completed += 1
                    if res["passed"]:
                        passed_cnt += 1
                    if res["quality_score"] > best_score:
                        best_score = res["quality_score"]
                    if progress_cb and (completed % max(1, n_roll // 20) == 0 or completed == n_roll):
                        frac = 0.28 + 0.54 * (completed / n_roll)
                        progress_cb(
                            frac,
                            f"Đang nhân bản vật lý: {completed}/{n_roll} lượt · Đạt chuẩn: {passed_cnt} ({100.0*passed_cnt/completed:.0f}%)",
                            {"completed": completed, "total": n_roll, "passed": passed_cnt, "best_score": round(best_score, 1)},
                        )
        finally:
            sim.close()
        return out_local

    with concurrent.futures.ThreadPoolExecutor(max_workers=n_workers) as pool:
        futs = [pool.submit(_worker_batch, ch) for ch in chunks if ch]
        for fut in concurrent.futures.as_completed(futs):
            results.extend(fut.result())
    if cloud_lite:
        gc.collect()

    results.sort(key=lambda r: (1 if r["passed"] else 0, r["quality_score"]), reverse=True)
    passed_list = [r for r in results if r["passed"]]
    failed_list = [r for r in results if not r["passed"]]
    # M1 Safety Fix (Finding F): NEVER export failed rollouts as verified training data!
    export_pool = passed_list
    preview_pool = passed_list if passed_list else results[:1]
    best_r = preview_pool[0]
    pass_rate_prelim = round(100.0 * len(passed_list) / max(1, n_roll), 1)
    if not passed_list:
        verification_status = "REJECTED"
    elif pass_rate_prelim >= 50.0:
        verification_status = "VERIFIED"
    else:
        verification_status = "EXPERIMENTAL"

    critic_summary = adapter.critique_rollouts_v_flash(
        skill_name=skill_name,
        intent=intent_spec,
        best_rollout=best_r,
        passed_count=len(passed_list),
        total_count=n_roll,
        repair_report=repair_report_obj,
    )

    if progress_cb:
        progress_cb(0.84, "Đang render Video Trước/Sau Sửa Sai & đóng gói LeRobotDataset v2.1...", {"completed": n_roll, "total": n_roll, "passed": len(passed_list)})

    skill_id = f"skill_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    skill_dir = LIBRARY_DIR / skill_id
    skill_dir.mkdir(parents=True, exist_ok=True)

    cam_render = ws_mod.get_workstation_orbit_preset(mount_mode, "hero_cam" if mount_mode == "anchored_reach" else "laptop_front")
    rendered_videos: dict[int, list[np.ndarray]] = {}
    rw, rh = (360, 260) if cloud_lite else (560, 400)
    top_k_vid = 1 if cloud_lite else min(3, len(preview_pool))
    render_sim = ws_mod.BimanualWorkstationSimulator(map_id=map_id, mount_mode=mount_mode, width=rw, height=rh, headless=False)
    try:
        for top_r in preview_pool[:top_k_vid]:
            rr = _run_single_rollout(
                rollout_idx=top_r["rollout_idx"],
                seed=top_r["seed"],
                map_id=map_id,
                mount_mode=mount_mode,
                arm_l=arm_l,
                hand_l=hand_l,
                arm_r=arm_r,
                hand_r=hand_r,
                goal=goal,
                record_frames=True,
                orbit_cam=cam_render,
                sim_local=render_sim,
                intent_spec=intent_spec,
                ref_act_52=ref_act_52,
                style_preservation_hint=float(repair_report_dict["style_preservation_pct"]),
            )
            rendered_videos[top_r["rollout_idx"]] = rr["frames"]
    finally:
        render_sim.close()

    # Render thêm video Before Raw (khi AI có sửa sai!) để Ban Giám Khảo & người dùng xem rõ đối chiếu Trước vs Sau
    before_raw_path: Path | None = None
    if repair_report_dict.get("repair_applied") and not cloud_lite:
        raw_cam = ws_mod.get_workstation_orbit_preset(orig_mount_mode, "hero_cam" if orig_mount_mode == "anchored_reach" else "laptop_front")
        raw_sim = ws_mod.BimanualWorkstationSimulator(map_id=map_id, mount_mode=orig_mount_mode, width=480, height=352, headless=False)
        try:
            rr_raw = _run_single_rollout(
                rollout_idx=0,
                seed=1000,
                map_id=map_id,
                mount_mode=orig_mount_mode,
                arm_l=raw_arm_l,
                hand_l=raw_hand_l,
                arm_r=raw_arm_r,
                hand_r=raw_hand_r,
                goal=goal,
                record_frames=True,
                orbit_cam=raw_cam,
                sim_local=raw_sim,
            )
            if rr_raw["frames"]:
                before_raw_path = skill_dir / "before_raw.mp4"
                imageio.mimsave(str(before_raw_path), rr_raw["frames"], fps=20)
        finally:
            raw_sim.close()

    best_frames = rendered_videos[best_r["rollout_idx"]]
    best_video_path = skill_dir / "best_rollout.mp4"
    imageio.mimsave(str(best_video_path), best_frames, fps=20)

    thumb_path = skill_dir / "thumbnail.jpg"
    mid_rgb = best_frames[len(best_frames) // 2]
    cv2.imwrite(str(thumb_path), cv2.cvtColor(mid_rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 86])

    # Quarantine failed rollouts separately so zero unverified rollouts enter LeRobot exports or Vault!
    quarantine_path: Path | None = None
    if failed_list:
        quarantine_path = skill_dir / "quarantine_failures.json"
        quarantine_payload = {
            "skill_id": skill_id,
            "skill_name": skill_name,
            "verification_status": verification_status,
            "failed_count": len(failed_list),
            "passed_count": len(passed_list),
            "failures": [
                {
                    "rollout_idx": r["rollout_idx"],
                    "seed": r["seed"],
                    "quality_score": r["quality_score"],
                    "peak_force_n": r["peak_force_n"],
                    "reason": r["reason"],
                }
                for r in failed_list
            ],
        }
        quarantine_path.write_text(json.dumps(quarantine_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if export_pool:
        # Xuất gói LeRobotDataset v2.1 (.zip) CHỈ TỪ CÁC ROLLOUT ĐẠT PHYSICS GATE!
        lr_summary = _export_bimanual_lerobot_v21(
            passed_rollouts=export_pool,
            rendered_videos=rendered_videos,
            skill_dir=skill_dir,
            skill_name=skill_name,
            map_id=map_id,
            mount_mode=mount_mode,
            fps=20,
            voice_intent_dict=intent_dict,
            repair_report_dict=repair_report_dict,
        )
        lerobot_verified = True
    else:
        lr_summary = {
            "total_episodes": 0,
            "total_frames": 0,
            "total_videos": 0,
            "zip_path": "",
            "train_cmd": "",
            "quarantined": True,
            "physics_gate_verified": False,
        }
        lerobot_verified = False

    # Vòng lặp 2: CHỈ lưu vào Experience Vault khi có ít nhất 1 rollout vượt Physics Gate!
    vault_entry: dict[str, Any] | None = None
    cv_bias_state: dict[str, Any] | None = None
    if save_to_vault and passed_list:
        if progress_cb:
            progress_cb(0.95, "Đang ghi nhớ kinh nghiệm vào Experience Vault để lần sau tự nhận diện...", None)
        pref_h = goal.get("active_hand") if goal.get("active_hand") in ("left", "right") else None
        raw_sig = vault_mod.extract_cv_motion_signature(raw_arm_l, raw_hand_l, raw_arm_r, raw_hand_r, force_hand=pref_h)
        rep_sig = vault_mod.extract_cv_motion_signature(best_r["cmd_al"], best_r["cmd_hl"], best_r["cmd_ar"], best_r["cmd_hr"], force_hand=pref_h)
        rep_sum_vi = (
            f"AI sửa lỗi ({repair_report_dict['raw_error_metric']} → {repair_report_dict['repaired_error_metric']})"
            if repair_report_dict["repair_applied"]
            else "Đạt chuẩn ngay lần đầu"
        )
        vault_entry = vault_mod.save_skill_to_vault(
            skill_name=skill_name,
            map_id=map_id,
            mount_mode=mount_mode,
            intent_dict=intent_dict,
            raw_signature_16=raw_sig,
            repaired_signature_16=rep_sig,
            golden_arm_l=best_r["cmd_al"],
            golden_hand_l=best_r["cmd_hl"],
            golden_arm_r=best_r["cmd_ar"],
            golden_hand_r=best_r["cmd_hr"],
            quality_score=best_r["quality_score"],
            repair_summary_vi=rep_sum_vi,
            skill_id=skill_id,
            vault_dir=vault_dir,
        )
        cv_bias_state = vault_mod.update_global_cv_bias(repair_report_dict.get("learned_cv_bias", {}), vault_dir=vault_dir)

    elapsed_s = round(time.monotonic() - t0, 2)
    pass_rate = round(100.0 * len(passed_list) / max(1, n_roll), 1)
    m_cfg = ws_mod.WORKSTATION_MAPS.get(map_id, ws_mod.WORKSTATION_MAPS["ball_sorting"])

    audit_report = {
        "skill_id": skill_id,
        "skill_name": skill_name,
        "skill_notes": skill_notes,
        "voice_transcript": voice_transcript,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "map_id": map_id,
        "map_title_vi": m_cfg["title_vi"],
        "mount_mode": mount_mode,
        "orig_mount_mode": orig_mount_mode,
        "robot_embodiment": "Shadow Dexterous Hand E3M5 (Bimanual 48-DOF)",
        "market_compatible": ["Shadow Hand E3M5", "Inspire RH56DFX (Unitree G1)", "LEAP Hand 16-DOF"],
        "elapsed_sec": elapsed_s,
        "num_rollouts": n_roll,
        "total_rollouts_evaluated": len(results),
        "passed_rollouts": len(passed_list),
        "failed_rollouts_count": len(failed_list),
        "pass_rate_pct": pass_rate,
        "verification_status": verification_status,
        "physics_gate_verified": bool(passed_list),
        "lerobot_exported_verified": lerobot_verified,
        "best_quality_score": best_r["quality_score"],
        "mean_passed_score": round(float(np.mean([r["quality_score"] for r in export_pool])), 1) if export_pool else 0.0,
        "denoise_stats": denoise_stats,
        "voice_intent": intent_dict,
        "repair_report": repair_report_dict,
        "critic_summary": critic_summary.model_dump(),
        "vault_id": vault_entry["vault_id"] if vault_entry else "",
        "cv_bias_updated": cv_bias_state or {},
        "inferred_goal": goal,
        "lerobot_v21": {
            "total_episodes": lr_summary["total_episodes"],
            "total_frames": lr_summary["total_frames"],
            "total_videos": lr_summary["total_videos"],
            "state_dim": 60,
            "action_dim": 52,
            "tactile_dim": 12,
            "train_cmd": lr_summary["train_cmd"],
        },
        "per_rollout_summary": [
            {
                "rollout_idx": r["rollout_idx"],
                "seed": r["seed"],
                "passed": r["passed"],
                "quality_score": r["quality_score"],
                "critic_axes": r.get("critic_axes", {}),
                "track_err_deg": r["mean_track_err_deg"],
                "peak_force_n": r["peak_force_n"],
                "reason": r["reason"],
            }
            for r in results[:30]
        ],
    }
    audit_path = skill_dir / "audit_report.json"
    audit_path.write_text(json.dumps(audit_report, indent=2, ensure_ascii=False), encoding="utf-8")

    out_root = ROOT_DIR / "outputs"
    files_dict = {
        "best_video": str(best_video_path.relative_to(out_root)).replace("\\", "/"),
        "thumbnail": str(thumb_path.relative_to(out_root)).replace("\\", "/"),
        "lerobot_zip": str(Path(lr_summary["zip_path"]).relative_to(out_root)).replace("\\", "/") if lr_summary.get("zip_path") else "",
        "audit_json": str(audit_path.relative_to(out_root)).replace("\\", "/"),
    }
    if quarantine_path and quarantine_path.exists():
        files_dict["quarantine_json"] = str(quarantine_path.relative_to(out_root)).replace("\\", "/")
    if before_raw_path and before_raw_path.exists():
        files_dict["before_raw_video"] = str(before_raw_path.relative_to(out_root)).replace("\\", "/")

    card = {
        "skill_id": skill_id,
        "skill_name": skill_name,
        "skill_notes": skill_notes,
        "voice_transcript": voice_transcript,
        "created_at": audit_report["created_at"],
        "map_id": map_id,
        "map_title_vi": m_cfg["title_vi"],
        "mount_mode": mount_mode,
        "robot_embodiment": audit_report["robot_embodiment"],
        "market_compatible": audit_report["market_compatible"],
        "num_rollouts": n_roll,
        "passed_rollouts": len(passed_list),
        "failed_rollouts_count": len(failed_list),
        "pass_rate_pct": pass_rate,
        "verification_status": verification_status,
        "physics_gate_verified": bool(passed_list),
        "lerobot_exported_verified": lerobot_verified,
        "best_quality_score": best_r["quality_score"],
        "elapsed_sec": elapsed_s,
        "goal_summary_vi": goal["summary_vi"],
        "jitter_reduction_pct": denoise_stats["jitter_reduction_pct"],
        "repair_report": repair_report_dict,
        "voice_intent_category": intent_dict["intent_category"],
        "critic_verdict_vi": critic_summary.verdict_vi,
        "vault_id": vault_entry["vault_id"] if vault_entry else "",
        "lerobot_episodes": lr_summary["total_episodes"],
        "lerobot_frames": lr_summary["total_frames"],
        "train_cmd": lr_summary["train_cmd"],
        "files": files_dict,
    }
    items = _load_library_index()
    items.insert(0, card)
    _save_library_index(items[:50])

    if progress_cb:
        progress_cb(
            1.0,
            f"Hoàn tất! {len(passed_list)}/{n_roll} mô phỏng đạt chuẩn ({elapsed_s}s)"
            + (" · Đã sửa sai & lưu Kho Kinh Nghiệm!" if vault_entry else "."),
            card,
        )
    return card


# ============================================================================
# 6. Synthetic Bimanual Recording Generator (for Testing & Initial Library Seed)
# ============================================================================


def create_sample_ball_sort_recording() -> dict[str, Any]:
    """Tạo 1 bản ghi mẫu vật lý thật trên Map `ball_sorting` (`anchored_reach`): Tay Trái 5 ngón lùa bóng đỏ vào gần rổ đỏ!"""
    sim = ws_mod.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="anchored_reach", headless=True)
    sim.reset_map()
    scene_start = sim.get_scene_state()

    # Đo trực tiếp tọa độ hiện tại của đầu ngón giữa trái & bóng đỏ `ball_red_1` để tiếp cận chính xác 100%!
    tip_sid = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_SITE, "l_lh_tip_mf")
    tip0 = sim.data.site_xpos[tip_sid].copy()
    ball0 = np.array(scene_start["bodies"]["ball_red_1"], dtype=np.float64)
    bin_red = np.array([0.22, 0.22, 0.025], dtype=np.float64)
    # Offset cần trượt để đầu ngón tay đặt ngay phía sau bóng đỏ ở cao độ mặt bàn
    dx_behind = float((ball0[0] - 0.045) - tip0[0])
    dy_behind = float((ball0[1] - 0.010) - tip0[1])
    dz_down = float((0.026) - tip0[2])
    dx_push = float((bin_red[0] - 0.035) - tip0[0])
    dy_push = float((bin_red[1] - 0.015) - tip0[1])

    n = 64
    arm_l = np.zeros((n, 6), dtype=np.float32)
    hand_l = np.tile(sim.IDLE_HAND_20, (n, 1))
    arm_r = np.zeros((n, 6), dtype=np.float32)
    hand_r = np.tile(sim.IDLE_HAND_20, (n, 1))

    # Tư thế 5 ngón gập xuống như bàn cào khum ôm bóng cực tự nhiên
    scoop_hand = np.array(
        [0.0, 0.30, 0.25, 0.72, 0.05, 0.30, 0.45, -0.06, 0.92, 0.95, 0.0, 0.95, 0.98, 0.0, 0.95, 0.98, 0.18, 0.06, 0.92, 0.95],
        dtype=np.float32,
    )
    open_hand = np.array(
        [0.0, -0.08, -0.05, 0.28, 0.0, 0.0, 0.08, -0.14, 0.08, 0.10, 0.0, 0.08, 0.10, 0.0, 0.08, 0.10, 0.0, -0.10, 0.08, 0.10],
        dtype=np.float32,
    )

    for t in range(n):
        frac = t / (n - 1)
        if frac < 0.28:
            u = frac / 0.28
            arm_l[t] = [dx_behind * u, dy_behind * u, (dz_down + 0.015) * u, 0.0, 0.0, 0.0]
            hand_l[t] = (1.0 - u) * open_hand + u * scoop_hand
        elif frac < 0.78:
            u = (frac - 0.28) / 0.50
            arm_l[t] = [
                dx_behind + (dx_push - dx_behind) * u,
                dy_behind + (dy_push - dy_behind) * u,
                dz_down + 0.010,
                0.0, 0.0, 0.0,
            ]
            hand_l[t] = scoop_hand
        else:
            u = (frac - 0.78) / 0.22
            arm_l[t] = [dx_push, dy_push, dz_down + 0.010 + 0.09 * u, 0.0, 0.0, 0.0]
            hand_l[t] = (1.0 - u) * scoop_hand + u * open_hand
        arm_r[t] = [0.02 * np.sin(frac * np.pi), 0.0, 0.0, 0.0, 0.0, 0.0]
        sim.step(arm_l[t], hand_l[t], arm_r[t], hand_r[t], substeps=6, render=False)

    for _ in range(30):
        mujoco.mj_step(sim.model, sim.data)
    scene_end = sim.get_scene_state()
    sim.close()

    return {
        "map_id": "ball_sorting",
        "mount_mode": "anchored_reach",
        "fps": 20.0,
        "arm_l_traj": arm_l,
        "hand_l_traj": hand_l,
        "arm_r_traj": arm_r,
        "hand_r_traj": hand_r,
        "scene_start": scene_start,
        "scene_end": scene_end,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="V-Mimic Module 13: Zero-Code Skill Factory CLI")
    parser.add_argument("--seed-demo", action="store_true", help="Chạy thử mẫu Zero-Code Ball Sorting 30 lượt vào Thư viện")
    parser.add_argument("--rollouts", type=int, default=30)
    args = parser.parse_args()

    if args.seed_demo:
        print("1. Recording sample bimanual demonstration on ball_sorting...")
        rec = create_sample_ball_sort_recording()
        print("   Start:", rec["scene_start"]["bodies"]["ball_red_1"], "-> End:", rec["scene_end"]["bodies"]["ball_red_1"])

        def _cb(f: float, msg: str, _meta):
            print(f"   [{int(f*100):3d}%] {msg}")

        card = process_recorded_skill(
            rec,
            skill_name="Sắp xếp bóng đỏ vào khay trái (2 Tay Shadow 48-DOF)",
            skill_notes="Dùng bàn tay trái ôm lùa bóng đỏ trên bàn vào đúng rổ đỏ, thả nhẹ nhàng.",
            num_rollouts=args.rollouts,
            progress_cb=_cb,
        )
        print("DONE! Library Card:")
        print(json.dumps(card, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
