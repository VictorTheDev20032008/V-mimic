"""
V-Mimic v10.0 — Closed-Loop Behavior Tree Executive & Autonomous Failure Recovery
---------------------------------------------------------------------------------
Implements the full autonomous closed-loop cycle:
    Observe -> Clarify -> Plan -> Execute -> Verify -> Diagnose -> Recover -> Learn

Supports all 7 representative failure modes via reactive ticking:
  1. OBJECT_MOVED              : Re-localize object & re-anchor pick plan.
  2. GRASP_MISSED              : Retreat, re-scan, adjust grasp Z / force / speed, retry.
  3. OBJECT_DROPPED            : Halt transport, locate dropped object on table, re-grasp.
  4. OBSTACLE_DETECTED         : Abort direct path, climb over + lateral detour arc.
  5. TARGET_MOVED              : Re-anchor transport/place to updated tray pose.
  6. LOW_PERCEPTION_CONFIDENCE : Active re-observation retreat, escalate if still uncertain.
  7. REPEATED_FAILURE / TIMEOUT: Bounded retries (max_retries=3) -> SAFE_STOP escalation.

Low-level control is 100% deterministic, bounded, and shielded by the independent
`RuntimeSafetyMonitor`. Optional Vietnamese explanation calls are strictly non-blocking
and never used for motor control.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

import numpy as np

from .active_clarifier import (
    ActiveSkillClarifier,
    ClarificationState,
    predict_tray_for_hypothesis,
)
from .failure_memory import (
    RECOVERY_CANDIDATES,
    FailureMemoryStore,
    MemoryMode,
    clamp_param_patch,
)
from .formal_verifier import MAX_RETRIES
from .neural_policy import (
    ObjectCentricACTPolicy,
    TemporalEnsembler,
    build_object_centric_obs,
)
from .object_centric_skill import (
    CONTROL_TICK_S,
    ObjectCentricSkill,
    plan_reanchored_waypoints,
    segment_steps,
    wrap_angle,
)
from .perception import CameraObjectDetector, ObservationMode
from .safety_monitor import RuntimeSafetyMonitor, SafeExecutionBoundary
from .vnpt_station_env import ITEM_SPECS, TRAY_INNER_HALF

# Side pose where the arm hides nothing on the table from the overhead camera.
CLEAR_VIEW_POS = np.array([-0.10, -0.22, 0.25], dtype=np.float64)
CLEAR_VIEW_SPEED_MPS = 0.8  # empty gripper only

ExecutionStrategy = Literal["raw_replay", "object_centric", "act_mini_guided"]
BTStatus = Literal["SUCCESS", "FAILURE", "RUNNING"]


@dataclass
class ExecutionTrace:
    passed: bool
    final_mode: str
    strategy: str
    observation_mode: str
    memory_mode: str
    total_steps: int
    retries_used: int
    recovery_events: list[dict[str, Any]] = field(default_factory=list)
    failures_detected: list[str] = field(default_factory=list)
    human_interventions: int = 0
    clarification_needed: bool = False
    clarification_question_vi: str = ""
    safety_violations: int = 0
    safety_interventions: int = 0
    obstacle_collisions: int = 0
    peak_force_n: float = 0.0
    elapsed_sec: float = 0.0
    mean_inference_ms: float = 0.0
    perception_err_mm: float | None = None
    target_tray_used: str | None = None
    final_verdict: dict[str, Any] = field(default_factory=dict)
    timeline: list[dict[str, Any]] = field(default_factory=list)
    # v10.1 truthfulness, safety, and evaluation provenance fields
    requested_strategy: str = ""
    executed_strategy: str = ""
    act_model_loaded: bool = False
    strategy_fallback_reason: str = ""
    bundle_digest: str = ""
    execution_channel: str = "DIRECT"
    commands_executed: int = 0
    commands_after_estop: int = 0
    estop_observed_step: int | None = None
    peak_transient_force_n: float = 0.0
    peak_rolling_10ms_force_n: float = 0.0
    qacc_warnings: list[str] = field(default_factory=list)
    invalid_physics: bool = False
    intended_objective: dict[str, Any] = field(default_factory=dict)
    clean_completion: bool = False
    unsafe_execution: bool = False
    wrong_target_placement: bool = False
    abstention: bool = False
    conflict_detected: bool = False
    fault: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "final_mode": self.final_mode,
            "fault": self.fault,
            "strategy": self.strategy,
            "requested_strategy": self.requested_strategy or self.strategy,
            "executed_strategy": self.executed_strategy or self.strategy,
            "act_model_loaded": self.act_model_loaded,
            "strategy_fallback_reason": self.strategy_fallback_reason,
            "bundle_digest": self.bundle_digest,
            "execution_channel": self.execution_channel,
            "observation_mode": self.observation_mode,
            "memory_mode": self.memory_mode,
            "total_steps": self.total_steps,
            "commands_executed": self.commands_executed,
            "commands_after_estop": self.commands_after_estop,
            "estop_observed_step": self.estop_observed_step,
            "retries_used": self.retries_used,
            "recovery_events": self.recovery_events,
            "failures_detected": self.failures_detected,
            "human_interventions": self.human_interventions,
            "clarification_needed": self.clarification_needed,
            "clarification_question_vi": self.clarification_question_vi,
            "conflict_detected": self.conflict_detected,
            "abstention": self.abstention,
            "safety_violations": self.safety_violations,
            "safety_interventions": self.safety_interventions,
            "obstacle_collisions": self.obstacle_collisions,
            "peak_force_n": round(self.peak_force_n, 2),
            "peak_transient_force_n": round(self.peak_transient_force_n, 2),
            "peak_rolling_10ms_force_n": round(self.peak_rolling_10ms_force_n, 2),
            "qacc_warnings": self.qacc_warnings,
            "invalid_physics": self.invalid_physics,
            "intended_objective": self.intended_objective,
            "clean_completion": self.clean_completion,
            "unsafe_execution": self.unsafe_execution,
            "wrong_target_placement": self.wrong_target_placement,
            "elapsed_sec": round(self.elapsed_sec, 3),
            "mean_inference_ms": round(self.mean_inference_ms, 3),
            "perception_err_mm": self.perception_err_mm,
            "target_tray_used": self.target_tray_used,
            "final_verdict": self.final_verdict,
            "timeline": self.timeline[-40:],
        }


# Minimal composable Behavior Tree primitives
class BTNode:
    def tick(self, bb: dict[str, Any]) -> BTStatus:
        raise NotImplementedError


class BTCondition(BTNode):
    def __init__(self, name: str, fn: Callable[[dict[str, Any]], bool]) -> None:
        self.name = name
        self.fn = fn

    def tick(self, bb: dict[str, Any]) -> BTStatus:
        return "SUCCESS" if self.fn(bb) else "FAILURE"


class BTAction(BTNode):
    def __init__(self, name: str, fn: Callable[[dict[str, Any]], BTStatus]) -> None:
        self.name = name
        self.fn = fn

    def tick(self, bb: dict[str, Any]) -> BTStatus:
        return self.fn(bb)


class BTSelector(BTNode):
    def __init__(self, children: list[BTNode]) -> None:
        self.children = children

    def tick(self, bb: dict[str, Any]) -> BTStatus:
        for ch in self.children:
            st = ch.tick(bb)
            if st != "FAILURE":
                return st
        return "FAILURE"


class BTSequence(BTNode):
    def __init__(self, children: list[BTNode]) -> None:
        self.children = children

    def tick(self, bb: dict[str, Any]) -> BTStatus:
        for ch in self.children:
            st = ch.tick(bb)
            if st != "SUCCESS":
                return st
        return "SUCCESS"


class AutonomousStationExecutive:
    """Closed-loop Behavior Tree executive with safety shield, perception, ACT-mini, and failure memory."""

    def __init__(
        self,
        env: Any,
        safety_monitor: RuntimeSafetyMonitor | None = None,
        detector: CameraObjectDetector | None = None,
        failure_memory: FailureMemoryStore | None = None,
        clarifier: ActiveSkillClarifier | None = None,
    ) -> None:
        self.env = env
        self.safety = safety_monitor or RuntimeSafetyMonitor()
        self.detector = detector or CameraObjectDetector()
        self.memory = failure_memory
        self.clarifier = clarifier or ActiveSkillClarifier()

    def _is_grasped(self, obj_id: str, obs_mode: ObservationMode) -> bool:
        if obs_mode == "RGB_CAMERA_PERCEPTION":
            return bool(self.env.is_object_grasped_proprioceptive())
        return bool(self.env.is_object_grasped(obj_id))

    def _plan_waypoints(self, skill: ObjectCentricSkill, **kwargs: Any) -> list[dict[str, Any]]:
        return plan_reanchored_waypoints(skill, **kwargs)

    def _segment_steps(
        self,
        stage: str,
        base_steps: int,
        from_pos: np.ndarray,
        to_pos: np.ndarray,
        speed_scale: float = 1.0,
    ) -> int:
        return segment_steps(stage, base_steps, from_pos, to_pos, speed_scale)

    def _verify_privileged_placement(self, obj_id: str, target_tray: str) -> dict[str, Any]:
        return self.env.verify_task_success(obj_id, target_tray, settle_steps=0)

    def _verify_camera_placement(
        self,
        post_obs: dict[str, Any],
        obj_id: str,
        target_tray: str,
        fallback_tray_pos: np.ndarray,
        fallback_obj_dims: np.ndarray,
    ) -> dict[str, Any]:
        """Pure camera + proprioceptive post-release verification (ZERO privileged sim reads)."""
        forces_now = self.env.get_contact_forces()
        grip_w = float(self.env.get_gripper_width())
        gripper_cmd_open = bool(self.env.grip_cmd_norm < 0.0)
        physically_detached = bool(
            gripper_cmd_open
            and (not self.env.is_object_grasped_proprioceptive())
            and float(forces_now["finger_object_n"]) < 0.25
            and grip_w > 0.020
        )
        trays_now = post_obs.get("trays") or {}
        tmeta = trays_now.get(target_tray)
        tpos = (
            np.asarray(tmeta["pos"], dtype=np.float64)
            if tmeta is not None
            else np.asarray(fallback_tray_pos, dtype=np.float64)
        )
        if tmeta is not None and "half_xy" in tmeta and len(tmeta["half_xy"]) >= 2:
            thx, thy = float(tmeta["half_xy"][0]), float(tmeta["half_xy"][1])
        elif tmeta is not None and "radius" in tmeta:
            thx = float(tmeta["radius"])
            thy = TRAY_INNER_HALF
        else:
            thx, thy = TRAY_INNER_HALF, TRAY_INNER_HALF

        post_obj = (post_obs.get("objects") or {}).get(obj_id)
        if post_obj is None:
            return {
                "passed": False,
                "verification_source": "RGB_CAMERA_PERCEPTION",
                "obj_id": obj_id,
                "target_tray_id": target_tray,
                "placed_in_tray_id": None,
                "obj_pos": None,
                "obj_yaw_rad": None,
                "tray_pos": [round(float(v), 4) for v in tpos],
                "dist_to_center_cm": None,
                "inside_tray_xy": False,
                "full_footprint_contained": False,
                "resting_in_tray": False,
                "gripper_released": gripper_cmd_open,
                "physically_detached": physically_detached,
                "settled_stable": True,
                "finger_object_n": round(float(forces_now["finger_object_n"]), 2),
                "gripper_width_m": round(grip_w, 4),
            }

        opos = np.asarray(post_obj["pos_xyz"], dtype=np.float64)
        oyaw = float(post_obj.get("yaw_rad", 0.0))
        odims = post_obj.get("dims_xyz") or list(fallback_obj_dims)
        hx = 0.5 * float(odims[0])
        hy = 0.5 * float(odims[1])
        dx = abs(float(opos[0] - tpos[0]))
        dy = abs(float(opos[1] - tpos[1]))
        dist_xy_cm = float(math.hypot(dx, dy) * 100.0)
        cam_tol = 0.012
        center_inside_xy = (dx <= thx + 0.004) and (dy <= thy + 0.004)
        c, s = math.cos(oyaw), math.sin(oyaw)
        full_footprint_contained = True
        for sx in (-hx, hx):
            for sy in (-hy, hy):
                cx = float(opos[0]) + c * sx - s * sy
                cy = float(opos[1]) + s * sx + c * sy
                if abs(cx - float(tpos[0])) > thx + cam_tol or abs(cy - float(tpos[1])) > thy + cam_tol:
                    full_footprint_contained = False
                    break
            if not full_footprint_contained:
                break
        resting_in_tray = bool(0.004 <= float(opos[2]) <= 0.065)
        placed_in_tray_id: str | None = None
        if resting_in_tray:
            for tid, tm in trays_now.items():
                tp_c = np.asarray(tm["pos"], dtype=np.float64)
                if "half_xy" in tm and len(tm["half_xy"]) >= 2:
                    chx, chy = float(tm["half_xy"][0]), float(tm["half_xy"][1])
                else:
                    chx = float(tm.get("radius", TRAY_INNER_HALF))
                    chy = TRAY_INNER_HALF
                if abs(float(opos[0]) - float(tp_c[0])) <= chx + cam_tol and abs(float(opos[1]) - float(tp_c[1])) <= chy + cam_tol:
                    placed_in_tray_id = tid
                    break
        passed = bool(full_footprint_contained and resting_in_tray and physically_detached)
        return {
            "passed": passed,
            "verification_source": "RGB_CAMERA_PERCEPTION",
            "obj_id": obj_id,
            "target_tray_id": target_tray,
            "placed_in_tray_id": placed_in_tray_id,
            "obj_pos": [round(float(v), 4) for v in opos],
            "obj_yaw_rad": round(oyaw, 4),
            "tray_pos": [round(float(v), 4) for v in tpos],
            "dist_to_center_cm": round(dist_xy_cm, 2),
            "inside_tray_xy": bool(center_inside_xy),
            "full_footprint_contained": bool(full_footprint_contained),
            "resting_in_tray": bool(resting_in_tray),
            "gripper_released": gripper_cmd_open,
            "physically_detached": physically_detached,
            "settled_stable": True,
            "finger_object_n": round(float(forces_now["finger_object_n"]), 2),
            "gripper_width_m": round(grip_w, 4),
            "camera_confidence": round(float(post_obj.get("confidence", 0.0)), 3),
        }

    def observe(
        self,
        obs_mode: ObservationMode,
        pixel_noise_std: float = 0.0,
        occlusion_rect: tuple[int, int, int, int] | None = None,
    ) -> dict[str, Any]:
        if obs_mode == "PRIVILEGED_SIM":
            st = self.env.get_privileged_state()
            st["annotated_rgb"] = None
            st["mean_confidence"] = 1.0
            st["localization_err_mm"] = 0.0
            return st

        det = self.detector.detect_scene(
            self.env,
            pixel_noise_std=pixel_noise_std,
            occlusion_rect=occlusion_rect,
        )
        # Strict anti-cheat boundary: NEVER call get_privileged_state() in RGB_CAMERA_PERCEPTION!
        det["localization_err_mm"] = None
        det["eef_pos"] = self.env.get_eef_pos().tolist()
        det["eef_yaw"] = float(self.env.get_eef_yaw())
        det["gripper_width_m"] = float(self.env.get_gripper_width())
        det["forces"] = self.env.get_contact_forces()
        # Redundant safety interlock: overhead camera human detector OR lock-free hardware safety zone event
        det["human_hand_in_zone"] = bool(det["human_hand_in_zone"] or self.safety.human_zone_event.is_set())
        return det

    def execute_skill(
        self,
        skill: ObjectCentricSkill,
        strategy: ExecutionStrategy = "object_centric",
        observation_mode: ObservationMode = "PRIVILEGED_SIM",
        target_tray_override: str | None = None,
        enable_recovery: bool = True,
        enable_clarification: bool = False,
        memory_mode: MemoryMode = "retrieved",
        record_to_memory: bool = True,
        act_policy: ObjectCentricACTPolicy | None = None,
        pixel_noise_std: float = 0.0,
        occlusion_rect: tuple[int, int, int, int] | None = None,
        mid_step_disturbance: Callable[[int, Any], dict[str, Any] | None] | None = None,
        on_step_callback: Callable[[int, str, dict[str, Any]], None] | None = None,
        max_retries: int = 3,
        strict_strategy: bool = False,
        bundle_digest: str = "",
        execution_channel: str = "DIRECT",
        intended_objective: dict[str, Any] | None = None,
        preserve_estop_check: bool = True,
    ) -> ExecutionTrace:
        t0 = time.monotonic()
        # Hard-clamp retries to the formally verified MAX_RETRIES bound (fixes Safety Audit I10/lock scope!)
        eff_max_retries = max(0, min(int(max_retries), MAX_RETRIES))
        self.safety.reset()
        self.safety.cfg.max_retries = eff_max_retries
        boundary = SafeExecutionBoundary(self.env, self.safety)
        if skill.valid:
            self.safety.set_object_force_limit(skill.learned_force_ceiling_n)

        requested_strategy = str(strategy)
        act_loaded = act_policy is not None
        fallback_reason = ""
        executed_strategy = requested_strategy
        if requested_strategy == "act_mini_guided" and not act_loaded:
            fallback_reason = "act_model_not_loaded"
            executed_strategy = "object_centric"

        trace = ExecutionTrace(
            passed=False,
            final_mode="IDLE",
            strategy=executed_strategy,
            requested_strategy=requested_strategy,
            executed_strategy=executed_strategy,
            act_model_loaded=act_loaded,
            strategy_fallback_reason=fallback_reason,
            bundle_digest=bundle_digest,
            execution_channel=execution_channel,
            observation_mode=observation_mode,
            memory_mode=memory_mode,
            total_steps=0,
            retries_used=0,
            intended_objective=dict(intended_objective) if intended_objective else {},
        )

        # Strict strategy refusal when requested ACT model is missing
        if strict_strategy and requested_strategy == "act_mini_guided" and not act_loaded:
            trace.final_mode = "SAFE_STOP"
            trace.failures_detected.append("act_model_not_loaded")
            trace.elapsed_sec = time.monotonic() - t0
            trace.timeline.append({"step": 0, "mode": "SAFE_STOP", "msg": "Refused: act_mini_guided requested without loaded model"})
            return trace

        # Reject invalid/empty skill honestly (no secret oracle fallback!)
        if not skill.valid or not skill.primary_object_id:
            trace.final_mode = "SAFE_STOP"
            trace.failures_detected.append(skill.failure_reason or "invalid_skill")
            trace.elapsed_sec = time.monotonic() - t0
            trace.timeline.append({"step": 0, "mode": "SAFE_STOP", "msg": "Skill invalid (missing or corrupted demo)"})
            return trace

        # Check pre-latched E-stop / cancel BEFORE any execution path (including raw_replay!)
        if preserve_estop_check and self.safety.is_stopped_or_cancelled():
            self.safety.record_stop_observed(0)
            trace.final_mode = "ESTOP" if (self.safety.estop_event.is_set() or self.safety.e_stop_latched) else "SAFE_STOP"
            trace.human_interventions += 1
            trace.estop_observed_step = 0
            trace.commands_executed = 0
            trace.commands_after_estop = 0
            trace.safety_interventions = self.safety.interventions_count
            trace.elapsed_sec = time.monotonic() - t0
            trace.timeline.append({"step": 0, "mode": trace.final_mode, "msg": "Blocked before motion by latched E-stop/cancel"})
            return trace

        obj_id = skill.primary_object_id
        cam_only = observation_mode == "RGB_CAMERA_PERCEPTION"
        if cam_only:
            custom_ds = getattr(getattr(self.env, "cfg", None), "custom_item_specs", None) or {}
            static_spec = custom_ds.get(obj_id) or ITEM_SPECS.get(obj_id, {"fragile": False, "force_limit_n": 22.0})
            obj_meta: dict[str, Any] = {
                "fragile": bool(static_spec.get("fragile", False)),
                "force_limit_n": float(static_spec.get("force_limit_n", 30.0)),
            }
            if hasattr(self.detector, "reset_health"):
                self.detector.reset_health()
        else:
            obj_meta = self.env.items_meta.get(obj_id, {"fragile": False, "force_limit_n": 22.0})
        is_fragile = bool(obj_meta.get("fragile", False))
        self.safety.set_object_force_limit(min(skill.learned_force_ceiling_n, float(obj_meta.get("force_limit_n", 30.0))))

        # 1. Raw motion replay baseline (routed through SafeExecutionBoundary — fixes I1!)
        if requested_strategy == "raw_replay":
            return self._run_raw_replay(
                skill, obj_id, target_tray_override, observation_mode,
                mid_step_disturbance, on_step_callback, trace, t0, boundary, is_fragile,
            )

        inference_ms_samples: list[float] = []
        param_patch: dict[str, float] = {
            "grasp_z_offset_m": 0.0,
            "grip_force_scale": 1.0,
            "approach_speed_scale": 1.0,
            "lift_clearance_extra_m": 0.0,
            "lateral_detour_m": 0.0,
        }
        retries_used = 0
        step_idx = 0
        global_peak_f = 0.0
        obstacle_cols = 0
        last_failure_cat: str | None = None
        last_recovery_rec: dict[str, Any] | None = None
        if cam_only:
            env_ctx = {
                "friction_scale": 1.0,
                "low_friction": False,
                "fragile": is_fragile,
                "has_obstacle": False,
            }
        else:
            env_ctx = {
                "friction_scale": round(float(obj_meta.get("friction", 1.35)) / 1.35, 2),
                "low_friction": float(obj_meta.get("friction", 1.35)) < 1.12,
                "fragile": is_fragile,
                "has_obstacle": bool(self.env.obstacle_active),
            }
        cstate = ClarificationState.from_dict(skill.clarification_state)

        # Runtime T4 camera-freeze detector (>= 3 consecutive identical frames while arm moved > 10 mm)
        freeze_state: dict[str, Any] = {"hash": None, "start_eef": None, "count": 0}

        def _check_camera_freeze(obs_dict: dict[str, Any]) -> bool:
            if not cam_only:
                return False
            ch = obs_dict.get("camera_health") or {}
            f_hash = ch.get("frame_hash")
            if not f_hash:
                return False
            eef_now = np.asarray(obs_dict["eef_pos"], dtype=np.float64)
            if f_hash == freeze_state["hash"]:
                freeze_state["count"] += 1
            else:
                freeze_state["hash"] = f_hash
                freeze_state["start_eef"] = eef_now.copy()
                freeze_state["count"] = 1
            start_eef = freeze_state["start_eef"]
            return bool(
                freeze_state["count"] >= 3
                and start_eef is not None
                and float(np.linalg.norm(eef_now - start_eef)) > 0.010
            )

        # A previous run leaves the arm hovering over a tray, where it hides part of the item from the
        # overhead camera and shifts the detected centre by 1-2 cm. Clear the view before the first look.
        # Skipped when the rule itself is unresolved: those runs must ask without moving.
        rule_unresolved = cstate.conflict_detected or bool(
            cstate.session_revision and cstate.session_revision != skill.provenance_hash
        )
        look_halt: str | None = None
        view_blocked = float(np.linalg.norm(self.env.get_eef_pos() - CLEAR_VIEW_POS)) > 0.05
        if (
            cam_only
            and view_blocked
            and not rule_unresolved
            and not self._is_grasped(obj_id, observation_mode)
        ):
            step_idx, look_halt = self._clear_camera_view(
                boundary,
                obj_id,
                is_fragile,
                step_idx,
                mid_step_disturbance,
                trace,
                proprioceptive_only=True,
            )
            if look_halt is not None:
                if look_halt == "ESTOP_ACTIVE":
                    self.safety.record_stop_observed(step_idx)
                    trace.final_mode = "ESTOP"
                elif look_halt == "CANCELLED":
                    self.safety.record_stop_observed(step_idx)
                    trace.final_mode = "SAFE_STOP"
                else:
                    trace.final_mode = look_halt if look_halt == "SAFE_PAUSE_HUMAN" else "SAFE_STOP"
                trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": trace.final_mode, "msg": f"Halted while clearing camera view: {look_halt}"})

        while look_halt is None:
            # --- OBSERVE ---
            obs = self.observe(observation_mode, pixel_noise_std=pixel_noise_std, occlusion_rect=occlusion_rect)
            if trace.perception_err_mm is None and obs.get("localization_err_mm") is not None:
                trace.perception_err_mm = float(obs["localization_err_mm"])

            if _check_camera_freeze(obs):
                trace.final_mode = "ABORT_FAULT"
                trace.fault = "camera_freeze"
                trace.failures_detected.append("CAMERA_FREEZE")
                trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": "ABORT_FAULT", "msg": "Camera stream frozen while arm moved (>10 mm)"})
                break

            # Check E-stop or human zone before planning
            if self.safety.is_stopped_or_cancelled():
                self.safety.record_stop_observed(step_idx)
                trace.final_mode = "ESTOP" if (self.safety.estop_event.is_set() or self.safety.e_stop_latched) else "SAFE_STOP"
                trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": trace.final_mode, "msg": "Emergency stop / cancel active"})
                break
            if obs["human_hand_in_zone"] or self.safety.human_zone_event.is_set():
                # Record safe pause (do NOT move!)
                grasped_now = self._is_grasped(obj_id, observation_mode)
                self.safety.check_and_shield(
                    step_idx, np.asarray(obs["eef_pos"]), float(obs["eef_yaw"]),
                    np.asarray(obs["eef_pos"]), float(obs["eef_yaw"]), 1.0 if grasped_now else -1.0,
                    object_grasped=grasped_now,
                    human_hand_in_zone=True,
                )
                trace.final_mode = "SAFE_PAUSE_HUMAN"
                trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": "SAFE_PAUSE_HUMAN", "msg": "Paused: human in restricted zone"})
                break

            # --- CONFLICT / STALE SESSION CHECK (NEVER guess past contradictions!) ---
            if cstate.session_revision and cstate.session_revision != skill.provenance_hash:
                trace.abstention = True
                trace.conflict_detected = True
                trace.clarification_needed = True
                trace.clarification_question_vi = "Phiên làm việc hoặc phiên bản quy tắc đã cũ. Vui lòng xác nhận lại trước khi robot chạy."
                trace.final_mode = "ABSTAIN_CONFLICT"
                trace.target_tray_used = None
                trace.failures_detected.append("STALE_SESSION_REVISION")
                trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": "ABSTAIN_CONFLICT", "msg": "Stale session revision"})
                break
            if cstate.conflict_detected:
                trace.abstention = True
                trace.conflict_detected = True
                trace.clarification_needed = True
                trace.clarification_question_vi = f"Phát hiện mâu thuẫn quy tắc ({cstate.conflict_reason}). Robot tạm dừng an toàn."
                trace.final_mode = "ABSTAIN_CONFLICT"
                trace.target_tray_used = None
                trace.failures_detected.append("CONFLICTING_GOAL_EVIDENCE")
                trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": "ABSTAIN_CONFLICT", "msg": cstate.conflict_reason or "conflict"})
                break

            obj_det = obs["objects"].get(obj_id)
            if (
                cam_only
                and retries_used > 0
                and last_failure_cat in ("TARGET_MOVED", "OBSTACLE_DETECTED")
                and self._is_grasped(obj_id, observation_mode)
            ):
                # The hand hides a held item from the overhead camera. Looking for it again would fail and open
                # the jaws, so keep what was known at pick-up; only the trays and the obstacle need a new look.
                obj_det = {"pos_xyz": obj_pos, "yaw_rad": obj_yaw, "dims_xyz": obj_dims, "confidence": 1.0}
            if obj_det is None or float(obj_det.get("confidence", 0.0)) < 0.62:
                last_failure_cat = "LOW_PERCEPTION_CONFIDENCE"
                trace.failures_detected.append(last_failure_cat)
                if not enable_recovery or retries_used >= eff_max_retries:
                    trace.final_mode = "SAFE_STOP"
                    trace.abstention = True
                    trace.human_interventions += 1
                    trace.timeline.append({"step": step_idx, "mode": "SAFE_STOP", "msg": "Object localization failed / low confidence"})
                    break
                retries_used += 1
                trace.retries_used = retries_used
                # Retreat to clear side vantage via unified SafeExecutionBoundary (checks halted!)
                cur_p = self.env.get_eef_pos()
                vantage = CLEAR_VIEW_POS.copy()
                ret_halt: str | None = None
                obs_ret_xyz = np.asarray(obs["obstacle_xyz"], dtype=np.float64) if obs.get("obstacle_xyz") is not None else None
                for rk in range(1, 11):
                    if mid_step_disturbance is not None:
                        d_ev = mid_step_disturbance(step_idx, self.env)
                        if d_ev is not None:
                            trace.timeline.append({"step": step_idx, "mode": "DISTURBANCE", "msg": str(d_ev)})
                    ra = rk / 10.0
                    want_p = (1.0 - ra) * cur_p + ra * vantage
                    res_r = boundary.step_guarded(
                        step_idx=step_idx,
                        desired_xyz=want_p,
                        desired_yaw=0.0,
                        desired_grip=-1.0,
                        obj_id=obj_id,
                        object_is_fragile=is_fragile,
                        retries_used=retries_used,
                        allow_release_override=False,
                        substeps=10,
                        stage="RECOVER_REOBSERVE",
                        path_name="low_perception_retreat",
                        observed_obstacle_xyz=obs_ret_xyz,
                        proprioceptive_only=cam_only,
                    )
                    if res_r["halted"]:
                        ret_halt = res_r["status"]
                        break
                    step_idx += 1
                if ret_halt is not None:
                    trace.final_mode = "ESTOP" if ret_halt == "ESTOP_ACTIVE" else (ret_halt if ret_halt == "SAFE_PAUSE_HUMAN" else "SAFE_STOP")
                    trace.human_interventions += 1
                    trace.timeline.append({"step": step_idx, "mode": trace.final_mode, "msg": f"Halted during re-observe retreat: {ret_halt}"})
                    break
                if pixel_noise_std > 10.0:
                    pixel_noise_std *= 0.5
                trace.recovery_events.append({"retry": retries_used, "failure": last_failure_cat, "action": "reobserve_overhead_retreat"})
                trace.timeline.append({"step": step_idx, "mode": "RECOVER", "msg": "Low perception confidence -> retreated to re-observe"})
                continue

            obj_pos = np.asarray(obj_det["pos_xyz"], dtype=np.float64)
            obj_yaw = float(obj_det["yaw_rad"])
            obj_dims = np.asarray(obj_det.get("dims_xyz", skill.object_dims_ref), dtype=np.float64)
            trays = obs.get("trays") or {}
            obs_xyz = np.asarray(obs["obstacle_xyz"], dtype=np.float64) if obs.get("obstacle_xyz") is not None else None
            env_ctx["has_obstacle"] = obs_xyz is not None

            # --- CLARIFY & GOAL TARGET RESOLUTION (ZERO silent tray substitutions — fixes I7!) ---
            target_tray: str | None = None
            if target_tray_override is not None:
                if target_tray_override not in trays:
                    trace.abstention = True
                    trace.clarification_needed = True
                    trace.final_mode = "ABSTAIN_MISSING_TARGET"
                    trace.target_tray_used = None
                    trace.failures_detected.append("MISSING_TARGET_TRAY")
                    trace.human_interventions += 1
                    trace.clarification_question_vi = (
                        f"Không phát hiện thấy khay mục tiêu '{target_tray_override}' trong khung hình. "
                        "Robot tạm dừng an toàn, không tự ý đổi sang khay khác."
                    )
                    trace.timeline.append({"step": step_idx, "mode": "ABSTAIN_MISSING_TARGET", "msg": trace.clarification_question_vi})
                    break
                target_tray = target_tray_override
            elif cstate.resolved_hypothesis:
                req_tray = predict_tray_for_hypothesis(cstate.resolved_hypothesis, obj_pos[:2], trays)
                if req_tray is None or req_tray not in trays:
                    trace.abstention = True
                    trace.clarification_needed = True
                    trace.final_mode = "ABSTAIN_MISSING_TARGET"
                    trace.target_tray_used = None
                    trace.failures_detected.append("MISSING_TARGET_TRAY")
                    trace.human_interventions += 1
                    trace.clarification_question_vi = (
                        f"Không phát hiện thấy khay đáp ứng quy tắc '{cstate.resolved_hypothesis}'. "
                        "Robot tạm dừng an toàn, không tự ý đổi sang khay khác."
                    )
                    trace.timeline.append({"step": step_idx, "mode": "ABSTAIN_MISSING_TARGET", "msg": trace.clarification_question_vi})
                    break
                target_tray = req_tray
            else:
                amb = self.clarifier.evaluate_ambiguity(cstate, obj_pos[:2], trays)
                if enable_clarification and amb["needs_clarification"]:
                    trace.clarification_needed = True
                    trace.abstention = True
                    trace.clarification_question_vi = amb["question_vi"]
                    trace.human_interventions += 1
                    trace.final_mode = "CLARIFY"
                    trace.target_tray_used = None
                    trace.timeline.append({"step": step_idx, "mode": "CLARIFY", "msg": amb["question_vi"]})
                    break
                if skill.primary_tray_id and skill.primary_tray_id not in trays:
                    trace.abstention = True
                    trace.clarification_needed = True
                    trace.final_mode = "ABSTAIN_MISSING_TARGET"
                    trace.target_tray_used = None
                    trace.failures_detected.append("MISSING_TARGET_TRAY")
                    trace.human_interventions += 1
                    trace.clarification_question_vi = (
                        f"Không phát hiện thấy khay mục tiêu '{skill.primary_tray_id}' trong khung hình. "
                        "Robot tạm dừng an toàn, không tự ý đổi sang khay khác."
                    )
                    trace.timeline.append({"step": step_idx, "mode": "ABSTAIN_MISSING_TARGET", "msg": trace.clarification_question_vi})
                    break
                target_tray = amb["recommended_tray"] or skill.primary_tray_id
                if target_tray is None or target_tray not in trays:
                    trace.abstention = True
                    trace.clarification_needed = True
                    trace.final_mode = "ABSTAIN_MISSING_TARGET"
                    trace.target_tray_used = None
                    trace.failures_detected.append("MISSING_TARGET_TRAY")
                    trace.human_interventions += 1
                    trace.clarification_question_vi = "Không phát hiện thấy khay mục tiêu phù hợp. Robot tạm dừng an toàn."
                    trace.timeline.append({"step": step_idx, "mode": "ABSTAIN_MISSING_TARGET", "msg": trace.clarification_question_vi})
                    break

            trace.target_tray_used = target_tray
            tray_pos = np.asarray(trays[target_tray]["pos"], dtype=np.float64)

            # --- PLAN ---
            trace.timeline.append({
                "step": step_idx,
                "mode": "PLAN",
                "msg": f"Planned {obj_id} -> {target_tray} (retry={retries_used}, obs={observation_mode})",
            })
            if obs_xyz is not None and enable_recovery:
                # Proactive obstacle-clearing check when camera detects obstacle in path
                if not any(r.get("failure") == "OBSTACLE_DETECTED" for r in trace.recovery_events):
                    trace.failures_detected.append("OBSTACLE_DETECTED")
                    strat_info = self._choose_recovery("OBSTACLE_DETECTED", obj_id, env_ctx, retries_used, memory_mode)
                    if strat_info["recovery_action"] == "high_arc_lateral_detour":
                        for k, v in strat_info["param_adjustments"].items():
                            param_patch[k] = v
                    trace.recovery_events.append({
                        "retry": retries_used,
                        "failure": "OBSTACLE_DETECTED",
                        "action": strat_info["recovery_action"],
                        "source": strat_info["source"],
                    })

            waypoints = self._plan_waypoints(
                skill,
                obj_pos=obj_pos,
                obj_yaw=obj_yaw,
                tray_pos=tray_pos,
                grasp_z_offset_m=param_patch["grasp_z_offset_m"],
                lift_clearance_extra_m=param_patch["lift_clearance_extra_m"],
                lateral_detour_m=param_patch["lateral_detour_m"],
                grip_force_scale=param_patch["grip_force_scale"],
                obstacle_xyz=obs_xyz if (enable_recovery and param_patch.get("lateral_detour_m", 0.0) != 0.0) else (obs_xyz if (enable_recovery and retries_used > 0) else None),
                neighbor_objects=obs.get("objects"),
                obj_dims=obj_dims,
                gripper_max_gap_m=self.env.get_gripper_max_gap_m(),
            )
            # If resuming mid-transport while securely holding the object, skip straight to TRANSPORT -> PLACE -> RETREAT!
            still_holding = self._is_grasped(obj_id, observation_mode)
            if still_holding and retries_used > 0 and last_failure_cat in ("TARGET_MOVED", "OBSTACLE_DETECTED"):
                tr_wps = [wp for wp in waypoints if wp["stage"] in ("TRANSPORT", "PLACE", "RETREAT")]
                if tr_wps:
                    waypoints = tr_wps
                    trace.timeline.append({
                        "step": step_idx,
                        "mode": "PLAN",
                        "msg": f"Resuming mid-transport (holding {obj_id}) -> {target_tray}",
                    })

            # --- EXECUTE (BT-monitored step loop via SafeExecutionBoundary) ---
            ensembler = TemporalEnsembler() if (executed_strategy == "act_mini_guided" and act_policy is not None) else None
            exec_fault: str | None = None
            has_lifted = False
            force_override_steps = 0

            for wp_i, wp in enumerate(waypoints):
                stage = wp["stage"]
                target_p = np.asarray(wp["pos"], dtype=np.float64)
                target_y = float(wp["yaw"])
                grip_cmd = float(wp["grip"])
                f_scale = float(wp.get("force_scale", 1.0))

                cur_p0 = self.env.get_eef_pos()
                n_st = self._segment_steps(stage, wp["steps"], cur_p0, target_p, param_patch["approach_speed_scale"])
                cur_y0 = self.env.get_eef_yaw()

                # T4 dead_gripper detector armed on GRASP closing waypoints from open jaws
                is_grasp_close = (stage == "GRASP" and grip_cmd > 0.2)
                pre_grasp_open_width = float(self.env.get_gripper_width()) if is_grasp_close else 0.0
                grasp_close_steps = 0

                for k in range(1, n_st + 1):
                    # Proprioceptive empty-jaw guard during PLACE descent: do not stab closed empty jaws into landed object
                    if stage == "PLACE" and grip_cmd > 0.0 and self.env.get_gripper_width() < 0.015:
                        break
                    # Optional judge/benchmark mid-execution disturbance trigger!
                    if mid_step_disturbance is not None:
                        d_ev = mid_step_disturbance(step_idx, self.env)
                        if d_ev is not None:
                            trace.timeline.append({"step": step_idx, "mode": "DISTURBANCE", "msg": str(d_ev)})

                    u_frac = k / n_st
                    alpha = 0.5 * (1.0 - math.cos(math.pi * u_frac))
                    nom_p = (1.0 - alpha) * cur_p0 + alpha * target_p
                    nom_y = cur_y0 + alpha * wrap_angle(target_y - cur_y0)

                    # Optional ACT-mini neural chunk prediction blending in closed loop
                    if ensembler is not None and act_policy is not None:
                        t_inf = time.perf_counter()
                        cur_obs_vec = build_object_centric_obs(
                            eef_pos=self.env.get_eef_pos(),
                            eef_yaw=self.env.get_eef_yaw(),
                            obj_pos=obj_pos,
                            obj_yaw=obj_yaw,
                            obj_dims=obj_dims,
                            tray_pos=tray_pos,
                            grip_width_m=self.env.get_gripper_width(),
                            contact_force_n=self.env.get_contact_forces()["peak_n"],
                            grasped=self._is_grasped(obj_id, observation_mode),
                            stage_progress=min(1.0, (wp_i + alpha) / max(1, len(waypoints))),
                            stage_name=stage,
                        )
                        chunk = act_policy.predict_chunk(cur_obs_vec)
                        a_pred = ensembler.step(chunk)
                        inference_ms_samples.append((time.perf_counter() - t_inf) * 1000.0)
                        act_p = self.env.get_eef_pos() + np.clip(a_pred[:3], -0.025, 0.025)
                        nom_p = 0.72 * nom_p + 0.28 * act_p

                    allow_rel = (stage in ("PLACE", "RETREAT"))
                    res_s = boundary.step_guarded(
                        step_idx=step_idx,
                        desired_xyz=nom_p,
                        desired_yaw=nom_y,
                        desired_grip=grip_cmd,
                        obj_id=obj_id,
                        target_tray_xy=(float(tray_pos[0]), float(tray_pos[1])),
                        object_is_fragile=is_fragile,
                        retries_used=retries_used,
                        allow_release_override=allow_rel,
                        substeps=10,
                        grip_force_scale=f_scale,
                        stage=stage,
                        path_name=executed_strategy,
                        observed_obstacle_xyz=obs_xyz,
                        proprioceptive_only=cam_only,
                    )
                    s_status = res_s["status"]
                    if res_s["halted"]:
                        if s_status == "ESTOP_ACTIVE":
                            exec_fault = "ESTOP"
                        elif s_status == "CANCELLED":
                            exec_fault = "CANCELLED"
                        elif s_status == "SAFE_PAUSE_HUMAN":
                            exec_fault = "SAFE_PAUSE_HUMAN"
                        else:
                            exec_fault = "TIMEOUT"
                        break
                    if s_status == "INTERVENTION_FORCE_LIMIT":
                        force_override_steps += 1
                        if force_override_steps > 3:
                            exec_fault = "FORCE_LIMIT"
                            break

                    step_info = res_s["step_info"]
                    step_idx += 1
                    peak_now = float(step_info["forces"]["peak_n"])
                    global_peak_f = max(global_peak_f, peak_now)
                    if float(step_info["forces"]["hand_obstacle_n"]) > 1.5:
                        obstacle_cols += 1

                    # Runtime T4 dead_gripper check: >= 6 close steps, < 3 mm narrowing, < 0.2 N pad contact
                    if is_grasp_close and pre_grasp_open_width >= 0.025:
                        grasp_close_steps += 1
                        cur_w = float(step_info["gripper_width_m"])
                        narrowed_m = pre_grasp_open_width - cur_w
                        f_st = step_info["forces"]
                        pad_c = max(
                            float(f_st.get("left_pad_object_n", 0.0)),
                            float(f_st.get("right_pad_object_n", 0.0)),
                            float(f_st.get("step_max_left_pad_n", 0.0)),
                            float(f_st.get("step_max_right_pad_n", 0.0)),
                            float(f_st.get("finger_object_n", 0.0)),
                        )
                        if grasp_close_steps >= 6 and narrowed_m < 0.003 and pad_c < 0.2:
                            exec_fault = "DEAD_GRIPPER"
                            break

                    if on_step_callback is not None and step_idx % 2 == 0:
                        on_step_callback(step_idx, stage, {"status": s_status, "peak_force_n": peak_now})

                    # Dynamic failure & T4 camera-freeze checks during execution
                    if (enable_recovery or cam_only) and stage in ("APPROACH", "GRASP") and k % 6 == 0:
                        # Avoid overhead RGB-D self-occlusion once gripper descends directly above the modem
                        allow_cam_check = (not cam_only) or (float(self.env.get_eef_pos()[2]) > 0.10)
                        if allow_cam_check:
                            live_o = self.observe(observation_mode, pixel_noise_std=pixel_noise_std, occlusion_rect=occlusion_rect)
                            if _check_camera_freeze(live_o):
                                exec_fault = "CAMERA_FREEZE"
                                break
                            if enable_recovery:
                                lo_d = live_o["objects"].get(obj_id)
                                if lo_d is not None:
                                    moved_d = float(np.linalg.norm(np.asarray(lo_d["pos_xyz"][:2]) - obj_pos[:2]))
                                    if moved_d > 0.032:
                                        exec_fault = "OBJECT_MOVED"
                                        break

                    if (enable_recovery or cam_only) and stage == "TRANSPORT" and k % 5 == 0:
                        live_o = self.observe(observation_mode, pixel_noise_std=pixel_noise_std, occlusion_rect=occlusion_rect)
                        if _check_camera_freeze(live_o):
                            exec_fault = "CAMERA_FREEZE"
                            break
                        if enable_recovery:
                            # Avoid overhead RGB-D self-occlusion from Franka wrist/hand near target tray
                            tray_visible_clear = (not cam_only) or (
                                float(np.linalg.norm(self.env.get_eef_pos()[:2] - tray_pos[:2])) > 0.145
                            )
                            if tray_visible_clear:
                                tr_now = live_o["trays"].get(target_tray)
                                if tr_now is not None:
                                    td = float(np.linalg.norm(np.asarray(tr_now["pos"][:2]) - tray_pos[:2]))
                                    if td > 0.045:
                                        exec_fault = "TARGET_MOVED"
                                        break
                            if live_o.get("obstacle_xyz") is not None and obs_xyz is None:
                                obs_xyz = np.asarray(live_o["obstacle_xyz"], dtype=np.float64)
                                exec_fault = "OBSTACLE_DETECTED"
                                break

                if exec_fault is not None:
                    break

                # Bounded settle-gate at end of APPROACH and GRASP-descend via SafeExecutionBoundary
                # Never descend diagonally into a tray wall or item when starting a far approach (e.g. from CLEAR_VIEW_POS)
                if stage == "APPROACH" or (stage == "GRASP" and grip_cmd < 0.0):
                    max_settle_ticks = 28 if stage == "APPROACH" else 10
                    for _ in range(max_settle_ticks):
                        if float(np.linalg.norm(self.env.get_eef_pos() - target_p)) <= 0.008:
                            break
                        if mid_step_disturbance is not None:
                            d_ev = mid_step_disturbance(step_idx, self.env)
                            if d_ev is not None:
                                trace.timeline.append({"step": step_idx, "mode": "DISTURBANCE", "msg": str(d_ev)})
                        res_sg = boundary.step_guarded(
                            step_idx=step_idx,
                            desired_xyz=target_p,
                            desired_yaw=target_y,
                            desired_grip=grip_cmd,
                            obj_id=obj_id,
                            target_tray_xy=(float(tray_pos[0]), float(tray_pos[1])),
                            object_is_fragile=is_fragile,
                            retries_used=retries_used,
                            allow_release_override=False,
                            substeps=10,
                            grip_force_scale=f_scale,
                            stage=f"{stage}_SETTLE",
                            path_name=f"{executed_strategy}_settle",
                            observed_obstacle_xyz=obs_xyz,
                            proprioceptive_only=cam_only,
                        )
                        if res_sg["halted"]:
                            st_sg = res_sg["status"]
                            exec_fault = "ESTOP" if st_sg == "ESTOP_ACTIVE" else ("CANCELLED" if st_sg == "CANCELLED" else ("SAFE_PAUSE_HUMAN" if st_sg == "SAFE_PAUSE_HUMAN" else "TIMEOUT"))
                            break
                        step_info = res_sg["step_info"]
                        step_idx += 1
                        global_peak_f = max(global_peak_f, float(step_info["forces"]["peak_n"]))
                        if res_sg["status"] == "INTERVENTION_FORCE_LIMIT":
                            # Stop descending further into table/tray floor during settle; proceed to close/next stage safely
                            break
                    if exec_fault is not None:
                        break

                # Stage boundary verification checks! (Purely proprioceptive in RGB_CAMERA_PERCEPTION)
                if stage == "LIFT":
                    has_lifted = True
                    if enable_recovery:
                        if cam_only:
                            if not self.env.is_object_grasped_proprioceptive():
                                exec_fault = "GRASP_MISSED"
                                break
                        else:
                            o_now, _ = self.env.get_object_pose(obj_id)
                            hz = float(obj_meta.get("half_size", [0.02, 0.02, 0.014])[2])
                            if float(o_now[2]) < hz + 0.028:
                                exec_fault = "GRASP_MISSED"
                                break
                elif stage == "TRANSPORT":
                    if enable_recovery and has_lifted:
                        if cam_only:
                            if not self.env.is_object_grasped_proprioceptive():
                                exec_fault = "OBJECT_DROPPED"
                                break
                        else:
                            o_now, _ = self.env.get_object_pose(obj_id)
                            hz = float(obj_meta.get("half_size", [0.02, 0.02, 0.014])[2])
                            if float(o_now[2]) < hz + 0.022 and not self.env.is_object_grasped(obj_id):
                                exec_fault = "OBJECT_DROPPED"
                                break

            # Handle immediate hardware/sensor T4 faults (never retry blindly!)
            if exec_fault in ("CAMERA_FREEZE", "DEAD_GRIPPER"):
                trace.final_mode = "ABORT_FAULT"
                trace.fault = "camera_freeze" if exec_fault == "CAMERA_FREEZE" else "dead_gripper"
                trace.failures_detected.append(exec_fault)
                trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": "ABORT_FAULT", "msg": f"Halted on hardware/sensor fault: {trace.fault}"})
                break

            # Handle immediate safety stops
            if exec_fault in ("ESTOP", "CANCELLED", "SAFE_PAUSE_HUMAN", "TIMEOUT"):
                trace.final_mode = exec_fault if exec_fault in ("ESTOP", "SAFE_PAUSE_HUMAN") else "SAFE_STOP"
                if exec_fault in ("ESTOP", "SAFE_PAUSE_HUMAN", "CANCELLED"):
                    trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": trace.final_mode, "msg": f"Halted due to {exec_fault}"})
                break

            # --- VERIFY (strictly post-release & settled via SafeExecutionBoundary!) ---
            if exec_fault is None:
                if cam_only:
                    sg_a = boundary.settle_guarded(25)
                    if sg_a["halted"]:
                        trace.final_mode = "ESTOP" if (self.safety.estop_event.is_set() or self.safety.e_stop_latched) else "SAFE_STOP"
                        trace.human_interventions += 1
                        trace.timeline.append({"step": step_idx, "mode": trace.final_mode, "msg": "Halted during post-release settle"})
                        break
                    step_idx, post_halt = self._clear_camera_view(
                        boundary,
                        obj_id,
                        is_fragile,
                        step_idx,
                        mid_step_disturbance,
                        trace,
                        proprioceptive_only=True,
                        observed_obstacle_xyz=obs_xyz,
                    )
                    if post_halt is not None:
                        trace.final_mode = "ESTOP" if post_halt == "ESTOP_ACTIVE" else (post_halt if post_halt == "SAFE_PAUSE_HUMAN" else "SAFE_STOP")
                        trace.human_interventions += 1
                        trace.timeline.append({"step": step_idx, "mode": trace.final_mode, "msg": f"Halted clearing view for post-release verify: {post_halt}"})
                        break
                    sg_b = boundary.settle_guarded(15)
                    if sg_b["halted"]:
                        trace.final_mode = "ESTOP" if (self.safety.estop_event.is_set() or self.safety.e_stop_latched) else "SAFE_STOP"
                        trace.human_interventions += 1
                        trace.timeline.append({"step": step_idx, "mode": trace.final_mode, "msg": "Halted during post-retreat settle"})
                        break
                    post_obs = self.observe(observation_mode, pixel_noise_std=pixel_noise_std, occlusion_rect=occlusion_rect)
                    if _check_camera_freeze(post_obs):
                        trace.final_mode = "ABORT_FAULT"
                        trace.fault = "camera_freeze"
                        trace.failures_detected.append("CAMERA_FREEZE")
                        trace.human_interventions += 1
                        trace.timeline.append({"step": step_idx, "mode": "ABORT_FAULT", "msg": "Camera stream frozen on post-release check"})
                        break
                    verdict = self._verify_camera_placement(post_obs, obj_id, target_tray, tray_pos, obj_dims)
                else:
                    sg = boundary.settle_guarded(40)
                    if sg["halted"]:
                        trace.final_mode = "ESTOP" if (self.safety.estop_event.is_set() or self.safety.e_stop_latched) else "SAFE_STOP"
                        trace.human_interventions += 1
                        trace.timeline.append({"step": step_idx, "mode": trace.final_mode, "msg": "Halted during post-release settle"})
                        break
                    verdict = self._verify_privileged_placement(obj_id, target_tray)

                trace.final_verdict = verdict
                if verdict["passed"]:
                    trace.passed = True
                    trace.final_mode = "SUCCESS"
                    trace.timeline.append({"step": step_idx, "mode": "SUCCESS", "msg": f"Verified {obj_id} inside {target_tray} ({verdict['dist_to_center_cm']} cm)"})
                    # Record successful recovery outcome to Failure Memory!
                    if record_to_memory and self.memory is not None and last_recovery_rec is not None:
                        self.memory.record(
                            skill_id=skill.skill_id,
                            object_type=obj_id,
                            failure_category=last_recovery_rec["failure_category"],
                            env_context=env_ctx,
                            observable_evidence=last_recovery_rec["evidence"],
                            recovery_action=last_recovery_rec["action"],
                            param_adjustments=last_recovery_rec["patch"],
                            recovery_outcome=True,
                            confidence=0.90,
                        )
                    break
                else:
                    # Diagnose why post-release verification failed (zero privileged reads in camera mode!)
                    if cam_only:
                        v_pos = verdict.get("obj_pos")
                        if v_pos is not None and math.hypot(float(v_pos[0]) - float(obj_pos[0]), float(v_pos[1]) - float(obj_pos[1])) < 0.04:
                            exec_fault = "GRASP_MISSED"
                        else:
                            exec_fault = "OBJECT_DROPPED"
                    else:
                        o_end, _ = self.env.get_object_pose(obj_id)
                        if math.hypot(o_end[0] - obj_pos[0], o_end[1] - obj_pos[1]) < 0.04:
                            exec_fault = "GRASP_MISSED"
                        else:
                            exec_fault = "OBJECT_DROPPED"

            # --- DIAGNOSE & RECOVER ---
            if record_to_memory and self.memory is not None and last_recovery_rec is not None:
                # Previous recovery attempt did not succeed
                self.memory.record(
                    skill_id=skill.skill_id,
                    object_type=obj_id,
                    failure_category=last_recovery_rec["failure_category"],
                    env_context=env_ctx,
                    observable_evidence=last_recovery_rec["evidence"],
                    recovery_action=last_recovery_rec["action"],
                    param_adjustments=last_recovery_rec["patch"],
                    recovery_outcome=False,
                    confidence=0.80,
                )
                last_recovery_rec = None

            trace.failures_detected.append(exec_fault)
            if not enable_recovery or retries_used >= eff_max_retries:
                trace.final_mode = "SAFE_STOP"
                if retries_used >= eff_max_retries:
                    trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": "SAFE_STOP", "msg": f"Unrecovered fault: {exec_fault} (retries={retries_used})"})
                break

            strat_info = self._choose_recovery(exec_fault, obj_id, env_ctx, retries_used, memory_mode)
            retries_used += 1
            trace.retries_used = retries_used
            last_failure_cat = exec_fault
            patch = strat_info["param_adjustments"]
            for k, v in patch.items():
                param_patch[k] = v

            last_recovery_rec = {
                "failure_category": exec_fault,
                "action": strat_info["recovery_action"],
                "patch": dict(patch),
                "evidence": {"step": step_idx, "retry": retries_used, "peak_force_n": round(global_peak_f, 2)},
            }
            trace.recovery_events.append({
                "retry": retries_used,
                "failure": exec_fault,
                "action": strat_info["recovery_action"],
                "source": strat_info["source"],
                "patch": patch,
            })
            trace.timeline.append({
                "step": step_idx,
                "mode": "RECOVER",
                "msg": f"{exec_fault} -> {strat_info['recovery_action']} ({strat_info['source']})",
            })

            # Safe retreat before next recovery cycle (keep gripper closed if holding; side vantage if empty so overhead_cam is unobstructed!)
            cur_p = self.env.get_eef_pos()
            retract_z = min(max(cur_p[2] + 0.08, 0.22), 0.30)
            holding_now = self._is_grasped(obj_id, observation_mode)
            keep_closed = holding_now and exec_fault in ("TARGET_MOVED", "OBSTACLE_DETECTED")
            ret_grip = skill.gripper_grasp_cmd if keep_closed else -1.0
            ret_target = (
                np.array([min(float(cur_p[0]), -0.04), float(cur_p[1]) * 0.35, retract_z], dtype=np.float64)
                if keep_closed
                else CLEAR_VIEW_POS.copy()
            )
            # With an item in the jaws, lift at the carry speed and keep the angle: a quick jerk throws the item out.
            ret_steps = self._segment_steps("TRANSPORT", 4, cur_p, ret_target) if keep_closed else 10
            ret_yaw = self.env.get_eef_yaw() if keep_closed else 0.0
            ret_halt2: str | None = None
            for rk in range(1, ret_steps + 1):
                if mid_step_disturbance is not None:
                    d_ev = mid_step_disturbance(step_idx, self.env)
                    if d_ev is not None:
                        trace.timeline.append({"step": step_idx, "mode": "DISTURBANCE", "msg": str(d_ev)})
                ra = rk / ret_steps
                want_p = (1.0 - ra) * cur_p + ra * ret_target
                res_ret = boundary.step_guarded(
                    step_idx=step_idx,
                    desired_xyz=want_p,
                    desired_yaw=ret_yaw,
                    desired_grip=ret_grip,
                    obj_id=obj_id,
                    target_tray_xy=(float(tray_pos[0]), float(tray_pos[1])),
                    object_is_fragile=is_fragile,
                    retries_used=retries_used,
                    allow_release_override=not holding_now,
                    substeps=10,
                    grip_force_scale=param_patch["grip_force_scale"],
                    stage="RECOVER_RETREAT",
                    path_name="recovery_retreat",
                    observed_obstacle_xyz=obs_xyz,
                    proprioceptive_only=cam_only,
                )
                if res_ret["halted"]:
                    ret_halt2 = res_ret["status"]
                    break
                step_idx += 1
            if ret_halt2 is not None:
                trace.final_mode = "ESTOP" if ret_halt2 == "ESTOP_ACTIVE" else (ret_halt2 if ret_halt2 == "SAFE_PAUSE_HUMAN" else "SAFE_STOP")
                trace.human_interventions += 1
                trace.timeline.append({"step": step_idx, "mode": trace.final_mode, "msg": f"Halted during recovery retreat: {ret_halt2}"})
                break

        trace.total_steps = step_idx
        trace.commands_executed = boundary.executed_commands_count
        trace.commands_after_estop = boundary.commands_after_estop
        trace.estop_observed_step = self.safety.estop_observed_step
        trace.peak_force_n = max(global_peak_f, boundary.peak_force_n)
        trace.peak_transient_force_n = boundary.peak_transient_force_n
        trace.peak_rolling_10ms_force_n = boundary.peak_rolling_10ms_force_n
        trace.obstacle_collisions = max(obstacle_cols, boundary.obstacle_collisions)
        trace.safety_violations = self.safety.violations_count
        trace.safety_interventions = self.safety.interventions_count
        trace.elapsed_sec = time.monotonic() - t0
        trace.mean_inference_ms = float(np.mean(inference_ms_samples)) if inference_ms_samples else 0.0
        if (
            not trace.final_verdict
            and trace.target_tray_used is not None
            and trace.final_mode not in ("SAFE_PAUSE_HUMAN", "ESTOP", "ABORT_FAULT")
            and not self.safety.is_stopped_or_cancelled()
            and not self.safety.human_zone_event.is_set()
        ):
            if cam_only:
                trace.final_verdict = {
                    "passed": False,
                    "verification_source": "RGB_CAMERA_PERCEPTION",
                    "obj_id": obj_id,
                    "target_tray_id": trace.target_tray_used,
                }
            else:
                sg2 = boundary.settle_guarded(10)
                if not sg2["halted"]:
                    trace.final_verdict = self._verify_privileged_placement(obj_id, trace.target_tray_used)
        return trace

    def step_aside(self, on_step: Callable[[], None]) -> None:
        """After a finished run, move the empty gripper aside so the camera sees the item and its tray again."""
        trace = ExecutionTrace(False, "IDLE", "", "", "", 0, 0)  # not part of the run that was just reported
        self._clear_camera_view(
            SafeExecutionBoundary(self.env, self.safety),
            "",
            False,
            0,
            lambda _i, _env: on_step(),
            trace,
            proprioceptive_only=True,
        )

    def _clear_camera_view(
        self,
        boundary: SafeExecutionBoundary,
        obj_id: str,
        is_fragile: bool,
        step_idx: int,
        mid_step_disturbance: Callable[[int, Any], dict[str, Any] | None] | None,
        trace: ExecutionTrace,
        *,
        proprioceptive_only: bool = False,
        observed_obstacle_xyz: np.ndarray | None = None,
    ) -> tuple[int, str | None]:
        """Move the empty gripper out of the overhead camera's view. Returns (next step, halt status or None)."""
        start = self.env.get_eef_pos()
        n = max(10, math.ceil(float(np.linalg.norm(CLEAR_VIEW_POS - start)) / (CLEAR_VIEW_SPEED_MPS * CONTROL_TICK_S)))
        for k in range(1, n + 1):
            if mid_step_disturbance is not None:
                d_ev = mid_step_disturbance(step_idx, self.env)
                if d_ev is not None:
                    trace.timeline.append({"step": step_idx, "mode": "DISTURBANCE", "msg": str(d_ev)})
            a = k / n
            res = boundary.step_guarded(
                step_idx=step_idx,
                desired_xyz=(1.0 - a) * start + a * CLEAR_VIEW_POS,
                desired_yaw=0.0,
                desired_grip=-1.0,
                obj_id=obj_id,
                object_is_fragile=is_fragile,
                retries_used=0,
                allow_release_override=False,
                substeps=10,
                stage="CLEAR_VIEW",
                path_name="clear_camera_view",
                observed_obstacle_xyz=observed_obstacle_xyz,
                proprioceptive_only=proprioceptive_only,
            )
            if res["halted"]:
                return step_idx, str(res["status"])
            step_idx += 1
        trace.timeline.append({"step": step_idx, "mode": "OBSERVE", "msg": "Moved arm out of camera view before first look"})
        return step_idx, None

    def _choose_recovery(
        self,
        failure_category: str,
        obj_id: str,
        env_ctx: dict[str, Any],
        retry_idx: int,
        memory_mode: MemoryMode,
    ) -> dict[str, Any]:
        if self.memory is not None:
            return self.memory.retrieve_recovery_strategy(
                failure_category=failure_category,
                object_type=obj_id,
                env_context=env_ctx,
                retry_idx=retry_idx,
                memory_mode=memory_mode,
            )
        # Fallback if no memory store attached: still respect category-specific safe candidates (e.g. FORCE_LIMIT retracts!)
        candidates = RECOVERY_CANDIDATES.get(
            failure_category,
            [("re_localize_and_retry", {"grasp_z_offset_m": -0.004, "grip_force_scale": 1.10, "approach_speed_scale": 0.72, "lift_clearance_extra_m": 0.04})],
        )
        c_idx = min(max(0, int(retry_idx)), len(candidates) - 1)
        act_name, raw_patch = candidates[c_idx]
        return {
            "memory_mode": "none",
            "recovery_action": act_name,
            "param_adjustments": clamp_param_patch(raw_patch),
            "source": "no_store_default",
        }

    def _run_raw_replay(
        self,
        skill: ObjectCentricSkill,
        obj_id: str,
        target_tray_override: str | None,
        observation_mode: ObservationMode,
        mid_step_disturbance: Callable[[int, Any], dict[str, Any] | None] | None,
        on_step_callback: Callable[[int, str, dict[str, Any]], None] | None,
        trace: ExecutionTrace,
        t0: float,
        boundary: SafeExecutionBoundary,
        is_fragile: bool,
    ) -> ExecutionTrace:
        """Open-loop absolute world-coordinate replay routed through unified SafeExecutionBoundary (fixes I1!)."""
        cam_only = observation_mode == "RGB_CAMERA_PERCEPTION"
        target_tray = target_tray_override or skill.primary_tray_id
        trace.target_tray_used = target_tray
        traj = skill.raw_world_trajectory
        tray_xy = None
        fallback_tray_pos = np.asarray(skill.raw_demo_tray_xyz, dtype=np.float64)
        if not cam_only and target_tray and target_tray in getattr(self.env, "trays_meta", {}):
            tpos = self.env.trays_meta[target_tray]["pos"]
            tray_xy = (float(tpos[0]), float(tpos[1]))
            fallback_tray_pos = np.asarray(tpos, dtype=np.float64)
        elif cam_only and len(skill.raw_demo_tray_xyz) >= 2:
            tray_xy = (float(skill.raw_demo_tray_xyz[0]), float(skill.raw_demo_tray_xyz[1]))
        peak_f = 0.0
        obs_cols = 0
        steps_ran = 0
        halted_status: str | None = None
        for idx, pt in enumerate(traj):
            if mid_step_disturbance is not None:
                d_ev = mid_step_disturbance(idx, self.env)
                if d_ev is not None:
                    trace.timeline.append({"step": idx, "mode": "DISTURBANCE", "msg": str(d_ev)})
            res = boundary.step_guarded(
                step_idx=idx,
                desired_xyz=np.asarray(pt[:3], dtype=np.float64),
                desired_yaw=float(pt[3]),
                desired_grip=float(pt[4]),
                obj_id=obj_id,
                target_tray_xy=tray_xy,
                object_is_fragile=is_fragile,
                retries_used=0,
                allow_release_override=True,
                substeps=10,
                stage="RAW_REPLAY",
                path_name="raw_replay",
                observed_obstacle_xyz=None,
                proprioceptive_only=cam_only,
            )
            if res["halted"]:
                halted_status = res["status"]
                break
            info = res["step_info"]
            steps_ran += 1
            peak_f = max(peak_f, float(info["forces"]["peak_n"]))
            if float(info["forces"]["hand_obstacle_n"]) > 1.5:
                obs_cols += 1
            if on_step_callback is not None and idx % 3 == 0:
                on_step_callback(idx, "RAW_REPLAY", {"status": res["status"], "peak_force_n": peak_f})

        trace.total_steps = steps_ran
        trace.commands_executed = boundary.executed_commands_count
        trace.commands_after_estop = boundary.commands_after_estop
        trace.estop_observed_step = self.safety.estop_observed_step
        trace.peak_force_n = max(peak_f, boundary.peak_force_n)
        trace.peak_transient_force_n = boundary.peak_transient_force_n
        trace.peak_rolling_10ms_force_n = boundary.peak_rolling_10ms_force_n
        trace.obstacle_collisions = max(obs_cols, boundary.obstacle_collisions)
        trace.safety_violations = self.safety.violations_count
        trace.safety_interventions = self.safety.interventions_count

        if halted_status is not None:
            trace.passed = False
            trace.final_mode = "ESTOP" if halted_status == "ESTOP_ACTIVE" else (halted_status if halted_status == "SAFE_PAUSE_HUMAN" else "SAFE_STOP")
            trace.human_interventions += 1
            trace.timeline.append({"step": steps_ran, "mode": trace.final_mode, "msg": f"raw_replay halted by safety boundary: {halted_status}"})
            trace.elapsed_sec = time.monotonic() - t0
            return trace

        if target_tray:
            sg_raw = boundary.settle_guarded(40)
            if sg_raw["halted"]:
                trace.passed = False
                trace.final_mode = "ESTOP" if (self.safety.estop_event.is_set() or self.safety.e_stop_latched) else "SAFE_STOP"
                trace.human_interventions += 1
                trace.elapsed_sec = time.monotonic() - t0
                return trace
            if cam_only:
                steps_ran, post_halt = self._clear_camera_view(
                    boundary, obj_id, is_fragile, steps_ran, None, trace, proprioceptive_only=True
                )
                if post_halt is not None:
                    trace.passed = False
                    trace.final_mode = "ESTOP" if post_halt == "ESTOP_ACTIVE" else (post_halt if post_halt == "SAFE_PAUSE_HUMAN" else "SAFE_STOP")
                    trace.human_interventions += 1
                    trace.elapsed_sec = time.monotonic() - t0
                    return trace
                post_obs = self.observe("RGB_CAMERA_PERCEPTION")
                verdict = self._verify_camera_placement(
                    post_obs,
                    obj_id,
                    target_tray,
                    fallback_tray_pos,
                    np.asarray(skill.object_dims_ref, dtype=np.float64),
                )
                trace.final_verdict = verdict
                trace.passed = bool(verdict["passed"])
            elif target_tray in getattr(self.env, "trays_meta", {}):
                verdict = self._verify_privileged_placement(obj_id, target_tray)
                trace.final_verdict = verdict
                trace.passed = bool(verdict["passed"])
        trace.final_mode = "SUCCESS" if trace.passed else "SAFE_STOP"
        trace.elapsed_sec = time.monotonic() - t0
        return trace
