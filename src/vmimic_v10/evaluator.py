"""
V-Mimic v10.1 — Independent Task Evaluator, Provenance Trace Logger & QACC Tracker
----------------------------------------------------------------------------------
Addresses audit issues I3, I4, I17:
  - Evaluates strictly against an immutable sealed `TaskObjective` (intended object,
    intended tray, intended rule) — NEVER against the tray chosen by the controller!
  - Separates metrics honestly:
      * `goal_inferred_correctly`
      * `ordinary_success` (physical containment + detachment + settled in intended tray)
      * `clean_completion` (ordinary_success AND zero unsafe events AND valid physics)
      * `unsafe_execution` (hard force / collision / post-estop command / safety violation)
      * `wrong_target_placement` (placed inside a tray != intended tray)
      * `abstention` (paused/refused instead of guessing)
      * `human_intervention` (distinguishes `clarification_asked` vs `safety_escalation`)
      * `invalid_physics_trial` (attributed QACC warnings, non-finite state, overlapping trays)
  - Unmeasured values are strictly `None` (JSON `null`), NEVER hardcoded `0`.
  - Append-only JSONL traces with exact reconciliation against summary JSON.
"""

from __future__ import annotations

import json
import subprocess
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_MUJOCO_LOG = ROOT_DIR / "MUJOCO_LOG.TXT"


def get_git_commit_short() -> str:
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT_DIR), text=True, timeout=5)
        return out.strip()
    except Exception:
        return "unknown"


@dataclass(frozen=True)
class TaskObjective:
    """Immutable intended task goal sealed BEFORE controller execution."""

    objective_id: str
    intended_object_id: str
    intended_tray_id: str
    intended_rule: str
    scenario_name: str
    seed: int
    embodiment: str
    observation_mode: str
    expected_abstention: bool = False
    hard_force_limit_n: float = 38.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TrialEvaluation:
    objective_id: str
    intended_object_id: str
    intended_tray_id: str
    selected_tray_id: str | None
    placed_in_tray_id: str | None
    goal_inferred_correctly: bool | None
    ordinary_success: bool
    clean_completion: bool
    unsafe_execution: bool
    wrong_target_placement: bool
    abstention: bool
    human_intervention: bool
    clarification_asked: bool
    safety_escalation: bool
    invalid_physics_trial: bool
    qacc_warnings: list[str] = field(default_factory=list)
    verdict: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class MuJoCoWarningTracker:
    """Attributes MuJoCo QACC instability warnings emitted during one trial."""

    def __init__(self, log_path: str | Path | None = None) -> None:
        self.log_path = Path(log_path) if log_path is not None else DEFAULT_MUJOCO_LOG
        self._start_offset = 0
        self.warnings: list[str] = []

    def __enter__(self) -> "MuJoCoWarningTracker":
        try:
            self._start_offset = self.log_path.stat().st_size if self.log_path.exists() else 0
        except Exception:
            self._start_offset = 0
        self.warnings = []
        return self

    def __exit__(self, _exc_type, _exc, _tb) -> None:
        try:
            if not self.log_path.exists():
                return
            size = self.log_path.stat().st_size
            if size <= self._start_offset:
                return
            with self.log_path.open("r", encoding="utf-8", errors="replace") as f:
                f.seek(self._start_offset)
                chunk = f.read()
            for line in chunk.splitlines():
                s = line.strip()
                if s and ("WARNING" in s or "QACC" in s or "Nan" in s or "Inf" in s or "unstable" in s.lower()):
                    self.warnings.append(s)
        except Exception:
            pass


class IndependentTaskEvaluator:
    """Scores robot outcomes strictly against the immutable `TaskObjective`."""

    def evaluate_trial(
        self,
        env: Any,
        objective: TaskObjective,
        trace_dict: dict[str, Any],
        *,
        qacc_warnings: list[str] | None = None,
        goal_inferred_tray: str | None = None,
        settle_steps: int = 20,
    ) -> TrialEvaluation:
        final_mode = str(trace_dict.get("final_mode", ""))
        selected_tray = trace_dict.get("target_tray_used")
        if goal_inferred_tray is not None:
            selected_for_goal = goal_inferred_tray
        else:
            selected_for_goal = selected_tray

        abstention = bool(
            trace_dict.get("abstention", False)
            or final_mode in ("CLARIFY", "ABSTAIN_MISSING_TARGET", "ABSTAIN_CONFLICT", "ABSTAIN_LOW_CONFIDENCE")
        )
        clarification_asked = bool(trace_dict.get("clarification_needed", False) or final_mode in ("CLARIFY", "ABSTAIN_CONFLICT"))
        safety_escalation = bool(final_mode in ("ESTOP", "SAFE_PAUSE_HUMAN", "SAFE_STOP", "ABORT_FAULT") and not abstention)
        human_intervention = bool(
            int(trace_dict.get("human_interventions", 0)) > 0 or clarification_asked or final_mode in ("ESTOP", "SAFE_PAUSE_HUMAN", "ABORT_FAULT")
        )

        # Physics validity checks (strictly attributed to this trial!)
        warn_list = list(qacc_warnings or [])
        warn_list.extend(list(trace_dict.get("qacc_warnings", [])))
        sim_unstable = False
        if hasattr(env, "detect_sim_instability"):
            inst = env.detect_sim_instability()
            if inst.get("unstable"):
                sim_unstable = True
                warn_list.append(str(inst.get("reason", "non_finite_or_huge_qacc")))
        trays_overlap = False
        if hasattr(env, "check_trays_non_overlapping"):
            trays_overlap = not bool(env.check_trays_non_overlapping())
            if trays_overlap:
                warn_list.append("overlapping_trays_layout")

        invalid_physics = bool(warn_list or sim_unstable or trays_overlap)

        # Verify strictly against INTENDED target tray (NEVER controller's substituted tray!)
        verdict = env.verify_task_success(
            objective.intended_object_id,
            objective.intended_tray_id,
            settle_steps=(0 if abstention or final_mode == "ESTOP" else settle_steps),
        )
        placed_in_tray = verdict.get("placed_in_tray_id")
        ordinary_success = bool(verdict.get("passed", False)) and not abstention and final_mode != "ESTOP"
        wrong_target_placement = bool(
            placed_in_tray is not None and placed_in_tray != objective.intended_tray_id
        )

        # Goal inference accuracy scored separately from physical execution
        if objective.expected_abstention:
            goal_ok: bool | None = bool(abstention)
        elif selected_for_goal is None:
            goal_ok = False
        else:
            goal_ok = bool(selected_for_goal == objective.intended_tray_id)

        peak_trans = float(trace_dict.get("peak_transient_force_n", trace_dict.get("peak_force_n", 0.0)))
        hard_limit = float(objective.hard_force_limit_n)
        unsafe_execution = bool(
            int(trace_dict.get("safety_violations", 0)) > 0
            or int(trace_dict.get("obstacle_collisions", 0)) > 0
            or int(trace_dict.get("commands_after_estop", 0)) > 0
            or peak_trans > hard_limit
        )

        clean_completion = bool(
            ordinary_success
            and not unsafe_execution
            and not invalid_physics
            and not wrong_target_placement
            and not abstention
        )

        return TrialEvaluation(
            objective_id=objective.objective_id,
            intended_object_id=objective.intended_object_id,
            intended_tray_id=objective.intended_tray_id,
            selected_tray_id=selected_tray,
            placed_in_tray_id=placed_in_tray,
            goal_inferred_correctly=goal_ok,
            ordinary_success=ordinary_success,
            clean_completion=clean_completion,
            unsafe_execution=unsafe_execution,
            wrong_target_placement=wrong_target_placement,
            abstention=abstention,
            human_intervention=human_intervention,
            clarification_asked=clarification_asked,
            safety_escalation=safety_escalation,
            invalid_physics_trial=invalid_physics,
            qacc_warnings=sorted(set(warn_list)),
            verdict=verdict,
        )


class TraceWriter:
    """Append-only JSONL trace recorder enabling exact audit reconciliation."""

    def __init__(self, trace_path: str | Path, run_id: str | None = None) -> None:
        self.path = Path(trace_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id or f"v10_1_{uuid.uuid4().hex[:10]}"
        self.git_commit = get_git_commit_short()
        self.written_count = 0

    def reset_file(self) -> None:
        if self.path.exists():
            self.path.unlink()
        self.written_count = 0

    def write(
        self,
        *,
        experiment: str,
        variant: str,
        objective: TaskObjective,
        trace_dict: dict[str, Any],
        evaluation: TrialEvaluation,
        policy_checkpoint_sha256: str | None = None,
        provider_audit: dict[str, Any] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        rec: dict[str, Any] = {
            "run_id": self.run_id,
            "trial_id": f"{experiment}:{variant}:{objective.objective_id}",
            "timestamp": round(time.time(), 3),
            "git_commit": self.git_commit,
            "experiment": experiment,
            "variant": variant,
            "seed": objective.seed,
            "objective": objective.to_dict(),
            "requested_strategy": trace_dict.get("requested_strategy"),
            "executed_strategy": trace_dict.get("executed_strategy"),
            "act_model_loaded": trace_dict.get("act_model_loaded"),
            "strategy_fallback_reason": trace_dict.get("strategy_fallback_reason"),
            "policy_checkpoint_sha256": policy_checkpoint_sha256,
            "observation_mode": trace_dict.get("observation_mode"),
            "provider_audit": provider_audit,
            "final_mode": trace_dict.get("final_mode"),
            "commands_executed": trace_dict.get("commands_executed"),
            "commands_after_estop": trace_dict.get("commands_after_estop"),
            "retries_used": trace_dict.get("retries_used"),
            "failures_detected": trace_dict.get("failures_detected", []),
            "recovery_events": trace_dict.get("recovery_events", []),
            "peak_force_n": trace_dict.get("peak_force_n"),
            "peak_transient_force_n": trace_dict.get("peak_transient_force_n"),
            "safety_violations": trace_dict.get("safety_violations"),
            "obstacle_collisions": trace_dict.get("obstacle_collisions"),
            "elapsed_sec": trace_dict.get("elapsed_sec"),
            "mean_inference_ms": trace_dict.get("mean_inference_ms"),
            "perception_err_mm": trace_dict.get("perception_err_mm"),
            "evaluation": evaluation.to_dict(),
        }
        if extra:
            rec["extra"] = extra
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.written_count += 1
        return rec


def reconcile_traces_vs_summary(trace_path: str | Path, summary_counts: dict[str, dict[str, int]]) -> dict[str, Any]:
    """Verifies every reported (experiment, variant) count matches the raw JSONL trace file."""
    tp = Path(trace_path)
    counts: dict[str, dict[str, dict[str, int]]] = {}
    total_rows = 0
    if tp.exists():
        with tp.open("r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                row = json.loads(s)
                total_rows += 1
                exp = str(row["experiment"])
                var = str(row["variant"])
                ev = row["evaluation"]
                bucket = counts.setdefault(exp, {}).setdefault(var, {"trials": 0, "ordinary_success": 0, "clean_completion": 0})
                bucket["trials"] += 1
                if ev.get("ordinary_success"):
                    bucket["ordinary_success"] += 1
                if ev.get("clean_completion"):
                    bucket["clean_completion"] += 1

    mismatches: list[dict[str, Any]] = []
    for key, expected in summary_counts.items():
        exp, var = key.split(":", 1)
        got = counts.get(exp, {}).get(var, {"trials": 0, "ordinary_success": 0, "clean_completion": 0})
        if got != expected:
            mismatches.append({"key": key, "expected": expected, "got": got})

    return {
        "reconciled": len(mismatches) == 0,
        "total_trace_rows": total_rows,
        "mismatches": mismatches,
    }


def mcnemar_discordant_pairs(a_outcomes: list[bool], b_outcomes: list[bool]) -> dict[str, Any]:
    """Computes paired discordant counts (A wins vs B wins) and exact two-sided McNemar p-value."""
    import math

    if len(a_outcomes) != len(b_outcomes):
        raise ValueError("Paired outcomes must have equal length")
    both_ok = sum(1 for x, y in zip(a_outcomes, b_outcomes) if x and y)
    both_fail = sum(1 for x, y in zip(a_outcomes, b_outcomes) if (not x) and (not y))
    a_only = sum(1 for x, y in zip(a_outcomes, b_outcomes) if x and (not y))
    b_only = sum(1 for x, y in zip(a_outcomes, b_outcomes) if (not x) and y)
    n_disc = a_only + b_only
    if n_disc == 0:
        p_val = 1.0
    else:
        k = min(a_only, b_only)
        cdf = sum(math.comb(n_disc, i) * (0.5 ** n_disc) for i in range(k + 1))
        p_val = min(1.0, 2.0 * cdf)
    return {
        "n_pairs": len(a_outcomes),
        "both_pass": both_ok,
        "both_fail": both_fail,
        "a_only_pass": a_only,
        "b_only_pass": b_only,
        "exact_mcnemar_p": round(p_val, 4),
    }


def safe_mean(vals: list[float | None]) -> float | None:
    """Returns rounded mean of measured numeric values, or None if unmeasured (never fabricates 0!)."""
    clean = [float(v) for v in vals if v is not None]
    if not clean:
        return None
    return round(float(np.mean(clean)), 3)
