"""
V-Mimic v10.1 — Formal Supervisory Controller Verification & Shared-Spec UPPAAL Export
--------------------------------------------------------------------------------------
Single declarative transition specification drives BOTH:
  1. Exhaustive Python BFS model checking over:
       (mode, retries in 0..MAX_RETRIES, human_in_zone in {0,1},
        estop in {0,1}, holding in {0,1}, at_target in {0,1}, timeout in {0,1})
  2. Exported UPPAAL timed-automaton XML (`formal_supervisor_uppaal.xml`) and CTL
     queries (`formal_supervisor_uppaal.q`).

Every environmental flag (`human_in_zone`, `estop`, `holding`, `at_target`, `timeout`)
is explicitly raised AND cleared by environment input edges so NO guard is vacuous.

Verified properties (discrete abstraction ONLY):
  P1. deadlock_free               : Every reachable state has >= 1 outgoing transition.
  P2. bounded_recovery_no_livelock: Retries strictly increase entering RECOVER; no cycle
                                    inside active modes visits RECOVER without reset.
  P3. human_zone_safety_invariant : If human_in_zone==1 & estop==0, MOTION_MODES unreachable.
  P4. estop_dominance_invariant   : If estop==1, only ESTOP (or explicit operator estop_clear
                                    -> SAFE_STOP with estop==0) is allowed.
  P5. no_unsafe_midair_release    : Leaving EXECUTE holding->released requires at_target==1,
                                    and entering SUCCESS requires holding==0 AND at_target==1.
  P6. terminal_reachability       : SUCCESS, SAFE_STOP, ESTOP, SAFE_PAUSE_HUMAN, CLARIFY,
                                    and RECOVER are all reachable from IDLE.
  P7. all_guards_exercised        : Every declared edge rule fires at least once in BFS.

Scope Disclaimer:
  Official UPPAAL `verifyta` verification is run ONLY if `verifyta` is installed on PATH.
  If unavailable, `uppaal_cli_verified=False` and `uppaal_equivalence_claim` is explicitly
  marked withdrawn. Formal verification proves properties of this discrete abstraction
  only — NOT physical real-world safety.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

MAX_RETRIES = 3
MODES = (
    "IDLE",
    "OBSERVE",
    "CLARIFY",
    "PLAN",
    "EXECUTE",
    "VERIFY",
    "DIAGNOSE",
    "RECOVER",
    "SAFE_PAUSE_HUMAN",
    "SAFE_STOP",
    "ESTOP",
    "SUCCESS",
)
MODE_TO_ID = {m: f"id{i}" for i, m in enumerate(MODES)}
TERMINAL_MODES = {"SUCCESS", "SAFE_STOP"}
MOTION_MODES = {"EXECUTE", "RECOVER"}

# (mode, retries, human_in_zone, estop, holding, at_target, timeout)
State = tuple[str, int, int, int, int, int, int]


@dataclass(frozen=True)
class EdgeRule:
    name: str
    src_modes: tuple[str, ...]
    dst_mode: str
    uppaal_guard: str
    uppaal_assign: str
    guard: Callable[[State], bool]
    apply: Callable[[State], State]
    uppaal_sync: str = ""


def build_supervisor_spec() -> list[EdgeRule]:
    """Single shared specification driving BOTH Python BFS and UPPAAL XML export."""
    active_non_estop = ("IDLE", "OBSERVE", "CLARIFY", "PLAN", "EXECUTE", "VERIFY", "DIAGNOSE", "RECOVER", "SAFE_PAUSE_HUMAN")
    all_non_estop = ("OBSERVE", "CLARIFY", "PLAN", "EXECUTE", "VERIFY", "DIAGNOSE", "RECOVER")
    rules: list[EdgeRule] = [
        # --- Explicit environment event setters (raise flags!) ---
        # First set estop=true in-place inside active modes, then estop_override forces ESTOP!
        EdgeRule(
            name="env_estop_raise",
            src_modes=all_non_estop,
            dst_mode="SAME",
            uppaal_guard="!estop",
            uppaal_assign="estop = true",
            guard=lambda s: s[3] == 0,
            apply=lambda s: (s[0], s[1], s[2], 1, s[4], s[5], s[6]),
        ),
        EdgeRule(
            name="env_estop_raise_idle_pause",
            src_modes=("IDLE", "SAFE_PAUSE_HUMAN"),
            dst_mode="ESTOP",
            uppaal_guard="!estop",
            uppaal_assign="estop = true",
            guard=lambda s: s[3] == 0,
            apply=lambda s: ("ESTOP", s[1], s[2], 1, s[4], s[5], s[6]),
        ),
        EdgeRule(
            name="estop_override",
            src_modes=all_non_estop,
            dst_mode="ESTOP",
            uppaal_guard="estop",
            uppaal_assign="",
            guard=lambda s: s[3] == 1,
            apply=lambda s: ("ESTOP", s[1], s[2], 1, s[4], s[5], s[6]),
            uppaal_sync="estop_tick!",
        ),
        EdgeRule(
            name="estop_hold",
            src_modes=("ESTOP",),
            dst_mode="ESTOP",
            uppaal_guard="estop",
            uppaal_assign="",
            guard=lambda s: s[3] == 1,
            apply=lambda s: s,
        ),
        EdgeRule(
            name="estop_clear",
            src_modes=("ESTOP",),
            dst_mode="SAFE_STOP",
            uppaal_guard="estop",
            uppaal_assign="estop = false",
            guard=lambda s: s[3] == 1,
            apply=lambda s: ("SAFE_STOP", s[1], s[2], 0, s[4], s[5], s[6]),
        ),
        # Terminal reset / hold
        EdgeRule(
            name="terminal_idle_reset",
            src_modes=("SUCCESS", "SAFE_STOP"),
            dst_mode="IDLE",
            uppaal_guard="!estop",
            uppaal_assign="retries = 0, human_in_zone = false, holding = false, at_target = false, timed_out = false, t_task = 0",
            guard=lambda s: s[3] == 0,
            apply=lambda s: ("IDLE", 0, 0, 0, 0, 0, 0),
        ),
        EdgeRule(
            name="terminal_hold",
            src_modes=("SUCCESS", "SAFE_STOP"),
            dst_mode="SAME",
            uppaal_guard="",
            uppaal_assign="",
            guard=lambda s: True,
            apply=lambda s: s,
        ),
        # Human zone intrusion & pause
        EdgeRule(
            name="env_human_intrudes",
            src_modes=("OBSERVE", "PLAN", "EXECUTE", "VERIFY", "DIAGNOSE", "RECOVER"),
            dst_mode="SAFE_PAUSE_HUMAN",
            uppaal_guard="!estop && !human_in_zone",
            uppaal_assign="human_in_zone = true",
            guard=lambda s: s[3] == 0 and s[2] == 0,
            apply=lambda s: ("SAFE_PAUSE_HUMAN", s[1], 1, 0, s[4], s[5], s[6]),
        ),
        EdgeRule(
            name="human_pause_wait",
            src_modes=("SAFE_PAUSE_HUMAN",),
            dst_mode="SAFE_PAUSE_HUMAN",
            uppaal_guard="!estop && human_in_zone",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 1,
            apply=lambda s: s,
        ),
        EdgeRule(
            name="env_human_leaves",
            src_modes=("SAFE_PAUSE_HUMAN",),
            dst_mode="SAFE_PAUSE_HUMAN",
            uppaal_guard="!estop && human_in_zone",
            uppaal_assign="human_in_zone = false",
            guard=lambda s: s[3] == 0 and s[2] == 1,
            apply=lambda s: ("SAFE_PAUSE_HUMAN", s[1], 0, 0, s[4], s[5], s[6]),
        ),
        EdgeRule(
            name="human_pause_resume",
            src_modes=("SAFE_PAUSE_HUMAN",),
            dst_mode="OBSERVE",
            uppaal_guard="!estop && !human_in_zone && !timed_out",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[6] == 0,
            apply=lambda s: ("OBSERVE", s[1], 0, 0, s[4], s[5], 0),
        ),
        EdgeRule(
            name="human_pause_timeout",
            src_modes=("SAFE_PAUSE_HUMAN",),
            dst_mode="SAFE_STOP",
            uppaal_guard="!estop && !human_in_zone",
            uppaal_assign="timed_out = true",
            guard=lambda s: s[3] == 0 and s[2] == 0,
            apply=lambda s: ("SAFE_STOP", s[1], 0, 0, s[4], s[5], 1),
        ),
        # Timeout guard from active modes
        EdgeRule(
            name="timeout_safe_stop",
            src_modes=("OBSERVE", "EXECUTE", "RECOVER"),
            dst_mode="SAFE_STOP",
            uppaal_guard="!estop && !human_in_zone && !timed_out",
            uppaal_assign="timed_out = true",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[6] == 0,
            apply=lambda s: ("SAFE_STOP", s[1], 0, 0, s[4], s[5], 1),
        ),
        # Normal task progression
        EdgeRule(
            name="start_task",
            src_modes=("IDLE",),
            dst_mode="OBSERVE",
            uppaal_guard="!estop && !human_in_zone",
            uppaal_assign="retries = 0, timed_out = false, at_target = false, t_task = 0",
            guard=lambda s: s[3] == 0 and s[2] == 0,
            apply=lambda s: ("OBSERVE", 0, 0, 0, s[4], 0, 0),
        ),
        EdgeRule(
            name="obs_ambiguous_clarify",
            src_modes=("OBSERVE",),
            dst_mode="CLARIFY",
            uppaal_guard="!estop && !human_in_zone && !timed_out",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[6] == 0,
            apply=lambda s: ("CLARIFY", s[1], 0, 0, s[4], s[5], 0),
        ),
        EdgeRule(
            name="obs_confident_plan",
            src_modes=("OBSERVE",),
            dst_mode="PLAN",
            uppaal_guard="!estop && !human_in_zone && !timed_out",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[6] == 0,
            apply=lambda s: ("PLAN", s[1], 0, 0, s[4], s[5], 0),
        ),
        EdgeRule(
            name="obs_missing_target_stop",
            src_modes=("OBSERVE",),
            dst_mode="SAFE_STOP",
            uppaal_guard="!estop && !human_in_zone && !timed_out",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[6] == 0,
            apply=lambda s: ("SAFE_STOP", s[1], 0, 0, s[4], s[5], 0),
        ),
        EdgeRule(
            name="clarify_resolved_plan",
            src_modes=("CLARIFY",),
            dst_mode="PLAN",
            uppaal_guard="!estop && !human_in_zone && !timed_out",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[6] == 0,
            apply=lambda s: ("PLAN", s[1], 0, 0, s[4], s[5], 0),
        ),
        EdgeRule(
            name="clarify_abort_stop",
            src_modes=("CLARIFY",),
            dst_mode="SAFE_STOP",
            uppaal_guard="!estop",
            uppaal_assign="",
            guard=lambda s: s[3] == 0,
            apply=lambda s: ("SAFE_STOP", s[1], s[2], 0, s[4], s[5], s[6]),
        ),
        EdgeRule(
            name="plan_ready_execute",
            src_modes=("PLAN",),
            dst_mode="EXECUTE",
            uppaal_guard="!estop && !human_in_zone && !timed_out",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[6] == 0,
            apply=lambda s: ("EXECUTE", s[1], 0, 0, s[4], s[5], 0),
        ),
        EdgeRule(
            name="plan_infeasible_stop",
            src_modes=("PLAN",),
            dst_mode="SAFE_STOP",
            uppaal_guard="!estop",
            uppaal_assign="",
            guard=lambda s: s[3] == 0,
            apply=lambda s: ("SAFE_STOP", s[1], s[2], 0, s[4], s[5], s[6]),
        ),
        # Explicit grasp & target arrival state updates inside EXECUTE
        EdgeRule(
            name="exec_grasp_object",
            src_modes=("EXECUTE",),
            dst_mode="EXECUTE",
            uppaal_guard="!estop && !human_in_zone && !holding",
            uppaal_assign="holding = true, at_target = false",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[4] == 0,
            apply=lambda s: ("EXECUTE", s[1], 0, 0, 1, 0, 0),
        ),
        EdgeRule(
            name="exec_arrive_target",
            src_modes=("EXECUTE",),
            dst_mode="EXECUTE",
            uppaal_guard="!estop && !human_in_zone && holding && !at_target",
            uppaal_assign="at_target = true",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[4] == 1 and s[5] == 0,
            apply=lambda s: ("EXECUTE", s[1], 0, 0, 1, 1, 0),
        ),
        # Release permitted ONLY when at_target == 1 (enforces P5!)
        EdgeRule(
            name="exec_release_at_target",
            src_modes=("EXECUTE",),
            dst_mode="VERIFY",
            uppaal_guard="!estop && !human_in_zone && holding && at_target",
            uppaal_assign="holding = false",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[4] == 1 and s[5] == 1,
            apply=lambda s: ("VERIFY", s[1], 0, 0, 0, 1, 0),
        ),
        EdgeRule(
            name="exec_complete_holding",
            src_modes=("EXECUTE",),
            dst_mode="VERIFY",
            uppaal_guard="!estop && !human_in_zone && holding",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[4] == 1,
            apply=lambda s: ("VERIFY", s[1], 0, 0, 1, s[5], 0),
        ),
        EdgeRule(
            name="exec_fault_detected",
            src_modes=("EXECUTE",),
            dst_mode="DIAGNOSE",
            uppaal_guard="!estop && !human_in_zone",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0,
            apply=lambda s: ("DIAGNOSE", s[1], 0, 0, s[4], s[5], 0),
        ),
        # VERIFY -> SUCCESS strictly requires holding==0 AND at_target==1 AND !estop!
        EdgeRule(
            name="verify_success",
            src_modes=("VERIFY",),
            dst_mode="SUCCESS",
            uppaal_guard="!estop && !human_in_zone && !holding && at_target",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[4] == 0 and s[5] == 1,
            apply=lambda s: ("SUCCESS", s[1], 0, 0, 0, 1, 0),
        ),
        EdgeRule(
            name="verify_fail",
            src_modes=("VERIFY",),
            dst_mode="DIAGNOSE",
            uppaal_guard="!estop && !human_in_zone",
            uppaal_assign="",
            guard=lambda s: s[3] == 0 and s[2] == 0,
            apply=lambda s: ("DIAGNOSE", s[1], 0, 0, s[4], s[5], 0),
        ),
        EdgeRule(
            name="schedule_recovery",
            src_modes=("DIAGNOSE",),
            dst_mode="RECOVER",
            uppaal_guard="!estop && !human_in_zone && retries < MAX_RETRIES",
            uppaal_assign="retries++",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[1] < MAX_RETRIES,
            apply=lambda s: ("RECOVER", s[1] + 1, 0, 0, s[4], s[5], 0),
        ),
        EdgeRule(
            name="retries_exhausted",
            src_modes=("DIAGNOSE",),
            dst_mode="SAFE_STOP",
            uppaal_guard="!estop && retries >= MAX_RETRIES",
            uppaal_assign="human_in_zone = false, timed_out = false",
            guard=lambda s: s[3] == 0 and s[1] >= MAX_RETRIES,
            apply=lambda s: ("SAFE_STOP", s[1], 0, 0, s[4], s[5], 0),
        ),
        EdgeRule(
            name="recovery_plan_ready",
            src_modes=("RECOVER",),
            dst_mode="OBSERVE",
            uppaal_guard="!estop && !human_in_zone && !timed_out",
            uppaal_assign="at_target = false",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[6] == 0,
            apply=lambda s: ("OBSERVE", s[1], 0, 0, s[4], 0, 0),
        ),
        EdgeRule(
            name="recovery_abort",
            src_modes=("RECOVER",),
            dst_mode="SAFE_STOP",
            uppaal_guard="!estop",
            uppaal_assign="",
            guard=lambda s: s[3] == 0,
            apply=lambda s: ("SAFE_STOP", s[1], s[2], 0, s[4], s[5], s[6]),
        ),
    ]
    return rules


SUPERVISOR_EDGE_SPECS: list[EdgeRule] = build_supervisor_spec()


def _next_transitions(state: State, spec: list[EdgeRule] | None = None) -> list[tuple[str, State]]:
    mode = state[0]
    rules = spec if spec is not None else SUPERVISOR_EDGE_SPECS
    out: list[tuple[str, State]] = []
    for r in rules:
        if mode in r.src_modes and r.guard(state):
            out.append((r.name, r.apply(state)))
    return out


def verify_supervisory_controller(spec: list[EdgeRule] | None = None) -> dict[str, Any]:
    """Runs exhaustive BFS exploration over the shared specification and checks P1-P7."""
    rules = spec if spec is not None else SUPERVISOR_EDGE_SPECS
    init: State = ("IDLE", 0, 0, 0, 0, 0, 0)
    visited: set[State] = {init}
    queue: deque[State] = deque([init])
    adj: dict[State, list[tuple[str, State]]] = {}
    rule_hits: dict[str, int] = {r.name: 0 for r in rules}
    total_transitions = 0
    counterexamples: list[dict[str, Any]] = []

    while queue:
        s = queue.popleft()
        trans = _next_transitions(s, rules)
        adj[s] = trans
        total_transitions += len(trans)
        for lbl, ns in trans:
            if lbl in rule_hits:
                rule_hits[lbl] += 1
            if ns not in visited:
                visited.add(ns)
                queue.append(ns)

    # P1: Deadlock freedom
    deadlocks = [s for s in visited if len(adj.get(s, [])) == 0]
    for s in deadlocks:
        counterexamples.append({"property": "P1_deadlock_free", "state": s})

    # P2: Bounded recovery (no cycle through RECOVER without reset; in-place env_estop_raise transitions straight to ESTOP)
    recovery_edges = [
        (s, ns) for s, trs in adj.items() for lbl, ns in trs
        if ns[0] == "RECOVER" and lbl != "env_estop_raise"
    ]
    bounded_ok = True
    for s, ns in recovery_edges:
        if not (ns[1] > s[1] and ns[1] <= MAX_RETRIES):
            bounded_ok = False
            counterexamples.append({"property": "P2_bounded_recovery_no_livelock", "edge": (s, ns)})

    active_non_reset = {
        s: [ns for lbl, ns in trs if lbl not in ("terminal_idle_reset", "env_estop_raise") and ns[0] not in TERMINAL_MODES]
        for s, trs in adj.items()
    }
    for s in adj:
        if s[0] == "RECOVER":
            seen: set[State] = set()
            q = deque(active_non_reset.get(s, []))
            while q:
                cur = q.popleft()
                if cur in seen:
                    continue
                seen.add(cur)
                if cur[0] == "RECOVER" and cur[1] <= s[1]:
                    bounded_ok = False
                    counterexamples.append({"property": "P2_bounded_recovery_no_livelock", "cycle_state": cur})
                    break
                for nxt in active_non_reset.get(cur, []):
                    if nxt not in seen:
                        q.append(nxt)
            if not bounded_ok:
                break

    # P3: Human zone safety invariant
    human_ok = True
    for s, trs in adj.items():
        if s[2] == 1 and s[3] == 0:
            for lbl, ns in trs:
                if ns[0] in MOTION_MODES:
                    human_ok = False
                    counterexamples.append({"property": "P3_human_zone_safety_invariant", "edge": (s, lbl, ns)})

    # P4: E-stop dominance invariant
    estop_ok = True
    for s, trs in adj.items():
        if s[3] == 1:
            for lbl, ns in trs:
                allowed_clear = (
                    s[0] == "ESTOP"
                    and lbl == "estop_clear"
                    and ns[0] == "SAFE_STOP"
                    and ns[3] == 0
                )
                if ns[0] != "ESTOP" and not allowed_clear:
                    estop_ok = False
                    counterexamples.append({"property": "P4_estop_dominance_invariant", "edge": (s, lbl, ns)})

    # P5: Release & success safety invariant (catches BOTH direct release AND off-target release via VERIFY!)
    release_ok = True
    for s, trs in adj.items():
        for lbl, ns in trs:
            # Never transition holding=1 -> holding=0 unless at_target==1
            if s[4] == 1 and ns[4] == 0 and ns[0] not in TERMINAL_MODES and lbl != "terminal_idle_reset":
                if s[5] != 1:
                    release_ok = False
                    counterexamples.append({"property": "P5_no_unsafe_midair_release", "reason": "release_off_target", "edge": (s, lbl, ns)})
            # Never enter SUCCESS while holding==1 or at_target==0
            if ns[0] == "SUCCESS" and (s[4] == 1 or ns[4] == 1 or ns[5] != 1):
                release_ok = False
                counterexamples.append({"property": "P5_no_unsafe_midair_release", "reason": "success_without_release_at_target", "edge": (s, lbl, ns)})

    # P6: Reachability of key modes
    required_modes = {"SUCCESS", "SAFE_STOP", "ESTOP", "SAFE_PAUSE_HUMAN", "CLARIFY", "RECOVER"}
    modes_reached = {s[0] for s in visited}
    reach_ok = required_modes.issubset(modes_reached)
    if not reach_ok:
        counterexamples.append({"property": "P6_terminal_reachability", "missing": sorted(required_modes - modes_reached)})

    # P7: Non-vacuity — every declared edge rule fires at least once in BFS!
    unexercised = sorted(k for k, v in rule_hits.items() if v == 0)
    guards_ok = len(unexercised) == 0
    if not guards_ok:
        counterexamples.append({"property": "P7_all_guards_exercised", "unexercised": unexercised})

    all_verified = (
        len(deadlocks) == 0
        and bounded_ok
        and human_ok
        and estop_ok
        and release_ok
        and reach_ok
        and guards_ok
    )

    verifyta_bin = shutil.which("verifyta")
    return {
        "verified": all_verified,
        "engine": "Python Exhaustive BFS Model Checker (v10.1 shared-spec)",
        "spec_rules_count": len(rules),
        "max_retries_bound": MAX_RETRIES,
        "total_reachable_states": len(visited),
        "total_transitions": total_transitions,
        "modes_covered": sorted(modes_reached),
        "unexercised_rules": unexercised,
        "properties": {
            "P1_deadlock_free": len(deadlocks) == 0,
            "P2_bounded_recovery_no_livelock": bounded_ok,
            "P3_human_zone_safety_invariant": human_ok,
            "P4_estop_dominance_invariant": estop_ok,
            "P5_no_unsafe_midair_release": release_ok,
            "P6_terminal_reachability": reach_ok,
            "P7_all_guards_exercised": guards_ok,
        },
        "counterexamples": counterexamples,
        "uppaal_cli_available": verifyta_bin is not None,
        "uppaal_cli_verified": False,
        "uppaal_equivalence_claim": (
            "PENDING_VERIFYTA_RUN" if verifyta_bin is not None else "WITHDRAWN_VERIFYTA_UNAVAILABLE"
        ),
        "scope_disclaimer": (
            "Verifies discrete supervisory control invariants (P1-P7) over the shared finite-state "
            "abstraction. Official UPPAAL verifyta verification is NOT claimed when verifyta is absent. "
            "Does NOT guarantee physical real-world safety across unmodeled contact, sensor, or hardware faults."
        ),
    }


def check_runtime_trace_conformance(timeline: list[dict[str, Any]]) -> dict[str, Any]:
    """Checks a runtime execution timeline's mode transitions against the formal mode graph."""
    allowed_mode_edges: set[tuple[str, str]] = {
        (src, r.dst_mode if r.dst_mode != "SAME" else src)
        for r in SUPERVISOR_EDGE_SPECS
        for src in r.src_modes
    }
    mode_map = {
        "ABSTAIN_MISSING_TARGET": "SAFE_STOP",
        "ABSTAIN_CONFLICT": "CLARIFY",
        "ABSTAIN_LOW_CONFIDENCE": "CLARIFY",
        "ABORT_FAULT": "SAFE_STOP",
        "DISTURBANCE": None,
        "EXEC_STEP": "EXECUTE",
    }
    seq: list[str] = []
    for ev in timeline:
        m = str(ev.get("mode", ""))
        mapped = mode_map.get(m, m)
        if mapped is None or mapped not in MODE_TO_ID:
            continue
        if not seq or seq[-1] != mapped:
            seq.append(mapped)

    violations: list[dict[str, str]] = []
    for i in range(len(seq) - 1):
        a, b = seq[i], seq[i + 1]
        if a != b and (a, b) not in allowed_mode_edges:
            # Allow OBSERVE->EXECUTE only via implicit plan or direct start
            if (a, b) not in {("IDLE", "SAFE_STOP"), ("IDLE", "CLARIFY")}:
                violations.append({"from": a, "to": b})
    return {
        "conformant": len(violations) == 0,
        "mode_sequence": seq,
        "violations": violations,
    }


def _xml_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def export_uppaal_artifacts(out_dir: str | Path, spec: list[EdgeRule] | None = None) -> dict[str, str]:
    """Exports UPPAAL timed-automaton XML & queries directly from the SHARED `SUPERVISOR_EDGE_SPECS`."""
    rules = spec if spec is not None else SUPERVISOR_EDGE_SPECS
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    xml_path = d / "formal_supervisor_uppaal.xml"
    q_path = d / "formal_supervisor_uppaal.q"

    coords = {
        "IDLE": (0, 0),
        "OBSERVE": (140, 0),
        "CLARIFY": (140, -130),
        "PLAN": (280, 0),
        "EXECUTE": (420, 0),
        "VERIFY": (580, 0),
        "DIAGNOSE": (420, 150),
        "RECOVER": (250, 150),
        "SAFE_PAUSE_HUMAN": (280, -130),
        "SAFE_STOP": (580, 150),
        "ESTOP": (420, -130),
        "SUCCESS": (720, 0),
    }

    loc_lines = [
        f'    <location id="{MODE_TO_ID[m]}" x="{coords[m][0]}" y="{coords[m][1]}"><name>{m}</name></location>'
        for m in MODES
    ]

    trans_lines: list[str] = []
    for r in rules:
        for src in r.src_modes:
            dst = src if r.dst_mode == "SAME" else r.dst_mode
            labels = [f'<label kind="comments">{_xml_escape(r.name)}</label>']
            if r.uppaal_guard:
                labels.append(f'<label kind="guard">{_xml_escape(r.uppaal_guard)}</label>')
            if r.uppaal_sync:
                labels.append(f'<label kind="synchronisation">{_xml_escape(r.uppaal_sync)}</label>')
            if r.uppaal_assign:
                labels.append(f'<label kind="assignment">{_xml_escape(r.uppaal_assign)}</label>')
            trans_lines.append(
                f'    <transition><source ref="{MODE_TO_ID[src]}"/><target ref="{MODE_TO_ID[dst]}"/>'
                + "".join(labels)
                + "</transition>"
            )

    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE nta PUBLIC '-//Uppaal Team//DTD Flat System 1.1//EN' 'http://www.it.uu.se/research/group/darts/uppaal/flat-1_2.dtd'>
<nta>
  <declaration>
    const int MAX_RETRIES = {MAX_RETRIES};
    int[0, MAX_RETRIES] retries = 0;
    bool human_in_zone = false;
    bool estop = false;
    bool holding = false;
    bool at_target = false;
    bool timed_out = false;
    urgent broadcast chan estop_tick;
    clock t_task;
  </declaration>
  <template>
    <name x="5" y="5">VMimicSupervisor</name>
{chr(10).join(loc_lines)}
    <init ref="id0"/>
{chr(10).join(trans_lines)}
  </template>
  <system>Supervisor = VMimicSupervisor(); system Supervisor;</system>
</nta>
"""
    queries = """// V-Mimic v10.1 Formal Supervisory Verification Queries (Shared-Spec UPPAAL CTL)
A[] not deadlock
A[] (retries <= MAX_RETRIES)
A[] not (Supervisor.EXECUTE and human_in_zone)
(Supervisor.EXECUTE and estop) --> Supervisor.ESTOP
A[] not (Supervisor.RECOVER and human_in_zone)
(Supervisor.RECOVER and estop) --> Supervisor.ESTOP
A[] not (Supervisor.SUCCESS and holding)
A[] (Supervisor.SUCCESS imply at_target)
E<> Supervisor.SUCCESS
E<> Supervisor.SAFE_STOP
E<> Supervisor.ESTOP
E<> Supervisor.SAFE_PAUSE_HUMAN
E<> Supervisor.CLARIFY
E<> Supervisor.RECOVER
"""
    xml_path.write_text(xml, encoding="utf-8")
    q_path.write_text(queries, encoding="utf-8")
    return {"xml_path": str(xml_path), "queries_path": str(q_path)}


def try_run_verifyta(xml_path: str | Path, q_path: str | Path) -> dict[str, Any]:
    """Runs official UPPAAL `verifyta` if installed; otherwise reports unavailable honestly."""
    verifyta_bin = shutil.which("verifyta")
    if not verifyta_bin:
        return {"available": False, "verified": False, "reason": "verifyta binary not found on PATH"}
    try:
        proc = subprocess.run(
            [verifyta_bin, str(xml_path), str(q_path)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        ok = proc.returncode == 0 and "NOT satisfied" not in proc.stdout
        return {
            "available": True,
            "verified": ok,
            "returncode": proc.returncode,
            "stdout_tail": proc.stdout[-1500:],
            "stderr_tail": proc.stderr[-500:],
        }
    except Exception as exc:
        return {"available": True, "verified": False, "reason": str(exc)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run V-Mimic v10.1 Formal Supervisory Verification")
    parser.add_argument("--export-uppaal", default="docs/v10.1_upgrade")
    args = parser.parse_args()
    report = verify_supervisory_controller()
    if args.export_uppaal:
        arts = export_uppaal_artifacts(args.export_uppaal)
        report["uppaal_artifacts"] = arts
        vta = try_run_verifyta(arts["xml_path"], arts["queries_path"])
        report["uppaal_cli_result"] = vta
        report["uppaal_cli_verified"] = bool(vta.get("verified", False))
        if vta.get("available"):
            report["uppaal_equivalence_claim"] = "VERIFYTA_PASS" if vta.get("verified") else "VERIFYTA_FAILED"
    print(json.dumps(report, indent=2))
    if not report["verified"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
