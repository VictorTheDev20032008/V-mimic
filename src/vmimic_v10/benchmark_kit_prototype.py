"""
V-Mimic v10.1 — Kit packing prototype (groundwork for the Round 2 "create a kit by pointing" MVP)
------------------------------------------------------------------------------------------------
Can skills that were taught once per item, one item per tray, pack THREE items into one kit box and
then put every item back where it came from ("làm ngược lại")?

This is a prototype, not a Studio feature. Nothing here is imported by the Studio or by the robot
code: the differences below are applied only inside `kit_mode()` and undone afterwards.
  * The red tray becomes a 22 x 14 cm kit box at a known spot, one slot per item, all in one row.
  * Fingers open only as wide as the item needs, so they fit between neighbours.
  * Items are carried at 0.20 m/s and turned at 0.7 rad/s; at the normal 0.35 m/s they slip in the jaws.
  * The approach to an item takes longer when the arm starts far away. With the normal fixed 0.48 s the arm is
    still sliding sideways when it goes down, and the fingers hit the item.
  * "Back" means the spot where the robot first saw the item.
There is no speech, pointing or kit naming here. Simulation only.

These settings were chosen on seeds 7300-7307. A first measurement on seeds 7400.. and 7500.. packed 25/25 and
24/25 full kits, but in camera mode only 7/24 kits came back complete: the end of the box was outside the area the
camera looks at, and the approach was too fast. Both were fixed on 7300-7307, so the reported results use new
seeds, 7600.. and 7700...

Run:
    .\\.venv\\Scripts\\python.exe -m src.vmimic_v10.benchmark_kit_prototype --n 25 --workers 6
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import patch

import numpy as np

from . import object_centric_skill, recovery_bt, vnpt_station_env
from .benchmark_two_way import _taught_skill
from .evaluator import get_git_commit_short
from .object_centric_skill import CONTROL_TICK_S, plan_reanchored_waypoints
from .recovery_bt import AutonomousStationExecutive
from .verified_vault import wilson_ci_95
from .vnpt_station_env import SceneConfig, VNPTStationEnv

OUT_PATH = Path(__file__).resolve().parents[2] / "outputs" / "v10_1_benchmarks" / "kit_prototype_results.json"
KIT_ITEMS = ("vnpt_modem", "cable_pack", "power_adapter")
BOX_HALF_XY = (0.110, 0.070)
BOX_XY = (0.245, 0.16)
CARRY_SPEED_MPS = 0.20
APPROACH_SPEED_MPS = 0.50
TURN_SPEED_RAD_S = 0.7
FINGER_CLEARANCE_M = 0.008
PLACE_LOWER_M = 0.005
BACK_TOLERANCE_M = 0.02
HARD_CONTACT_N = 38.0
# (name, observation mode, first seed)
SETUPS = (("privileged_7dof", "PRIVILEGED_SIM", 7600), ("camera_7dof", "RGB_CAMERA_PERCEPTION", 7700))


def _box_xml(name: str, x: float, y: float, rgba: str) -> str:
    """The normal tray, with the red one stretched along X into the kit box."""
    xml = _tray_xml(name, x, y, rgba)
    if name != "tray_red":
        return xml
    half, wall, long = vnpt_station_env.TRAY_INNER_HALF, vnpt_station_env.TRAY_WALL_T, BOX_HALF_XY[0]
    for sign in ("", "-"):
        xml = xml.replace(f'pos="{sign}{half + wall:.4f} 0', f'pos="{sign}{long + wall:.4f} 0')
    return xml.replace(f'size="{half:.4f} ', f'size="{long:.4f} ')


_tray_xml = vnpt_station_env._hollow_tray_xml


class KitStationEnv(VNPTStationEnv):
    """Station whose red tray is the kit box. Containment is judged against the box, or the original spot."""

    def _footprint_contained_in_tray(self, opos: Any, oyaw: float, half_xy: Any, tpos: Any, tol: float = 0.002) -> bool:
        home = self.trays_meta.get("home")
        if home is not None and math.hypot(home["pos"][0] - tpos[0], home["pos"][1] - tpos[1]) < 1e-6:
            return math.hypot(opos[0] - tpos[0], opos[1] - tpos[1]) <= BACK_TOLERANCE_M
        bx, by = self.trays_meta["tray_red"]["pos"][:2]
        if abs(tpos[0] - bx) > BOX_HALF_XY[0] or abs(tpos[1] - by) > BOX_HALF_XY[1]:
            return super()._footprint_contained_in_tray(opos, oyaw, half_xy, tpos, tol)
        c, s = math.cos(oyaw), math.sin(oyaw)
        corners = [(i * half_xy[0], j * half_xy[1]) for i in (-1, 1) for j in (-1, 1)]
        return all(
            abs(opos[0] + c * u - s * v - bx) <= BOX_HALF_XY[0] + tol and abs(opos[1] + s * u + c * v - by) <= BOX_HALF_XY[1] + tol
            for u, v in corners
        )


class KitExecutive(AutonomousStationExecutive):
    """Places at one named spot (a slot of the box, or the item's original place) with a chosen angle."""

    def go(self, obj_id: str, name: str, xy: tuple[float, float], yaw: float, item_width: float, obs_mode: str) -> Any:
        in_box = name == "slot"
        target = {"pos": [xy[0], xy[1], 0.005 if in_box else 0.0], "color": "", "category": name, "radius": 0.07}
        self._target = {name: target}
        self.env.trays_meta[name] = target

        # Finger opening that leaves FINGER_CLEARANCE_M on each side of the item, as a [-1, 1] command.
        travel = self.env.gap - 0.004
        jaw = float(np.clip(2 * (self.env.gap - 0.006 - item_width / 2 - FINGER_CLEARANCE_M) / travel - 1, -1.0, -0.05))

        def _plan(skill: Any, **kw: Any) -> list[dict[str, Any]]:
            out: list[dict[str, Any]] = []
            start = self.env.get_eef_pos()
            for wp in plan_reanchored_waypoints(skill, **kw):
                stage, x, y, z = wp["stage"], *wp["pos"]
                if stage == "APPROACH":  # far starts need more time, or the arm is still sliding sideways when it goes down
                    far = math.dist(start, wp["pos"])
                    wp["steps"] = max(wp["steps"], math.ceil(0.5 * math.pi * far / (APPROACH_SPEED_MPS * CONTROL_TICK_S)))
                if stage in ("TRANSPORT", "PLACE", "RETREAT"):
                    turn = (yaw - wp["yaw"] + math.pi / 2) % math.pi - math.pi / 2  # a parallel jaw is the same after 180 deg
                    if stage == "TRANSPORT":
                        wp["steps"] = max(wp["steps"], math.ceil(0.5 * math.pi * abs(turn) / (TURN_SPEED_RAD_S * CONTROL_TICK_S)))
                    wp["yaw"] += turn
                if stage == "PLACE" and in_box:
                    wp["pos"] = [x, y, z - PLACE_LOWER_M]
                if stage != "RETREAT" and wp["grip"] < 0:
                    wp["grip"] = jaw
                if stage == "RETREAT":  # leave the box before opening the fingers fully
                    out.append({**wp, "pos": [x, y, z - 0.02], "grip": jaw})
                out.append(wp)
            return out

        try:
            with patch.object(recovery_bt, "plan_reanchored_waypoints", _plan):
                return self.execute_skill(
                    _taught_skill(obj_id), observation_mode=obs_mode, target_tray_override=name, record_to_memory=False  # type: ignore[arg-type]
                )
        finally:
            self.env.trays_meta.pop(name)

    def observe(self, *a: Any, **k: Any) -> dict[str, Any]:
        seen = super().observe(*a, **k)
        if getattr(self, "_target", None):
            seen["trays"] = self._target  # the box spot is known and "home" was remembered, neither is re-detected
        return seen


@contextmanager
def kit_mode() -> Iterator[None]:
    for item in KIT_ITEMS:
        _taught_skill(item)  # taught in the normal station, before anything below changes
    with (
        patch.object(vnpt_station_env, "_hollow_tray_xml", _box_xml),
        patch.object(object_centric_skill, "CARRY_PEAK_SPEED_MPS", CARRY_SPEED_MPS),
    ):
        yield


def kit_scene(seed: int, **kw: Any) -> SceneConfig:
    return SceneConfig(seed=seed, randomize=True, tray_red_xy=BOX_XY, include_distractor=False, **kw)


def look(env: KitStationEnv, obs_mode: str) -> dict[str, dict[str, Any]]:
    """First look at the table: where each item is, its angle and its size. Camera mode uses only the image."""
    if obs_mode == "PRIVILEGED_SIM":
        return {o: {"xy": tuple(env.get_object_pose(o)[0][:2]), "yaw": env.get_object_pose(o)[1], "size": env.items_meta[o]["dims"][:2]} for o in KIT_ITEMS}
    seen = AutonomousStationExecutive(env).observe(obs_mode)["objects"]  # type: ignore[arg-type]
    return {o: {"xy": tuple(seen[o]["pos_xyz"][:2]), "yaw": seen[o]["yaw_rad"], "size": seen[o]["dims_xyz"][:2]} for o in KIT_ITEMS if o in seen}


def pack(env: KitStationEnv, seen: dict[str, dict[str, Any]], obs_mode: str) -> list[Any]:
    """Pack the items in one row, evenly spaced along the box."""
    bx, by = env.trays_meta["tray_red"]["pos"][:2]
    lengths = [seen[o]["size"][0] for o in KIT_ITEMS]
    gap = (2 * BOX_HALF_XY[0] - sum(lengths)) / (len(KIT_ITEMS) + 1)
    x, traces = bx - BOX_HALF_XY[0], []
    for o, length in zip(KIT_ITEMS, lengths, strict=True):
        traces.append(KitExecutive(env).go(o, "slot", (x + gap + length / 2, by), 0.0, seen[o]["size"][1], obs_mode))
        x += gap + length
    return traces


def put_back(env: KitStationEnv, seen: dict[str, dict[str, Any]], obs_mode: str) -> list[Any]:
    """'Làm ngược lại': last item in, first item out, each to the spot where it was first seen."""
    return [KitExecutive(env).go(o, "home", seen[o]["xy"], seen[o]["yaw"], seen[o]["size"][1], obs_mode) for o in reversed(KIT_ITEMS)]


def _run_kit(job: tuple[str, str, int]) -> dict[str, Any]:
    setup, obs_mode, seed = job
    row: dict[str, Any] = {"setup": setup, "seed": seed, "packed": 0, "returned": None, "back_error_cm": None, "failures": []}
    with kit_mode():
        env = KitStationEnv(kit_scene(seed, headless=obs_mode == "PRIVILEGED_SIM"))
        try:
            start = {o: env.get_object_pose(o)[0][:2].copy() for o in KIT_ITEMS}  # for judging only
            seen = look(env, obs_mode)
            if len(seen) < len(KIT_ITEMS):
                return {**row, "failures": ["ITEM_NOT_SEEN"]}
            traces = pack(env, seen, obs_mode)
            row["packed"] = sum(env.verify_task_success(o, "tray_red", settle_steps=20)["passed"] for o in KIT_ITEMS)
            row["pack_peak_n"] = round(max(float(t.peak_transient_force_n) for t in traces), 1)
            if row["packed"] == len(KIT_ITEMS):
                back = put_back(env, seen, obs_mode)
                env.settle(20)
                err = [float(np.linalg.norm(env.get_object_pose(o)[0][:2] - start[o])) for o in KIT_ITEMS]
                row["returned"] = sum(e <= BACK_TOLERANCE_M for e in err)
                row["back_error_cm"] = [round(100 * e, 2) for e in err]
                row["back_peak_n"] = round(max(float(t.peak_transient_force_n) for t in back), 1)
                traces += back
            row["failures"] = [str(f) for t in traces for f in t.failures_detected]
        finally:
            env.close()
    return row


def _share(k: int, n: int) -> dict[str, Any]:
    lo, hi = wilson_ci_95(k, n)
    return {"ok": k, "n": n, "ci95": [round(float(lo), 4), round(float(hi), 4)]}


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    m = len(KIT_ITEMS)
    full = [r for r in rows if r["packed"] == m]
    return {
        "full_kits": _share(len(full), len(rows)),
        "items_packed": _share(sum(r["packed"] for r in rows), m * len(rows)),
        "full_returns": _share(sum(r["returned"] == m for r in full), len(full)),
        "items_returned": _share(sum(r["returned"] for r in full), m * len(full)),
        "full_kits_without_hard_contact": _share(sum(r["pack_peak_n"] <= HARD_CONTACT_N for r in full), len(rows)),
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=25)
    p.add_argument("--workers", type=int, default=6)
    a = p.parse_args()
    jobs = [(name, mode, seed0 + i) for name, mode, seed0 in SETUPS for i in range(a.n)]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(_run_kit, jobs))
    summary = {name: summarize([r for r in rows if r["setup"] == name]) for name, _, _ in SETUPS}
    OUT_PATH.write_text(
        json.dumps(
            {
                "about": "Prototype: 3 items taught one by one, packed into one 22x14 cm box, then put back. Simulation only. Not a Studio feature.",
                "git_commit": get_git_commit_short(),
                "items": KIT_ITEMS,
                "box_position": "known in both setups; item positions, angles and sizes come from the setup's observation mode",
                "back_tolerance_m": BACK_TOLERANCE_M,
                "hard_contact_n": HARD_CONTACT_N,
                "summary": summary,
                "trials": rows,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    for name, s in summary.items():
        print(name, {k: f"{v['ok']}/{v['n']}" for k, v in s.items()})


if __name__ == "__main__":
    main()
