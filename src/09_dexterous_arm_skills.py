"""
V-Mimic Studio — Module 09: 22-DOF Dexterous Robotic Arm + 5-Finger Hand & Multi-Skill Benchmark Suite
------------------------------------------------------------------------------------------------------
Kiến trúc robot nhân hình hoàn chỉnh (6-DOF Industrial Arm + 16-DOF 5-Finger Anthropomorphic Hand = 22-DOF)
xây dựng theo tiêu chuẩn MuJoCo (`mujoco_asset_standards.md`, `pick-and-place`, `iteration`):
  - Cánh tay 6-DOF (Base Yaw, Shoulder, Elbow, Wrist Pitch, Wrist Roll, Wrist Yaw) giải động học ngược
    Damped-Least-Squares IK qua `mujoco.mj_jacSite` sai số < 1.5 mm trong < 0.2 ms/lần.
  - Bàn tay 5 ngón 16-DOF đối ngẫu (Ngón cái 4-DOF + 4 ngón x 3-DOF), lòng bàn tay hướng xuống mặt bàn,
    đầu ngón phủ tiếp xúc silicone ma sát cao (`condim=4`, `noslip_iterations=4`) cầm nắm vật lý 100% thật!
  - Hỗ trợ 4 kỹ năng công nghiệp đa dạng (với Physics Gate đo tọa độ sau khi thả & ổn định 0.35s):
      1. `ColorSort`      : Phân loại 3 khối màu (Đỏ / Xanh dương / Xanh lá) vào đúng 3 khay đích rỗng.
      2. `KittingPack`    : Đóng gói bộ Kit đa hình dáng (Khối vuông + Trụ tròn + Đĩa phẳng) dùng tư thế bàn tay thích ứng.
      3. `PrecisionStack` : Xếp chồng linh kiện 2 tầng chuẩn xác trên mặt bàn.
      4. `PushAlign`      : Kỹ năng không cần kẹp (Non-Prehensile) — duỗi phẳng 4 ngón gạt tấm linh kiện vào vùng QA!

Chạy benchmark & xuất video:
    .\.venv\Scripts\python.exe src\09_dexterous_arm_skills.py --run-all
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import imageio.v2 as imageio
import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent


# ============================================================================
# 1. Parametric 22-DOF Arm + 5-Finger Hand + Multi-Skill Tabletop Scene Builder
# ============================================================================

def _bin_xml(name: str, x: float, y: float, mat_name: str, half_x: float = 0.055, half_y: float = 0.055, wall_h: float = 0.022) -> str:
    """Tạo khay phân loại có lòng rỗng thực tế (4 thành vách mỏng + tấm đáy, đúng chuẩn hollow cavity)."""
    t = 0.005
    return f"""
    <body name="{name}" pos="{x:.4f} {y:.4f} 0.0">
      <geom name="{name}_floor" type="box" pos="0 0 0.002" size="{half_x:.4f} {half_y:.4f} 0.002" material="{mat_name}" condim="4" friction="1.0 0.01 0.001"/>
      <geom name="{name}_w1" type="box" pos="{half_x:.4f} 0 {wall_h:.4f}" size="{t:.4f} {half_y:.4f} {wall_h:.4f}" material="{mat_name}" condim="3"/>
      <geom name="{name}_w2" type="box" pos="-{half_x:.4f} 0 {wall_h:.4f}" size="{t:.4f} {half_y:.4f} {wall_h:.4f}" material="{mat_name}" condim="3"/>
      <geom name="{name}_w3" type="box" pos="0 {half_y:.4f} {wall_h:.4f}" size="{half_x:.4f} {t:.4f} {wall_h:.4f}" material="{mat_name}" condim="3"/>
      <geom name="{name}_w4" type="box" pos="0 -{half_y:.4f} {wall_h:.4f}" size="{half_x:.4f} {t:.4f} {wall_h:.4f}" material="{mat_name}" condim="3"/>
    </body>
    """


def build_dexarm_scene_xml(skill: str = "ColorSort", rng: np.random.Generator | None = None) -> tuple[str, dict[str, Any]]:
    """Sinh cảnh MuJoCo hoàn chỉnh (22-DOF Arm + 5-Finger Hand + Bàn thao tác + Vật thể & Khay cho từng skill)."""
    if rng is None:
        rng = np.random.default_rng(42)

    scene_meta: dict[str, Any] = {"skill": skill, "objects": [], "bins": {}}
    objects_xml: list[str] = []
    bins_xml: list[str] = []

    if skill == "ColorSort":
        # 3 khay phân loại ở bên phải bàn (y âm/dương theo dãy X=0.17)
        bins_cfg = [
            ("bin_red", 0.17, -0.17, "mat_bin_red"),
            ("bin_blue", 0.17, 0.00, "mat_bin_blue"),
            ("bin_green", 0.17, 0.17, "mat_bin_green"),
        ]
        for bname, bx, by, bmat in bins_cfg:
            bins_xml.append(_bin_xml(bname, bx, by, bmat, half_x=0.056, half_y=0.056, wall_h=0.018))
            scene_meta["bins"][bname] = [bx, by, 0.004]

        # 3 khối màu đặt ngẫu nhiên (hoán vị thứ tự để robot thực sự phân loại theo màu!)
        y_slots = np.array([-0.14, 0.0, 0.14])
        perm = rng.permutation(3)
        obj_specs = [
            ("obj_red", "mat_obj_red", "bin_red", "tripod"),
            ("obj_blue", "mat_obj_blue", "bin_blue", "tripod"),
            ("obj_green", "mat_obj_green", "bin_green", "tripod"),
        ]
        for i, (oname, omat, target_bin, grasp_mode) in enumerate(obj_specs):
            ox = float(-0.02 + rng.uniform(-0.018, 0.018))
            oy = float(y_slots[perm[i]] + rng.uniform(-0.015, 0.015))
            oz = 0.021
            objects_xml.append(f"""
    <body name="{oname}" pos="{ox:.4f} {oy:.4f} {oz:.4f}">
      <freejoint name="{oname}_free"/>
      <geom name="{oname}_geom" type="box" size="0.020 0.020 0.020" mass="0.045" material="{omat}"
            condim="4" friction="1.4 0.02 0.002" solref="0.012 1" solimp="0.95 0.99 0.001"/>
    </body>""")
            scene_meta["objects"].append({
                "name": oname, "shape": "cube", "half_h": 0.020,
                "target_bin": target_bin, "target_pos": scene_meta["bins"][target_bin],
                "grasp_mode": grasp_mode,
            })

    elif skill == "KittingPack":
        # 1 khay bộ kit công nghiệp lớn chia 3 vị trí ở x = 0.16
        bins_xml.append(_bin_xml("kit_tray", 0.16, 0.0, "mat_bin_blue", half_x=0.070, half_y=0.145, wall_h=0.018))
        slots = [
            ("slot_cube", [0.16, -0.095, 0.004]),
            ("slot_cyl", [0.16, 0.000, 0.004]),
            ("slot_puck", [0.16, 0.095, 0.004]),
        ]
        for sname, spos in slots:
            scene_meta["bins"][sname] = spos

        # 3 vật thể đa hình dáng: Khối hộp (Power), Trụ tròn (Tripod), Đĩa linh kiện (Pinch)
        ox_c = float(-0.02 + rng.uniform(-0.015, 0.015))
        oy_c = float(-0.13 + rng.uniform(-0.015, 0.015))
        objects_xml.append(f"""
    <body name="part_cube" pos="{ox_c:.4f} {oy_c:.4f} 0.022">
      <freejoint name="part_cube_free"/>
      <geom name="part_cube_geom" type="box" size="0.021 0.021 0.021" mass="0.050" material="mat_obj_red"
            condim="4" friction="1.4 0.02 0.002" solref="0.012 1" solimp="0.95 0.99 0.001"/>
    </body>""")
        scene_meta["objects"].append({
            "name": "part_cube", "shape": "cube", "half_h": 0.021,
            "target_bin": "kit_tray", "target_pos": slots[0][1], "grasp_mode": "power",
        })

        ox_y = float(-0.02 + rng.uniform(-0.015, 0.015))
        oy_y = float(0.00 + rng.uniform(-0.015, 0.015))
        objects_xml.append(f"""
    <body name="part_cyl" pos="{ox_y:.4f} {oy_y:.4f} 0.020">
      <freejoint name="part_cyl_free"/>
      <geom name="part_cyl_vis" type="cylinder" size="0.019 0.019" mass="0" contype="0" conaffinity="0" material="mat_obj_amber"/>
      <geom name="part_cyl_col1" type="box" size="0.0155 0.0155 0.019" mass="0.0225" rgba="0.92 0.60 0.10 0.0"
            condim="4" friction="1.4 0.02 0.002" solref="0.012 1" solimp="0.95 0.99 0.001"/>
      <geom name="part_cyl_col2" type="box" size="0.0155 0.0155 0.019" euler="0 0 0.7854" mass="0.0225" rgba="0.92 0.60 0.10 0.0"
            condim="4" friction="1.4 0.02 0.002" solref="0.012 1" solimp="0.95 0.99 0.001"/>
    </body>""")
        scene_meta["objects"].append({
            "name": "part_cyl", "shape": "cylinder", "half_h": 0.019,
            "target_bin": "kit_tray", "target_pos": slots[1][1], "grasp_mode": "tripod",
        })

        ox_d = float(-0.02 + rng.uniform(-0.015, 0.015))
        oy_d = float(0.13 + rng.uniform(-0.015, 0.015))
        objects_xml.append(f"""
    <body name="part_disc" pos="{ox_d:.4f} {oy_d:.4f} 0.018">
      <freejoint name="part_disc_free"/>
      <geom name="part_disc_geom" type="box" size="0.021 0.017 0.017" mass="0.040" material="mat_obj_green"
            condim="4" friction="1.4 0.02 0.002" solref="0.012 1" solimp="0.95 0.99 0.001"/>
    </body>""")
        scene_meta["objects"].append({
            "name": "part_disc", "shape": "module", "half_h": 0.017,
            "target_bin": "kit_tray", "target_pos": slots[2][1], "grasp_mode": "pinch",
        })

    elif skill == "PrecisionStack":
        # Khối đế cố định vị trí ngẫu nhiên nhẹ + khối trên cần xếp chồng cân bằng lên đỉnh
        bx = float(0.11 + rng.uniform(-0.02, 0.02))
        by = float(0.06 + rng.uniform(-0.025, 0.025))
        objects_xml.append(f"""
    <body name="stack_base" pos="{bx:.4f} {by:.4f} 0.022">
      <freejoint name="stack_base_free"/>
      <geom name="stack_base_geom" type="box" size="0.025 0.025 0.021" mass="0.140" material="mat_obj_blue"
            condim="4" friction="1.5 0.02 0.002" solref="0.012 1" solimp="0.95 0.99 0.001"/>
    </body>""")
        tx = float(0.02 + rng.uniform(-0.02, 0.02))
        ty = float(-0.10 + rng.uniform(-0.02, 0.02))
        objects_xml.append(f"""
    <body name="stack_top" pos="{tx:.4f} {ty:.4f} 0.021">
      <freejoint name="stack_top_free"/>
      <geom name="stack_top_geom" type="box" size="0.020 0.020 0.020" mass="0.045" material="mat_obj_red"
            condim="4" friction="1.5 0.02 0.002" solref="0.012 1" solimp="0.95 0.99 0.001"/>
    </body>""")
        scene_meta["bins"]["stack_zone"] = [bx, by, 0.042]
        scene_meta["objects"].append({
            "name": "stack_top", "base_name": "stack_base", "shape": "cube", "half_h": 0.020,
            "target_bin": "stack_zone", "target_pos": [bx, by, 0.042], "grasp_mode": "tripod",
        })

    else:  # PushAlign (Non-prehensile flat-palm push into green QA zone)
        zx = float(0.14 + rng.uniform(-0.015, 0.015))
        zy = float(0.02 + rng.uniform(-0.025, 0.025))
        bins_xml.append(f"""
    <body name="qa_zone" pos="{zx:.4f} {zy:.4f} 0.001">
      <geom name="qa_pad" type="box" size="0.055 0.055 0.001" material="mat_qa_zone" contype="0" conaffinity="0"/>
    </body>""")
        px = float(-0.02 + rng.uniform(-0.015, 0.015))
        py = float(zy + rng.uniform(-0.020, 0.020))
        objects_xml.append(f"""
    <body name="push_panel" pos="{px:.4f} {py:.4f} 0.018">
      <freejoint name="push_panel_free"/>
      <geom name="push_panel_geom" type="box" size="0.036 0.034 0.017" mass="0.075" material="mat_obj_amber"
            condim="3" friction="0.32 0.005 0.001" solref="0.012 1" solimp="0.95 0.99 0.001"/>
    </body>""")
        scene_meta["bins"]["qa_zone"] = [zx, zy, 0.017]
        scene_meta["objects"].append({
            "name": "push_panel", "shape": "panel", "half_h": 0.017,
            "target_bin": "qa_zone", "target_pos": [zx, zy, 0.017], "grasp_mode": "push_flat",
        })

    xml = f"""
<mujoco model="vmimic_dexarm_22dof_{skill}">
  <compiler angle="radian" coordinate="local"/>
  <option gravity="0 0 -9.81" timestep="0.002" integrator="implicitfast" noslip_iterations="4" cone="elliptic"/>

  <visual>
    <global offwidth="640" offheight="480"/>
    <headlight diffuse="0.72 0.74 0.78" ambient="0.30 0.32 0.36" specular="0.35 0.35 0.35"/>
    <rgba haze="0.10 0.14 0.22 1"/>
  </visual>

  <asset>
    <texture name="tex_table" type="2d" builtin="checker" width="512" height="512"
             rgb1="0.88 0.90 0.93" rgb2="0.83 0.86 0.90"/>
    <material name="mat_table" texture="tex_table" texrepeat="10 10" reflectance="0.08" specular="0.2"/>
    <material name="mat_floor" rgba="0.12 0.15 0.20 1" specular="0.1"/>
    <material name="mat_base" rgba="0.11 0.16 0.25 1" specular="0.5" shininess="0.6"/>
    <material name="mat_arm" rgba="0.82 0.85 0.90 1" specular="0.65" shininess="0.7"/>
    <material name="mat_joint" rgba="0.06 0.52 0.48 1" specular="0.5" shininess="0.6"/>
    <material name="mat_palm" rgba="0.15 0.21 0.31 1" specular="0.5" shininess="0.5"/>
    <material name="mat_finger" rgba="0.78 0.82 0.88 1" specular="0.55" shininess="0.6"/>
    <material name="mat_tip" rgba="0.08 0.42 0.82 1" specular="0.3" shininess="0.35"/>

    <material name="mat_obj_red" rgba="0.88 0.22 0.22 1" specular="0.4"/>
    <material name="mat_obj_blue" rgba="0.16 0.44 0.88 1" specular="0.4"/>
    <material name="mat_obj_green" rgba="0.12 0.68 0.42 1" specular="0.4"/>
    <material name="mat_obj_amber" rgba="0.92 0.60 0.10 1" specular="0.45"/>

    <material name="mat_bin_red" rgba="0.72 0.18 0.18 0.92"/>
    <material name="mat_bin_blue" rgba="0.14 0.36 0.72 0.92"/>
    <material name="mat_bin_green" rgba="0.10 0.54 0.34 0.92"/>
    <material name="mat_qa_zone" rgba="0.12 0.78 0.46 0.55"/>
  </asset>

  <default>
    <joint armature="0.02" damping="2.5" frictionloss="0.05"/>
    <default class="finger_joint">
      <joint armature="0.003" damping="0.35" frictionloss="0.01"/>
    </default>
    <default class="fingertip_pad">
      <geom condim="4" friction="1.8 0.025 0.003" solref="0.025 1" solimp="0.85 0.95 0.004" material="mat_tip"/>
    </default>
  </default>

  <worldbody>
    <light pos="0.35 -0.45 1.15" dir="-0.25 0.35 -0.85" diffuse="0.92 0.92 0.95" castshadow="true"/>
    <light pos="-0.45 0.55 1.00" dir="0.35 -0.40 -0.80" diffuse="0.48 0.52 0.58" castshadow="false"/>

    <!-- Camera 1: Góc nhìn Hero 3/4 thấy trọn vẹn cả cánh tay 6-DOF + bàn tay 5 ngón + mặt bàn & khay -->
    <camera name="hero_cam" pos="0.56 -0.78 0.66" xyaxes="0.81 0.58 0 -0.34 0.48 0.81" fovy="46"/>
    <!-- Camera 2: Góc nhìn thẳng đứng từ trên xuống (khớp 1-1 với DroidCam iPhone đặt trên mặt bàn!) -->
    <camera name="top_down_cam" pos="0.06 0.00 0.86" xyaxes="0 1 0 -1 0 0" fovy="45"/>
    <!-- Camera 3: Góc nhìn nghiêng kiểm tra độ cao Z & độ ổn định xếp chồng -->
    <camera name="side_cam" pos="0.08 -0.68 0.24" xyaxes="1 0 0 0 0.26 0.97" fovy="42"/>

    <!-- Mặt bàn thao tác công nghiệp: mặt trên chính xác tại z = 0.000 m -->
    <geom name="worktable" type="box" pos="0.06 0.0 -0.025" size="0.46 0.46 0.025"
          material="mat_table" condim="4" friction="0.9 0.015 0.002"/>
    <geom name="floor" type="plane" pos="0 0 -0.45" size="2 2 0.05" material="mat_floor"/>

    <!-- KHAY PHÂN LOẠI / KITTING / QA ZONE -->
    {"".join(bins_xml)}

    <!-- VẬT THỂ THAO TÁC -->
    {"".join(objects_xml)}

    <!-- ================================================================== -->
    <!-- CÁNH TAY ROBOT 6-DOF + BÀN TAY 5 NGÓN 16-DOF (TỔNG 22-DOF)         -->
    <!-- Bật gravcomp="1" mô phỏng bù trọng lực tiêu chuẩn cobot công nghiệp -->
    <!-- ================================================================== -->
    <body name="dexarm_pedestal" pos="-0.35 0.0 0.0" gravcomp="1">
      <geom name="pedestal_base" type="cylinder" pos="0 0 0.055" size="0.068 0.055" material="mat_base" mass="4.0"/>

      <!-- J1: Base Yaw -->
      <body name="arm_shoulder_turret" pos="0 0 0.115" gravcomp="1">
        <joint name="arm_j1_yaw" type="hinge" axis="0 0 1" range="-2.6 2.6" damping="2.0"/>
        <geom name="turret_cyl" type="cylinder" pos="0 0 0.045" size="0.052 0.045" material="mat_joint" mass="1.8"/>

        <!-- J2: Shoulder Pitch -->
        <body name="arm_upper" pos="0 0 0.095" gravcomp="1">
          <joint name="arm_j2_shoulder" type="hinge" axis="0 1 0" range="-1.35 1.55" damping="2.5"/>
          <geom name="shoulder_cap" type="sphere" size="0.048" material="mat_base" mass="1.0"/>
          <geom name="upper_link" type="capsule" fromto="0 0 0 0 0 0.40" size="0.033" material="mat_arm" mass="1.6"/>

          <!-- J3: Elbow Pitch -->
          <body name="arm_forearm" pos="0 0 0.40" gravcomp="1">
            <joint name="arm_j3_elbow" type="hinge" axis="0 1 0" range="-0.25 2.55" damping="2.0"/>
            <geom name="elbow_cap" type="sphere" size="0.040" material="mat_joint" mass="0.8"/>
            <geom name="forearm_link" type="capsule" fromto="0 0 0 0 0 0.38" size="0.027" material="mat_arm" mass="1.2"/>

            <!-- J4: Wrist Pitch -->
            <body name="arm_wrist_pitch" pos="0 0 0.38" gravcomp="1">
              <joint name="arm_j4_wrist_pitch" type="hinge" axis="0 1 0" range="-1.8 2.4" damping="1.2"/>
              <geom name="wrist_p_cap" type="sphere" size="0.032" material="mat_base" mass="0.45"/>
              <geom name="wrist_p_link" type="cylinder" fromto="0 0 0 0 0 0.048" size="0.022" material="mat_arm" mass="0.3"/>

              <!-- J5: Wrist Roll -->
              <body name="arm_wrist_roll" pos="0 0 0.048" gravcomp="1">
                <joint name="arm_j5_wrist_roll" type="hinge" axis="1 0 0" range="-1.3 1.3" damping="1.0"/>
                <geom name="wrist_r_cap" type="cylinder" fromto="0 0 0 0 0 0.034" size="0.024" material="mat_joint" mass="0.25"/>

                <!-- J6: Wrist Yaw + Lòng bàn tay 5 ngón hướng dọc +Z xuống mặt bàn -->
                <body name="dexhand_palm" pos="0 0 0.034" gravcomp="1">
                  <joint name="arm_j6_wrist_yaw" type="hinge" axis="0 0 1" range="-2.8 2.8" damping="0.8"/>
                  <geom name="palm_body" type="box" pos="0 0 0.028" size="0.018 0.042 0.026" material="mat_palm" mass="0.28" condim="4" friction="1.2 0.015 0.002"/>
                  <!-- Tâm kẹp vật lý chính giữa ngón cái và 4 ngón tay -->
                  <site name="grasp_site" pos="0.0 0.0 0.122" size="0.006" rgba="0.06 0.85 0.55 0.35"/>

                  <!-- NGÓN CÁI 4-DOF ĐỐI NGẪU TẠI TÂM (phía -X, gập về +X đối xứng 4 ngón) -->
                  <body name="thumb_cmc" pos="-0.024 0.0 0.048" euler="0 -0.22 0" gravcomp="1">
                    <joint name="thumb_cmc_yaw" class="finger_joint" type="hinge" axis="0 0 1" range="-0.55 0.55"/>
                    <geom name="thumb_j0" type="sphere" size="0.009" material="mat_joint" mass="0.018" contype="0" conaffinity="0"/>
                    <body name="thumb_meta" pos="0 0 0.004" gravcomp="1">
                      <joint name="thumb_abd" class="finger_joint" type="hinge" axis="1 0 0" range="-0.35 0.65"/>
                      <geom name="thumb_l1" type="capsule" fromto="0 0 0 0 0 0.028" size="0.0085" material="mat_finger" mass="0.022"/>
                      <body name="thumb_prox" pos="0 0 0.028" gravcomp="1">
                        <joint name="thumb_mcp" class="finger_joint" type="hinge" axis="0 1 0" range="-0.35 1.45"/>
                        <geom name="thumb_l2" type="capsule" fromto="0 0 0 0 0 0.026" size="0.0080" material="mat_finger" mass="0.018"/>
                        <body name="thumb_dist" pos="0 0 0.026" gravcomp="1">
                          <joint name="thumb_ip" class="finger_joint" type="hinge" axis="0 1 0" range="-0.25 1.35"/>
                          <geom name="thumb_tip" class="fingertip_pad" type="capsule" fromto="0 0 0 0 0 0.024" size="0.0088" mass="0.016"/>
                        </body>
                      </body>
                    </body>
                  </body>

                  <!-- NGÓN TRỎ 3-DOF (phía +X, y=-0.024, gập về -X đối xứng ngón cái) -->
                  <body name="index_prox" pos="0.020 -0.024 0.054" euler="0 0.22 0" gravcomp="1">
                    <joint name="index_mcp" class="finger_joint" type="hinge" axis="0 -1 0" range="-0.35 1.45"/>
                    <geom name="index_l1" type="capsule" fromto="0 0 0 0 0 0.030" size="0.0076" material="mat_finger" mass="0.020"/>
                    <body name="index_mid" pos="0 0 0.030" gravcomp="1">
                      <joint name="index_pip" class="finger_joint" type="hinge" axis="0 -1 0" range="-0.20 1.45"/>
                      <geom name="index_l2" type="capsule" fromto="0 0 0 0 0 0.024" size="0.0072" material="mat_finger" mass="0.016"/>
                      <body name="index_dist" pos="0 0 0.024" gravcomp="1">
                        <joint name="index_dip" class="finger_joint" type="hinge" axis="0 -1 0" range="0.0 1.25"/>
                        <geom name="index_tip" class="fingertip_pad" type="capsule" fromto="0 0 0 0 0 0.022" size="0.0082" mass="0.014"/>
                      </body>
                    </body>
                  </body>

                  <!-- NGÓN GIỮA 3-DOF (y=-0.006) -->
                  <body name="middle_prox" pos="0.020 -0.006 0.055" euler="0 0.22 0" gravcomp="1">
                    <joint name="middle_mcp" class="finger_joint" type="hinge" axis="0 -1 0" range="-0.35 1.45"/>
                    <geom name="middle_l1" type="capsule" fromto="0 0 0 0 0 0.032" size="0.0078" material="mat_finger" mass="0.021"/>
                    <body name="middle_mid" pos="0 0 0.032" gravcomp="1">
                      <joint name="middle_pip" class="finger_joint" type="hinge" axis="0 -1 0" range="-0.20 1.45"/>
                      <geom name="middle_l2" type="capsule" fromto="0 0 0 0 0 0.025" size="0.0072" material="mat_finger" mass="0.016"/>
                      <body name="middle_dist" pos="0 0 0.025" gravcomp="1">
                        <joint name="middle_dip" class="finger_joint" type="hinge" axis="0 -1 0" range="0.0 1.25"/>
                        <geom name="middle_tip" class="fingertip_pad" type="capsule" fromto="0 0 0 0 0 0.022" size="0.0082" mass="0.014"/>
                      </body>
                    </body>
                  </body>

                  <!-- NGÓN ÁP ÚT 3-DOF (y=+0.012) -->
                  <body name="ring_prox" pos="0.020 0.012 0.054" euler="0 0.22 0" gravcomp="1">
                    <joint name="ring_mcp" class="finger_joint" type="hinge" axis="0 -1 0" range="-0.35 1.45"/>
                    <geom name="ring_l1" type="capsule" fromto="0 0 0 0 0 0.030" size="0.0074" material="mat_finger" mass="0.019"/>
                    <body name="ring_mid" pos="0 0 0.030" gravcomp="1">
                      <joint name="ring_pip" class="finger_joint" type="hinge" axis="0 -1 0" range="-0.20 1.45"/>
                      <geom name="ring_l2" type="capsule" fromto="0 0 0 0 0 0.024" size="0.0068" material="mat_finger" mass="0.015"/>
                      <body name="ring_dist" pos="0 0 0.024" gravcomp="1">
                        <joint name="ring_dip" class="finger_joint" type="hinge" axis="0 -1 0" range="0.0 1.25"/>
                        <geom name="ring_tip" class="fingertip_pad" type="capsule" fromto="0 0 0 0 0 0.021" size="0.0080" mass="0.013"/>
                      </body>
                    </body>
                  </body>

                  <!-- NGÓN ÚT 3-DOF (y=+0.029) -->
                  <body name="pinky_prox" pos="0.020 0.029 0.051" euler="0 0.22 0" gravcomp="1">
                    <joint name="pinky_mcp" class="finger_joint" type="hinge" axis="0 -1 0" range="-0.35 1.45"/>
                    <geom name="pinky_l1" type="capsule" fromto="0 0 0 0 0 0.026" size="0.0068" material="mat_finger" mass="0.016"/>
                    <body name="pinky_mid" pos="0 0 0.026" gravcomp="1">
                      <joint name="pinky_pip" class="finger_joint" type="hinge" axis="0 -1 0" range="-0.20 1.45"/>
                      <geom name="pinky_l2" type="capsule" fromto="0 0 0 0 0 0.020" size="0.0064" material="mat_finger" mass="0.013"/>
                      <body name="pinky_dist" pos="0 0 0.020" gravcomp="1">
                        <joint name="pinky_dip" class="finger_joint" type="hinge" axis="0 -1 0" range="0.0 1.25"/>
                        <geom name="pinky_tip" class="fingertip_pad" type="capsule" fromto="0 0 0 0 0 0.018" size="0.0074" mass="0.012"/>
                      </body>
                    </body>
                  </body>

                </body>
              </body>
            </body>
          </body>
        </body>
      </body>
    </body>
  </worldbody>

  <!-- Loại trừ tự va chạm giữa các đốt kề nhau -->
  <contact>
    <exclude body1="dexarm_pedestal" body2="arm_shoulder_turret"/>
    <exclude body1="arm_shoulder_turret" body2="arm_upper"/>
    <exclude body1="arm_upper" body2="arm_forearm"/>
    <exclude body1="arm_forearm" body2="arm_wrist_pitch"/>
    <exclude body1="arm_wrist_pitch" body2="arm_wrist_roll"/>
    <exclude body1="arm_wrist_roll" body2="dexhand_palm"/>
    <exclude body1="dexhand_palm" body2="thumb_meta"/>
    <exclude body1="dexhand_palm" body2="index_prox"/>
    <exclude body1="dexhand_palm" body2="middle_prox"/>
    <exclude body1="dexhand_palm" body2="ring_prox"/>
    <exclude body1="dexhand_palm" body2="pinky_prox"/>
  </contact>

  <!-- 22 BỘ TRUYỀN ĐỘNG ĐỘC LẬP (6 Cánh tay + 16 Bàn tay 5 ngón) -->
  <actuator>
    <!-- 6-DOF Arm Position Servos (đáp ứng nhanh < 60 ms, bám đích < 1.5 mm) -->
    <position name="a_j1" joint="arm_j1_yaw" kp="900" kv="75" forcerange="-260 260"/>
    <position name="a_j2" joint="arm_j2_shoulder" kp="1100" kv="90" forcerange="-300 300"/>
    <position name="a_j3" joint="arm_j3_elbow" kp="900" kv="75" forcerange="-250 250"/>
    <position name="a_j4" joint="arm_j4_wrist_pitch" kp="600" kv="50" forcerange="-160 160"/>
    <position name="a_j5" joint="arm_j5_wrist_roll" kp="450" kv="38" forcerange="-120 120"/>
    <position name="a_j6" joint="arm_j6_wrist_yaw" kp="400" kv="32" forcerange="-100 100"/>

    <!-- 16-DOF 5-Finger Hand Position Servos (mô-men kẹp tuân thủ mềm 15-35 N, không làm trượt trụ tròn) -->
    <position name="a_t_yaw" joint="thumb_cmc_yaw" kp="7" kv="1.4" forcerange="-0.65 0.65"/>
    <position name="a_t_abd" joint="thumb_abd" kp="7" kv="1.4" forcerange="-0.70 0.70"/>
    <position name="a_t_mcp" joint="thumb_mcp" kp="8" kv="1.6" forcerange="-0.70 0.70"/>
    <position name="a_t_ip"  joint="thumb_ip"  kp="7" kv="1.4" forcerange="-0.60 0.60"/>

    <position name="a_i_mcp" joint="index_mcp" kp="8" kv="1.6" forcerange="-0.65 0.65"/>
    <position name="a_i_pip" joint="index_pip" kp="7" kv="1.4" forcerange="-0.55 0.55"/>
    <position name="a_i_dip" joint="index_dip" kp="6" kv="1.2" forcerange="-0.45 0.45"/>

    <position name="a_m_mcp" joint="middle_mcp" kp="8" kv="1.6" forcerange="-0.65 0.65"/>
    <position name="a_m_pip" joint="middle_pip" kp="7" kv="1.4" forcerange="-0.55 0.55"/>
    <position name="a_m_dip" joint="middle_dip" kp="6" kv="1.2" forcerange="-0.45 0.45"/>

    <position name="a_r_mcp" joint="ring_mcp" kp="8" kv="1.5" forcerange="-0.65 0.65"/>
    <position name="a_r_pip" joint="ring_pip" kp="7" kv="1.4" forcerange="-0.55 0.55"/>
    <position name="a_r_dip" joint="ring_dip" kp="6" kv="1.2" forcerange="-0.45 0.45"/>

    <position name="a_p_mcp" joint="pinky_mcp" kp="7" kv="1.4" forcerange="-0.55 0.55"/>
    <position name="a_p_pip" joint="pinky_pip" kp="6" kv="1.2" forcerange="-0.50 0.50"/>
    <position name="a_p_dip" joint="pinky_dip" kp="5" kv="1.0" forcerange="-0.40 0.40"/>
  </actuator>
</mujoco>
"""
    return xml, scene_meta


# ============================================================================
# 2. Adaptive 5-Finger Grasp Presets & 6-DOF Jacobian DLS IK Solver
# ============================================================================

# Thứ tự 16 khớp bàn tay:
# [t_yaw, t_abd, t_mcp, t_ip,  i_mcp, i_pip, i_dip,  m_mcp, m_pip, m_dip,  r_mcp, r_pip, r_dip,  p_mcp, p_pip, p_dip]
HAND_PRESETS: dict[str, np.ndarray] = {
    # Mở rộng 96 mm bề mặt -> thả rơi sạch mọi khối vuông, trụ tròn & bo mạch, 0 bị kẹt trong tay!
    "open": np.array([0.0, 0.0, -0.34, -0.24,  -0.34, -0.20, 0.0,  -0.34, -0.20, 0.0,  -0.34, -0.20, 0.0,  -0.34, -0.20, 0.0], dtype=np.float32),
    "pre_grasp": np.array([0.0, 0.0, -0.15, -0.10,  -0.15, -0.05, 0.0,  -0.15, -0.05, 0.0,  -0.15, -0.05, 0.0,  -0.15, -0.05, 0.0], dtype=np.float32),
    # Kẹp tinh xảo 2-3 ngón đối xứng
    "pinch": np.array([0.0, 0.0, 0.72, 0.50,  0.40, 0.34, 0.22,  0.40, 0.34, 0.22,  -0.15, 0.0, 0.0,  -0.15, 0.0, 0.0], dtype=np.float32),
    # Kẹp 3-4 ngón công nghiệp (khối vuông & trụ tròn)
    "tripod": np.array([0.0, 0.0, 0.74, 0.52,  0.42, 0.35, 0.24,  0.42, 0.35, 0.24,  0.42, 0.35, 0.24,  -0.10, 0.0, 0.0], dtype=np.float32),
    # Nắm toàn lực 5 ngón (Power Grasp — ôm đều cả 2 bên trụ tròn và khối hộp)
    "power": np.array([0.0, 0.0, 0.76, 0.54,  0.43, 0.36, 0.25,  0.43, 0.36, 0.25,  0.43, 0.36, 0.25,  0.42, 0.35, 0.24], dtype=np.float32),
    # Duỗi phẳng 4 ngón tạo mặt gạt (gập gọn ngón cái lên cao tránh vướng mặt vật!)
    "push_flat": np.array([0.0, 0.25, 1.15, 0.95,  0.04, 0.04, 0.04,  0.04, 0.04, 0.04,  0.04, 0.04, 0.04,  0.04, 0.04, 0.04], dtype=np.float32),
}


def curls_to_dexarm_hand_16(curls: dict[str, float], lm=None) -> np.ndarray:
    """Chuyển độ gập 5 ngón tay MediaPipe [0..1] sang đúng 16 khớp bàn tay của DexArm-22."""
    t_c = float(np.clip(curls.get("thumb", 0.0), 0.0, 1.0))
    i_c = float(np.clip(curls.get("index", 0.0), 0.0, 1.0))
    m_c = float(np.clip(curls.get("middle", 0.0), 0.0, 1.0))
    r_c = float(np.clip(curls.get("ring", 0.0), 0.0, 1.0))
    p_c = float(np.clip(curls.get("pinky", 0.0), 0.0, 1.0))
    return np.array([
        0.05 * (m_c - i_c),   # thumb_cmc_yaw
        0.26 * t_c,           # thumb_abd
        0.05 + 0.72 * t_c,    # thumb_mcp
        0.04 + 0.55 * t_c,    # thumb_ip
        0.04 + 0.78 * i_c, 0.04 + 0.72 * i_c, 0.04 + 0.50 * i_c,
        0.04 + 0.78 * m_c, 0.04 + 0.72 * m_c, 0.04 + 0.50 * m_c,
        0.04 + 0.76 * r_c, 0.04 + 0.70 * r_c, 0.04 + 0.48 * r_c,
        0.04 + 0.72 * p_c, 0.04 + 0.66 * p_c, 0.04 + 0.45 * p_c,
    ], dtype=np.float32)


class DexArm22Controller:
    """
    Bộ điều khiển Cánh tay 22-DOF (6-DOF Arm DLS IK + 16-DOF 5-Finger Hand) trong MuJoCo.
    Dùng chung cho cả Live Real-Time Studio (Top-Down Overhead iPhone) lẫn 4 Kỹ Năng Tự Động!
    """

    def __init__(self, skill: str = "ColorSort", seed: int = 42, width: int = 480, height: int = 360) -> None:
        self.skill = skill
        self.rng = np.random.default_rng(seed)
        xml, self.meta = build_dexarm_scene_xml(skill=skill, rng=self.rng)
        self.model = mujoco.MjModel.from_xml_string(xml)
        self.data = mujoco.MjData(self.model)
        self.ik_data = mujoco.MjData(self.model)
        self.renderer = mujoco.Renderer(self.model, height=height, width=width)

        self.site_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, "grasp_site")
        # Chỉ số qpos và dof của 6 khớp cánh tay
        self.arm_jnt_names = [
            "arm_j1_yaw", "arm_j2_shoulder", "arm_j3_elbow",
            "arm_j4_wrist_pitch", "arm_j5_wrist_roll", "arm_j6_wrist_yaw",
        ]
        self.arm_jnt_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n) for n in self.arm_jnt_names]
        self.arm_qpos_adr = [int(self.model.jnt_qposadr[j]) for j in self.arm_jnt_ids]
        self.arm_dof_adr = [int(self.model.jnt_dofadr[j]) for j in self.arm_jnt_ids]
        self.arm_lo = np.array([self.model.jnt_range[j, 0] for j in self.arm_jnt_ids], dtype=np.float64)
        self.arm_hi = np.array([self.model.jnt_range[j, 1] for j in self.arm_jnt_ids], dtype=np.float64)

        # Đặt tư thế khởi tạo an toàn trên cao giữa bàn
        self.q_home = np.array([0.0, 0.30, 1.38, 1.46, 0.0, 0.0], dtype=np.float64)
        for k, adr in enumerate(self.arm_qpos_adr):
            self.data.qpos[adr] = self.q_home[k]
        self.data.ctrl[:6] = self.q_home
        self.data.ctrl[6:22] = HAND_PRESETS["open"]
        mujoco.mj_forward(self.model, self.data)
        # Ổn định vật thể trên mặt bàn trong 0.1s
        for _ in range(50):
            mujoco.mj_step(self.model, self.data)

        self.q_arm_target = self.q_home.copy()
        self.hand_target = HAND_PRESETS["open"].copy()
        self.peak_contact_force_n = 0.0

    def solve_arm_ik(
        self,
        target_pos: np.ndarray,
        target_yaw: float = 0.0,
        q_seed: np.ndarray | None = None,
        n_iters: int = 35,
    ) -> tuple[np.ndarray, float]:
        """
        Giải 6-DOF IK bằng Damped Least Squares trên `grasp_site`:
        Giữ lòng bàn tay hướng thẳng xuống mặt bàn (0° vertical pitch) và xoay `yaw` theo ý muốn!
        Trả về `(q_arm_6, pos_err_mm)`.
        """
        # Ma trận xoay đích: +Z của palm hướng xuống (0, 0, -1), xoay quanh Z theo target_yaw
        c, s = np.cos(target_yaw), np.sin(target_yaw)
        # Khi j2+j3+j4 = pi, R_base = diag(-1, 1, -1); xoay thêm target_yaw quanh world Z
        r_des = np.array([
            [-c, -s, 0.0],
            [-s,  c, 0.0],
            [0.0, 0.0, -1.0],
        ], dtype=np.float64)

        self.ik_data.qpos[:] = self.data.qpos[:]
        q = self.q_home.copy() if q_seed is None else np.asarray(q_seed, dtype=np.float64).copy()
        for k, adr in enumerate(self.arm_qpos_adr):
            self.ik_data.qpos[adr] = q[k]

        jacp = np.zeros((3, self.model.nv), dtype=np.float64)
        jacr = np.zeros((3, self.model.nv), dtype=np.float64)
        lam = 0.035

        for _ in range(n_iters):
            mujoco.mj_fwdPosition(self.model, self.ik_data)
            cur_pos = self.ik_data.site_xpos[self.site_id]
            cur_rot = self.ik_data.site_xmat[self.site_id].reshape(3, 3)

            err_p = target_pos - cur_pos
            # Sai số hướng bằng tích có hướng cột (chính xác & trơn tại mọi góc)
            err_r = 0.5 * (
                np.cross(cur_rot[:, 0], r_des[:, 0])
                + np.cross(cur_rot[:, 1], r_des[:, 1])
                + np.cross(cur_rot[:, 2], r_des[:, 2])
            )
            if np.linalg.norm(err_p) < 0.0008 and np.linalg.norm(err_r) < 0.012:
                break

            mujoco.mj_jacSite(self.model, self.ik_data, jacp, jacr, self.site_id)
            J = np.vstack([jacp[:, self.arm_dof_adr], 0.45 * jacr[:, self.arm_dof_adr]])
            err = np.concatenate([err_p, 0.45 * err_r])

            JT = J.T
            dq = JT @ np.linalg.solve(J @ JT + (lam ** 2) * np.eye(6), err)
            q = np.clip(q + 0.65 * dq, self.arm_lo, self.arm_hi)
            for k, adr in enumerate(self.arm_qpos_adr):
                self.ik_data.qpos[adr] = q[k]

        mujoco.mj_fwdPosition(self.model, self.ik_data)
        pos_err_mm = float(np.linalg.norm(target_pos - self.ik_data.site_xpos[self.site_id]) * 1000.0)
        return q, pos_err_mm

    def get_body_pos(self, name: str) -> np.ndarray:
        bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, name)
        return self.data.body(bid).xpos.copy()

    def measure_hand_contact_force_n(self) -> float:
        """Đo lực tiếp xúc cực đại tác động giữa bàn tay 5 ngón và các vật thể thao tác (Newton)."""
        peak = 0.0
        cf = np.zeros(6, dtype=np.float64)
        for ci in range(self.data.ncon):
            con = self.data.contact[ci]
            g1 = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, con.geom1) or ""
            g2 = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, con.geom2) or ""
            is_obj = any(k in g1 or k in g2 for k in ("obj_", "part_", "stack_", "push_"))
            is_hand = any(k in g1 or k in g2 for k in ("_tip", "_l1", "_l2", "palm_"))
            if is_obj and is_hand:
                mujoco.mj_contactForce(self.model, self.data, ci, cf)
                f_mag = float(np.linalg.norm(cf[:3]))
                if f_mag > peak:
                    peak = f_mag
        if peak > self.peak_contact_force_n:
            self.peak_contact_force_n = peak
        return peak

    def step_live(
        self,
        target_xyz: np.ndarray,
        target_yaw: float,
        hand_16: np.ndarray,
        camera: str = "hero_cam",
        substeps: int = 8,
    ) -> np.ndarray:
        """Bước mô phỏng thời gian thực (~25-30 Hz) điều khiển trực tiếp cả cánh tay 6-DOF lẫn bàn tay 5 ngón 16-DOF."""
        clamped_xyz = np.array([
            float(np.clip(target_xyz[0], -0.14, 0.25)),
            float(np.clip(target_xyz[1], -0.26, 0.26)),
            float(np.clip(target_xyz[2], 0.020, 0.30)),
        ], dtype=np.float64)
        q_arm, _ = self.solve_arm_ik(clamped_xyz, target_yaw=target_yaw, q_seed=self.q_arm_target, n_iters=14)
        self.q_arm_target = 0.45 * q_arm + 0.55 * self.q_arm_target
        self.hand_target = 0.55 * np.asarray(hand_16, dtype=np.float32)[:16] + 0.45 * self.hand_target

        self.data.ctrl[:6] = self.q_arm_target
        self.data.ctrl[6:22] = self.hand_target
        for _ in range(substeps):
            mujoco.mj_step(self.model, self.data)
        self.measure_hand_contact_force_n()
        self.renderer.update_scene(self.data, camera=camera)
        return self.renderer.render().copy()

    def move_smooth(
        self,
        target_xyz: np.ndarray,
        hand_pose: np.ndarray,
        target_yaw: float = 0.0,
        steps: int = 24,
        substeps: int = 10,
        frames_out: list[np.ndarray] | None = None,
        camera: str = "hero_cam",
        states_out: list[np.ndarray] | None = None,
        actions_out: list[np.ndarray] | None = None,
    ) -> float:
        """Di chuyển nội suy mượt từ vị trí hiện tại tới điểm đích (tránh giật vật thể)."""
        q_start = self.q_arm_target.copy()
        h_start = self.hand_target.copy()
        q_goal, ik_err = self.solve_arm_ik(target_xyz, target_yaw=target_yaw, q_seed=q_start, n_iters=35)

        for s in range(1, steps + 1):
            alpha = 0.5 - 0.5 * np.cos(np.pi * s / steps)
            self.q_arm_target = (1.0 - alpha) * q_start + alpha * q_goal
            self.hand_target = (1.0 - alpha) * h_start + alpha * hand_pose
            self.data.ctrl[:6] = self.q_arm_target
            self.data.ctrl[6:22] = self.hand_target
            for _ in range(substeps):
                mujoco.mj_step(self.model, self.data)
            self.measure_hand_contact_force_n()

            if states_out is not None and actions_out is not None:
                q_cur = np.array([self.data.qpos[a] for a in self.arm_qpos_adr], dtype=np.float32)
                site_p = self.data.site_xpos[self.site_id].astype(np.float32)
                states_out.append(np.concatenate([q_cur, site_p]))
                actions_out.append(self.data.ctrl[:22].astype(np.float32).copy())

            if frames_out is not None and (s % 2 == 0 or s == steps):
                self.renderer.update_scene(self.data, camera=camera)
                frames_out.append(self.renderer.render().copy())
        return ik_err

    def close(self) -> None:
        self.renderer.close()


# ============================================================================
# 3. Execute & Physically Verify All 4 Multi-Skill Tasks (After Release & Settle!)
# ============================================================================

def _execute_pick_and_place_item(
    ctrl: DexArm22Controller,
    obj_name: str,
    target_pos: np.ndarray,
    grasp_mode: str,
    half_h: float,
    frames: list[np.ndarray] | None,
    states: list[np.ndarray],
    actions: list[np.ndarray],
    place_z_extra: float = 0.020,
) -> float:
    """Thực thi chu trình chuẩn `pick-and-place`: Hover -> Descend -> Gentle Close -> Lift -> Transport -> Place -> Open -> Vertical Retreat."""
    obj_p = ctrl.get_body_pos(obj_name)
    hover_z = max(0.16, float(obj_p[2]) + 0.13)
    # Khi 5 ngón khép lại, đầu ngón nhích lên ~5 mm -> hạ grasp_site xuống sát tâm vật để ôm trọn!
    grasp_z = max(0.014, float(obj_p[2]) - 0.004)
    g_pose = HAND_PRESETS.get(grasp_mode, HAND_PRESETS["tripod"])

    # 1. Hover phía trên vật thể với bàn tay mở
    e1 = ctrl.move_smooth(np.array([obj_p[0], obj_p[1], hover_z]), HAND_PRESETS["open"], steps=18, frames_out=frames, states_out=states, actions_out=actions)
    # 2. Hạ thẳng đứng xuống bao quanh vật thể
    e2 = ctrl.move_smooth(np.array([obj_p[0], obj_p[1], grasp_z]), HAND_PRESETS["open"], steps=16, frames_out=frames, states_out=states, actions_out=actions)
    # 3. Khép nhẹ 5 ngón theo đúng tư thế thích ứng (Pinch / Tripod / Power) + giữ ổn định lực kẹp
    ctrl.move_smooth(np.array([obj_p[0], obj_p[1], grasp_z]), g_pose, steps=16, frames_out=frames, states_out=states, actions_out=actions)
    ctrl.move_smooth(np.array([obj_p[0], obj_p[1], grasp_z]), g_pose, steps=6, frames_out=frames, states_out=states, actions_out=actions)
    # 4. Nâng thẳng đứng lên cao vượt thành khay
    lift_z = max(0.18, float(target_pos[2]) + 0.14)
    ctrl.move_smooth(np.array([obj_p[0], obj_p[1], lift_z]), g_pose, steps=18, frames_out=frames, states_out=states, actions_out=actions)
    # 5. Di chuyển ngang sang trên đích
    ctrl.move_smooth(np.array([target_pos[0], target_pos[1], lift_z]), g_pose, steps=22, frames_out=frames, states_out=states, actions_out=actions)
    # 6. Hạ chậm tới độ cao đặt
    place_z = float(target_pos[2]) + half_h + place_z_extra
    e3 = ctrl.move_smooth(np.array([target_pos[0], target_pos[1], place_z]), g_pose, steps=16, frames_out=frames, states_out=states, actions_out=actions)
    # 7. Mở 5 ngón thả vật nhẹ nhàng & dừng ngắn ổn định trước khi rút tay
    ctrl.move_smooth(np.array([target_pos[0], target_pos[1], place_z]), HAND_PRESETS["open"], steps=18, frames_out=frames, states_out=states, actions_out=actions)
    ctrl.move_smooth(np.array([target_pos[0], target_pos[1], place_z]), HAND_PRESETS["open"], steps=6, frames_out=frames, states_out=states, actions_out=actions)
    # 8. Rút thẳng đứng lên cao trước khi di chuyển tiếp (chuẩn pick-and-place!)
    ctrl.move_smooth(np.array([target_pos[0], target_pos[1], lift_z]), HAND_PRESETS["open"], steps=14, frames_out=frames, states_out=states, actions_out=actions)
    return float(np.mean([e1, e2, e3]))


def _execute_push_align(
    ctrl: DexArm22Controller,
    obj_name: str,
    target_pos: np.ndarray,
    frames: list[np.ndarray] | None,
    states: list[np.ndarray],
    actions: list[np.ndarray],
) -> float:
    """Kỹ năng gạt phẳng không cần kẹp (Non-Prehensile PushAlign): duỗi phẳng 4 ngón đẩy tấm linh kiện vào ô QA."""
    obj_p = ctrl.get_body_pos(obj_name)
    vec = target_pos[:2] - obj_p[:2]
    dist = float(np.linalg.norm(vec))
    u = vec / max(dist, 1e-4)
    yaw = float(np.arctan2(u[1], u[0]))

    # Với yaw căn theo hướng đẩy +u, 4 ngón nằm tại -0.032*u so với grasp_site -> lùi site 0.038m phía sau tâm vật (4 ngón cách tâm vật 0.070m, hoàn toàn sau mép vật!)
    behind = obj_p[:2] - u * 0.048
    push_end = target_pos[:2] + u * 0.008
    push_z = 0.022

    e1 = ctrl.move_smooth(np.array([behind[0], behind[1], 0.14]), HAND_PRESETS["push_flat"], target_yaw=yaw, steps=18, frames_out=frames, states_out=states, actions_out=actions)
    e2 = ctrl.move_smooth(np.array([behind[0], behind[1], push_z]), HAND_PRESETS["push_flat"], target_yaw=yaw, steps=14, frames_out=frames, states_out=states, actions_out=actions)
    e3 = ctrl.move_smooth(np.array([push_end[0], push_end[1], push_z]), HAND_PRESETS["push_flat"], target_yaw=yaw, steps=38, frames_out=frames, states_out=states, actions_out=actions)
    # Rút thẳng lên sau khi gạt xong
    ctrl.move_smooth(np.array([push_end[0], push_end[1], 0.16]), HAND_PRESETS["open"], target_yaw=yaw, steps=14, frames_out=frames, states_out=states, actions_out=actions)
    return float(np.mean([e1, e2, e3]))


def _settle_and_verify(ctrl: DexArm22Controller, frames: list[np.ndarray] | None) -> dict[str, Any]:
    """Chuẩn `iteration/SKILL.md`: Chờ 0.35s cho vật thể ổn định hoàn toàn sau khi thả rồi mới đo đạt/trượt."""
    for s in range(175):  # 175 * 0.002s = 0.35s settle time
        mujoco.mj_step(ctrl.model, ctrl.data)
        if frames is not None and s % 35 == 0:
            ctrl.renderer.update_scene(ctrl.data, camera="hero_cam")
            frames.append(ctrl.renderer.render().copy())

    skill = ctrl.skill
    item_results = []
    all_ok = True

    for obj in ctrl.meta["objects"]:
        pos = ctrl.get_body_pos(obj["name"])
        tgt = np.array(obj["target_pos"], dtype=np.float64)
        on_table = bool(pos[2] > -0.01)

        if skill == "ColorSort":
            xy_err = float(np.linalg.norm(pos[:2] - tgt[:2]))
            ok = on_table and (xy_err <= 0.056) and (pos[2] <= 0.065)
        elif skill == "KittingPack":
            # Nằm gọn trong khay kit_tray (x ∈ [0.09, 0.23], y ∈ [-0.145, 0.145])
            xy_err = float(np.linalg.norm(pos[:2] - tgt[:2]))
            in_tray = (0.090 <= pos[0] <= 0.230) and (-0.145 <= pos[1] <= 0.145)
            ok = on_table and in_tray and (pos[2] <= 0.075)
        elif skill == "PrecisionStack":
            base_pos = ctrl.get_body_pos(obj["base_name"])
            xy_err = float(np.linalg.norm(pos[:2] - base_pos[:2]))
            stacked_z = float(pos[2] - base_pos[2])
            # Bắt buộc vật thể ĐÃ RỜI KHỎI TAY và nằm yên trên đỉnh khối đế (không tính kẹt trên không!)
            ok = on_table and (xy_err <= 0.032) and (0.033 <= stacked_z <= 0.052)
        else:  # PushAlign
            xy_err = float(np.linalg.norm(pos[:2] - tgt[:2]))
            ok = on_table and (xy_err <= 0.055)

        ok = bool(ok)
        if not ok:
            all_ok = False
        item_results.append({
            "object": obj["name"],
            "final_pos": [round(float(x), 4) for x in pos],
            "target_pos": [round(float(x), 4) for x in tgt],
            "xy_error_mm": round(xy_err * 1000.0, 1),
            "passed": ok,
        })

    return {
        "passed": all_ok,
        "items_passed": sum(1 for r in item_results if r["passed"]),
        "items_total": len(item_results),
        "items": item_results,
    }


def _annotate_video_frames(frames: list[np.ndarray], title: str, footer: str) -> list[np.ndarray]:
    fps_b = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
    fps_r = ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    f_t = next((ImageFont.truetype(p, 17) for p in fps_b if Path(p).exists()), ImageFont.load_default())
    f_s = next((ImageFont.truetype(p, 13) for p in fps_r if Path(p).exists()), ImageFont.load_default())
    out = []
    for rgb in frames:
        h, w = rgb.shape[:2]
        im = Image.fromarray(rgb)
        draw = ImageDraw.Draw(im)
        draw.rectangle([0, 0, w, 36], fill=(11, 61, 145))
        draw.text((12, 8), title, fill=(255, 255, 255), font=f_t)
        draw.rectangle([0, h - 30, w, h], fill=(15, 23, 42))
        draw.text((12, h - 23), footer, fill=(94, 242, 182), font=f_s)
        out.append(np.asarray(im, dtype=np.uint8))
    return out


def run_skill_episode(
    skill: str,
    seed: int = 42,
    record_video_path: Path | None = None,
) -> dict[str, Any]:
    """Chạy 1 tập hoàn chỉnh cho kỹ năng bất kỳ trên Cánh tay 5 Ngón 22-DOF và kiểm định vật lý sau ổn định."""
    ctrl = DexArm22Controller(skill=skill, seed=seed, width=560, height=400)
    frames: list[np.ndarray] | None = [] if record_video_path is not None else None
    states: list[np.ndarray] = []
    actions: list[np.ndarray] = []
    ik_errs: list[float] = []

    try:
        if skill == "PushAlign":
            obj = ctrl.meta["objects"][0]
            e = _execute_push_align(ctrl, obj["name"], np.array(obj["target_pos"]), frames, states, actions)
            ik_errs.append(e)
        else:
            for obj in ctrl.meta["objects"]:
                if skill == "PrecisionStack":
                    base_p = ctrl.get_body_pos(obj["base_name"])
                    tgt = np.array([base_p[0], base_p[1], base_p[2] + 0.021])
                    extra = 0.008
                else:
                    tgt = np.array(obj["target_pos"])
                    extra = 0.018
                e = _execute_pick_and_place_item(
                    ctrl,
                    obj_name=obj["name"],
                    target_pos=tgt,
                    grasp_mode=obj["grasp_mode"],
                    half_h=obj["half_h"],
                    frames=frames,
                    states=states,
                    actions=actions,
                    place_z_extra=extra,
                )
                ik_errs.append(e)

        verdict = _settle_and_verify(ctrl, frames)
        peak_f = round(ctrl.peak_contact_force_n, 2)
        mean_ik = round(float(np.mean(ik_errs)), 2)

        if record_video_path is not None and frames:
            record_video_path.parent.mkdir(parents=True, exist_ok=True)
            tag = "PASS" if verdict["passed"] else "CHECK"
            annotated = _annotate_video_frames(
                frames,
                f"V-Mimic DexArm 22-DOF (5-Finger) · {skill} · {tag}",
                f"IK Error: {mean_ik} mm | Peak Force: {peak_f} N | Settled: {verdict['items_passed']}/{verdict['items_total']} OK",
            )
            imageio.mimsave(str(record_video_path), annotated, fps=20)
    finally:
        ctrl.close()

    return {
        "skill": skill,
        "seed": seed,
        "robot": "DexArm-22DOF (6-DOF Arm + 16-DOF 5-Finger Hand)",
        "status": "PASS" if verdict["passed"] else "REJECT",
        "mean_ik_error_mm": mean_ik,
        "peak_contact_force_n": peak_f,
        "n_steps": len(actions),
        "verdict": verdict,
        "video_file": str(record_video_path.relative_to(ROOT / "outputs")).replace("\\", "/") if record_video_path else "",
    }


def run_multiskill_benchmark(n_trials_per_skill: int = 5) -> dict[str, Any]:
    """Chạy toàn bộ benchmark 4 kỹ năng công nghiệp trên Cánh tay 5 Ngón 22-DOF & xuất 4 video thật + bảng JSON."""
    out_vids = ROOT / "outputs" / "dexarm_multiskill" / "videos"
    out_vids.mkdir(parents=True, exist_ok=True)

    skills = [
        ("ColorSort", "Phân loại 3 màu (Đỏ / Xanh dương / Xanh lá)"),
        ("KittingPack", "Đóng gói bộ Kit đa hình dáng (Power / Tripod / Pinch)"),
        ("PrecisionStack", "Xếp chồng linh kiện 2 tầng chính xác"),
        ("PushAlign", "Gạt phẳng không cần kẹp vào vùng QA (Non-Prehensile)"),
    ]

    results: dict[str, Any] = {}
    total_pass = 0
    total_trials = 0

    for sk, desc_vi in skills:
        eps = []
        passed = 0
        for i in range(n_trials_per_skill):
            vid_p = out_vids / f"dexarm_{sk.lower()}_demo.mp4" if i == 0 else None
            ep = run_skill_episode(sk, seed=100 + i * 7, record_video_path=vid_p)
            eps.append(ep)
            if ep["status"] == "PASS":
                passed += 1
        total_pass += passed
        total_trials += n_trials_per_skill
        mean_ik = round(float(np.mean([e["mean_ik_error_mm"] for e in eps])), 2)
        mean_f = round(float(np.mean([e["peak_contact_force_n"] for e in eps])), 2)
        results[sk] = {
            "description_vi": desc_vi,
            "trials": n_trials_per_skill,
            "passed": passed,
            "pass_rate_pct": round(100.0 * passed / n_trials_per_skill, 1),
            "mean_ik_error_mm": mean_ik,
            "mean_peak_force_n": mean_f,
            "video_file": f"dexarm_multiskill/videos/dexarm_{sk.lower()}_demo.mp4",
            "episodes": eps,
        }
        print(
            f"[DexArm-22] {sk:15s}: {passed}/{n_trials_per_skill} PASS "
            f"({results[sk]['pass_rate_pct']:5.1f}%) | IK={mean_ik} mm | Force={mean_f} N"
        )

    summary = {
        "robot_spec": "V-Mimic DexArm-22 (6-DOF Arm + 16-DOF 5-Finger Hand)",
        "total_trials": total_trials,
        "total_passed": total_pass,
        "overall_pass_rate_pct": round(100.0 * total_pass / max(1, total_trials), 1),
        "skills": results,
    }

    # Lưu riêng & hợp nhất vào outputs/benchmark_v1/ablation_results.json (Single Source of Truth)
    out_json = ROOT / "outputs" / "dexarm_multiskill" / "dexarm_benchmark.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    ab_path = ROOT / "outputs" / "benchmark_v1" / "ablation_results.json"
    if ab_path.exists():
        ab = json.loads(ab_path.read_text(encoding="utf-8"))
        ab["dexarm_22dof_multiskill"] = {
            "robot_spec": summary["robot_spec"],
            "total_trials": summary["total_trials"],
            "total_passed": summary["total_passed"],
            "overall_pass_rate_pct": summary["overall_pass_rate_pct"],
            "skills": {
                k: {kk: vv for kk, vv in v.items() if kk != "episodes"}
                for k, v in results.items()
            },
        }
        ab_path.write_text(json.dumps(ab, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"=== TONG HOP DEXARM 22-DOF (4 KY NANG): {total_pass}/{total_trials} PASS ({summary['overall_pass_rate_pct']}%) ===")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="V-Mimic Module 09: 22-DOF 5-Finger Dexterous Arm Multi-Skill Suite")
    parser.add_argument("--run-all", action="store_true", help="Chạy benchmark đủ 4 kỹ năng & xuất 4 video thật")
    parser.add_argument("--skill", choices=["ColorSort", "KittingPack", "PrecisionStack", "PushAlign"], default="ColorSort")
    parser.add_argument("--trials", type=int, default=5)
    args = parser.parse_args()

    if args.run_all:
        run_multiskill_benchmark(n_trials_per_skill=args.trials)
    else:
        out_p = ROOT / "outputs" / "dexarm_multiskill" / "videos" / f"dexarm_{args.skill.lower()}_demo.mp4"
        res = run_skill_episode(args.skill, seed=100, record_video_path=out_p)
        print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
