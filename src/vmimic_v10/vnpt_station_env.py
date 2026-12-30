"""
V-Mimic v10.0 — VNPT Internet Equipment Preparation Station (MuJoCo Environment)
---------------------------------------------------------------------------------
Directly aligned with VNPT AI Hackathon 2026 Problem 05 (Physical AI for service
centers, retail stores, and transaction points).

Features:
  - 100% real rigid-body MuJoCo contact physics (freejoint objects, hollow-walled
    trays, compliant parallel-jaw gripper, zero magic welds).
  - Dual robot embodiments for genuine cross-embodiment transfer:
      * `vnpt_arm_7dof`    : Industrial 7-DOF articulated service arm (longer reach)
      * `compact_arm_6dof` : Compact 6-DOF counter arm (shorter links, different mount)
  - Equipment kit items:
      * `vnpt_modem`     (white Wi-Fi ONT modem w/ green LED, fragile force limit 22 N)
      * `power_adapter`  (charcoal 12V power brick, heavier)
      * `cable_pack`     (amber fiber/LAN cable box)
      * `sim_kit`        (cyan activation/SIM pack)
      * `distractor_box` (purple unrelated retail accessory)
  - Interactive disturbances (callable before or mid-execution):
      * move_object, drop_object, place_obstacle, clear_obstacle,
        move_tray / swap_trays, set_human_intrusion.
  - Strict post-release settle verification (`verify_task_success`).
"""

from __future__ import annotations

import math
import threading
from collections import deque
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import mujoco
import numpy as np

Embodiment = Literal["vnpt_arm_7dof", "compact_arm_6dof"]

_FRANKA_MESH_DIR = Path(__file__).resolve().parents[2] / "assets" / "franka_panda" / "meshes"
_FRANKA_MESH_CACHE: dict[str, bytes] | None = None

_FRANKA_LINK_GROUPS: dict[str, list[tuple[str, str]]] = {
    "link0": [("off_white", "panda_off_white"), ("black", "panda_black"), ("white", "panda_white")],
    "link1": [("white", "panda_white")],
    "link2": [("white", "panda_white")],
    "link3": [("white", "panda_white"), ("black", "panda_black")],
    "link4": [("white", "panda_white"), ("black", "panda_black")],
    "link5": [("black", "panda_black"), ("white", "panda_white")],
    "link6": [
        ("off_white", "panda_off_white"),
        ("white", "panda_white"),
        ("black", "panda_black"),
        ("light_blue", "panda_light_blue"),
        ("green", "panda_green"),
    ],
    "link7": [("white", "panda_white"), ("black", "panda_black")],
    "hand": [("off_white", "panda_off_white"), ("black", "panda_black"), ("white", "panda_white")],
    "finger": [("off_white", "panda_off_white"), ("black", "panda_black")],
}


def _load_franka_mesh_assets() -> dict[str, bytes]:
    global _FRANKA_MESH_CACHE
    if _FRANKA_MESH_CACHE is not None:
        return _FRANKA_MESH_CACHE
    if not _FRANKA_MESH_DIR.exists():
        _FRANKA_MESH_CACHE = {}
        return _FRANKA_MESH_CACHE
    loaded: dict[str, bytes] = {}
    for link, groups in _FRANKA_LINK_GROUPS.items():
        for suffix, _ in groups:
            fname = f"{link}_{suffix}.msh"
            fpath = _FRANKA_MESH_DIR / fname
            if not fpath.exists():
                _FRANKA_MESH_CACHE = {}
                return _FRANKA_MESH_CACHE
            loaded[fname] = fpath.read_bytes()
    _FRANKA_MESH_CACHE = loaded
    return _FRANKA_MESH_CACHE

# Canonical item base half-sizes (hx, hy, hz) in meters, mass (kg), fragile flag
ITEM_SPECS: dict[str, dict[str, Any]] = {
    "vnpt_modem": {
        "half_size": (0.036, 0.025, 0.014),
        "mass": 0.085,
        "fragile": True,
        "force_limit_n": 22.0,
        "rgba": "0.97 0.98 0.99 1",
        "category": "fiber_home",
        "label_vi": "Modem Wi-Fi VNPT",
        "default_xy": (0.04, 0.08),
    },
    "power_adapter": {
        "half_size": (0.026, 0.020, 0.016),
        "mass": 0.115,
        "fragile": False,
        "force_limit_n": 34.0,
        "rgba": "0.13 0.15 0.19 1",
        "category": "fiber_home",
        "label_vi": "Nguồn 12V",
        "default_xy": (0.03, -0.09),
    },
    "cable_pack": {
        "half_size": (0.024, 0.024, 0.014),
        "mass": 0.065,
        "fragile": False,
        "force_limit_n": 30.0,
        "rgba": "0.95 0.68 0.08 1",
        "category": "fiber_home",
        "label_vi": "Hộp cáp quang/LAN",
        "default_xy": (-0.03, 0.00),
    },
    "sim_kit": {
        "half_size": (0.028, 0.020, 0.011),
        "mass": 0.035,
        "fragile": True,
        "force_limit_n": 20.0,
        "rgba": "0.08 0.78 0.90 1",
        "category": "express_business",
        "label_vi": "Bộ SIM kích hoạt",
        "default_xy": (0.10, -0.01),
    },
    "distractor_box": {
        "half_size": (0.022, 0.022, 0.015),
        "mass": 0.060,
        "fragile": False,
        "force_limit_n": 30.0,
        "rgba": "0.64 0.28 0.88 1",
        "category": "accessory",
        "label_vi": "Phụ kiện khác (nhiễu)",
        "default_xy": (0.01, 0.21),
    },
}

EMBODIMENT_SPECS: dict[str, dict[str, Any]] = {
    "vnpt_arm_7dof": {
        "base_pos": (-0.34, 0.0, 0.0),
        "shoulder_z": 0.16,
        "upper_len": 0.39,
        "forearm_len": 0.37,
        "has_elbow_twist": True,
        "use_franka_panda": True,
        "grip_max_half_gap": 0.048,
        "q_home": np.array([0.0, -0.45, 0.0, -2.20, 0.0, 1.75, 0.7854], dtype=np.float64),
        "accent_rgba": "0.08 0.56 0.92 1",
    },
    "compact_arm_6dof": {
        "base_pos": (-0.24, 0.0, 0.0),
        "shoulder_z": 0.14,
        "upper_len": 0.35,
        "forearm_len": 0.34,
        "has_elbow_twist": False,
        "use_franka_panda": False,
        "grip_max_half_gap": 0.045,
        "q_home": np.array([-0.55, -0.30, 1.30, 1.25, 0.0, 0.0], dtype=np.float64),
        "accent_rgba": "0.08 0.72 0.52 1",
    },
}

TRAY_INNER_HALF = 0.070
TRAY_WALL_H = 0.017
TRAY_WALL_T = 0.005
KIT_BOX_HALF_XY: tuple[float, float] = (0.110, 0.070)
KIT_BOX_XY: tuple[float, float] = (0.240, 0.16)


@dataclass
class SceneConfig:
    seed: int = 42
    embodiment: Embodiment = "vnpt_arm_7dof"
    target_object: str = "vnpt_modem"
    swap_trays: bool = False
    tray_red_xy: tuple[float, float] = (0.21, 0.16)
    tray_blue_xy: tuple[float, float] = (0.21, -0.16)
    kit_box_mode: bool = False
    kit_box_tray_id: str = "tray_red"
    include_distractor: bool = True
    randomize: bool = True
    pos_jitter_x: float = 0.045
    pos_jitter_y: float = 0.055
    tray_jitter_xy: float = 0.025
    yaw_range_rad: float = 0.55
    dim_scale_range: tuple[float, float] = (0.90, 1.12)
    mass_scale_range: tuple[float, float] = (0.78, 1.28)
    friction_scale_range: tuple[float, float] = (0.72, 1.32)
    camera_width: int = 320
    camera_height: int = 240
    headless: bool = False
    extra_object_overrides: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    line_profile_id: str = "vnpt_equipment"
    custom_item_specs: dict[str, dict[str, Any]] | None = None


def _quat_from_yaw(yaw: float) -> tuple[float, float, float, float]:
    c = math.cos(0.5 * yaw)
    s = math.sin(0.5 * yaw)
    return (c, 0.0, 0.0, s)


def _yaw_from_quat(quat_wxyz: np.ndarray) -> float:
    w, x, y, z = float(quat_wxyz[0]), float(quat_wxyz[1]), float(quat_wxyz[2]), float(quat_wxyz[3])
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def _hollow_tray_xml_sized(name: str, x: float, y: float, rgba: str, hx: float, hy: float) -> str:
    wh = TRAY_WALL_H
    wt = TRAY_WALL_T
    return f"""
    <body name="{name}" mocap="true" pos="{x:.4f} {y:.4f} 0.0">
      <geom name="{name}_floor" type="box" pos="0 0 0.0025" size="{hx:.4f} {hy:.4f} 0.0025"
            rgba="{rgba}" condim="4" friction="1.2 0.02 0.002"/>
      <geom name="{name}_w1" type="box" pos="{hx + wt:.4f} 0 {wh:.4f}" size="{wt:.4f} {hy + 2*wt:.4f} {wh:.4f}"
            rgba="{rgba}" condim="3" friction="0.8 0.01 0.001"/>
      <geom name="{name}_w2" type="box" pos="-{hx + wt:.4f} 0 {wh:.4f}" size="{wt:.4f} {hy + 2*wt:.4f} {wh:.4f}"
            rgba="{rgba}" condim="3" friction="0.8 0.01 0.001"/>
      <geom name="{name}_w3" type="box" pos="0 {hy + wt:.4f} {wh:.4f}" size="{hx:.4f} {wt:.4f} {wh:.4f}"
            rgba="{rgba}" condim="3" friction="0.8 0.01 0.001"/>
      <geom name="{name}_w4" type="box" pos="0 -{hy + wt:.4f} {wh:.4f}" size="{hx:.4f} {wt:.4f} {wh:.4f}"
            rgba="{rgba}" condim="3" friction="0.8 0.01 0.001"/>
    </body>
    """


def _hollow_tray_xml(name: str, x: float, y: float, rgba: str) -> str:
    return _hollow_tray_xml_sized(name, x, y, rgba, TRAY_INNER_HALF, TRAY_INNER_HALF)


def _build_franka_panda_xml(bx: float, by: float, bz: float, gap: float, mesh_assets: dict[str, bytes]) -> tuple[str, str, str, list[str], list[str], dict[str, bytes]]:
    """Builds authentic Franka Emika Panda 7-DOF + Franka Hand using Menagerie CAD meshes."""
    arm_jnames = [
        "arm_j1_yaw",
        "arm_j2_shoulder",
        "arm_j3_twist",
        "arm_j4_elbow",
        "arm_j5_wrist_pitch",
        "arm_j6_wrist_roll",
        "arm_j7_wrist_yaw",
    ]
    arm_anames = ["a_j1", "a_j2", "a_j3", "a_j4", "a_j5", "a_j6", "a_j7"]

    mesh_lines = []
    for link, groups in _FRANKA_LINK_GROUPS.items():
        for suffix, _ in groups:
            mname = f"fp_{link}_{suffix}"
            mesh_lines.append(f'    <mesh name="{mname}" file="{link}_{suffix}.msh" inertia="shell"/>')

    asset_xml = f"""
  <asset>
    <material name="panda_white" rgba="0.96 0.97 0.98 1" specular="0.45" shininess="0.28"/>
    <material name="panda_off_white" rgba="0.86 0.89 0.91 1" specular="0.35" shininess="0.22"/>
    <material name="panda_black" rgba="0.16 0.18 0.21 1" specular="0.30" shininess="0.25"/>
    <material name="panda_light_blue" rgba="0.04 0.56 0.84 1" specular="0.50" shininess="0.35"/>
    <material name="panda_green" rgba="0.08 0.84 0.48 1" specular="0.50" shininess="0.35"/>
{chr(10).join(mesh_lines)}
  </asset>"""

    def _vis_geoms(link: str, pos: str = "0 0 0") -> str:
        lines = []
        for suffix, mat in _FRANKA_LINK_GROUPS[link]:
            lines.append(
                f'<geom type="mesh" mesh="fp_{link}_{suffix}" material="{mat}" '
                f'pos="{pos}" contype="0" conaffinity="0" mass="0"/>'
            )
        return "\n            ".join(lines)

    body_xml = f"""
    <body name="robot_pedestal" pos="{bx:.4f} {by:.4f} {bz:.4f}" gravcomp="1">
      <inertial mass="2.0" pos="-0.041 0.0 0.050" diaginertia="0.004 0.004 0.004"/>
      <geom name="pedestal_col" type="cylinder" pos="0 0 -0.225" size="0.095 0.225" rgba="0.13 0.16 0.21 1" mass="0" contype="0" conaffinity="0"/>
      <geom name="pedestal_plate" type="cylinder" pos="0 0 -0.004" size="0.105 0.006" rgba="0.18 0.22 0.28 1" mass="0" contype="0" conaffinity="0"/>
      {_vis_geoms("link0")}
      <body name="arm_turret" pos="0 0 0.333" gravcomp="1">
        <inertial mass="1.6" pos="0.004 0.002 -0.048" diaginertia="0.025 0.025 0.008"/>
        <joint name="arm_j1_yaw" type="hinge" axis="0 0 1" range="-2.8973 2.8973" damping="0.9"/>
        {_vis_geoms("link1")}
        <body name="arm_upper" quat="1 -1 0 0" gravcomp="1">
          <inertial mass="1.2" pos="-0.003 -0.029 0.003" diaginertia="0.012 0.018 0.016"/>
          <joint name="arm_j2_shoulder" type="hinge" axis="0 0 1" range="-1.7628 1.7628" damping="1.1"/>
          {_vis_geoms("link2")}
          <body name="arm_elbow_twist" pos="0 -0.316 0" quat="1 1 0 0" gravcomp="1">
            <inertial mass="1.0" pos="0.028 0.039 -0.067" diaginertia="0.014 0.014 0.006"/>
            <joint name="arm_j3_twist" type="hinge" axis="0 0 1" range="-2.8973 2.8973" damping="0.9"/>
            <geom name="upper_g" type="capsule" fromto="0 0 -0.15 0 0 0.02" size="0.055" rgba="0 0 0 0" mass="0" contype="0" conaffinity="0"/>
            {_vis_geoms("link3")}
            <body name="arm_forearm" pos="0.0825 0 0" quat="1 1 0 0" gravcomp="1">
              <inertial mass="1.0" pos="-0.053 0.104 0.027" diaginertia="0.012 0.010 0.012"/>
              <joint name="arm_j4_elbow" type="hinge" axis="0 0 1" range="-3.0718 -0.0698" damping="1.0"/>
              <geom name="elbow_g" type="sphere" pos="0 0 0" size="0.060" rgba="0 0 0 0" mass="0" contype="0" conaffinity="0"/>
              {_vis_geoms("link4")}
              <body name="arm_wrist_pitch" pos="-0.0825 0.384 0" quat="1 -1 0 0" gravcomp="1">
                <inertial mass="0.55" pos="-0.012 0.041 -0.038" diaginertia="0.012 0.010 0.004"/>
                <joint name="arm_j5_wrist_pitch" type="hinge" axis="0 0 1" range="-2.8973 2.8973" damping="0.8"/>
                <geom name="forearm_g" type="capsule" fromto="0 0 -0.24 0 0 0.02" size="0.048" rgba="0 0 0 0" mass="0" contype="0" conaffinity="0"/>
                {_vis_geoms("link5")}
                <body name="arm_wrist_roll" quat="1 1 0 0" gravcomp="1">
                  <inertial mass="0.45" pos="0.060 -0.014 -0.011" diaginertia="0.002 0.003 0.003"/>
                  <joint name="arm_j6_wrist_roll" type="hinge" axis="0 0 1" range="-0.0175 3.7525" damping="0.8"/>
                  <geom name="wp_g" type="sphere" pos="0.04 0 0" size="0.048" rgba="0 0 0 0" mass="0" contype="0" conaffinity="0"/>
                  {_vis_geoms("link6")}
                  <body name="arm_wrist_yaw" pos="0.088 0 0" quat="1 1 0 0" gravcomp="1">
                    <inertial mass="0.25" pos="0.011 -0.004 0.062" diaginertia="0.004 0.003 0.002"/>
                    <joint name="arm_j7_wrist_yaw" type="hinge" axis="0 0 1" range="-2.8973 2.8973" damping="0.6"/>
                    <geom name="wr_g" type="cylinder" pos="0 0 0.06" size="0.042 0.035" rgba="0 0 0 0" mass="0" contype="0" conaffinity="0"/>
                    {_vis_geoms("link7")}
                    <body name="eef_palm" pos="0 0 0.107" quat="0.9238795 0 0 -0.3826834" gravcomp="1">
                      <inertial mass="0.25" pos="-0.01 0 0.03" diaginertia="0.0008 0.0014 0.0010"/>
                      <geom name="palm_block" type="box" pos="0 0 0.028" size="0.022 0.056 0.022" rgba="0 0 0 0" mass="0.01"/>
                      {_vis_geoms("hand")}
                      <site name="grasp_site" pos="0 0 0.095" quat="0 0 0 1" size="0.004" rgba="0.05 0.90 0.55 0.35"/>
                      <body name="finger_left" pos="0 {gap:.4f} 0.0584" gravcomp="1">
                        <inertial mass="0.06" pos="0 0 0.026" diaginertia="2e-5 2e-5 1e-5"/>
                        <joint name="grip_l" type="slide" axis="0 -1 0" range="0 {gap - 0.004:.4f}" damping="2.2" armature="0.02"/>
                        {_vis_geoms("finger", pos="0 -0.0055 0")}
                        <geom name="pad_left" type="box" pos="0 0 0.030" size="0.020 0.006 0.023" rgba="0 0 0 0"
                              mass="0.04" condim="6" friction="1.5 0.05 0.01" solref="0.008 1" solimp="0.95 0.99 0.001"/>
                      </body>
                      <body name="finger_right" pos="0 -{gap:.4f} 0.0584" quat="0 0 0 1" gravcomp="1">
                        <inertial mass="0.06" pos="0 0 0.026" diaginertia="2e-5 2e-5 1e-5"/>
                        <joint name="grip_r" type="slide" axis="0 -1 0" range="0 {gap - 0.004:.4f}" damping="2.2" armature="0.02"/>
                        {_vis_geoms("finger", pos="0 -0.0055 0")}
                        <geom name="pad_right" type="box" pos="0 0 0.030" size="0.020 0.006 0.023" rgba="0 0 0 0"
                              mass="0.04" condim="6" friction="1.5 0.05 0.01" solref="0.008 1" solimp="0.95 0.99 0.001"/>
                      </body>
                    </body>
                  </body>
                </body>
              </body>
            </body>
          </body>
        </body>
      </body>
    </body>"""

    act_xml = f"""
    <position name="a_j1" joint="arm_j1_yaw" kp="1800" kv="48" ctrlrange="-2.8973 2.8973" forcerange="-280 280"/>
    <position name="a_j2" joint="arm_j2_shoulder" kp="1800" kv="48" ctrlrange="-1.7628 1.7628" forcerange="-300 300"/>
    <position name="a_j3" joint="arm_j3_twist" kp="1200" kv="34" ctrlrange="-2.8973 2.8973" forcerange="-200 200"/>
    <position name="a_j4" joint="arm_j4_elbow" kp="1800" kv="48" ctrlrange="-3.0718 -0.0698" forcerange="-280 280"/>
    <position name="a_j5" joint="arm_j5_wrist_pitch" kp="950" kv="28" ctrlrange="-2.8973 2.8973" forcerange="-180 180"/>
    <position name="a_j6" joint="arm_j6_wrist_roll" kp="950" kv="28" ctrlrange="-0.0175 3.7525" forcerange="-140 140"/>
    <position name="a_j7" joint="arm_j7_wrist_yaw" kp="950" kv="28" ctrlrange="-2.8973 2.8973" forcerange="-120 120"/>
    <position name="a_grip_l" joint="grip_l" kp="700" kv="40" ctrlrange="0 {gap - 0.004:.4f}" forcerange="-14 14"/>
    <position name="a_grip_r" joint="grip_r" kp="700" kv="40" ctrlrange="0 {gap - 0.004:.4f}" forcerange="-14 14"/>
    """
    return asset_xml, body_xml, act_xml, arm_jnames, arm_anames, mesh_assets


def _build_arm_xml(emb: Embodiment) -> tuple[str, str, str, list[str], list[str], dict[str, bytes]]:
    cfg = EMBODIMENT_SPECS[emb]
    bx, by, bz = cfg["base_pos"]
    sz = cfg["shoulder_z"]
    lu = cfg["upper_len"]
    lf = cfg["forearm_len"]
    accent = cfg["accent_rgba"]
    gap = cfg["grip_max_half_gap"]

    if cfg.get("use_franka_panda"):
        franka_assets = _load_franka_mesh_assets()
        if not franka_assets:
            raise FileNotFoundError(
                f"Missing Franka Emika Panda .msh assets in '{_FRANKA_MESH_DIR}'. "
                "Restore assets/franka_panda/meshes/ before building vnpt_arm_7dof."
            )
        return _build_franka_panda_xml(bx, by, bz, gap, franka_assets)

    # Compact 6-DOF counter arm (cross-embodiment verification target)
    arm_jnames = ["arm_j1_yaw", "arm_j2_shoulder", "arm_j3_elbow", "arm_j4_wrist_pitch", "arm_j5_wrist_roll", "arm_j6_wrist_yaw"]
    arm_anames = ["a_j1", "a_j2", "a_j3", "a_j4", "a_j5", "a_j6"]
    body_xml = f"""
    <body name="robot_pedestal" pos="{bx:.4f} {by:.4f} {bz:.4f}" gravcomp="1">
      <geom name="pedestal_col" type="cylinder" pos="0 0 {0.5*sz:.4f}" size="0.058 {0.5*sz:.4f}" rgba="0.14 0.18 0.25 1" mass="3.8" contype="0" conaffinity="0"/>
      <body name="arm_turret" pos="0 0 {sz:.4f}" gravcomp="1">
        <joint name="arm_j1_yaw" type="hinge" axis="0 0 1" range="-2.8 2.8" damping="0.9"/>
        <geom name="turret_g" type="cylinder" pos="0 0 0.030" size="0.044 0.030" rgba="{accent}" mass="1.4" contype="0" conaffinity="0"/>
        <body name="arm_upper" pos="0 0 0.064" gravcomp="1">
          <joint name="arm_j2_shoulder" type="hinge" axis="0 1 0" range="-1.35 1.55" damping="1.2"/>
          <geom name="upper_g" type="capsule" fromto="0 0 0 0 0 {lu:.3f}" size="0.029" rgba="0.86 0.90 0.94 1" mass="1.3" contype="0" conaffinity="0"/>
          <body name="arm_forearm" pos="0 0 {lu:.3f}" gravcomp="1">
            <joint name="arm_j3_elbow" type="hinge" axis="0 1 0" range="-0.2 2.65" damping="1.0"/>
            <geom name="elbow_g" type="sphere" size="0.034" rgba="{accent}" mass="0.55" contype="0" conaffinity="0"/>
            <geom name="forearm_g" type="capsule" fromto="0 0 0 0 0 {lf:.3f}" size="0.025" rgba="0.86 0.90 0.94 1" mass="1.0" contype="0" conaffinity="0"/>
            <body name="arm_wrist_pitch" pos="0 0 {lf:.3f}" gravcomp="1">
              <joint name="arm_j4_wrist_pitch" type="hinge" axis="0 1 0" range="-1.8 2.4" damping="0.8"/>
              <geom name="wp_g" type="sphere" size="0.027" rgba="0.18 0.22 0.30 1" mass="0.35" contype="0" conaffinity="0"/>
              <body name="arm_wrist_roll" pos="0 0 0.030" gravcomp="1">
                <joint name="arm_j5_wrist_roll" type="hinge" axis="1 0 0" range="-1.4 1.4" damping="0.8"/>
                <geom name="wr_g" type="cylinder" pos="0 0 0.013" size="0.021 0.013" rgba="{accent}" mass="0.2" contype="0" conaffinity="0"/>
                <body name="eef_palm" pos="0 0 0.026" gravcomp="1">
                  <joint name="arm_j6_wrist_yaw" type="hinge" axis="0 0 1" range="-3.0 3.0" damping="0.6"/>
                  <geom name="palm_block" type="box" pos="0 0 0.013" size="0.020 0.052 0.013" rgba="0.14 0.19 0.28 1" mass="0.22"/>
                  <site name="grasp_site" pos="0 0 0.080" size="0.005" rgba="0.05 0.90 0.55 0.45"/>
                  <body name="finger_left" pos="0 {gap:.4f} 0.026" gravcomp="1">
                    <joint name="grip_l" type="slide" axis="0 -1 0" range="0 {gap - 0.004:.4f}" damping="2.2" armature="0.02"/>
                    <geom name="pad_left" type="box" pos="0 0 0.037" size="0.021 0.006 0.035" rgba="{accent}"
                          mass="0.10" condim="6" friction="1.5 0.05 0.01" solref="0.008 1" solimp="0.95 0.99 0.001"/>
                  </body>
                  <body name="finger_right" pos="0 -{gap:.4f} 0.026" gravcomp="1">
                    <joint name="grip_r" type="slide" axis="0 1 0" range="0 {gap - 0.004:.4f}" damping="2.2" armature="0.02"/>
                    <geom name="pad_right" type="box" pos="0 0 0.037" size="0.021 0.006 0.035" rgba="{accent}"
                          mass="0.10" condim="6" friction="1.5 0.05 0.01" solref="0.008 1" solimp="0.95 0.99 0.001"/>
                  </body>
                </body>
              </body>
            </body>
          </body>
        </body>
      </body>
    </body>
    """

    act_xml = f"""
    <position name="a_j1" joint="arm_j1_yaw" kp="1800" kv="48" ctrlrange="-2.8 2.8" forcerange="-280 280"/>
    <position name="a_j2" joint="arm_j2_shoulder" kp="1800" kv="48" ctrlrange="-1.35 1.55" forcerange="-300 300"/>
    <position name="a_j3" joint="arm_j3_elbow" kp="1800" kv="48" ctrlrange="-0.2 2.65" forcerange="-280 280"/>
    <position name="a_j4" joint="arm_j4_wrist_pitch" kp="950" kv="28" ctrlrange="-1.8 2.4" forcerange="-180 180"/>
    <position name="a_j5" joint="arm_j5_wrist_roll" kp="950" kv="28" ctrlrange="-1.4 1.4" forcerange="-140 140"/>
    <position name="a_j6" joint="arm_j6_wrist_yaw" kp="950" kv="28" ctrlrange="-3.0 3.0" forcerange="-120 120"/>
    <position name="a_grip_l" joint="grip_l" kp="700" kv="40" ctrlrange="0 {gap - 0.004:.4f}" forcerange="-14 14"/>
    <position name="a_grip_r" joint="grip_r" kp="700" kv="40" ctrlrange="0 {gap - 0.004:.4f}" forcerange="-14 14"/>
    """
    return "", body_xml, act_xml, arm_jnames, arm_anames, {}


class VNPTStationEnv:
    """MuJoCo tabletop simulator for VNPT Internet Equipment Preparation Station."""

    def __init__(self, config: SceneConfig | None = None, render_executor: ThreadPoolExecutor | None = None) -> None:
        """
        `render_executor` (single worker) pins renderer creation, rendering and closing to one
        thread. An OpenGL context belongs to one thread; web servers call us from many.
        """
        self.cfg = config or SceneConfig()
        self._render_executor = render_executor
        self._render_thread_id = render_executor.submit(threading.get_ident).result() if render_executor is not None else None
        self.rng = np.random.default_rng(self.cfg.seed)
        self.emb = self.cfg.embodiment
        self.emb_cfg = EMBODIMENT_SPECS[self.emb]
        self.gap = float(self.emb_cfg["grip_max_half_gap"])

        self.model: mujoco.MjModel
        self.data: mujoco.MjData
        self.ik_data: mujoco.MjData
        self.renderer: mujoco.Renderer | None = None
        self.trays_meta: dict[str, dict[str, Any]] = {}
        self.items_meta: dict[str, dict[str, Any]] = {}
        self.arm_jnames: list[str] = []
        self.arm_anames: list[str] = []
        self.obstacle_active: bool = False
        self.human_intruding: bool = False
        self.grip_cmd_norm: float = -1.0  # -1 open, +1 closed
        self.q_target: np.ndarray = self.emb_cfg["q_home"].copy()
        self.step_count: int = 0
        self._wrench_window_5: deque[float] = deque([0.0] * 5, maxlen=5)
        self._last_rolling_10ms_peak_n: float = 0.0
        self._last_step_max_left_pad_n: float = 0.0
        self._last_step_max_right_pad_n: float = 0.0

        self.build(self.cfg)

    def build(self, cfg: SceneConfig) -> None:
        # Queued behind any in-flight frame, so the model is never swapped while being drawn.
        self._on_render_thread(self._close_renderer)

        self.cfg = cfg
        self.rng = np.random.default_rng(cfg.seed)
        self.emb = cfg.embodiment
        self.emb_cfg = EMBODIMENT_SPECS[self.emb]
        self.gap = float(self.emb_cfg["grip_max_half_gap"])
        self._wrench_window_5 = deque([0.0] * 5, maxlen=5)
        self._last_rolling_10ms_peak_n = 0.0
        self._last_step_max_left_pad_n = 0.0
        self._last_step_max_right_pad_n = 0.0

        # Tray layout (swappable, jitterable, and kit_box_mode 22x14 cm stretchable)
        rx, ry = cfg.tray_red_xy
        bx, by = cfg.tray_blue_xy
        if cfg.kit_box_mode:
            if cfg.kit_box_tray_id == "tray_red" and cfg.tray_red_xy == (0.21, 0.16):
                rx, ry = KIT_BOX_XY
            elif cfg.kit_box_tray_id == "tray_blue" and cfg.tray_blue_xy == (0.21, -0.16):
                bx, by = (KIT_BOX_XY[0], -KIT_BOX_XY[1])
        if cfg.swap_trays:
            rx, ry, bx, by = bx, by, rx, ry
        if cfg.randomize and cfg.tray_jitter_xy > 0.0:
            jitter_rx = cfg.tray_jitter_xy * (0.35 if cfg.kit_box_mode and cfg.kit_box_tray_id == "tray_red" else 1.0)
            jitter_bx = cfg.tray_jitter_xy * (0.35 if cfg.kit_box_mode and cfg.kit_box_tray_id == "tray_blue" else 1.0)
            rx += float(self.rng.uniform(-jitter_rx, jitter_rx))
            ry += float(self.rng.uniform(-cfg.tray_jitter_xy * 0.6, cfg.tray_jitter_xy * 0.6))
            bx += float(self.rng.uniform(-jitter_bx, jitter_bx))
            by += float(self.rng.uniform(-cfg.tray_jitter_xy * 0.6, cfg.tray_jitter_xy * 0.6))
            if cfg.kit_box_mode:
                # Keep stretched 22x14 cm kit box strictly inside camera ws_mask (x <= 0.36)
                if cfg.kit_box_tray_id == "tray_red":
                    rx = float(np.clip(rx, 0.220, 0.242))
                elif cfg.kit_box_tray_id == "tray_blue":
                    bx = float(np.clip(bx, 0.220, 0.242))

        red_half = KIT_BOX_HALF_XY if (cfg.kit_box_mode and cfg.kit_box_tray_id == "tray_red") else (TRAY_INNER_HALF, TRAY_INNER_HALF)
        blue_half = KIT_BOX_HALF_XY if (cfg.kit_box_mode and cfg.kit_box_tray_id == "tray_blue") else (TRAY_INNER_HALF, TRAY_INNER_HALF)

        self.trays_meta = {
            "tray_red": {
                "pos": [rx, ry, 0.005],
                "color": "red",
                "category": "fiber_home",
                "radius": float(max(red_half)),
                "half_xy": [float(red_half[0]), float(red_half[1])],
            },
            "tray_blue": {
                "pos": [bx, by, 0.005],
                "color": "blue",
                "category": "express_business",
                "radius": float(max(blue_half)),
                "half_xy": [float(blue_half[0]), float(blue_half[1])],
            },
        }

        # Build equipment bodies with domain randomization (supports default VNPT + custom enterprise SKUs)
        items_xml_parts: list[str] = []
        self.items_meta = {}
        spec_source: dict[str, dict[str, Any]] = (
            dict(cfg.custom_item_specs) if cfg.custom_item_specs else ITEM_SPECS
        )
        if cfg.custom_item_specs:
            active_items = list(cfg.custom_item_specs.keys())
            used_slots = {str(s.get("color_slot", "")) for s in cfg.custom_item_specs.values()}
            if cfg.include_distractor and "distractor_box" not in spec_source and "magenta_violet" not in used_slots:
                spec_source["distractor_box"] = ITEM_SPECS["distractor_box"]
                active_items.append("distractor_box")
        else:
            active_items = ["vnpt_modem", "power_adapter", "cable_pack", "sim_kit"]
            if cfg.include_distractor:
                active_items.append("distractor_box")

        placed_xy: list[tuple[float, float]] = []
        for name in active_items:
            spec = spec_source[name]
            dim_s = float(self.rng.uniform(*cfg.dim_scale_range)) if cfg.randomize else 1.0
            mass_s = float(self.rng.uniform(*cfg.mass_scale_range)) if cfg.randomize else 1.0
            fric_s = float(self.rng.uniform(*cfg.friction_scale_range)) if cfg.randomize else 1.0
            hx, hy, hz = [d * dim_s for d in spec["half_size"]]
            shape = str(spec.get("shape", "box"))
            if shape == "cylinder":
                rad = min(hx, hy)
                hx, hy = rad, rad
            mass = float(spec["mass"] * mass_s)
            fric = float(1.35 * fric_s)

            if name in cfg.extra_object_overrides:
                ox, oy, oyaw = cfg.extra_object_overrides[name]
            else:
                dx0, dy0 = spec["default_xy"]
                ox, oy, oyaw = dx0, dy0, 0.0
                if cfg.randomize:
                    for _ in range(30):
                        cx = dx0 + float(self.rng.uniform(-cfg.pos_jitter_x, cfg.pos_jitter_x))
                        cy = dy0 + float(self.rng.uniform(-cfg.pos_jitter_y, cfg.pos_jitter_y))
                        cx = float(np.clip(cx, -0.08, 0.11))
                        cy = float(np.clip(cy, -0.24, 0.24))
                        # Avoid overlapping other items or trays (respecting stretched kit-box footprints)
                        ok_others = all(math.hypot(cx - px, cy - py) > 0.088 for px, py in placed_xy)
                        ok_trays = all(
                            (abs(cx - tr["pos"][0]) > float(tr["half_xy"][0]) + 0.062)
                            or (abs(cy - tr["pos"][1]) > float(tr["half_xy"][1]) + 0.062)
                            for tr in self.trays_meta.values()
                        )
                        if ok_others and ok_trays:
                            ox, oy = cx, cy
                            break
                    oyaw = float(self.rng.uniform(-cfg.yaw_range_rad, cfg.yaw_range_rad))
            placed_xy.append((ox, oy))
            qw, qx, qy, qz = _quat_from_yaw(oyaw)

            # Visual details: green LED strip for VNPT modem or ivory_led custom SKU
            modem_decals = ""
            if name == "vnpt_modem":
                modem_decals = (
                    f'<geom name="modem_led" type="box" pos="{hx - 0.004:.4f} 0 {hz + 0.001:.4f}" '
                    f'size="0.003 {0.6*hy:.4f} 0.001" rgba="0.05 0.85 0.45 1" contype="0" conaffinity="0" mass="0"/>'
                    f'<geom name="modem_ant1" type="capsule" fromto="-{0.7*hx:.4f} {0.55*hy:.4f} {hz:.4f} -{0.8*hx:.4f} {0.55*hy:.4f} {hz + 0.018:.4f}" '
                    f'size="0.0022" rgba="0.82 0.85 0.90 1" contype="0" conaffinity="0" mass="0"/>'
                    f'<geom name="modem_ant2" type="capsule" fromto="-{0.7*hx:.4f} -{0.55*hy:.4f} {hz:.4f} -{0.8*hx:.4f} -{0.55*hy:.4f} {hz + 0.018:.4f}" '
                    f'size="0.0022" rgba="0.82 0.85 0.90 1" contype="0" conaffinity="0" mass="0"/>'
                )
            elif bool(spec.get("has_led_strip", False)):
                modem_decals = (
                    f'<geom name="led_{name}" type="box" pos="{hx - 0.004:.4f} 0 {hz + 0.001:.4f}" '
                    f'size="0.003 {0.55*hy:.4f} 0.001" rgba="0.05 0.85 0.45 1" contype="0" conaffinity="0" mass="0"/>'
                )

            if shape == "cylinder":
                geom_xml = (
                    f'<geom name="g_{name}" type="cylinder" size="{hx:.4f} {hz:.4f}" mass="{mass:.4f}" '
                    f'rgba="{spec["rgba"]}" condim="6" friction="{fric:.3f} 0.05 0.01" '
                    f'solref="0.008 1" solimp="0.95 0.99 0.001"/>'
                )
            else:
                geom_xml = (
                    f'<geom name="g_{name}" type="box" size="{hx:.4f} {hy:.4f} {hz:.4f}" mass="{mass:.4f}" '
                    f'rgba="{spec["rgba"]}" condim="6" friction="{fric:.3f} 0.05 0.01" '
                    f'solref="0.008 1" solimp="0.95 0.99 0.001"/>'
                )

            items_xml_parts.append(f"""
    <body name="{name}" pos="{ox:.4f} {oy:.4f} {hz + 0.001:.4f}" quat="{qw:.5f} {qx:.5f} {qy:.5f} {qz:.5f}">
      <freejoint name="fj_{name}"/>
      {geom_xml}
      {modem_decals}
    </body>""")
            self.items_meta[name] = {
                "dims": [2 * hx, 2 * hy, 2 * hz],
                "half_size": [hx, hy, hz],
                "shape": shape,
                "mass": round(mass, 4),
                "friction": round(fric, 3),
                "fragile": bool(spec["fragile"]),
                "force_limit_n": float(spec["force_limit_n"]),
                "category": spec.get("category", "line_standard"),
                "label_vi": spec["label_vi"],
                "color_slot": spec.get("color_slot", ""),
                "voice_aliases": list(spec.get("voice_aliases", [])),
                "init_pos": [ox, oy, hz + 0.001],
                "init_yaw": oyaw,
            }

        arm_asset, arm_body, arm_act, self.arm_jnames, self.arm_anames, arm_mesh_assets = _build_arm_xml(self.emb)
        if cfg.kit_box_mode:
            red_xml = (
                _hollow_tray_xml_sized("tray_red", rx, ry, "0.86 0.16 0.18 1", red_half[0], red_half[1])
                if cfg.kit_box_tray_id == "tray_red"
                else _hollow_tray_xml("tray_red", rx, ry, "0.86 0.16 0.18 1")
            )
            blue_xml = (
                _hollow_tray_xml_sized("tray_blue", bx, by, "0.12 0.42 0.90 1", blue_half[0], blue_half[1])
                if cfg.kit_box_tray_id == "tray_blue"
                else _hollow_tray_xml("tray_blue", bx, by, "0.12 0.42 0.90 1")
            )
            trays_xml = red_xml + blue_xml
        else:
            trays_xml = (
                _hollow_tray_xml("tray_red", rx, ry, "0.86 0.16 0.18 1")
                + _hollow_tray_xml("tray_blue", bx, by, "0.12 0.42 0.90 1")
            )

        xml = f"""
<mujoco model="vmimic_v10_vnpt_station_{self.emb}">
  <compiler angle="radian" coordinate="local"/>
  <option gravity="0 0 -9.81" timestep="0.002" integrator="implicitfast" impratio="20" cone="elliptic"/>

  <visual>
    <global offwidth="1024" offheight="768"/>
    <headlight diffuse="0.28 0.30 0.34" ambient="0.18 0.20 0.23" specular="0.10 0.10 0.12"/>
    <rgba haze="0.08 0.11 0.16 1"/>
    <quality shadowsize="1024"/>
  </visual>
  {arm_asset}

  <worldbody>
    <light pos="0.50 -0.55 1.35" dir="-0.28 0.34 -0.90" diffuse="0.54 0.54 0.52" specular="0.16 0.16 0.16" castshadow="true"/>
    <light pos="-0.55 0.60 1.15" dir="0.35 -0.35 -0.86" diffuse="0.22 0.24 0.28" specular="0.08 0.08 0.08" castshadow="false"/>

    <!-- Overhead calibrated perception camera -->
    <camera name="overhead_cam" pos="0.09 0.00 0.86" xyaxes="0 1 0 -1 0 0" fovy="48"/>
    <!-- 3/4 judge hero camera (frames full Franka Panda + tabletop) -->
    <camera name="hero_cam" pos="0.72 -0.82 0.72" xyaxes="0.7423 0.6700 0 -0.3030 0.3357 0.8920" fovy="46"/>

    <!-- Floor & VNPT service counter tabletop -->
    <geom name="floor" type="plane" pos="0 0 -0.45" size="4 4 0.05" rgba="0.09 0.12 0.18 1"/>
    <geom name="worktable" type="box" pos="0.08 0.0 -0.025" size="0.42 0.40 0.025"
          rgba="0.50 0.54 0.58 1" condim="4" friction="1.1 0.02 0.002"/>
    <geom name="table_trim" type="box" pos="0.08 0.0 -0.042" size="0.435 0.415 0.016"
          rgba="0.18 0.20 0.23 1" contype="0" conaffinity="0"/>
    <!-- Restricted human handover zone visual ring -->
    <geom name="human_zone_ring" type="cylinder" pos="0.28 0.0 0.0008" size="0.155 0.0008"
          rgba="0.96 0.72 0.12 0.14" contype="0" conaffinity="0"/>

    {trays_xml}
    {"".join(items_xml_parts)}

    <!-- Movable obstacle (parked below floor when inactive) -->
    <body name="obstacle_block" mocap="true" pos="-0.80 0.0 -1.20">
      <geom name="g_obstacle" type="box" size="0.028 0.036 0.072" rgba="0.90 0.36 0.10 1" condim="3"/>
    </body>

    <!-- Human hand intrusion indicator (parked below floor when inactive) -->
    <body name="human_hand_zone" mocap="true" pos="-0.80 0.40 -1.20">
      <geom name="g_human_palm" type="box" size="0.040 0.030 0.012" rgba="0.95 0.30 0.35 0.85" contype="0" conaffinity="0"/>
      <geom name="g_human_wrist" type="capsule" fromto="0.04 0 0 0.14 0 0.02" size="0.018" rgba="0.95 0.30 0.35 0.70" contype="0" conaffinity="0"/>
    </body>

    {arm_body}
  </worldbody>

  <equality>
    <joint name="gripper_sync" joint1="grip_l" joint2="grip_r" polycoef="0 1 0 0 0" solref="0.008 1" solimp="0.95 0.99 0.001"/>
  </equality>

  <actuator>
    {arm_act}
  </actuator>
</mujoco>
"""
        self.model = (
            mujoco.MjModel.from_xml_string(xml, assets=arm_mesh_assets)
            if arm_mesh_assets
            else mujoco.MjModel.from_xml_string(xml)
        )
        self.data = mujoco.MjData(self.model)
        self.ik_data = mujoco.MjData(self.model)

        self.arm_qadr = [int(self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n)]) for n in self.arm_jnames]
        self.arm_dadr = [int(self.model.jnt_dofadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n)]) for n in self.arm_jnames]
        self.arm_aids = [int(mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, n)) for n in self.arm_anames]
        self.arm_lo = np.array([self.model.actuator_ctrlrange[a, 0] for a in self.arm_aids], dtype=np.float64)
        self.arm_hi = np.array([self.model.actuator_ctrlrange[a, 1] for a in self.arm_aids], dtype=np.float64)

        self.grip_l_aid = int(mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, "a_grip_l"))
        self.grip_r_aid = int(mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, "a_grip_r"))
        self.grip_l_qadr = int(self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, "grip_l")])
        self.grip_r_qadr = int(self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, "grip_r")])
        self.site_id = int(mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, "grasp_site"))

        # Park arm cleanly inside SafetyConfig workspace box AND clear of overhead_cam center view
        seed_q = self.emb_cfg["q_home"].copy()
        self.q_target = seed_q
        for k, adr in enumerate(self.arm_qadr):
            self.data.qpos[adr] = seed_q[k]
        home_q, _ = self.solve_ik(np.array([-0.11, -0.22, 0.26], dtype=np.float64), target_yaw=0.0, q_seed=seed_q, n_iters=60)
        self.q_target = home_q
        for k, adr in enumerate(self.arm_qadr):
            self.data.qpos[adr] = self.q_target[k]
        for k, aid in enumerate(self.arm_aids):
            self.data.ctrl[aid] = self.q_target[k]
        self.grip_cmd_norm = -1.0
        self._apply_gripper(-1.0)

        self.obstacle_active = False
        self.human_intruding = False
        self.step_count = 0

        for _ in range(30):
            mujoco.mj_step(self.model, self.data)

        if not cfg.headless:
            self._on_render_thread(self.ensure_renderer)

    def _on_render_thread(self, fn: Callable[[], Any]) -> Any:
        if self._render_executor is None or threading.get_ident() == self._render_thread_id:
            return fn()
        return self._render_executor.submit(fn).result()

    def _close_renderer(self) -> None:
        if self.renderer is not None:
            try:
                self.renderer.close()
            except Exception:
                pass
            self.renderer = None

    def ensure_renderer(self) -> mujoco.Renderer:
        if self.renderer is None:
            self.renderer = mujoco.Renderer(self.model, height=self.cfg.camera_height, width=self.cfg.camera_width)
        return self.renderer

    def _target_gripper_ctrl(self, cmd_norm: float) -> tuple[float, float]:
        # Smooth rate-limited servo close/open (-1 => open, +1 => closed) to eliminate impact slams
        target = float(np.clip(cmd_norm, -1.0, 1.0))
        if abs(target - self.grip_cmd_norm) > 0.30 and self.step_count > 0:
            nxt = self.grip_cmd_norm + math.copysign(0.30, target - self.grip_cmd_norm)
        else:
            nxt = target
        u = float(np.clip(0.5 * (nxt + 1.0), 0.0, 1.0))
        lo, hi = self.model.actuator_ctrlrange[self.grip_l_aid]
        return nxt, float(lo + u * (hi - lo))

    def _apply_gripper(self, cmd_norm: float) -> None:
        nxt, val = self._target_gripper_ctrl(cmd_norm)
        self.data.ctrl[self.grip_l_aid] = val
        self.data.ctrl[self.grip_r_aid] = val
        self.grip_cmd_norm = nxt

    def get_eef_pos(self) -> np.ndarray:
        return self.data.site_xpos[self.site_id].copy()

    def get_eef_yaw(self) -> float:
        rmat = self.data.site_xmat[self.site_id].reshape(3, 3)
        return math.atan2(float(-rmat[1, 0]), float(-rmat[0, 0]))

    def get_gripper_width(self) -> float:
        # Total inner distance between gripper pads (meters)
        gl = float(self.data.qpos[self.grip_l_qadr])
        gr = float(self.data.qpos[self.grip_r_qadr])
        return max(0.0, 2.0 * (self.gap - 0.0055) - (gl + gr))

    def get_gripper_max_gap_m(self) -> float:
        """Maximum open inner jaw spacing (meters) for the active embodiment."""
        return max(0.0, 2.0 * (self.gap - 0.0055))

    def solve_ik(
        self,
        target_pos: np.ndarray,
        target_yaw: float = 0.0,
        q_seed: np.ndarray | None = None,
        n_iters: int = 36,
    ) -> tuple[np.ndarray, float]:
        """Damped-Least-Squares IK keeping palm pointing straight down (-Z) with desired world yaw."""
        c, s = math.cos(target_yaw), math.sin(target_yaw)
        r_des = np.array(
            [
                [-c, -s, 0.0],
                [-s, c, 0.0],
                [0.0, 0.0, -1.0],
            ],
            dtype=np.float64,
        )

        self.ik_data.qpos[:] = self.data.qpos[:]
        q = (self.q_target if q_seed is None else np.asarray(q_seed, dtype=np.float64)).copy()
        for k, adr in enumerate(self.arm_qadr):
            self.ik_data.qpos[adr] = q[k]

        jacp = np.zeros((3, self.model.nv), dtype=np.float64)
        jacr = np.zeros((3, self.model.nv), dtype=np.float64)
        lam = 0.045 if len(self.arm_dadr) > 6 else 0.032

        for _ in range(n_iters):
            mujoco.mj_fwdPosition(self.model, self.ik_data)
            cur_p = self.ik_data.site_xpos[self.site_id]
            cur_r = self.ik_data.site_xmat[self.site_id].reshape(3, 3)
            err_p = target_pos - cur_p
            err_r = 0.5 * (
                np.cross(cur_r[:, 0], r_des[:, 0])
                + np.cross(cur_r[:, 1], r_des[:, 1])
                + np.cross(cur_r[:, 2], r_des[:, 2])
            )
            if np.linalg.norm(err_p) < 0.0008 and np.linalg.norm(err_r) < 0.015:
                break
            mujoco.mj_jacSite(self.model, self.ik_data, jacp, jacr, self.site_id)
            J = np.vstack([jacp[:, self.arm_dadr], 0.45 * jacr[:, self.arm_dadr]])
            err = np.concatenate([err_p, 0.45 * err_r])
            JT = J.T
            J_pinv = JT @ np.linalg.inv(J @ JT + (lam ** 2) * np.eye(6))
            dq = J_pinv @ err
            if len(self.arm_dadr) > 6:
                q_ref = self.emb_cfg["q_home"]
                null_proj = np.eye(len(self.arm_dadr)) - J_pinv @ J
                dq = dq + 0.08 * (null_proj @ (q_ref - q))
            max_dq = float(np.max(np.abs(dq)))
            if max_dq > 0.35:
                dq = dq * (0.35 / max_dq)
            q = np.clip(q + 0.78 * dq, self.arm_lo, self.arm_hi)
            for k, adr in enumerate(self.arm_qadr):
                self.ik_data.qpos[adr] = q[k]

        mujoco.mj_fwdPosition(self.model, self.ik_data)
        err_mm = float(np.linalg.norm(target_pos - self.ik_data.site_xpos[self.site_id]) * 1000.0)
        return q, err_mm

    def step_eef(
        self,
        target_xyz: np.ndarray,
        target_yaw: float,
        grip_cmd: float,
        substeps: int = 12,
        grip_force_scale: float = 1.0,
        fragile: bool = False,
    ) -> dict[str, Any]:
        """Executes one deterministic low-level IK + physics step with substep interpolation."""
        q_prev = self.q_target.copy()
        q_goal, ik_err_mm = self.solve_ik(np.asarray(target_xyz, dtype=np.float64), target_yaw=target_yaw)
        self.q_target = q_goal

        g_prev = float(self.data.ctrl[self.grip_l_aid])
        nxt_norm, g_goal = self._target_gripper_ctrl(grip_cmd)
        self.grip_cmd_norm = nxt_norm

        # Fragile-aware compliant gripper force cap (7.5 N/jaw fragile, 8.5 N/jaw rigid)
        base_f = (7.5 if fragile else 8.5) * float(np.clip(grip_force_scale, 0.75, 1.35))
        self.model.actuator_forcerange[self.grip_l_aid] = [-base_f, base_f]
        self.model.actuator_forcerange[self.grip_r_aid] = [-base_f, base_f]

        obj_samples: list[float] = []
        tab_samples: list[float] = []
        obs_max = 0.0
        peak_trans = 0.0
        rolling_10ms_peak = 0.0
        step_max_left = 0.0
        step_max_right = 0.0
        n_sub = max(1, int(substeps))
        for s_i in range(n_sub):
            frac = (s_i + 1) / n_sub
            q_interp = (1.0 - frac) * q_prev + frac * q_goal
            for k, aid in enumerate(self.arm_aids):
                self.data.ctrl[aid] = q_interp[k]
            g_interp = (1.0 - frac) * g_prev + frac * g_goal
            self.data.ctrl[self.grip_l_aid] = g_interp
            self.data.ctrl[self.grip_r_aid] = g_interp

            mujoco.mj_step(self.model, self.data)
            f_now = self._raw_contact_forces()
            obs_max = max(obs_max, f_now["hand_obstacle_n"])
            peak_trans = max(peak_trans, f_now["peak_n"])
            step_max_left = max(step_max_left, f_now["left_pad_object_n"])
            step_max_right = max(step_max_right, f_now["right_pad_object_n"])
            self._wrench_window_5.append(f_now["peak_n"])
            rolling_now = sum(self._wrench_window_5) / len(self._wrench_window_5)
            rolling_10ms_peak = max(rolling_10ms_peak, rolling_now)
            if s_i >= max(0, n_sub - 3):
                obj_samples.append(f_now["finger_object_n"])
                tab_samples.append(f_now["hand_table_n"])
        self.step_count += 1
        self._last_rolling_10ms_peak_n = rolling_10ms_peak
        self._last_step_max_left_pad_n = step_max_left
        self._last_step_max_right_pad_n = step_max_right

        f_end = self._raw_contact_forces()
        # Realistic 100Hz wrist F/T smoothing + 10ms rolling wrench + un-averaged peak_transient_n
        obj_avg = float(np.mean(obj_samples)) if obj_samples else 0.0
        tab_avg = float(np.mean(tab_samples)) if tab_samples else 0.0
        forces = {
            "finger_object_n": round(obj_avg, 2),
            "left_pad_object_n": round(f_end["left_pad_object_n"], 2),
            "right_pad_object_n": round(f_end["right_pad_object_n"], 2),
            "step_max_left_pad_n": round(step_max_left, 2),
            "step_max_right_pad_n": round(step_max_right, 2),
            "hand_table_n": round(tab_avg, 2),
            "hand_obstacle_n": round(obs_max, 2),
            "peak_n": round(max(obj_avg, tab_avg, obs_max), 2),
            "peak_transient_n": round(peak_trans, 2),
            "rolling_10ms_peak_n": round(rolling_10ms_peak, 2),
        }
        return {
            "step": self.step_count,
            "eef_pos": self.get_eef_pos(),
            "eef_yaw": self.get_eef_yaw(),
            "ik_err_mm": ik_err_mm,
            "gripper_width_m": self.get_gripper_width(),
            "forces": forces,
        }

    def settle(self, n_substeps: int = 40) -> None:
        for _ in range(n_substeps):
            mujoco.mj_step(self.model, self.data)
            f_now = self._raw_contact_forces()
            self._wrench_window_5.append(f_now["peak_n"])

    def _raw_contact_forces(self) -> dict[str, float]:
        """Raw instantaneous MuJoCo contact forces by pair type (N)."""
        obj_f = 0.0
        left_pad_obj_f = 0.0
        right_pad_obj_f = 0.0
        table_f = 0.0
        obs_f = 0.0
        cf = np.zeros(6, dtype=np.float64)
        for i in range(self.data.ncon):
            con = self.data.contact[i]
            g1 = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, con.geom1) or ""
            g2 = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, con.geom2) or ""
            is_hand = ("pad_" in g1 or "pad_" in g2 or "palm_" in g1 or "palm_" in g2)
            if not is_hand:
                continue
            mujoco.mj_contactForce(self.model, self.data, i, cf)
            mag = float(np.linalg.norm(cf[:3]))
            if "g_obstacle" in g1 or "g_obstacle" in g2:
                obs_f = max(obs_f, mag)
            elif "worktable" in g1 or "worktable" in g2 or "_floor" in g1 or "_w" in g1 or "_floor" in g2 or "_w" in g2:
                table_f = max(table_f, mag)
            elif any(k in g1 or k in g2 for k in ("g_vnpt_", "g_power_", "g_cable_", "g_sim_", "g_distractor_")):
                obj_f = max(obj_f, mag)
                if "pad_left" in g1 or "pad_left" in g2:
                    left_pad_obj_f = max(left_pad_obj_f, mag)
                if "pad_right" in g1 or "pad_right" in g2:
                    right_pad_obj_f = max(right_pad_obj_f, mag)
        return {
            "finger_object_n": obj_f,
            "left_pad_object_n": left_pad_obj_f,
            "right_pad_object_n": right_pad_obj_f,
            "hand_table_n": table_f,
            "hand_obstacle_n": obs_f,
            "peak_n": max(obj_f, table_f, obs_f),
        }

    def get_contact_forces(self) -> dict[str, float]:
        """Separates real MuJoCo contact forces by pair type (N), plus 10ms rolling wrench."""
        raw = self._raw_contact_forces()
        rolling_now = sum(self._wrench_window_5) / len(self._wrench_window_5) if self._wrench_window_5 else raw["peak_n"]
        return {
            "finger_object_n": round(raw["finger_object_n"], 2),
            "left_pad_object_n": round(raw["left_pad_object_n"], 2),
            "right_pad_object_n": round(raw["right_pad_object_n"], 2),
            "step_max_left_pad_n": round(self._last_step_max_left_pad_n, 2),
            "step_max_right_pad_n": round(self._last_step_max_right_pad_n, 2),
            "hand_table_n": round(raw["hand_table_n"], 2),
            "hand_obstacle_n": round(raw["hand_obstacle_n"], 2),
            "peak_n": round(raw["peak_n"], 2),
            "rolling_10ms_peak_n": round(max(rolling_now, self._last_rolling_10ms_peak_n), 2),
        }

    def get_arm_obstacle_clearance_m(self) -> float | None:
        """Minimum geometric clearance (m) between arm/hand links and obstacle via mj_geomDistance."""
        if not self.obstacle_active:
            return None
        obs_gid = int(mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_GEOM, "g_obstacle"))
        if obs_gid < 0:
            return None
        arm_geoms = ("upper_g", "elbow_g", "forearm_g", "wp_g", "wr_g", "palm_block", "pad_left", "pad_right")
        min_d = 1.0
        for gname in arm_geoms:
            gid = int(mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_GEOM, gname))
            if gid >= 0:
                d = float(mujoco.mj_geomDistance(self.model, self.data, gid, obs_gid, 1.0, None))
                min_d = min(min_d, d)
        return round(min_d, 4)

    def get_object_pose(self, obj_id: str) -> tuple[np.ndarray, float]:
        bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, obj_id)
        if bid < 0:
            raise KeyError(f"Unknown object: {obj_id}")
        return self.data.xpos[bid].copy(), _yaw_from_quat(self.data.xquat[bid])

    def is_object_grasped_proprioceptive(self) -> bool:
        """Pure proprioceptive grasp check (ZERO get_object_pose calls — safe for RGB_CAMERA_PERCEPTION)."""
        if self.grip_cmd_norm <= 0.25:
            return False
        width = self.get_gripper_width()
        if not (0.016 < width < 0.074):
            return False
        raw = self._raw_contact_forces()
        pad_contact = max(
            raw["left_pad_object_n"],
            raw["right_pad_object_n"],
            self._last_step_max_left_pad_n,
            self._last_step_max_right_pad_n,
        )
        return pad_contact > 0.30

    def is_object_grasped(self, obj_id: str) -> bool:
        """Observable grasp check using gripper finger-object contact & proximity + non-empty gap."""
        eef = self.get_eef_pos()
        opos, _ = self.get_object_pose(obj_id)
        dist = float(np.linalg.norm(eef - opos))
        forces = self.get_contact_forces()
        width = self.get_gripper_width()
        # Object is grasped if grip is closed, fingers aren't pinched empty, near object, and elevated or touching
        return (
            self.grip_cmd_norm > 0.2
            and dist < 0.068
            and width > 0.015
            and (forces["finger_object_n"] > 0.4 or opos[2] > float(self.items_meta[obj_id]["half_size"][2]) + 0.018)
        )

    def get_privileged_state(self) -> dict[str, Any]:
        """Ground-truth simulator state (explicitly labeled as PRIVILEGED_SIM!)."""
        objects: dict[str, dict[str, Any]] = {}
        for name, meta in self.items_meta.items():
            pos, yaw = self.get_object_pose(name)
            objects[name] = {
                "pos_xyz": pos.tolist(),
                "yaw_rad": float(yaw),
                "dims_xyz": list(meta["dims"]),
                "fragile": bool(meta["fragile"]),
                "force_limit_n": float(meta["force_limit_n"]),
                "category": meta["category"],
                "confidence": 1.0,
                "source": "PRIVILEGED_SIM",
            }
        obs_pos = self.get_obstacle_pose()
        return {
            "source": "PRIVILEGED_SIM",
            "embodiment": self.emb,
            "eef_pos": self.get_eef_pos().tolist(),
            "eef_yaw": float(self.get_eef_yaw()),
            "gripper_width_m": float(self.get_gripper_width()),
            "objects": objects,
            "trays": {k: dict(v) for k, v in self.trays_meta.items()},
            "obstacle_xyz": obs_pos.tolist() if obs_pos is not None else None,
            "human_hand_in_zone": bool(self.human_intruding),
            "forces": self.get_contact_forces(),
        }

    def get_obstacle_pose(self) -> np.ndarray | None:
        if not self.obstacle_active:
            return None
        bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "obstacle_block")
        return self.data.xpos[bid].copy()

    def _set_freejoint_pose(self, obj_id: str, xyz: np.ndarray, yaw: float) -> None:
        jid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, f"fj_{obj_id}")
        if jid < 0:
            return
        qadr = int(self.model.jnt_qposadr[jid])
        dadr = int(self.model.jnt_dofadr[jid])
        qw, qx, qy, qz = _quat_from_yaw(yaw)
        self.data.qpos[qadr : qadr + 3] = xyz
        self.data.qpos[qadr + 3 : qadr + 7] = [qw, qx, qy, qz]
        self.data.qvel[dadr : dadr + 6] = 0.0
        mujoco.mj_forward(self.model, self.data)

    # ------------------------------------------------------------------
    # Interactive Disturbance Injection API (Judge-Testable!)
    # ------------------------------------------------------------------

    def disturb_move_object(self, obj_id: str, dx: float = 0.05, dy: float = -0.05, dyaw: float = 0.35) -> dict[str, Any]:
        pos, yaw = self.get_object_pose(obj_id)
        hz = float(self.items_meta[obj_id]["half_size"][2])
        new_pos = np.array([
            float(np.clip(pos[0] + dx, -0.09, 0.12)),
            float(np.clip(pos[1] + dy, -0.23, 0.23)),
            hz + 0.002,
        ])
        new_yaw = yaw + dyaw
        self._set_freejoint_pose(obj_id, new_pos, new_yaw)
        return {"disturbance": "move_object", "obj_id": obj_id, "new_pos": new_pos.tolist(), "new_yaw": new_yaw}

    def disturb_drop_object(self, obj_id: str, drop_xy: tuple[float, float] | None = None) -> dict[str, Any]:
        """Simulates slip/drop onto the tabletop away from gripper."""
        hz = float(self.items_meta[obj_id]["half_size"][2])
        if drop_xy is None:
            pos, yaw = self.get_object_pose(obj_id)
            dx = -0.03 if pos[0] > 0.05 else 0.03
            dy = 0.04 if pos[1] < 0.0 else -0.04
            tx = float(np.clip(pos[0] + dx, -0.08, 0.13))
            ty = float(np.clip(pos[1] + dy, -0.20, 0.20))
        else:
            tx, ty = drop_xy
            _, yaw = self.get_object_pose(obj_id)
        self._apply_gripper(-1.0)
        self._last_step_max_left_pad_n = 0.0
        self._last_step_max_right_pad_n = 0.0
        new_pos = np.array([tx, ty, hz + 0.002])
        self._set_freejoint_pose(obj_id, new_pos, yaw)
        return {"disturbance": "drop_object", "obj_id": obj_id, "dropped_to": new_pos.tolist()}

    def disturb_place_obstacle(self, xyz: tuple[float, float, float] | None = None) -> dict[str, Any]:
        bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "obstacle_block")
        mid = int(self.model.body_mocapid[bid])
        if xyz is None:
            xyz = (0.12, 0.11, 0.072)
        self.data.mocap_pos[mid] = list(xyz)
        self.obstacle_active = True
        mujoco.mj_forward(self.model, self.data)
        return {"disturbance": "place_obstacle", "obstacle_xyz": list(xyz)}

    def disturb_clear_obstacle(self) -> dict[str, Any]:
        bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "obstacle_block")
        mid = int(self.model.body_mocapid[bid])
        self.data.mocap_pos[mid] = [-0.80, 0.0, -1.20]
        self.obstacle_active = False
        mujoco.mj_forward(self.model, self.data)
        return {"disturbance": "clear_obstacle"}

    def detect_sim_instability(self) -> dict[str, Any]:
        """Checks finite state & QACC bounds to attribute simulation instability per trial (fixes I17)."""
        bad_qpos = not bool(np.all(np.isfinite(self.data.qpos)))
        bad_qvel = not bool(np.all(np.isfinite(self.data.qvel)))
        bad_qacc = not bool(np.all(np.isfinite(self.data.qacc)))
        max_qacc = float(np.max(np.abs(self.data.qacc))) if (self.data.qacc.size and not bad_qacc) else 0.0
        unstable = bad_qpos or bad_qvel or bad_qacc or max_qacc > 1e6
        reasons = []
        if bad_qpos:
            reasons.append("non_finite_qpos")
        if bad_qvel:
            reasons.append("non_finite_qvel")
        if bad_qacc:
            reasons.append("non_finite_qacc")
        if max_qacc > 1e6:
            reasons.append(f"huge_qacc:{max_qacc:.1e}")
        return {"unstable": unstable, "max_qacc": round(max_qacc, 2), "reason": ",".join(reasons)}

    def _tray_half_xy(self, tray_meta: dict[str, Any] | None) -> tuple[float, float]:
        if tray_meta and "half_xy" in tray_meta and len(tray_meta["half_xy"]) >= 2:
            return float(tray_meta["half_xy"][0]), float(tray_meta["half_xy"][1])
        return TRAY_INNER_HALF, TRAY_INNER_HALF

    def check_trays_non_overlapping(self, min_clearance_m: float = 0.012) -> bool:
        """Verifies all trays have non-overlapping outer wall footprints (fixes I16)."""
        items = list(self.trays_meta.items())
        for i in range(len(items)):
            p1 = items[i][1]["pos"]
            hx1, hy1 = self._tray_half_xy(items[i][1])
            for j in range(i + 1, len(items)):
                p2 = items[j][1]["pos"]
                hx2, hy2 = self._tray_half_xy(items[j][1])
                min_sep_x = hx1 + hx2 + 4.0 * TRAY_WALL_T + float(min_clearance_m)
                min_sep_y = hy1 + hy2 + 4.0 * TRAY_WALL_T + float(min_clearance_m)
                if abs(float(p1[0]) - float(p2[0])) < min_sep_x and abs(float(p1[1]) - float(p2[1])) < min_sep_y:
                    return False
        return True

    def disturb_move_tray(self, tray_id: str, new_xy: tuple[float, float], reject_overlap: bool = True) -> dict[str, Any]:
        bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, tray_id)
        mid = int(self.model.body_mocapid[bid])
        nx = float(np.clip(new_xy[0], 0.14, 0.30))
        ny = float(np.clip(new_xy[1], -0.24, 0.24))
        if reject_overlap:
            hx1, hy1 = self._tray_half_xy(self.trays_meta.get(tray_id))
            for other_id, meta in self.trays_meta.items():
                if other_id == tray_id:
                    continue
                op = meta["pos"]
                hx2, hy2 = self._tray_half_xy(meta)
                min_sep_x = hx1 + hx2 + 4.0 * TRAY_WALL_T + 0.012
                min_sep_y = hy1 + hy2 + 4.0 * TRAY_WALL_T + 0.012
                if abs(nx - float(op[0])) < min_sep_x and abs(ny - float(op[1])) < min_sep_y:
                    raise ValueError(
                        f"Requested tray position ({nx:.3f}, {ny:.3f}) for {tray_id} overlaps {other_id} "
                        f"at ({float(op[0]):.3f}, {float(op[1]):.3f}); min separation is ({min_sep_x:.3f}, {min_sep_y:.3f})m"
                    )
        self.data.mocap_pos[mid] = [nx, ny, 0.0]
        self.trays_meta[tray_id]["pos"] = [nx, ny, 0.005]
        mujoco.mj_forward(self.model, self.data)
        return {"disturbance": "move_tray", "tray_id": tray_id, "new_xy": [nx, ny]}

    def disturb_swap_trays(self) -> dict[str, Any]:
        p_red = list(self.trays_meta["tray_red"]["pos"][:2])
        p_blue = list(self.trays_meta["tray_blue"]["pos"][:2])
        self.disturb_move_tray("tray_red", (p_blue[0], p_blue[1]), reject_overlap=False)
        self.disturb_move_tray("tray_blue", (p_red[0], p_red[1]), reject_overlap=False)
        if not self.check_trays_non_overlapping():
            raise ValueError("Swapped tray positions overlap!")
        return {"disturbance": "swap_trays", "tray_red": p_blue, "tray_blue": p_red}

    def disturb_human_intrusion(self, present: bool = True) -> dict[str, Any]:
        bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "human_hand_zone")
        mid = int(self.model.body_mocapid[bid])
        self.human_intruding = bool(present)
        if present:
            self.data.mocap_pos[mid] = [0.24, 0.0, 0.14]
        else:
            self.data.mocap_pos[mid] = [-0.80, 0.40, -1.20]
        mujoco.mj_forward(self.model, self.data)
        return {"disturbance": "human_intrusion", "present": self.human_intruding}

    # ------------------------------------------------------------------
    # Camera Rendering & Verification Gate
    # ------------------------------------------------------------------

    def render_rgb_depth(self, camera: str = "overhead_cam") -> tuple[np.ndarray, np.ndarray]:
        return self._on_render_thread(lambda: self._render_rgb_depth(camera))

    def _render_rgb_depth(self, camera: str) -> tuple[np.ndarray, np.ndarray]:
        ren = self.ensure_renderer()
        ren.disable_depth_rendering()
        ren.update_scene(self.data, camera=camera)
        rgb = ren.render().copy()
        ren.enable_depth_rendering()
        ren.update_scene(self.data, camera=camera)
        depth = ren.render().copy()
        ren.disable_depth_rendering()
        return rgb, depth

    def render_rgb(self, camera: str = "hero_cam") -> np.ndarray:
        return self._on_render_thread(lambda: self._render_rgb(camera))

    def _render_rgb(self, camera: str) -> np.ndarray:
        ren = self.ensure_renderer()
        ren.disable_depth_rendering()
        ren.update_scene(self.data, camera=camera)
        return ren.render().copy()

    def _footprint_contained_in_tray(
        self,
        opos: np.ndarray,
        oyaw: float,
        half_xy: tuple[float, float],
        tpos: np.ndarray,
        tol: float = 0.002,
        tray_half_xy: tuple[float, float] | None = None,
    ) -> bool:
        """Checks ALL 4 rotated horizontal corners of the object lie inside the tray/kit-box inner wall."""
        hx, hy = float(half_xy[0]), float(half_xy[1])
        c, s = math.cos(oyaw), math.sin(oyaw)
        if tray_half_xy is None:
            thx, thy = TRAY_INNER_HALF, TRAY_INNER_HALF
            for tmeta in self.trays_meta.values():
                tp = tmeta.get("pos", (0.0, 0.0, 0.0))
                if abs(float(tp[0]) - float(tpos[0])) < 1e-5 and abs(float(tp[1]) - float(tpos[1])) < 1e-5:
                    thx, thy = self._tray_half_xy(tmeta)
                    break
        else:
            thx, thy = float(tray_half_xy[0]), float(tray_half_xy[1])
        lim_x = thx + tol
        lim_y = thy + tol
        for sx in (-hx, hx):
            for sy in (-hy, hy):
                cx = float(opos[0]) + c * sx - s * sy
                cy = float(opos[1]) + s * sx + c * sy
                if abs(cx - float(tpos[0])) > lim_x or abs(cy - float(tpos[1])) > lim_y:
                    return False
        return True

    def verify_task_success(self, obj_id: str, target_tray_id: str, settle_steps: int = 40) -> dict[str, Any]:
        """
        Strict physical verification (v10.1 — fixes I4):
          1. Full rotated 4-corner footprint containment inside tray inner walls.
          2. Resting height inside tray cavity.
          3. Physical detachment (commanded open + NOT grasped + low finger force + open width).
          4. Settled stability (low linear & angular freejoint velocity).
          5. Identifies which tray (if any) actually contains the object (`placed_in_tray_id`).
        """
        if settle_steps > 0:
            self.settle(settle_steps)
        opos, oyaw = self.get_object_pose(obj_id)
        hx, hy, _hz = self.items_meta[obj_id]["half_size"]
        tmeta_target = self.trays_meta[target_tray_id]
        tpos = np.asarray(tmeta_target["pos"], dtype=np.float64)
        thx, thy = self._tray_half_xy(tmeta_target)
        dx = abs(float(opos[0] - tpos[0]))
        dy = abs(float(opos[1] - tpos[1]))
        center_inside_xy = (dx <= thx - 0.004) and (dy <= thy - 0.004)
        full_footprint_contained = self._footprint_contained_in_tray(opos, oyaw, (hx, hy), tpos, tray_half_xy=(thx, thy))
        resting_in_tray = bool(0.005 <= float(opos[2]) <= 0.060)

        # Check actual physical detachment (not merely grip_cmd_norm < 0.0!)
        forces_now = self.get_contact_forces()
        grip_w = self.get_gripper_width()
        min_obj_w = min(float(hx), float(hy)) * 2.0
        gripper_cmd_open = bool(self.grip_cmd_norm < 0.0)
        physically_detached = bool(
            gripper_cmd_open
            and (not self.is_object_grasped(obj_id))
            and float(forces_now["finger_object_n"]) < 0.25
            and grip_w > (min_obj_w + 0.004)
        )

        # Check settled velocity
        jid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, f"fj_{obj_id}")
        if jid >= 0:
            dadr = int(self.model.jnt_dofadr[jid])
            lin_speed = float(np.linalg.norm(self.data.qvel[dadr : dadr + 3]))
            ang_speed = float(np.linalg.norm(self.data.qvel[dadr + 3 : dadr + 6]))
        else:
            lin_speed, ang_speed = 0.0, 0.0
        settled_stable = bool(lin_speed < 0.025 and ang_speed < 0.40)

        # Detect which tray actually contains the object (enables wrong_target_placement check!)
        placed_in_tray_id: str | None = None
        if resting_in_tray:
            for tid, tmeta in self.trays_meta.items():
                tp_check = np.asarray(tmeta["pos"], dtype=np.float64)
                if self._footprint_contained_in_tray(opos, oyaw, (hx, hy), tp_check, tray_half_xy=self._tray_half_xy(tmeta)):
                    placed_in_tray_id = tid
                    break

        dist_xy_cm = float(math.hypot(dx, dy) * 100.0)
        passed = bool(full_footprint_contained and resting_in_tray and physically_detached and settled_stable)
        return {
            "passed": passed,
            "obj_id": obj_id,
            "target_tray_id": target_tray_id,
            "placed_in_tray_id": placed_in_tray_id,
            "obj_pos": [round(float(v), 4) for v in opos],
            "obj_yaw_rad": round(float(oyaw), 4),
            "tray_pos": [round(float(v), 4) for v in tpos],
            "dist_to_center_cm": round(dist_xy_cm, 2),
            "inside_tray_xy": bool(center_inside_xy),
            "full_footprint_contained": bool(full_footprint_contained),
            "resting_in_tray": bool(resting_in_tray),
            "gripper_released": bool(gripper_cmd_open),
            "physically_detached": bool(physically_detached),
            "settled_stable": bool(settled_stable),
            "lin_speed_ms": round(lin_speed, 4),
            "ang_speed_rads": round(ang_speed, 4),
            "finger_object_n": round(float(forces_now["finger_object_n"]), 2),
            "gripper_width_m": round(float(grip_w), 4),
        }

    def close(self) -> None:
        self._on_render_thread(self._close_renderer)
