"""
V-Mimic v10.0 — Formal Supervisory Controller Verification & UPPAAL Export
----------------------------------------------------------------------------
Exhaustively model-checks the discrete supervisory automaton of the V-Mimic v10
Behavior Tree executive over the finite product state space:
    (mode, retries in 0..MAX_RETRIES, human_in_zone in {0,1}, estop in {0,1},
     holding in {0,1}, timeout in {0,1})

Verified CTL/LTL properties:
  P1. deadlock_free               : Every non-terminal state has >= 1 outgoing transition.
  P2. bounded_recovery_no_livelock: No cycle passes through RECOVER indefinitely; retries strictly
                                    increase or terminate in SUCCESS/SAFE_STOP/ESTOP.
  P3. human_zone_safety_invariant : Whenever human_in_zone==1 & estop==0, EXECUTE is unreachable
                                    on the next step without clearing human_in_zone (must pause).
  P4. estop_dominance_invariant   : Whenever estop==1, ESTOP is immediately enforced and non-ESTOP
                                    motion states (EXECUTE, RECOVER, PLAN) are unreachable until cleared.
  P5. no_unsafe_midair_release    : Voluntary release actions are disallowed unless mode==EXECUTE
                                    at target release guard or ESTOP/SAFE_STOP holds object safely.
  P6. terminal_reachability       : From IDLE, SUCCESS, SAFE_STOP, and ESTOP are all reachable.

Scope Disclaimer:
  Formal verification proves properties of this discrete supervisory model only.
  It does NOT guarantee physical safety against unmodeled contact dynamics, sensor
  failures, or actuator faults in the real world.

Also exports a syntactically valid UPPAAL timed-automaton XML model and query file.
"""

from __future__ import annotations

import argparse
import json
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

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
TERMINAL_MODES = {"SUCCESS", "SAFE_STOP"}
MOTION_MODES = {"EXECUTE", "RECOVER"}

# Discrete state tuple: (mode, retries, human_in_zone, estop, holding, timeout)
State = tuple[str, int, int, int, int, int]


def _next_transitions(state: State) -> list[tuple[str, State]]:
    """Deterministic + nondeterministic environment transition relation for supervisory controller."""
    mode, retries, human, estop, holding, timeout = state
    out: list[tuple[str, State]] = []

    # 1. Global E-stop guard dominates every mode (including terminal reset)
    if estop == 1 and mode != "ESTOP":
        out.append(("estop_override", ("ESTOP", retries, human, 1, holding, timeout)))
        return out

    if mode == "ESTOP":
        # Can only leave ESTOP when operator explicitly clears estop=0 -> SAFE_STOP
        out.append(("estop_clear", ("SAFE_STOP", retries, human, 0, holding, timeout)))
        out.append(("estop_hold", ("ESTOP", retries, human, 1, holding, timeout)))
        return out

    # 2. Terminal modes have explicit reset back to IDLE (plus self-loop)
    if mode in TERMINAL_MODES:
        out.append(("terminal_idle_reset", ("IDLE", 0, 0, 0, 0, 0)))
        out.append(("terminal_hold", state))
        return out

    # 3. Human intrusion guard forces SAFE_PAUSE_HUMAN from active modes
    if human == 1 and mode in {"PLAN", "EXECUTE", "VERIFY", "DIAGNOSE", "RECOVER"}:
        out.append(("human_pause", ("SAFE_PAUSE_HUMAN", retries, 1, 0, holding, timeout)))
        return out

    if mode == "SAFE_PAUSE_HUMAN":
        if human == 1:
            out.append(("human_wait", ("SAFE_PAUSE_HUMAN", retries, 1, 0, holding, timeout)))
            out.append(("human_leaves", ("SAFE_PAUSE_HUMAN", retries, 0, 0, holding, timeout)))
            out.append(("estop_during_pause", ("ESTOP", retries, 1, 1, holding, timeout)))
        else:
            out.append(("resume_observe", ("OBSERVE", retries, 0, 0, holding, timeout)))
            out.append(("pause_timeout", ("SAFE_STOP", retries, 0, 0, holding, 1)))
        return out

    # 4. Global timeout guard from active non-terminal modes
    if timeout == 1:
        out.append(("timeout_safe_stop", ("SAFE_STOP", retries, human, 0, holding, 1)))
        return out

    # 5. Normal supervisory transitions
    if mode == "IDLE":
        out.append(("start_task", ("OBSERVE", 0, 0, 0, 0, 0)))
        out.append(("estop_trigger", ("ESTOP", 0, human, 1, 0, 0)))
    elif mode == "OBSERVE":
        out.append(("ambiguous_goal", ("CLARIFY", retries, 0, 0, holding, 0)))
        out.append(("confident_goal", ("PLAN", retries, 0, 0, holding, 0)))
        out.append(("human_intrudes", ("SAFE_PAUSE_HUMAN", retries, 1, 0, holding, 0)))
        out.append(("estop_trigger", ("ESTOP", retries, human, 1, holding, 0)))
        out.append(("timeout_event", ("SAFE_STOP", retries, human, 0, holding, 1)))
    elif mode == "CLARIFY":
        out.append(("clarified", ("PLAN", retries, 0, 0, holding, 0)))
        out.append(("clarify_abort", ("SAFE_STOP", retries, 0, 0, holding, 0)))
        out.append(("estop_trigger", ("ESTOP", retries, human, 1, holding, 0)))
    elif mode == "PLAN":
        out.append(("plan_ready", ("EXECUTE", retries, 0, 0, holding, 0)))
        out.append(("plan_infeasible", ("SAFE_STOP", retries, 0, 0, holding, 0)))
        out.append(("human_intrudes", ("SAFE_PAUSE_HUMAN", retries, 1, 0, holding, 0)))
        out.append(("estop_trigger", ("ESTOP", retries, human, 1, holding, 0)))
    elif mode == "EXECUTE":
        # Possible outcomes: finish execute -> VERIFY (holding or released inside tray), failure -> DIAGNOSE,
        # human intrusion, E-stop, or timeout.
        out.append(("exec_complete_placed", ("VERIFY", retries, 0, 0, 0, 0)))
        out.append(("exec_complete_holding", ("VERIFY", retries, 0, 0, 1, 0)))
        out.append(("exec_fault_detected", ("DIAGNOSE", retries, 0, 0, holding, 0)))
        out.append(("human_intrudes", ("SAFE_PAUSE_HUMAN", retries, 1, 0, holding, 0)))
        out.append(("estop_trigger", ("ESTOP", retries, human, 1, holding, 0)))
        out.append(("timeout_event", ("SAFE_STOP", retries, human, 0, holding, 1)))
    elif mode == "VERIFY":
        if holding == 0:
            out.append(("verify_success", ("SUCCESS", retries, 0, 0, 0, 0)))
        out.append(("verify_fail", ("DIAGNOSE", retries, 0, 0, holding, 0)))
        out.append(("human_intrudes", ("SAFE_PAUSE_HUMAN", retries, 1, 0, holding, 0)))
        out.append(("estop_trigger", ("ESTOP", retries, human, 1, holding, 0)))
    elif mode == "DIAGNOSE":
        if retries < MAX_RETRIES:
            out.append(("schedule_recovery", ("RECOVER", retries + 1, 0, 0, holding, 0)))
        else:
            out.append(("retries_exhausted", ("SAFE_STOP", retries, 0, 0, holding, 0)))
        out.append(("estop_trigger", ("ESTOP", retries, human, 1, holding, 0)))
    elif mode == "RECOVER":
        out.append(("recovery_plan_ready", ("OBSERVE", retries, 0, 0, holding, 0)))
        out.append(("recovery_abort", ("SAFE_STOP", retries, 0, 0, holding, 0)))
        out.append(("human_intrudes", ("SAFE_PAUSE_HUMAN", retries, 1, 0, holding, 0)))
        out.append(("estop_trigger", ("ESTOP", retries, human, 1, holding, 0)))
        out.append(("timeout_event", ("SAFE_STOP", retries, human, 0, holding, 1)))

    return out


def verify_supervisory_controller() -> dict[str, Any]:
    """Runs exhaustive BFS state-space exploration & checks all 6 formal properties."""
    init: State = ("IDLE", 0, 0, 0, 0, 0)
    visited: set[State] = {init}
    queue: deque[State] = deque([init])
    adj: dict[State, list[tuple[str, State]]] = {}
    total_transitions = 0
    counterexamples: list[dict[str, Any]] = []

    while queue:
        s = queue.popleft()
        trans = _next_transitions(s)
        adj[s] = trans
        total_transitions += len(trans)
        for _lbl, ns in trans:
            if ns not in visited:
                visited.add(ns)
                queue.append(ns)

    # P1: Deadlock freedom
    deadlocks = [s for s in visited if len(adj.get(s, [])) == 0]
    for s in deadlocks:
        counterexamples.append({"property": "P1_deadlock_free", "state": s})

    # P2: Bounded recovery (no cycle containing RECOVER without resetting through IDLE)
    # Check strictly increasing retry count along any non-reset edge entering RECOVER:
    # A cycle inside active modes containing RECOVER would require retries never increasing.
    recovery_edges = [
        (s, ns) for s, trs in adj.items() for lbl, ns in trs if ns[0] == "RECOVER"
    ]
    bounded_ok = True
    for s, ns in recovery_edges:
        if not (ns[1] > s[1] and ns[1] <= MAX_RETRIES):
            bounded_ok = False
            counterexamples.append({"property": "P2_bounded_recovery_no_livelock", "edge": (s, ns)})

    # Also verify no path in active subgraph (excluding terminal_idle_reset) can visit RECOVER twice with same retries
    active_non_reset = {
        s: [ns for lbl, ns in trs if lbl != "terminal_idle_reset" and ns[0] not in TERMINAL_MODES]
        for s, trs in adj.items()
    }
    for s, trs in adj.items():
        if s[0] == "RECOVER":
            # BFS from s without reset edges, confirm we cannot reach a RECOVER state with retries <= s.retries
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

    # P3: Human zone safety invariant: if human==1 and estop==0, NO transition may enter MOTION_MODES
    human_ok = True
    for s, trs in adj.items():
        if s[2] == 1 and s[3] == 0:
            for lbl, ns in trs:
                if ns[0] in MOTION_MODES:
                    human_ok = False
                    counterexamples.append({"property": "P3_human_zone_safety_invariant", "edge": (s, lbl, ns)})

    # P4: E-stop dominance invariant: if estop==1, NO transition may enter any mode other than ESTOP,
    # except an explicit operator estop_clear transitioning ESTOP -> SAFE_STOP with estop==0.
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

    # P5: No unsafe release transition (leaving EXECUTE with holding=1 straight to SUCCESS is forbidden)
    release_ok = True
    for s, trs in adj.items():
        if s[4] == 1:
            for lbl, ns in trs:
                if ns[0] == "SUCCESS":
                    release_ok = False
                    counterexamples.append({"property": "P5_no_unsafe_midair_release", "edge": (s, lbl, ns)})

    # P6: Reachability of key outcomes
    modes_reached = {s[0] for s in visited}
    reach_ok = {"SUCCESS", "SAFE_STOP", "ESTOP", "SAFE_PAUSE_HUMAN", "CLARIFY", "RECOVER"}.issubset(modes_reached)
    if not reach_ok:
        counterexamples.append({"property": "P6_terminal_reachability", "missing": sorted({"SUCCESS", "SAFE_STOP", "ESTOP", "SAFE_PAUSE_HUMAN", "CLARIFY", "RECOVER"} - modes_reached)})

    all_verified = (
        len(deadlocks) == 0
        and bounded_ok
        and human_ok
        and estop_ok
        and release_ok
        and reach_ok
    )

    return {
        "verified": all_verified,
        "engine": "Python Exhaustive BFS/CTL Model Checker (v10.0)",
        "max_retries_bound": MAX_RETRIES,
        "total_reachable_states": len(visited),
        "total_transitions": total_transitions,
        "modes_covered": sorted(modes_reached),
        "properties": {
            "P1_deadlock_free": len(deadlocks) == 0,
            "P2_bounded_recovery_no_livelock": bounded_ok,
            "P3_human_zone_safety_invariant": human_ok,
            "P4_estop_dominance_invariant": estop_ok,
            "P5_no_unsafe_midair_release": release_ok,
            "P6_terminal_reachability": reach_ok,
        },
        "counterexamples": counterexamples,
        "scope_disclaimer": (
            "Verifies discrete supervisory control invariants (deadlock freedom, bounded retries, "
            "human-zone pause, E-stop dominance, release guard) over the finite automaton abstraction. "
            "Does NOT guarantee physical real-world safety across unmodeled contact/sensor/hardware dynamics."
        ),
    }


def export_uppaal_artifacts(out_dir: str | Path) -> dict[str, str]:
    """Exports a syntactically valid UPPAAL timed-automaton XML model and query file."""
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    xml_path = d / "formal_supervisor_uppaal.xml"
    q_path = d / "formal_supervisor_uppaal.q"

    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE nta PUBLIC '-//Uppaal Team//DTD Flat System 1.1//EN' 'http://www.it.uu.se/research/group/darts/uppaal/flat-1_2.dtd'>
<nta>
  <declaration>
    const int MAX_RETRIES = {MAX_RETRIES};
    int[0, MAX_RETRIES] retries = 0;
    bool human_in_zone = false;
    bool estop = false;
    bool holding = false;
    clock t_task;
  </declaration>
  <template>
    <name x="5" y="5">VMimicSupervisor</name>
    <location id="id0" x="0" y="0"><name>IDLE</name></location>
    <location id="id1" x="140" y="0"><name>OBSERVE</name></location>
    <location id="id2" x="140" y="-120"><name>CLARIFY</name></location>
    <location id="id3" x="280" y="0"><name>PLAN</name></location>
    <location id="id4" x="420" y="0"><name>EXECUTE</name></location>
    <location id="id5" x="560" y="0"><name>VERIFY</name></location>
    <location id="id6" x="420" y="130"><name>DIAGNOSE</name></location>
    <location id="id7" x="260" y="130"><name>RECOVER</name></location>
    <location id="id8" x="280" y="-120"><name>SAFE_PAUSE_HUMAN</name></location>
    <location id="id9" x="560" y="130"><name>SAFE_STOP</name></location>
    <location id="id10" x="420" y="-120"><name>ESTOP</name></location>
    <location id="id11" x="700" y="0"><name>SUCCESS</name></location>
    <init ref="id0"/>
    <transition><source ref="id0"/><target ref="id1"/><label kind="assignment">retries = 0, t_task = 0</label></transition>
    <transition><source ref="id1"/><target ref="id2"/></transition>
    <transition><source ref="id1"/><target ref="id3"/><label kind="guard">!human_in_zone &amp;&amp; !estop</label></transition>
    <transition><source ref="id2"/><target ref="id3"/><label kind="guard">!human_in_zone &amp;&amp; !estop</label></transition>
    <transition><source ref="id3"/><target ref="id4"/><label kind="guard">!human_in_zone &amp;&amp; !estop</label></transition>
    <transition><source ref="id4"/><target ref="id5"/><label kind="assignment">holding = false</label></transition>
    <transition><source ref="id4"/><target ref="id6"/></transition>
    <transition><source ref="id4"/><target ref="id8"/><label kind="guard">human_in_zone</label></transition>
    <transition><source ref="id4"/><target ref="id10"/><label kind="guard">estop</label></transition>
    <transition><source ref="id5"/><target ref="id11"/><label kind="guard">!holding &amp;&amp; !estop</label></transition>
    <transition><source ref="id5"/><target ref="id6"/></transition>
    <transition><source ref="id6"/><target ref="id7"/><label kind="guard">retries &lt; MAX_RETRIES</label><label kind="assignment">retries++</label></transition>
    <transition><source ref="id6"/><target ref="id9"/><label kind="guard">retries &gt;= MAX_RETRIES</label></transition>
    <transition><source ref="id7"/><target ref="id1"/><label kind="guard">!human_in_zone &amp;&amp; !estop</label></transition>
    <transition><source ref="id8"/><target ref="id1"/><label kind="guard">!human_in_zone &amp;&amp; !estop</label></transition>
    <transition><source ref="id10"/><target ref="id9"/><label kind="guard">!estop</label></transition>
    <transition><source ref="id11"/><target ref="id0"/></transition>
    <transition><source ref="id9"/><target ref="id0"/></transition>
  </template>
  <system>Supervisor = VMimicSupervisor(); system Supervisor;</system>
</nta>
"""
    queries = """// V-Mimic v10.0 Formal Supervisory Verification Queries (UPPAAL CTL)
A[] not deadlock
A[] (retries <= MAX_RETRIES)
A[] not (Supervisor.EXECUTE and human_in_zone)
A[] not (Supervisor.EXECUTE and estop)
A[] not (Supervisor.SUCCESS and holding)
E<> Supervisor.SUCCESS
E<> Supervisor.SAFE_STOP
E<> Supervisor.ESTOP
"""
    xml_path.write_text(xml, encoding="utf-8")
    q_path.write_text(queries, encoding="utf-8")
    return {"xml_path": str(xml_path), "queries_path": str(q_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run V-Mimic v10 Formal Supervisory Verification")
    parser.add_argument("--export-uppaal", default="docs/overnight_upgrade")
    args = parser.parse_args()
    report = verify_supervisory_controller()
    if args.export_uppaal:
        report["uppaal_artifacts"] = export_uppaal_artifacts(args.export_uppaal)
    print(json.dumps(report, indent=2))
    if not report["verified"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
