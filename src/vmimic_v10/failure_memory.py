"""
V-Mimic v10.0 — Structured Failure Memory & Experience-Based Recovery Retrieval
-------------------------------------------------------------------------------
Records structured failure experiences (context, failure category, observable
evidence, recovery action, bounded parameter adjustments, outcome, confidence)
and retrieves historically successful recovery strategies for similar situations.

Explicitly supports `memory_mode`:
  - "none"      : Always use default first recovery action (no memory lookup).
  - "retrieved" : Retrieve best similar strategy via weighted context similarity
                  and bounded empirical success-rate scoring (Laplace smoothed).
  - "shuffled"  : Ablation baseline returning a mismatched failure-category entry
                  to prove retrieval content genuinely drives recovery gains.

Safety guarantee:
  All parameter adjustments retrieved from memory are strictly clamped inside
  predefined safe physical envelopes (no unsafe self-modification).
"""

from __future__ import annotations

import json
import os
import random
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_MEMORY_FILE = ROOT_DIR / "outputs" / "v10_vault" / "failure_memory.json"
MemoryMode = Literal["none", "retrieved", "shuffled"]

_MEM_LOCK = threading.Lock()

# Safe physical bounds for any adaptive parameter adjustment stored/retrieved
SAFE_PARAM_BOUNDS: dict[str, tuple[float, float]] = {
    "grasp_z_offset_m": (-0.014, 0.010),
    "grip_force_scale": (0.85, 1.35),
    "approach_speed_scale": (0.45, 1.00),
    "lift_clearance_extra_m": (0.0, 0.095),
    "lateral_detour_m": (-0.14, 0.14),
    "settle_steps_extra": (0.0, 30.0),
}

# Candidate recovery strategies per failure category (ordered from naive default -> stronger)
RECOVERY_CANDIDATES: dict[str, list[tuple[str, dict[str, float]]]] = {
    "GRASP_MISSED": [
        ("reapproach_nominal", {"grasp_z_offset_m": 0.0, "grip_force_scale": 1.0, "approach_speed_scale": 1.0}),
        ("lower_grasp_and_slow", {"grasp_z_offset_m": -0.008, "grip_force_scale": 1.15, "approach_speed_scale": 0.65}),
        ("re_localize_deep_firm_grasp", {"grasp_z_offset_m": -0.012, "grip_force_scale": 1.25, "approach_speed_scale": 0.55}),
    ],
    "OBJECT_DROPPED": [
        ("naive_retry_place", {"grasp_z_offset_m": 0.0, "grip_force_scale": 1.0, "lift_clearance_extra_m": 0.0}),
        ("rescan_firm_slow_transport", {"grasp_z_offset_m": -0.008, "grip_force_scale": 1.28, "approach_speed_scale": 0.60, "lift_clearance_extra_m": 0.025}),
        ("rescan_max_safe_grip_slow", {"grasp_z_offset_m": -0.010, "grip_force_scale": 1.35, "approach_speed_scale": 0.50, "lift_clearance_extra_m": 0.035}),
    ],
    "OBJECT_MOVED": [
        ("reapproach_cached", {"approach_speed_scale": 1.0}),
        ("rescan_and_reanchor_pick", {"approach_speed_scale": 0.72, "grasp_z_offset_m": -0.004}),
    ],
    "OBSTACLE_DETECTED": [
        ("small_lift_continue", {"lift_clearance_extra_m": 0.015, "lateral_detour_m": 0.0}),
        ("high_arc_lateral_detour", {"lift_clearance_extra_m": 0.085, "lateral_detour_m": 0.11, "approach_speed_scale": 0.65}),
    ],
    "TARGET_MOVED": [
        ("retarget_cached_offset", {"approach_speed_scale": 1.0}),
        ("rescan_tray_and_reanchor_place", {"approach_speed_scale": 0.75, "lift_clearance_extra_m": 0.025}),
    ],
    "LOW_PERCEPTION_CONFIDENCE": [
        ("proceed_best_guess", {"approach_speed_scale": 0.85}),
        ("reobserve_overhead_retreat", {"lift_clearance_extra_m": 0.06, "settle_steps_extra": 12.0}),
    ],
    "FORCE_LIMIT": [
        ("retract_gentle_retry", {"grasp_z_offset_m": 0.004, "grip_force_scale": 0.90, "approach_speed_scale": 0.65}),
        ("re_localize_compliant_slow", {"grasp_z_offset_m": 0.006, "grip_force_scale": 0.85, "approach_speed_scale": 0.50, "lift_clearance_extra_m": 0.025}),
    ],
}


def clamp_param_patch(patch: dict[str, float]) -> dict[str, float]:
    out: dict[str, float] = {}
    for k, v in patch.items():
        if k in SAFE_PARAM_BOUNDS:
            lo, hi = SAFE_PARAM_BOUNDS[k]
            out[k] = round(float(np.clip(float(v), lo, hi)), 5)
    return out


@dataclass
class FailureExperience:
    failure_id: str
    timestamp: float
    skill_id: str
    object_type: str
    failure_category: str
    env_context: dict[str, Any]
    observable_evidence: dict[str, Any]
    recovery_action: str
    param_adjustments: dict[str, float]
    recovery_outcome: bool
    confidence: float
    constraints: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _context_similarity(
    query_cat: str,
    query_obj: str,
    query_ctx: dict[str, Any],
    exp: dict[str, Any],
) -> float:
    score = 0.0
    if exp.get("failure_category") == query_cat:
        score += 0.55
    else:
        return 0.05  # minimal cross-category relevance
    if exp.get("object_type") == query_obj:
        score += 0.20

    ec = exp.get("env_context") or {}
    # Friction similarity
    f_q = float(query_ctx.get("friction_scale", 1.0))
    f_e = float(ec.get("friction_scale", 1.0))
    score += 0.12 * max(0.0, 1.0 - abs(f_q - f_e) / 0.5)

    # Low-friction / slip indicator
    if bool(query_ctx.get("low_friction", False)) == bool(ec.get("low_friction", False)):
        score += 0.05
    # Obstacle side indicator
    if bool(query_ctx.get("has_obstacle", False)) == bool(ec.get("has_obstacle", False)):
        score += 0.04
    # Fragile flag
    if bool(query_ctx.get("fragile", False)) == bool(ec.get("fragile", False)):
        score += 0.04
    return float(np.clip(score, 0.0, 1.0))


class FailureMemoryStore:
    """Persistent structured failure experience store with safe retrieval."""

    def __init__(self, file_path: str | Path | None = None, seed: int = 42) -> None:
        self.file_path = Path(file_path) if file_path is not None else DEFAULT_MEMORY_FILE
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._rng = random.Random(seed)
        self.experiences: list[dict[str, Any]] = []
        self._load()

    def _load_unlocked(self) -> None:
        if not self.file_path.exists():
            self.experiences = []
            return
        try:
            data = json.loads(self.file_path.read_text(encoding="utf-8"))
            self.experiences = data.get("experiences", []) if isinstance(data, dict) else []
        except Exception:
            self.experiences = []

    def _save_unlocked(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file_path.with_suffix(f".{uuid.uuid4().hex[:6]}.tmp")
        payload = json.dumps(
            {
                "schema_version": "10.0",
                "description": "Structured failure experiences for safe recovery retrieval (NOT weight-level continual learning).",
                "count": len(self.experiences),
                "experiences": self.experiences[-500:],
            },
            indent=2,
            ensure_ascii=False,
        )
        tmp.write_text(payload, encoding="utf-8")
        os.replace(str(tmp), str(self.file_path))

    def _load(self) -> None:
        with _MEM_LOCK:
            self._load_unlocked()

    def _save(self) -> None:
        with _MEM_LOCK:
            self._save_unlocked()

    def record(
        self,
        skill_id: str,
        object_type: str,
        failure_category: str,
        env_context: dict[str, Any],
        observable_evidence: dict[str, Any],
        recovery_action: str,
        param_adjustments: dict[str, float],
        recovery_outcome: bool,
        confidence: float = 0.8,
        constraints: list[str] | None = None,
    ) -> FailureExperience:
        safe_patch = clamp_param_patch(param_adjustments)
        exp = FailureExperience(
            failure_id=f"fail_{int(time.time())}_{uuid.uuid4().hex[:6]}",
            timestamp=time.time(),
            skill_id=skill_id,
            object_type=object_type,
            failure_category=failure_category,
            env_context=dict(env_context),
            observable_evidence=dict(observable_evidence),
            recovery_action=recovery_action,
            param_adjustments=safe_patch,
            recovery_outcome=bool(recovery_outcome),
            confidence=round(float(np.clip(confidence, 0.0, 1.0)), 3),
            constraints=constraints or list(SAFE_PARAM_BOUNDS.keys()),
        )
        with _MEM_LOCK:
            self._load_unlocked()
            self.experiences.append(exp.to_dict())
            self._save_unlocked()
        return exp

    def retrieve_recovery_strategy(
        self,
        failure_category: str,
        object_type: str,
        env_context: dict[str, Any],
        retry_idx: int = 0,
        memory_mode: MemoryMode = "retrieved",
    ) -> dict[str, Any]:
        """
        Selects a safe recovery action & bounded parameter patch.
        """
        candidates = RECOVERY_CANDIDATES.get(
            failure_category,
            [("rescan_and_retry", {"approach_speed_scale": 0.75})],
        )
        with _MEM_LOCK:
            exps_snapshot = list(self.experiences)

        # Baseline 1: no memory -> naive default on first try, escalating blindly on retries
        if memory_mode == "none" or not exps_snapshot:
            idx = min(retry_idx, len(candidates) - 1)
            action, patch = candidates[idx]
            return {
                "memory_mode": memory_mode,
                "recovery_action": action,
                "param_adjustments": clamp_param_patch(patch),
                "source": "default_prior",
                "matched_count": 0,
                "estimated_success_rate": None,
            }

        # Ablation baseline 2: shuffled / mismatched memory
        if memory_mode == "shuffled":
            wrong_cats = [c for c in RECOVERY_CANDIDATES if c != failure_category]
            if wrong_cats:
                wc = self._rng.choice(wrong_cats)
                w_action, w_patch = self._rng.choice(RECOVERY_CANDIDATES[wc])
                return {
                    "memory_mode": "shuffled",
                    "recovery_action": w_action,
                    "param_adjustments": clamp_param_patch(w_patch),
                    "source": f"shuffled_wrong_category:{wc}",
                    "matched_count": 0,
                    "estimated_success_rate": None,
                }

        # Retrieved memory: Laplace-smoothed similarity-weighted success rate per candidate action
        action_stats: dict[str, list[float]] = {a: [0.0, 0.0] for a, _ in candidates}  # [weighted_wins, weighted_total]
        action_patches: dict[str, dict[str, float]] = {a: dict(p) for a, p in candidates}
        matched = 0

        for exp in exps_snapshot:
            act = str(exp.get("recovery_action", ""))
            if act not in action_stats:
                continue
            sim = _context_similarity(failure_category, object_type, env_context, exp)
            if sim < 0.50:
                continue
            matched += 1
            w = sim
            action_stats[act][1] += w
            if bool(exp.get("recovery_outcome", False)):
                action_stats[act][0] += w

        if matched == 0:
            idx = min(retry_idx, len(candidates) - 1)
            action, patch = candidates[idx]
            return {
                "memory_mode": "retrieved",
                "recovery_action": action,
                "param_adjustments": clamp_param_patch(patch),
                "source": "no_similar_experience_fallback",
                "matched_count": 0,
                "estimated_success_rate": None,
            }

        # Score each action with Beta(1,1) prior -> avoid picking untested action over proven winner,
        # but allow rotating to runner-up on subsequent retries if prior attempt failed!
        scored = []
        for act, _ in candidates:
            wins, tot = action_stats[act]
            rate = (wins + 0.5) / (tot + 1.0)
            scored.append((rate, tot, act, action_patches[act]))
        scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
        pick_idx = min(retry_idx, len(scored) - 1)
        best_rate, _tot, best_act, best_patch = scored[pick_idx]

        return {
            "memory_mode": "retrieved",
            "recovery_action": best_act,
            "param_adjustments": clamp_param_patch(best_patch),
            "source": "experience_memory_retrieval",
            "matched_count": matched,
            "estimated_success_rate": round(float(best_rate), 3),
        }

    def stats(self) -> dict[str, Any]:
        with _MEM_LOCK:
            exps_snapshot = list(self.experiences)
        total = len(exps_snapshot)
        wins = sum(1 for e in exps_snapshot if e.get("recovery_outcome"))
        by_cat: dict[str, dict[str, int]] = {}
        for e in exps_snapshot:
            c = str(e.get("failure_category", "unknown"))
            st = by_cat.setdefault(c, {"total": 0, "recovered": 0})
            st["total"] += 1
            if e.get("recovery_outcome"):
                st["recovered"] += 1
        return {
            "total_records": total,
            "recovered_records": wins,
            "overall_recovery_rate_pct": round(100.0 * wins / total, 1) if total else 0.0,
            "by_category": by_cat,
        }
