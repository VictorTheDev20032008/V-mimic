"""
V-Mimic Studio — Module 15: Continual Experience Vault & Real-Time Learned Skill Recall
---------------------------------------------------------------------------------------
Đóng kín Vòng lặp 2 (Nhớ & Tự Chạy Chuẩn):
  - Lưu **Quỹ Đạo Vàng 48-DOF** (`golden_traj.npz`) + **Chữ Ký CV 16 Chiều** (bản thô lẫn bản sửa chuẩn)
    sau mỗi lần AI sửa sai & nhân bản kiểm định thành công.
  - Học dần **sai lệch hệ thống của Camera/CV (`global_cv_bias`)** bằng EMA (α = 0.35) để các lần dạy
    kỹ năng mới tiếp theo chính xác hơn ngay từ đầu.
  - `LiveSkillRecognizer`: so khớp cửa sổ trượt 24 khung hình (~1.2s) trong `< 2 ms/frame` kèm chống rung
    **Hysteresis 5 khung hình** (`similarity >= 0.80`) — lần sau người dùng chỉ cần vẫy tay "Say Hi" là
    robot tự nhận ra kỹ năng đã học và gọi thẳng Quỹ Đạo Vàng mượt mà 100%!
"""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_VAULT_DIR = ROOT_DIR / "outputs" / "experience_vault"
_VAULT_LOCK = threading.Lock()


def _resolve_dir(vault_dir: Path | None = None) -> Path:
    d = Path(vault_dir) if vault_dir is not None else DEFAULT_VAULT_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def _atomic_write_json(path: Path, data: Any) -> None:
    payload = json.dumps(data, indent=2, ensure_ascii=False)
    with _VAULT_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.parent / f".{path.name}.{uuid.uuid4().hex[:8]}.tmp"
        tmp.write_text(payload, encoding="utf-8")
        for _ in range(5):
            try:
                os.replace(str(tmp), str(path))
                return
            except OSError:
                time.sleep(0.06)
        try:
            path.write_text(payload, encoding="utf-8")
        finally:
            tmp.unlink(missing_ok=True)


def _finger_curls_5(hand_arr: np.ndarray) -> np.ndarray:
    h = np.asarray(hand_arr, dtype=np.float32).reshape(-1, 20)
    th = np.clip((h[:, 2] + 0.35) * 0.40 + h[:, 6] * 0.55, 0.0, 1.0)
    ff = np.clip((h[:, 8] / 1.55) * 0.45 + (h[:, 9] / 2.80) * 0.55, 0.0, 1.0)
    mf = np.clip((h[:, 11] / 1.55) * 0.45 + (h[:, 12] / 2.80) * 0.55, 0.0, 1.0)
    rf = np.clip((h[:, 14] / 1.55) * 0.45 + (h[:, 15] / 2.80) * 0.55, 0.0, 1.0)
    lf = np.clip((h[:, 18] / 1.55) * 0.45 + (h[:, 19] / 2.80) * 0.55, 0.0, 1.0)
    return np.stack([th, ff, mf, rf, lf], axis=1)


# ============================================================================
# 1. 16-Dimensional Dynamic CV Signature & Similarity Metric
# ============================================================================

_SIG_WEIGHTS = np.array(
    [
        1.4, 1.6, 1.6, 1.5, 1.4,  # [0..4] Mean 5-finger curl (shape!)
        0.5, 0.5, 0.5, 0.5, 0.5,  # [5..9] Curl dynamics std
        1.0, 1.0,                 # [10..11] Palm up/down ratios
        2.6,                      # [12] Wrist wave / sway energy (separates Say Hi vs static Open Palm!)
        1.4,                      # [13] Spatial reach displacement
        1.2,                      # [14] Grasp closure swing
        1.0,                      # [15] Dominant hand side (0=left, 1=right)
    ],
    dtype=np.float32,
)
_SIG_WEIGHTS = _SIG_WEIGHTS / float(np.sum(_SIG_WEIGHTS))


def extract_cv_motion_signature(
    arm_l: np.ndarray,
    hand_l: np.ndarray,
    arm_r: np.ndarray,
    hand_r: np.ndarray,
    palm_ori_seq: list[str] | None = None,
    force_hand: str | None = None,
) -> np.ndarray:
    """Trích xuất vector chữ ký động học 16 chiều bất biến từ chuỗi 48-DOF."""
    al = np.asarray(arm_l, dtype=np.float32).reshape(-1, 6)
    hl = np.asarray(hand_l, dtype=np.float32).reshape(-1, 20)
    ar = np.asarray(arm_r, dtype=np.float32).reshape(-1, 6)
    hr = np.asarray(hand_r, dtype=np.float32).reshape(-1, 20)

    if force_hand in ("left", "right"):
        use_right = (force_hand == "right")
    else:
        e_l = float(np.std(al, axis=0).sum() + np.std(hl, axis=0).mean() * 0.4)
        e_r = float(np.std(ar, axis=0).sum() + np.std(hr, axis=0).mean() * 0.4)
        use_right = e_r >= e_l * 0.92

    aa = ar if use_right else al
    hh = hr if use_right else hl
    c5 = _finger_curls_5(hh)

    mean_c5 = np.mean(c5, axis=0)
    std_c5 = np.clip(np.std(c5, axis=0) * 3.0, 0.0, 1.0)

    if palm_ori_seq:
        n_p = max(1, len(palm_ori_seq))
        up_r = sum(1 for s in palm_ori_seq if "UP" in s) / n_p
        dn_r = sum(1 for s in palm_ori_seq if "DOWN" in s) / n_p
    else:
        rolls = np.abs(aa[:, 5])
        up_r = float(np.mean(rolls < 0.78))
        dn_r = float(np.mean(rolls > 2.20))

    sway = float(np.clip(np.std(hh[:, 0]) * 4.2 + np.std(aa[:, 1]) * 16.0, 0.0, 1.0))
    reach_disp = float(np.clip(np.linalg.norm(aa[-1, :3] - aa[0, :3]) * 3.5, 0.0, 1.0)) if len(aa) > 1 else 0.0
    mean_c_t = np.mean(c5, axis=1)
    grasp_swing = float(np.clip(np.max(mean_c_t) - np.min(mean_c_t), 0.0, 1.0))
    side_val = 1.0 if use_right else 0.0

    sig = np.concatenate([
        mean_c5,
        std_c5,
        np.array([up_r, dn_r, sway, reach_disp, grasp_swing, side_val], dtype=np.float32),
    ]).astype(np.float32)
    return sig


def compute_signature_similarity(sig_a: np.ndarray, sig_b: np.ndarray) -> float:
    """Độ tương đồng kết hợp Weighted-L1 + Cosine có khóa động học vẫy tay chống nhận nhầm."""
    a = np.asarray(sig_a, dtype=np.float32).reshape(16)
    b = np.asarray(sig_b, dtype=np.float32).reshape(16)

    w_l1 = float(np.sum(_SIG_WEIGHTS * np.abs(a - b)))
    sim_l1 = float(np.exp(-3.4 * w_l1))

    wa = a * np.sqrt(_SIG_WEIGHTS)
    wb = b * np.sqrt(_SIG_WEIGHTS)
    na, nb = float(np.linalg.norm(wa)), float(np.linalg.norm(wb))
    sim_cos = float(np.dot(wa, wb) / (na * nb)) if (na > 1e-5 and nb > 1e-5) else 0.0

    sim = 0.68 * sim_l1 + 0.32 * max(0.0, sim_cos)

    # Khóa chống nhận nhầm (Zero False-Positive Gate):
    # Kỹ năng có vẫy cổ tay động (sway >= 0.25) không bao giờ khớp tay đứng yên (sway < 0.14)!
    sway_diff = abs(float(a[12]) - float(b[12]))
    if max(float(a[12]), float(b[12])) >= 0.25 and min(float(a[12]), float(b[12])) < 0.14:
        sim *= 0.45
    elif sway_diff > 0.30:
        sim *= 0.72
    curl_diff = float(np.mean(np.abs(a[:5] - b[:5])))
    if curl_diff > 0.32:
        sim *= 0.50

    return round(float(np.clip(sim, 0.0, 1.0)), 4)


# ============================================================================
# 2. Persistent Experience Vault & Global CV Calibration Bias (EMA)
# ============================================================================


def get_global_cv_bias(vault_dir: Path | None = None) -> dict[str, Any]:
    vdir = _resolve_dir(vault_dir)
    fp = vdir / "cv_calibration.json"
    if not fp.exists():
        return {
            "samples": 0,
            "arm_xyz_bias_m": [0.0, 0.0, 0.0],
            "finger_curl_bias_5": [0.0, 0.0, 0.0, 0.0, 0.0],
            "updated_at": "",
        }
    try:
        return json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        return {"samples": 0, "arm_xyz_bias_m": [0.0, 0.0, 0.0], "finger_curl_bias_5": [0.0] * 5, "updated_at": ""}


def update_global_cv_bias(learned_cv_bias: dict[str, Any], vault_dir: Path | None = None, alpha: float = 0.35) -> dict[str, Any]:
    """Cập nhật sai lệch hệ thống CV bằng EMA (kẹp biên an toàn chống lệch tích lũy)."""
    vdir = _resolve_dir(vault_dir)
    cur = get_global_cv_bias(vdir)
    new_xyz = np.asarray(learned_cv_bias.get("arm_xyz_bias_m", [0.0, 0.0, 0.0]), dtype=np.float64)
    new_c5 = np.asarray(learned_cv_bias.get("finger_curl_bias_5", [0.0] * 5), dtype=np.float64)
    if float(np.linalg.norm(new_xyz)) < 1e-4 and float(np.linalg.norm(new_c5)) < 1e-4:
        return cur

    old_xyz = np.asarray(cur.get("arm_xyz_bias_m", [0.0, 0.0, 0.0]), dtype=np.float64)
    old_c5 = np.asarray(cur.get("finger_curl_bias_5", [0.0] * 5), dtype=np.float64)
    n_prev = int(cur.get("samples", 0))
    eff_a = 1.0 if n_prev == 0 else alpha

    xyz_upd = np.clip((1.0 - eff_a) * old_xyz + eff_a * new_xyz, -0.05, 0.05)
    c5_upd = np.clip((1.0 - eff_a) * old_c5 + eff_a * new_c5, -0.25, 0.25)
    updated = {
        "samples": n_prev + 1,
        "arm_xyz_bias_m": [round(float(v), 4) for v in xyz_upd],
        "finger_curl_bias_5": [round(float(v), 4) for v in c5_upd],
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    _atomic_write_json(vdir / "cv_calibration.json", updated)
    return updated


def list_vault_skills(vault_dir: Path | None = None) -> list[dict[str, Any]]:
    vdir = _resolve_dir(vault_dir)
    idx_file = vdir / "vault_index.json"
    if not idx_file.exists():
        return []
    try:
        items = json.loads(idx_file.read_text(encoding="utf-8"))
        return [it for it in items if (vdir / it["vault_id"] / "golden_traj.npz").exists()]
    except Exception:
        return []


def save_skill_to_vault(
    skill_name: str,
    map_id: str,
    mount_mode: str,
    intent_dict: dict[str, Any],
    raw_signature_16: np.ndarray,
    repaired_signature_16: np.ndarray,
    golden_arm_l: np.ndarray,
    golden_hand_l: np.ndarray,
    golden_arm_r: np.ndarray,
    golden_hand_r: np.ndarray,
    quality_score: float,
    repair_summary_vi: str = "",
    skill_id: str = "",
    vault_dir: Path | None = None,
) -> dict[str, Any]:
    """Lưu kỹ năng đã kiểm định vào Kho Kinh Nghiệm để lần sau tự nhận diện & chạy Quỹ Đạo Vàng."""
    vdir = _resolve_dir(vault_dir)
    vault_id = f"vault_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    entry_dir = vdir / vault_id
    entry_dir.mkdir(parents=True, exist_ok=True)

    np.savez_compressed(
        entry_dir / "golden_traj.npz",
        arm_l=np.asarray(golden_arm_l, dtype=np.float32),
        hand_l=np.asarray(golden_hand_l, dtype=np.float32),
        arm_r=np.asarray(golden_arm_r, dtype=np.float32),
        hand_r=np.asarray(golden_hand_r, dtype=np.float32),
    )

    entry = {
        "vault_id": vault_id,
        "skill_id": skill_id,
        "skill_name": skill_name,
        "map_id": map_id,
        "mount_mode": mount_mode,
        "intent_category": intent_dict.get("intent_category", "dexterous_articulation"),
        "canonical_emote": intent_dict.get("canonical_emote", "custom"),
        "voice_triggers": intent_dict.get("voice_triggers", []),
        "raw_voice_vi": intent_dict.get("raw_voice_vi", ""),
        "quality_score": round(float(quality_score), 1),
        "n_frames": int(len(golden_arm_l)),
        "repair_summary_vi": repair_summary_vi,
        "raw_signature_16": [round(float(v), 4) for v in np.asarray(raw_signature_16).reshape(16)],
        "repaired_signature_16": [round(float(v), 4) for v in np.asarray(repaired_signature_16).reshape(16)],
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    items = list_vault_skills(vdir)
    items.insert(0, entry)
    _atomic_write_json(vdir / "vault_index.json", items[:40])
    return entry


def load_golden_trajectory(vault_id: str, vault_dir: Path | None = None) -> dict[str, np.ndarray] | None:
    if not re.match(r"^[a-zA-Z0-9_\-]+$", vault_id):
        return None
    vdir = _resolve_dir(vault_dir)
    zp = vdir / vault_id / "golden_traj.npz"
    if not zp.exists():
        return None
    with np.load(zp) as z:
        return {
            "arm_l": z["arm_l"].astype(np.float32),
            "hand_l": z["hand_l"].astype(np.float32),
            "arm_r": z["arm_r"].astype(np.float32),
            "hand_r": z["hand_r"].astype(np.float32),
        }


def delete_vault_skill(vault_id: str, vault_dir: Path | None = None) -> bool:
    if not re.match(r"^[a-zA-Z0-9_\-]+$", vault_id):
        return False
    vdir = _resolve_dir(vault_dir)
    target = vdir / vault_id
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    items = [it for it in list_vault_skills(vdir) if it["vault_id"] != vault_id]
    _atomic_write_json(vdir / "vault_index.json", items)
    return True


# ============================================================================
# 3. LiveSkillRecognizer (< 2 ms/frame, Rolling Window + 5-Frame Hysteresis)
# ============================================================================


class LiveSkillRecognizer:
    """So khớp cử chỉ thời gian thực với Kho Kinh Nghiệm (chống nhận nhầm bằng Hysteresis)."""

    def __init__(
        self,
        vault_dir: Path | None = None,
        window_size: int = 24,
        min_frames: int = 12,
        threshold: float = 0.80,
        hysteresis: int = 5,
    ) -> None:
        self.vault_dir = vault_dir
        self.window_size = window_size
        self.min_frames = min_frames
        self.threshold = threshold
        self.hysteresis = hysteresis
        self._buf_al: deque[np.ndarray] = deque(maxlen=window_size)
        self._buf_hl: deque[np.ndarray] = deque(maxlen=window_size)
        self._buf_ar: deque[np.ndarray] = deque(maxlen=window_size)
        self._buf_hr: deque[np.ndarray] = deque(maxlen=window_size)
        self._buf_ori: deque[str] = deque(maxlen=window_size)
        self._entries: list[dict[str, Any]] = []
        self._streak_id: str = ""
        self._streak_count: int = 0
        self.reload_vault()

    def reload_vault(self) -> int:
        self._entries = list_vault_skills(self.vault_dir)
        return len(self._entries)

    def reset(self) -> None:
        self._buf_al.clear()
        self._buf_hl.clear()
        self._buf_ar.clear()
        self._buf_hr.clear()
        self._buf_ori.clear()
        self._streak_id = ""
        self._streak_count = 0

    def push_and_match(
        self,
        arm_l: np.ndarray,
        hand_l: np.ndarray,
        arm_r: np.ndarray,
        hand_r: np.ndarray,
        palm_ori: str = "PALM UP",
        map_id: str = "ball_sorting",
        mount_mode: str = "fixed_bench",
    ) -> dict[str, Any]:
        if not self._entries:
            return {"triggered": False, "confidence": 0.0, "vault_id": "", "skill_name": ""}

        self._buf_al.append(np.asarray(arm_l, dtype=np.float32).reshape(6))
        self._buf_hl.append(np.asarray(hand_l, dtype=np.float32).reshape(20))
        self._buf_ar.append(np.asarray(arm_r, dtype=np.float32).reshape(6))
        self._buf_hr.append(np.asarray(hand_r, dtype=np.float32).reshape(20))
        self._buf_ori.append(str(palm_ori))

        if len(self._buf_al) < self.min_frames:
            return {"triggered": False, "confidence": 0.0, "vault_id": "", "skill_name": ""}

        live_sig = extract_cv_motion_signature(
            np.stack(self._buf_al, axis=0),
            np.stack(self._buf_hl, axis=0),
            np.stack(self._buf_ar, axis=0),
            np.stack(self._buf_hr, axis=0),
            palm_ori_seq=list(self._buf_ori),
        )

        best_entry: dict[str, Any] | None = None
        best_sim = 0.0
        for e in self._entries:
            if e.get("intent_category") != "emote_gesture" and e.get("map_id") != map_id:
                continue
            s_raw = compute_signature_similarity(live_sig, np.asarray(e["raw_signature_16"], dtype=np.float32))
            s_rep = compute_signature_similarity(live_sig, np.asarray(e["repaired_signature_16"], dtype=np.float32))
            sim = max(s_raw, s_rep)
            if sim > best_sim:
                best_sim = sim
                best_entry = e

        if best_entry is not None and best_sim >= self.threshold:
            vid = str(best_entry["vault_id"])
            if vid == self._streak_id:
                self._streak_count += 1
            else:
                self._streak_id = vid
                self._streak_count = 1

            if self._streak_count >= self.hysteresis:
                self._streak_count = 0
                return {
                    "triggered": True,
                    "vault_id": vid,
                    "skill_name": str(best_entry["skill_name"]),
                    "canonical_emote": str(best_entry.get("canonical_emote", "custom")),
                    "intent_category": str(best_entry.get("intent_category", "")),
                    "confidence": round(best_sim, 3),
                }
            return {
                "triggered": False,
                "candidate_id": vid,
                "confidence": round(best_sim, 3),
                "streak": self._streak_count,
                "vault_id": "",
                "skill_name": "",
            }

        self._streak_id = ""
        self._streak_count = 0
        return {"triggered": False, "confidence": round(best_sim, 3), "vault_id": "", "skill_name": ""}
