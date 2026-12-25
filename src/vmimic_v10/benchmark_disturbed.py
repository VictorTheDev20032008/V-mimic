"""
V-Mimic v10.1 — Disturbed-run benchmark
---------------------------------------
Something goes wrong while the robot is moving the modem to the red tray: the item is pushed away before or
during the grasp, it is knocked out of the jaws, the path is blocked, or the tray is moved. Same disturbances
and same layouts (5400..) as experiment D of `benchmark_v10_1.py`, whose 31/50 was measured before the carry
speed fix and before the held item was lifted gently after a fault. The camera setup uses new layouts, 5500...

Simulation only. The gentle lift was diagnosed on seeds 3003, 3004 and 3101-3108.

Run:
    .\\.venv\\Scripts\\python.exe -m src.vmimic_v10.benchmark_disturbed --n 10 --workers 4
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import numpy as np

from .benchmark_two_way import OUT_DIR, _rate, _taught_skill
from .evaluator import IndependentTaskEvaluator, MuJoCoWarningTracker, TaskObjective, get_git_commit_short
from .recovery_bt import AutonomousStationExecutive
from .vnpt_station_env import SceneConfig, VNPTStationEnv

OUT_PATH = OUT_DIR / "disturbed_results.json"
ITEM = "vnpt_modem"
MODES = ("object_moved", "grasp_missed", "object_dropped", "obstacle", "target_moved")
SETUPS = (("privileged", "PRIVILEGED_SIM", 5400), ("camera", "RGB_CAMERA_PERCEPTION", 5500))


def _disturb(mode: str, step: int, e: VNPTStationEnv) -> dict[str, Any] | None:
    if mode == "object_moved" and step == 10:
        return e.disturb_move_object(ITEM, dx=0.045, dy=-0.045, dyaw=0.0)
    if mode == "grasp_missed" and step == 26:
        return e.disturb_move_object(ITEM, dx=0.038, dy=0.040, dyaw=0.0)
    if mode == "object_dropped" and step >= 52:
        if e.is_object_grasped(ITEM) and float(e.get_object_pose(ITEM)[0][2]) > 0.08:
            return e.disturb_drop_object(ITEM)
    if mode == "obstacle" and step == 55:
        return e.disturb_place_obstacle((0.12, 0.11, 0.072))
    if mode == "target_moved" and step == 60:
        blue_y = float(e.trays_meta["tray_blue"]["pos"][1])
        return e.disturb_move_tray("tray_red", (0.24, float(np.clip(blue_y + 0.21, 0.05, 0.22))))
    return None


def _run(setup: str, obs_mode: str, mode: str, seed: int) -> dict[str, Any]:
    skill = _taught_skill(ITEM)
    objective = TaskObjective(
        objective_id=f"disturbed_{setup}_{mode}_{seed}",
        intended_object_id=ITEM,
        intended_tray_id="tray_red",
        intended_rule="ALWAYS_COLOR_RED",
        scenario_name=f"disturbance_{mode}",
        seed=seed,
        embodiment="vnpt_arm_7dof",
        observation_mode=obs_mode,
    )
    fired: list[int] = []

    def _mid(step: int, e: VNPTStationEnv) -> dict[str, Any] | None:
        out = None if fired else _disturb(mode, step, e)
        if out is not None:
            fired.append(step)
        return out

    env = VNPTStationEnv(SceneConfig(seed=seed, randomize=True, headless=obs_mode == "PRIVILEGED_SIM"))
    try:
        with MuJoCoWarningTracker() as wt:
            trace = AutonomousStationExecutive(env).execute_skill(
                skill,
                strategy="object_centric",
                observation_mode=obs_mode,  # type: ignore[arg-type]
                target_tray_override="tray_red",
                enable_recovery=True,
                record_to_memory=False,
                mid_step_disturbance=_mid,
                intended_objective=objective.to_dict(),
            )
            ev = IndependentTaskEvaluator().evaluate_trial(env, objective, trace.to_dict(), qacc_warnings=wt.warnings, settle_steps=20)
    finally:
        env.close()
    return {
        "setup": setup, "mode": mode, "seed": seed, "disturbed": bool(fired),
        "placed": bool(ev.ordinary_success), "clean": bool(ev.clean_completion), "final_mode": trace.final_mode,
        "retries": int(trace.retries_used), "failures": [str(f) for f in trace.failures_detected],
        "peak_transient_n": round(float(trace.peak_transient_force_n), 1),
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=10, help="layouts per kind of disturbance")
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()

    jobs = [(s, m, mode, base + mi * 20 + k) for s, m, base in SETUPS for mi, mode in enumerate(MODES) for k in range(a.n)]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        rows = list(ex.map(_run, *zip(*jobs)))

    summary: dict[str, Any] = {}
    for setup, _, _ in SETUPS:
        sub = [r for r in rows if r["setup"] == setup]
        lost = [r for r in sub if not r["placed"]]
        summary[setup] = {
            "placed": _rate(sub, "placed"),
            "clean": _rate(sub, "clean"),
            "disturbance_happened": sum(r["disturbed"] for r in sub),
            "not_placed_stopped_safely_or_asked": sum(r["final_mode"] in ("SAFE_STOP", "CLARIFY") for r in lost),
            "not_placed": len(lost),
            "by_mode": {m: _rate([r for r in sub if r["mode"] == m], "placed") for m in MODES},
        }
    out = {"simulation_only": True, "git_commit": get_git_commit_short(), "summary": summary, "trials": rows}
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
