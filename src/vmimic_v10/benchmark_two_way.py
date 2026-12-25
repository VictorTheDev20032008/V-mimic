"""
V-Mimic v10.1 — Two-way transfer benchmark
------------------------------------------
Teach each item ONCE (scripted simulated demo, table -> red tray), then in unseen layouts run
the same skill table -> red -> blue -> red without teaching again. Every leg is judged by
`IndependentTaskEvaluator`. A leg is only attempted if the previous one placed the item.

Simulation only. Seeds 5100.. are disjoint from the 7001.. seeds used to pick the carry speed.
The camera setup uses 5200.., because its first-look fix was diagnosed on 5100-5107.
Finished layouts are kept in `two_way_trials.jsonl`, so an interrupted run resumes where it stopped.

Run:
    .\\.venv\\Scripts\\python.exe -m src.vmimic_v10.benchmark_two_way --n 20 --workers 3
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path
from typing import Any

from .evaluator import IndependentTaskEvaluator, MuJoCoWarningTracker, TaskObjective, get_git_commit_short
from .object_centric_skill import CARRY_PEAK_SPEED_MPS, collect_teacher_demo, extract_object_centric_skill
from .recovery_bt import AutonomousStationExecutive
from .verified_vault import wilson_ci_95
from .vnpt_station_env import SceneConfig, VNPTStationEnv

OUT_DIR = Path(__file__).resolve().parents[2] / "outputs" / "v10_1_benchmarks"
OUT_PATH = OUT_DIR / "two_way_results.json"
TRIALS_PATH = OUT_DIR / "two_way_trials.jsonl"
OBJECTS = ("vnpt_modem", "power_adapter", "cable_pack", "sim_kit")
LEGS = (("table_to_red", "tray_red"), ("red_to_blue", "tray_blue"), ("blue_to_red", "tray_red"))
# (name, observation mode, embodiment, first seed)
SETUPS = (
    ("privileged_7dof", "PRIVILEGED_SIM", "vnpt_arm_7dof", 5100),
    ("camera_7dof", "RGB_CAMERA_PERCEPTION", "vnpt_arm_7dof", 5200),
    ("privileged_6dof", "PRIVILEGED_SIM", "compact_arm_6dof", 5100),
)


@lru_cache(maxsize=None)
def _taught_skill(obj_id: str) -> Any:
    env = VNPTStationEnv(SceneConfig(seed=1001, randomize=False, headless=True))
    try:
        skill = extract_object_centric_skill([collect_teacher_demo(env, obj_id, "tray_red")])
    finally:
        env.close()
    if not skill.valid:
        raise RuntimeError(f"teacher demo failed for {obj_id}")
    return skill


def _run_layout(setup: str, obs_mode: str, embodiment: str, obj_id: str, seed: int) -> list[dict[str, Any]]:
    skill = _taught_skill(obj_id)
    evaluator = IndependentTaskEvaluator()
    rows: list[dict[str, Any]] = []
    env = VNPTStationEnv(
        SceneConfig(seed=seed, randomize=True, embodiment=embodiment, headless=obs_mode == "PRIVILEGED_SIM")  # type: ignore[arg-type]
    )
    try:
        for leg, tray in LEGS:
            objective = TaskObjective(
                objective_id=f"two_way_{setup}_{obj_id}_{seed}_{leg}",
                intended_object_id=obj_id,
                intended_tray_id=tray,
                intended_rule="ALWAYS_COLOR_RED" if tray == "tray_red" else "ALWAYS_COLOR_BLUE",
                scenario_name="two_way",
                seed=seed,
                embodiment=embodiment,
                observation_mode=obs_mode,
            )
            with MuJoCoWarningTracker() as wt:
                trace = AutonomousStationExecutive(env).execute_skill(
                    skill,
                    strategy="object_centric",
                    observation_mode=obs_mode,  # type: ignore[arg-type]
                    target_tray_override=tray,
                    enable_recovery=True,
                    record_to_memory=False,
                    intended_objective=objective.to_dict(),
                )
                ev = evaluator.evaluate_trial(env, objective, trace.to_dict(), qacc_warnings=wt.warnings, settle_steps=20)
            rows.append({
                "setup": setup, "object": obj_id, "seed": seed, "leg": leg,
                "placed": bool(ev.ordinary_success), "clean": bool(ev.clean_completion),
                "retries": int(trace.retries_used), "failures": [str(f) for f in trace.failures_detected],
                "peak_transient_n": round(float(trace.peak_transient_force_n), 1),
            })
            if not ev.ordinary_success:
                break
    finally:
        env.close()
    return rows


def _rate(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    k, n = sum(r[key] for r in rows), len(rows)
    lo, hi = wilson_ci_95(k, n)
    return {"ok": k, "n": n, "ci95": [round(float(lo), 4), round(float(hi), 4)]}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=20)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--budget-s", type=float, default=float("inf"), help="stop starting new layouts after this long")
    a = p.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(ln) for ln in TRIALS_PATH.read_text(encoding="utf-8").splitlines()] if TRIALS_PATH.exists() else []
    done = {(r["setup"], r["object"], r["seed"]) for r in rows}
    planned = [(s, m, e, o, base + i) for i in range(a.n) for s, m, e, base in SETUPS for o in OBJECTS]
    todo = [c for c in planned if (c[0], c[3], c[4]) not in done]

    deadline = time.monotonic() + a.budget_s
    with ProcessPoolExecutor(max_workers=a.workers) as ex, TRIALS_PATH.open("a", encoding="utf-8") as fh:
        futures = [ex.submit(_run_layout, *c) for c in todo]
        for fut in as_completed(futures):
            if fut.cancelled():
                continue
            for row in fut.result():
                rows.append(row)
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            done.add((row["setup"], row["object"], row["seed"]))
            if time.monotonic() > deadline:
                for f in futures:
                    f.cancel()

    summary: dict[str, Any] = {}
    for setup, _, _, _ in SETUPS:
        sub = [r for r in rows if r["setup"] == setup]
        summary[setup] = {
            "all_legs": _rate(sub, "placed"),
            "all_legs_clean": _rate(sub, "clean"),
            "retries": sum(r["retries"] for r in sub),
            "by_leg": {leg: _rate([r for r in sub if r["leg"] == leg], "placed") for leg, _ in LEGS},
            "by_object": {o: _rate([r for r in sub if r["object"] == o], "placed") for o in OBJECTS},
            "failures": dict(Counter(f for r in sub if not r["placed"] for f in r["failures"])),
        }
    out = {
        "simulation_only": True,
        "git_commit": get_git_commit_short(),
        "carry_peak_speed_mps": CARRY_PEAK_SPEED_MPS,
        "seeds": {s: [base, base + a.n - 1] for s, _, _, base in SETUPS},
        "layouts_done": len(done),
        "layouts_planned": len(planned),
        "summary": summary,
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"done": f"{len(done)}/{len(planned)}", "summary": summary}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
