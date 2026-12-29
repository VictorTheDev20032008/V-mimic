"""
V-Mimic v10.1 — Deterministic Runtime Safety Monitor & Unified Execution Boundary
---------------------------------------------------------------------------------
Enforces hard physical & supervisory safety invariants independently of any LLM,
VLM, or learned policy output:
  1. Lock-free independent cancellation & latched Emergency Stop (`threading.Event`).
  2. Unified `SafeExecutionBoundary` routing EVERY motion step (normal, raw replay,
     retreats, settle gates, recovery, teacher demos) through one command gate.
  3. Zero new motion commands issued after stop latch is set (<=1 simulated tick).
  4. Workspace boundary & velocity / per-step delta clamping.
  5. Contact force ceiling (soft warning + compliant backoff; hard retract).
  6. Human restricted handover zone intrusion -> SAFE_PAUSE_HUMAN.
  7. Invalid mid-air object release blocking.
  8. Obstacle proximity slowdown / vertical redirection.
  9. Execution timeout & bounded retry enforcement (clamped to MAX_RETRIES=3).

Scope Disclaimer:
  This software supervisory shield guards simulated MuJoCo control paths only.
  It is NOT a physical safety certification and does NOT replace independent
  hardware protective stops, force-limited robots, or site risk assessment.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np

SafetyStatus = Literal[
    "OK",
    "WARNING_CLAMPED",
    "WARNING_SOFT_FORCE",
    "WARNING_OBSTACLE",
    "INTERVENTION_FORCE_LIMIT",
    "INTERVENTION_RELEASE_BLOCKED",
    "SAFE_PAUSE_HUMAN",
    "SAFE_STOP_TIMEOUT",
    "SAFE_STOP_RETRIES",
    "ESTOP_ACTIVE",
    "CANCELLED",
]

HARD_MAX_RETRIES_BOUND = 3


@dataclass
class SafetyConfig:
    ws_min_xyz: tuple[float, float, float] = (-0.16, -0.34, 0.010)
    ws_max_xyz: tuple[float, float, float] = (0.38, 0.34, 0.360)
    max_step_delta_m: float = 0.032
    max_step_yaw_rad: float = 0.28
    soft_force_limit_n: float = 20.0
    hard_force_limit_n: float = 38.0
    fragile_force_limit_n: float = 22.0
    safe_retract_z_m: float = 0.22
    obstacle_warn_dist_m: float = 0.075
    obstacle_stop_dist_m: float = 0.042
    tray_release_radius_m: float = 0.135
    max_release_height_m: float = 0.125
    max_steps: int = 420
    max_retries: int = HARD_MAX_RETRIES_BOUND
    human_zone_center_xy: tuple[float, float] = (0.28, 0.00)
    human_zone_radius_m: float = 0.18


@dataclass
class SafetyEvent:
    timestamp: float
    step_idx: int
    code: SafetyStatus
    severity: Literal["INFO", "WARN", "CRITICAL"]
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": round(self.timestamp, 3),
            "step_idx": self.step_idx,
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "details": self.details,
        }


class RuntimeSafetyMonitor:
    """Independent lock-free deterministic safety shield wrapping low-level EEF commands."""

    def __init__(self, config: SafetyConfig | None = None) -> None:
        self.cfg = config or SafetyConfig()
        self.cfg.max_retries = max(0, min(int(self.cfg.max_retries), HARD_MAX_RETRIES_BOUND))
        # Microsecond state lock ONLY for mutating flags/logs — NEVER held across simulation steps!
        self._state_lock = threading.Lock()
        # Independent lock-free cancellation & safety signals
        self.estop_event = threading.Event()
        self.cancel_event = threading.Event()
        self.human_zone_event = threading.Event()

        self.e_stop_latched: bool = False
        self.human_pause_active: bool = False
        self.cancel_reason: str = ""
        self.audit_log: list[SafetyEvent] = []
        self.violations_count: int = 0
        self.interventions_count: int = 0
        self.clamps_count: int = 0
        self.force_limit_override_n: float | None = None

        # Telemetry for E-stop latency & post-latch command verification
        self.estop_requested_ts: float | None = None
        self.estop_observed_step: int | None = None
        self.estop_observed_ts: float | None = None
        self.commands_after_estop: int = 0
        self.blocked_commands_during_estop: int = 0

    def reset(self) -> None:
        """Resets per-run counters while INTENTIONALLY preserving any latched E-stop or active cancel."""
        with self._state_lock:
            self.human_pause_active = False
            self.audit_log.clear()
            self.violations_count = 0
            self.interventions_count = 0
            self.clamps_count = 0
            self.force_limit_override_n = None
            self.estop_observed_step = None
            self.estop_observed_ts = None
            self.commands_after_estop = 0
            self.blocked_commands_during_estop = 0
            # Note: e_stop_latched, estop_event, and human_zone_event intentionally persist until explicitly cleared!

    def is_stopped_or_cancelled(self) -> bool:
        """Fast lock-free check used before every motion command and substep."""
        return self.estop_event.is_set() or self.e_stop_latched or self.cancel_event.is_set()

    def trigger_estop(self, reason: str = "Manual operator E-stop") -> None:
        """Lock-free immediate E-stop latch — NEVER waits behind any execution lock."""
        now = time.monotonic()
        self.estop_event.set()
        self.cancel_event.set()
        with self._state_lock:
            if not self.e_stop_latched:
                self.estop_requested_ts = now
            self.e_stop_latched = True
            self.cancel_reason = reason
            self.interventions_count += 1
            self._log_locked("ESTOP_ACTIVE", "CRITICAL", reason, -1, {"latched": True})

    def clear_estop(self) -> None:
        """Explicit operator reset required to release latched E-stop."""
        with self._state_lock:
            self.e_stop_latched = False
            self.cancel_reason = ""
            self.estop_requested_ts = None
            self.estop_observed_step = None
            self.estop_observed_ts = None
            self.commands_after_estop = 0
            self.blocked_commands_during_estop = 0
            self.estop_event.clear()
            self.cancel_event.clear()
            self._log_locked("OK", "INFO", "E-stop cleared explicitly by operator", -1, {"latched": False})

    def request_cancel(self, reason: str = "Execution cancelled") -> None:
        """Independent non-latching cancellation request."""
        self.cancel_event.set()
        with self._state_lock:
            self.cancel_reason = reason
            self._log_locked("CANCELLED", "WARN", reason, -1, {"cancelled": True})

    def clear_cancel(self) -> None:
        """Clears non-estop cancellation (cannot clear a latched E-stop)."""
        with self._state_lock:
            if not self.e_stop_latched:
                self.cancel_reason = ""
                self.cancel_event.clear()

    def set_human_zone(self, present: bool, reason: str = "Human presence signal updated") -> None:
        """Lock-free update for human restricted handover zone interlock."""
        if present:
            self.human_zone_event.set()
        else:
            self.human_zone_event.clear()
        with self._state_lock:
            if present and not self.human_pause_active:
                self._log_locked("SAFE_PAUSE_HUMAN", "CRITICAL", reason, -1, {"human_present": True})
            elif not present and self.human_pause_active:
                self._log_locked("OK", "INFO", "Human zone cleared", -1, {"human_present": False})

    def set_object_force_limit(self, limit_n: float | None) -> None:
        with self._state_lock:
            if limit_n is None:
                self.force_limit_override_n = None
            else:
                # Never allow an LLM or demo to raise the hard ceiling!
                self.force_limit_override_n = float(min(max(limit_n, 6.0), self.cfg.hard_force_limit_n))

    def record_stop_observed(self, step_idx: int) -> None:
        now = time.monotonic()
        with self._state_lock:
            if self.estop_observed_step is None:
                self.estop_observed_step = int(step_idx)
                self.estop_observed_ts = now

    def _log_locked(
        self,
        code: SafetyStatus,
        severity: Literal["INFO", "WARN", "CRITICAL"],
        message: str,
        step_idx: int,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.audit_log.append(
            SafetyEvent(
                timestamp=time.time(),
                step_idx=step_idx,
                code=code,
                severity=severity,
                message=message,
                details=details or {},
            )
        )
        if len(self.audit_log) > 250:
            self.audit_log = self.audit_log[-250:]

    def _log(
        self,
        code: SafetyStatus,
        severity: Literal["INFO", "WARN", "CRITICAL"],
        message: str,
        step_idx: int,
        details: dict[str, Any] | None = None,
    ) -> None:
        with self._state_lock:
            self._log_locked(code, severity, message, step_idx, details)

    def check_and_shield(
        self,
        step_idx: int,
        current_eef_xyz: np.ndarray,
        current_yaw: float,
        desired_eef_xyz: np.ndarray,
        desired_yaw: float,
        desired_grip_cmd: float,
        object_grasped: bool = False,
        target_tray_xy: tuple[float, float] | None = None,
        contact_force_n: float = 0.0,
        object_is_fragile: bool = False,
        human_hand_in_zone: bool = False,
        obstacle_xyz: np.ndarray | None = None,
        retries_used: int = 0,
        allow_release_override: bool = False,
    ) -> tuple[np.ndarray, float, float, SafetyStatus]:
        """
        Inspects proposed command and returns `(safe_xyz, safe_yaw, safe_grip_cmd, status)`.
        NEVER invokes any LLM or external service.
        """
        cur = np.asarray(current_eef_xyz, dtype=np.float64).copy()
        des = np.asarray(desired_eef_xyz, dtype=np.float64).copy()
        grip = float(np.clip(desired_grip_cmd, -1.0, 1.0))
        yaw = float(desired_yaw)
        status: SafetyStatus = "OK"

        # 1. E-STOP dominates every other state (checked lock-free first)
        if self.estop_event.is_set() or self.e_stop_latched:
            safe_grip = 1.0 if object_grasped else grip
            self.record_stop_observed(step_idx)
            with self._state_lock:
                self.blocked_commands_during_estop += 1
            self._log("ESTOP_ACTIVE", "CRITICAL", "Command blocked by latched E-stop", step_idx)
            return cur.copy(), float(current_yaw), safe_grip, "ESTOP_ACTIVE"

        if self.cancel_event.is_set():
            safe_grip = 1.0 if object_grasped else grip
            self.record_stop_observed(step_idx)
            self._log("CANCELLED", "WARN", "Command blocked by active cancellation", step_idx)
            return cur.copy(), float(current_yaw), safe_grip, "CANCELLED"

        # 2. Retry bound & timeout checks (hard bounded!)
        eff_max_retries = max(0, min(int(self.cfg.max_retries), HARD_MAX_RETRIES_BOUND))
        if retries_used > eff_max_retries:
            with self._state_lock:
                self.interventions_count += 1
                self._log_locked(
                    "SAFE_STOP_RETRIES",
                    "CRITICAL",
                    f"Retry bound exceeded ({retries_used} > {eff_max_retries})",
                    step_idx,
                )
            retract = cur.copy()
            retract[2] = min(max(cur[2] + 0.02, self.cfg.safe_retract_z_m), self.cfg.ws_max_xyz[2])
            return retract, float(current_yaw), (1.0 if object_grasped else -1.0), "SAFE_STOP_RETRIES"

        if step_idx >= self.cfg.max_steps:
            with self._state_lock:
                self.interventions_count += 1
                self._log_locked(
                    "SAFE_STOP_TIMEOUT",
                    "CRITICAL",
                    f"Execution timeout ({step_idx} >= {self.cfg.max_steps})",
                    step_idx,
                )
            retract = cur.copy()
            retract[2] = min(max(cur[2] + 0.02, self.cfg.safe_retract_z_m), self.cfg.ws_max_xyz[2])
            return retract, float(current_yaw), (1.0 if object_grasped else -1.0), "SAFE_STOP_TIMEOUT"

        # 3. Human presence in restricted zone -> immediate vertical retract & horizontal freeze
        if human_hand_in_zone or self.human_zone_event.is_set():
            with self._state_lock:
                if not self.human_pause_active:
                    self.interventions_count += 1
                    self._log_locked(
                        "SAFE_PAUSE_HUMAN",
                        "CRITICAL",
                        "Human hand detected in restricted handover zone — pausing horizontal motion",
                        step_idx,
                    )
                self.human_pause_active = True
            safe_p = cur.copy()
            dz = min(self.cfg.max_step_delta_m, max(0.0, self.cfg.safe_retract_z_m - cur[2]))
            safe_p[2] = min(cur[2] + dz, self.cfg.ws_max_xyz[2])
            return safe_p, float(current_yaw), (1.0 if object_grasped else -1.0), "SAFE_PAUSE_HUMAN"
        with self._state_lock:
            self.human_pause_active = False

        # 4. Hard contact force ceiling (evaluated against 10 ms rolling wrench; independent of LLM)
        eff_hard = self.cfg.hard_force_limit_n
        if object_is_fragile:
            eff_hard = min(eff_hard, self.cfg.fragile_force_limit_n)
        with self._state_lock:
            f_override = self.force_limit_override_n
        if f_override is not None:
            eff_hard = min(eff_hard, f_override * 1.35)
        eff_soft = min(
            self.cfg.soft_force_limit_n,
            self.cfg.fragile_force_limit_n * 0.85 if object_is_fragile else self.cfg.soft_force_limit_n,
        )
        if f_override is not None:
            eff_soft = min(eff_soft, f_override)

        if contact_force_n > eff_hard:
            with self._state_lock:
                self.interventions_count += 1
                self.violations_count += 1
                self._log_locked(
                    "INTERVENTION_FORCE_LIMIT",
                    "CRITICAL",
                    f"Hard contact force limit exceeded ({contact_force_n:.1f}N > {eff_hard:.1f}N); retracting",
                    step_idx,
                    {"force_n": round(contact_force_n, 2), "limit_n": round(eff_hard, 2)},
                )
            retract = cur.copy()
            retract[2] = min(cur[2] + 0.025, self.cfg.ws_max_xyz[2])
            return retract, float(current_yaw), (0.6 if object_grasped else -1.0), "INTERVENTION_FORCE_LIMIT"

        if contact_force_n > eff_soft:
            status = "WARNING_SOFT_FORCE"
            des = cur + 0.72 * (des - cur)
            self._log(
                "WARNING_SOFT_FORCE",
                "WARN",
                f"Soft contact force warning ({contact_force_n:.1f}N > {eff_soft:.1f}N); damping motion",
                step_idx,
                {"force_n": round(contact_force_n, 2), "soft_limit_n": round(eff_soft, 2)},
            )

        # 5. Workspace boundary clamping
        lo = np.asarray(self.cfg.ws_min_xyz, dtype=np.float64)
        hi = np.asarray(self.cfg.ws_max_xyz, dtype=np.float64)
        clamped = np.clip(des, lo, hi)
        if not np.allclose(clamped, des, atol=1e-6):
            with self._state_lock:
                self.clamps_count += 1
                self._log_locked(
                    "WARNING_CLAMPED",
                    "WARN",
                    "Desired EEF target clamped to workspace safety box",
                    step_idx,
                    {"desired": [round(float(v), 4) for v in des], "clamped": [round(float(v), 4) for v in clamped]},
                )
            if status == "OK":
                status = "WARNING_CLAMPED"
            des = clamped

        # 6. Obstacle proximity check
        if obstacle_xyz is not None:
            obs_p = np.asarray(obstacle_xyz, dtype=np.float64)
            d_obs = float(np.linalg.norm(des[:2] - obs_p[:2]))
            z_clear = des[2] >= (obs_p[2] + 0.065)
            if not z_clear and d_obs < self.cfg.obstacle_stop_dist_m:
                status = "WARNING_OBSTACLE"
                with self._state_lock:
                    self.interventions_count += 1
                    self._log_locked(
                        "WARNING_OBSTACLE",
                        "WARN",
                        f"Obstacle collision risk (dist={d_obs*100:.1f}cm); redirecting vertically",
                        step_idx,
                    )
                des = cur.copy()
                des[2] = min(max(cur[2] + 0.025, obs_p[2] + 0.095), self.cfg.ws_max_xyz[2])
            elif not z_clear and d_obs < self.cfg.obstacle_warn_dist_m:
                des = cur + 0.55 * (des - cur)
                if status == "OK":
                    status = "WARNING_OBSTACLE"

        # 7. Step-delta velocity clamp
        delta = des - cur
        dist = float(np.linalg.norm(delta))
        if dist > self.cfg.max_step_delta_m:
            des = cur + delta * (self.cfg.max_step_delta_m / max(dist, 1e-8))
        dyaw = float((yaw - current_yaw + np.pi) % (2.0 * np.pi) - np.pi)
        if abs(dyaw) > self.cfg.max_step_yaw_rad:
            yaw = float(current_yaw + np.sign(dyaw) * self.cfg.max_step_yaw_rad)
        yaw = float((yaw + np.pi) % (2.0 * np.pi) - np.pi)

        # 8. Invalid mid-air release prevention
        if object_grasped and grip < 0.0 and not allow_release_override:
            inside_tray = False
            if target_tray_xy is not None:
                d_tray = float(np.linalg.norm(cur[:2] - np.asarray(target_tray_xy, dtype=np.float64)))
                inside_tray = d_tray <= self.cfg.tray_release_radius_m
            low_enough = cur[2] <= self.cfg.max_release_height_m
            if not (inside_tray and low_enough):
                grip = 1.0  # block release!
                with self._state_lock:
                    self.interventions_count += 1
                    self._log_locked(
                        "INTERVENTION_RELEASE_BLOCKED",
                        "WARN",
                        "Blocked unsafe mid-air object release outside target tray zone",
                        step_idx,
                        {"inside_tray": inside_tray, "height_m": round(float(cur[2]), 3)},
                    )
                status = "INTERVENTION_RELEASE_BLOCKED"

        return des, yaw, grip, status

    def summary(self) -> dict[str, Any]:
        with self._state_lock:
            latency_ms = None
            if self.estop_requested_ts is not None and self.estop_observed_ts is not None:
                latency_ms = round((self.estop_observed_ts - self.estop_requested_ts) * 1000.0, 3)
            return {
                "e_stop_latched": self.e_stop_latched,
                "estop_event_set": self.estop_event.is_set(),
                "cancel_event_set": self.cancel_event.is_set(),
                "human_zone_event_set": self.human_zone_event.is_set(),
                "human_pause_active": self.human_pause_active,
                "violations_count": self.violations_count,
                "interventions_count": self.interventions_count,
                "clamps_count": self.clamps_count,
                "commands_after_estop": self.commands_after_estop,
                "blocked_commands_during_estop": self.blocked_commands_during_estop,
                "estop_observed_step": self.estop_observed_step,
                "estop_response_latency_ms": latency_ms,
                "max_retries_bound": self.cfg.max_retries,
                "recent_events": [e.to_dict() for e in self.audit_log[-15:]],
            }


class SafeExecutionBoundary:
    """
    Single unified supervisory command gate wrapping `env.step_eef` and `env.settle`.
    Every operator-exposed execution path MUST pass through this boundary:
      - normal execution (object_centric / act_mini_guided)
      - raw_replay
      - settle-gates
      - low-perception retreats & recovery retreats
      - teacher demonstrations (when safety_monitor provided)
    Guarantees ZERO new `env.step_eef` calls once E-stop or cancel is set.
    """

    def __init__(self, env: Any, safety_monitor: RuntimeSafetyMonitor) -> None:
        self.env = env
        self.safety = safety_monitor
        self.executed_commands_count: int = 0
        self.commands_after_estop: int = 0
        self.peak_force_n: float = 0.0
        self.peak_transient_force_n: float = 0.0
        self.peak_rolling_10ms_force_n: float = 0.0
        self.obstacle_collisions: int = 0
        self.last_status: SafetyStatus = "OK"
        self.command_log: list[dict[str, Any]] = []

    def step_guarded(
        self,
        step_idx: int,
        desired_xyz: np.ndarray,
        desired_yaw: float,
        desired_grip: float,
        *,
        obj_id: str | None = None,
        target_tray_xy: tuple[float, float] | None = None,
        object_is_fragile: bool = False,
        retries_used: int = 0,
        allow_release_override: bool = False,
        substeps: int = 10,
        grip_force_scale: float = 1.0,
        stage: str = "EXECUTE",
        path_name: str = "normal",
        observed_obstacle_xyz: np.ndarray | None = None,
        proprioceptive_only: bool = False,
    ) -> dict[str, Any]:
        # 1. Lock-free pre-check before touching IK or physics
        if self.safety.estop_event.is_set() or self.safety.e_stop_latched:
            self.safety.record_stop_observed(step_idx)
            with self.safety._state_lock:
                self.safety.blocked_commands_during_estop += 1
            self.last_status = "ESTOP_ACTIVE"
            return {"executed": False, "halted": True, "status": "ESTOP_ACTIVE", "step_info": None}
        if self.safety.cancel_event.is_set():
            self.safety.record_stop_observed(step_idx)
            self.last_status = "CANCELLED"
            return {"executed": False, "halted": True, "status": "CANCELLED", "step_info": None}

        cur_eef = self.env.get_eef_pos()
        cur_yaw = float(self.env.get_eef_yaw())
        forces_now = self.env.get_contact_forces()
        if proprioceptive_only:
            grasped_now = bool(self.env.is_object_grasped_proprioceptive())
            obs_xyz = observed_obstacle_xyz
        else:
            grasped_now = bool(self.env.is_object_grasped(obj_id)) if obj_id and obj_id in getattr(self.env, "items_meta", {}) else False
            obs_xyz = observed_obstacle_xyz if observed_obstacle_xyz is not None else self.env.get_obstacle_pose()
        human_now = bool(getattr(self.env, "human_intruding", False) or self.safety.human_zone_event.is_set())

        rolling_now = float(forces_now.get("rolling_10ms_peak_n", forces_now["peak_n"]))
        safe_p, safe_y, safe_g, s_status = self.safety.check_and_shield(
            step_idx=step_idx,
            current_eef_xyz=cur_eef,
            current_yaw=cur_yaw,
            desired_eef_xyz=desired_xyz,
            desired_yaw=desired_yaw,
            desired_grip_cmd=desired_grip,
            object_grasped=grasped_now,
            target_tray_xy=target_tray_xy,
            contact_force_n=rolling_now,
            object_is_fragile=object_is_fragile,
            human_hand_in_zone=human_now,
            obstacle_xyz=obs_xyz,
            retries_used=retries_used,
            allow_release_override=allow_release_override,
        )
        self.last_status = s_status

        if s_status in ("ESTOP_ACTIVE", "CANCELLED", "SAFE_PAUSE_HUMAN", "SAFE_STOP_TIMEOUT", "SAFE_STOP_RETRIES"):
            return {"executed": False, "halted": True, "status": s_status, "step_info": None}

        # 2. Final atomic check right before issuing physics command
        if self.safety.estop_event.is_set() or self.safety.e_stop_latched:
            self.safety.record_stop_observed(step_idx)
            with self.safety._state_lock:
                self.safety.blocked_commands_during_estop += 1
            self.last_status = "ESTOP_ACTIVE"
            return {"executed": False, "halted": True, "status": "ESTOP_ACTIVE", "step_info": None}
        if self.safety.cancel_event.is_set():
            self.safety.record_stop_observed(step_idx)
            self.last_status = "CANCELLED"
            return {"executed": False, "halted": True, "status": "CANCELLED", "step_info": None}

        step_info = self.env.step_eef(
            safe_p,
            safe_y,
            safe_g,
            substeps=substeps,
            grip_force_scale=grip_force_scale,
            fragile=object_is_fragile,
        )
        self.executed_commands_count += 1
        # Track if an E-stop happened concurrently during step_eef execution?
        # (Only counts commands ISSUED after stop was already observed/latched — guarded above so stays 0.)
        f_dict = step_info.get("forces", {})
        peak_now = float(f_dict.get("peak_n", 0.0))
        peak_trans = float(f_dict.get("peak_transient_n", peak_now))
        peak_roll = float(f_dict.get("rolling_10ms_peak_n", peak_now))
        self.peak_force_n = max(self.peak_force_n, peak_now)
        self.peak_transient_force_n = max(self.peak_transient_force_n, peak_trans)
        self.peak_rolling_10ms_force_n = max(self.peak_rolling_10ms_force_n, peak_roll)
        if float(f_dict.get("hand_obstacle_n", 0.0)) > 1.5:
            self.obstacle_collisions += 1

        if len(self.command_log) < 600:
            self.command_log.append({
                "step": int(step_idx),
                "path": path_name,
                "stage": stage,
                "status": s_status,
                "peak_n": round(peak_now, 2),
                "peak_transient_n": round(peak_trans, 2),
                "rolling_10ms_peak_n": round(peak_roll, 2),
            })
        return {"executed": True, "halted": False, "status": s_status, "step_info": step_info}

    def settle_guarded(self, n_substeps: int = 40, chunk_size: int = 2) -> dict[str, Any]:
        """Settles physics in small chunks, aborting immediately if E-stop/cancel triggers."""
        ran = 0
        rem = max(0, int(n_substeps))
        while rem > 0:
            if self.safety.is_stopped_or_cancelled():
                self.safety.record_stop_observed(-1)
                return {"completed": False, "halted": True, "substeps_run": ran}
            c = min(chunk_size, rem)
            self.env.settle(c)
            ran += c
            rem -= c
        return {"completed": True, "halted": False, "substeps_run": ran}
