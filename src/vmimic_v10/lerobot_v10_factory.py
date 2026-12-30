"""
V-Mimic v10.3 — Safe Synthetic Data Factory (LeRobotDataset v2.1 + SI Deploy Bundle)
-------------------------------------------------------------------------------------
Turns a single taught/verified v10.2 Object-Centric Skill (VNPT or Custom Enterprise SKU)
into a clean, physics-verified training dataset & System Integrator (SI) deployment bundle:
  1. Multiplies 1 skill into N domain-randomized MuJoCo episodes (`T0_nominal`,
     `T1_moderate`, `T2_adversarial`) with joint-state, action, and overhead RGB recording.
  2. Applies a strict Physics & Safety Gate: only episodes with `ordinary_success=True`,
     `safety_violations == 0`, and `peak_rolling_10ms_force_n <= force_ceiling` are exported.
  3. Exports Hugging Face `LeRobotDataset v2.1` (`.parquet` + `.mp4` + `meta/*.jsonl` + `.zip`)
     plus `skill_deploy_bundle.json` for SI onboarding, reporting real wall-clock
     `Time-to-Dataset` metrics (`SIMULATION_ONLY`, `hardware_certified=False`).
"""

from __future__ import annotations

import json
import re
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import cv2
import numpy as np
import pandas as pd

from .evaluator import IndependentTaskEvaluator, MuJoCoWarningTracker, TaskObjective
from .object_centric_skill import ObjectCentricSkill
from .recovery_bt import AutonomousStationExecutive
from .safety_monitor import SafetyConfig
from .vnpt_station_env import ITEM_SPECS, Embodiment, SceneConfig, VNPTStationEnv

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_DIR = ROOT_DIR / "outputs" / "v10_1_datasets"

TierMix = Literal["T0_nominal", "T1_moderate", "T2_adversarial"]
_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{4,80}$")


def _write_mp4_frames(frames_rgb: list[np.ndarray], mp4_path: Path, fps: int) -> None:
    """Writes RGB uint8 frames to MP4 using imageio (H.264) with OpenCV mp4v fallback."""
    if not frames_rgb:
        return
    try:
        import imageio.v2 as imageio

        imageio.mimsave(str(mp4_path), frames_rgb, fps=fps)
        if mp4_path.exists() and mp4_path.stat().st_size > 0:
            return
    except Exception:
        pass

    h, w = frames_rgb[0].shape[:2]
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(mp4_path), fourcc, float(fps), (w, h))
    try:
        for rgb in frames_rgb:
            writer.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    finally:
        writer.release()


def _tier_scene_config(
    *,
    tier_mix: TierMix,
    seed: int,
    embodiment: Embodiment,
    obj_id: str,
    line_profile_id: str,
    custom_item_specs: dict[str, dict[str, Any]] | None,
    headless: bool,
) -> tuple[SceneConfig, float]:
    if tier_mix == "T0_nominal":
        cfg = SceneConfig(
            seed=seed,
            embodiment=embodiment,
            target_object=obj_id,
            include_distractor=False,
            randomize=True,
            pos_jitter_x=0.020,
            pos_jitter_y=0.020,
            tray_jitter_xy=0.0,
            yaw_range_rad=0.20,
            dim_scale_range=(1.0, 1.0),
            mass_scale_range=(1.0, 1.0),
            friction_scale_range=(1.0, 1.0),
            headless=headless,
            line_profile_id=line_profile_id,
            custom_item_specs=custom_item_specs,
        )
        return cfg, 1.0

    if tier_mix == "T1_moderate":
        scales = (0.78, 0.88, 0.96, 1.05, 1.15, 1.20)
        lscale = scales[seed % len(scales)]
        cfg = SceneConfig(
            seed=seed,
            embodiment=embodiment,
            target_object=obj_id,
            include_distractor=True,
            randomize=True,
            pos_jitter_x=0.042,
            pos_jitter_y=0.050,
            tray_jitter_xy=0.020,
            yaw_range_rad=0.50,
            dim_scale_range=(0.94, 1.08),
            mass_scale_range=(0.88, 1.12),
            friction_scale_range=(0.88, 1.12),
            headless=headless,
            line_profile_id=line_profile_id,
            custom_item_specs=custom_item_specs,
        )
        return cfg, lscale

    # T2_adversarial
    scales = (0.62, 0.72, 1.22, 1.30)
    lscale = scales[seed % len(scales)]
    cfg = SceneConfig(
        seed=seed,
        embodiment=embodiment,
        target_object=obj_id,
        include_distractor=True,
        randomize=True,
        pos_jitter_x=0.045,
        pos_jitter_y=0.055,
        tray_jitter_xy=0.020,
        yaw_range_rad=0.55,
        dim_scale_range=(0.92, 1.10),
        mass_scale_range=(0.76, 1.24),
        friction_scale_range=(0.76, 1.24),
        headless=headless,
        line_profile_id=line_profile_id,
        custom_item_specs=custom_item_specs,
    )
    return cfg, lscale


def _array_stats(arr: np.ndarray) -> dict[str, list[float]]:
    return {
        "min": np.min(arr, axis=0).astype(float).round(5).tolist(),
        "max": np.max(arr, axis=0).astype(float).round(5).tolist(),
        "mean": np.mean(arr, axis=0).astype(float).round(5).tolist(),
        "std": np.std(arr, axis=0).astype(float).round(5).tolist(),
    }


def generate_v10_lerobot_dataset(
    skill: ObjectCentricSkill,
    *,
    target_tray_id: str = "tray_red",
    embodiment: Embodiment = "vnpt_arm_7dof",
    n_episodes: int = 10,
    tier_mix: TierMix = "T1_moderate",
    line_profile_id: str = "vnpt_equipment",
    custom_item_specs: dict[str, dict[str, Any]] | None = None,
    instruction_vi: str = "",
    vault_bundle_digest: str = "",
    include_video: bool = True,
    record_stride: int = 2,
    fps: int = 15,
    seed_base: int = 7200,
    out_root: str | Path | None = None,
) -> dict[str, Any]:
    """
    Runs N randomized MuJoCo episodes, filters strictly through the Safety & Physics Gate,
    and exports a Hugging Face `LeRobotDataset v2.1` `.zip` + SI `skill_deploy_bundle.json`.
    """
    n_ep = max(1, min(int(n_episodes), 50))
    stride = max(1, int(record_stride))
    root = Path(out_root) if out_root is not None else DEFAULT_DATASET_DIR
    root.mkdir(parents=True, exist_ok=True)

    obj_id = skill.primary_object_id
    sku_spec = (custom_item_specs or {}).get(obj_id) or ITEM_SPECS.get(obj_id, {})
    is_fragile = bool(sku_spec.get("fragile", False))
    force_ceiling = float(sku_spec.get("force_limit_n", 30.0))
    if is_fragile:
        force_ceiling = min(force_ceiling, 22.0)

    slug_obj = re.sub(r"[^a-z0-9_]+", "_", obj_id.lower()).strip("_")[:24] or "sku"
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dataset_id = f"ds_{slug_obj}_{tier_mix.split('_')[0].lower()}_{ts_tag}"
    ds_dir = root / dataset_id
    data_dir = ds_dir / "data" / "chunk-000"
    video_dir = ds_dir / "videos" / "chunk-000" / "observation.images.overhead"
    meta_dir = ds_dir / "meta"
    for d in (data_dir, meta_dir):
        d.mkdir(parents=True, exist_ok=True)
    if include_video:
        video_dir.mkdir(parents=True, exist_ok=True)

    task_text = (instruction_vi or "").strip() or (
        f"Pick {sku_spec.get('label_vi', obj_id)} and place safely into {target_tray_id} (force <= {force_ceiling:.0f} N)"
    )

    t0 = time.perf_counter()
    evaluator = IndependentTaskEvaluator()
    episodes_meta: list[dict[str, Any]] = []
    episodes_stats: list[dict[str, Any]] = []
    rejected_details: list[dict[str, Any]] = []
    passed_peaks_n: list[float] = []
    total_frames = 0
    state_dim = 0
    action_dim = 0
    img_shape = [240, 320, 3]
    ep_out_idx = 0

    for i in range(n_ep):
        seed = int(seed_base + i)
        cfg, lscale = _tier_scene_config(
            tier_mix=tier_mix,
            seed=seed,
            embodiment=embodiment,
            obj_id=obj_id,
            line_profile_id=line_profile_id,
            custom_item_specs=custom_item_specs,
            headless=(not include_video),
        )
        env = VNPTStationEnv(cfg)
        states_buf: list[np.ndarray] = []
        actions_buf: list[np.ndarray] = []
        frames_buf: list[np.ndarray] = []

        def _on_step(step_i: int, _stage: str, _meta: dict[str, Any]) -> None:
            if step_i % stride != 0:
                return
            q_arm = np.array([float(env.data.qpos[a]) for a in env.arm_qadr], dtype=np.float32)
            eef = env.get_eef_pos().astype(np.float32)
            yaw = float(env.get_eef_yaw())
            gw = float(env.get_gripper_width())
            state_vec = np.concatenate([q_arm, np.array([gw, eef[0], eef[1], eef[2], yaw], dtype=np.float32)])
            act_vec = np.concatenate([env.q_target.astype(np.float32), np.array([float(env.grip_cmd_norm)], dtype=np.float32)])
            states_buf.append(state_vec)
            actions_buf.append(act_vec)
            if include_video:
                rgb, _ = env.render_rgb_depth("overhead_cam")
                if abs(lscale - 1.0) > 1e-6:
                    rgb = np.clip(rgb.astype(np.float32) * lscale, 0.0, 255.0).astype(np.uint8)
                frames_buf.append(rgb)

        try:
            objective = TaskObjective(
                objective_id=f"{dataset_id}_ep{i:02d}",
                intended_object_id=obj_id,
                intended_tray_id=target_tray_id,
                intended_rule="ALWAYS_COLOR_RED" if target_tray_id == "tray_red" else "ALWAYS_COLOR_BLUE",
                scenario_name=f"lerobot_factory_{tier_mix}",
                seed=seed,
                embodiment=embodiment,
                observation_mode="PRIVILEGED_SIM",
            )
            with MuJoCoWarningTracker() as wt:
                trace = AutonomousStationExecutive(env).execute_skill(
                    skill,
                    strategy="object_centric",
                    observation_mode="PRIVILEGED_SIM",
                    target_tray_override=target_tray_id,
                    enable_recovery=True,
                    record_to_memory=False,
                    on_step_callback=_on_step,
                    intended_objective=objective.to_dict(),
                )
                tr_d = trace.to_dict()
                ev = evaluator.evaluate_trial(env, objective, tr_d, qacc_warnings=wt.warnings, settle_steps=16)
            ev_d = ev.to_dict()
        finally:
            env.close()

        peak_roll = float(tr_d.get("peak_rolling_10ms_force_n", tr_d.get("peak_force_n", 0.0)))
        gate_ok = (
            bool(ev_d.get("ordinary_success", False))
            and int(tr_d.get("safety_violations", 0)) == 0
            and not bool(ev_d.get("invalid_physics_trial", False))
            and peak_roll <= force_ceiling + 0.5
            and len(states_buf) >= 4
        )
        if not gate_ok:
            rejected_details.append({
                "seed": seed,
                "final_mode": tr_d.get("final_mode"),
                "ordinary_success": bool(ev_d.get("ordinary_success", False)),
                "safety_violations": int(tr_d.get("safety_violations", 0)),
                "peak_rolling_10ms_force_n": round(peak_roll, 2),
                "force_ceiling_n": round(force_ceiling, 2),
            })
            continue

        states_arr = np.stack(states_buf, axis=0).astype(np.float32)
        actions_arr = np.stack(actions_buf, axis=0).astype(np.float32)
        n_steps = int(len(actions_arr))
        state_dim = int(states_arr.shape[1])
        action_dim = int(actions_arr.shape[1])

        df = pd.DataFrame({
            "observation.state": [row.tolist() for row in states_arr],
            "action": [row.tolist() for row in actions_arr],
            "episode_index": [ep_out_idx] * n_steps,
            "frame_index": list(range(n_steps)),
            "timestamp": [round(k / float(fps), 4) for k in range(n_steps)],
            "next.done": [False] * (n_steps - 1) + [True],
            "index": list(range(total_frames, total_frames + n_steps)),
            "task_index": [0] * n_steps,
        })
        df.to_parquet(data_dir / f"episode_{ep_out_idx:06d}.parquet", index=False)

        if include_video and frames_buf:
            img_shape = list(frames_buf[0].shape)
            _write_mp4_frames(frames_buf, video_dir / f"episode_{ep_out_idx:06d}.mp4", fps=fps)

        episodes_meta.append({
            "episode_index": ep_out_idx,
            "tasks": [task_text],
            "length": n_steps,
            "seed": seed,
            "tier_mix": tier_mix,
            "lighting_scale": round(lscale, 3),
            "peak_rolling_10ms_force_n": round(peak_roll, 2),
            "physics_gate_verified": True,
        })
        episodes_stats.append({
            "episode_index": ep_out_idx,
            "stats": {
                "observation.state": _array_stats(states_arr),
                "action": _array_stats(actions_arr),
            },
        })
        passed_peaks_n.append(peak_roll)
        total_frames += n_steps
        ep_out_idx += 1

    elapsed_sec = max(0.001, time.perf_counter() - t0)
    passed_count = len(episodes_meta)
    rejected_count = len(rejected_details)
    if passed_count == 0:
        raise RuntimeError(
            f"Không có episode nào đạt cổng an toàn ({n_ep} lượt thử, lực trần {force_ceiling:.1f} N). "
            "Kiểm tra lại kích thước SKU hoặc độ mở ngàm."
        )

    # Write LeRobot v2.1 metadata files
    features: dict[str, Any] = {
        "observation.state": {"dtype": "float32", "shape": [state_dim], "names": None},
        "action": {"dtype": "float32", "shape": [action_dim], "names": None},
        "episode_index": {"dtype": "int64", "shape": [1]},
        "frame_index": {"dtype": "int64", "shape": [1]},
        "timestamp": {"dtype": "float32", "shape": [1]},
        "next.done": {"dtype": "bool", "shape": [1]},
        "index": {"dtype": "int64", "shape": [1]},
        "task_index": {"dtype": "int64", "shape": [1]},
    }
    if include_video:
        features["observation.images.overhead"] = {
            "dtype": "video",
            "shape": img_shape,
            "names": ["height", "width", "channel"],
            "info": {"video.fps": fps, "video.codec": "mp4v"},
        }

    info_json = {
        "codebase_version": "v2.1",
        "robot_type": embodiment,
        "total_episodes": passed_count,
        "total_frames": total_frames,
        "total_tasks": 1,
        "total_videos": passed_count if include_video else 0,
        "total_chunks": 1,
        "chunks_size": 1000,
        "fps": fps,
        "splits": {"train": f"0:{passed_count}"},
        "data_path": "data/chunk-{episode_chunk:03d}/episode_{episode_index:06d}.parquet",
        "video_path": "videos/chunk-{episode_chunk:03d}/{video_key}/episode_{episode_index:06d}.mp4",
        "features": features,
        "vmimic_provenance": {
            "scope": "SIMULATION_ONLY",
            "hardware_certified": False,
            "line_profile_id": line_profile_id,
            "sku_id": obj_id,
            "target_tray_id": target_tray_id,
            "tier_mix": tier_mix,
            "attempted_episodes": n_ep,
            "passed_episodes": passed_count,
            "rejected_episodes": rejected_count,
            "force_ceiling_n": round(force_ceiling, 2),
            "vault_bundle_digest": vault_bundle_digest,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
        },
    }
    (meta_dir / "info.json").write_text(json.dumps(info_json, ensure_ascii=False, indent=2), encoding="utf-8")
    (meta_dir / "tasks.jsonl").write_text(
        json.dumps({"task_index": 0, "task": task_text}, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (meta_dir / "episodes.jsonl").write_text(
        "\n".join(json.dumps(m, ensure_ascii=False) for m in episodes_meta) + "\n", encoding="utf-8"
    )
    (meta_dir / "episodes_stats.jsonl").write_text(
        "\n".join(json.dumps(s, ensure_ascii=False) for s in episodes_stats) + "\n", encoding="utf-8"
    )

    # Pack standard LeRobot v2.1 ZIP archive
    zip_path = root / f"{dataset_id}_lerobot_v21.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(ds_dir.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=p.relative_to(ds_dir).as_posix())

    # Export SI Deploy Bundle JSON
    s_cfg = SafetyConfig()
    deploy_bundle = {
        "schema": "vmimic_si_deploy_bundle_v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "SIMULATION_VERIFIED_NOT_HARDWARE_CERTIFIED",
        "hardware_certified": False,
        "disclaimer_vi": (
            "Gói triển khai xuất từ mô phỏng V-Mimic v10.3. Đơn vị tích hợp (SI) cần kiểm tra lại "
            "phạm vi làm việc, cảm biến lực phần cứng và đánh giá rủi ro tế bào robot thực tế trước khi vận hành."
        ),
        "line_profile_id": line_profile_id,
        "embodiment": embodiment,
        "target_sku_id": obj_id,
        "target_tray_id": target_tray_id,
        "instruction_vi": task_text,
        "sku_spec": {
            "sku_id": obj_id,
            "label_vi": sku_spec.get("label_vi", obj_id),
            "shape": sku_spec.get("shape", "box"),
            "half_size_m": list(sku_spec.get("half_size", (0.028, 0.022, 0.014))),
            "mass_kg": float(sku_spec.get("mass", 0.08)),
            "fragile": is_fragile,
            "force_limit_n": round(force_ceiling, 2),
        },
        "safety_envelope": {
            "soft_force_limit_n": float(s_cfg.soft_force_limit_n),
            "fragile_rolling_10ms_limit_n": float(s_cfg.fragile_force_limit_n),
            "hard_force_limit_n": float(s_cfg.hard_force_limit_n),
            "human_zone_radius_m": float(s_cfg.human_zone_radius_m),
            "max_step_delta_m": float(s_cfg.max_step_delta_m),
            "estop_policy": "LATCHED_ZERO_POST_ESTOP_COMMANDS",
            "privacy_legislation": "Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP",
        },
        "vault_bundle_digest": vault_bundle_digest,
        "object_centric_skill": skill.to_dict(),
        "dataset_summary": {
            "dataset_id": dataset_id,
            "format": "HuggingFace LeRobotDataset v2.1",
            "tier_mix": tier_mix,
            "attempted_episodes": n_ep,
            "passed_episodes": passed_count,
            "rejected_episodes": rejected_count,
            "clean_pass_rate_pct": round(100.0 * passed_count / n_ep, 1),
            "total_frames": total_frames,
            "state_dim": state_dim,
            "action_dim": action_dim,
            "peak_rolling_10ms_max_n": round(max(passed_peaks_n), 2) if passed_peaks_n else None,
        },
    }
    bundle_path = root / f"{dataset_id}_deploy_bundle.json"
    bundle_path.write_text(json.dumps(deploy_bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "dataset_id": dataset_id,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "SIMULATION_ONLY",
        "hardware_certified": False,
        "line_profile_id": line_profile_id,
        "sku_id": obj_id,
        "sku_label_vi": str(sku_spec.get("label_vi", obj_id)),
        "target_tray_id": target_tray_id,
        "embodiment": embodiment,
        "tier_mix": tier_mix,
        "include_video": bool(include_video),
        "attempted_episodes": n_ep,
        "passed_episodes": passed_count,
        "rejected_episodes": rejected_count,
        "clean_pass_rate_pct": round(100.0 * passed_count / n_ep, 1),
        "total_frames": total_frames,
        "state_dim": state_dim,
        "action_dim": action_dim,
        "peak_rolling_10ms_max_n": round(max(passed_peaks_n), 2) if passed_peaks_n else None,
        "time_to_dataset_sec": round(elapsed_sec, 2),
        "throughput_eps_per_min": round(60.0 * passed_count / elapsed_sec, 1),
        "zip_size_kb": round(zip_path.stat().st_size / 1024.0, 1),
        "download_zip_url": f"/api/v10/dataset/download/{dataset_id}/lerobot_zip",
        "download_bundle_url": f"/api/v10/dataset/download/{dataset_id}/deploy_bundle",
        "rejected_samples": rejected_details[:5],
        "comparison_note_vi": (
            f"Thời gian tường thực đo trên máy hiện tại: {elapsed_sec:.1f}s cho {passed_count}/{n_ep} episode sạch "
            f"({60.0 * passed_count / elapsed_sec:.1f} ep/phút, chuẩn LeRobot v2.1). "
            "Lưu ý: mốc so sánh teleop/SI truyền thống (hàng giờ–vài ngày) là số liệu tham khảo từ tài liệu ngành, "
            "chưa đo đối chứng trực tiếp trên dây chuyền vật lý."
        ),
    }
    (root / f"{dataset_id}_manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def list_generated_datasets(out_root: str | Path | None = None) -> list[dict[str, Any]]:
    root = Path(out_root) if out_root is not None else DEFAULT_DATASET_DIR
    if not root.exists():
        return []
    rows: list[dict[str, Any]] = []
    for p in sorted(root.glob("*_manifest.json"), reverse=True):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict) and d.get("dataset_id"):
                rows.append(d)
        except (OSError, json.JSONDecodeError):
            continue
    return rows[:25]


def resolve_dataset_file(
    dataset_id: str,
    kind: str,
    out_root: str | Path | None = None,
) -> Path | None:
    if not _SAFE_ID_RE.fullmatch(dataset_id or ""):
        return None
    suffix_map = {
        "lerobot_zip": "_lerobot_v21.zip",
        "deploy_bundle": "_deploy_bundle.json",
    }
    suf = suffix_map.get(kind)
    if suf is None:
        return None
    root = (Path(out_root) if out_root is not None else DEFAULT_DATASET_DIR).resolve()
    target = (root / f"{dataset_id}{suf}").resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    return target
