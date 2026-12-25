"""
V-Mimic v10.1 — How often does pointing (with or without speech) pick the right item and tray?
---------------------------------------------------------------------------------------------
A 3D hand model points at a printed-mat-sized sheet under a simulated webcam. The rendered pictures go through
the same code as the Studio: JPEG -> MediaPipe -> four-corner mapping -> hold -> item or tray. The positions of
items and trays come from the station's camera detector, on random layouts.

What this does NOT show: how well MediaPipe sees real hands, how real people aim, or speech recognition.
Assumptions: aim error 5 mm (1 sigma) on the A3 sheet, tremor 1.5 mm, corners clicked with 3 px error, and words
showing up 0.2-0.9 s after they are said. MediaPipe reads this robot-like model poorly: on practice pictures we
picked the finger pose it reads best and blurred the sharp joint gaps, so "not_seen" (no steady fingertip) says
little about real hands. Nobody corrects the aim here; in the Studio the user sees the cursor and can.

Run (about a minute):
    .\\.venv\\Scripts\\python.exe -m src.vmimic_v10.benchmark_talk_point
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import cv2
import mujoco
import numpy as np

from .evaluator import get_git_commit_short
from .perception import CameraObjectDetector
from .pointing import FingertipFinder, Hold, PointingTracker, items_at, table_to_mat, tray_at
from .station_commands import Scene, understand
from .verified_vault import wilson_ci_95
from .vnpt_station_env import SceneConfig, VNPTStationEnv

ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = ROOT / "outputs" / "v10_1_benchmarks" / "talk_point_results.json"
ITEMS = ("vnpt_modem", "power_adapter", "cable_pack", "sim_kit")
TRAYS = ("tray_red", "tray_blue")
SHEET_M = (0.390, 0.267)  # frame printed on the A3 mat
W, H = 640, 480
SKIN = [0.80, 0.60, 0.49, 1.0]
FOLDED = {
    "rh_A_FFJ3": 0.15, "rh_A_MFJ3": 1.1, "rh_A_MFJ0": 2.2, "rh_A_RFJ3": 1.2, "rh_A_RFJ0": 2.3, "rh_A_LFJ3": 1.2,
    "rh_A_LFJ0": 2.3, "rh_A_THJ4": 0.3, "rh_A_THJ1": 0.3,
}  # fmt: skip


def _turn(axis: tuple[float, float, float], angle: float) -> np.ndarray:
    q = np.zeros(4)
    mujoco.mju_axisAngle2Quat(q, np.array(axis, dtype=float), angle)
    return q


def _mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    q = np.zeros(4)
    mujoco.mju_mulQuat(q, a, b)
    return q


class PointingHandScene:
    """Skin-coloured Shadow Hand pointing down at a sheet on a table, seen by a webcam above it."""

    def __init__(self) -> None:
        spec = mujoco.MjSpec.from_file(str(ROOT / "assets" / "shadow_hand" / "right_hand.xml"))
        for mat in spec.materials:
            mat.rgba, mat.specular, mat.reflectance = SKIN, 0.05, 0.0
        look = {"rgba": SKIN, "contype": 0, "conaffinity": 0, "type": mujoco.mjtGeom.mjGEOM_CAPSULE}
        for body in spec.bodies:
            if body.name == "rh_forearm":  # a plain arm instead of the robot's motor housing
                for geom in body.geoms:
                    geom.rgba = [0, 0, 0, 0]
                body.add_geom(fromto=[0, 0, 0.02, 0, 0, 0.21], size=[0.026, 0, 0], **look)
            if body.name == "rh_wrist":
                body.add_geom(fromto=[0, 0, -0.02, 0, 0, 0.05], size=[0.025, 0, 0], **look)
        flat = {"type": mujoco.mjtGeom.mjGEOM_BOX, "contype": 0, "conaffinity": 0}
        spec.worldbody.add_geom(size=[0.8, 0.8, 0.01], pos=[0, 0, -0.012], rgba=[0.55, 0.42, 0.32, 1], **flat)
        spec.worldbody.add_geom(size=[0.21, 0.1485, 0.001], pos=[0, 0, -0.001], rgba=[0.95, 0.95, 0.94, 1], **flat)
        spec.worldbody.add_light(pos=[0.3, 0.4, 1.4], dir=[-0.2, -0.3, -1], diffuse=[0.5, 0.5, 0.5])
        spec.worldbody.add_camera(name="webcam", pos=[0, 0, 0.62], fovy=45)
        spec.visual.headlight.ambient, spec.visual.headlight.diffuse = [0.4] * 3, [0.25] * 3
        spec.visual.global_.offwidth, spec.visual.global_.offheight = W, H
        self.model = m = spec.compile()
        self.data = d = mujoco.MjData(m)
        m.opt.gravity[:] = 0
        body_id = lambda name: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, name)  # noqa: E731
        self.base, self.tip_body = body_id("rh_forearm"), body_id("rh_ffdistal")
        for i in range(m.nu):
            d.ctrl[i] = FOLDED.get(mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_ACTUATOR, i), 0.0)
        for _ in range(1500):
            mujoco.mj_step(m, d)
        self.renderer = mujoco.Renderer(m, H, W)

    def set_webcam(self, pos: np.ndarray, tilt: float, turn: float) -> None:
        self.model.cam_pos[0] = pos
        self.model.cam_quat[0] = _mul(_turn((0, 0, 1), turn), _turn((1, 0, 0), tilt))
        mujoco.mj_forward(self.model, self.data)

    def to_picture(self, xy: tuple[float, float]) -> tuple[float, float]:
        """Sheet point -> fractions of the webcam picture."""
        p = self.data.cam_xmat[0].reshape(3, 3).T @ (np.array([*xy, 0.0]) - self.data.cam_xpos[0])
        f = 0.5 / np.tan(np.radians(22.5))
        return float(0.5 - f * p[0] / p[2] * H / W), float(0.5 + f * p[1] / p[2])

    def picture(self, xy: tuple[float, float], yaw: float, pitch: float, roll: float) -> np.ndarray:
        """RGB webcam picture with the index fingertip 1 cm above `xy` on the sheet."""
        m, d = self.model, self.data
        m.body_quat[self.base] = _mul(_turn((0, 0, 1), yaw), _mul(_turn((1, 0, 0), -np.pi / 2 - pitch), _turn((0, 0, 1), np.pi / 2 + roll)))
        m.body_pos[self.base] = 0
        mujoco.mj_kinematics(m, d)
        tip = d.xpos[self.tip_body] + d.xmat[self.tip_body].reshape(3, 3) @ [0, 0, 0.026]
        m.body_pos[self.base] = np.array([*xy, 0.010]) - tip
        mujoco.mj_forward(m, d)
        self.renderer.update_scene(d, camera="webcam")
        rgb = self.renderer.render()
        if rgb.max() == 0:
            raise RuntimeError("The webcam picture came out black.")
        return cv2.GaussianBlur(rgb, (0, 0), 3.0)


def to_sheet(x: float, y: float) -> tuple[float, float]:
    """Robot table -> metres on the sheet (sheet centre is 0, 0; away from the user is +y)."""
    a, b = table_to_mat(x, y)
    return (a - 0.5) * SHEET_M[0], (0.5 - b) * SHEET_M[1]


def sheet_corners(hand: PointingHandScene) -> list[tuple[float, float]]:
    w, h = SHEET_M[0] / 2, SHEET_M[1] / 2
    return [hand.to_picture(c) for c in ((-w, h), (w, h), (w, -h), (-w, -h))]


def _layout(env: VNPTStationEnv, seed: int) -> tuple[dict[str, Any], dict[str, Any]]:
    env.build(SceneConfig(seed=seed, randomize=True, include_distractor=True))
    det = CameraObjectDetector().detect_scene(env)
    return det["objects"], det["trays"]


def _rate(rows: list[str]) -> dict[str, Any]:
    n, c = len(rows), Counter(rows)
    lo, hi = wilson_ci_95(c["right"], n)
    return {"right": c["right"], "asked": c["asked"], "wrong": c["wrong"], "not_seen": c["not_seen"], "n": n, "ci95": [round(float(lo), 4), round(float(hi), 4)]}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--layouts", type=int, default=20)
    p.add_argument("--seed", type=int, default=6100)
    a = p.parse_args()
    rng = np.random.default_rng(a.seed)
    env = VNPTStationEnv(SceneConfig(seed=a.seed, randomize=True))
    layouts = [_layout(env, a.seed + k) for k in range(a.layouts)]
    env.close()
    # Only now: rebuilding the station takes the drawing context away and would leave these pictures black.
    hand, finger = PointingHandScene(), FingertipFinder()
    pointing: dict[str, list[str]] = {"item": [], "tray": []}
    spoken: list[str] = []
    tip_err_mm: list[float] = []
    frames = frames_seen = 0

    for objects, trays in layouts:
        hand.set_webcam(np.array([*rng.normal(0, 0.03, 2), rng.uniform(0.60, 0.68)]), rng.uniform(-0.12, 0.12), rng.uniform(-0.1, 0.1))
        clicked = [(u + rng.normal(0, 3 / W), v + rng.normal(0, 3 / H)) for u, v in sheet_corners(hand)]
        held: dict[str, tuple[float, float] | None] = {}
        for target in (*ITEMS, *TRAYS):
            kind = "tray" if target in TRAYS else "item"
            if target not in (trays if kind == "tray" else objects):
                continue
            centre = np.array(to_sheet(*(trays[target]["pos"] if kind == "tray" else objects[target]["pos_xyz"])[:2]))
            aim = centre + rng.normal(0, 0.005, 2)
            yaw, pitch, roll = rng.uniform(-0.8, 0.8), rng.uniform(0.3, 0.8), rng.uniform(-0.4, 0.4)
            tracker = PointingTracker(clicked)
            for i in range(7):
                spot = aim + rng.normal(0, 0.0015, 2)
                rgb = hand.picture((spot[0], spot[1]), yaw, pitch, roll)
                tip = finger.find(cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes())
                tracker.update(0.12 * i, tip)
                frames, frames_seen = frames + 1, frames_seen + (tip is not None)
                if tracker.xy is not None:
                    tip_err_mm.append(1000 * float(np.linalg.norm(np.array(to_sheet(*tracker.xy)) - spot)))
            place = tracker.holds[-1].xy if tracker.holds else None
            held[target] = place
            if place is None:
                pointing[kind].append("not_seen")
                continue
            hit = items_at(place, objects) if kind == "item" else [t for t in [tray_at(place, trays)] if t]
            pointing[kind].append("right" if hit == [target] else "asked" if target in hit or not hit else "wrong")

        # "bỏ cái này vào đây" with the holds measured above, for every item and tray in this layout
        for item in ITEMS:
            for tray in TRAYS:
                if held.get(item) is None or held.get(tray) is None:
                    spoken.append("not_seen")
                    continue
                said = [0.2, 0.4, 0.6, 1.5, 1.7]  # seconds at which each word is said; the finger moves in between
                shown = [t + rng.uniform(0.2, 0.9) for t in said]
                now = max(shown) + 0.3
                scene = Scene(objects, trays, [Hold(0.0, 0.9, held[item]), Hold(1.3, 2.1, held[tray])], now, frozenset(ITEMS))  # type: ignore[arg-type]
                r = understand("bỏ cái này vào đây", scene, [now - t for t in shown])
                # An item already in that tray is refused, which is right.
                ok = (r.status == "proposed" and (r.obj_id, r.tray_id) == (item, tray)) or "đã nằm trong" in r.message_vi
                spoken.append("right" if ok else "wrong" if r.status == "proposed" else "asked")

    out = {
        "simulation_only": True,
        "real_people_tested": 0,
        "git_commit": get_git_commit_short(),
        "seeds": [a.seed, a.seed + a.layouts - 1],
        "pointing_at_item": _rate(pointing["item"]),
        "pointing_at_tray": _rate(pointing["tray"]),
        "speech_plus_pointing": _rate(spoken),
        "webcam_pictures": {"n": frames, "hand_seen": frames_seen},
        "fingertip_error_mm_on_a3": {"median": round(float(np.median(tip_err_mm)), 1), "p95": round(float(np.percentile(tip_err_mm, 95)), 1)},
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
