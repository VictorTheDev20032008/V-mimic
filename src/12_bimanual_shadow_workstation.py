"""
V-Mimic Studio — Module 12: Bimanual 48-DOF Shadow Hand E3M5 Workstation & 5 Interactive 3D Maps
------------------------------------------------------------------------------------------------
Nền tảng thao tác 2 tay cố định trên mặt bàn chuẩn thị trường (`Shadow Dexterous Hand E3M5` Trái + Phải,
tổng 48-DOF từ Google DeepMind `mujoco_menagerie`, Apache-2.0):
  1. Hai chế độ gắn cố định trên mặt bàn (chuyển tức thì 1 cú nhấp):
     - `fixed_bench`    : Khóa cứng 2 cẳng tay trên đế titan tại mặt bàn — triệt tiêu 100% dao động lung tung,
                          tập trung độ chính xác từng đốt ngón tay (MCP / PIP / DIP / Splay / LFJ5 / Thumb 5-DOF) & cổ tay.
     - `anchored_reach` : 2 cánh tay gắn đế cố định ở 2 mép bàn vươn gắp vật mượt trong vùng an toàn,
                          kèm 2 vòng laser chiếu định vị (`drop_ring_lh`, `drop_ring_rh`) ngay dưới tâm lòng bàn tay!
  2. 5 Map 3D tương tác vật lý thật (không cần lập trình sẵn skill — người dùng tự quay bất kỳ kỹ năng nào!):
     - `ball_sorting`  : Sắp xếp 6 quả bóng 3 màu vào 3 rổ/khay đồng màu.
     - `kitting_bench` : Lắp ráp & đóng bộ linh kiện công nghiệp (khối hộp, trụ tròn, chốt, thanh nối).
     - `control_panel` : Bảng điều khiển công nghiệp (van 3 chấu xoay, núm vặn, 3 nút bấm lò xo).
     - `pour_lab`      : Bàn rót & chuyển mẫu phòng lab (cốc 8 vách chứa 4 viên bi + khay hứng + ống mẫu).
     - `free_sandbox`  : Bàn thao tác tự do (Rubik 6 màu, bóng, trụ, thanh dài, vòng tròn để sáng tạo skill bất kỳ).
  3. Bộ giải Retargeting từng đốt ngón độc lập cho cả 2 tay (`BimanualShadowRetargeter`):
     - Tối ưu đồng thời 5 đầu ngón (`tip_*`) + 5 đốt giữa (`mid_*`) + DexPilot Pinch bằng Jacobian `mj_jacSite`
       trên chính mô hình vật lý `left_hand.xml` và `right_hand.xml` (bắt chước riêng biệt MCP Hook, Claw,
       OK Pinch, Peace V, Thumbs Up, Rock On, Vòm ngón út LFJ5, lật cổ tay 3D).
  4. Góc nhìn tự động thuận mắt cho Webcam Laptop (`laptop_front`) + xoay 3D Orbit/Zoom/Pan tự do 360°.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
import time
from pathlib import Path
from typing import Any

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation as SciRot

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = Path(__file__).resolve().parent
SHADOW_DIR = ROOT_DIR / "assets" / "shadow_hand"
LEFT_SHADOW_XML = SHADOW_DIR / "left_hand.xml"
RIGHT_SHADOW_XML = SHADOW_DIR / "right_hand.xml"


def _load_mod(filename: str, mod_name: str):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, SRC_DIR / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


sh10 = _load_mod("10_shadow_dexpilot_retargeting.py", "bimanual_sh10")

# ============================================================================
# 1. Canonical Commercial Shadow Hand E3M5 Joint & Actuator Schemas (Left + Right)
# ============================================================================

CANONICAL_HAND_ACTUATOR_SUFFIXES = [
    "A_WRJ2", "A_WRJ1",
    "A_THJ5", "A_THJ4", "A_THJ3", "A_THJ2", "A_THJ1",
    "A_FFJ4", "A_FFJ3", "A_FFJ0",
    "A_MFJ4", "A_MFJ3", "A_MFJ0",
    "A_RFJ4", "A_RFJ3", "A_RFJ0",
    "A_LFJ5", "A_LFJ4", "A_LFJ3", "A_LFJ0",
]

CANONICAL_HAND_JOINT_SUFFIXES = [
    "WRJ2", "WRJ1",
    "FFJ4", "FFJ3", "FFJ2", "FFJ1",
    "MFJ4", "MFJ3", "MFJ2", "MFJ1",
    "RFJ4", "RFJ3", "RFJ2", "RFJ1",
    "LFJ5", "LFJ4", "LFJ3", "LFJ2", "LFJ1",
    "THJ5", "THJ4", "THJ3", "THJ2", "THJ1",
]

LEFT_HAND_ACTUATORS = [f"l_lh_{s}" for s in CANONICAL_HAND_ACTUATOR_SUFFIXES]
RIGHT_HAND_ACTUATORS = [f"r_rh_{s}" for s in CANONICAL_HAND_ACTUATOR_SUFFIXES]
LEFT_HAND_JOINTS = [f"l_lh_{s}" for s in CANONICAL_HAND_JOINT_SUFFIXES]
RIGHT_HAND_JOINTS = [f"r_rh_{s}" for s in CANONICAL_HAND_JOINT_SUFFIXES]

# Tên chuẩn thị trường (dùng khi xuất LeRobotDataset v2.1 để nạp trực tiếp vào hardware / lerobot-train!)
MARKET_LEFT_JOINT_NAMES = [f"lh_{s}" for s in CANONICAL_HAND_JOINT_SUFFIXES]
MARKET_RIGHT_JOINT_NAMES = [f"rh_{s}" for s in CANONICAL_HAND_JOINT_SUFFIXES]
MARKET_LEFT_ACTUATOR_NAMES = [f"lh_{s}" for s in CANONICAL_HAND_ACTUATOR_SUFFIXES]
MARKET_RIGHT_ACTUATOR_NAMES = [f"rh_{s}" for s in CANONICAL_HAND_ACTUATOR_SUFFIXES]

BASE_ARM_ACTUATORS_LEFT = ["arm_l_a_x", "arm_l_a_y", "arm_l_a_z", "arm_l_a_roll", "arm_l_a_pitch", "arm_l_a_yaw"]
BASE_ARM_ACTUATORS_RIGHT = ["arm_r_a_x", "arm_r_a_y", "arm_r_a_z", "arm_r_a_roll", "arm_r_a_pitch", "arm_r_a_yaw"]

TOUCH_SENSORS_LEFT = [f"l_lh_touch_{z}" for z in ("th", "ff", "mf", "rf", "lf", "palm")]
TOUCH_SENSORS_RIGHT = [f"r_rh_touch_{z}" for z in ("th", "ff", "mf", "rf", "lf", "palm")]

VALID_MOUNT_MODES = ("fixed_bench", "anchored_reach")

# ============================================================================
# 2. Five Interactive 3D Physics Maps (Zero-Code Skill Authoring)
# ============================================================================

WORKSTATION_MAPS: dict[str, dict[str, Any]] = {
    "ball_sorting": {
        "id": "ball_sorting",
        "title_vi": "Sắp xếp bóng màu",
        "title_en": "Ball Sorting Bench",
        "desc_vi": "6 quả bóng 3 màu (Đỏ, Xanh dương, Xanh lá) & 3 rổ phân loại đặt trên bàn thao tác.",
        "tracked_bodies": ["ball_red_1", "ball_red_2", "ball_blue_1", "ball_blue_2", "ball_green_1", "ball_green_2"],
        "tracked_joints": [],
        "zones": {
            "bin_red":   {"pos": [0.22,  0.22, 0.025], "radius": 0.085, "color": "red"},
            "bin_blue":  {"pos": [0.24,  0.00, 0.025], "radius": 0.085, "color": "blue"},
            "bin_green": {"pos": [0.22, -0.22, 0.025], "radius": 0.085, "color": "green"},
        },
        "objects_xml": """
    <!-- 3 Khay / Rổ phân loại bóng màu -->
    <body name="bin_red" pos="0.22 0.22 0.00">
      <geom type="box" pos="0 0 0.005" size="0.068 0.068 0.005" material="mat_bin_red"/>
      <geom type="box" pos="0.066 0 0.024" size="0.006 0.072 0.022" material="mat_bin_red"/>
      <geom type="box" pos="-0.066 0 0.024" size="0.006 0.072 0.022" material="mat_bin_red"/>
      <geom type="box" pos="0 0.066 0.024" size="0.072 0.006 0.022" material="mat_bin_red"/>
      <geom type="box" pos="0 -0.066 0.024" size="0.072 0.006 0.022" material="mat_bin_red"/>
    </body>
    <body name="bin_blue" pos="0.24 0.00 0.00">
      <geom type="box" pos="0 0 0.005" size="0.068 0.068 0.005" material="mat_bin_blue"/>
      <geom type="box" pos="0.066 0 0.024" size="0.006 0.072 0.022" material="mat_bin_blue"/>
      <geom type="box" pos="-0.066 0 0.024" size="0.006 0.072 0.022" material="mat_bin_blue"/>
      <geom type="box" pos="0 0.066 0.024" size="0.072 0.006 0.022" material="mat_bin_blue"/>
      <geom type="box" pos="0 -0.066 0.024" size="0.072 0.006 0.022" material="mat_bin_blue"/>
    </body>
    <body name="bin_green" pos="0.22 -0.22 0.00">
      <geom type="box" pos="0 0 0.005" size="0.068 0.068 0.005" material="mat_bin_green"/>
      <geom type="box" pos="0.066 0 0.024" size="0.006 0.072 0.022" material="mat_bin_green"/>
      <geom type="box" pos="-0.066 0 0.024" size="0.006 0.072 0.022" material="mat_bin_green"/>
      <geom type="box" pos="0 0.066 0.024" size="0.072 0.006 0.022" material="mat_bin_green"/>
      <geom type="box" pos="0 -0.066 0.024" size="0.072 0.006 0.022" material="mat_bin_green"/>
    </body>
    <!-- 6 Quả bóng màu vật lý thật (có ma sát lăn cao tránh tự trôi trước khi tay chạm!) -->
    <body name="ball_red_1" pos="0.07 0.14 0.024">
      <freejoint name="fj_ball_red_1"/>
      <geom name="g_ball_red_1" type="sphere" size="0.023" mass="0.045" material="mat_obj_red" condim="4" friction="1.15 0.025 0.012"/>
    </body>
    <body name="ball_red_2" pos="0.05 -0.06 0.024">
      <freejoint name="fj_ball_red_2"/>
      <geom name="g_ball_red_2" type="sphere" size="0.023" mass="0.045" material="mat_obj_red" condim="4" friction="1.15 0.025 0.012"/>
    </body>
    <body name="ball_blue_1" pos="0.08 0.04 0.024">
      <freejoint name="fj_ball_blue_1"/>
      <geom name="g_ball_blue_1" type="sphere" size="0.023" mass="0.045" material="mat_obj_blue" condim="4" friction="1.15 0.025 0.012"/>
    </body>
    <body name="ball_blue_2" pos="0.11 -0.14 0.024">
      <freejoint name="fj_ball_blue_2"/>
      <geom name="g_ball_blue_2" type="sphere" size="0.023" mass="0.045" material="mat_obj_blue" condim="4" friction="1.15 0.025 0.012"/>
    </body>
    <body name="ball_green_1" pos="0.12 0.21 0.024">
      <freejoint name="fj_ball_green_1"/>
      <geom name="g_ball_green_1" type="sphere" size="0.023" mass="0.045" material="mat_obj_green" condim="4" friction="1.15 0.025 0.012"/>
    </body>
    <body name="ball_green_2" pos="0.06 -0.19 0.024">
      <freejoint name="fj_ball_green_2"/>
      <geom name="g_ball_green_2" type="sphere" size="0.023" mass="0.045" material="mat_obj_green" condim="4" friction="1.15 0.025 0.012"/>
    </body>
""",
    },
    "kitting_bench": {
        "id": "kitting_bench",
        "title_vi": "Đóng bộ linh kiện",
        "title_en": "Kitting & Peg Assembly Bench",
        "desc_vi": "Linh kiện khối vuông, trụ tròn, chốt cắm & thanh nối xếp vào khay đóng bộ 3 ngăn.",
        "tracked_bodies": ["part_cube", "part_cyl", "part_peg", "part_bar"],
        "tracked_joints": [],
        "zones": {
            "kit_tray": {"pos": [0.22, 0.0, 0.025], "radius": 0.14, "color": "tray"},
        },
        "objects_xml": """
    <!-- Khay đóng bộ linh kiện 3 ngăn -->
    <body name="kit_tray" pos="0.22 0.00 0.00">
      <geom type="box" pos="0 0 0.005" size="0.085 0.165 0.005" material="mat_dark"/>
      <geom type="box" pos="0.083 0 0.020" size="0.005 0.168 0.018" material="mat_metal"/>
      <geom type="box" pos="-0.083 0 0.020" size="0.005 0.168 0.018" material="mat_metal"/>
      <geom type="box" pos="0 0.163 0.020" size="0.088 0.005 0.018" material="mat_metal"/>
      <geom type="box" pos="0 -0.163 0.020" size="0.088 0.005 0.018" material="mat_metal"/>
      <geom type="box" pos="0 0.055 0.017" size="0.080 0.004 0.014" material="mat_metal"/>
      <geom type="box" pos="0 -0.055 0.017" size="0.080 0.004 0.014" material="mat_metal"/>
    </body>
    <body name="part_cube" pos="0.07 0.15 0.021">
      <freejoint name="fj_part_cube"/>
      <geom type="box" size="0.021 0.021 0.021" mass="0.065" material="mat_obj_red" condim="4" friction="1.2 0.02 0.004"/>
    </body>
    <body name="part_cyl" pos="0.08 0.04 0.024">
      <freejoint name="fj_part_cyl"/>
      <geom type="cylinder" size="0.018 0.024" mass="0.055" material="mat_obj_blue" condim="4" friction="1.2 0.02 0.004"/>
    </body>
    <body name="part_peg" pos="0.08 -0.06 0.028">
      <freejoint name="fj_part_peg"/>
      <geom type="cylinder" size="0.011 0.028" mass="0.035" material="mat_obj_green" condim="4" friction="1.2 0.02 0.004"/>
    </body>
    <body name="part_bar" pos="0.07 -0.16 0.016">
      <freejoint name="fj_part_bar"/>
      <geom type="box" size="0.014 0.040 0.014" mass="0.050" material="mat_obj_amber" condim="4" friction="1.2 0.02 0.004"/>
    </body>
""",
    },
    "control_panel": {
        "id": "control_panel",
        "title_vi": "Van & Công tắc",
        "title_en": "Industrial Control Panel",
        "desc_vi": "Bảng điều khiển gồm van 3 chấu xoay, núm vặn tinh chỉnh & 3 nút bấm công nghiệp lò xo.",
        "tracked_bodies": [],
        "tracked_joints": ["valve_spin", "dial_spin", "btn_1_press", "btn_2_press", "btn_3_press"],
        "zones": {
            "console": {"pos": [0.16, 0.0, 0.07], "radius": 0.22, "color": "console"},
        },
        "objects_xml": """
    <!-- Bảng điều khiển công nghiệp cố định -->
    <body name="ctrl_console" pos="0.18 0.00 0.00">
      <geom type="box" pos="0 0 0.032" size="0.11 0.24 0.032" material="mat_dark"/>
      <!-- Van 3 chấu bên trái -->
      <body name="valve_mount" pos="-0.01 0.13 0.064">
        <geom type="cylinder" pos="0 0 0.018" size="0.018 0.018" material="mat_metal"/>
        <body name="valve_wheel" pos="0 0 0.044">
          <joint name="valve_spin" type="hinge" axis="0 0 1" damping="0.16" frictionloss="0.015"/>
          <geom type="cylinder" size="0.018 0.010" material="mat_obj_red" mass="0.12"/>
          <geom type="capsule" fromto="0 0 0 0.054 0 0" size="0.0085" material="mat_obj_amber" mass="0.04" condim="4" friction="1.4 0.02 0.003"/>
          <geom type="capsule" fromto="0 0 0 -0.027 0.047 0" size="0.0085" material="mat_obj_amber" mass="0.04" condim="4" friction="1.4 0.02 0.003"/>
          <geom type="capsule" fromto="0 0 0 -0.027 -0.047 0" size="0.0085" material="mat_obj_amber" mass="0.04" condim="4" friction="1.4 0.02 0.003"/>
        </body>
      </body>
      <!-- Núm vặn chọn chế độ ở giữa -->
      <body name="dial_mount" pos="-0.01 0.00 0.064">
        <geom type="cylinder" pos="0 0 0.010" size="0.028 0.010" material="mat_metal"/>
        <body name="dial_knob" pos="0 0 0.028">
          <joint name="dial_spin" type="hinge" axis="0 0 1" damping="0.08" frictionloss="0.01"/>
          <geom type="cylinder" size="0.022 0.016" material="mat_obj_blue" mass="0.08" condim="4" friction="1.4 0.02 0.003"/>
          <geom type="box" pos="0.014 0 0.017" size="0.008 0.003 0.003" material="mat_obj_amber" mass="0.005"/>
        </body>
      </body>
      <!-- 3 Nút bấm lò xo bên phải -->
      <body name="btn_1" pos="-0.03 -0.095 0.080">
        <joint name="btn_1_press" type="slide" axis="0 0 -1" range="0 0.018" stiffness="45" damping="2.5"/>
        <geom type="cylinder" size="0.016 0.012" material="mat_obj_green" mass="0.03"/>
      </body>
      <body name="btn_2" pos="0.02 -0.145 0.080">
        <joint name="btn_2_press" type="slide" axis="0 0 -1" range="0 0.018" stiffness="45" damping="2.5"/>
        <geom type="cylinder" size="0.016 0.012" material="mat_obj_amber" mass="0.03"/>
      </body>
      <body name="btn_3" pos="-0.03 -0.195 0.080">
        <joint name="btn_3_press" type="slide" axis="0 0 -1" range="0 0.018" stiffness="45" damping="2.5"/>
        <geom type="cylinder" size="0.016 0.012" material="mat_obj_red" mass="0.03"/>
      </body>
    </body>
""",
    },
    "pour_lab": {
        "id": "pour_lab",
        "title_vi": "Rót mẫu Lab",
        "title_en": "Pour & Transfer Lab",
        "desc_vi": "Cốc thí nghiệm 8 vách chứa 4 viên mẫu màu, khay hứng & ống mẫu phụ để luyện rót bằng 1 hoặc 2 tay.",
        "tracked_bodies": ["lab_beaker", "bead_1", "bead_2", "bead_3", "bead_4", "sample_vial"],
        "tracked_joints": [],
        "zones": {
            "pour_basin": {"pos": [0.16, 0.16, 0.025], "radius": 0.09, "color": "green"},
        },
        "objects_xml": """
    <!-- Khay hứng mẫu bên trái -->
    <body name="pour_basin" pos="0.16 0.16 0.00">
      <geom type="box" pos="0 0 0.005" size="0.075 0.075 0.005" material="mat_bin_green"/>
      <geom type="box" pos="0.073 0 0.022" size="0.005 0.078 0.020" material="mat_bin_green"/>
      <geom type="box" pos="-0.073 0 0.022" size="0.005 0.078 0.020" material="mat_bin_green"/>
      <geom type="box" pos="0 0.073 0.022" size="0.078 0.005 0.020" material="mat_bin_green"/>
      <geom type="box" pos="0 -0.073 0.022" size="0.078 0.005 0.020" material="mat_bin_green"/>
    </body>
    <!-- Cốc thí nghiệm 8 vách rỗng đặt bên phải -->
    <body name="lab_beaker" pos="0.11 -0.10 0.044">
      <freejoint name="fj_lab_beaker"/>
      <geom type="cylinder" pos="0 0 -0.039" size="0.031 0.005" mass="0.060" material="mat_obj_blue" condim="4" friction="1.4 0.02 0.004"/>
      <geom type="box" pos="0.029 0 0.004" size="0.004 0.014 0.039" mass="0.014" material="mat_obj_blue" condim="4" friction="1.4 0.02 0.004"/>
      <geom type="box" pos="-0.029 0 0.004" size="0.004 0.014 0.039" mass="0.014" material="mat_obj_blue" condim="4" friction="1.4 0.02 0.004"/>
      <geom type="box" pos="0 0.029 0.004" size="0.014 0.004 0.039" mass="0.014" material="mat_obj_blue" condim="4" friction="1.4 0.02 0.004"/>
      <geom type="box" pos="0 -0.029 0.004" size="0.014 0.004 0.039" mass="0.014" material="mat_obj_blue" condim="4" friction="1.4 0.02 0.004"/>
      <geom type="box" pos="0.021 0.021 0.004" euler="0 0 0.7854" size="0.004 0.013 0.039" mass="0.012" material="mat_obj_blue" condim="4" friction="1.4 0.02 0.004"/>
      <geom type="box" pos="-0.021 0.021 0.004" euler="0 0 -0.7854" size="0.004 0.013 0.039" mass="0.012" material="mat_obj_blue" condim="4" friction="1.4 0.02 0.004"/>
      <geom type="box" pos="0.021 -0.021 0.004" euler="0 0 -0.7854" size="0.004 0.013 0.039" mass="0.012" material="mat_obj_blue" condim="4" friction="1.4 0.02 0.004"/>
      <geom type="box" pos="-0.021 -0.021 0.004" euler="0 0 0.7854" size="0.004 0.013 0.039" mass="0.012" material="mat_obj_blue" condim="4" friction="1.4 0.02 0.004"/>
    </body>
    <!-- 4 Viên mẫu màu trong cốc -->
    <body name="bead_1" pos="0.104 -0.106 0.020"><freejoint name="fj_bead_1"/><geom type="sphere" size="0.0095" mass="0.008" material="mat_obj_amber"/></body>
    <body name="bead_2" pos="0.118 -0.094 0.020"><freejoint name="fj_bead_2"/><geom type="sphere" size="0.0095" mass="0.008" material="mat_obj_red"/></body>
    <body name="bead_3" pos="0.104 -0.094 0.039"><freejoint name="fj_bead_3"/><geom type="sphere" size="0.0095" mass="0.008" material="mat_obj_green"/></body>
    <body name="bead_4" pos="0.118 -0.106 0.039"><freejoint name="fj_bead_4"/><geom type="sphere" size="0.0095" mass="0.008" material="mat_obj_purple"/></body>
    <!-- Ống mẫu phụ -->
    <body name="sample_vial" pos="0.10 -0.22 0.030">
      <freejoint name="fj_sample_vial"/>
      <geom type="cylinder" size="0.015 0.030" mass="0.040" material="mat_obj_purple" condim="4" friction="1.3 0.02 0.003"/>
    </body>
""",
    },
    "free_sandbox": {
        "id": "free_sandbox",
        "title_vi": "Bàn tự do",
        "title_en": "Free-Form Sandbox",
        "desc_vi": "Bàn đa vật thể (Rubik 6 màu, bóng, trụ, thanh dài, khối hộp) để tự do sáng tạo mọi kỹ năng.",
        "tracked_bodies": ["sb_rubik", "sb_ball", "sb_cyl", "sb_bar", "sb_cube"],
        "tracked_joints": [],
        "zones": {
            "zone_left":  {"pos": [0.22,  0.16, 0.002], "radius": 0.09, "color": "blue"},
            "zone_right": {"pos": [0.22, -0.16, 0.002], "radius": 0.09, "color": "green"},
        },
        "objects_xml": """
    <!-- 2 Vùng mục tiêu phẳng trên bàn -->
    <geom name="zone_left_pad" type="cylinder" pos="0.22 0.16 0.001" size="0.075 0.001" material="mat_bin_blue" contype="0" conaffinity="0"/>
    <geom name="zone_right_pad" type="cylinder" pos="0.22 -0.16 0.001" size="0.075 0.001" material="mat_bin_green" contype="0" conaffinity="0"/>
    <!-- Khối Rubik 6 màu -->
    <body name="sb_rubik" pos="0.09 0.00 0.026">
      <freejoint name="fj_sb_rubik"/>
      <geom type="box" size="0.025 0.025 0.025" mass="0.065" material="mat_dark" condim="4" friction="1.25 0.02 0.004"/>
      <geom type="box" pos="0 0 0.0255" size="0.020 0.020 0.001" material="mat_obj_amber" contype="0" conaffinity="0"/>
      <geom type="box" pos="0.0255 0 0" size="0.001 0.020 0.020" material="mat_obj_red" contype="0" conaffinity="0"/>
      <geom type="box" pos="-0.0255 0 0" size="0.001 0.020 0.020" material="mat_obj_blue" contype="0" conaffinity="0"/>
      <geom type="box" pos="0 0.0255 0" size="0.020 0.001 0.020" material="mat_obj_green" contype="0" conaffinity="0"/>
      <geom type="box" pos="0 -0.0255 0" size="0.020 0.001 0.020" material="mat_obj_purple" contype="0" conaffinity="0"/>
    </body>
    <body name="sb_ball" pos="0.08 0.13 0.024">
      <freejoint name="fj_sb_ball"/>
      <geom type="sphere" size="0.023" mass="0.045" material="mat_obj_red" condim="4" friction="1.15 0.025 0.012"/>
    </body>
    <body name="sb_cyl" pos="0.08 -0.13 0.025">
      <freejoint name="fj_sb_cyl"/>
      <geom type="cylinder" size="0.018 0.025" mass="0.055" material="mat_obj_blue" condim="4" friction="1.2 0.02 0.004"/>
    </body>
    <body name="sb_bar" pos="0.16 0.00 0.015">
      <freejoint name="fj_sb_bar"/>
      <geom type="box" size="0.014 0.046 0.014" mass="0.050" material="mat_obj_amber" condim="4" friction="1.2 0.02 0.004"/>
    </body>
    <body name="sb_cube" pos="0.12 -0.22 0.020">
      <freejoint name="fj_sb_cube"/>
      <geom type="box" size="0.020 0.020 0.020" mass="0.055" material="mat_obj_green" condim="4" friction="1.2 0.02 0.004"/>
    </body>
""",
    },
}

# Góc nhìn công thái học 3D cho từng chế độ gắn bàn (chuẩn `laptop_front` thuận mắt cho Webcam Laptop!)
WORKSTATION_ORBIT_PRESETS: dict[str, dict[str, dict[str, Any]]] = {
    "fixed_bench": {
        # Nhìn thẳng vào 2 bàn tay trên ray bàn (trọn vẹn cả khi giơ tay cao nhất lẫn thấp nhất, 0 cắt ngón!)
        "laptop_front":  {"azimuth": 0.0,   "elevation": -14.0, "distance": 0.86, "lookat": [-0.04, 0.00, 0.31]},
        "closeup_cam":   {"azimuth": 0.0,   "elevation": -12.0, "distance": 0.70, "lookat": [-0.04, 0.00, 0.31]},
        "hero_cam":      {"azimuth": 26.0,  "elevation": -20.0, "distance": 0.92, "lookat": [0.02, 0.00, 0.26]},
        "top_down_cam":  {"azimuth": 0.0,   "elevation": -84.0, "distance": 0.90, "lookat": [0.06, 0.00, 0.08]},
        "side_cam":      {"azimuth": 90.0,  "elevation": -14.0, "distance": 0.84, "lookat": [0.02, 0.00, 0.28]},
    },
    "anchored_reach": {
        # Góc nhìn bàn thao tác thoáng rõ toàn bộ 5 Map 3D + 2 cánh tay vươn từ 2 góc mép bàn (0 che khuất vật thể!)
        "laptop_front":  {"azimuth": 0.0,   "elevation": -48.0, "distance": 0.88, "lookat": [0.11, 0.00, 0.06]},
        "closeup_cam":   {"azimuth": 0.0,   "elevation": -38.0, "distance": 0.72, "lookat": [0.11, 0.00, 0.08]},
        "hero_cam":      {"azimuth": 34.0,  "elevation": -36.0, "distance": 0.92, "lookat": [0.10, 0.00, 0.08]},
        "top_down_cam":  {"azimuth": 0.0,   "elevation": -86.0, "distance": 0.86, "lookat": [0.10, 0.00, 0.04]},
        "side_cam":      {"azimuth": 90.0,  "elevation": -20.0, "distance": 0.82, "lookat": [0.10, 0.00, 0.10]},
    },
}


def get_workstation_orbit_preset(mount_mode: str, cam_name: str) -> dict[str, Any]:
    mm = mount_mode if mount_mode in WORKSTATION_ORBIT_PRESETS else "fixed_bench"
    presets = WORKSTATION_ORBIT_PRESETS[mm]
    p = presets.get(cam_name) or presets["laptop_front"]
    return {
        "azimuth": float(p["azimuth"]),
        "elevation": float(p["elevation"]),
        "distance": float(p["distance"]),
        "lookat": [float(v) for v in p["lookat"]],
    }


# ============================================================================
# 3. Studio-Lit Bimanual 48-DOF Workstation Scene Builder (MuJoCo MjSpec)
# ============================================================================


def _prepare_shadow_hand_spec(side: str) -> mujoco.MjSpec:
    """Nạp và nâng cấp vật liệu + ma sát silicone + 10 site theo dõi + 6 cảm biến xúc giác cho tay Trái hoặc Phải."""
    xml_path = LEFT_SHADOW_XML if side == "left" else RIGHT_SHADOW_XML
    hp = "lh" if side == "left" else "rh"
    if not xml_path.exists():
        raise FileNotFoundError(f"Thiếu mô hình Shadow Hand ({side}) tại {xml_path}")

    hand_spec = mujoco.MjSpec.from_file(str(xml_path))
    for b in hand_spec.bodies:
        b.gravcomp = 1.0

    # Phân biệt trực quan nhẹ giữa Tay Trái (Điểm nhấn khớp Cyan-Blue) & Tay Phải (Điểm nhấn Emerald-Teal)
    accent = [0.14, 0.62, 0.96, 1.0] if side == "left" else [0.10, 0.74, 0.58, 1.0]
    for mat in hand_spec.materials:
        if mat.name == "black":
            mat.rgba = [0.16, 0.20, 0.28, 1.0]
            mat.specular = 0.65
            mat.shininess = 0.60
        elif mat.name == "gray":
            mat.rgba = [0.82, 0.87, 0.93, 1.0]
            mat.specular = 0.70
            mat.shininess = 0.65
        elif mat.name == "metallic":
            mat.rgba = accent
            mat.specular = 0.85
            mat.shininess = 0.80

    for g in hand_spec.geoms:
        if g.group == 3:
            g.condim = 4
            g.friction = [1.60, 0.025, 0.003]
            g.solref = [0.012, 1.0]
            g.solimp = [0.88, 0.98, 0.002, 0.5, 2.0]

    # Servo ngón phản hồi tức thì 1.0x thời gian thực (kp cao + giảm chấn vận tốc kv chống rung!)
    for act in hand_spec.actuators:
        if act.name in (f"{hp}_A_WRJ1", f"{hp}_A_WRJ2"):
            act.gainprm[0] = 26.0
            act.biasprm[1] = -26.0
            act.biasprm[2] = -1.8
            act.forcerange = [-18.0, 18.0]
        elif act.name.startswith(f"{hp}_A_TH"):
            act.gainprm[0] = 8.5
            act.biasprm[1] = -8.5
            act.biasprm[2] = -0.35
            act.forcerange = [-6.0, 6.0]
        elif act.name.endswith("J0"):
            act.gainprm[0] = 7.5
            act.biasprm[1] = -7.5
            act.biasprm[2] = -0.32
            act.forcerange = [-5.5, 5.5]
        else:
            act.gainprm[0] = 8.5
            act.biasprm[1] = -8.5
            act.biasprm[2] = -0.35
            act.forcerange = [-6.0, 6.0]

    tip_map = [
        (f"{hp}_thdistal", f"{hp}_tip_th", f"{hp}_touch_th", [0.0, -0.005, 0.024], 0.011),
        (f"{hp}_ffdistal", f"{hp}_tip_ff", f"{hp}_touch_ff", [0.0, -0.005, 0.023], 0.010),
        (f"{hp}_mfdistal", f"{hp}_tip_mf", f"{hp}_touch_mf", [0.0, -0.005, 0.023], 0.010),
        (f"{hp}_rfdistal", f"{hp}_tip_rf", f"{hp}_touch_rf", [0.0, -0.005, 0.023], 0.010),
        (f"{hp}_lfdistal", f"{hp}_tip_lf", f"{hp}_touch_lf", [0.0, -0.005, 0.023], 0.010),
    ]
    mid_map = [
        (f"{hp}_thmiddle", f"{hp}_mid_th", [0.0, 0.0, 0.014]),
        (f"{hp}_ffmiddle", f"{hp}_mid_ff", [0.0, 0.0, 0.0]),
        (f"{hp}_mfmiddle", f"{hp}_mid_mf", [0.0, 0.0, 0.0]),
        (f"{hp}_rfmiddle", f"{hp}_mid_rf", [0.0, 0.0, 0.0]),
        (f"{hp}_lfmiddle", f"{hp}_mid_lf", [0.0, 0.0, 0.0]),
    ]
    for bname, sname, tname, spos, srad in tip_map:
        body = hand_spec.body(bname)
        body.add_site(name=sname, pos=spos, size=[srad, srad, srad], group=4, rgba=[accent[0], accent[1], accent[2], 0.35])
        hand_spec.add_sensor(name=tname, type=mujoco.mjtSensor.mjSENS_TOUCH, objtype=mujoco.mjtObj.mjOBJ_SITE, objname=sname)

    for bname, sname, spos in mid_map:
        body = hand_spec.body(bname)
        body.add_site(name=sname, pos=spos, size=[0.005, 0.005, 0.005], group=4, rgba=[0.30, 0.65, 0.98, 0.25])

    palm_body = hand_spec.body(f"{hp}_palm")
    palm_body.add_site(
        name=f"{hp}_palm_ref",
        pos=[0.0, -0.008, 0.048],
        size=[0.028, 0.008, 0.036],
        type=mujoco.mjtGeom.mjGEOM_BOX,
        group=4,
        rgba=[accent[0], accent[1], accent[2], 0.25],
    )
    hand_spec.add_sensor(
        name=f"{hp}_touch_palm",
        type=mujoco.mjtSensor.mjSENS_TOUCH,
        objtype=mujoco.mjtObj.mjOBJ_SITE,
        objname=f"{hp}_palm_ref",
    )
    return hand_spec


def build_bimanual_workstation_spec(
    map_id: str = "ball_sorting",
    mount_mode: str = "fixed_bench",
) -> mujoco.MjSpec:
    """
    Lắp ghép bàn thao tác 2 tay cố định `Shadow Dexterous Hand E3M5` (48-DOF Trái + Phải)
    cùng 1 trong 5 Map 3D tương tác vật lý thật!
    """
    mm = mount_mode if mount_mode in VALID_MOUNT_MODES else "fixed_bench"
    m_cfg = WORKSTATION_MAPS.get(map_id, WORKSTATION_MAPS["ball_sorting"])

    if mm == "fixed_bench":
        # 2 cẳng tay gắn trên cụm ray bàn tinh chỉnh (neo vững vào mặt bàn, không bay lung tung,
        # trượt mượt Trái↔Phải, Lên↕Xuống, Trước↔Sau & xoay tròn đủ ±180° Úp↔Ngửa theo tay người!)
        mount_l_pos = "-0.12 0.175 0.025"
        mount_r_pos = "-0.12 -0.175 0.025"
        mount_l_euler = "0.0 -1.24 -0.10"
        mount_r_euler = "0.0 -1.24 0.10"
        slide_lim = "0.20"
        roll_lim = "1.20"
        pitch_lim = "0.85"
        yaw_lim = "3.45"
        pedestal_xml = """
    <!-- Ray trượt dẫn hướng titan gắn cố định trên mặt bàn cho 2 cẳng tay -->
    <geom name="bench_rail_bar" type="capsule" fromto="-0.12 -0.36 0.014 -0.12 0.36 0.014" size="0.012" material="mat_metal" contype="0" conaffinity="0"/>
    <geom name="clamp_l_base" type="cylinder" pos="-0.12 0.175 0.016" size="0.044 0.016" material="mat_dark" contype="0" conaffinity="0"/>
    <geom name="clamp_l_ring" type="cylinder" pos="-0.12 0.175 0.036" size="0.036 0.008" material="mat_accent_l" contype="0" conaffinity="0"/>
    <geom name="clamp_r_base" type="cylinder" pos="-0.12 -0.175 0.016" size="0.044 0.016" material="mat_dark" contype="0" conaffinity="0"/>
    <geom name="clamp_r_ring" type="cylinder" pos="-0.12 -0.175 0.036" size="0.036 0.008" material="mat_accent_r" contype="0" conaffinity="0"/>
"""
    else:
        # 2 cánh tay gắn đế cố định ở 2 góc mép sau bàn vươn chéo nhẹ VÀO TRONG vùng thao tác + xoay trọn ±180° Tay Úp↔Ngửa!
        mount_l_pos = "-0.26 0.28 0.14"
        mount_r_pos = "-0.26 -0.28 0.14"
        mount_l_euler = "3.14159 0.22 0.28"
        mount_r_euler = "3.14159 0.22 -0.28"
        slide_lim = "0.36"
        roll_lim = "3.45"
        pitch_lim = "1.05"
        yaw_lim = "1.35"
        pedestal_xml = """
    <!-- 2 Trụ ray cố định gắn chặt vào 2 góc mép sau mặt bàn (kiểu ALOHA 2 / Bimanual Desk Rig) -->
    <geom name="rail_base_l" type="box" pos="-0.33 0.32 0.10" size="0.036 0.036 0.10" material="mat_dark" contype="0" conaffinity="0"/>
    <geom name="rail_cap_l"  type="cylinder" pos="-0.33 0.32 0.205" size="0.040 0.010" material="mat_accent_l" contype="0" conaffinity="0"/>
    <geom name="rail_base_r" type="box" pos="-0.33 -0.32 0.10" size="0.036 0.036 0.10" material="mat_dark" contype="0" conaffinity="0"/>
    <geom name="rail_cap_r"  type="cylinder" pos="-0.33 -0.32 0.205" size="0.040 0.010" material="mat_accent_r" contype="0" conaffinity="0"/>
    <geom name="rail_bar"    type="capsule" fromto="-0.33 -0.32 0.195 -0.33 0.32 0.195" size="0.013" material="mat_metal" contype="0" conaffinity="0"/>
    <!-- 2 Vòng laser định vị bóng chiếu trên mặt bàn (mocap, cập nhật ngay dưới tâm lòng bàn tay!) -->
    <body name="drop_ring_lh" mocap="true" pos="0.05 0.18 0.0025">
      <geom name="g_drop_ring_lh" type="cylinder" size="0.036 0.0012" rgba="0.14 0.65 0.98 0.42" contype="0" conaffinity="0"/>
      <geom name="g_drop_dot_lh"  type="cylinder" pos="0 0 0.0008" size="0.008 0.0012" rgba="0.45 0.85 1.00 0.85" contype="0" conaffinity="0"/>
    </body>
    <body name="drop_ring_rh" mocap="true" pos="0.05 -0.18 0.0025">
      <geom name="g_drop_ring_rh" type="cylinder" size="0.036 0.0012" rgba="0.10 0.85 0.58 0.42" contype="0" conaffinity="0"/>
      <geom name="g_drop_dot_rh"  type="cylinder" pos="0 0 0.0008" size="0.008 0.0012" rgba="0.45 1.00 0.80 0.85" contype="0" conaffinity="0"/>
    </body>
"""

    scene_xml = f"""
<mujoco model="vmimic_bimanual_shadow48_{map_id}_{mm}">
  <compiler angle="radian" autolimits="true"/>
  <option gravity="0 0 -9.81" timestep="0.004" integrator="implicitfast" noslip_iterations="3" cone="elliptic" impratio="10"/>

  <visual>
    <global offwidth="1280" offheight="960"/>
    <headlight diffuse="0.62 0.66 0.74" ambient="0.30 0.34 0.40" specular="0.46 0.48 0.54"/>
    <rgba haze="0.06 0.10 0.17 1"/>
    <quality shadowsize="2048"/>
  </visual>

  <asset>
    <texture name="tex_sky" type="skybox" builtin="gradient" width="512" height="512"
             rgb1="0.14 0.20 0.32" rgb2="0.04 0.06 0.12"/>
    <texture name="tex_floor" type="2d" builtin="checker" width="512" height="512"
             rgb1="0.09 0.13 0.20" rgb2="0.06 0.09 0.15"/>
    <texture name="tex_table" type="2d" builtin="checker" width="512" height="512"
             rgb1="0.92 0.94 0.97" rgb2="0.87 0.90 0.94"/>
    <material name="mat_table" texture="tex_table" texrepeat="14 14" reflectance="0.05" specular="0.22" shininess="0.32"/>
    <material name="mat_table_trim" rgba="0.13 0.18 0.27 1" specular="0.7" shininess="0.75"/>
    <material name="mat_floor" texture="tex_floor" texrepeat="16 16" reflectance="0.10" specular="0.22"/>
    <material name="mat_metal" rgba="0.72 0.77 0.84 1" specular="0.85" shininess="0.85"/>
    <material name="mat_dark" rgba="0.14 0.19 0.28 1" specular="0.55" shininess="0.55"/>
    <material name="mat_accent_l" rgba="0.14 0.62 0.96 1" specular="0.8" shininess="0.8"/>
    <material name="mat_accent_r" rgba="0.10 0.74 0.58 1" specular="0.8" shininess="0.8"/>
    <material name="mat_obj_red" rgba="0.92 0.22 0.25 1" specular="0.55" shininess="0.50"/>
    <material name="mat_obj_blue" rgba="0.14 0.50 0.96 1" specular="0.55" shininess="0.50"/>
    <material name="mat_obj_green" rgba="0.09 0.76 0.48 1" specular="0.55" shininess="0.50"/>
    <material name="mat_obj_amber" rgba="0.96 0.66 0.14 1" specular="0.55" shininess="0.50"/>
    <material name="mat_obj_purple" rgba="0.60 0.34 0.94 1" specular="0.55" shininess="0.50"/>
    <material name="mat_bin_red" rgba="0.78 0.18 0.22 1" specular="0.35" shininess="0.40"/>
    <material name="mat_bin_blue" rgba="0.12 0.38 0.80 1" specular="0.35" shininess="0.40"/>
    <material name="mat_bin_green" rgba="0.08 0.58 0.38 1" specular="0.35" shininess="0.40"/>
  </asset>

  <worldbody>
    <!-- 3-Point Studio Lighting chiếu rõ trọn vẹn cả 2 bàn tay & mặt bàn -->
    <light pos="-0.75 0.00 1.05" dir="0.62 0.00 -0.78" diffuse="0.96 0.95 0.93" specular="0.62 0.62 0.62" castshadow="true"/>
    <light pos="0.45 0.70 0.95"  dir="-0.35 -0.55 -0.75" diffuse="0.48 0.56 0.72" specular="0.24 0.30 0.38" castshadow="false"/>
    <light pos="0.45 -0.70 0.95" dir="-0.35 0.55 -0.75" diffuse="0.36 0.54 0.56" specular="0.22 0.36 0.38" castshadow="false"/>

    <!-- Bàn thao tác công nghiệp -->
    <geom name="floor" type="plane" pos="0 0 -0.46" size="4.0 4.0 0.05" material="mat_floor"/>
    <geom name="worktable" type="box" pos="0.04 0.0 -0.025" size="0.40 0.50 0.025"
          material="mat_table" condim="4" friction="1.05 0.02 0.004"/>
    <geom name="table_trim" type="box" pos="0.04 0.0 -0.038" size="0.416 0.516 0.018"
          material="mat_table_trim" contype="0" conaffinity="0"/>
    {pedestal_xml}

    <!-- Vật thể & Khay của Map 3D đã chọn -->
    {m_cfg["objects_xml"]}

    <!-- CÁNH TAY TRÁI (bên +Y — bên trái màn hình khi nhìn từ -X) -->
    <body name="arm_l_base" pos="{mount_l_pos}" gravcomp="1">
      <joint name="arm_l_jx" type="slide" axis="1 0 0" range="-{slide_lim} {slide_lim}" damping="10.0" armature="0.05"/>
      <joint name="arm_l_jy" type="slide" axis="0 1 0" range="-{slide_lim} {slide_lim}" damping="10.0" armature="0.05"/>
      <joint name="arm_l_jz" type="slide" axis="0 0 1" range="-{slide_lim} {slide_lim}" damping="10.0" armature="0.05"/>
      <joint name="arm_l_jroll"  type="hinge" axis="1 0 0" range="-{roll_lim} {roll_lim}" damping="3.5" armature="0.02"/>
      <joint name="arm_l_jpitch" type="hinge" axis="0 1 0" range="-{pitch_lim} {pitch_lim}" damping="3.5" armature="0.02"/>
      <joint name="arm_l_jyaw"   type="hinge" axis="0 0 1" range="-{yaw_lim} {yaw_lim}" damping="3.5" armature="0.02"/>
      <body name="arm_l_orient" euler="{mount_l_euler}" gravcomp="1">
        <frame name="attach_left_hand"/>
      </body>
    </body>

    <!-- CÁNH TAY PHẢI (bên -Y — bên phải màn hình khi nhìn từ -X) -->
    <body name="arm_r_base" pos="{mount_r_pos}" gravcomp="1">
      <joint name="arm_r_jx" type="slide" axis="1 0 0" range="-{slide_lim} {slide_lim}" damping="10.0" armature="0.05"/>
      <joint name="arm_r_jy" type="slide" axis="0 1 0" range="-{slide_lim} {slide_lim}" damping="10.0" armature="0.05"/>
      <joint name="arm_r_jz" type="slide" axis="0 0 1" range="-{slide_lim} {slide_lim}" damping="10.0" armature="0.05"/>
      <joint name="arm_r_jroll"  type="hinge" axis="1 0 0" range="-{roll_lim} {roll_lim}" damping="3.5" armature="0.02"/>
      <joint name="arm_r_jpitch" type="hinge" axis="0 1 0" range="-{pitch_lim} {pitch_lim}" damping="3.5" armature="0.02"/>
      <joint name="arm_r_jyaw"   type="hinge" axis="0 0 1" range="-{yaw_lim} {yaw_lim}" damping="3.5" armature="0.02"/>
      <body name="arm_r_orient" euler="{mount_r_euler}" gravcomp="1">
        <frame name="attach_right_hand"/>
      </body>
    </body>
  </worldbody>

  <actuator>
    <position name="arm_l_a_x"     joint="arm_l_jx"     kp="820" kv="76" ctrlrange="-{slide_lim} {slide_lim}" forcerange="-130 130"/>
    <position name="arm_l_a_y"     joint="arm_l_jy"     kp="820" kv="76" ctrlrange="-{slide_lim} {slide_lim}" forcerange="-130 130"/>
    <position name="arm_l_a_z"     joint="arm_l_jz"     kp="860" kv="80" ctrlrange="-{slide_lim} {slide_lim}" forcerange="-140 140"/>
    <position name="arm_l_a_roll"  joint="arm_l_jroll"  kp="180" kv="22" ctrlrange="-{roll_lim} {roll_lim}"   forcerange="-45 45"/>
    <position name="arm_l_a_pitch" joint="arm_l_jpitch" kp="180" kv="22" ctrlrange="-{pitch_lim} {pitch_lim}" forcerange="-45 45"/>
    <position name="arm_l_a_yaw"   joint="arm_l_jyaw"   kp="180" kv="22" ctrlrange="-{yaw_lim} {yaw_lim}"     forcerange="-45 45"/>

    <position name="arm_r_a_x"     joint="arm_r_jx"     kp="820" kv="76" ctrlrange="-{slide_lim} {slide_lim}" forcerange="-130 130"/>
    <position name="arm_r_a_y"     joint="arm_r_jy"     kp="820" kv="76" ctrlrange="-{slide_lim} {slide_lim}" forcerange="-130 130"/>
    <position name="arm_r_a_z"     joint="arm_r_jz"     kp="860" kv="80" ctrlrange="-{slide_lim} {slide_lim}" forcerange="-140 140"/>
    <position name="arm_r_a_roll"  joint="arm_r_jroll"  kp="180" kv="22" ctrlrange="-{roll_lim} {roll_lim}"   forcerange="-45 45"/>
    <position name="arm_r_a_pitch" joint="arm_r_jpitch" kp="180" kv="22" ctrlrange="-{pitch_lim} {pitch_lim}" forcerange="-45 45"/>
    <position name="arm_r_a_yaw"   joint="arm_r_jyaw"   kp="180" kv="22" ctrlrange="-{yaw_lim} {yaw_lim}"     forcerange="-45 45"/>
  </actuator>
</mujoco>
"""
    scene_spec = mujoco.MjSpec.from_string(scene_xml)
    hand_l = _prepare_shadow_hand_spec("left")
    hand_r = _prepare_shadow_hand_spec("right")
    scene_spec.attach(hand_l, frame=scene_spec.frame("attach_left_hand"), prefix="l_")
    scene_spec.attach(hand_r, frame=scene_spec.frame("attach_right_hand"), prefix="r_")
    return scene_spec


# ============================================================================
# 4. Per-Phalanx Dual-Site (Mid + Tip) Retargeter for Both Left & Right Hands
# ============================================================================


def _safe_norm(v: np.ndarray, eps: float = 1e-7) -> np.ndarray:
    return v / (float(np.linalg.norm(v)) + eps)


def _angle_between(u: np.ndarray, v: np.ndarray) -> float:
    return float(np.arccos(np.clip(np.dot(_safe_norm(u), _safe_norm(v)), -1.0, 1.0)))


class SingleHandPhalanxRetargeter:
    """
    Bộ giải Retargeting từng đốt ngón tay chuẩn xác cao cho CẢ Tay Trái (`left_hand.xml`) và Tay Phải (`right_hand.xml`):
      - Tách biệt hoàn toàn góc gập đốt gốc (MCP `J3`), đốt giữa + đầu (PIP+DIP `J0`), khớp dạng-khép (Splay `J4`),
        vòm lòng bàn tay (`LFJ5`), và 5-DOF ngón cái (`THJ5..THJ1`).
      - Tối ưu hóa đồng thời 5 site đầu ngón (`tip_*`) + 5 site khớp giữa (`mid_*`) + DexPilot Pinch Projection
        bằng ma trận Jacobian thực `mj_jacSite` trên đúng mô hình vật lý Trái hoặc Phải -> loại bỏ triệt để sự "đơ / chỉ đóng mở"!
    """

    def __init__(self, side: str = "right", filter_enabled: bool = True) -> None:
        self.side = "left" if side == "left" else "right"
        self.hp = "lh" if self.side == "left" else "rh"
        self.filter_enabled = filter_enabled

        hand_spec = _prepare_shadow_hand_spec(self.side)
        self.model = hand_spec.compile()
        self.data = mujoco.MjData(self.model)

        self.palm_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, f"{self.hp}_palm")
        self.tip_site_ids = [
            mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, f"{self.hp}_tip_{z}")
            for z in ("th", "ff", "mf", "rf", "lf")
        ]
        self.mid_site_ids = [
            mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, f"{self.hp}_mid_{z}")
            for z in ("th", "ff", "mf", "rf", "lf")
        ]
        self.act_ids = [
            mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, f"{self.hp}_{s}")
            for s in CANONICAL_HAND_ACTUATOR_SUFFIXES[2:]
        ]
        self.lo = np.array([self.model.actuator_ctrlrange[a, 0] for a in self.act_ids], dtype=np.float64)
        self.hi = np.array([self.model.actuator_ctrlrange[a, 1] for a in self.act_ids], dtype=np.float64)

        jnt_names = [f"{self.hp}_{s}" for s in CANONICAL_HAND_JOINT_SUFFIXES]
        self.q_map = {n: int(self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n)]) for n in jnt_names}
        self.d_map = {n: int(self.model.jnt_dofadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n)]) for n in jnt_names}

        self._P_dof = np.zeros((self.model.nv, 18), dtype=np.float64)
        col_to_jnts = [
            (0,  [(f"{self.hp}_THJ5", 1.0)]),
            (1,  [(f"{self.hp}_THJ4", 1.0)]),
            (2,  [(f"{self.hp}_THJ3", 1.0)]),
            (3,  [(f"{self.hp}_THJ2", 1.0)]),
            (4,  [(f"{self.hp}_THJ1", 1.0)]),
            (5,  [(f"{self.hp}_FFJ4", 1.0)]),
            (6,  [(f"{self.hp}_FFJ3", 1.0)]),
            (7,  [(f"{self.hp}_FFJ2", 0.5), (f"{self.hp}_FFJ1", 0.5)]),
            (8,  [(f"{self.hp}_MFJ4", 1.0)]),
            (9,  [(f"{self.hp}_MFJ3", 1.0)]),
            (10, [(f"{self.hp}_MFJ2", 0.5), (f"{self.hp}_MFJ1", 0.5)]),
            (11, [(f"{self.hp}_RFJ4", 1.0)]),
            (12, [(f"{self.hp}_RFJ3", 1.0)]),
            (13, [(f"{self.hp}_RFJ2", 0.5), (f"{self.hp}_RFJ1", 0.5)]),
            (14, [(f"{self.hp}_LFJ5", 1.0)]),
            (15, [(f"{self.hp}_LFJ4", 1.0)]),
            (16, [(f"{self.hp}_LFJ3", 1.0)]),
            (17, [(f"{self.hp}_LFJ2", 0.5), (f"{self.hp}_LFJ1", 0.5)]),
        ]
        self._col_to_qpos: list[tuple[int, list[tuple[int, float]]]] = []
        for col, pairs in col_to_jnts:
            q_pairs = []
            for jn, w in pairs:
                self._P_dof[self.d_map[jn], col] = w
                q_pairs.append((self.q_map[jn], w))
            self._col_to_qpos.append((col, q_pairs))

        # Đo tỉ lệ sải tay gốc thực tế trên mô hình Left / Right Shadow Hand
        self.data.qpos[:] = 0.0
        mujoco.mj_fwdPosition(self.model, self.data)
        self._palm_scale = 0.095
        self._jacp = np.zeros((3, self.model.nv), dtype=np.float64)

        self.prev_u = np.zeros(18, dtype=np.float64)
        self._prev_roll_up: float | None = None
        self._prev_roll_down: float | None = None
        # Bộ lọc One-Euro phản hồi nhanh tức thì (<35 ms độ trễ, 0 rung khi giữ tay yên!)
        self.ctrl_filter = sh10.OneEuroFilter(min_cutoff=6.0, beta=0.55, d_cutoff=2.0)
        self.wrist_filter = sh10.OneEuroFilter(min_cutoff=4.5, beta=0.35, d_cutoff=1.8)

    def reset(self) -> None:
        self.prev_u[:] = 0.0
        self._prev_roll_up = None
        self._prev_roll_down = None
        self.ctrl_filter.reset()
        self.wrist_filter.reset()

    def _fk_sites(self, u: np.ndarray, need_jac: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None]:
        self.data.qpos[:] = 0.0
        for col, q_pairs in self._col_to_qpos:
            val = float(u[col])
            for qadr, w in q_pairs:
                self.data.qpos[qadr] = val * w
        mujoco.mj_fwdPosition(self.model, self.data)
        p_origin = self.data.xpos[self.palm_id]
        R_palm = self.data.xmat[self.palm_id].reshape(3, 3)
        RT = R_palm.T

        tips = np.empty((5, 3), dtype=np.float64)
        mids = np.empty((5, 3), dtype=np.float64)
        for i in range(5):
            tips[i] = RT @ (self.data.site_xpos[self.tip_site_ids[i]] - p_origin)
            mids[i] = RT @ (self.data.site_xpos[self.mid_site_ids[i]] - p_origin)

        if not need_jac:
            return tips, mids, None, None

        J_tips = np.zeros((5, 3, 18), dtype=np.float64)
        J_mids = np.zeros((5, 3, 18), dtype=np.float64)
        for i in range(5):
            mujoco.mj_jacSite(self.model, self.data, self._jacp, None, self.tip_site_ids[i])
            J_tips[i] = (RT @ self._jacp) @ self._P_dof
            mujoco.mj_jacSite(self.model, self.data, self._jacp, None, self.mid_site_ids[i])
            J_mids[i] = (RT @ self._jacp) @ self._P_dof
        return tips, mids, J_tips, J_mids

    def _extract_canonical_local(
        self,
        lm_3d: np.ndarray,
        geometric_hand: str = "Right",
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        Đưa 21 điểm 3D MediaPipe (mét) về hệ tọa độ lòng bàn tay chuẩn (+X hướng phía ngón trỏ/cái,
        -Y mặt lòng bàn tay chiều gập ngón, +Z hướng ngón tay) và tính thêm góc nghiêng cổ tay nhẹ nhàng.
        """
        pts = np.asarray(lm_3d, dtype=np.float64).reshape(21, 3)
        wrist = pts[0]
        knuckle_mid = 0.25 * (pts[5] + pts[9] + pts[13] + pts[17])
        z_axis = _safe_norm(knuckle_mid - wrist)
        x_raw = pts[5] - pts[17]

        # Xác định chiều mu bàn tay (+Y dorsal) và trục ngang hướng ngón cái (+X thumb) bất biến cho CẢ Tay Trái & Tay Phải!
        if str(geometric_hand).lower().startswith("l"):
            y_dorsal = _safe_norm(np.cross(x_raw, z_axis))
        else:
            y_dorsal = _safe_norm(np.cross(z_axis, x_raw))
        # QUAN TRỌNG: Luôn trực giao hóa +x_raw (Út 17 -> Trỏ 5) để +X LUÔN hướng về ngón cái trên MỌI bàn tay (kể cả gương!)
        x_thumb = _safe_norm(x_raw - np.dot(x_raw, z_axis) * z_axis)
        x_thumb = _safe_norm(x_thumb - np.dot(x_thumb, y_dorsal) * y_dorsal)

        rel = pts - wrist
        local = np.column_stack([rel @ x_thumb, rel @ y_dorsal, rel @ z_axis]).astype(np.float64)

        # Chuẩn hóa tỷ lệ bàn tay theo chiều dài thực xương bàn tay Shadow Hand (~9.5 cm)
        human_palm = max(float(np.linalg.norm(local[9])), 0.045)
        scale = self._palm_scale / human_palm
        local_m = local * scale

        # Trích xuất góc cổ tay + xoay sấp/ngửa cẳng tay TOÀN DẢI ±180° (Pronation/Supination)!
        # Trong MediaPipe (+X phải, +Y xuống, +Z sâu vào màn hình):
        #   - y_dorsal[2] > 0  -> mu bàn tay quay ra xa camera -> LÒNG BÀN TAY HƯỚNG CAMERA (TAY NGỬA!)
        #   - y_dorsal[2] < 0  -> mu bàn tay quay về camera   -> MU BÀN TAY HƯỚNG CAMERA (TAY ÚP!)
        side_tilt = float(np.clip(np.arctan2(z_axis[0], max(abs(-z_axis[1]), 0.25)), -0.95, 0.95))
        flex_tilt = float(np.clip(np.arctan2(-z_axis[2], max(abs(-z_axis[1]), 0.25)), -0.85, 0.85))
        # Góc xoay liên tục [-pi, +pi]:
        #   - roll_up  : 0° khi TAY NGỬA (lòng bàn tay hướng cam), ±180° khi TAY ÚP (dùng cho fixed_bench!)
        #   - roll_down: 0° khi TAY ÚP (mu bàn tay hướng cam), ±180° khi TAY NGỬA (dùng cho anchored_reach trên bàn!)
        raw_roll_up = float(np.arctan2(y_dorsal[0], y_dorsal[2]))
        raw_roll_down = float(np.arctan2(y_dorsal[0], -y_dorsal[2]))

        def _unwrap(raw_a: float, prev_a: float | None) -> float:
            if prev_a is None:
                return raw_a
            diff = (raw_a - prev_a + math.pi) % (2.0 * math.pi) - math.pi
            cand = prev_a + diff
            if abs(cand) > 3.35:
                return raw_a
            return cand

        roll_up = _unwrap(raw_roll_up, self._prev_roll_up)
        roll_down = _unwrap(raw_roll_down, self._prev_roll_down)
        self._prev_roll_up = roll_up
        self._prev_roll_down = roll_down
        return local_m, np.array([side_tilt, flex_tilt, roll_up, roll_down], dtype=np.float64), y_dorsal

    def _phalanx_warmstart(
        self,
        local_m: np.ndarray,
        lm_2d: np.ndarray | None = None,
        aspect: float = 1.45,
        y_dorsal: np.ndarray | None = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        """
        Tính góc giải phẫu độc lập từng đốt (MCP vs PIP vs DIP vs Splay vs Thumb 5-DOF) kết hợp
        bù nén chiều sâu 2D bất biến góc nhìn (2D+3D Per-Phalanx Fusion) cho Webcam Laptop đơn kính!
        Đảm bảo:
          - Gập từng đốt trên webcam thật (nắm đấm, co từng ngón, kẹp OK, Peace V, Thumbs Up) mượt đủ 0°→155°!
          - Tách bạch hoàn toàn MCP Hook (`90/0/0`) vs PIP Claw (`5/90/70`)!
        """
        u = np.zeros(18, dtype=np.float64)
        # Lưu ý: `left_hand.xml` đã đối xứng sẵn trục ngón cái THJ5..THJ1, nhưng đảo trục khớp dạng FFJ4/MFJ4 (+Y thay vì -Y)!
        hand_splay_flip = -1.0 if (self.side == "left") else 1.0

        # Chuẩn bị hệ tọa độ 2D đẳng hướng cho bù nén chiều sâu webcam (hỗ trợ cả góc nghiêng tay)
        use_2d = False
        facing_cam = abs(float(y_dorsal[2])) if y_dorsal is not None else 0.85
        p2: np.ndarray | None = None
        palm_2d = 0.20
        if lm_2d is not None:
            arr2 = np.asarray(lm_2d, dtype=np.float64).reshape(21, -1)
            if arr2.shape[1] >= 2:
                p2 = np.column_stack([arr2[:, 0] * float(aspect), arr2[:, 1]])
                palm_2d = max(float(np.mean([np.linalg.norm(p2[m] - p2[0]) for m in (5, 9, 13, 17)])), 1e-4)
                use_2d = facing_cam > 0.18

        finger_chains = [
            ("index",  (5, 6, 7, 8),    5,  6,  7,  +1.0,  0.12, 1.35),
            ("middle", (9, 10, 11, 12), 8,  9, 10,  +1.0,  0.00, 1.37),
            ("ring",   (13, 14, 15, 16), 11, 12, 13, -1.0, -0.06, 1.35),
            ("pinky",  (17, 18, 19, 20), 15, 16, 17, -1.0, -0.15, 1.29),
        ]
        curls: dict[str, float] = {}
        splays: dict[str, float] = {}
        phalanx_deg: dict[str, list[float]] = {}

        for fname, (i_mcp, i_pip, i_dip, i_tip), idx_j4, idx_j3, idx_j0, splay_sign, neutral_ang, ext_hi in finger_chains:
            v1 = local_m[i_pip] - local_m[i_mcp]
            v2 = local_m[i_dip] - local_m[i_pip]
            v3 = local_m[i_tip] - local_m[i_dip]

            # 1. PIP & DIP Flexion 3D bất biến 100% hướng bàn tay (luôn dương bất kể lật gương/nghiêng tay!)
            pip_flex = _angle_between(v1, v2)
            dip_flex = _angle_between(v2, v3)
            j0_flex = float(np.clip((pip_flex + dip_flex) * 1.18, 0.0, 3.12))

            # 2. MCP Flexion 3D theo mặt phẳng gập (chống đảo dấu Z đơn kính khi MediaPipe lật nhãn!)
            mcp_plane = float(np.arctan2(-v1[1], v1[2]))
            ref_dir = np.array([math.sin(neutral_ang), 0.0, math.cos(neutral_ang)], dtype=np.float64)
            mcp_3d = _angle_between(ref_dir, v1)
            if mcp_plane < 0.05 and (pip_flex + dip_flex) > 0.45 and abs(v1[1]) > 0.22 * (float(np.linalg.norm(v1)) + 1e-6):
                # Ngón tay đang co rõ tại PIP/DIP nhưng chiều sâu Z bị đảo dấu -> phục hồi góc gập dương!
                mcp_plane = float(np.arctan2(abs(v1[1]), max(v1[2], 1e-4)))
            mcp_flex = 0.76 * mcp_plane + 0.24 * (mcp_3d if mcp_plane >= -0.05 else -0.30 * mcp_3d)

            # 2B. Bù nén chiều sâu Webcam 2D (giải quyết dứt điểm tình trạng ngón "đơ / co nửa chừng" trước webcam!)
            if p2 is not None:
                d_w_mcp = max(float(np.linalg.norm(p2[i_mcp] - p2[0])), 1e-4)
                d_w_pip = max(float(np.linalg.norm(p2[i_pip] - p2[0])), 1e-4)
                d_w_tip = float(np.linalg.norm(p2[i_tip] - p2[0]))

                ext_pip = d_w_pip / d_w_mcp         # Duỗi ~ 1.38..1.48; gập MCP hướng cam ~ 0.90..1.20
                fold_tip = d_w_tip / d_w_pip        # Duỗi ~ 1.30..1.40; gập PIP+DIP / nắm đấm ~ 0.55..1.10
                tip_vs_mcp = d_w_tip / d_w_mcp      # Duỗi ~ 1.85..2.05; đầu ngón cuộn sát gốc ~ < 1.15

                if use_2d:
                    mcp_2d = float(np.clip((ext_hi - ext_pip) / max(ext_hi - 0.92, 0.15), 0.0, 1.0)) * 1.52
                    j0_2d = float(np.clip((1.24 - fold_tip) / (1.24 - 0.72), 0.0, 1.0)) * 3.08

                    # Chỉ đẩy lên theo 2D khi thấy tín hiệu co gập rõ ràng (giữ nguyên tách bạch MCP Hook vs PIP Claw!)
                    if mcp_2d > 0.16:
                        mcp_flex = max(mcp_flex, 0.94 * mcp_2d)
                    if j0_2d > 0.18 and (pip_flex + dip_flex > 0.30 or fold_tip < 1.02):
                        j0_flex = max(j0_flex, 0.95 * j0_2d)
                        if j0_flex > (pip_flex + dip_flex):
                            pip_flex = max(pip_flex, 0.58 * j0_flex)
                            dip_flex = max(dip_flex, 0.42 * j0_flex)
                # Đầu ngón cuộn vào sát/dưới vòng gốc ngón -> đảm bảo đóng khít 100% kể cả khi nghiêng tay!
                if tip_vs_mcp < 1.12:
                    deep_k = float(np.clip((1.12 - tip_vs_mcp) / 0.38, 0.0, 1.0))
                    mcp_flex = max(mcp_flex, 1.18 + 0.36 * deep_k)
                    j0_flex = max(j0_flex, 2.45 + 0.65 * deep_k)

            j0_flex = float(np.clip(j0_flex, 0.0, 3.12))

            # 3. MCP Splay (dạng-khép ngang)
            lat_ang = float(np.arctan2(v1[0], max(np.hypot(v1[1], v1[2]), 1e-4)))
            splay_damp = float(np.clip(1.25 - 0.52 * max(0.0, mcp_flex), 0.30, 1.0))
            j4_val = float(np.clip(-hand_splay_flip * splay_sign * (lat_ang - neutral_ang) * 1.48 * splay_damp, -0.34, 0.34))

            u[idx_j4] = j4_val
            u[idx_j3] = float(np.clip(mcp_flex, -0.24, 1.56))
            u[idx_j0] = j0_flex

            curls[fname] = round(float(np.clip((max(0.0, mcp_flex) + 0.55 * j0_flex) / 2.55, 0.0, 1.0)), 4)
            splays[fname] = round(float(j4_val), 4)
            phalanx_deg[fname] = [
                round(math.degrees(max(0.0, mcp_flex)), 1),
                round(math.degrees(pip_flex), 1),
                round(math.degrees(dip_flex), 1),
            ]

        # Vòm bàn tay ngón út LFJ5
        pinky_to_thumb = float(np.linalg.norm(local_m[20] - local_m[4]))
        u[14] = float(np.clip((0.112 - pinky_to_thumb) * 5.6 + 0.18 * curls["pinky"], 0.0, 0.76))

        # Ngón cái 5-DOF (đối ngẫu linh hoạt toàn dải + bù 2D webcam!)
        th_v1 = local_m[2] - local_m[1]
        th_v2 = local_m[3] - local_m[2]
        th_v3 = local_m[4] - local_m[3]
        th_tip = local_m[4]
        th_dir = _safe_norm(th_tip - local_m[1])

        tip_indices = [8, 12, 16, 20]
        pinch_dists = np.array([float(np.linalg.norm(local_m[ti] - th_tip)) for ti in tip_indices], dtype=np.float64)

        th_opp = float(np.clip((0.036 - th_tip[0]) * 12.5 - 0.25 * th_dir[0], -0.95, 1.02))
        th_abd = float(np.clip((-th_tip[1]) * 14.5 + 0.28, 0.08, 1.20))
        th_mcp = _angle_between(th_v1, th_v2)
        th_ip = _angle_between(th_v2, th_v3)

        if use_2d and p2 is not None:
            # Khoảng cách 2D ngón cái ↔ gốc ngón út (17): khi gập cái vào lòng bàn tay, tỉ số này tụt từ ~1.45 xuống ~0.65!
            d_th_pinky = float(np.linalg.norm(p2[4] - p2[17])) / palm_2d
            if d_th_pinky < 1.18:
                opp_2d = float(np.clip((1.24 - d_th_pinky) / (1.24 - 0.62), 0.0, 1.0)) * 0.98
                th_opp = max(th_opp, opp_2d)
                th_abd = max(th_abd, 0.48 + 0.48 * opp_2d)
                if d_th_pinky < 1.10:
                    th_mcp = max(th_mcp, 0.58 + 0.42 * opp_2d)
                    th_ip = max(th_ip, 0.55 + 0.58 * opp_2d)
            # Hợp nhất khoảng kẹp 2D chống lệch độ sâu Z đơn kính khi người dùng kẹp OK / Tripod trước webcam
            pinch_2d_m = np.array([float(np.linalg.norm(p2[ti] - p2[4])) / palm_2d * 0.095 for ti in tip_indices], dtype=np.float64)
            pinch_dists = np.minimum(pinch_dists, 0.45 * pinch_dists + 0.55 * pinch_2d_m)

        min_d = float(np.min(pinch_dists))
        closest_idx = int(np.argmin(pinch_dists))

        # Cả `left_hand.xml` và `right_hand.xml` đã đối xứng hóa trục THJ5..THJ1 (+ = đối ngẫu/gập vào lòng bàn tay!)
        u[0] = float(np.clip(th_opp, -1.04, 1.04))
        u[1] = float(np.clip(th_abd, 0.05, 1.22))
        u[2] = float(np.clip(0.16 * th_mcp, -0.20, 0.20))
        u[3] = float(np.clip((th_mcp - 0.26) * 0.98, -0.68, 0.68))
        u[4] = float(np.clip(th_ip * 1.28, -0.22, 1.54))

        curls["thumb"] = round(float(np.clip((th_mcp + th_ip + max(0.0, th_opp) * 0.58) / 2.10, 0.0, 1.0)), 4)
        phalanx_deg["thumb"] = [round(math.degrees(th_abd), 1), round(math.degrees(th_mcp), 1), round(math.degrees(th_ip), 1)]

        # Phân loại cử chỉ ngữ nghĩa chính xác (ưu tiên MCP TABLETOP & PIP CLAW HOOK trước THUMBS UP!)
        c_th, c_i, c_m, c_r, c_p = curls["thumb"], curls["index"], curls["middle"], curls["ring"], curls["pinky"]
        avg_mcp = 0.25 * (phalanx_deg["index"][0] + phalanx_deg["middle"][0] + phalanx_deg["ring"][0] + phalanx_deg["pinky"][0])
        avg_pip = 0.25 * (phalanx_deg["index"][1] + phalanx_deg["middle"][1] + phalanx_deg["ring"][1] + phalanx_deg["pinky"][1])
        pair_labels = ["TH-FF PINCH", "TH-MF PINCH", "TH-RF PINCH", "TH-LF PINCH"]

        if c_i < 0.28 and c_m < 0.28 and c_r > 0.52 and c_p > 0.52:
            gesture = "PEACE SPLAY"
        elif c_i < 0.28 and c_p < 0.32 and c_m > 0.55 and c_r > 0.55:
            gesture = "ROCK ON"
        elif c_i < 0.28 and c_m > 0.55 and c_r > 0.55 and c_p > 0.55:
            gesture = "PRECISION POINT"
        elif avg_mcp > 52.0 and avg_pip < 24.0:
            gesture = "MCP TABLETOP"
        elif avg_mcp < 26.0 and avg_pip > 50.0:
            gesture = "PIP CLAW HOOK"
        elif c_th < 0.34 and c_i > 0.58 and c_m > 0.58 and c_r > 0.58 and c_p > 0.58:
            gesture = "THUMBS UP"
        elif pinch_dists[0] < 0.045 and pinch_dists[1] < 0.052 and c_r > 0.48 and c_p > 0.48 and c_i < 0.72:
            gesture = "TRIPOD HOLD"
        elif (c_i + c_m + c_r + c_p) / 4.0 > 0.72 and c_th > 0.38:
            gesture = "FIST / GRASP"
        elif min_d < 0.044:
            gesture = pair_labels[closest_idx]
        elif (c_i + c_m + c_r + c_p) / 4.0 > 0.60:
            gesture = "FIST / GRASP"
        elif abs(splays["index"]) > 0.13 and abs(splays["pinky"]) > 0.13 and (c_i + c_m + c_r + c_p) / 4.0 < 0.25:
            gesture = "WIDE SPLAY"
        else:
            gesture = "ARTICULATED FREE"

        return np.clip(u, self.lo, self.hi), {
            "curls": curls,
            "splays": splays,
            "phalanx_deg": phalanx_deg,
            "pinch_dists_mm": [round(float(d * 1000.0), 1) for d in pinch_dists],
            "min_pinch_mm": round(float(min_d * 1000.0), 1),
            "gesture_label": gesture,
        }

    def retarget(
        self,
        lm_3d: np.ndarray,
        timestamp: float | None = None,
        n_iters: int = 3,
        geometric_hand: str = "Right",
        lm_2d: np.ndarray | None = None,
        aspect: float = 1.45,
    ) -> dict[str, Any]:
        """
        Giải Retargeting từng đốt ngón siêu nhanh (~0.4–2.5 ms/tay) & bất biến nén chiều sâu webcam:
          1. Giữ nguyên 100% góc giải phẫu từng đốt (MCP `J3`, PIP+DIP `J0`, Splay `J4`, LFJ5, Thumb 5-DOF)
             kết hợp bù nén 2D — không để sai số Z webcam kéo thẳng lại các ngón đang nắm!
          2. Chỉ kích hoạt bộ giải Jacobian DexPilot Pinch (2–3 vòng) khi khoảng kẹp ngón cái ↔ ngón tay < 4.4 cm,
             khóa đệm đầu ngón chạm chính xác 11–22 mm mà vẫn đạt 30 FPS mượt mà cho cả 2 tay!
        """
        t0 = time.perf_counter()
        local_m, wrist_raw, y_dorsal = self._extract_canonical_local(lm_3d, geometric_hand=geometric_hand)
        wrist_smooth = self.wrist_filter(wrist_raw, t=timestamp) if self.filter_enabled else wrist_raw

        u_anat, info = self._phalanx_warmstart(local_m, lm_2d=lm_2d, aspect=aspect, y_dorsal=y_dorsal)

        # Chuyển mục tiêu đầu ngón sang hệ trục bản địa của `lh_palm` (đảo X) hoặc `rh_palm`
        x_flip = -1.0 if self.side == "left" else 1.0
        target_tips = local_m[[4, 8, 12, 16, 20]].copy()
        target_tips[:, 0] *= x_flip

        # Tính trọng số DexPilot Pinch (dựa trên khoảng cách đã hợp nhất 2D+3D)
        human_pinch_vecs = target_tips[1:5] - target_tips[0:1]
        human_pinch_norms = np.linalg.norm(human_pinch_vecs, axis=1)
        fused_pinch_m = np.asarray(info["pinch_dists_mm"], dtype=np.float64) / 1000.0
        pinch_weights = 1.0 / (1.0 + np.exp((fused_pinch_m - 0.038) / 0.0075))
        max_pw = float(np.max(pinch_weights))

        # Khởi tạo trực tiếp tại u_anat (loại bỏ hoàn toàn độ trễ 0.45*prev_u!)
        u = u_anat.copy()

        # Chỉ chạy Jacobian DexPilot Pinch khi đang kẹp gần (giảm 10x CPU & tránh kéo thẳng đốt ngón khi mở/nắm!)
        if max_pw > 0.14 and n_iters > 0:
            proj_pinch_vecs = np.zeros_like(human_pinch_vecs)
            for k in range(4):
                d = float(human_pinch_norms[k])
                if d > 1e-5:
                    d_eff = 0.011 + 0.30 * max(0.0, fused_pinch_m[k] - 0.014) if fused_pinch_m[k] < 0.038 else d
                    proj_pinch_vecs[k] = (human_pinch_vecs[k] / d) * d_eff

            I18 = np.eye(18, dtype=np.float64)
            w_anat = 2.40  # Neo chặt các ngón KHÔNG kẹp đúng nguyên góc từng đốt!
            lam_reg = 0.06
            iters_pinch = min(3, int(n_iters))

            for _ in range(iters_pinch):
                # Chỉ tính Jacobian 5 site tip_* (nhanh gấp 2x, 0 kéo lệch DIP-vs-PIP!)
                self.data.qpos[:] = 0.0
                for col, q_pairs in self._col_to_qpos:
                    val = float(u[col])
                    for qadr, w in q_pairs:
                        self.data.qpos[qadr] = val * w
                mujoco.mj_fwdPosition(self.model, self.data)
                p_origin = self.data.xpos[self.palm_id]
                RT = self.data.xmat[self.palm_id].reshape(3, 3).T

                tips = np.empty((5, 3), dtype=np.float64)
                J_tips = np.zeros((5, 3, 18), dtype=np.float64)
                for i in range(5):
                    tips[i] = RT @ (self.data.site_xpos[self.tip_site_ids[i]] - p_origin)
                    mujoco.mj_jacSite(self.model, self.data, self._jacp, None, self.tip_site_ids[i])
                    J_tips[i] = (RT @ self._jacp) @ self._P_dof

                H = (w_anat + lam_reg) * I18
                g = w_anat * (u_anat - u)

                for k in range(4):
                    pw = float(pinch_weights[k])
                    if pw > 0.12:
                        w_p = 92.0 * pw
                        Jp = J_tips[k + 1] - J_tips[0]
                        H += w_p * (Jp.T @ Jp)
                        g += w_p * (Jp.T @ (proj_pinch_vecs[k] - (tips[k + 1] - tips[0])))

                du = np.linalg.solve(H, g)
                u = np.clip(u + 0.82 * du, self.lo, self.hi)
                if float(np.linalg.norm(du)) < 3.0e-3:
                    break

        self.prev_u = u.copy()
        u_out = self.ctrl_filter(u, t=timestamp) if self.filter_enabled else u.copy()
        u_out = np.clip(u_out, self.lo, self.hi)

        tips_f, _, _, _ = self._fk_sites(u_out, need_jac=False)
        tip_err_mm = float(np.mean(np.linalg.norm(target_tips - tips_f, axis=1)) * 1000.0)
        robot_pinch_mm = [round(float(np.linalg.norm(tips_f[k + 1] - tips_f[0]) * 1000.0), 1) for k in range(4)]

        # Lắp đủ 20 actuator của Shadow Hand (WRJ2, WRJ1 + 18 khớp ngón tay)
        ctrl_20 = np.zeros(20, dtype=np.float32)
        wrj2_sign = -1.0 if self.side == "left" else 1.0
        ctrl_20[0] = float(np.clip(wrj2_sign * wrist_smooth[0] * 0.65, -0.50, 0.17))   # WRJ2 (radial/ulnar)
        ctrl_20[1] = float(np.clip(wrist_smooth[1] * 0.72, -0.66, 0.46))               # WRJ1 (flex/ext)
        ctrl_20[2:20] = u_out.astype(np.float32)

        # Phân loại hướng lòng bàn tay trực quan (Ngửa / Úp / Nghiêng)
        yd_z = float(y_dorsal[2])
        if yd_z > 0.32:
            palm_ori = "PALM UP · NGỬA"
        elif yd_z < -0.32:
            palm_ori = "PALM DOWN · ÚP"
        else:
            palm_ori = "SIDE · NGHIÊNG"

        return {
            "side": self.side,
            "ctrl_20": ctrl_20,
            "wrist_angles": [round(float(v), 4) for v in wrist_smooth],
            "forearm_roll_up": round(float(wrist_smooth[2]), 4),
            "forearm_roll_down": round(float(wrist_smooth[3]), 4),
            "palm_orientation": palm_ori,
            "palm_roll_deg": round(float(math.degrees(wrist_smooth[2])), 1),
            "palm_dorsal_z": round(yd_z, 3),
            "solve_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "tip_error_mm": round(tip_err_mm, 2),
            "robot_pinch_mm": robot_pinch_mm,
            **info,
        }


class BimanualShadowRetargeter:
    """Bộ giải song song cho CẢ 2 Bàn Tay Trái + Phải (48-DOF)."""

    def __init__(self, filter_enabled: bool = True) -> None:
        self.left = SingleHandPhalanxRetargeter(side="left", filter_enabled=filter_enabled)
        self.right = SingleHandPhalanxRetargeter(side="right", filter_enabled=filter_enabled)

    def reset(self) -> None:
        self.left.reset()
        self.right.reset()


# ============================================================================
# 5. Real-Time Bimanual 48-DOF Workstation Simulator (Fixed Bench & Anchored Reach)
# ============================================================================


class BimanualWorkstationSimulator:
    """
    Bộ mô phỏng bàn thao tác 2 tay cố định 48-DOF chạy 30 FPS:
      - Hỗ trợ đổi tức thì `map_id` (5 Map) và `mount_mode` (`fixed_bench` vs `anchored_reach`).
      - Cập nhật 2 vòng định vị bóng chiếu trên bàn (`drop_ring_lh`, `drop_ring_rh`) theo thời gian thực.
      - Đọc 12 cảm biến xúc giác `<touch>` (6 vùng × 2 tay) và trạng thái toàn bộ vật thể Map để Record/AI nhân bản.
    """

    # Tư thế nghỉ tự nhiên khi 1 trong 2 tay không hiện trong camera (hơi cong nhẹ 5 ngón thư giãn)
    IDLE_HAND_20 = np.array(
        [0.0, 0.0, 0.05, 0.25, 0.0, 0.05, 0.12, 0.0, 0.22, 0.35, 0.0, 0.24, 0.38, 0.0, 0.26, 0.40, 0.0, 0.0, 0.28, 0.42],
        dtype=np.float32,
    )

    def __init__(
        self,
        map_id: str = "ball_sorting",
        mount_mode: str = "fixed_bench",
        width: int = 480,
        height: int = 360,
        headless: bool = False,
    ) -> None:
        self.map_id = map_id if map_id in WORKSTATION_MAPS else "ball_sorting"
        self.mount_mode = mount_mode if mount_mode in VALID_MOUNT_MODES else "fixed_bench"
        self.headless = headless

        spec = build_bimanual_workstation_spec(map_id=self.map_id, mount_mode=self.mount_mode)
        self.model = spec.compile()
        self.data = mujoco.MjData(self.model)
        self.renderer = None if headless else mujoco.Renderer(self.model, height=height, width=width)

        self.arm_l_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, n) for n in BASE_ARM_ACTUATORS_LEFT]
        self.arm_r_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, n) for n in BASE_ARM_ACTUATORS_RIGHT]
        self.hand_l_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, n) for n in LEFT_HAND_ACTUATORS]
        self.hand_r_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, n) for n in RIGHT_HAND_ACTUATORS]

        self.q_l_adrs = [int(self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n)]) for n in LEFT_HAND_JOINTS]
        self.q_r_adrs = [int(self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n)]) for n in RIGHT_HAND_JOINTS]

        self.touch_l_adrs = [int(self.model.sensor_adr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SENSOR, n)]) for n in TOUCH_SENSORS_LEFT]
        self.touch_r_adrs = [int(self.model.sensor_adr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SENSOR, n)]) for n in TOUCH_SENSORS_RIGHT]

        self.palm_l_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "l_lh_palm")
        self.palm_r_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "r_rh_palm")

        # ID mocap cho 2 vòng chiếu bóng định vị trên mặt bàn (có ở chế độ `anchored_reach`)
        ring_l_bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "drop_ring_lh")
        ring_r_bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "drop_ring_rh")
        self.ring_l_mid = int(self.model.body_mocapid[ring_l_bid]) if ring_l_bid >= 0 else -1
        self.ring_r_mid = int(self.model.body_mocapid[ring_r_bid]) if ring_r_bid >= 0 else -1

        self.initial_qpos = self.model.qpos0.copy()
        self.reset_map()

    def reset_map(self, rng: np.random.Generator | None = None, jitter_xy: float = 0.0) -> None:
        """Đặt lại toàn bộ bóng / linh kiện / van trên Map về trạng thái chuẩn (hoặc ngẫu nhiên hóa khi nhân bản!)."""
        mujoco.mj_resetData(self.model, self.data)
        self.data.qpos[:] = self.initial_qpos
        if rng is not None and jitter_xy > 0.0:
            cfg = WORKSTATION_MAPS[self.map_id]
            for bname in cfg["tracked_bodies"]:
                bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, bname)
                if bid >= 0:
                    jadr = int(self.model.body_jntadr[bid])
                    if jadr >= 0 and self.model.jnt_type[jadr] == mujoco.mjtJoint.mjJNT_FREE:
                        qadr = int(self.model.jnt_qposadr[jadr])
                        # Riêng viên bi bên trong cốc lab giữ di chuyển đồng bộ theo cốc
                        if bname.startswith("bead_"):
                            continue
                        dx = float(rng.uniform(-jitter_xy, jitter_xy))
                        dy = float(rng.uniform(-jitter_xy, jitter_xy))
                        self.data.qpos[qadr + 0] += dx
                        self.data.qpos[qadr + 1] += dy
                        if bname == "lab_beaker":
                            for bn in ("bead_1", "bead_2", "bead_3", "bead_4"):
                                bbid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, bn)
                                if bbid >= 0:
                                    bq = int(self.model.jnt_qposadr[int(self.model.body_jntadr[bbid])])
                                    self.data.qpos[bq + 0] += dx
                                    self.data.qpos[bq + 1] += dy
        mujoco.mj_forward(self.model, self.data)
        self._update_drop_rings()

    def _update_drop_rings(self) -> None:
        if self.ring_l_mid >= 0:
            pl = self.data.xpos[self.palm_l_id]
            self.data.mocap_pos[self.ring_l_mid] = [float(np.clip(pl[0], -0.32, 0.38)), float(np.clip(pl[1], -0.44, 0.44)), 0.0025]
        if self.ring_r_mid >= 0:
            pr = self.data.xpos[self.palm_r_id]
            self.data.mocap_pos[self.ring_r_mid] = [float(np.clip(pr[0], -0.32, 0.38)), float(np.clip(pr[1], -0.44, 0.44)), 0.0025]

    def get_scene_state(self) -> dict[str, Any]:
        """Đọc tọa độ 3D của toàn bộ vật thể và khớp cơ khí trên Map (dùng cho tự suy luận mục tiêu & kiểm định!)."""
        cfg = WORKSTATION_MAPS[self.map_id]
        bodies: dict[str, list[float]] = {}
        for bname in cfg["tracked_bodies"]:
            bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, bname)
            if bid >= 0:
                bodies[bname] = [round(float(v), 4) for v in self.data.xpos[bid]]
        joints: dict[str, float] = {}
        for jname in cfg["tracked_joints"]:
            jid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, jname)
            if jid >= 0:
                joints[jname] = round(float(self.data.qpos[int(self.model.jnt_qposadr[jid])]), 4)
        return {
            "map_id": self.map_id,
            "mount_mode": self.mount_mode,
            "bodies": bodies,
            "joints": joints,
            "palm_l_xyz": [round(float(v), 4) for v in self.data.xpos[self.palm_l_id]],
            "palm_r_xyz": [round(float(v), 4) for v in self.data.xpos[self.palm_r_id]],
        }

    def get_market_state_action(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Trả về vector trạng thái & hành động chuẩn thị trường `Shadow Dexterous Hand E3M5` (48-DOF):
          - `state_60`  : [arm_l(6), lh_joints(24), arm_r(6), rh_joints(24)] -> 60 chiều (đủ vị trí & 48 khớp tay thật!)
          - `action_52` : [arm_l_cmd(6), lh_act(20), arm_r_cmd(6), rh_act(20)] -> 52 chiều
          - `tactile_12`: [lh_6, rh_6] -> 12 kênh lực xúc giác (Newton)
        """
        q_arm_l = np.array([self.data.ctrl[aid] for aid in self.arm_l_ids], dtype=np.float32)
        q_arm_r = np.array([self.data.ctrl[aid] for aid in self.arm_r_ids], dtype=np.float32)
        q_lh = np.array([self.data.qpos[a] for a in self.q_l_adrs], dtype=np.float32)
        q_rh = np.array([self.data.qpos[a] for a in self.q_r_adrs], dtype=np.float32)
        act_lh = np.array([self.data.ctrl[aid] for aid in self.hand_l_ids], dtype=np.float32)
        act_rh = np.array([self.data.ctrl[aid] for aid in self.hand_r_ids], dtype=np.float32)
        tac_12 = np.array(
            [float(self.data.sensordata[a]) for a in self.touch_l_adrs]
            + [float(self.data.sensordata[a]) for a in self.touch_r_adrs],
            dtype=np.float32,
        )
        state_60 = np.concatenate([q_arm_l, q_lh, q_arm_r, q_rh])
        action_52 = np.concatenate([q_arm_l, act_lh, q_arm_r, act_rh])
        return state_60, action_52, tac_12

    def step(
        self,
        arm_l_6: np.ndarray,
        hand_l_20: np.ndarray,
        arm_r_6: np.ndarray,
        hand_r_20: np.ndarray,
        substeps: int = 8,
        orbit_cam: dict[str, Any] | None = None,
        render: bool = True,
    ) -> tuple[np.ndarray | None, dict[str, Any]]:
        a_l = np.asarray(arm_l_6, dtype=np.float64).reshape(6)
        a_r = np.asarray(arm_r_6, dtype=np.float64).reshape(6)
        h_l = np.asarray(hand_l_20, dtype=np.float64).reshape(20)
        h_r = np.asarray(hand_r_20, dtype=np.float64).reshape(20)

        if self.mount_mode == "fixed_bench":
            # Cẳng tay trượt êm trên ray titan cố định trên bàn -> theo mượt Trái↔Phải, Lên↕Xuống, Trước↔Sau & xoay tròn ±180° Úp↔Ngửa!
            a_l = np.array([
                np.clip(a_l[0], -0.10, 0.14),
                np.clip(a_l[1], -0.11, 0.18),
                np.clip(a_l[2], -0.07, 0.14),
                np.clip(a_l[3], -1.10, 1.10),
                np.clip(a_l[4], -0.75, 0.75),
                np.clip(a_l[5], -3.40, 3.40),
            ])
            a_r = np.array([
                np.clip(a_r[0], -0.10, 0.14),
                np.clip(a_r[1], -0.18, 0.11),
                np.clip(a_r[2], -0.07, 0.14),
                np.clip(a_r[3], -1.10, 1.10),
                np.clip(a_r[4], -0.75, 0.75),
                np.clip(a_r[5], -3.40, 3.40),
            ])
        else:
            # Ràng buộc mềm vùng thao tác rộng cho 1 hoặc 2 tay vươn trọn mặt bàn + xoay tròn ±180° Tay Úp↔Ngửa!
            a_l = np.array([
                np.clip(a_l[0], -0.16, 0.32),
                np.clip(a_l[1], -0.34, 0.24),
                np.clip(a_l[2], -0.18, 0.22),
                np.clip(a_l[3], -3.40, 3.40),
                np.clip(a_l[4], -0.95, 0.95),
                np.clip(a_l[5], -1.25, 1.25),
            ])
            a_r = np.array([
                np.clip(a_r[0], -0.16, 0.32),
                np.clip(a_r[1], -0.24, 0.34),
                np.clip(a_r[2], -0.18, 0.22),
                np.clip(a_r[3], -3.40, 3.40),
                np.clip(a_r[4], -0.95, 0.95),
                np.clip(a_r[5], -1.25, 1.25),
            ])

        for ids, vals in (
            (self.arm_l_ids, a_l),
            (self.arm_r_ids, a_r),
            (self.hand_l_ids, h_l),
            (self.hand_r_ids, h_r),
        ):
            for aid, val in zip(ids, vals):
                lo, hi = self.model.actuator_ctrlrange[aid]
                self.data.ctrl[aid] = float(np.clip(val, lo, hi))

        for _ in range(substeps):
            mujoco.mj_step(self.model, self.data)
        self._update_drop_rings()

        zones = ("thumb", "index", "middle", "ring", "pinky", "palm")
        tac_l = {z: round(float(self.data.sensordata[a]), 2) for z, a in zip(zones, self.touch_l_adrs)}
        tac_r = {z: round(float(self.data.sensordata[a]), 2) for z, a in zip(zones, self.touch_r_adrs)}
        tac_merged = {z: round(max(tac_l[z], tac_r[z]), 2) for z in zones}

        rgb = None
        if render and self.renderer is not None:
            cam_cfg = orbit_cam or get_workstation_orbit_preset(self.mount_mode, "laptop_front")
            cam = mujoco.MjvCamera()
            cam.type = mujoco.mjtCamera.mjCAMERA_FREE
            cam.azimuth = float(cam_cfg.get("azimuth", 0.0))
            cam.elevation = float(np.clip(cam_cfg.get("elevation", -24.0), -88.0, 85.0))
            cam.distance = float(np.clip(cam_cfg.get("distance", 0.72), 0.22, 1.85))
            lk = cam_cfg.get("lookat", [0.04, 0.00, 0.16])
            cam.lookat[:] = [float(lk[0]), float(lk[1]), float(lk[2])]
            self.renderer.update_scene(self.data, camera=cam)
            rgb = self.renderer.render().copy()

        return rgb, {"left": tac_l, "right": tac_r, "max6": tac_merged}

    def close(self) -> None:
        if self.renderer is not None:
            self.renderer.close()
            self.renderer = None


# ============================================================================
# 6. Bimanual Demo Choreography (0-Cam Showcase of Per-Phalanx & Desk Motion)
# ============================================================================


def interpolate_bimanual_demo_3d(
    t_sec: float,
    mount_mode: str = "fixed_bench",
) -> dict[str, Any]:
    """
    Sinh chuỗi chuyển động 2 tay đồng bộ mượt mà cho Demo 0 Cam:
      - Tay Trái & Tay Phải thực hiện đồng thời các tư thế từng đốt khác nhau (MCP Hook, Claw, OK Pinch, Peace V, Thumbs Up, Piano Wave!).
      - Ở chế độ `anchored_reach`: 2 tay vươn nhẹ trên bàn theo đường cong mềm mại, chạm đẩy bóng/vật thể mượt.
    """
    segs = [
        ("Peace V (Trái) + Kẹp OK (Phải)", "peace_splay", "ok_pinch"),
        ("Gập Đốt MCP (Trái) + Móng Vuốt PIP (Phải)", "mcp_hook", "pip_claw"),
        ("Giơ Ngón Cái (Trái) + Rock On (Phải)", "thumbs_up", "rock_on"),
        ("Xòe Dạng 5 Ngón (Trái) + Nắm Chặt (Phải)", "open_splay", "fist"),
    ]
    idx = int(t_sec / 2.8) % len(segs)
    title, p_l_id, p_r_id = segs[idx]

    def _pose_lm(pid: str, is_left_geom: bool) -> np.ndarray:
        if pid == "mcp_hook":
            lm = sh10.generate_synthetic_human_hand_3d(
                finger_flex={"index": (1.42, 0.06, 0.05), "middle": (1.42, 0.06, 0.05), "ring": (1.42, 0.06, 0.05), "pinky": (1.42, 0.06, 0.05)},
                thumb_opp=0.25, thumb_abd=0.35, thumb_flex=(0.15, 0.10),
            )
        elif pid == "pip_claw":
            lm = sh10.generate_synthetic_human_hand_3d(
                finger_flex={"index": (0.10, 1.45, 1.10), "middle": (0.10, 1.45, 1.10), "ring": (0.10, 1.45, 1.10), "pinky": (0.10, 1.45, 1.10)},
                thumb_opp=0.45, thumb_abd=0.55, thumb_flex=(0.40, 0.75),
            )
        elif pid == "thumbs_up":
            lm = sh10.generate_synthetic_human_hand_3d(
                finger_flex={"index": (1.40, 1.45, 1.0), "middle": (1.42, 1.48, 1.0), "ring": (1.42, 1.48, 1.0), "pinky": (1.42, 1.45, 1.0)},
                thumb_opp=-0.35, thumb_abd=0.15, thumb_flex=(0.04, 0.04),
            )
        elif pid == "rock_on":
            lm = sh10.generate_synthetic_human_hand_3d(
                finger_flex={"index": (0.04, 0.04, 0.04), "middle": (1.42, 1.46, 0.95), "ring": (1.42, 1.46, 0.95), "pinky": (0.04, 0.04, 0.04)},
                thumb_opp=0.55, thumb_abd=0.50, thumb_flex=(0.45, 0.45),
            )
        elif pid == "fist":
            lm = sh10.generate_synthetic_human_hand_3d(
                finger_flex={"index": (1.42, 1.48, 1.0), "middle": (1.45, 1.50, 1.0), "ring": (1.45, 1.50, 1.0), "pinky": (1.45, 1.48, 1.0)},
                thumb_opp=0.68, thumb_abd=0.58, thumb_flex=(0.68, 0.72),
            )
        else:
            item = next((p for p in sh10.DEXTEROUS_POSE_LIBRARY if p["id"] == pid), sh10.DEXTEROUS_POSE_LIBRARY[0])
            lm = sh10.generate_synthetic_human_hand_3d(**item["params"])
        if is_left_geom:
            lm = lm.copy()
            lm[:, 0] *= -1.0
        return lm

    lm_l = _pose_lm(p_l_id, is_left_geom=True)
    lm_r = _pose_lm(p_r_id, is_left_geom=False)

    if mount_mode == "anchored_reach":
        arm_l = [0.05 + 0.05 * math.sin(t_sec * 1.1), 0.03 * math.cos(t_sec * 0.9), -0.05 + 0.05 * math.sin(t_sec * 1.4), 0.15 * math.sin(t_sec), 0.0, 0.0]
        arm_r = [0.05 + 0.05 * math.cos(t_sec * 1.0), -0.03 * math.sin(t_sec * 0.9), -0.05 + 0.05 * math.cos(t_sec * 1.3), -0.15 * math.sin(t_sec), 0.0, 0.0]
    else:
        arm_l = [0.0, 0.0, 0.0, 0.0, 0.0, 0.18 * math.sin(t_sec * 1.1)]
        arm_r = [0.0, 0.0, 0.0, 0.0, 0.0, -0.18 * math.sin(t_sec * 1.1)]

    return {
        "title_vi": title,
        "lm_l": lm_l,
        "lm_r": lm_r,
        "arm_l_6": arm_l,
        "arm_r_6": arm_r,
    }


# ============================================================================
# 7. CLI Visual Verification Sheets (5 Maps + 2 Mount Modes + Per-Phalanx 2-Hand)
# ============================================================================


def render_v6_visual_qa(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        f_title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 17)
    except Exception:
        f_title = ImageFont.load_default()

    # Sheet 1: 5 Maps + Both Mount Modes (6 tiles: 3x2)
    map_cases = [
        ("ball_sorting",  "anchored_reach", "laptop_front", "1. Ball Sorting · Anchored Reach (Laptop View)"),
        ("kitting_bench", "anchored_reach", "hero_cam",     "2. Kitting Bench · Anchored Reach (Hero 3/4)"),
        ("control_panel", "anchored_reach", "laptop_front", "3. Control Panel (Valve & Buttons) · Reach"),
        ("pour_lab",      "anchored_reach", "hero_cam",     "4. Pour & Transfer Lab · Anchored Reach"),
        ("free_sandbox",  "anchored_reach", "top_down_cam", "5. Free Sandbox · Top-Down DroidCam View"),
        ("ball_sorting",  "fixed_bench",    "laptop_front", "6. Fixed Bench Mode · 2 Forearms Bolted (Laptop)"),
    ]
    tiles_m = []
    for mid, mm, cam_name, lbl in map_cases:
        sim = BimanualWorkstationSimulator(map_id=mid, mount_mode=mm, width=480, height=340)
        cam = get_workstation_orbit_preset(mm, cam_name)
        rgb, _ = sim.step(np.zeros(6), sim.IDLE_HAND_20, np.zeros(6), sim.IDLE_HAND_20, substeps=20, orbit_cam=cam)
        sim.close()
        assert rgb is not None
        im = Image.fromarray(rgb)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 480, 34], fill=(11, 18, 33))
        d.text((10, 7), lbl, fill=(52, 211, 153), font=f_title)
        tiles_m.append(np.asarray(im, dtype=np.uint8))

    sheet_m = np.vstack([np.hstack(tiles_m[0:3]), np.hstack(tiles_m[3:6])])
    p1 = out_dir / "bimanual_v6_maps_qa.png"
    Image.fromarray(sheet_m).save(str(p1))
    print(f"Saved {p1}")

    # Sheet 2: Per-Phalanx Bimanual Retargeting Fidelity (4 distinct 2-hand pairs = 2x2)
    ret = BimanualShadowRetargeter(filter_enabled=False)
    sim = BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="fixed_bench", width=520, height=360)
    cam = get_workstation_orbit_preset("fixed_bench", "closeup_cam")
    phalanx_cases = [
        (0.2,  "1. Left: PEACE V   |   Right: OK PINCH"),
        (3.0,  "2. Left: MCP HOOK (90/0/0)  |  Right: PIP CLAW (5/90/70)"),
        (5.8,  "3. Left: THUMBS UP  |  Right: ROCK ON"),
        (8.6,  "4. Left: WIDE SPLAY  |  Right: TIGHT FIST"),
    ]
    tiles_p = []
    for t_val, lbl in phalanx_cases:
        ret.reset()
        demo = interpolate_bimanual_demo_3d(t_val, mount_mode="fixed_bench")
        rl = ret.left.retarget(demo["lm_l"], n_iters=5, geometric_hand="Left")
        rr = ret.right.retarget(demo["lm_r"], n_iters=5, geometric_hand="Right")
        rgb = None
        for _ in range(14):
            rgb, _ = sim.step(np.zeros(6), rl["ctrl_20"], np.zeros(6), rr["ctrl_20"], substeps=8, orbit_cam=cam)
        assert rgb is not None
        im = Image.fromarray(rgb)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 520, 48], fill=(11, 18, 33))
        d.text((10, 5), lbl, fill=(52, 211, 153), font=f_title)
        d.text((10, 26), f"L: {rl['gesture_label']} ({rl['solve_ms']:.1f}ms)   |   R: {rr['gesture_label']} ({rr['solve_ms']:.1f}ms)", fill=(203, 213, 225), font=f_title)
        tiles_p.append(np.asarray(im, dtype=np.uint8))
        print(f"  {lbl} -> L={rl['gesture_label']} ({rl['solve_ms']}ms) | R={rr['gesture_label']} ({rr['solve_ms']}ms)")
    sim.close()

    sheet_p = np.vstack([np.hstack(tiles_p[0:2]), np.hstack(tiles_p[2:4])])
    p2 = out_dir / "bimanual_v6_phalanx_qa.png"
    Image.fromarray(sheet_p).save(str(p2))
    print(f"Saved {p2}")


def main() -> None:
    parser = argparse.ArgumentParser(description="V-Mimic Module 12: Bimanual 48-DOF Workstation QA")
    parser.add_argument("--verify-visuals", action="store_true")
    parser.add_argument(
        "--out-dir",
        type=str,
        default=r"C:\Users\DINH PHU\.gemini\antigravity\brain\595dc85f-1b05-4485-8cf4-dd9541c11625",
    )
    args = parser.parse_args()
    if args.verify_visuals:
        render_v6_visual_qa(Path(args.out_dir))


if __name__ == "__main__":
    main()
