"""
V-Mimic v10.0 — Deterministic Runtime Safety Monitor (Zero LLM Dependency)
---------------------------------------------------------------------------
Enforces hard physical & supervisory safety invariants independently of any LLM,
VLM, or learned policy output:
  1. Workspace boundary clamping (tabletop safe box).
  2. Velocity / per-step delta clamping.
  3. Contact force ceiling (soft warning + compliant backoff; hard retract).
  4. Human restricted handover zone intrusion -> SAFE_PAUSE_HUMAN + retract.
  5. Invalid mid-air object release blocking (unless E-stop or inside target tray).
  6. Obstacle proximity slowdown / collision risk flag.
  7. Execution timeout & retry bound enforcement.
  8. Latched Emergency Stop (E-stop).
"""

from __future__ import annotations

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
]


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
    max_retries: int = 3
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
    """Independent deterministic safety shield wrapping low-level EEF commands."""

    def __init__(self, config: SafetyConfig | None = None) -> None:
        self.cfg = config or SafetyConfig()
        self.e_stop_latched: bool = False
        self.human_pause_active: bool = False
        self.audit_log: list[SafetyEvent] = []
        self.violations_count: int = 0
        self.interventions_count: int = 0
        self.clamps_count: int = 0
        self.force_limit_override_n: float | None = None

    def reset(self) -> None:
        self.human_pause_active = False
        self.audit_log.clear()
        self.violations_count = 0
        self.interventions_count = 0
        self.clamps_count = 0
        self.force_limit_override_n = None
        # Note: e_stop_latched intentionally persists until explicitly cleared!

    def trigger_estop(self, reason: str = "Manual operator E-stop") -> None:
        self.e_stop_latched = True
        self.interventions_count += 1
        self._log("ESTOP_ACTIVE", "CRITICAL", reason, -1, {"latched": True})

    def clear_estop(self) -> None:
        self.e_stop_latched = False
        self._log("OK", "INFO", "E-stop cleared by operator", -1, {"latched": False})

    def set_object_force_limit(self, limit_n: float | None) -> None:
        if limit_n is None:
            self.force_limit_override_n = None
        else:
            # Never allow an LLM or demo to raise the hard ceiling!
            self.force_limit_override_n = float(min(max(limit_n, 6.0), self.cfg.hard_force_limit_n))

    def _log(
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

        # 1. E-STOP dominates every other state
        if self.e_stop_latched:
            hold = cur.copy()
            hold[2] = max(cur[2], self.cfg.safe_retract_z_m)
            # Freeze gripper state (do not drop held object unexpectedly during estop)
            safe_grip = 1.0 if object_grasped else grip
            self._log("ESTOP_ACTIVE", "CRITICAL", "Command blocked by latched E-stop", step_idx)
            return cur.copy(), float(current_yaw), safe_grip, "ESTOP_ACTIVE"

        # 2. Retry bound & timeout checks
        if retries_used > self.cfg.max_retries:
            self.interventions_count += 1
            self._log(
                "SAFE_STOP_RETRIES",
                "CRITICAL",
                f"Retry bound exceeded ({retries_used} > {self.cfg.max_retries})",
                step_idx,
            )
            retract = cur.copy()
            retract[2] = min(max(cur[2] + 0.02, self.cfg.safe_retract_z_m), self.cfg.ws_max_xyz[2])
            return retract, float(current_yaw), (1.0 if object_grasped else -1.0), "SAFE_STOP_RETRIES"

        if step_idx >= self.cfg.max_steps:
            self.interventions_count += 1
            self._log("SAFE_STOP_TIMEOUT", "CRITICAL", f"Execution timeout ({step_idx} >= {self.cfg.max_steps})", step_idx)
            retract = cur.copy()
            retract[2] = min(max(cur[2] + 0.02, self.cfg.safe_retract_z_m), self.cfg.ws_max_xyz[2])
            return retract, float(current_yaw), (1.0 if object_grasped else -1.0), "SAFE_STOP_TIMEOUT"

        # 3. Human presence in restricted zone -> immediate vertical retract & horizontal freeze
        if human_hand_in_zone:
            if not self.human_pause_active:
                self.interventions_count += 1
                self._log(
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
        self.human_pause_active = False

        # 4. Hard contact force ceiling (independent of LLM)
        eff_hard = self.cfg.hard_force_limit_n
        if object_is_fragile:
            eff_hard = min(eff_hard, self.cfg.fragile_force_limit_n * 1.45)
        if self.force_limit_override_n is not None:
            eff_hard = min(eff_hard, self.force_limit_override_n * 1.35)
        eff_soft = min(
            self.cfg.soft_force_limit_n,
            self.cfg.fragile_force_limit_n if object_is_fragile else self.cfg.soft_force_limit_n,
        )
        if self.force_limit_override_n is not None:
            eff_soft = min(eff_soft, self.force_limit_override_n)

        if contact_force_n > eff_hard:
            self.interventions_count += 1
            self.violations_count += 1
            self._log(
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
            # Smooth compliant slowdown during excessive soft force (avoid abrupt jerk that drops held items)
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
            self.clamps_count += 1
            if status == "OK":
                status = "WARNING_CLAMPED"
            self._log(
                "WARNING_CLAMPED",
                "WARN",
                "Desired EEF target clamped to workspace safety box",
                step_idx,
                {"desired": [round(float(v), 4) for v in des], "clamped": [round(float(v), 4) for v in clamped]},
            )
            des = clamped

        # 6. Obstacle proximity check
        if obstacle_xyz is not None:
            obs_p = np.asarray(obstacle_xyz, dtype=np.float64)
            d_obs = float(np.linalg.norm(des[:2] - obs_p[:2]))
            z_clear = des[2] >= (obs_p[2] + 0.065)
            if not z_clear and d_obs < self.cfg.obstacle_stop_dist_m:
                status = "WARNING_OBSTACLE"
                self.interventions_count += 1
                # Force upward climb rather than plowing into obstacle
                des = cur.copy()
                des[2] = min(max(cur[2] + 0.025, obs_p[2] + 0.095), self.cfg.ws_max_xyz[2])
                self._log(
                    "WARNING_OBSTACLE",
                    "WARN",
                    f"Obstacle collision risk (dist={d_obs*100:.1f}cm); redirecting vertically",
                    step_idx,
                )
            elif not z_clear and d_obs < self.cfg.obstacle_warn_dist_m:
                des = cur + 0.55 * (des - cur)
                if status == "OK":
                    status = "WARNING_OBSTACLE"

        # 7. Step-delta velocity clamp
        delta = des - cur
        dist = float(np.linalg.norm(delta))
        if dist > self.cfg.max_step_delta_m:
            des = cur + delta * (self.cfg.max_step_delta_m / max(dist, 1e-8))
        dyaw = float(yaw - current_yaw)
        if abs(dyaw) > self.cfg.max_step_yaw_rad:
            yaw = float(current_yaw + np.sign(dyaw) * self.cfg.max_step_yaw_rad)

        # 8. Invalid mid-air release prevention
        if object_grasped and grip < 0.0 and not allow_release_override:
            inside_tray = False
            if target_tray_xy is not None:
                d_tray = float(np.linalg.norm(cur[:2] - np.asarray(target_tray_xy, dtype=np.float64)))
                inside_tray = d_tray <= self.cfg.tray_release_radius_m
            low_enough = cur[2] <= self.cfg.max_release_height_m
            if not (inside_tray and low_enough):
                grip = 1.0  # block release!
                self.interventions_count += 1
                status = "INTERVENTION_RELEASE_BLOCKED"
                self._log(
                    "INTERVENTION_RELEASE_BLOCKED",
                    "WARN",
                    "Blocked unsafe mid-air object release outside target tray zone",
                    step_idx,
                    {"inside_tray": inside_tray, "height_m": round(float(cur[2]), 3)},
                )

        return des, yaw, grip, status

    def summary(self) -> dict[str, Any]:
        return {
            "e_stop_latched": self.e_stop_latched,
            "human_pause_active": self.human_pause_active,
            "violations_count": self.violations_count,
            "interventions_count": self.interventions_count,
            "clamps_count": self.clamps_count,
            "recent_events": [e.to_dict() for e in self.audit_log[-15:]],
        }
