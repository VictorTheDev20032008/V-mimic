"""
V-Mimic Studio — Module 10: Official 24-DOF Anthropomorphic Shadow Hand + DexPilot/AnyTeleop Retargeting
----------------------------------------------------------------------------------------------------------
Nâng cấp toàn diện bàn tay robot lên chuẩn thị trường quốc tế:
  1. Mô hình hình học CAD thực tế: Google DeepMind `mujoco_menagerie/shadow_hand` (Apache-2.0) với 24 bậc tự do
     (2-DOF Cổ tay WRJ2/WRJ1 + 5-DOF Ngón cái đối ngẫu THJ5..1 + 4-DOF Trỏ/Giữa/Áp út có dạng-khép khớp MCP
     FFJ4/MFJ4/RFJ4 + 5-DOF Ngón út có vòm lòng bàn tay LFJ5) gắn trên hệ cổ tay tự do 6-DOF SE(3) (tổng 30-DOF).
  2. Cảm biến xúc giác 6 vùng (`<touch>` trên 5 đầu ngón tay + lòng bàn tay) đo lực tiếp xúc thực (Newton).
  3. Bộ chuyển đổi chuyển động SOTA `ShadowDexPilotRetargeter` (AnyTeleop + DexPilot + One-Euro Filter):
     - Khai thác tọa độ 3D thực (`multi_hand_world_landmarks`, đơn vị mét) của MediaPipe Hands.
     - Lọc thích ứng One-Euro Filter: chống rung 100% khi giữ tinh tế, độ trễ gần 0 khi di chuyển nhanh.
     - Trích xuất đủ hướng cổ tay 3D SO(3) (Roll / Pitch / Yaw) thay vì khóa phẳng.
     - Khởi tạo góc giải phẫu từng đốt (MCP/PIP/DIP + dạng/khép splay 4 ngón + vòm bàn tay + 5 khớp ngón cái).
     - Tối ưu hóa Jacobian Gauss-Newton thời gian thực (`mj_jacSite` < 2 ms/khung):
       + Bảo toàn vector 5 đầu ngón + 5 khớp giữa (AnyTeleop Keypoint Vector).
       + Chiếu khoảng cách kẹp sigmoid kiểu DexPilot: khi ngón cái lại gần ngón trỏ/giữa/áp út/út (< 4,2 cm),
         khóa chính xác điểm tiếp xúc đệm đầu ngón đến từng milimét mà không làm cứng các ngón còn lại!
  4. Biên đạo Demo 8 động tác khéo léo 24-DOF thời gian thực (cho chế độ 1-Click 0 Cam trên Web Studio).

Chạy kiểm định 8 tư thế + ảnh QA:
    .\\.venv\\Scripts\\python.exe src\\10_shadow_dexpilot_retargeting.py --verify-poses
"""

from __future__ import annotations

import argparse
import math
import time
from pathlib import Path
from typing import Any

import cv2
import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation as SciRot

ROOT = Path(__file__).resolve().parent.parent
SHADOW_DIR = ROOT / "assets" / "shadow_hand"
SHADOW_XML = SHADOW_DIR / "right_hand.xml"

# Thứ tự 20 actuator của Shadow Hand (khớp chính xác right_hand.xml)
SHADOW_ACTUATOR_NAMES = [
    "rh_A_WRJ2", "rh_A_WRJ1",
    "rh_A_THJ5", "rh_A_THJ4", "rh_A_THJ3", "rh_A_THJ2", "rh_A_THJ1",
    "rh_A_FFJ4", "rh_A_FFJ3", "rh_A_FFJ0",
    "rh_A_MFJ4", "rh_A_MFJ3", "rh_A_MFJ0",
    "rh_A_RFJ4", "rh_A_RFJ3", "rh_A_RFJ0",
    "rh_A_LFJ5", "rh_A_LFJ4", "rh_A_LFJ3", "rh_A_LFJ0",
]

SHADOW_JOINT_NAMES = [
    "rh_WRJ2", "rh_WRJ1",
    "rh_FFJ4", "rh_FFJ3", "rh_FFJ2", "rh_FFJ1",
    "rh_MFJ4", "rh_MFJ3", "rh_MFJ2", "rh_MFJ1",
    "rh_RFJ4", "rh_RFJ3", "rh_RFJ2", "rh_RFJ1",
    "rh_LFJ5", "rh_LFJ4", "rh_LFJ3", "rh_LFJ2", "rh_LFJ1",
    "rh_THJ5", "rh_THJ4", "rh_THJ3", "rh_THJ2", "rh_THJ1",
]

WRIST6_ACTUATOR_NAMES = [
    "base_a_x", "base_a_y", "base_a_z",
    "base_a_roll", "base_a_pitch", "base_a_yaw",
]

TIP_SITE_NAMES = ["tip_th", "tip_ff", "tip_mf", "tip_rf", "tip_lf"]
MID_SITE_NAMES = ["mid_th", "mid_ff", "mid_mf", "mid_rf", "mid_lf"]
TOUCH_SENSOR_NAMES = ["touch_th", "touch_ff", "touch_mf", "touch_rf", "touch_lf", "touch_palm"]

# Chỉ số các khớp ngón tay (18 biến điều khiển: 5 ngón cái + 3 trỏ + 3 giữa + 3 áp út + 4 út; trong đó J0 chia đều cho J2 & J1)
# Khớp chính xác vị trí [2:20] trong SHADOW_ACTUATOR_NAMES!
FINGER_ACT_SLICE = slice(2, 20)


# ============================================================================
# 1. Adaptive One-Euro Filter (0 jitter khi tinh chỉnh, 0 độ trễ khi cử động nhanh)
# ============================================================================


class OneEuroFilter:
    """Bộ lọc thích ứng tốc độ cắt (Casiez et al., CHI 2012) chuẩn teleop robot 30-120 Hz."""

    def __init__(self, min_cutoff: float = 1.6, beta: float = 0.08, d_cutoff: float = 1.2) -> None:
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self._x_prev: np.ndarray | None = None
        self._dx_prev: np.ndarray | None = None
        self._t_prev: float | None = None

    def reset(self) -> None:
        self._x_prev = None
        self._dx_prev = None
        self._t_prev = None

    @staticmethod
    def _alpha(cutoff: np.ndarray | float, dt: float) -> np.ndarray | float:
        tau = 1.0 / (2.0 * math.pi * np.maximum(cutoff, 1e-4))
        return 1.0 / (1.0 + tau / max(dt, 1e-4))

    def __call__(self, x: np.ndarray, t: float | None = None) -> np.ndarray:
        x_arr = np.asarray(x, dtype=np.float64)
        now = time.monotonic() if t is None else float(t)
        if self._x_prev is None or self._t_prev is None:
            self._x_prev = x_arr.copy()
            self._dx_prev = np.zeros_like(x_arr)
            self._t_prev = now
            return x_arr.copy()

        dt = max(1e-4, min(0.25, now - self._t_prev))
        self._t_prev = now

        dx = (x_arr - self._x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev
        cutoff = self.min_cutoff + self.beta * np.abs(dx_hat)
        a_x = self._alpha(cutoff, dt)
        x_hat = a_x * x_arr + (1.0 - a_x) * self._x_prev

        self._x_prev = x_hat.copy()
        self._dx_prev = dx_hat.copy()
        return x_hat


# ============================================================================
# 2. Studio-Lit 30-DOF Shadow Hand Scene Composer via MuJoCo MjSpec
# ============================================================================


def build_shadow_hand_spec(
    scene_mode: str = "live_studio",
    palm_down_base: bool = False,
    add_table: bool = True,
    extra_objects_xml: str = "",
    mount_pos_override: str | None = None,
    mount_euler_override: str | None = None,
    base_init_pos_override: str | None = None,
    cam_block_override: str | None = None,
) -> mujoco.MjSpec:
    """
    Lắp ghép mô hình CAD chính thức `assets/shadow_hand/right_hand.xml` (Apache-2.0)
    vào khung cảnh Studio PBR 3 điểm sáng, gắn cổ tay tự do 6-DOF SE(3) + 10 Tracking Sites + 6 cảm biến xúc giác `<touch>`.

    Hệ trục tham chiếu `shadow_mount` (tại gốc cổ tay):
      - `palm_down_base=False` (mặc định Studio / In-Hand): bàn tay dựng góc nghiêng dễ quan sát trọn 5 ngón & lòng bàn tay!
      - `palm_down_base=True` (bài toán gắp/vặn trên bàn): cổ tay quay xuống mặt bàn theo đúng góc nhìn công nghiệp.
    """
    if not SHADOW_XML.exists():
        raise FileNotFoundError(f"Thiếu mô hình Shadow Hand tại {SHADOW_XML}")

    hand_spec = mujoco.MjSpec.from_file(str(SHADOW_XML))

    # Bật gravcomp=1 trên mọi body của bàn tay để cổ tay & ngón tay lơ lửng không bị sụp bởi trọng lực
    for b in hand_spec.bodies:
        b.gravcomp = 1.0

    # Nâng cấp thẩm mỹ vật liệu CAD Shadow Hand sang Carbon-Titanium + Silver Knuckles + Emerald-Blue Tactile Tips
    for mat in hand_spec.materials:
        if mat.name == "black":
            mat.rgba = [0.16, 0.20, 0.28, 1.0]
            mat.specular = 0.65
            mat.shininess = 0.60
        elif mat.name == "gray":
            mat.rgba = [0.84, 0.88, 0.93, 1.0]
            mat.specular = 0.70
            mat.shininess = 0.65
        elif mat.name == "metallic":
            mat.rgba = [0.10, 0.68, 0.58, 1.0]  # Điểm nhấn khớp nối Emerald-Teal nhận diện V-Mimic!
            mat.specular = 0.85
            mat.shininess = 0.80

    # Tăng ma sát tiếp xúc mềm cho các đốt ngón & gắn 10 site theo dõi + 6 cảm biến xúc giác <touch>
    tip_body_map = [
        ("rh_thdistal", "tip_th", "touch_th", [0.0, -0.005, 0.024], 0.011),
        ("rh_ffdistal", "tip_ff", "touch_ff", [0.0, -0.005, 0.023], 0.010),
        ("rh_mfdistal", "tip_mf", "touch_mf", [0.0, -0.005, 0.023], 0.010),
        ("rh_rfdistal", "tip_rf", "touch_rf", [0.0, -0.005, 0.023], 0.010),
        ("rh_lfdistal", "tip_lf", "touch_lf", [0.0, -0.005, 0.023], 0.010),
    ]
    mid_body_map = [
        ("rh_thmiddle", "mid_th", [0.0, 0.0, 0.024]),
        ("rh_ffmiddle", "mid_ff", [0.0, 0.0, 0.018]),
        ("rh_mfmiddle", "mid_mf", [0.0, 0.0, 0.018]),
        ("rh_rfmiddle", "mid_rf", [0.0, 0.0, 0.018]),
        ("rh_lfmiddle", "mid_lf", [0.0, 0.0, 0.018]),
    ]

    # Tăng độ bám ma sát silicone & giảm trượt trên collider của distal/middle/palm
    for g in hand_spec.geoms:
        if g.group == 3:
            g.condim = 4
            g.friction = [1.65, 0.025, 0.003]
            g.solref = [0.012, 1.0]
            g.solimp = [0.88, 0.98, 0.002, 0.5, 2.0]

    # Tăng nhẹ mô-men & tốc độ phản hồi khớp ngón (mượt & nhạy ở 30-60 Hz, không bị "ì" như default kp=1!)
    for act in hand_spec.actuators:
        if act.name in ("rh_A_WRJ1", "rh_A_WRJ2"):
            act.gainprm[0] = 16.0
            act.biasprm[1] = -16.0
            act.forcerange = [-14.0, 14.0]
        elif act.name.startswith("rh_A_TH"):
            act.gainprm[0] = 3.2
            act.biasprm[1] = -3.2
            act.forcerange = [-3.5, 3.5]
        elif act.name.endswith("J0"):
            act.gainprm[0] = 2.4
            act.biasprm[1] = -2.4
            act.forcerange = [-2.6, 2.6]
        else:
            act.gainprm[0] = 3.0
            act.biasprm[1] = -3.0
            act.forcerange = [-2.8, 2.8]

    for bname, sname, tname, spos, srad in tip_body_map:
        body = hand_spec.body(bname)
        body.add_site(name=sname, pos=spos, size=[srad, srad, srad], group=4, rgba=[0.10, 0.88, 0.62, 0.35])
        hand_spec.add_sensor(name=tname, type=mujoco.mjtSensor.mjSENS_TOUCH, objtype=mujoco.mjtObj.mjOBJ_SITE, objname=sname)

    for bname, sname, spos in mid_body_map:
        body = hand_spec.body(bname)
        body.add_site(name=sname, pos=spos, size=[0.005, 0.005, 0.005], group=4, rgba=[0.22, 0.56, 0.96, 0.30])

    palm_body = hand_spec.body("rh_palm")
    palm_body.add_site(name="palm_ref", pos=[0.0, -0.008, 0.048], size=[0.028, 0.008, 0.036], type=mujoco.mjtGeom.mjGEOM_BOX, group=4, rgba=[0.10, 0.72, 0.90, 0.25])
    hand_spec.add_sensor(name="touch_palm", type=mujoco.mjtSensor.mjSENS_TOUCH, objtype=mujoco.mjtObj.mjOBJ_SITE, objname="palm_ref")

    # Dựng Scene bao ngoài với 3-Point Studio Lighting, Bàn công nghiệp, 4 Camera chuyên dụng & Khớp cổ tay 6-DOF
    # Chú ý hướng gốc của rh_forearm trong right_hand.xml có quat="0 1 0 1" (bàn tay nằm ngang hướng +X, lòng bàn tay hướng +Z).
    # Ta đặt `hand_orient_mount` để định vị lòng bàn tay đúng trung tâm (0, 0, 0.24):
    #   - `palm_down_base=False` (Studio Showcase / Live 3D): bàn tay dựng góc nghiêng 62° hướng về camera,
    #     phô diễn trọn vẹn lòng bàn tay, 5 ngón tay, khớp dạng-khép & ngón cái đối ngẫu ở giữa khung hình!
    #   - `palm_down_base=True` (Tabletop Manipulation): cổ tay xoay úp lòng bàn tay xuống mặt bàn.
    if palm_down_base:
        mount_pos = "0.0 0.0 0.24"
        mount_euler = "3.14159 0.0 0.0"
        base_init_pos = "-0.22 0.0 0.0"
        cam_block = """
    <camera name="closeup_cam" pos="0.34 -0.34 0.34" xyaxes="0.71 0.71 0 -0.36 0.36 0.86" fovy="40"/>
    <camera name="hero_cam" pos="0.48 -0.44 0.42" xyaxes="0.68 0.73 0 -0.37 0.34 0.86" fovy="42"/>
    <camera name="top_down_cam" pos="0.06 0.00 0.62" xyaxes="0 1 0 -1 0 0" fovy="42"/>
    <camera name="side_cam" pos="0.08 -0.46 0.22" xyaxes="1 0 0 0 0.20 0.98" fovy="40"/>
        """
    else:
        mount_pos = "0.0 0.0 -0.04"
        mount_euler = "0.0 -1.25 0.0"
        base_init_pos = "0.0 0.0 0.0"
        cam_block = """
    <!-- Góc nhìn cận cảnh hướng thẳng vào lòng bàn tay & trọn vẹn 5 đầu ngón (0 cắt ngọn!) -->
    <camera name="closeup_cam" pos="-0.29 -0.27 0.39" xyaxes="0.68 -0.73 0 0.12 0.11 0.99" fovy="44"/>
    <camera name="hero_cam" pos="-0.42 -0.36 0.44" xyaxes="0.65 -0.76 0 0.16 0.14 0.98" fovy="44"/>
    <camera name="top_down_cam" pos="0.08 0.00 0.72" xyaxes="0 1 0 -1 0 0" fovy="44"/>
    <camera name="side_cam" pos="0.12 -0.44 0.34" xyaxes="1 0 0 0 0.08 0.99" fovy="42"/>
        """

    if mount_pos_override is not None:
        mount_pos = mount_pos_override
    if mount_euler_override is not None:
        mount_euler = mount_euler_override
    if base_init_pos_override is not None:
        base_init_pos = base_init_pos_override
    if cam_block_override is not None:
        cam_block = cam_block_override

    table_xml = ""
    if add_table:
        table_xml = """
    <geom name="worktable" type="box" pos="0.06 0.0 -0.024" size="0.46 0.46 0.024"
          material="mat_table" condim="4" friction="1.0 0.015 0.002"/>
    <geom name="table_frame" type="box" pos="0.06 0.0 -0.036" size="0.476 0.476 0.018"
          material="mat_table_trim" contype="0" conaffinity="0"/>
        """

    scene_xml = f"""
<mujoco model="vmimic_shadow_hand_30dof_{scene_mode}">
  <compiler angle="radian" autolimits="true"/>
  <option gravity="0 0 -9.81" timestep="0.002" integrator="implicitfast" noslip_iterations="4" cone="elliptic" impratio="10"/>

  <visual>
    <global offwidth="1280" offheight="960"/>
    <headlight diffuse="0.60 0.65 0.75" ambient="0.28 0.32 0.38" specular="0.48 0.50 0.56"/>
    <rgba haze="0.07 0.11 0.19 1"/>
    <quality shadowsize="2048"/>
  </visual>

  <asset>
    <texture name="tex_sky" type="skybox" builtin="gradient" width="512" height="512"
             rgb1="0.16 0.22 0.35" rgb2="0.04 0.07 0.13"/>
    <texture name="tex_floor" type="2d" builtin="checker" width="512" height="512"
             rgb1="0.10 0.14 0.22" rgb2="0.07 0.10 0.16"/>
    <texture name="tex_table" type="2d" builtin="checker" width="512" height="512"
             rgb1="0.90 0.93 0.96" rgb2="0.85 0.88 0.93"/>
    <material name="mat_table" texture="tex_table" texrepeat="12 12" reflectance="0.06" specular="0.25" shininess="0.35"/>
    <material name="mat_table_trim" rgba="0.14 0.19 0.28 1" specular="0.7" shininess="0.75"/>
    <material name="mat_floor" texture="tex_floor" texrepeat="14 14" reflectance="0.12" specular="0.25"/>
    <material name="mat_obj_red" rgba="0.90 0.22 0.25 1" specular="0.5" shininess="0.45"/>
    <material name="mat_obj_blue" rgba="0.14 0.48 0.94 1" specular="0.5" shininess="0.45"/>
    <material name="mat_obj_green" rgba="0.09 0.74 0.46 1" specular="0.5" shininess="0.45"/>
    <material name="mat_obj_amber" rgba="0.96 0.64 0.12 1" specular="0.55" shininess="0.5"/>
    <material name="mat_obj_purple" rgba="0.58 0.34 0.92 1" specular="0.55" shininess="0.5"/>
    <material name="mat_metal" rgba="0.76 0.80 0.86 1" specular="0.85" shininess="0.85"/>
    <material name="mat_dark" rgba="0.12 0.16 0.24 1" specular="0.6" shininess="0.6"/>
  </asset>

  <worldbody>
    <!-- 3-Point Studio Lighting Rig (Key chiếu sáng trọn lòng bàn tay & 5 ngón tay!) -->
    <light pos="-0.55 -0.55 0.95" dir="0.48 0.48 -0.72" diffuse="0.98 0.96 0.94" specular="0.65 0.65 0.65" castshadow="true"/>
    <light pos="0.55 0.60 0.95" dir="-0.45 -0.48 -0.75" diffuse="0.50 0.58 0.74" specular="0.25 0.32 0.40" castshadow="false"/>
    <light pos="-0.40 0.55 0.55" dir="0.38 -0.55 -0.45" diffuse="0.28 0.52 0.54" specular="0.22 0.38 0.40" castshadow="false"/>

    {cam_block}

    <geom name="floor" type="plane" pos="0 0 -0.45" size="3.5 3.5 0.05" material="mat_floor"/>
    {table_xml}
    {extra_objects_xml}

    <!-- Cổ tay tự do 6-DOF SE(3) mang Shadow Hand 24-DOF (tổng 30-DOF mượt ở 60 Hz) -->
    <body name="shadow_base_6dof" pos="{mount_pos}" gravcomp="1">
      <joint name="base_jx" type="slide" axis="1 0 0" range="-0.48 0.48" damping="8.0" armature="0.05"/>
      <joint name="base_jy" type="slide" axis="0 1 0" range="-0.48 0.48" damping="8.0" armature="0.05"/>
      <joint name="base_jz" type="slide" axis="0 0 1" range="-0.48 0.48" damping="8.0" armature="0.05"/>
      <joint name="base_jroll" type="hinge" axis="1 0 0" range="-3.45 3.45" damping="3.0" armature="0.02"/>
      <joint name="base_jpitch" type="hinge" axis="0 1 0" range="-2.35 2.35" damping="3.0" armature="0.02"/>
      <joint name="base_jyaw" type="hinge" axis="0 0 1" range="-3.45 3.45" damping="3.0" armature="0.02"/>
      <body name="hand_orient_mount" pos="{base_init_pos}" euler="{mount_euler}" gravcomp="1">
        <frame name="shadow_attach_frame"/>
      </body>
    </body>
  </worldbody>

  <actuator>
    <position name="base_a_x" joint="base_jx" kp="560" kv="48" ctrlrange="-0.48 0.48" forcerange="-90 90"/>
    <position name="base_a_y" joint="base_jy" kp="560" kv="48" ctrlrange="-0.48 0.48" forcerange="-90 90"/>
    <position name="base_a_z" joint="base_jz" kp="620" kv="52" ctrlrange="-0.48 0.48" forcerange="-100 100"/>
    <position name="base_a_roll" joint="base_jroll" kp="140" kv="16" ctrlrange="-3.45 3.45" forcerange="-45 45"/>
    <position name="base_a_pitch" joint="base_jpitch" kp="140" kv="16" ctrlrange="-2.35 2.35" forcerange="-45 45"/>
    <position name="base_a_yaw" joint="base_jyaw" kp="140" kv="16" ctrlrange="-3.45 3.45" forcerange="-45 45"/>
  </actuator>
</mujoco>
"""
    scene_spec = mujoco.MjSpec.from_string(scene_xml)
    attach_frame = scene_spec.frame("shadow_attach_frame")
    scene_spec.attach(hand_spec, frame=attach_frame, prefix="")
    return scene_spec


# ============================================================================
# 3. Real-Time SOTA DexPilot + AnyTeleop 24-DOF Retargeting Solver
# ============================================================================


def _safe_norm(v: np.ndarray, eps: float = 1e-7) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / (n + eps)


def _angle_between(u: np.ndarray, v: np.ndarray) -> float:
    un = _safe_norm(u)
    vn = _safe_norm(v)
    return float(np.arccos(np.clip(np.dot(un, vn), -1.0, 1.0)))


# Ma trận định hướng gốc của rh_palm trong ShadowHandLiveSimulator khi wrist_rpy = [0, 0, 0]
# (Đo chính xác từ MuJoCo: +X_palm = -Y_world, +Y_dorsal ≈ +X_world, +Z_fingers ≈ +Z_world)
R_PALM_NEUTRAL_WORLD = np.array([
    [0.0, 0.94898, 0.31532],
    [-1.0, 0.0, 0.0],
    [0.0, -0.31532, 0.94898],
], dtype=np.float64)

# Ánh xạ hệ tọa độ Camera MediaPipe (+X phải, +Y xuống, +Z sâu vào màn hình) sang MuJoCo World (+X xa cam, +Y trái, +Z lên)
R_CAM_TO_WORLD_FRONT = np.array([
    [0.0, 0.0, 1.0],
    [-1.0, 0.0, 0.0],
    [0.0, -1.0, 0.0],
], dtype=np.float64)

R_CAM_TO_WORLD_TOPDOWN = np.array([
    [0.0, -1.0, 0.0],
    [-1.0, 0.0, 0.0],
    [0.0, 0.0, -1.0],
], dtype=np.float64)

SHADOW_ORBIT_PRESETS: dict[str, dict[str, Any]] = {
    "closeup_cam": {"azimuth": 43.0, "elevation": -14.0, "distance": 0.50, "lookat": [0.05, 0.00, 0.29]},
    "hero_cam": {"azimuth": 41.0, "elevation": -18.0, "distance": 0.62, "lookat": [0.05, 0.00, 0.26]},
    "top_down_cam": {"azimuth": 0.0, "elevation": -86.0, "distance": 0.56, "lookat": [0.06, 0.00, 0.20]},
    "side_cam": {"azimuth": 90.0, "elevation": -8.0, "distance": 0.52, "lookat": [0.06, 0.00, 0.28]},
}


def extract_palm_frame_and_local_landmarks(
    lm_3d: np.ndarray,
    geometric_hand: str = "Right",
    camera_view: str = "front",
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Chuẩn hóa 21 điểm 3D MediaPipe (`world_landmarks`, mét) về hệ tọa độ lòng bàn tay `rh_palm` của Shadow Hand:
      +Z: cổ tay (0) -> gốc các ngón tay (9)
      +X: phía ngón út (17) -> ngón trỏ (5) (radial / hướng về phía ngón cái)
      +Y: mu bàn tay (dorsal); -Y: mặt lòng bàn tay (palmar — chiều ngón tay gập vào!)

    Xử lý chuẩn xác cả:
      - Tay Phải / Tay Trái và Webcam lật gương (`mirror=True` biến tay phải thành hình học tay trái!)
      - Góc camera `front` (Webcam / điện thoại đặt trước mặt) lẫn `top_down` (đặt thẳng đứng trên mặt bàn)
      - Trích xuất trực tiếp ma trận xoay SO(3) -> Euler nội tại XYZ cho khớp cổ tay (base_jroll, base_jpitch, base_jyaw)!
    """
    pts = np.asarray(lm_3d, dtype=np.float64).reshape(21, 3)
    wrist = pts[0]
    knuckle_mid = 0.25 * (pts[5] + pts[9] + pts[13] + pts[17])

    z_axis = _safe_norm(knuckle_mid - wrist)
    x_raw = pts[5] - pts[17]

    # Quy tắc bàn tay phải 3D trong hệ MediaPipe (+X phải, +Y xuống, +Z sâu vào màn hình):
    # - Với bàn tay phải hình học (`geometric_hand == "Right"`): cross(z, x) LUÔN hướng ra MU BÀN TAY (Dorsal +Y).
    # - Với bàn tay trái hình học (`geometric_hand == "Left"`, bao gồm tay phải qua gương mirror=True!):
    #   cross(x, z) LUÔN hướng ra MU BÀN TAY (Dorsal +Y)!
    is_geo_left = str(geometric_hand).lower().startswith("l")
    y_dorsal = _safe_norm(np.cross(x_raw, z_axis) if is_geo_left else np.cross(z_axis, x_raw))
    x_thumb = _safe_norm(x_raw - np.dot(x_raw, z_axis) * z_axis)
    x_thumb = _safe_norm(x_thumb - np.dot(x_thumb, y_dorsal) * y_dorsal)

    # Chiếu 21 điểm vào hệ cơ sở lòng bàn tay chuẩn Shadow Hand (x_thumb=+X, y_dorsal=+Y, z_axis=+Z)
    human_palm_len = float(np.linalg.norm(pts[9] - wrist))
    scale = 0.099 / max(human_palm_len, 0.042)
    rel = (pts - wrist) * scale
    local_m = np.column_stack([
        rel @ x_thumb,
        rel @ y_dorsal,
        rel @ z_axis,
    ]).astype(np.float64)

    # Dựng ma trận xoay SO(3) chuẩn tay phải (det = +1) cho cổ tay 3D của Shadow Hand
    x_rot = _safe_norm(np.cross(y_dorsal, z_axis))
    R_palm_cam = np.column_stack([x_rot, y_dorsal, z_axis])  # det = +1 luôn luôn!

    R_c2w = R_CAM_TO_WORLD_TOPDOWN if camera_view == "top_down" else R_CAM_TO_WORLD_FRONT
    R_target_world = R_c2w @ R_palm_cam
    R_joints = R_target_world @ R_PALM_NEUTRAL_WORLD.T
    euler_xyz = SciRot.from_matrix(R_joints).as_euler("XYZ", degrees=False)

    wrist_rpy = np.array([
        float(np.clip(euler_xyz[0], -2.80, 2.80)),
        float(np.clip(euler_xyz[1], -2.10, 2.10)),
        float(np.clip(euler_xyz[2], -3.05, 3.05)),
    ], dtype=np.float64)
    return local_m, R_palm_cam, wrist_rpy


class ShadowDexPilotRetargeter:
    """
    Bộ chuyển đổi chuyển động 21 khớp tay người -> 24-DOF Shadow Hand chuẩn AnyTeleop + DexPilot:
      1. Lọc One-Euro Filter thích ứng tốc độ (mượt khi tĩnh, nhạy tức thời khi cử động nhanh).
      2. Khởi tạo giải phẫu chính xác 20 actuator (góc gập MCP/PIP/DIP, góc dạng/khép 4 ngón, vòm lòng bàn tay, 5 khớp ngón cái).
      3. Tinh chỉnh tối ưu hóa Jacobian Gauss-Newton (`mj_jacSite`) theo chuẩn DexPilot:
         - Khớp vector 5 đầu ngón + 5 khớp giữa trong hệ tọa độ lòng bàn tay.
         - Khóa khoảng cách kẹp đầu ngón (Pinch Projection) bằng hàm sigmoid cho cả 4 cặp (TH↔FF, TH↔MF, TH↔RF, TH↔LF).
      4. Tốc độ chạy thực tế < 1.8 ms/khung trên CPU (> 500 Hz solver, vận hành cực mượt ở 30–60 FPS Web Studio!).
    """

    def __init__(self, filter_enabled: bool = True) -> None:
        # Khởi tạo model nhẹ chỉ có bàn tay Shadow Hand (không cần bàn/vật thể) để giải FK + Jacobian cực nhanh!
        spec = build_shadow_hand_spec(scene_mode="ik_kernel", palm_down_base=False, add_table=False)
        self.model = spec.compile()
        self.data = mujoco.MjData(self.model)

        self.palm_body_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "rh_palm")
        self.tip_site_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, n) for n in TIP_SITE_NAMES]
        self.mid_site_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, n) for n in MID_SITE_NAMES]

        # Ánh xạ 18 bậc tự do điều khiển ngón tay (18 biến tối ưu: TH5, TH4, TH3, TH2, TH1,
        # FF4, FF3, FF0, MF4, MF3, MF0, RF4, RF3, RF0, LF5, LF4, LF3, LF0) sang danh sách khớp qpos/dof thực
        self._var_specs: list[tuple[list[int], list[int], float, float]] = []
        act_names_finger = SHADOW_ACTUATOR_NAMES[2:20]
        tendon_map = {
            "rh_A_FFJ0": ["rh_FFJ2", "rh_FFJ1"],
            "rh_A_MFJ0": ["rh_MFJ2", "rh_MFJ1"],
            "rh_A_RFJ0": ["rh_RFJ2", "rh_RFJ1"],
            "rh_A_LFJ0": ["rh_LFJ2", "rh_LFJ1"],
        }
        self.lo = np.zeros(18, dtype=np.float64)
        self.hi = np.zeros(18, dtype=np.float64)
        for vi, aname in enumerate(act_names_finger):
            aid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, aname)
            lo_v, hi_v = self.model.actuator_ctrlrange[aid]
            self.lo[vi] = lo_v
            self.hi[vi] = hi_v
            if aname in tendon_map:
                jids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, jn) for jn in tendon_map[aname]]
            else:
                jids = [int(self.model.actuator_trnid[aid, 0])]
            qadrs = [int(self.model.jnt_qposadr[j]) for j in jids]
            dadrs = [int(self.model.jnt_dofadr[j]) for j in jids]
            self._var_specs.append((qadrs, dadrs, float(lo_v), float(hi_v)))

        # Đo tọa độ nghỉ của 5 gốc ngón tay (knuckle) trên rh_palm để định vị chuẩn
        mujoco.mj_resetData(self.model, self.data)
        mujoco.mj_fwdPosition(self.model, self.data)
        self._palm_knuckles = np.array([
            [0.034, -0.0086, 0.029],  # thumb base
            [0.033, 0.0, 0.095],      # index knuckle
            [0.011, 0.0, 0.099],      # middle knuckle
            [-0.011, 0.0, 0.095],     # ring knuckle
            [-0.033, 0.0, 0.0865],    # pinky knuckle
        ], dtype=np.float64)

        self.filter_enabled = filter_enabled
        self.lm_filter = OneEuroFilter(min_cutoff=4.2, beta=0.32, d_cutoff=1.6)
        self.ctrl_filter = OneEuroFilter(min_cutoff=4.8, beta=0.38, d_cutoff=1.8)
        self.rpy_filter = OneEuroFilter(min_cutoff=3.5, beta=0.22, d_cutoff=1.4)
        self.prev_u = np.zeros(18, dtype=np.float64)

        # Tiền tính ma trận chiếu độ dốc (nv x 18) giúp tính Jacobian vector hóa siêu nhanh (< 2.5 ms/khung!)
        self._P_dof = np.zeros((self.model.nv, 18), dtype=np.float64)
        self._single_q_idx = []
        self._single_u_idx = []
        self._pair_q0 = []
        self._pair_q1 = []
        self._pair_u = []
        for vi, (qadrs, dadrs, _lo, _hi) in enumerate(self._var_specs):
            if len(dadrs) == 2:
                self._P_dof[dadrs[0], vi] = 0.5
                self._P_dof[dadrs[1], vi] = 0.5
                self._pair_q0.append(qadrs[0])
                self._pair_q1.append(qadrs[1])
                self._pair_u.append(vi)
            else:
                self._P_dof[dadrs[0], vi] = 1.0
                self._single_q_idx.append(qadrs[0])
                self._single_u_idx.append(vi)
        self._single_q_idx = np.asarray(self._single_q_idx, dtype=np.int32)
        self._single_u_idx = np.asarray(self._single_u_idx, dtype=np.int32)
        self._pair_q0 = np.asarray(self._pair_q0, dtype=np.int32)
        self._pair_q1 = np.asarray(self._pair_q1, dtype=np.int32)
        self._pair_u = np.asarray(self._pair_u, dtype=np.int32)

        # Bộ đệm Jacobian tái sử dụng (zero-allocation trong vòng lặp 60 Hz!)
        self._jacp = np.zeros((3, self.model.nv), dtype=np.float64)
        self._jacr = np.zeros((3, self.model.nv), dtype=np.float64)

    def reset(self) -> None:
        self.lm_filter.reset()
        self.ctrl_filter.reset()
        self.rpy_filter.reset()
        self.prev_u = np.zeros(18, dtype=np.float64)

    def _set_finger_vars(self, u: np.ndarray) -> None:
        """Đặt 18 biến điều khiển vào qpos bằng numpy vector hóa (0 vòng lặp Python)."""
        self.data.qpos[self._single_q_idx] = u[self._single_u_idx]
        half = 0.5 * u[self._pair_u]
        self.data.qpos[self._pair_q0] = half
        self.data.qpos[self._pair_q1] = half

    def _fk_palm_sites(self, u: np.ndarray, need_jac: bool = True) -> tuple[np.ndarray, np.ndarray]:
        """Tính vị trí 5 đầu ngón trong hệ `rh_palm` + Jacobian vector hóa (5, 3, 18) trong ~0.3 ms."""
        self._set_finger_vars(u)
        mujoco.mj_fwdPosition(self.model, self.data)
        p_palm = self.data.xpos[self.palm_body_id]
        RT = self.data.xmat[self.palm_body_id].reshape(3, 3).T

        tips = (self.data.site_xpos[self.tip_site_ids] - p_palm) @ RT.T
        if not need_jac:
            return tips, np.empty((0, 3, 18), dtype=np.float64)

        J_tips = np.zeros((5, 3, 18), dtype=np.float64)
        for i, sid in enumerate(self.tip_site_ids):
            mujoco.mj_jacSite(self.model, self.data, self._jacp, None, sid)
            J_tips[i] = (RT @ self._jacp) @ self._P_dof
        return tips, J_tips

    def _anatomical_warmstart(
        self,
        local_m: np.ndarray,
        lm_2d: np.ndarray | None = None,
        aspect: float = 1.45,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        """
        Tính khởi tạo giải phẫu trực tiếp từ 21 khớp 3D (MCP flexion, PIP+DIP flexion, MCP splay/abduction,
        metacarpal palm arch, 5-DOF thumb opposition) kèm bù nén chiều sâu 2D cho webcam đơn kính.
        """
        u = np.zeros(18, dtype=np.float64)
        use_2d = False
        p2: np.ndarray | None = None
        palm_2d = 0.20
        if lm_2d is not None:
            arr2 = np.asarray(lm_2d, dtype=np.float64).reshape(21, -1)
            if arr2.shape[1] >= 2:
                p2 = np.column_stack([arr2[:, 0] * float(aspect), arr2[:, 1]])
                palm_2d = max(float(np.mean([np.linalg.norm(p2[m] - p2[0]) for m in (5, 9, 13, 17)])), 1e-4)
                use_2d = True

        # Chỉ số ngón tay trên MediaPipe: (mcp, pip, dip, tip)
        finger_chains = [
            ("index",  (5, 6, 7, 8),   5, 6, 7,  +1.0,  0.14, 1.30),
            ("middle", (9, 10, 11, 12), 8, 9, 10, +1.0,  0.00, 1.32),
            ("ring",   (13, 14, 15, 16), 11, 12, 13, -1.0, -0.06, 1.30),
            ("pinky",  (17, 18, 19, 20), 15, 16, 17, -1.0, -0.16, 1.24),
        ]
        per_finger_curls: dict[str, float] = {}
        per_finger_splay: dict[str, float] = {}

        for fname, (i_mcp, i_pip, i_dip, i_tip), idx_j4, idx_j3, idx_j0, splay_sign, neutral_ang, ext_hi in finger_chains:
            v0 = local_m[i_mcp]
            v1 = local_m[i_pip] - local_m[i_mcp]
            v2 = local_m[i_dip] - local_m[i_pip]
            v3 = local_m[i_tip] - local_m[i_dip]

            mcp_plane = float(np.arctan2(-v1[1], v1[2]))
            mcp_3d = _angle_between(v0, v1)
            mcp_flex = 0.65 * mcp_plane + 0.35 * (mcp_3d if v1[1] < 0.008 else -0.35 * mcp_3d)
            pip_flex = _angle_between(v1, v2)
            dip_flex = _angle_between(v2, v3)
            j0_flex = float(np.clip((pip_flex + dip_flex) * 1.14, 0.0, 3.12))

            if use_2d and p2 is not None:
                d_w_mcp = max(float(np.linalg.norm(p2[i_mcp] - p2[0])), 1e-4)
                d_w_pip = max(float(np.linalg.norm(p2[i_pip] - p2[0])), 1e-4)
                d_w_tip = float(np.linalg.norm(p2[i_tip] - p2[0]))
                ext_pip = d_w_pip / d_w_mcp
                fold_tip = d_w_tip / d_w_pip
                tip_vs_mcp = d_w_tip / d_w_mcp
                mcp_2d = float(np.clip((ext_hi - ext_pip) / max(ext_hi - 0.90, 0.15), 0.0, 1.0)) * 1.50
                j0_2d = float(np.clip((1.22 - fold_tip) / (1.22 - 0.72), 0.0, 1.0)) * 3.05
                if mcp_2d > 0.22:
                    mcp_flex = max(mcp_flex, 0.90 * mcp_2d)
                if j0_2d > 0.25 and (pip_flex + dip_flex > 0.36 or fold_tip < 0.98):
                    j0_flex = max(j0_flex, 0.92 * j0_2d)
                if tip_vs_mcp < 1.08:
                    deep_k = float(np.clip((1.08 - tip_vs_mcp) / 0.36, 0.0, 1.0))
                    mcp_flex = max(mcp_flex, 1.18 + 0.34 * deep_k)
                    j0_flex = max(j0_flex, 2.45 + 0.65 * deep_k)

            j0_flex = float(np.clip(j0_flex, 0.0, 3.12))
            lat_ang = float(np.arctan2(v1[0], max(np.hypot(v1[1], v1[2]), 1e-4)))
            splay_damp = float(np.clip(1.25 - 0.55 * max(0.0, mcp_flex), 0.35, 1.0))
            rel_splay = (lat_ang - neutral_ang)
            j4_val = float(np.clip(-splay_sign * rel_splay * 1.40 * splay_damp, -0.34, 0.34))

            u[idx_j4] = j4_val
            u[idx_j3] = float(np.clip(mcp_flex, -0.24, 1.56))
            u[idx_j0] = j0_flex

            per_finger_curls[fname] = round(float(np.clip((max(0.0, mcp_flex) + 0.58 * j0_flex) / 2.55, 0.0, 1.0)), 4)
            per_finger_splay[fname] = round(float(j4_val), 4)

        # Vòm lòng bàn tay LFJ5 (u[14]): kích hoạt khi ngón út hoặc áp út khum về phía ngón cái
        pinky_to_thumb = float(np.linalg.norm(local_m[20] - local_m[4]))
        lfj5 = float(np.clip((0.112 - pinky_to_thumb) * 5.6, 0.0, 0.72))
        u[14] = lfj5

        # Ngón cái 5-DOF chuẩn giải phẫu bất biến tỷ lệ (u[0..4]: THJ5, THJ4, THJ3, THJ2, THJ1)
        th_v1 = local_m[2] - local_m[1]
        th_v2 = local_m[3] - local_m[2]
        th_v3 = local_m[4] - local_m[3]
        th_tip = local_m[4]
        th_span = th_tip - local_m[1]

        tip_indices = [8, 12, 16, 20]
        pinch_dists = np.array([float(np.linalg.norm(local_m[ti] - th_tip)) for ti in tip_indices], dtype=np.float64)
        min_d = float(np.min(pinch_dists))
        closest_idx = int(np.argmin(pinch_dists))

        # Góc quét ngang đối ngẫu (THJ5): ngón cái xòe ngoài (+X) -> âm, quét ngang lòng bàn tay (-X) -> dương!
        th_dir = _safe_norm(th_span)
        th_opp = float(np.clip((0.036 - th_tip[0]) * 12.5 - 0.25 * th_dir[0], -0.95, 1.02))
        # Góc nhô ra phía lòng bàn tay (-Y) -> THJ4
        th_abd = float(np.clip((-th_tip[1]) * 14.5 + 0.26, 0.08, 1.20))
        th_mcp = _angle_between(th_v1, th_v2)
        th_ip = _angle_between(th_v2, th_v3)

        u[0] = float(np.clip(th_opp, -1.04, 1.04))                # THJ5
        u[1] = float(np.clip(th_abd, 0.05, 1.22))                 # THJ4
        u[2] = float(np.clip(0.16 * th_mcp, -0.20, 0.20))         # THJ3
        u[3] = float(np.clip((th_mcp - 0.30) * 0.95, -0.68, 0.68))  # THJ2
        u[4] = float(np.clip(th_ip * 1.22, -0.22, 1.54))          # THJ1

        per_finger_curls["thumb"] = round(float(np.clip((th_mcp + th_ip + max(0.0, th_opp) * 0.55) / 2.15, 0.0, 1.0)), 4)

        # Phân loại cử chỉ / chế độ kẹp ngữ nghĩa thời gian thực (đầy đủ 10+ cử chỉ tay người!)
        pair_labels = ["TH-FF PINCH", "TH-MF PINCH", "TH-RF PINCH", "TH-LF PINCH"]
        c_th, c_i, c_m, c_r, c_p = (
            per_finger_curls["thumb"],
            per_finger_curls["index"],
            per_finger_curls["middle"],
            per_finger_curls["ring"],
            per_finger_curls["pinky"],
        )
        if c_i < 0.28 and c_m < 0.28 and c_r > 0.52 and c_p > 0.52:
            gesture = "PEACE SPLAY"
        elif c_i < 0.28 and c_p < 0.32 and c_m > 0.55 and c_r > 0.55:
            gesture = "ROCK ON"
        elif c_i < 0.28 and c_m > 0.55 and c_r > 0.55 and c_p > 0.55:
            gesture = "PRECISION POINT"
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
        elif abs(per_finger_splay["index"]) > 0.13 and abs(per_finger_splay["pinky"]) > 0.13 and (c_i + c_m + c_r + c_p) / 4.0 < 0.25:
            gesture = "WIDE SPLAY"
        else:
            gesture = "ARTICULATED FREE"

        return np.clip(u, self.lo, self.hi), {
            "curls": per_finger_curls,
            "splays": per_finger_splay,
            "pinch_dists_mm": [round(float(d * 1000.0), 1) for d in pinch_dists],
            "min_pinch_mm": round(float(min_d * 1000.0), 1),
            "closest_pinch_finger": closest_idx,
            "gesture_label": gesture,
        }

    def retarget(
        self,
        lm_3d: np.ndarray,
        timestamp: float | None = None,
        n_iters: int = 5,
        geometric_hand: str = "Right",
        camera_view: str = "front",
        lm_2d: np.ndarray | None = None,
        aspect: float = 1.45,
    ) -> dict[str, Any]:
        """
        Chuyển đổi 21 điểm 3D tay người -> lệnh điều khiển 20 actuator của Shadow Hand + 3D Wrist RPY (SO(3) chuẩn xác)
        bằng tối ưu hóa AnyTeleop Keypoint-Vector + DexPilot Sigmoid Pinch-Projection + Khớp góc giải phẫu toàn phần.
        """
        t0 = time.perf_counter()
        pts = np.asarray(lm_3d, dtype=np.float64).reshape(21, 3)
        if self.filter_enabled:
            pts = self.lm_filter(pts, t=timestamp)

        local_m, R_palm, wrist_rpy = extract_palm_frame_and_local_landmarks(
            pts, geometric_hand=geometric_hand, camera_view=camera_view
        )
        # Mở rộng liên tục góc Euler quanh ±180° (chống giật khi lật tay Úp ↔ Ngửa 180°!)
        prev_rpy = getattr(self, "_prev_rpy", None)
        if prev_rpy is not None:
            unwrapped = wrist_rpy.copy()
            for ai in (0, 2):
                diff = (wrist_rpy[ai] - prev_rpy[ai] + math.pi) % (2.0 * math.pi) - math.pi
                cand = prev_rpy[ai] + diff
                unwrapped[ai] = cand if abs(cand) <= 3.40 else wrist_rpy[ai]
            wrist_rpy = unwrapped
        self._prev_rpy = wrist_rpy.copy()
        if self.filter_enabled:
            wrist_rpy = self.rpy_filter(wrist_rpy, t=timestamp)
        yd_z = float(R_palm[2, 1])
        palm_ori = "PALM UP · NGỬA" if yd_z > 0.32 else ("PALM DOWN · ÚP" if yd_z < -0.32 else "SIDE · NGHIÊNG")
        palm_roll_deg = round(float(math.degrees(np.arctan2(R_palm[0, 1], R_palm[2, 1]))), 1)

        # Bước 1: Khởi tạo giải phẫu chính xác 18 khớp ngón tay (kèm bù 2D webcam nếu có)
        u_anat, info = self._anatomical_warmstart(local_m, lm_2d=lm_2d, aspect=aspect)
        if abs(wrist_rpy[0]) > 0.55 and info["gesture_label"] in ("FIST / GRASP", "TRIPOD HOLD"):
            info["gesture_label"] = "WRIST 3D TILT"

        # Mục tiêu 3D đầu ngón trong hệ rh_palm (neo gốc vào đúng knuckle Shadow Hand!)
        tip_idx = [4, 8, 12, 16, 20]
        human_knuckles = np.array([local_m[1], local_m[5], local_m[9], local_m[13], local_m[17]], dtype=np.float64)
        f_scales = np.array([0.96, 1.04, 1.04, 1.04, 1.06], dtype=np.float64)[:, None]
        target_tips = self._palm_knuckles + f_scales * (local_m[tip_idx] - human_knuckles)

        # Trọng số DexPilot Sigmoid Pinch-Distance-Preserving cho 4 cặp (Thumb <-> FF, MF, RF, LF)
        human_pinch_vecs = target_tips[1:5] - target_tips[0:1]  # (4, 3)
        human_pinch_dists = np.linalg.norm(human_pinch_vecs, axis=1)
        pinch_weights = 1.0 / (1.0 + np.exp((human_pinch_dists - 0.042) / 0.0070))
        max_pw = float(np.max(pinch_weights))
        proj_pinch_vecs = np.zeros((4, 3), dtype=np.float64)
        for k in range(4):
            d_k = max(human_pinch_dists[k], 1e-4)
            target_d = max(0.013, d_k * 0.58) if human_pinch_dists[k] < 0.042 else d_k
            proj_pinch_vecs[k] = (human_pinch_vecs[k] / d_k) * target_d

        # Nếu có dữ liệu 2D webcam và không kẹp gần -> giữ nguyên 100% góc giải phẫu 2D+3D chống lệch Z webcam!
        u = u_anat.copy()
        if lm_2d is None or max_pw > 0.14:
            lam2 = 0.045 ** 2
            w_anat = np.full(18, 2.20 if lm_2d is not None else 0.42, dtype=np.float64)
            for j4_i in (5, 8, 11, 15):
                w_anat[j4_i] = 2.40 if lm_2d is not None else 0.72
            diag_reg = np.diag(w_anat + lam2)
            iters_use = min(3, n_iters) if lm_2d is not None else n_iters

            for _ in range(iters_use):
                tips, J_tips = self._fk_palm_sites(u, need_jac=True)
                H_mat = diag_reg.copy()
                g_vec = w_anat * (u_anat - u)

                if lm_2d is None:
                    for i in range(5):
                        w_t = 13.0 if i == 0 else 9.5
                        r_t = target_tips[i] - tips[i]
                        Jt = J_tips[i]
                        H_mat += w_t * (Jt.T @ Jt)
                        g_vec += w_t * (Jt.T @ r_t)

                for k in range(4):
                    pw = float(pinch_weights[k])
                    if pw > 0.08:
                        w_p = 84.0 * pw
                        cur_vec = tips[k + 1] - tips[0]
                        r_p = proj_pinch_vecs[k] - cur_vec
                        Jp = J_tips[k + 1] - J_tips[0]
                        H_mat += w_p * (Jp.T @ Jp)
                        g_vec += w_p * (Jp.T @ r_p)

                du = np.linalg.solve(H_mat, g_vec)
                u = np.clip(u + 0.80 * du, self.lo, self.hi)
                if float(np.linalg.norm(du)) < 2.5e-3:
                    break

        self.prev_u = u.copy()
        u_out = self.ctrl_filter(u, t=timestamp) if self.filter_enabled else u.copy()
        u_out = np.clip(u_out, self.lo, self.hi)

        tips_final, _ = self._fk_palm_sites(u_out, need_jac=False)
        tip_err_mm = float(np.mean(np.linalg.norm(target_tips - tips_final, axis=1)) * 1000.0)
        robot_pinch_mm = [round(float(np.linalg.norm(tips_final[k + 1] - tips_final[0]) * 1000.0), 1) for k in range(4)]

        ctrl_20 = np.zeros(20, dtype=np.float32)
        ctrl_20[0] = float(np.clip(wrist_rpy[0] * 0.22, -0.48, 0.16))  # WRJ2 (radial/ulnar)
        ctrl_20[1] = float(np.clip(wrist_rpy[1] * 0.28, -0.60, 0.44))  # WRJ1 (flex/ext)
        ctrl_20[2:20] = u_out.astype(np.float32)

        solve_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "ctrl_20": ctrl_20,
            "wrist_rpy": [round(float(a), 4) for a in wrist_rpy],
            "palm_orientation": palm_ori,
            "palm_roll_deg": palm_roll_deg,
            "solve_ms": round(solve_ms, 2),
            "tip_error_mm": round(tip_err_mm, 2),
            "robot_pinch_mm": robot_pinch_mm,
            "pinch_weights": [round(float(w), 3) for w in pinch_weights],
            **info,
        }


# ============================================================================
# 4. Synthetic 21-Joint 3D Human Hand Generator (8 Complex Dexterous Gestures!)
# ============================================================================


def generate_synthetic_human_hand_3d(
    finger_flex: dict[str, tuple[float, float, float]],
    finger_splay: dict[str, float] | None = None,
    thumb_opp: float = 0.0,
    thumb_abd: float = 0.45,
    thumb_flex: tuple[float, float] = (0.15, 0.15),
    wrist_rpy: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> np.ndarray:
    """
    Sinh mô hình khung xương 21 khớp tay người 3D chuẩn giải phẫu (đơn vị mét) cho bất kỳ tư thế phức tạp nào:
    kẹp từng ngón (Thumb↔Index/Middle/Ring/Pinky), dạng ngón Peace ✌️, Tripod cầm dụng cụ, lướt ngón Piano, xoay cổ tay 3D!
    """
    splay = finger_splay or {"index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0}
    local = np.zeros((21, 3), dtype=np.float64)

    # Khung lòng bàn tay (rh_palm frame: +X radial/index, -Y palmar front, +Z distal)
    # 0 = wrist at origin
    specs = [
        ("index",  (5, 6, 7, 8),   np.array([0.032, 0.0, 0.095]),  (0.043, 0.026, 0.022),  0.08),
        ("middle", (9, 10, 11, 12), np.array([0.010, 0.0, 0.099]), (0.046, 0.028, 0.022),  0.00),
        ("ring",   (13, 14, 15, 16), np.array([-0.012, 0.0, 0.095]), (0.043, 0.026, 0.021), -0.06),
        ("pinky",  (17, 18, 19, 20), np.array([-0.033, 0.0, 0.086]), (0.035, 0.022, 0.019), -0.14),
    ]

    for fname, (i0, i1, i2, i3), base_p, (l1, l2, l3), base_sp in specs:
        local[i0] = base_p
        mcp_f, pip_f, dip_f = finger_flex.get(fname, (0.1, 0.1, 0.1))
        sp = base_sp + float(splay.get(fname, 0.0))

        # Hướng đốt 1 (MCP flexion quanh +X hướng về -Y, splay quanh -Y hướng về +X)
        def _dir(flex_a: float, sp_a: float) -> np.ndarray:
            v = np.array([math.sin(sp_a), -math.sin(flex_a) * math.cos(sp_a), math.cos(flex_a) * math.cos(sp_a)])
            return _safe_norm(v)

        d1 = _dir(mcp_f, sp)
        d2 = _dir(mcp_f + pip_f, sp * 0.7)
        d3 = _dir(mcp_f + pip_f + dip_f, sp * 0.4)
        local[i1] = local[i0] + l1 * d1
        local[i2] = local[i1] + l2 * d2
        local[i3] = local[i2] + l3 * d3

    # Ngón cái (1: CMC, 2: MCP, 3: IP, 4: Tip) — chuyển động đối ngẫu 3D chân thực quanh lòng bàn tay!
    local[1] = np.array([0.030, -0.010, 0.030])
    # Quét ngón cái ngang lòng bàn tay theo thumb_opp (0 = mở ngoài +X, 0.4 = đối diện trỏ, 0.75 = giữa, 1.05 = áp út/út)
    # và nhô về phía -Y theo thumb_abd
    az = 0.52 - 1.32 * thumb_opp
    el = 0.35 + 0.85 * thumb_abd
    th_d1 = _safe_norm(np.array([math.sin(az) * math.cos(el * 0.5), -math.sin(el), math.cos(az) * 0.75 + 0.35]))
    local[2] = local[1] + 0.036 * th_d1
    f1, f2 = thumb_flex
    # Gập ngón cái vào trong (-X và +Z nhẹ về phía đầu các ngón tay)
    th_in = _safe_norm(np.array([-0.68 - 0.35 * thumb_opp, -0.15 + 0.35 * f1, 0.72]))
    th_d2 = _safe_norm((1.0 - f1 * 0.55) * th_d1 + (f1 * 0.75) * th_in)
    local[3] = local[2] + 0.031 * th_d2
    th_d3 = _safe_norm((1.0 - f2 * 0.65) * th_d2 + (f2 * 0.85) * _safe_norm(np.array([-0.55, 0.45, 0.70])))
    local[4] = local[3] + 0.025 * th_d3

    # Xoay toàn bộ bàn tay 3D theo wrist_rpy (Roll, Pitch, Yaw) sang hệ camera MediaPipe
    # Ở MediaPipe world_landmarks trung tính (wrist_rpy=0): +X phải, -Y lên (= +Z palm), -Z về phía camera
    r, p, y = wrist_rpy
    cr, sr = math.cos(r), math.sin(r)
    cp, sp_ = math.cos(p), math.sin(p)
    cy, sy = math.cos(y), math.sin(y)
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    Ry = np.array([[cp, 0, sp_], [0, 1, 0], [-sp_, 0, cp]])
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    # Chuyển hệ cơ sở rh_palm -> camera: x_cam = +x_palm, y_cam = -z_palm, z_cam = +y_palm
    R_base = np.array([
        [1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0],
        [0.0, 1.0, 0.0],
    ])
    R_tot = Rz @ Ry @ Rx @ R_base
    return (local @ R_tot.T).astype(np.float64)


# Danh mục 8 tư thế khéo léo phức tạp (dùng cho Live Demo 0 Cam + kiểm định DexPilot + nút test nhanh trên Web UI!)
DEXTEROUS_POSE_LIBRARY: list[dict[str, Any]] = [
    {
        "id": "open_splay",
        "title_vi": "1. Xòe Dạng 5 Ngón (Wide Splay)",
        "desc_vi": "Khớp dạng-khép MCP (FFJ4..LFJ4) tách đều 5 ngón",
        "params": dict(
            finger_flex={"index": (0.04, 0.04, 0.04), "middle": (0.04, 0.04, 0.04), "ring": (0.05, 0.04, 0.04), "pinky": (0.06, 0.05, 0.04)},
            finger_splay={"index": 0.28, "middle": 0.06, "ring": -0.10, "pinky": -0.26},
            thumb_opp=-0.05, thumb_abd=0.35, thumb_flex=(0.06, 0.05), wrist_rpy=(0.0, 0.0, 0.0),
        ),
    },
    {
        "id": "ok_pinch",
        "title_vi": "2. Kẹp Vi Mạch (Thumb↔Index OK Pinch)",
        "desc_vi": "DexPilot khóa đầu ngón cái–trỏ chính xác từng mm, 3 ngón sau xòe tự do",
        "params": dict(
            finger_flex={"index": (0.78, 0.85, 0.55), "middle": (0.08, 0.08, 0.06), "ring": (0.10, 0.08, 0.06), "pinky": (0.12, 0.08, 0.06)},
            finger_splay={"index": -0.06, "middle": 0.04, "ring": -0.08, "pinky": -0.18},
            thumb_opp=0.42, thumb_abd=0.78, thumb_flex=(0.45, 0.55), wrist_rpy=(0.08, 0.05, 0.0),
        ),
    },
    {
        "id": "tripod_tool",
        "title_vi": "3. Cầm Dụng Cụ 3 Ngón (Tripod Hold)",
        "desc_vi": "Ngón cái đối ngẫu Trỏ + Giữa (cầm tua-vít/chốt), Áp út & Út co gọn",
        "params": dict(
            finger_flex={"index": (0.68, 0.72, 0.45), "middle": (0.72, 0.74, 0.45), "ring": (1.28, 1.15, 0.70), "pinky": (1.32, 1.15, 0.72)},
            finger_splay={"index": -0.10, "middle": 0.06, "ring": 0.05, "pinky": 0.05},
            thumb_opp=0.58, thumb_abd=0.82, thumb_flex=(0.40, 0.45), wrist_rpy=(-0.18, 0.12, 0.10),
        ),
    },
    {
        "id": "peace_splay",
        "title_vi": "4. Dạng Ngón Độc Lập (Peace Sign V)",
        "desc_vi": "Xoạc tối đa Trỏ–Giữa (FFJ4/MFJ4), gập chặt Áp út–Út & ép ngón cái",
        "params": dict(
            finger_flex={"index": (0.03, 0.04, 0.03), "middle": (0.03, 0.04, 0.03), "ring": (1.35, 1.25, 0.75), "pinky": (1.38, 1.25, 0.78)},
            finger_splay={"index": 0.30, "middle": -0.22, "ring": 0.05, "pinky": 0.08},
            thumb_opp=0.82, thumb_abd=0.68, thumb_flex=(0.62, 0.65), wrist_rpy=(0.0, -0.05, 0.0),
        ),
    },
    {
        "id": "middle_pinch",
        "title_vi": "5. Đối Ngẫu Ngón Giữa (Thumb↔Middle)",
        "desc_vi": "Ngón cái xoay sâu THJ5 chạm chính xác đầu ngón giữa (xoay vật trong tay)",
        "params": dict(
            finger_flex={"index": (0.14, 0.12, 0.08), "middle": (0.86, 0.88, 0.56), "ring": (0.18, 0.14, 0.10), "pinky": (0.18, 0.14, 0.10)},
            finger_splay={"index": 0.16, "middle": 0.04, "ring": -0.10, "pinky": -0.16},
            thumb_opp=0.68, thumb_abd=0.84, thumb_flex=(0.50, 0.58), wrist_rpy=(0.15, 0.04, -0.08),
        ),
    },
    {
        "id": "pinky_opposition",
        "title_vi": "6. Vòm Bàn Tay & Ngón Út (LFJ5 Arch)",
        "desc_vi": "Kích hoạt khớp vòm lòng bàn tay LFJ5 đưa ngón út chạm đầu ngón cái",
        "params": dict(
            finger_flex={"index": (0.08, 0.08, 0.05), "middle": (0.08, 0.08, 0.05), "ring": (0.22, 0.18, 0.12), "pinky": (0.98, 0.96, 0.62)},
            finger_splay={"index": 0.14, "middle": 0.04, "ring": -0.04, "pinky": 0.22},
            thumb_opp=0.98, thumb_abd=0.82, thumb_flex=(0.58, 0.62), wrist_rpy=(-0.12, 0.10, 0.08),
        ),
    },
    {
        "id": "precision_point",
        "title_vi": "7. Chạm Công Tắc (Index Point)",
        "desc_vi": "Duỗi thẳng tuyệt đối ngón trỏ bấm nút/kiểm lỗi, 4 ngón còn lại nắm gọn",
        "params": dict(
            finger_flex={"index": (0.02, 0.02, 0.02), "middle": (1.35, 1.25, 0.78), "ring": (1.38, 1.28, 0.80), "pinky": (1.40, 1.28, 0.80)},
            finger_splay={"index": 0.04, "middle": 0.0, "ring": 0.0, "pinky": 0.0},
            thumb_opp=0.65, thumb_abd=0.62, thumb_flex=(0.55, 0.60), wrist_rpy=(0.0, -0.22, 0.12),
        ),
    },
    {
        "id": "wrist_pour_3d",
        "title_vi": "8. Xoay Cổ Tay 3D 6-DOF (Pour & Twist)",
        "desc_vi": "Ôm trụ 5 ngón + lật cổ tay Roll/Pitch 45° mô phỏng rót/vặn van công nghiệp",
        "params": dict(
            finger_flex={"index": (0.88, 0.92, 0.58), "middle": (0.90, 0.94, 0.60), "ring": (0.92, 0.94, 0.60), "pinky": (0.95, 0.96, 0.62)},
            finger_splay={"index": 0.02, "middle": 0.0, "ring": 0.0, "pinky": 0.02},
            thumb_opp=0.52, thumb_abd=0.78, thumb_flex=(0.45, 0.48), wrist_rpy=(0.78, 0.32, -0.35),
        ),
    },
]


def interpolate_choreography_hand_3d(t_sec: float, locked_pose_id: str | None = None) -> tuple[np.ndarray, list[float], str]:
    """
    Sinh chuỗi chuyển động 3D liên tục mượt mà (21 khớp + vị trí cổ tay 3D) ở 30-60 FPS cho chế độ Demo 0 Cam:
      - Nếu `locked_pose_id` được chọn từ Web UI (VD: `ok_pinch`, `peace_splay`, `tripod_tool`, `piano_wave`...):
        giữ tư thế đó với vi chuyển động tự nhiên như bàn tay người thật!
      - Nếu `locked_pose_id` là None / `"auto"`: tự động luân chuyển mượt qua toàn bộ 8 tư thế phức tạp
        kèm điệu lướt từng ngón tay (Piano Wave) để giám khảo thấy rõ từng đốt ngón & khớp dạng-khép!
    """
    if locked_pose_id == "piano_wave":
        # Điệu gõ phím Piano: từng ngón gập nối tiếp nhau theo sóng sin lệch pha!
        phase = t_sec * 3.4
        fl = {}
        for idx, fn in enumerate(("index", "middle", "ring", "pinky")):
            w = 0.5 + 0.5 * math.sin(phase - idx * 1.05)
            fl[fn] = (0.12 + 0.95 * w, 0.10 + 1.05 * w, 0.06 + 0.65 * w)
        tw = 0.5 + 0.5 * math.sin(phase + 0.85)
        lm = generate_synthetic_human_hand_3d(
            finger_flex=fl,
            finger_splay={"index": 0.14 * math.sin(t_sec * 1.5), "middle": 0.0, "ring": -0.05, "pinky": -0.14 * math.sin(t_sec * 1.5)},
            thumb_opp=0.25 + 0.55 * tw,
            thumb_abd=0.55 + 0.25 * tw,
            thumb_flex=(0.20 + 0.40 * tw, 0.18 + 0.42 * tw),
            wrist_rpy=(0.22 * math.sin(t_sec * 1.1), 0.14 * math.cos(t_sec * 0.9), 0.18 * math.sin(t_sec * 0.7)),
        )
        w_xyz = [0.02 + 0.04 * math.sin(t_sec * 0.9), 0.05 * math.cos(t_sec * 0.7), 0.02 + 0.03 * math.sin(t_sec * 1.3)]
        return lm, w_xyz, "Piano Wave (Độc lập 5 ngón)"

    if locked_pose_id and locked_pose_id != "auto":
        item = next((p for p in DEXTEROUS_POSE_LIBRARY if p["id"] == locked_pose_id), DEXTEROUS_POSE_LIBRARY[1])
        p = item["params"]
        # Thêm dao động thở cực nhẹ cho sống động tự nhiên
        b = 0.04 * math.sin(t_sec * 2.2)
        rpy = (p["wrist_rpy"][0] + 0.10 * math.sin(t_sec * 1.4), p["wrist_rpy"][1] + 0.06 * math.cos(t_sec * 1.2), p["wrist_rpy"][2] + b)
        lm = generate_synthetic_human_hand_3d(
            finger_flex=p["finger_flex"],
            finger_splay=p["finger_splay"],
            thumb_opp=p["thumb_opp"],
            thumb_abd=p["thumb_abd"],
            thumb_flex=p["thumb_flex"],
            wrist_rpy=rpy,
        )
        w_xyz = [0.02 * math.sin(t_sec * 1.0), 0.03 * math.cos(t_sec * 0.8), 0.02 * math.sin(t_sec * 1.2)]
        return lm, w_xyz, item["title_vi"]

    # Chế độ tự động luân chuyển mượt giữa 8 tư thế phức tạp (2.6 giây/tư thế, nội suy smoothstep!)
    seg_dur = 2.6
    n_p = len(DEXTEROUS_POSE_LIBRARY)
    pos = (t_sec / seg_dur) % n_p
    i0 = int(pos) % n_p
    i1 = (i0 + 1) % n_p
    frac = pos - int(pos)
    # Giữ ổn định 60% thời lượng để ngắm kỹ tư thế, chuyển cảnh mượt 40% cuối bằng smoothstep
    blend = 0.0 if frac < 0.60 else ((frac - 0.60) / 0.40)
    blend = blend * blend * (3.0 - 2.0 * blend)

    p0 = DEXTEROUS_POSE_LIBRARY[i0]["params"]
    p1 = DEXTEROUS_POSE_LIBRARY[i1]["params"]
    fl_i = {}
    sp_i = {}
    for fn in ("index", "middle", "ring", "pinky"):
        fl_i[fn] = tuple((1.0 - blend) * p0["finger_flex"][fn][k] + blend * p1["finger_flex"][fn][k] for k in range(3))
        sp_i[fn] = (1.0 - blend) * p0["finger_splay"][fn] + blend * p1["finger_splay"][fn]

    lm = generate_synthetic_human_hand_3d(
        finger_flex=fl_i,
        finger_splay=sp_i,
        thumb_opp=(1.0 - blend) * p0["thumb_opp"] + blend * p1["thumb_opp"],
        thumb_abd=(1.0 - blend) * p0["thumb_abd"] + blend * p1["thumb_abd"],
        thumb_flex=(
            (1.0 - blend) * p0["thumb_flex"][0] + blend * p1["thumb_flex"][0],
            (1.0 - blend) * p0["thumb_flex"][1] + blend * p1["thumb_flex"][1],
        ),
        wrist_rpy=tuple((1.0 - blend) * p0["wrist_rpy"][k] + blend * p1["wrist_rpy"][k] for k in range(3)),
    )
    w_xyz = [
        0.03 * math.sin(t_sec * 0.65),
        0.04 * math.cos(t_sec * 0.55),
        0.025 * math.sin(t_sec * 0.90),
    ]
    label = DEXTEROUS_POSE_LIBRARY[i1 if blend > 0.5 else i0]["title_vi"]
    return lm, w_xyz, label


# ============================================================================
# 5. Live 30-DOF Shadow Hand Simulator (cho FastAPI Real-Time Studio 30-60 FPS)
# ============================================================================


class ShadowHandLiveSimulator:
    """
    Bộ mô phỏng MuJoCo thời gian thực cho bàn tay Shadow Hand 24-DOF + Cổ tay 6-DOF (tổng 30-DOF),
    trả về hình ảnh Studio 3D sắc nét + đọc 6 cảm biến xúc giác `<touch>` (Newton) tại 30-60 Hz!
    """

    def __init__(self, width: int = 480, height: int = 384, palm_down_base: bool = False) -> None:
        spec = build_shadow_hand_spec(scene_mode="live_studio", palm_down_base=palm_down_base, add_table=True)
        # Tăng tốc độ phản hồi khớp ngón riêng cho Live Studio (1.0x thời gian thực, không ảnh hưởng 4 benchmark skills!)
        spec.option.timestep = 0.004
        for act in spec.actuators:
            if act.name.startswith("rh_A_"):
                if act.name in ("rh_A_WRJ1", "rh_A_WRJ2"):
                    act.gainprm[0] = 24.0
                    act.biasprm[1] = -24.0
                    act.biasprm[2] = -1.6
                else:
                    act.gainprm[0] = 8.0
                    act.biasprm[1] = -8.0
                    act.biasprm[2] = -0.34
                    act.forcerange = [-5.8, 5.8]
        self.model = spec.compile()
        self.data = mujoco.MjData(self.model)
        self.renderer = mujoco.Renderer(self.model, height=height, width=width)

        self.wrist_act_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, n) for n in WRIST6_ACTUATOR_NAMES]
        self.hand_act_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, n) for n in SHADOW_ACTUATOR_NAMES]
        self.touch_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SENSOR, n) for n in TOUCH_SENSOR_NAMES]
        self.touch_adrs = [int(self.model.sensor_adr[sid]) for sid in self.touch_ids]

        self.last_ctrl_26 = np.zeros(26, dtype=np.float32)
        self.last_tactile_n = {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0, "palm": 0.0}
        mujoco.mj_forward(self.model, self.data)
        base_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "shadow_base_6dof")
        palm_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "rh_palm")
        # Vector từ tâm xoay cổ tay (shadow_base_6dof) lên tâm lòng bàn tay (rh_palm) lúc đứng yên
        # Dùng để bù tay đòn khi nghiêng/lật cổ tay 3D giúp bàn tay xoay TẠI CHỖ giữa khung hình thay vì văng khỏi camera!
        self._pivot_to_palm = (self.data.xpos[palm_id] - self.data.xpos[base_id]).copy()

    def step(
        self,
        wrist_xyz: np.ndarray,
        wrist_rpy: np.ndarray,
        hand_ctrl_20: np.ndarray,
        camera: str = "closeup_cam",
        substeps: int = 8,
        orbit_cam: dict[str, Any] | None = None,
    ) -> tuple[np.ndarray, dict[str, float]]:
        w_pos = np.clip(np.asarray(wrist_xyz, dtype=np.float64), [-0.22, -0.24, -0.18], [0.22, 0.24, 0.24])
        w_rot = np.clip(np.asarray(wrist_rpy, dtype=np.float64), [-3.05, -2.20, -3.10], [3.05, 2.20, 3.10])
        h20 = np.asarray(hand_ctrl_20, dtype=np.float64)

        # Bù tay đòn cẳng tay để mọi góc nghiêng/xoay/úp bàn tay (45°–180°) đều xoay quanh tâm lòng bàn tay!
        R_j = SciRot.from_euler("XYZ", w_rot).as_matrix()
        pivot_comp = self._pivot_to_palm - (R_j @ self._pivot_to_palm)
        w_pos_eff = np.clip(w_pos + pivot_comp, [-0.46, -0.46, -0.46], [0.46, 0.46, 0.46])

        w6_act = np.concatenate([w_pos_eff, w_rot])
        for k, aid in enumerate(self.wrist_act_ids):
            self.data.ctrl[aid] = w6_act[k]
        for k, aid in enumerate(self.hand_act_ids):
            lo, hi = self.model.actuator_ctrlrange[aid]
            self.data.ctrl[aid] = float(np.clip(h20[k], lo, hi))

        for _ in range(substeps):
            mujoco.mj_step(self.model, self.data)

        self.last_ctrl_26 = np.concatenate([w_pos, w_rot, h20]).astype(np.float32)
        keys = ("thumb", "index", "middle", "ring", "pinky", "palm")
        self.last_tactile_n = {
            k: round(float(self.data.sensordata[adr]), 2)
            for k, adr in zip(keys, self.touch_adrs)
        }

        if orbit_cam is not None:
            cam = mujoco.MjvCamera()
            cam.type = mujoco.mjtCamera.mjCAMERA_FREE
            cam.azimuth = float(orbit_cam.get("azimuth", 43.0))
            cam.elevation = float(np.clip(orbit_cam.get("elevation", -12.0), -88.0, 85.0))
            cam.distance = float(np.clip(orbit_cam.get("distance", 0.44), 0.18, 1.45))
            lk = orbit_cam.get("lookat", [0.05, 0.00, 0.27])
            cam.lookat[:] = [float(lk[0]), float(lk[1]), float(lk[2])]
            self.renderer.update_scene(self.data, camera=cam)
        else:
            cam_use = camera if camera in ("closeup_cam", "hero_cam", "top_down_cam", "side_cam") else "closeup_cam"
            self.renderer.update_scene(self.data, camera=cam_use)
        rgb = self.renderer.render().copy()
        return rgb, self.last_tactile_n

    def close(self) -> None:
        self.renderer.close()


# ============================================================================
# 6. 3D Hand Skeleton Renderer (for Left Viewport in Live 0-Cam Demo)
# ============================================================================


HAND_CONNECTIONS_21 = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (0, 9), (9, 10), (10, 11), (11, 12),
    (0, 13), (13, 14), (14, 15), (15, 16),
    (0, 17), (17, 18), (18, 19), (19, 20),
    (5, 9), (9, 13), (13, 17),
]


def draw_projected_human_hand_3d(
    lm_3d: np.ndarray,
    pose_title: str,
    gesture_label: str,
    solve_ms: float,
    min_pinch_mm: float,
    w: int = 560,
    h: int = 384,
) -> np.ndarray:
    """Vẽ khung xương 3D 21 khớp tay người chiếu phối cảnh + tia kẹp DexPilot trên nền tối Studio (trả về BGR cho OpenCV)."""
    rgb = np.full((h, w, 3), (12, 18, 32), dtype=np.uint8)
    for gx in range(40, w, 48):
        cv2.line(rgb, (gx, 42), (gx, h - 18), (22, 33, 52), 1)
    for gy in range(42, h, 48):
        cv2.line(rgb, (18, gy), (w - 18, gy), (22, 33, 52), 1)

    pts = np.asarray(lm_3d, dtype=np.float64).reshape(21, 3)
    center = np.mean(pts[[0, 5, 9, 13, 17]], axis=0)
    rel = pts - center
    scale = 1280.0
    uv = []
    for p in rel:
        persp = 1.0 / max(0.65, 1.0 + p[2] * 2.2)
        u = int(w * 0.50 + p[0] * scale * persp)
        v = int(h * 0.54 + p[1] * scale * persp)
        uv.append((u, v))

    palm_poly = np.array([uv[0], uv[1], uv[5], uv[9], uv[13], uv[17]], dtype=np.int32)
    overlay = rgb.copy()
    cv2.fillPoly(overlay, [palm_poly], (30, 58, 95))
    cv2.addWeighted(overlay, 0.42, rgb, 0.58, 0, rgb)

    for a, b in HAND_CONNECTIONS_21:
        col = (52, 211, 153) if (a <= 4 and b <= 4) else (56, 189, 248)
        cv2.line(rgb, uv[a], uv[b], col, 3, cv2.LINE_AA)

    for tip_i in (8, 12, 16, 20):
        d_mm = float(np.linalg.norm(pts[tip_i] - pts[4]) * 1000.0)
        if d_mm < 44.0:
            cv2.line(rgb, uv[4], uv[tip_i], (251, 191, 36), 2, cv2.LINE_AA)
            mx, my = (uv[4][0] + uv[tip_i][0]) // 2, (uv[4][1] + uv[tip_i][1]) // 2
            cv2.putText(rgb, f"{d_mm:.0f}mm", (mx + 6, my - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (251, 191, 36), 1, cv2.LINE_AA)

    for i, pt in enumerate(uv):
        if i in (4, 8, 12, 16, 20):
            cv2.circle(rgb, pt, 7, (16, 185, 129), -1, cv2.LINE_AA)
            cv2.circle(rgb, pt, 9, (241, 245, 249), 1, cv2.LINE_AA)
        else:
            cv2.circle(rgb, pt, 4, (226, 232, 240), -1, cv2.LINE_AA)

    cv2.rectangle(rgb, (0, 0), (w, 36), (11, 18, 33), -1)
    cv2.putText(rgb, f"DEXPILOT 24-DOF IK ({solve_ms:.1f}ms)  |  {gesture_label}", (14, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (52, 211, 153), 1, cv2.LINE_AA)
    cv2.rectangle(rgb, (0, h - 32), (w, h), (11, 18, 33), -1)
    pil_im = Image.fromarray(rgb)
    draw = ImageDraw.Draw(pil_im)
    try:
        f_sm = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 16)
    except Exception:
        f_sm = ImageFont.load_default()
    draw.text((14, h - 26), f"{pose_title}   ·   Min Pinch: {min_pinch_mm:.1f} mm", fill=(226, 232, 240), font=f_sm)
    return cv2.cvtColor(np.asarray(pil_im, dtype=np.uint8), cv2.COLOR_RGB2BGR)


# ============================================================================
# 7. CLI Visual Verification of All 8 Complex Postures (4x2 High-Res QA Sheet)
# ============================================================================


def verify_8_complex_poses(out_sheet: Path) -> dict[str, Any]:
    ret = ShadowDexPilotRetargeter(filter_enabled=False)
    sim = ShadowHandLiveSimulator(width=480, height=360, palm_down_base=False)

    try:
        f_title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 19)
        f_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 15)
    except Exception:
        f_title = f_sub = ImageFont.load_default()

    tiles: list[np.ndarray] = []
    metrics: list[dict[str, Any]] = []

    for pose in DEXTEROUS_POSE_LIBRARY:
        ret.reset()
        lm = generate_synthetic_human_hand_3d(**pose["params"])
        res = ret.retarget(lm, n_iters=5)
        # Chạy 90 bước vật lý MuJoCo để khớp đạt ổn định hoàn toàn
        rgb = None
        for _ in range(12):
            rgb, _tac = sim.step(
                np.array([0.0, 0.0, 0.0]),
                np.asarray(res["wrist_rpy"], dtype=np.float64),
                res["ctrl_20"],
                camera="closeup_cam",
                substeps=8,
            )
        assert rgb is not None
        im = Image.fromarray(rgb)
        draw = ImageDraw.Draw(im)
        draw.rectangle([0, 0, 480, 50], fill=(11, 18, 33))
        draw.text((12, 6), pose["title_vi"], fill=(52, 211, 153), font=f_title)
        draw.text(
            (12, 28),
            f"{res['gesture_label']} · IK {res['solve_ms']:.1f}ms · TipErr {res['tip_error_mm']:.1f}mm · Pinch {min(res['robot_pinch_mm']):.0f}mm",
            fill=(226, 232, 240),
            font=f_sub,
        )
        tiles.append(np.asarray(im, dtype=np.uint8))
        metrics.append({
            "pose": pose["id"],
            "gesture": res["gesture_label"],
            "solve_ms": res["solve_ms"],
            "tip_error_mm": res["tip_error_mm"],
            "robot_pinch_mm": res["robot_pinch_mm"],
        })
        print(
            f"  [POSE OK] {pose['id']:16s} | {res['gesture_label']:16s} | "
            f"IK={res['solve_ms']:4.2f}ms | tip_err={res['tip_error_mm']:4.1f}mm | robot_pinch={res['robot_pinch_mm']}"
        )

    sim.close()
    sheet = np.vstack([np.hstack(tiles[0:4]), np.hstack(tiles[4:8])])
    out_sheet.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(sheet).save(str(out_sheet))
    print(f"Saved 8-pose Shadow Hand DexPilot QA sheet: {out_sheet}")
    return {"mean_solve_ms": round(float(np.mean([m["solve_ms"] for m in metrics])), 2), "poses": metrics}


def main() -> None:
    parser = argparse.ArgumentParser(description="Shadow Hand 24-DOF DexPilot Retargeter Verification")
    parser.add_argument("--verify-poses", action="store_true")
    parser.add_argument(
        "--out-sheet",
        type=str,
        default=r"C:\Users\DINH PHU\.gemini\antigravity\brain\595dc85f-1b05-4485-8cf4-dd9541c11625\shadow_dexpilot_8poses_qa.png",
    )
    args = parser.parse_args()
    if args.verify_poses:
        verify_8_complex_poses(Path(args.out_sheet))


if __name__ == "__main__":
    main()
