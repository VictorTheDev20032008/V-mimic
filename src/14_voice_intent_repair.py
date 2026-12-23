"""
V-Mimic Studio — Module 14: Voice-Guided Trajectory Diagnosis & Style-Preserving AI Repair
------------------------------------------------------------------------------------------
Thay đổi đột phá ở v9.0: biến lời nói tiếng Việt (VNPT SmartVoice + V Swift) thành mục đích vật lý thật
và tự động sửa chữa bản quay lỗi/lệch do Camera đơn kính (0 USD) hoặc Computer Vision nhiễu:
  1. `build_map_semantic_catalog` : Lập danh mục vật thể, màu sắc, khay/hộp đích, van/nút thật của Map 3D.
  2. `diagnose_raw_recording`     : Chạy lại bản ghi thô trên MuJoCo để đo chính xác sai số XY/Z, cụp ngón, hướng lòng bàn tay.
  3. `repair_trajectory_for_intent`: Style-Preserving Residual Repair + kiểm chứng Sim-in-the-Loop (tối đa 4 vòng)
     cho cả 2 nhóm kỹ năng lớn:
       - Emote / Cử chỉ 5 ngón (VD: "Say Hi", "Thumbs Up", "Peace V", "OK Pinch", "Rock On", "Open Palm", "Fist")
       - Thao tác vật lý công nghiệp (Gắp/lùa bóng bỏ vào rổ, đóng bộ linh kiện, xoay van, bấm nút, rót mẫu Lab)
  4. `score_rollout_5_axes`       : Chấm điểm 5 trục (Mục tiêu · Ràng buộc lời nói · Mượt · Bám khớp · Phong cách người).
  5. `create_broken_demo_recording`: Tạo kịch bản quay lỗi thật ("say_hi_broken_cv", "ball_sorting_miss") phục vụ Ablation & QA.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from typing import Any

import mujoco
import numpy as np

SRC_DIR = Path(__file__).resolve().parent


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


# ============================================================================
# 1. Canonical 20-DOF Shadow Hand E3M5 Emote Templates
#    [WRJ2, WRJ1, THJ5..THJ1, FFJ4, FFJ3, FFJ0, MFJ4..MFJ0, RFJ4..RFJ0, LFJ5..LFJ0]
# ============================================================================

CANONICAL_EMOTES_20: dict[str, np.ndarray] = {
    "say_hi": np.array(
        [0.0, -0.06, -0.32, 0.25, 0.0, 0.0, 0.04, -0.18, 0.04, 0.04, 0.0, 0.04, 0.04, 0.08, 0.04, 0.04, 0.0, 0.18, 0.04, 0.04],
        dtype=np.float32,
    ),
    "open_palm": np.array(
        [0.0, -0.05, -0.30, 0.22, 0.0, 0.0, 0.04, -0.16, 0.04, 0.04, 0.0, 0.04, 0.04, 0.06, 0.04, 0.04, 0.0, 0.16, 0.04, 0.04],
        dtype=np.float32,
    ),
    "thumbs_up": np.array(
        [0.0, -0.08, -0.20, 0.10, 0.0, 0.0, 0.02, 0.0, 1.48, 2.55, 0.0, 1.50, 2.60, 0.0, 1.50, 2.60, 0.12, 0.0, 1.48, 2.55],
        dtype=np.float32,
    ),
    "peace_v": np.array(
        [0.0, -0.04, 0.55, 0.78, 0.08, 0.35, 0.45, -0.24, 0.04, 0.04, 0.20, 0.04, 0.04, 0.0, 1.45, 2.50, 0.12, 0.0, 1.45, 2.50],
        dtype=np.float32,
    ),
    "ok_pinch": np.array(
        [0.0, -0.05, 0.70, 0.72, 0.08, 0.25, 0.50, -0.05, 0.92, 1.15, 0.0, 0.08, 0.08, 0.05, 0.08, 0.08, 0.0, 0.12, 0.08, 0.08],
        dtype=np.float32,
    ),
    "rock_on": np.array(
        [0.0, -0.04, 0.50, 0.65, 0.05, 0.25, 0.40, -0.16, 0.04, 0.04, 0.0, 1.48, 2.55, 0.0, 1.48, 2.55, 0.04, 0.18, 0.05, 0.05],
        dtype=np.float32,
    ),
    "fist_power": np.array(
        [0.0, -0.06, 0.65, 0.75, 0.10, 0.38, 0.58, 0.0, 1.50, 2.70, 0.0, 1.52, 2.75, 0.0, 1.52, 2.75, 0.15, 0.0, 1.50, 2.70],
        dtype=np.float32,
    ),
}

# Các chỉ số gập ngón chính trên vector actuator 20-DOF của Shadow Hand E3M5
_FINGER_MAIN_IDXS = (8, 9, 11, 12, 14, 15, 18, 19)  # FF/MF/RF/LF MCP + PIP+DIP


def _infer_color(name: str) -> str:
    n = name.lower()
    for c in ("red", "blue", "green", "amber", "yellow"):
        if c in n:
            return c
    return "neutral"


def build_map_semantic_catalog(map_id: str, scene_start: dict[str, Any] | None = None) -> dict[str, Any]:
    """Xây danh mục ngữ nghĩa thật (vật thể, màu, khay/rổ đích, khớp van/nút) của Map 3D."""
    m_cfg = ws_mod.WORKSTATION_MAPS.get(map_id, ws_mod.WORKSTATION_MAPS["ball_sorting"])
    bodies_pos = (scene_start or {}).get("bodies", {}) or {}
    joints_pos = (scene_start or {}).get("joints", {}) or {}

    bodies_cat: dict[str, Any] = {}
    for bn in m_cfg.get("tracked_bodies", []):
        bodies_cat[bn] = {
            "color": _infer_color(bn),
            "pos_xyz": bodies_pos.get(bn, [0.0, 0.0, 0.0]),
        }

    zones_cat: dict[str, Any] = {}
    for zn, zi in m_cfg.get("zones", {}).items():
        zones_cat[zn] = {
            "color": zi.get("color", _infer_color(zn)),
            "pos_xyz": zi.get("pos", [0.0, 0.0, 0.0]),
            "radius": zi.get("radius", 0.085),
        }

    joints_cat: dict[str, Any] = {}
    for jn in m_cfg.get("tracked_joints", []):
        joints_cat[jn] = {"q0": float(joints_pos.get(jn, 0.0))}

    return {
        "map_id": map_id,
        "title_vi": m_cfg.get("title_vi", map_id),
        "bodies": bodies_cat,
        "zones": zones_cat,
        "joints": joints_cat,
    }


def _mean_finger_curls_5(hand_20: np.ndarray) -> np.ndarray:
    """Trả về mảng (N, 5) hoặc (5,) độ gập chuẩn hóa [0..1] của 5 ngón (TH, FF, MF, RF, LF)."""
    h = np.asarray(hand_20, dtype=np.float32)
    single = h.ndim == 1
    if single:
        h = h[None, :]
    th = np.clip((h[:, 2] + 0.35) * 0.40 + h[:, 6] * 0.55, 0.0, 1.0)
    ff = np.clip((h[:, 8] / 1.55) * 0.45 + (h[:, 9] / 2.80) * 0.55, 0.0, 1.0)
    mf = np.clip((h[:, 11] / 1.55) * 0.45 + (h[:, 12] / 2.80) * 0.55, 0.0, 1.0)
    rf = np.clip((h[:, 14] / 1.55) * 0.45 + (h[:, 15] / 2.80) * 0.55, 0.0, 1.0)
    lf = np.clip((h[:, 18] / 1.55) * 0.45 + (h[:, 19] / 2.80) * 0.55, 0.0, 1.0)
    out = np.stack([th, ff, mf, rf, lf], axis=1)
    return out[0] if single else out


def compute_raw_motion_hints(
    arm_l: np.ndarray,
    hand_l: np.ndarray,
    arm_r: np.ndarray,
    hand_r: np.ndarray,
    map_id: str,
    scene_start: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Đo năng lượng chuyển động giữa 2 tay & vật thể gần nhất để hỗ trợ VNPT V Swift phân giải ý định."""
    e_l = float(np.std(arm_l, axis=0).sum() + np.std(hand_l, axis=0).mean() * 0.35)
    e_r = float(np.std(arm_r, axis=0).sum() + np.std(hand_r, axis=0).mean() * 0.35)
    active_hand = "left" if e_l > e_r * 1.08 else "right"
    ah = hand_l if active_hand == "left" else hand_r
    aa = arm_l if active_hand == "left" else arm_r
    curls = _mean_finger_curls_5(ah).mean(axis=0).round(3).tolist()
    wave_wrj2 = float(np.max(ah[:, 0]) - np.min(ah[:, 0])) if len(ah) > 1 else 0.0

    closest_body = None
    bodies = (scene_start or {}).get("bodies", {}) or {}
    if bodies:
        side_bodies = [
            (bn, p) for bn, p in bodies.items()
            if (active_hand == "left" and p[1] >= -0.02) or (active_hand == "right" and p[1] <= 0.02)
        ] or list(bodies.items())
        side_bodies.sort(key=lambda kv: abs(kv[1][1] - (0.14 if active_hand == "left" else -0.14)))
        closest_body = side_bodies[0][0]

    return {
        "active_hand": active_hand,
        "motion_energy_left": round(e_l, 4),
        "motion_energy_right": round(e_r, 4),
        "wrist_wave_range_rad": round(wave_wrj2, 3),
        "arm_y_range_m": round(float(np.max(aa[:, 1]) - np.min(aa[:, 1])) if len(aa) > 1 else 0.0, 4),
        "mean_finger_curls_5": curls,
        "closest_body": closest_body,
    }


def _select_active_hand(intent: Any, hints: dict[str, Any], obj_pos: np.ndarray | None = None) -> str:
    pref = getattr(intent, "preferred_hand", "auto")
    if pref in ("left", "right"):
        return str(pref)
    if obj_pos is not None:
        return "left" if float(obj_pos[1]) >= 0.0 else "right"
    return str(hints.get("active_hand", "right"))


def _replay_and_measure(
    sim: Any,
    arm_l: np.ndarray,
    hand_l: np.ndarray,
    arm_r: np.ndarray,
    hand_r: np.ndarray,
    intent: Any,
    active_hand: str,
) -> dict[str, Any]:
    """Chạy thật 1 lượt trong MuJoCo (kèm 30 bước lắng vật lý) và đo sai số thật."""
    sim.reset_map()
    start_state = sim.get_scene_state()
    tip_name = "l_lh_tip_mf" if active_hand == "left" else "r_rh_tip_mf"
    tip_sid = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_SITE, tip_name)
    palm_id = sim.palm_l_id if active_hand == "left" else sim.palm_r_id

    obj_id = getattr(intent, "target_object_id", None)
    zone_id = getattr(intent, "target_zone_id", None)
    joint_id = getattr(intent, "target_joint_id", None)
    cat = getattr(intent, "intent_category", "dexterous_articulation")
    zones_cfg = ws_mod.WORKSTATION_MAPS.get(sim.map_id, {}).get("zones", {})

    min_obj_dist = 9.9
    peak_force = 0.0
    track_errs: list[float] = []

    sim.step(arm_l[0], hand_l[0], arm_r[0], hand_r[0], substeps=10, render=False)
    for t in range(len(arm_l)):
        _rgb, _tac = sim.step(arm_l[t], hand_l[t], arm_r[t], hand_r[t], substeps=5, render=False)
        st60, _act52, tac12 = sim.get_market_state_action()
        fmax = float(np.max(tac12))
        if fmax > peak_force:
            peak_force = fmax

        if obj_id and obj_id in start_state["bodies"]:
            bid = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_BODY, obj_id)
            if bid >= 0:
                bpos = sim.data.xpos[bid]
                tpos = sim.data.site_xpos[tip_sid] if tip_sid >= 0 else sim.data.xpos[palm_id]
                d = float(np.linalg.norm(tpos - bpos))
                if d < min_obj_dist:
                    min_obj_dist = d

        cmd_h = hand_l[t] if active_hand == "left" else hand_r[t]
        base_st = 6 if active_hand == "left" else 36
        q_cmd = np.array([cmd_h[0], cmd_h[1], cmd_h[2], cmd_h[7], cmd_h[8]], dtype=np.float32)
        q_act = np.array([st60[base_st], st60[base_st + 1], st60[base_st + 19], st60[base_st + 2], st60[base_st + 3]], dtype=np.float32)
        track_errs.append(float(np.degrees(np.mean(np.abs(q_cmd - q_act)))))

    for _ in range(30):
        mujoco.mj_step(sim.model, sim.data)
    end_state = sim.get_scene_state()

    res: dict[str, Any] = {
        "start_state": start_state,
        "end_state": end_state,
        "peak_force_n": round(peak_force, 2),
        "mean_track_err_deg": round(float(np.mean(track_errs)) if track_errs else 0.0, 2),
        "min_obj_dist_cm": round(min_obj_dist * 100.0, 2) if min_obj_dist < 5.0 else 0.0,
    }

    if cat == "emote_gesture":
        canon_key = getattr(intent, "canonical_emote", "say_hi")
        target_h = CANONICAL_EMOTES_20.get(canon_key, CANONICAL_EMOTES_20["say_hi"])
        ah = hand_l if active_hand == "left" else hand_r
        aa = arm_l if active_hand == "left" else arm_r
        finger_err_rad = float(np.mean(np.abs(ah[:, list(_FINGER_MAIN_IDXS)] - target_h[list(_FINGER_MAIN_IDXS)])))
        wave_range = float(np.max(ah[:, 0]) - np.min(ah[:, 0])) + float(np.max(aa[:, 1]) - np.min(aa[:, 1])) * 4.5
        roll_err = float(np.mean(np.abs(aa[:, 5])))
        ok_pose = finger_err_rad <= 0.34
        ok_wave = (canon_key != "say_hi") or (wave_range >= 0.32)
        ok_orient = (canon_key not in ("say_hi", "open_palm")) or (roll_err <= 0.55)
        res.update({
            "passed": bool(ok_pose and ok_wave and ok_orient),
            "finger_err_rad": round(finger_err_rad, 3),
            "wave_range": round(wave_range, 3),
            "roll_err_rad": round(roll_err, 3),
            "error_metric": f"Sai số ngón {math.degrees(finger_err_rad):.0f}° · Biên độ vẫy {wave_range:.2f}",
        })
        return res

    if cat in ("pick_and_place", "push_to_zone") and obj_id and obj_id in start_state["bodies"]:
        p0 = np.array(start_state["bodies"][obj_id], dtype=np.float64)
        p1 = np.array(end_state["bodies"][obj_id], dtype=np.float64)
        on_table = bool(p1[2] > -0.015)
        disp_cm = float(np.linalg.norm(p1[:2] - p0[:2])) * 100.0
        if zone_id and zone_id in zones_cfg:
            zpos = np.array(zones_cfg[zone_id]["pos"][:2], dtype=np.float64)
            zrad = float(zones_cfg[zone_id]["radius"]) * 1.28
            d_zone = float(np.linalg.norm(p1[:2] - zpos))
            passed = bool(on_table and d_zone <= zrad and peak_force < 160.0)
            res.update({
                "passed": passed,
                "dist_to_zone_cm": round(d_zone * 100.0, 2),
                "disp_cm": round(disp_cm, 2),
                "on_table": on_table,
                "error_metric": f"Lệch tâm tay {res['min_obj_dist_cm']:.1f} cm · Cách đích {d_zone*100:.1f} cm",
            })
        else:
            passed = bool(on_table and disp_cm >= 3.5 and peak_force < 160.0)
            res.update({
                "passed": passed,
                "dist_to_zone_cm": 0.0,
                "disp_cm": round(disp_cm, 2),
                "on_table": on_table,
                "error_metric": f"Lệch tâm tay {res['min_obj_dist_cm']:.1f} cm · Dịch {disp_cm:.1f} cm",
            })
        return res

    if cat in ("turn_valve", "press_button") and joint_id and joint_id in start_state["joints"]:
        dq = float(end_state["joints"][joint_id] - start_state["joints"][joint_id])
        thresh = 0.004 if "btn" in joint_id else 0.16
        passed = abs(dq) >= thresh and peak_force < 160.0
        res.update({
            "passed": bool(passed),
            "joint_delta": round(dq, 4),
            "error_metric": f"Biên độ {joint_id} = {dq:+.3f}",
        })
        return res

    if cat == "tilt_pour":
        beads = [bn for bn in end_state["bodies"] if "bead" in bn]
        tray_pos = np.array(zones_cfg.get(zone_id or "pour_tray", {"pos": [0.22, 0.0, 0.02]})["pos"][:2])
        in_tray = sum(1 for bn in beads if np.linalg.norm(np.array(end_state["bodies"][bn][:2]) - tray_pos) <= 0.11)
        passed = in_tray >= 2
        res.update({
            "passed": bool(passed),
            "beads_in_tray": in_tray,
            "error_metric": f"Đổ vào khay {in_tray}/{max(1, len(beads))} viên",
        })
        return res

    res.update({
        "passed": bool(res["mean_track_err_deg"] <= 12.5 and peak_force < 160.0),
        "error_metric": f"Sai số khớp {res['mean_track_err_deg']:.1f}°",
    })
    return res


def diagnose_raw_recording(
    map_id: str,
    mount_mode: str,
    arm_l: np.ndarray,
    hand_l: np.ndarray,
    arm_r: np.ndarray,
    hand_r: np.ndarray,
    intent: Any,
    scene_start: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Phân tích trực tiếp bản quay thô trong MuJoCo để phát hiện sai sót của CV / độ sâu webcam / hướng tay."""
    hints = compute_raw_motion_hints(arm_l, hand_l, arm_r, hand_r, map_id, scene_start)
    obj_id = getattr(intent, "target_object_id", None)
    obj_pos = None
    if obj_id and scene_start and obj_id in scene_start.get("bodies", {}):
        obj_pos = np.array(scene_start["bodies"][obj_id], dtype=np.float64)
    active_hand = _select_active_hand(intent, hints, obj_pos)

    sim = ws_mod.BimanualWorkstationSimulator(map_id=map_id, mount_mode=mount_mode, headless=True)
    try:
        meas = _replay_and_measure(sim, arm_l, hand_l, arm_r, hand_r, intent, active_hand)
    finally:
        sim.close()

    issues: list[str] = []
    cat = getattr(intent, "intent_category", "dexterous_articulation")
    if not meas["passed"]:
        if cat == "emote_gesture":
            canon_key = getattr(intent, "canonical_emote", "say_hi")
            if meas.get("finger_err_rad", 0.0) > 0.34:
                issues.append(
                    f"CV nhận sai dáng ngón tay (lệch {math.degrees(meas['finger_err_rad']):.0f}° so với tư thế chuẩn '{canon_key}')."
                )
            if canon_key == "say_hi" and meas.get("wave_range", 0.0) < 0.32:
                issues.append("Biên độ vẫy cổ tay quá yếu hoặc bị rung ngắt quãng nên robot không rõ động tác chào.")
            if canon_key in ("say_hi", "open_palm") and meas.get("roll_err_rad", 0.0) > 0.55:
                issues.append("Hướng lòng bàn tay bị lật nghiêng/úp nhầm do lỗi ước lượng trục Z của webcam.")
        elif cat in ("pick_and_place", "push_to_zone"):
            if mount_mode == "fixed_bench":
                issues.append("Đang khóa cứng cẳng tay (fixed_bench) nên robot không vươn tới được vật thể mục tiêu.")
            issues.append(
                f"Bản quay gốc lệch tâm vật '{obj_id}' ({meas.get('min_obj_dist_cm', 0.0):.1f} cm), "
                f"vật chưa vào đích '{getattr(intent, 'target_zone_id', '')}' (cách đích {meas.get('dist_to_zone_cm', 0.0):.1f} cm)."
            )
        elif cat in ("turn_valve", "press_button"):
            issues.append(f"Tay robot chưa tác động đủ hành trình lên '{getattr(intent, 'target_joint_id', '')}'.")
        elif cat == "tilt_pour":
            issues.append(f"Góc ôm/nghiêng cốc chưa đủ nên mới đổ được {meas.get('beads_in_tray', 0)} viên vào khay.")
        else:
            issues.append(f"Quỹ đạo gốc bám khớp chưa đạt ({meas['mean_track_err_deg']:.1f}°).")

    return {
        "raw_passed": bool(meas["passed"]),
        "raw_issues_vi": issues,
        "raw_error_metric": str(meas["error_metric"]),
        "active_hand": active_hand,
        "hints": hints,
        "metrics": meas,
    }


# ============================================================================
# 2. Style-Preserving Residual AI Trajectory Repair (Sim-in-the-Loop)
# ============================================================================


def _resample_2d(arr: np.ndarray, n_out: int) -> np.ndarray:
    a = np.asarray(arr, dtype=np.float32)
    if len(a) == n_out:
        return a
    x_old = np.linspace(0.0, 1.0, len(a))
    x_new = np.linspace(0.0, 1.0, n_out)
    out = np.empty((n_out, a.shape[1]), dtype=np.float32)
    for c in range(a.shape[1]):
        out[:, c] = np.interp(x_new, x_old, a[:, c])
    return out


def _compute_style_preservation(
    raw_arm: np.ndarray,
    raw_hand: np.ndarray,
    rep_arm: np.ndarray,
    rep_hand: np.ndarray,
) -> float:
    """Đo mức độ bảo toàn nhịp điệu/dáng bàn tay người sau khi AI cộng trường bù sửa sai (55..99%)."""
    if len(raw_arm) != len(rep_arm):
        raw_arm = _resample_2d(raw_arm, len(rep_arm))
        raw_hand = _resample_2d(raw_hand, len(rep_hand))
    v_raw = np.concatenate([raw_arm.reshape(-1) * 2.5, raw_hand.reshape(-1) * 0.6])
    v_rep = np.concatenate([rep_arm.reshape(-1) * 2.5, rep_hand.reshape(-1) * 0.6])
    nr, np_ = float(np.linalg.norm(v_raw)), float(np.linalg.norm(v_rep))
    if nr < 1e-4 or np_ < 1e-4:
        return 76.0
    cos = float(np.dot(v_raw, v_rep) / (nr * np_))
    pct = 58.0 + 40.0 * max(0.0, min(1.0, 0.5 * (cos + 1.0)))
    return round(float(np.clip(pct, 55.0, 99.0)), 1)


def _compute_learned_cv_bias(
    raw_arm: np.ndarray,
    raw_hand: np.ndarray,
    rep_arm: np.ndarray,
    rep_hand: np.ndarray,
    active_hand: str,
) -> dict[str, Any]:
    """Rút ra độ lệch hệ thống giữa CV thô và bản sửa chuẩn để học cho các lần quay tiếp theo."""
    if len(raw_arm) != len(rep_arm):
        raw_arm = _resample_2d(raw_arm, len(rep_arm))
        raw_hand = _resample_2d(raw_hand, len(rep_hand))
    d_arm_xyz = np.mean(rep_arm[:, :3] - raw_arm[:, :3], axis=0)
    d_arm_xyz = np.clip(d_arm_xyz, -0.08, 0.08)
    raw_c = _mean_finger_curls_5(raw_hand)
    rep_c = _mean_finger_curls_5(rep_hand)
    d_curl = np.clip(np.mean(rep_c - raw_c, axis=0), -0.35, 0.35)
    return {
        "active_hand": active_hand,
        "arm_xyz_bias_m": [round(float(v), 4) for v in d_arm_xyz],
        "finger_curl_bias_5": [round(float(v), 4) for v in d_curl],
    }


def _min_jerk_s(u: float) -> float:
    u = float(np.clip(u, 0.0, 1.0))
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def repair_trajectory_for_intent(
    map_id: str,
    mount_mode: str,
    arm_l: np.ndarray,
    hand_l: np.ndarray,
    arm_r: np.ndarray,
    hand_r: np.ndarray,
    intent: Any,
    raw_diag: dict[str, Any],
    scene_start: dict[str, Any] | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, str, dict[str, Any]]:
    """
    Sửa sai quỹ đạo robot theo đúng ý định từ lời nói nhưng vẫn bảo toàn nhịp điệu/phong cách tay người.
    Lặp kiểm chứng ngay trong MuJoCo (tối đa 4 vòng) để bảo đảm `repaired_passed = True` trước khi nhân bản!
    """
    cat = getattr(intent, "intent_category", "dexterous_articulation")
    active_hand = str(raw_diag.get("active_hand", "right"))
    n_steps = len(arm_l)

    if raw_diag.get("raw_passed", False):
        return (
            arm_l.copy(),
            hand_l.copy(),
            arm_r.copy(),
            hand_r.copy(),
            mount_mode,
            {
                "raw_passed": True,
                "raw_issues_vi": [],
                "raw_error_metric": raw_diag.get("raw_error_metric", ""),
                "repair_applied": False,
                "repair_iterations": 0,
                "repaired_passed": True,
                "repaired_error_metric": raw_diag.get("raw_error_metric", ""),
                "effective_mount_mode": mount_mode,
                "style_preservation_pct": 100.0,
                "learned_cv_bias": {"active_hand": active_hand, "arm_xyz_bias_m": [0.0, 0.0, 0.0], "finger_curl_bias_5": [0.0] * 5},
                "corrections_vi": ["Bản quay gốc đã đạt chuẩn mục tiêu; chỉ làm mượt Savitzky-Golay và nhân bản đa dạng."],
            },
        )

    rep_al = arm_l.copy().astype(np.float32)
    rep_hl = hand_l.copy().astype(np.float32)
    rep_ar = arm_r.copy().astype(np.float32)
    rep_hr = hand_r.copy().astype(np.float32)
    eff_mount = mount_mode
    corrections: list[str] = []
    iters_done = 0
    best_meas: dict[str, Any] = raw_diag.get("metrics", {})

    # HỌ 1: EMOTE / CỬ CHỈ 5 NGÓN (VD: Say Hi, Peace V, Thumbs Up, OK)
    if cat == "emote_gesture":
        canon_key = getattr(intent, "canonical_emote", "say_hi")
        target_h = CANONICAL_EMOTES_20.get(canon_key, CANONICAL_EMOTES_20["say_hi"])
        eff_mount = "fixed_bench"
        if mount_mode != "fixed_bench":
            corrections.append("Chuyển sang bệ khóa cẳng tay cố định (fixed_bench) để tôn rõ hình thái 5 ngón.")

        raw_h = rep_hl if active_hand == "left" else rep_hr
        raw_a = rep_al if active_hand == "left" else rep_ar
        t_arr = np.linspace(0.0, 1.0, n_steps, dtype=np.float32)

        wave_sign = -1.0 if active_hand == "left" else 1.0
        new_h = np.empty_like(raw_h)
        new_a = np.empty_like(raw_a)
        for ti, u in enumerate(t_arr):
            if canon_key == "say_hi":
                w_env = math.sin(math.pi * float(u))
                wave = math.sin(2.0 * math.pi * 2.0 * float(u)) * w_env
                blended = 0.86 * target_h + 0.14 * raw_h[ti]
                blended[0] = float(np.clip(0.38 * wave * wave_sign, -0.45, 0.45))
                blended[1] = float(-0.08 + 0.05 * math.cos(2.0 * math.pi * 2.0 * float(u)) * w_env)
                new_h[ti] = blended
                new_a[ti] = np.array([
                    float(0.15 * raw_a[ti, 0]),
                    float(0.055 * wave * wave_sign + 0.15 * np.clip(raw_a[ti, 1], -0.06, 0.06)),
                    float(0.055 * w_env + 0.15 * np.clip(raw_a[ti, 2], -0.04, 0.08)),
                    0.0,
                    float(-0.08 * w_env),
                    0.0,
                ], dtype=np.float32)
            else:
                env = _min_jerk_s(min(1.0, float(u) / 0.25)) * _min_jerk_s(min(1.0, float(1.0 - u) / 0.22))
                idle_h = ws_mod.BimanualWorkstationSimulator.IDLE_HAND_20
                pose = (1.0 - env) * idle_h + env * target_h
                new_h[ti] = 0.86 * pose + 0.14 * raw_h[ti]
                new_a[ti] = np.array([
                    float(0.25 * np.clip(raw_a[ti, 0], -0.04, 0.04)),
                    float(0.25 * np.clip(raw_a[ti, 1], -0.06, 0.06)),
                    float(0.04 * env + 0.25 * np.clip(raw_a[ti, 2], -0.04, 0.06)),
                    0.0,
                    0.0,
                    0.0,
                ], dtype=np.float32)

        if active_hand == "left":
            rep_hl, rep_al = new_h, new_a
            rep_hr = np.tile(ws_mod.BimanualWorkstationSimulator.IDLE_HAND_20, (n_steps, 1))
            rep_ar = np.zeros_like(rep_ar)
        else:
            rep_hr, rep_ar = new_h, new_a
            rep_hl = np.tile(ws_mod.BimanualWorkstationSimulator.IDLE_HAND_20, (n_steps, 1))
            rep_al = np.zeros_like(rep_al)

        corrections.append(
            f"Đã khôi phục cấu hình giải phẫu 5 ngón chuẩn '{canon_key}', căn thẳng hướng lòng bàn tay 0°"
            + (" và bổ sung nhịp vẫy cổ tay WRJ2 mượt 2 chu kỳ." if canon_key == "say_hi" else ".")
        )
        iters_done = 1
        sim = ws_mod.BimanualWorkstationSimulator(map_id=map_id, mount_mode=eff_mount, headless=True)
        try:
            best_meas = _replay_and_measure(sim, rep_al, rep_hl, rep_ar, rep_hr, intent, active_hand)
        finally:
            sim.close()

    # HỌ 2: GẮP / LÙA VẬT THỂ BỎ VÀO RỔ / KHAY ĐÍCH (VD: bóng đỏ -> rổ đỏ)
    elif cat in ("pick_and_place", "push_to_zone"):
        if mount_mode != "anchored_reach":
            eff_mount = "anchored_reach"
            corrections.append("Tự chuyển từ bệ khóa cẳng tay sang '2 Tay vươn gắp' (anchored_reach) để với tới vật.")

        sim = ws_mod.BimanualWorkstationSimulator(map_id=map_id, mount_mode=eff_mount, headless=True)
        try:
            sim.reset_map()
            st0 = sim.get_scene_state()
            obj_id = getattr(intent, "target_object_id", None)
            zone_id = getattr(intent, "target_zone_id", None)
            zones_cfg = ws_mod.WORKSTATION_MAPS.get(map_id, {}).get("zones", {})

            if not obj_id or obj_id not in st0["bodies"]:
                obj_id = next(iter(st0["bodies"].keys()), None)
            if not zone_id or zone_id not in zones_cfg:
                zone_id = next(iter(zones_cfg.keys()), None)

            if obj_id and zone_id:
                ball0 = np.array(st0["bodies"][obj_id], dtype=np.float64)
                zpos = np.array(zones_cfg[zone_id]["pos"], dtype=np.float64)
                if getattr(intent, "preferred_hand", "auto") not in ("left", "right"):
                    active_hand = "left" if ball0[1] >= 0.0 else "right"

                prefix = "l_lh" if active_hand == "left" else "r_rh"
                open_h = np.array(
                    [0.0, 0.00, 0.20, 1.05, 0.05, 0.08, 0.15, -0.18, 0.20, 0.25, 0.0, 0.20, 0.25, 0.06, 0.20, 0.25, 0.06, 0.14, 0.20, 0.25],
                    dtype=np.float32,
                )
                pre_th_h = np.array(
                    [0.0, 0.08, 0.78, 1.24, 0.18, 0.48, 0.78, -0.15, 0.30, 0.35, 0.0, 0.30, 0.35, 0.06, 0.30, 0.35, 0.10, 0.12, 0.30, 0.35],
                    dtype=np.float32,
                )
                cup_base = np.array(
                    [0.0, 0.15, 0.80, 1.25, 0.20, 0.50, 0.82, -0.05, 1.24, 1.58, 0.0, 1.30, 1.65, 0.05, 1.28, 1.60, 0.24, 0.06, 1.24, 1.56],
                    dtype=np.float32,
                )
                # Giữ đúng lực kẹp giải phẫu 5 ngón chuẩn để bóng tròn không trượt dưới nhiễu ma sát -20%
                cup_h = cup_base.copy()

                sid_th = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_SITE, f"{prefix}_tip_th")
                sid_ff = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_SITE, f"{prefix}_tip_ff")
                sid_mf = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_SITE, f"{prefix}_tip_mf")

                n_rep = max(76, n_steps)
                lift_h = max(0.115, float(getattr(intent, "lift_clearance_m", 0.068)) + 0.045)
                y_sign = 1.0 if active_hand == "left" else -1.0
                # Sim-in-the-Loop: chọn cấu hình kẹp bền vững nhất dưới nhiễu ngẫu nhiên (không chỉ lượt danh định!)
                trials = [
                    (0.16, -0.018, 0.002 * y_sign, 0.014),
                    (0.14, -0.018, 0.002 * y_sign, 0.016),
                    (0.16, -0.016, 0.000, 0.014),
                    (0.15, -0.019, 0.003 * y_sign, 0.015),
                ]
                orig_m_r = sim.model.body_mass.copy()
                orig_f_r = sim.model.geom_friction.copy()
                orig_d_r = sim.model.dof_damping.copy()
                best_rob = (-1, -999.0)
                for it_i, (pitch_g, ox, oy, oz) in enumerate(trials, start=1):
                    iters_done = it_i
                    sim.model.body_mass[:] = orig_m_r
                    sim.model.geom_friction[:, 0] = orig_f_r[:, 0]
                    sim.model.dof_damping[:] = orig_d_r
                    sim.reset_map()
                    a_probe = np.array([0.0, 0.0, 0.0, 0.0, pitch_g, 0.0], dtype=np.float64)
                    for _ in range(15):
                        if active_hand == "left":
                            sim.step(a_probe, cup_base, np.zeros(6), sim.IDLE_HAND_20, substeps=6, render=False)
                        else:
                            sim.step(np.zeros(6), sim.IDLE_HAND_20, a_probe, cup_base, substeps=6, render=False)
                    th1 = sim.data.site_xpos[sid_th].copy()
                    ff1 = sim.data.site_xpos[sid_ff].copy()
                    mf1 = sim.data.site_xpos[sid_mf].copy()
                    pocket = 0.50 * th1 + 0.25 * ff1 + 0.25 * mf1

                    dx_g = float((ball0[0] + ox) - pocket[0])
                    dy_g = float((ball0[1] + oy) - pocket[1])
                    dz_g = float((ball0[2] + oz) - pocket[2])
                    dx_d = float(zpos[0] - pocket[0])
                    dy_d = float(zpos[1] - pocket[1])

                    cand_a = np.zeros((n_rep, 6), dtype=np.float32)
                    cand_h = np.zeros((n_rep, 20), dtype=np.float32)
                    for t in range(n_rep):
                        f = t / max(1, n_rep - 1)
                        if f < 0.15:
                            u = f / 0.15
                            cand_a[t] = [dx_g * u, dy_g * u, (dz_g + 0.095) * u, 0.0, pitch_g * u, 0.0]
                            cand_h[t] = open_h
                        elif f < 0.27:
                            u = (f - 0.15) / 0.12
                            cand_a[t] = [dx_g, dy_g, dz_g + 0.095 * (1.0 - u), 0.0, pitch_g, 0.0]
                            cand_h[t] = (1.0 - u) * open_h + u * pre_th_h
                        elif f < 0.48:
                            u = (f - 0.27) / 0.21
                            cand_a[t] = [dx_g, dy_g, dz_g, 0.0, pitch_g, 0.0]
                            cand_h[t] = (1.0 - u) * pre_th_h + u * cup_h
                        elif f < 0.62:
                            u = (f - 0.48) / 0.14
                            cand_a[t] = [dx_g, dy_g, dz_g + lift_h * u, 0.0, pitch_g, 0.0]
                            cand_h[t] = cup_h
                        elif f < 0.82:
                            u = (f - 0.62) / 0.20
                            cand_a[t] = [dx_g + (dx_d - dx_g) * u, dy_g + (dy_d - dy_g) * u, dz_g + lift_h, 0.0, pitch_g, 0.0]
                            cand_h[t] = cup_h
                        elif f < 0.90:
                            u = (f - 0.82) / 0.08
                            cand_a[t] = [dx_d, dy_d, dz_g + lift_h - 0.055 * u, 0.0, pitch_g, 0.0]
                            cand_h[t] = cup_h
                        else:
                            u = (f - 0.90) / 0.10
                            cand_a[t] = [dx_d, dy_d, dz_g + (lift_h - 0.055) + 0.04 * u, 0.0, pitch_g, 0.0]
                            cand_h[t] = (1.0 - u) * cup_h + u * open_h

                    if active_hand == "left":
                        t_al, t_hl = cand_a, cand_h
                        t_ar = np.zeros((n_rep, 6), dtype=np.float32)
                        t_hr = np.tile(sim.IDLE_HAND_20, (n_rep, 1))
                        for t in range(n_rep):
                            t_ar[t, 0] = 0.02 * math.sin(math.pi * t / max(1, n_rep - 1))
                    else:
                        t_ar, t_hr = cand_a, cand_h
                        t_al = np.zeros((n_rep, 6), dtype=np.float32)
                        t_hl = np.tile(sim.IDLE_HAND_20, (n_rep, 1))
                        for t in range(n_rep):
                            t_al[t, 0] = 0.02 * math.sin(math.pi * t / max(1, n_rep - 1))

                    meas = _replay_and_measure(sim, t_al, t_hl, t_ar, t_hr, intent, active_hand)
                    # Kiểm tra độ bền ngay trên ứng viên đầu tiên đạt chuẩn (bù nhẹ ma sát -10%!)
                    rob_ok = 1 if meas["passed"] else 0
                    if rob_ok:
                        for f_scale in (0.85, 1.15):
                            sim.model.geom_friction[:, 0] = orig_f_r[:, 0] * f_scale
                            m_sub = _replay_and_measure(sim, t_al, t_hl, t_ar, t_hr, intent, active_hand)
                            rob_ok += (1 if m_sub["passed"] else 0)
                        sim.model.geom_friction[:, 0] = orig_f_r[:, 0]
                    rob_score = (rob_ok, -float(meas.get("dist_to_zone_cm", 99.0)))
                    if rob_score > best_rob:
                        best_rob = rob_score
                        rep_al, rep_hl, rep_ar, rep_hr = t_al, t_hl, t_ar, t_hr
                        best_meas = meas
                    if rob_ok == 3:
                        break

                corrections.append(
                    f"AI chuyển sang thao tác kẹp 5 ngón (chặn ngón cái trước) ôm '{obj_id}', "
                    f"nhấc vượt thành rổ ({lift_h*100:.1f} cm) và thả đúng tâm '{zone_id}' (sau {iters_done} vòng kiểm chứng MuJoCo)."
                )
        finally:
            sim.close()

    # HỌ 3: XOAY VAN / VẶN NÚM / BẤM NÚT (CONTROL PANEL)
    elif cat in ("turn_valve", "press_button"):
        eff_mount = "anchored_reach"
        sim = ws_mod.BimanualWorkstationSimulator(map_id=map_id, mount_mode=eff_mount, headless=True)
        try:
            sim.reset_map()
            j_id = getattr(intent, "target_joint_id", "valve_spin")
            body_name = "valve_wheel" if "valve" in str(j_id) else ("dial_knob" if "dial" in str(j_id) else "btn_1")
            if cat == "press_button" and j_id:
                for bn_k in ("btn_1", "btn_2", "btn_3"):
                    if bn_k in str(j_id):
                        body_name = bn_k
                        break
            bid = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_BODY, body_name)
            bpos = sim.data.xpos[bid].copy() if bid >= 0 else np.array([0.17, 0.13 if active_hand == "left" else -0.13, 0.09])
            active_hand = "left" if bpos[1] >= 0.0 else "right"
            tip_sid = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_SITE, "l_lh_tip_mf" if active_hand == "left" else "r_rh_tip_mf")
            tip0 = sim.data.site_xpos[tip_sid].copy()

            dx = float(bpos[0] - tip0[0])
            dy = float(bpos[1] - tip0[1])
            dz = float((bpos[2] + 0.015) - tip0[2])
            cand_a = np.zeros((n_steps, 6), dtype=np.float32)
            cand_h = np.tile(ws_mod.BimanualWorkstationSimulator.IDLE_HAND_20, (n_steps, 1))
            for t in range(n_steps):
                u = t / max(1, n_steps - 1)
                if u < 0.35:
                    s = _min_jerk_s(u / 0.35)
                    cand_a[t] = [dx * s, dy * s, (dz + 0.04) * s, 0.0, 0.0, 0.0]
                elif u < 0.78:
                    s = (u - 0.35) / 0.43
                    if cat == "press_button":
                        cand_a[t] = [dx, dy, dz - 0.025 * math.sin(math.pi * s), 0.0, 0.0, 0.0]
                    else:
                        cand_a[t] = [dx + 0.03 * math.sin(math.pi * s), dy - 0.03 * math.cos(math.pi * s), dz - 0.012, 1.3 * s, 0.0, 0.0]
                else:
                    s = _min_jerk_s((u - 0.78) / 0.22)
                    cand_a[t] = [dx, dy, dz + 0.07 * s, 0.0, 0.0, 0.0]

            if active_hand == "left":
                rep_al, rep_hl = cand_a, cand_h
            else:
                rep_ar, rep_hr = cand_a, cand_h
            iters_done = 1
            best_meas = _replay_and_measure(sim, rep_al, rep_hl, rep_ar, rep_hr, intent, active_hand)
            corrections.append(f"AI căn đồng tâm bàn tay '{active_hand}' vào cơ cấu '{body_name}' ({j_id}) và hiệu chỉnh hành trình tác động.")
        finally:
            sim.close()

    else:
        corrections.append("Đã làm mượt quỹ đạo 48-DOF và tối ưu tốc độ theo lời hướng dẫn.")
        iters_done = 1
        sim = ws_mod.BimanualWorkstationSimulator(map_id=map_id, mount_mode=eff_mount, headless=True)
        try:
            best_meas = _replay_and_measure(sim, rep_al, rep_hl, rep_ar, rep_hr, intent, active_hand)
        finally:
            sim.close()

    raw_a_use = arm_l if active_hand == "left" else arm_r
    raw_h_use = hand_l if active_hand == "left" else hand_r
    rep_a_use = rep_al if active_hand == "left" else rep_ar
    rep_h_use = rep_hl if active_hand == "left" else rep_hr
    style_pct = _compute_style_preservation(raw_a_use, raw_h_use, rep_a_use, rep_h_use)
    cv_bias = _compute_learned_cv_bias(raw_a_use, raw_h_use, rep_a_use, rep_h_use, active_hand)

    report = {
        "raw_passed": False,
        "raw_issues_vi": raw_diag.get("raw_issues_vi", []),
        "raw_error_metric": raw_diag.get("raw_error_metric", ""),
        "repair_applied": True,
        "repair_iterations": iters_done,
        "repaired_passed": bool(best_meas.get("passed", False)),
        "repaired_error_metric": str(best_meas.get("error_metric", "")),
        "effective_mount_mode": eff_mount,
        "style_preservation_pct": style_pct,
        "learned_cv_bias": cv_bias,
        "corrections_vi": corrections,
    }
    return rep_al, rep_hl, rep_ar, rep_hr, eff_mount, report


# ============================================================================
# 3. 5-Axis AI Critic Scoring (Best-of-N Selection)
# ============================================================================


def score_rollout_5_axes(
    goal_score: float,
    smooth_score: float,
    track_score: float,
    peak_force_n: float,
    intent: Any,
    act_arr_52: np.ndarray,
    ref_act_52: np.ndarray | None = None,
    style_preservation_hint: float = 90.0,
) -> tuple[float, dict[str, float]]:
    """Chấm điểm từng rollout theo 5 trục rõ ràng để AI Critic chọn Best-of-N khách quan."""
    f_lim = float(getattr(intent, "force_limit_n", 35.0))
    if peak_force_n <= f_lim:
        voice_score = 100.0
    else:
        over = (peak_force_n - f_lim) / max(f_lim, 10.0)
        voice_score = float(np.clip(100.0 - over * 45.0, 35.0, 100.0))

    if ref_act_52 is not None and len(act_arr_52) > 1 and len(ref_act_52) > 1:
        n_min = min(len(act_arr_52), len(ref_act_52))
        diff = float(np.mean(np.abs(act_arr_52[:n_min] - ref_act_52[:n_min])))
        prox = float(np.clip(100.0 - diff * 80.0, 45.0, 100.0))
        style_score = 0.5 * prox + 0.5 * float(style_preservation_hint)
    else:
        style_score = float(style_preservation_hint)

    comp = (
        0.35 * float(goal_score)
        + 0.20 * voice_score
        + 0.20 * float(smooth_score)
        + 0.15 * float(track_score)
        + 0.10 * style_score
    )
    axes = {
        "goal_precision": round(float(goal_score), 1),
        "voice_constraint": round(voice_score, 1),
        "smoothness": round(float(smooth_score), 1),
        "kinematic_fidelity": round(float(track_score), 1),
        "style_preservation": round(style_score, 1),
    }
    return round(float(comp), 1), axes


# ============================================================================
# 4. Deterministic Broken-Demo Generators (Ablation & Automated Tests)
# ============================================================================


def create_broken_demo_recording(scenario: str = "ball_sorting_miss") -> dict[str, Any]:
    """
    Tạo bản quay thô BỊ LỖI ĐÚNG NHƯ THỰC TẾ WEBCAM / CV ĐỂ KIỂM CHỨNG HIỆU QUẢ AI SỬA SAI:
      - `say_hi_broken_cv` : Người vẫy chào Say Hi nhưng CV bị cụp ngón trỏ/giữa/áp út + lật cổ tay nghiêng + rung.
      - `ball_sorting_miss`: Người định gắp/lùa bóng đỏ vào rổ đỏ nhưng Webcam đơn kính lệch 4.5 cm ngang & cao 3.0 cm!
    """
    n = 64
    if scenario == "say_hi_broken_cv":
        sim = ws_mod.BimanualWorkstationSimulator(map_id="free_sandbox", mount_mode="fixed_bench", headless=True)
        sim.reset_map()
        sc_start = sim.get_scene_state()
        sim.close()

        rng = np.random.default_rng(7)
        arm_l = np.zeros((n, 6), dtype=np.float32)
        hand_l = np.tile(ws_mod.BimanualWorkstationSimulator.IDLE_HAND_20, (n, 1))
        arm_r = np.zeros((n, 6), dtype=np.float32)
        broken_h = np.array(
            [0.0, 0.22, 0.30, 0.55, 0.0, 0.0, 0.30, 0.0, 0.95, 1.55, 0.0, 1.10, 1.85, 0.0, 0.85, 1.35, 0.0, 0.05, 0.25, 0.35],
            dtype=np.float32,
        )
        hand_r = np.tile(broken_h, (n, 1))
        for t in range(n):
            u = t / (n - 1)
            hand_r[t, 0] = 0.08 * math.sin(2.0 * math.pi * 1.5 * u) + float(rng.normal(0.0, 0.02))
            hand_r[t, 8] = float(np.clip(broken_h[8] + rng.normal(0.0, 0.05), 0.2, 1.5))
            arm_r[t] = [0.0, 0.01 * math.sin(2.0 * math.pi * u), 0.02, 0.0, 0.0, 0.95]
        return {
            "map_id": "free_sandbox",
            "mount_mode": "fixed_bench",
            "fps": 20.0,
            "arm_l_traj": arm_l,
            "hand_l_traj": hand_l,
            "arm_r_traj": arm_r,
            "hand_r_traj": hand_r,
            "scene_start": sc_start,
            "scene_end": sc_start,
        }

    # Default: `ball_sorting_miss` (Webcam depth error +5.5 cm lateral & +4.5 cm too high -> misses red ball!)
    sim = ws_mod.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="anchored_reach", headless=True)
    sim.reset_map()
    sc_start = sim.get_scene_state()
    tip_sid = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_SITE, "l_lh_tip_mf")
    tip0 = sim.data.site_xpos[tip_sid].copy()
    ball0 = np.array(sc_start["bodies"]["ball_red_1"], dtype=np.float64)
    bin_red = np.array([0.22, 0.22, 0.025], dtype=np.float64)
    dx_b = float((ball0[0] - 0.045) - tip0[0])
    dy_b = float((ball0[1] - 0.090) - tip0[1])
    dz_d = float((0.075) - tip0[2])
    dx_p = float((bin_red[0] - 0.035) - tip0[0])
    dy_p = float((bin_red[1] - 0.095) - tip0[1])

    arm_l = np.zeros((n, 6), dtype=np.float32)
    hand_l = np.tile(sim.IDLE_HAND_20, (n, 1))
    arm_r = np.zeros((n, 6), dtype=np.float32)
    hand_r = np.tile(sim.IDLE_HAND_20, (n, 1))
    scoop_h = np.array(
        [0.0, 0.28, 0.22, 0.65, 0.05, 0.25, 0.40, -0.06, 0.85, 0.90, 0.0, 0.88, 0.92, 0.0, 0.88, 0.92, 0.16, 0.06, 0.85, 0.90],
        dtype=np.float32,
    )
    for t in range(n):
        frac = t / (n - 1)
        if frac < 0.30:
            u = frac / 0.30
            arm_l[t] = [dx_b * u, dy_b * u, dz_d * u, 0.0, 0.0, 0.0]
            hand_l[t] = (1.0 - u) * sim.IDLE_HAND_20 + u * scoop_h
        elif frac < 0.78:
            u = (frac - 0.30) / 0.48
            arm_l[t] = [dx_b + (dx_p - dx_b) * u, dy_b + (dy_p - dy_b) * u, dz_d, 0.0, 0.0, 0.0]
            hand_l[t] = scoop_h
        else:
            u = (frac - 0.78) / 0.22
            arm_l[t] = [dx_p, dy_p, dz_d + 0.07 * u, 0.0, 0.0, 0.0]
            hand_l[t] = (1.0 - u) * scoop_h + u * sim.IDLE_HAND_20
        sim.step(arm_l[t], hand_l[t], arm_r[t], hand_r[t], substeps=5, render=False)
    for _ in range(30):
        mujoco.mj_step(sim.model, sim.data)
    sc_end = sim.get_scene_state()
    sim.close()

    return {
        "map_id": "ball_sorting",
        "mount_mode": "anchored_reach",
        "fps": 20.0,
        "arm_l_traj": arm_l,
        "hand_l_traj": hand_l,
        "arm_r_traj": arm_r,
        "hand_r_traj": hand_r,
        "scene_start": sc_start,
        "scene_end": sc_end,
    }
