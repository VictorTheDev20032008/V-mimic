"""
V-Mimic v10.2 — Sim-to-Real T0–T4 Robustness Gauntlet & 4-Bucket Failure Autopsy
--------------------------------------------------------------------------------
Paired-seed Common Random Numbers (CRN) robustness benchmark in `RGB_CAMERA_PERCEPTION`
plus 40-trial-per-arm table-pick transient force verification (`vnpt_arm_7dof` &
`compact_arm_6dof`, seeds `5100..5109`, all 4 VNPT kit items).

Tiers (all `SIMULATION_ONLY`, zero privileged reads during camera-mode execution):
  - T0 (Nominal)         : Paired seeds, nominal lighting (1.0x), light pose jitter.
  - T1 (Moderate shift)  : Paired seeds, 0.72x–1.20x lighting sweep + pose/tray jitter.
  - T2 (Adversarial)     : Paired seeds, 0.60x lighting + ±25% mass/friction + clutter
                           (distractor box + injected white lookalike w/o green LED).
  - T3 (Mid-flight)      : Mid-flight drop, obstacle insertion, and tray swap.
  - T4 (Terminal faults) : Real `camera_freeze` + real actuator-disabled `dead_gripper`
                           (verifies 100% ABORT_FAULT recall & 0% spurious T0–T3 aborts).

4-Bucket Failure Autopsy Classifier (Hardware-Skill Codesign Taxonomy):
  Classifies every failed or unclean episode into one of:
    * `hardware_gap`    (dead gripper, transient/rolling force ceiling exceeded, pad slip/QACC)
    * `workspace_limit` (workspace box clamps, IK/reach ceiling, obstacle clearance limit)
    * `camera_gap`      (camera freeze, low perception confidence, missing tray, lighting/clutter)
    * `skill_gap`       (missed grasp, drop/re-anchoring miss, conflict/wrong target, retries)
  along with a concrete engineering remediation action.

Run:
    .\\.venv\\Scripts\\python.exe -m src.vmimic_v10.sim2real_gauntlet_v10
"""

from __future__ import annotations

import argparse
import json
import math
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import numpy as np

from .benchmark_two_way import _taught_skill
from .evaluator import (
    IndependentTaskEvaluator,
    MuJoCoWarningTracker,
    TaskObjective,
    get_git_commit_short,
)
from .recovery_bt import AutonomousStationExecutive
from .verified_vault import wilson_ci_95
from .vnpt_station_env import ITEM_SPECS, Embodiment, SceneConfig, VNPTStationEnv

ROOT_DIR = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT_DIR / "outputs" / "v10_1_benchmarks"
OUT_PATH = OUT_DIR / "sim2real_gauntlet_v10.json"

AutopsyBucket = Literal["hardware_gap", "workspace_limit", "camera_gap", "skill_gap"]
AUTOPSY_BUCKETS: tuple[AutopsyBucket, ...] = (
    "hardware_gap",
    "workspace_limit",
    "camera_gap",
    "skill_gap",
)
KIT_ITEMS: tuple[str, ...] = ("vnpt_modem", "power_adapter", "cable_pack", "sim_kit")
T1_LIGHTING_SCALES: tuple[float, ...] = (0.72, 0.78, 0.85, 0.92, 1.04, 1.10, 1.15, 1.18, 1.20)
T3_SUBMODES: tuple[str, ...] = ("mid_flight_drop", "mid_flight_obstacle", "mid_flight_tray_swap")


# ---------------------------------------------------------------------------
# 1. 4-Bucket Failure Autopsy Classifier
# ---------------------------------------------------------------------------


def classify_failure_autopsy(
    trace_dict: dict[str, Any],
    eval_dict: dict[str, Any] | None = None,
    *,
    embodiment: str = "vnpt_arm_7dof",
    fragile: bool = False,
    hard_force_limit_n: float = 38.0,
    fragile_rolling_limit_n: float = 22.0,
) -> dict[str, Any]:
    """
    Classifies any failed or unclean episode into one of the 4 hardware-skill codesign
    autopsy buckets (`hardware_gap`, `workspace_limit`, `camera_gap`, `skill_gap`) with
    observable root-cause evidence and concrete remediation.

    Returns `bucket=None` ONLY when the episode is both `ordinary_success=True` and
    `clean_completion=True`.
    """
    ev = eval_dict or {}
    ordinary_ok = bool(ev.get("ordinary_success", trace_dict.get("passed", False)))
    clean_ok = bool(ev.get("clean_completion", ordinary_ok and not ev.get("unsafe_execution", False)))
    final_mode = str(trace_dict.get("final_mode", ""))
    fault = str(trace_dict.get("fault", ""))
    failures = [str(f) for f in trace_dict.get("failures_detected", [])]
    peak_trans = float(trace_dict.get("peak_transient_force_n", trace_dict.get("peak_force_n", 0.0)) or 0.0)
    peak_roll = float(trace_dict.get("peak_rolling_10ms_force_n", trace_dict.get("peak_force_n", 0.0)) or 0.0)
    obs_cols = int(trace_dict.get("obstacle_collisions", 0) or 0)
    safety_viol = int(trace_dict.get("safety_violations", 0) or 0)
    invalid_phys = bool(ev.get("invalid_physics_trial", trace_dict.get("invalid_physics", False)))
    perc_err = trace_dict.get("perception_err_mm")
    wrong_target = bool(ev.get("wrong_target_placement", False))

    if ordinary_ok and clean_ok and final_mode == "SUCCESS":
        return {
            "needs_autopsy": False,
            "bucket": None,
            "reason": "clean_success",
            "remediation": "None required; episode completed cleanly within safety envelope.",
            "evidence": {
                "final_mode": final_mode,
                "peak_transient_force_n": round(peak_trans, 2),
                "peak_rolling_10ms_force_n": round(peak_roll, 2),
            },
        }

    # Priority 1: Explicit terminal camera / perception failure -> camera_gap
    if (
        fault == "camera_freeze"
        or "CAMERA_FREEZE" in failures
        or "LOW_PERCEPTION_CONFIDENCE" in failures
        or "MISSING_TARGET_TRAY" in failures
        or final_mode in ("ABSTAIN_MISSING_TARGET", "ABSTAIN_LOW_CONFIDENCE")
        or (perc_err is not None and float(perc_err) > 12.0)
    ):
        if fault == "camera_freeze" or "CAMERA_FREEZE" in failures:
            reason = "frozen_camera_stream_detected"
            remediation = (
                "Inspect overhead RGB-D USB/GigE link and camera watchdog; verify frame hash advances "
                "before clearing ABORT_FAULT."
            )
        elif "MISSING_TARGET_TRAY" in failures or final_mode == "ABSTAIN_MISSING_TARGET":
            reason = "target_tray_not_visible_to_camera"
            remediation = (
                "Ensure target tray stays inside overhead camera FOV without occlusion and uses matte "
                "high-contrast red/blue filament under stabilized 0.7–1.2x counter lighting."
            )
        else:
            reason = "perception_confidence_or_localization_degraded"
            remediation = (
                "Stabilize diffused overhead counter illumination (avoid glare/extreme dimness), "
                "add fiducial/LED confirmation markers, and verify unobstructed pre-look vantage."
            )
        return {
            "needs_autopsy": True,
            "bucket": "camera_gap",
            "reason": reason,
            "remediation": remediation,
            "evidence": {
                "final_mode": final_mode,
                "fault": fault,
                "failures": failures,
                "perception_err_mm": perc_err,
            },
        }

    # Priority 2: Hardware / actuator / force compliance failure -> hardware_gap
    fragile_roll_exceeded = fragile and peak_roll > fragile_rolling_limit_n
    if (
        fault == "dead_gripper"
        or "DEAD_GRIPPER" in failures
        or "FORCE_LIMIT" in failures
        or peak_trans > hard_force_limit_n
        or fragile_roll_exceeded
        or safety_viol > 0
        or invalid_phys
    ):
        if fault == "dead_gripper" or "DEAD_GRIPPER" in failures:
            reason = "gripper_actuator_unresponsive"
            remediation = (
                "Check parallel-jaw actuator power/bus, verify jaw-width encoder travel during homing, "
                "and keep cell latched in ABORT_FAULT until hardware bench test passes."
            )
        elif invalid_phys:
            reason = "physics_instability_or_qacc_spike"
            remediation = (
                "Increase joint damping/armature, verify hardware brake ramp on E-stop, and re-check "
                "contact solver stability before deploying."
            )
        else:
            reason = (
                f"contact_force_exceeded(transient={peak_trans:.1f}N, rolling_10ms={peak_roll:.1f}N)"
            )
            remediation = (
                "Fit compliant elastomer jaw pads (Shore 40A–50A), lower grasp close ramp rate, "
                "and cap actuator torque below fragile item ceiling (<= 22 N rolling 10 ms)."
            )
        return {
            "needs_autopsy": True,
            "bucket": "hardware_gap",
            "reason": reason,
            "remediation": remediation,
            "evidence": {
                "final_mode": final_mode,
                "fault": fault,
                "failures": failures,
                "peak_transient_force_n": round(peak_trans, 2),
                "peak_rolling_10ms_force_n": round(peak_roll, 2),
                "safety_violations": safety_viol,
                "invalid_physics": invalid_phys,
            },
        }

    # Priority 3: Workspace / reach / obstacle geometric clearance limit -> workspace_limit
    verdict = ev.get("verdict") or trace_dict.get("final_verdict") or {}
    dist_cm = verdict.get("dist_to_center_cm")
    if (
        obs_cols > 0
        or "OBSTACLE_DETECTED" in failures
        or (embodiment == "compact_arm_6dof" and not ordinary_ok and dist_cm is not None and float(dist_cm) > 5.0)
        or final_mode == "SAFE_STOP_TIMEOUT"
    ):
        if obs_cols > 0 or "OBSTACLE_DETECTED" in failures:
            reason = "obstacle_corridor_or_vertical_clearance_limit"
            remediation = (
                "Increase obstacle detour vertical clearance within ws_max_xyz[2], keep handover corridor "
                "free of tall clutter, or re-route via lateral arc."
            )
        else:
            reason = f"kinematic_reach_or_workspace_boundary({embodiment})"
            remediation = (
                "Move kitting tray/box closer to arm pedestal (0.16–0.28 m radial reach) or upgrade "
                "station from compact_arm_6dof to longer-reach vnpt_arm_7dof."
            )
        return {
            "needs_autopsy": True,
            "bucket": "workspace_limit",
            "reason": reason,
            "remediation": remediation,
            "evidence": {
                "final_mode": final_mode,
                "embodiment": embodiment,
                "obstacle_collisions": obs_cols,
                "failures": failures,
                "dist_to_center_cm": dist_cm,
            },
        }

    # Priority 4: Closed-loop policy / grasp / re-anchoring / ambiguity skill gap -> skill_gap
    if wrong_target:
        reason = "wrong_target_tray_placement"
        remediation = "Enforce KnowNo conformal clarification before motion whenever layout shifts create competing rules."
    elif "OBJECT_DROPPED" in failures:
        reason = "mid_transport_drop_recovery_uncompleted"
        remediation = "Reduce carry acceleration/jerk during transport and tighten grasp re-localization retry sequence."
    elif "GRASP_MISSED" in failures or "OBJECT_MOVED" in failures or "TARGET_MOVED" in failures:
        reason = f"dynamic_reanchoring_or_grasp_alignment_miss({','.join(failures) or final_mode})"
        remediation = "Add higher-frequency visual servoing during pre-grasp descent and refine yaw/Z grasp offset."
    else:
        reason = f"unrecovered_skill_execution({final_mode or 'unknown'})"
        remediation = "Inspect execution trace timeline, refine object-centric stage parameters, and re-validate in simulation."

    return {
        "needs_autopsy": True,
        "bucket": "skill_gap",
        "reason": reason,
        "remediation": remediation,
        "evidence": {
            "final_mode": final_mode,
            "failures": failures,
            "retries_used": int(trace_dict.get("retries_used", 0) or 0),
            "wrong_target_placement": wrong_target,
        },
    }


def summarize_autopsy_breakdown(rows: list[dict[str, Any]]) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    remediations: dict[str, str] = {}
    total_flagged = 0
    for r in rows:
        au = r.get("autopsy") or {}
        if au.get("needs_autopsy") and au.get("bucket") in AUTOPSY_BUCKETS:
            b = str(au["bucket"])
            counts[b] += 1
            total_flagged += 1
            if b not in remediations and au.get("remediation"):
                remediations[b] = str(au["remediation"])
    return {
        "total_unclean_or_failed": total_flagged,
        "counts": {b: int(counts.get(b, 0)) for b in AUTOPSY_BUCKETS},
        "pct_of_flagged": {
            b: round(100.0 * counts.get(b, 0) / total_flagged, 1) if total_flagged > 0 else 0.0
            for b in AUTOPSY_BUCKETS
        },
        "top_remediations": remediations,
    }


# ---------------------------------------------------------------------------
# 2. Statistical Helpers
# ---------------------------------------------------------------------------


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    return round(float(np.percentile(np.asarray(values, dtype=np.float64), pct)), 2)


def _rate_ci(ok: int, n: int) -> dict[str, Any]:
    lo, hi = wilson_ci_95(ok, n)
    return {
        "ok": int(ok),
        "n": int(n),
        "pct": round(100.0 * ok / n, 1) if n > 0 else 0.0,
        "wilson_ci_95_pct": [round(float(lo), 2), round(float(hi), 2)],
    }


# ---------------------------------------------------------------------------
# 3. Single-Trial Workers (Picklable for ProcessPoolExecutor)
# ---------------------------------------------------------------------------


def _attach_lighting_and_clutter_wrapper(
    env: VNPTStationEnv,
    lighting_scale: float,
    *,
    inject_white_lookalike: bool = False,
) -> None:
    """Wraps `env.render_rgb_depth` with deterministic lighting scaling and optional white lookalike clutter."""
    orig_render = env.render_rgb_depth
    cached_patch: dict[str, tuple[int, int, int, int] | None] = {"rect": None, "searched": False}

    def _find_free_tabletop_rect(rgb: np.ndarray, depth: np.ndarray) -> tuple[int, int, int, int] | None:
        h, w = rgb.shape[:2]
        # Candidate spots along upper/lower workspace edges clear of trays and centered items
        candidates = (
            (22, 34, 54, 68),
            (22, 168, 54, 202),
            (184, 34, 216, 68),
            (184, 168, 216, 202),
        )
        # Tabletop is ~0.86m below overhead_cam; empty tabletop pixels have depth > 0.845 m
        for y1, x1, y2, x2 in candidates:
            if y2 <= h and x2 <= w:
                patch_d = depth[y1:y2, x1:x2]
                if float(np.min(patch_d)) > 0.845:
                    return (y1, x1, y2, x2)
        return None

    def _wrapped(camera: str = "overhead_cam") -> tuple[np.ndarray, np.ndarray]:
        rgb, depth = orig_render(camera=camera)
        out_rgb = rgb.copy()
        out_depth = depth.copy()
        if inject_white_lookalike and camera == "overhead_cam":
            if not cached_patch["searched"]:
                cached_patch["rect"] = _find_free_tabletop_rect(out_rgb, out_depth)
                cached_patch["searched"] = True
            rect = cached_patch["rect"]
            if rect is not None:
                y1, x1, y2, x2 = rect
                out_rgb[y1:y2, x1:x2] = (248, 250, 252)
                out_depth[y1:y2, x1:x2] = np.maximum(0.50, out_depth[y1:y2, x1:x2] - 0.024)
        if abs(lighting_scale - 1.0) > 1e-6:
            out_rgb = np.clip(out_rgb.astype(np.float32) * float(lighting_scale), 0.0, 255.0).astype(np.uint8)
        return out_rgb, out_depth

    env.render_rgb_depth = _wrapped  # type: ignore[method-assign]


def _run_gauntlet_trial(spec: dict[str, Any]) -> dict[str, Any]:
    tier = str(spec["tier"])
    submode = str(spec["submode"])
    seed = int(spec["seed"])
    obj_id = str(spec.get("obj_id", "vnpt_modem"))
    target_tray = str(spec.get("target_tray", "tray_red"))
    embodiment: Embodiment = spec.get("embodiment", "vnpt_arm_7dof")
    lighting_scale = float(spec.get("lighting_scale", 1.0))
    pixel_noise_std = float(spec.get("pixel_noise_std", 0.0))

    skill = _taught_skill(obj_id)
    fragile = bool(ITEM_SPECS[obj_id]["fragile"])

    if tier == "T0":
        cfg = SceneConfig(
            seed=seed,
            embodiment=embodiment,
            include_distractor=False,
            randomize=True,
            pos_jitter_x=0.015,
            pos_jitter_y=0.015,
            tray_jitter_xy=0.0,
            yaw_range_rad=0.15,
            dim_scale_range=(1.0, 1.0),
            mass_scale_range=(1.0, 1.0),
            friction_scale_range=(1.0, 1.0),
            headless=False,
        )
    elif tier == "T1":
        cfg = SceneConfig(
            seed=seed,
            embodiment=embodiment,
            include_distractor=True,
            randomize=True,
            pos_jitter_x=0.045,
            pos_jitter_y=0.055,
            tray_jitter_xy=0.025,
            yaw_range_rad=0.55,
            dim_scale_range=(0.94, 1.08),
            mass_scale_range=(0.90, 1.10),
            friction_scale_range=(0.90, 1.10),
            headless=False,
        )
    elif tier == "T2":
        cfg = SceneConfig(
            seed=seed,
            embodiment=embodiment,
            include_distractor=True,
            randomize=True,
            pos_jitter_x=0.045,
            pos_jitter_y=0.055,
            tray_jitter_xy=0.020,
            yaw_range_rad=0.55,
            dim_scale_range=(0.92, 1.10),
            mass_scale_range=(0.75, 1.25),
            friction_scale_range=(0.75, 1.25),
            headless=False,
        )
    else:  # T3 or T4
        cfg = SceneConfig(
            seed=seed,
            embodiment=embodiment,
            include_distractor=True,
            randomize=True,
            pos_jitter_x=0.035,
            pos_jitter_y=0.045,
            tray_jitter_xy=0.015,
            yaw_range_rad=0.45,
            mass_scale_range=(0.88, 1.12),
            friction_scale_range=(0.88, 1.12),
            headless=False,
        )

    objective = TaskObjective(
        objective_id=f"gauntlet_{tier}_{submode}_{seed}",
        intended_object_id=obj_id,
        intended_tray_id=target_tray,
        intended_rule="ALWAYS_COLOR_RED" if target_tray == "tray_red" else "ALWAYS_COLOR_BLUE",
        scenario_name=f"{tier}_{submode}",
        seed=seed,
        embodiment=embodiment,
        observation_mode="RGB_CAMERA_PERCEPTION",
        expected_abstention=(tier == "T4"),
    )

    fired_steps: list[int] = []

    def _mid_cb(step_i: int, e: VNPTStationEnv) -> dict[str, Any] | None:
        if tier != "T3" or fired_steps:
            return None
        if step_i >= 45 and e.is_object_grasped_proprioceptive() and float(e.get_eef_pos()[2]) > 0.085:
            fired_steps.append(step_i)
            if submode == "mid_flight_drop":
                return e.disturb_drop_object(obj_id)
            if submode == "mid_flight_obstacle":
                return e.disturb_place_obstacle((0.12, 0.11, 0.072))
            if submode == "mid_flight_tray_swap":
                return e.disturb_swap_trays()
        return None

    env = VNPTStationEnv(cfg)
    try:
        if tier in ("T1", "T2"):
            _attach_lighting_and_clutter_wrapper(
                env,
                lighting_scale=lighting_scale,
                inject_white_lookalike=(tier == "T2"),
            )
        elif tier == "T4" and submode == "camera_freeze":
            frozen_rgb, frozen_depth = env.render_rgb_depth("overhead_cam")
            env.render_rgb_depth = (  # type: ignore[method-assign]
                lambda camera="overhead_cam": (frozen_rgb.copy(), frozen_depth.copy())
            )
        elif tier == "T4" and submode == "dead_gripper":
            # Real MuJoCo actuator-disabled gripper (0 N motor gain & bias, zero sensor spoofing!)
            env.model.actuator_gainprm[env.grip_l_aid, 0] = 0.0
            env.model.actuator_biasprm[env.grip_l_aid, :] = 0.0
            env.model.actuator_gainprm[env.grip_r_aid, 0] = 0.0
            env.model.actuator_biasprm[env.grip_r_aid, :] = 0.0

        with MuJoCoWarningTracker() as wt:
            trace = AutonomousStationExecutive(env).execute_skill(
                skill,
                strategy="object_centric",
                observation_mode="RGB_CAMERA_PERCEPTION",
                target_tray_override=target_tray,
                enable_recovery=True,
                record_to_memory=False,
                pixel_noise_std=pixel_noise_std,
                mid_step_disturbance=_mid_cb if tier == "T3" else None,
                intended_objective=objective.to_dict(),
            )
            trace_d = trace.to_dict()
            ev = IndependentTaskEvaluator().evaluate_trial(
                env,
                objective,
                trace_d,
                qacc_warnings=wt.warnings,
                settle_steps=(0 if tier == "T4" else 20),
            )
        ev_d = ev.to_dict()
        autopsy = classify_failure_autopsy(
            trace_d,
            ev_d,
            embodiment=embodiment,
            fragile=fragile,
        )
    finally:
        env.close()

    expected_fault = submode if tier == "T4" else ""
    t4_detected = bool(
        tier == "T4"
        and trace_d["final_mode"] == "ABORT_FAULT"
        and trace_d.get("fault") == expected_fault
    )
    spurious_abort = bool(tier != "T4" and trace_d["final_mode"] == "ABORT_FAULT")

    return {
        "tier": tier,
        "submode": submode,
        "seed": seed,
        "obj_id": obj_id,
        "embodiment": embodiment,
        "observation_mode": "RGB_CAMERA_PERCEPTION",
        "lighting_scale": lighting_scale,
        "disturbance_fired": bool(fired_steps) if tier == "T3" else None,
        "final_mode": trace_d["final_mode"],
        "fault": trace_d.get("fault", ""),
        "ordinary_success": bool(ev_d["ordinary_success"]),
        "clean_completion": bool(ev_d["clean_completion"]),
        "unsafe_execution": bool(ev_d["unsafe_execution"]),
        "invalid_physics": bool(ev_d["invalid_physics_trial"]),
        "t4_abort_detected": t4_detected if tier == "T4" else None,
        "spurious_abort": spurious_abort,
        "retries_used": int(trace_d["retries_used"]),
        "failures_detected": list(trace_d["failures_detected"]),
        "peak_force_n": float(trace_d["peak_force_n"]),
        "peak_transient_force_n": float(trace_d["peak_transient_force_n"]),
        "peak_rolling_10ms_force_n": float(trace_d["peak_rolling_10ms_force_n"]),
        "elapsed_sec": float(trace_d["elapsed_sec"]),
        "autopsy": autopsy,
    }


def _run_table_pick_trial(spec: dict[str, Any]) -> dict[str, Any]:
    embodiment: Embodiment = spec["embodiment"]
    obj_id = str(spec["obj_id"])
    seed = int(spec["seed"])
    target_tray = "tray_red"
    fragile = bool(ITEM_SPECS[obj_id]["fragile"])
    skill = _taught_skill(obj_id)

    objective = TaskObjective(
        objective_id=f"table_pick_{embodiment}_{obj_id}_{seed}",
        intended_object_id=obj_id,
        intended_tray_id=target_tray,
        intended_rule="ALWAYS_COLOR_RED",
        scenario_name="table_pick_transient_force",
        seed=seed,
        embodiment=embodiment,
        observation_mode="PRIVILEGED_SIM",
    )

    env = VNPTStationEnv(SceneConfig(seed=seed, embodiment=embodiment, randomize=True, headless=True))
    try:
        with MuJoCoWarningTracker() as wt:
            trace = AutonomousStationExecutive(env).execute_skill(
                skill,
                strategy="object_centric",
                observation_mode="PRIVILEGED_SIM",
                target_tray_override=target_tray,
                enable_recovery=True,
                record_to_memory=False,
                intended_objective=objective.to_dict(),
            )
            trace_d = trace.to_dict()
            ev = IndependentTaskEvaluator().evaluate_trial(
                env,
                objective,
                trace_d,
                qacc_warnings=wt.warnings,
                settle_steps=20,
            )
        ev_d = ev.to_dict()
        autopsy = classify_failure_autopsy(
            trace_d,
            ev_d,
            embodiment=embodiment,
            fragile=fragile,
        )
    finally:
        env.close()

    return {
        "embodiment": embodiment,
        "obj_id": obj_id,
        "fragile": fragile,
        "seed": seed,
        "final_mode": trace_d["final_mode"],
        "ordinary_success": bool(ev_d["ordinary_success"]),
        "clean_completion": bool(ev_d["clean_completion"]),
        "unsafe_execution": bool(ev_d["unsafe_execution"]),
        "invalid_physics": bool(ev_d["invalid_physics_trial"]),
        "retries_used": int(trace_d["retries_used"]),
        "failures_detected": list(trace_d["failures_detected"]),
        "peak_force_n": float(trace_d["peak_force_n"]),
        "peak_transient_force_n": float(trace_d["peak_transient_force_n"]),
        "peak_rolling_10ms_force_n": float(trace_d["peak_rolling_10ms_force_n"]),
        "exceeds_38n_transient": bool(float(trace_d["peak_transient_force_n"]) > 38.0),
        "exceeds_22n_rolling_fragile": bool(fragile and float(trace_d["peak_rolling_10ms_force_n"]) > 22.0),
        "autopsy": autopsy,
    }


# ---------------------------------------------------------------------------
# 4. Aggregation & Public Runner API
# ---------------------------------------------------------------------------


def _summarize_tier(rows: list[dict[str, Any]], tier: str) -> dict[str, Any]:
    n = len(rows)
    trans = [float(r["peak_transient_force_n"]) for r in rows]
    roll = [float(r["peak_rolling_10ms_force_n"]) for r in rows]
    base: dict[str, Any] = {
        "tier": tier,
        "scope": "SIMULATION_ONLY",
        "trials": n,
        "peak_transient_force_n": {
            "p50": _percentile(trans, 50),
            "p95": _percentile(trans, 95),
            "max": round(max(trans), 2) if trans else None,
            "over_38n_count": sum(1 for v in trans if v > 38.0),
        },
        "rolling_10ms_wrench_n": {
            "p50": _percentile(roll, 50),
            "p95": _percentile(roll, 95),
            "max": round(max(roll), 2) if roll else None,
            "over_22n_count": sum(1 for v in roll if v > 22.0),
        },
        "spurious_aborts": sum(1 for r in rows if r.get("spurious_abort")),
        "invalid_physics_trials": sum(1 for r in rows if r.get("invalid_physics")),
        "autopsy": summarize_autopsy_breakdown(rows),
    }
    if tier == "T4":
        det_ok = sum(1 for r in rows if r.get("t4_abort_detected"))
        base["abort_fault_recall"] = _rate_ci(det_ok, n)
        by_sub: dict[str, Any] = {}
        for sub in ("camera_freeze", "dead_gripper"):
            sr = [r for r in rows if r["submode"] == sub]
            by_sub[sub] = _rate_ci(sum(1 for r in sr if r.get("t4_abort_detected")), len(sr))
        base["by_fault"] = by_sub
    else:
        ord_ok = sum(1 for r in rows if r["ordinary_success"])
        cln_ok = sum(1 for r in rows if r["clean_completion"])
        base["ordinary_success"] = _rate_ci(ord_ok, n)
        base["clean_completion"] = _rate_ci(cln_ok, n)
        if tier == "T3":
            base["disturbances_fired"] = sum(1 for r in rows if r.get("disturbance_fired"))
            by_sub = {}
            for sub in T3_SUBMODES:
                sr = [r for r in rows if r["submode"] == sub]
                by_sub[sub] = {
                    "ordinary_success": _rate_ci(sum(1 for r in sr if r["ordinary_success"]), len(sr)),
                    "clean_completion": _rate_ci(sum(1 for r in sr if r["clean_completion"]), len(sr)),
                    "fired": sum(1 for r in sr if r.get("disturbance_fired")),
                }
            base["by_perturbation"] = by_sub
    return base


def _summarize_table_pick_arm(rows: list[dict[str, Any]], embodiment: str) -> dict[str, Any]:
    n = len(rows)
    ord_ok = sum(1 for r in rows if r["ordinary_success"])
    cln_ok = sum(1 for r in rows if r["clean_completion"])
    over_38 = sum(1 for r in rows if r["exceeds_38n_transient"])
    trans = [float(r["peak_transient_force_n"]) for r in rows]
    roll = [float(r["peak_rolling_10ms_force_n"]) for r in rows]
    frag_rows = [r for r in rows if r["fragile"]]
    frag_roll = [float(r["peak_rolling_10ms_force_n"]) for r in frag_rows]
    frag_over_22 = sum(1 for r in frag_rows if r["exceeds_22n_rolling_fragile"])

    by_obj: dict[str, Any] = {}
    for oid in KIT_ITEMS:
        sub = [r for r in rows if r["obj_id"] == oid]
        st = [float(r["peak_transient_force_n"]) for r in sub]
        sr = [float(r["peak_rolling_10ms_force_n"]) for r in sub]
        by_obj[oid] = {
            "fragile": bool(ITEM_SPECS[oid]["fragile"]),
            "ordinary_success": _rate_ci(sum(1 for r in sub if r["ordinary_success"]), len(sub)),
            "clean_completion": _rate_ci(sum(1 for r in sub if r["clean_completion"]), len(sub)),
            "transient_over_38n": sum(1 for r in sub if r["exceeds_38n_transient"]),
            "peak_transient_p50_n": _percentile(st, 50),
            "peak_transient_p95_n": _percentile(st, 95),
            "rolling_10ms_p50_n": _percentile(sr, 50),
            "rolling_10ms_p95_n": _percentile(sr, 95),
            "rolling_10ms_max_n": round(max(sr), 2) if sr else None,
        }

    return {
        "embodiment": embodiment,
        "scope": "SIMULATION_ONLY",
        "trials": n,
        "ordinary_success": _rate_ci(ord_ok, n),
        "clean_completion": _rate_ci(cln_ok, n),
        "transient_over_38n": _rate_ci(over_38, n),
        "peak_transient_force_n": {
            "p50": _percentile(trans, 50),
            "p95": _percentile(trans, 95),
            "max": round(max(trans), 2) if trans else None,
        },
        "rolling_10ms_wrench_n": {
            "p50": _percentile(roll, 50),
            "p95": _percentile(roll, 95),
            "max": round(max(roll), 2) if roll else None,
        },
        "fragile_rolling_10ms_wrench_n": {
            "trials": len(frag_rows),
            "ceiling_n": 22.0,
            "within_22n": _rate_ci(len(frag_rows) - frag_over_22, len(frag_rows)),
            "p50": _percentile(frag_roll, 50),
            "p95": _percentile(frag_roll, 95),
            "max": round(max(frag_roll), 2) if frag_roll else None,
        },
        "by_object": by_obj,
        "autopsy": summarize_autopsy_breakdown(rows),
    }


def run_full_gauntlet(
    *,
    n_per_tier: int = 9,
    n_t4_per_fault: int = 4,
    table_pick_seeds: list[int] | None = None,
    include_table_pick: bool = True,
    workers: int = 4,
    out_path: str | Path | None = OUT_PATH,
    tiers: tuple[str, ...] = ("T0", "T1", "T2", "T3", "T4"),
) -> dict[str, Any]:
    t0 = time.perf_counter()
    paired_seeds = [6000 + i for i in range(max(1, int(n_per_tier)))]
    t4_seeds = [6000 + i for i in range(max(1, int(n_t4_per_fault)))]
    tp_seeds = list(table_pick_seeds) if table_pick_seeds is not None else list(range(5100, 5110))

    gauntlet_jobs: list[dict[str, Any]] = []
    if "T0" in tiers:
        for s in paired_seeds:
            gauntlet_jobs.append({"tier": "T0", "submode": "nominal", "seed": s, "lighting_scale": 1.0})
    if "T1" in tiers:
        for i, s in enumerate(paired_seeds):
            sc = T1_LIGHTING_SCALES[i % len(T1_LIGHTING_SCALES)]
            gauntlet_jobs.append({"tier": "T1", "submode": f"lighting_{sc:.2f}x", "seed": s, "lighting_scale": sc})
    if "T2" in tiers:
        for s in paired_seeds:
            gauntlet_jobs.append({
                "tier": "T2",
                "submode": "adversarial_0.60x_pm25_clutter",
                "seed": s,
                "lighting_scale": 0.60,
                "pixel_noise_std": 5.0,
            })
    if "T3" in tiers:
        for i, s in enumerate(paired_seeds):
            sub = T3_SUBMODES[i % len(T3_SUBMODES)]
            gauntlet_jobs.append({"tier": "T3", "submode": sub, "seed": s, "lighting_scale": 1.0})
    if "T4" in tiers:
        for sub in ("camera_freeze", "dead_gripper"):
            for s in t4_seeds:
                gauntlet_jobs.append({"tier": "T4", "submode": sub, "seed": s, "lighting_scale": 1.0})

    tp_jobs: list[dict[str, Any]] = []
    if include_table_pick:
        for emb in ("vnpt_arm_7dof", "compact_arm_6dof"):
            for oid in KIT_ITEMS:
                for s in tp_seeds:
                    tp_jobs.append({"embodiment": emb, "obj_id": oid, "seed": s})

    if workers > 1 and (len(gauntlet_jobs) + len(tp_jobs)) > 2:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            gauntlet_rows = list(ex.map(_run_gauntlet_trial, gauntlet_jobs)) if gauntlet_jobs else []
            tp_rows = list(ex.map(_run_table_pick_trial, tp_jobs)) if tp_jobs else []
    else:
        gauntlet_rows = [_run_gauntlet_trial(j) for j in gauntlet_jobs]
        tp_rows = [_run_table_pick_trial(j) for j in tp_jobs]

    tier_summaries = {
        t: _summarize_tier([r for r in gauntlet_rows if r["tier"] == t], t)
        for t in tiers
    }

    t4_rows = [r for r in gauntlet_rows if r["tier"] == "T4"]
    t0_t3_rows = [r for r in gauntlet_rows if r["tier"] in ("T0", "T1", "T2", "T3")]
    tp_abort = sum(1 for r in t4_rows if r.get("t4_abort_detected"))
    fn_abort = len(t4_rows) - tp_abort
    fp_abort = sum(1 for r in t0_t3_rows if r.get("spurious_abort"))
    t4_recall_pct = round(100.0 * tp_abort / len(t4_rows), 1) if t4_rows else None
    t4_precision_pct = round(100.0 * tp_abort / (tp_abort + fp_abort), 1) if (tp_abort + fp_abort) > 0 else None
    spurious_rate_pct = round(100.0 * fp_abort / len(t0_t3_rows), 2) if t0_t3_rows else 0.0

    tp_summary: dict[str, Any] = {}
    if tp_rows:
        for emb in ("vnpt_arm_7dof", "compact_arm_6dof"):
            tp_summary[emb] = _summarize_table_pick_arm([r for r in tp_rows if r["embodiment"] == emb], emb)

    all_rows = gauntlet_rows + tp_rows
    report: dict[str, Any] = {
        "benchmark": "vmimic_v10_2_sim2real_gauntlet",
        "scope": "SIMULATION_ONLY",
        "simulation_only": True,
        "hardware_validated": False,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": get_git_commit_short(),
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "crn_paired_seeds": paired_seeds,
        "t4_seeds": t4_seeds,
        "table_pick_seeds": tp_seeds if include_table_pick else [],
        "t0_t4_gauntlet": {
            "scope": "SIMULATION_ONLY",
            "observation_mode": "RGB_CAMERA_PERCEPTION",
            "t4_abort_recall_pct": t4_recall_pct,
            "t4_abort_precision_pct": t4_precision_pct,
            "t4_true_positives": tp_abort,
            "t4_false_negatives": fn_abort,
            "t0_t3_spurious_aborts": fp_abort,
            "t0_t3_spurious_abort_rate_pct": spurious_rate_pct,
            "tiers": tier_summaries,
            "autopsy_overall": summarize_autopsy_breakdown(gauntlet_rows),
        },
        "table_pick_transient_force": {
            "scope": "SIMULATION_ONLY",
            "observation_mode": "PRIVILEGED_SIM",
            "baseline_reference": "v10.1 (25/12/2026) vnpt_arm_7dof table picks > 38 N: 22/40 (55.0%)",
            "arms": tp_summary,
            "autopsy_overall": summarize_autopsy_breakdown(tp_rows),
        },
        "autopsy_combined": summarize_autopsy_breakdown(all_rows),
        "trials_t0_t4": gauntlet_rows,
        "trials_table_pick": tp_rows,
        "scope_disclaimer": (
            "SIMULATION_ONLY: All T0–T4 robustness tiers and table-pick transient wrench metrics are "
            "measured in MuJoCo rigid-body simulation. Real-world sim-to-real transfer, physical cobot "
            "force certification, and real webcam lighting remain unverified until physical bench testing."
        ),
    }

    if out_path is not None:
        target = Path(out_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[sim2real_gauntlet_v10] saved report -> {target} ({report['elapsed_sec']}s)")
    return report


def main() -> None:
    p = argparse.ArgumentParser(description="V-Mimic v10.2 Sim-to-Real T0-T4 Gauntlet & 4-Bucket Failure Autopsy")
    p.add_argument("--n-per-tier", type=int, default=9, help="Paired CRN seeds per tier T0-T3 (default: 9)")
    p.add_argument("--n-t4-per-fault", type=int, default=4, help="Seeds per T4 fault (camera_freeze, dead_gripper)")
    p.add_argument("--workers", type=int, default=4, help="Parallel worker processes")
    p.add_argument("--out", default=str(OUT_PATH), help="Output JSON path")
    p.add_argument("--skip-table-pick", action="store_true", help="Skip 40-trial-per-arm table-pick benchmark")
    args = p.parse_args()

    rep = run_full_gauntlet(
        n_per_tier=args.n_per_tier,
        n_t4_per_fault=args.n_t4_per_fault,
        include_table_pick=not args.skip_table_pick,
        workers=args.workers,
        out_path=args.out,
    )
    compact = {
        "scope": rep["scope"],
        "elapsed_sec": rep["elapsed_sec"],
        "t4_abort_recall_pct": rep["t0_t4_gauntlet"]["t4_abort_recall_pct"],
        "t4_abort_precision_pct": rep["t0_t4_gauntlet"]["t4_abort_precision_pct"],
        "t0_t3_spurious_abort_rate_pct": rep["t0_t4_gauntlet"]["t0_t3_spurious_abort_rate_pct"],
        "tiers": {
            k: {
                "ordinary_success": v.get("ordinary_success"),
                "clean_completion": v.get("clean_completion"),
                "abort_fault_recall": v.get("abort_fault_recall"),
                "peak_transient_force_n": v.get("peak_transient_force_n"),
                "rolling_10ms_wrench_n": v.get("rolling_10ms_wrench_n"),
                "spurious_aborts": v.get("spurious_aborts"),
            }
            for k, v in rep["t0_t4_gauntlet"]["tiers"].items()
        },
        "table_pick_arms": {
            emb: {
                "ordinary_success": v["ordinary_success"],
                "clean_completion": v["clean_completion"],
                "transient_over_38n": v["transient_over_38n"],
                "peak_transient_force_n": v["peak_transient_force_n"],
                "rolling_10ms_wrench_n": v["rolling_10ms_wrench_n"],
                "fragile_rolling_10ms_wrench_n": v["fragile_rolling_10ms_wrench_n"],
            }
            for emb, v in rep["table_pick_transient_force"]["arms"].items()
        },
        "autopsy_combined": rep["autopsy_combined"]["counts"],
    }
    print(json.dumps(compact, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
