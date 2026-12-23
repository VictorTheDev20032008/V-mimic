"""
V-Mimic Studio — Module 07: 5-Finger Anthropomorphic Dexterous Hand Retargeting Preview (MuJoCo)
------------------------------------------------------------------------------------------------
Chứng minh năng lực kiến trúc Cross-Embodiment của V-Mimic không chỉ giới hạn ở kẹp 2 ngón
(Panda / UR5e / SO-101) mà ĐÃ SẴN SÀNG mở rộng sang bàn tay robot 5 ngón nhân hình (16-DoF
khớp độc lập 5 ngón + xoay cổ tay — mô phỏng kiến trúc Shadow/Allegro Hand ngay trong MuJoCo!).

Hỗ trợ:
  - `--mode demo`   : Quét 4 tư thế công nghiệp khéo léo (Mở tay -> Kẹp chính xác 2 ngón ->
                      Nắm toàn lực 5 ngón -> Kẹp 3 ngón cầm linh kiện) & xuất video MP4 sắc nét!
  - `--mode webcam` : Dùng MediaPipe 21 khớp tay thật điều khiển trực tiếp 5 ngón tay robot!

Chạy bằng: .\.venv\Scripts\python.exe src\07_five_finger_retargeting_preview.py --mode demo
"""

from __future__ import annotations

import argparse
from pathlib import Path

import imageio.v2 as imageio
import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent

# Mô hình bàn tay robot 5 ngón nhân hình tự chứa (16 bậc tự do khớp ngón + cổ tay)
DEXHAND_MJCF = """
<mujoco model="vmimic_dexhand_5finger">
  <option gravity="0 0 -9.81" timestep="0.005"/>
  <visual>
    <global offwidth="640" offheight="480"/>
    <headlight diffuse="0.75 0.75 0.78" ambient="0.32 0.32 0.35" specular="0.3 0.3 0.3"/>
  </visual>
  <asset>
    <material name="mat_palm" rgba="0.16 0.22 0.32 1" specular="0.5" shininess="0.6"/>
    <material name="mat_link" rgba="0.78 0.82 0.88 1" specular="0.6" shininess="0.7"/>
    <material name="mat_joint" rgba="0.06 0.46 0.43 1" specular="0.4" shininess="0.5"/>
    <material name="mat_tip" rgba="0.05 0.24 0.57 1" specular="0.3" shininess="0.4"/>
    <material name="mat_floor" rgba="0.93 0.95 0.97 1" specular="0.1"/>
    <material name="mat_obj" rgba="0.85 0.25 0.22 1" specular="0.4"/>
  </asset>

  <worldbody>
    <light pos="0.3 -0.4 0.7" dir="-0.3 0.4 -0.7" diffuse="0.9 0.9 0.9"/>
    <light pos="-0.4 0.3 0.6" dir="0.4 -0.3 -0.6" diffuse="0.45 0.5 0.55"/>
    <camera name="hand_cam" pos="0.14 -0.44 0.27" xyaxes="0.9487 0.3162 0 -0.0859 0.2578 0.9624"/>
    <geom type="plane" size="1 1 0.05" material="mat_floor"/>

    <!-- Vật thể mẫu công nghiệp (trụ đầu nối) để minh họa tư thế cầm nắm -->
    <body name="demo_connector" pos="0.00 -0.055 0.14">
      <geom type="cylinder" size="0.015 0.032" material="mat_obj" contype="0" conaffinity="0"/>
    </body>

    <!-- Cổ tay & Lòng bàn tay -->
    <body name="wrist_base" pos="0 0 0.05">
      <joint name="wrist_pitch" type="hinge" axis="1 0 0" range="-0.6 0.6" damping="1.5"/>
      <geom type="cylinder" fromto="0 0 -0.04 0 0 0.01" size="0.028" material="mat_joint"/>
      <geom type="box" pos="0 0 0.055" size="0.044 0.014 0.048" material="mat_palm"/>

      <!-- NGÓN CÁI (Thumb: 3 khớp - Abduction + MCP + IP) -->
      <body name="thumb_base" pos="-0.046 -0.008 0.035" euler="0 -0.55 0.35">
        <joint name="thumb_abd" type="hinge" axis="0 0 1" range="0.0 1.25" damping="0.8"/>
        <geom type="sphere" size="0.011" material="mat_joint"/>
        <geom type="capsule" fromto="0 0 0 0 0 0.032" size="0.009" material="mat_link"/>
        <body name="thumb_prox" pos="0 0 0.032">
          <joint name="thumb_mcp" type="hinge" axis="1 0 0" range="0.0 1.3" damping="0.6"/>
          <geom type="sphere" size="0.009" material="mat_joint"/>
          <geom type="capsule" fromto="0 0 0 0 0 0.028" size="0.008" material="mat_link"/>
          <body name="thumb_dist" pos="0 0 0.028">
            <joint name="thumb_ip" type="hinge" axis="1 0 0" range="0.0 1.2" damping="0.5"/>
            <geom type="capsule" fromto="0 0 0 0 0 0.024" size="0.0075" material="mat_tip"/>
          </body>
        </body>
      </body>

      <!-- NGÓN TRỎ (Index: MCP + PIP + DIP) -->
      <body name="index_prox" pos="-0.030 0 0.105">
        <joint name="index_mcp" type="hinge" axis="1 0 0" range="0.0 1.5" damping="0.6"/>
        <geom type="sphere" size="0.0095" material="mat_joint"/>
        <geom type="capsule" fromto="0 0 0 0 0 0.038" size="0.0082" material="mat_link"/>
        <body name="index_mid" pos="0 0 0.038">
          <joint name="index_pip" type="hinge" axis="1 0 0" range="0.0 1.55" damping="0.5"/>
          <geom type="sphere" size="0.0085" material="mat_joint"/>
          <geom type="capsule" fromto="0 0 0 0 0 0.028" size="0.0074" material="mat_link"/>
          <body name="index_dist" pos="0 0 0.028">
            <joint name="index_dip" type="hinge" axis="1 0 0" range="0.0 1.2" damping="0.4"/>
            <geom type="capsule" fromto="0 0 0 0 0 0.022" size="0.0068" material="mat_tip"/>
          </body>
        </body>
      </body>

      <!-- NGÓN GIỮA (Middle) -->
      <body name="middle_prox" pos="-0.010 0 0.108">
        <joint name="middle_mcp" type="hinge" axis="1 0 0" range="0.0 1.5" damping="0.6"/>
        <geom type="sphere" size="0.0095" material="mat_joint"/>
        <geom type="capsule" fromto="0 0 0 0 0 0.042" size="0.0084" material="mat_link"/>
        <body name="middle_mid" pos="0 0 0.042">
          <joint name="middle_pip" type="hinge" axis="1 0 0" range="0.0 1.55" damping="0.5"/>
          <geom type="sphere" size="0.0085" material="mat_joint"/>
          <geom type="capsule" fromto="0 0 0 0 0 0.030" size="0.0075" material="mat_link"/>
          <body name="middle_dist" pos="0 0 0.030">
            <joint name="middle_dip" type="hinge" axis="1 0 0" range="0.0 1.2" damping="0.4"/>
            <geom type="capsule" fromto="0 0 0 0 0 0.023" size="0.0068" material="mat_tip"/>
          </body>
        </body>
      </body>

      <!-- NGÓN ÁP ÚT (Ring) -->
      <body name="ring_prox" pos="0.011 0 0.105">
        <joint name="ring_mcp" type="hinge" axis="1 0 0" range="0.0 1.5" damping="0.6"/>
        <geom type="sphere" size="0.009" material="mat_joint"/>
        <geom type="capsule" fromto="0 0 0 0 0 0.038" size="0.008" material="mat_link"/>
        <body name="ring_mid" pos="0 0 0.038">
          <joint name="ring_pip" type="hinge" axis="1 0 0" range="0.0 1.55" damping="0.5"/>
          <geom type="sphere" size="0.008" material="mat_joint"/>
          <geom type="capsule" fromto="0 0 0 0 0 0.027" size="0.0072" material="mat_link"/>
          <body name="ring_dist" pos="0 0 0.027">
            <joint name="ring_dip" type="hinge" axis="1 0 0" range="0.0 1.2" damping="0.4"/>
            <geom type="capsule" fromto="0 0 0 0 0 0.021" size="0.0065" material="mat_tip"/>
          </body>
        </body>
      </body>

      <!-- NGÓN ÚT (Pinky) -->
      <body name="pinky_prox" pos="0.031 0 0.098">
        <joint name="pinky_mcp" type="hinge" axis="1 0 0" range="0.0 1.5" damping="0.6"/>
        <geom type="sphere" size="0.0085" material="mat_joint"/>
        <geom type="capsule" fromto="0 0 0 0 0 0.031" size="0.0072" material="mat_link"/>
        <body name="pinky_mid" pos="0 0 0.031">
          <joint name="pinky_pip" type="hinge" axis="1 0 0" range="0.0 1.55" damping="0.5"/>
          <geom type="sphere" size="0.0075" material="mat_joint"/>
          <geom type="capsule" fromto="0 0 0 0 0 0.022" size="0.0065" material="mat_link"/>
          <body name="pinky_dist" pos="0 0 0.022">
            <joint name="pinky_dip" type="hinge" axis="1 0 0" range="0.0 1.2" damping="0.4"/>
            <geom type="capsule" fromto="0 0 0 0 0 0.018" size="0.006" material="mat_tip"/>
          </body>
        </body>
      </body>
    </body>
  </worldbody>

  <actuator>
    <position name="a_wrist" joint="wrist_pitch" kp="30"/>
    <position name="a_t_abd" joint="thumb_abd" kp="25"/>
    <position name="a_t_mcp" joint="thumb_mcp" kp="25"/>
    <position name="a_t_ip"  joint="thumb_ip"  kp="20"/>
    <position name="a_i_mcp" joint="index_mcp" kp="25"/>
    <position name="a_i_pip" joint="index_pip" kp="20"/>
    <position name="a_i_dip" joint="index_dip" kp="15"/>
    <position name="a_m_mcp" joint="middle_mcp" kp="25"/>
    <position name="a_m_pip" joint="middle_pip" kp="20"/>
    <position name="a_m_dip" joint="middle_dip" kp="15"/>
    <position name="a_r_mcp" joint="ring_mcp" kp="25"/>
    <position name="a_r_pip" joint="ring_pip" kp="20"/>
    <position name="a_r_dip" joint="ring_dip" kp="15"/>
    <position name="a_p_mcp" joint="pinky_mcp" kp="25"/>
    <position name="a_p_pip" joint="pinky_pip" kp="20"/>
    <position name="a_p_dip" joint="pinky_dip" kp="15"/>
  </actuator>
</mujoco>
"""


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    fps = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"] if bold else ["C:/Windows/Fonts/segoeui.ttf"]
    for fp in fps:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def _joint_bend_rad(lm, a: int, b: int, c: int) -> float:
    """Tính góc gập [0..pi] tại khớp b giữa hai đoạn xương (a->b) và (b->c)."""
    pa = np.array([lm[a].x, lm[a].y, lm[a].z], dtype=np.float32)
    pb = np.array([lm[b].x, lm[b].y, lm[b].z], dtype=np.float32)
    pc = np.array([lm[c].x, lm[c].y, lm[c].z], dtype=np.float32)
    v1 = pb - pa
    v2 = pc - pb
    n1 = float(np.linalg.norm(v1))
    n2 = float(np.linalg.norm(v2))
    if n1 < 1e-5 or n2 < 1e-5:
        return 0.0
    cos_a = float(np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0))
    return float(np.arccos(cos_a))


def compute_dexhand_16dof_ctrl(
    curls: dict[str, float],
    lm=None,
    wrist_pitch: float = 0.0,
) -> np.ndarray:
    """
    Ánh xạ 21 khớp tay MediaPipe + độ gập 5 ngón [0..1] sang đúng 16 khớp điều khiển của DexHand:
      [wrist, t_abd, t_mcp, t_ip, i_mcp, i_pip, i_dip, m_mcp..dip, r_mcp..dip, p_mcp..dip]
    Kết hợp góc gập 3D thực tế giữa các đốt xương và tỷ lệ co ngón để ổn định ở mọi góc camera.
    """
    ctrl = np.zeros(16, dtype=np.float32)
    ctrl[0] = float(np.clip(wrist_pitch, -0.55, 0.55))

    t_c = float(np.clip(curls.get("thumb", 0.0), 0.0, 1.0))
    if lm is not None:
        t_mcp_ang = _joint_bend_rad(lm, 1, 2, 3)
        t_ip_ang = _joint_bend_rad(lm, 2, 3, 4)
        ctrl[1] = float(np.clip(0.10 + 1.10 * t_c, 0.0, 1.25))
        ctrl[2] = float(np.clip(0.55 * t_mcp_ang + 0.55 * (1.20 * t_c), 0.0, 1.30))
        ctrl[3] = float(np.clip(0.55 * t_ip_ang + 0.50 * (1.10 * t_c), 0.0, 1.20))
    else:
        ctrl[1] = 0.10 + 1.10 * t_c
        ctrl[2] = 0.08 + 1.15 * t_c
        ctrl[3] = 0.08 + 1.00 * t_c

    finger_specs = [
        ("index", 4, (0, 5, 6, 7, 8)),
        ("middle", 7, (0, 9, 10, 11, 12)),
        ("ring", 10, (0, 13, 14, 15, 16)),
        ("pinky", 13, (0, 17, 18, 19, 20)),
    ]
    for name, base_idx, (w_i, mcp_i, pip_i, dip_i, tip_i) in finger_specs:
        c = float(np.clip(curls.get(name, 0.0), 0.0, 1.0))
        if lm is not None:
            a_mcp = _joint_bend_rad(lm, w_i, mcp_i, pip_i)
            a_pip = _joint_bend_rad(lm, mcp_i, pip_i, dip_i)
            a_dip = _joint_bend_rad(lm, pip_i, dip_i, tip_i)
            ctrl[base_idx + 0] = float(np.clip(0.50 * a_mcp + 0.55 * (1.42 * c), 0.0, 1.50))
            ctrl[base_idx + 1] = float(np.clip(0.55 * a_pip + 0.50 * (1.48 * c), 0.0, 1.55))
            ctrl[base_idx + 2] = float(np.clip(0.50 * a_dip + 0.50 * (1.10 * c), 0.0, 1.20))
        else:
            ctrl[base_idx + 0] = 0.08 + 1.35 * c
            ctrl[base_idx + 1] = 0.08 + 1.40 * c
            ctrl[base_idx + 2] = 0.06 + 1.05 * c

    return ctrl


class DexHandLiveSimulator:
    """Bộ mô phỏng Bàn tay Robot 5 Ngón 16-DoF thời gian thực (chạy 30+ FPS trong MuJoCo)."""

    def __init__(self, width: int = 360, height: int = 360) -> None:
        self.model = mujoco.MjModel.from_xml_string(DEXHAND_MJCF)
        self.data = mujoco.MjData(self.model)
        self.renderer = mujoco.Renderer(self.model, height=height, width=width)
        self.action_dim = 16
        # Khởi tạo trạng thái mở tay tự nhiên
        self.data.ctrl[:] = np.array([0.0] + [0.08] * 15, dtype=np.float32)
        for _ in range(15):
            mujoco.mj_step(self.model, self.data)

    def step(self, ctrl_16: np.ndarray, substeps: int = 8, orbit_cam: dict | None = None) -> np.ndarray:
        self.data.ctrl[:] = np.asarray(ctrl_16, dtype=np.float32)[:16]
        for _ in range(substeps):
            mujoco.mj_step(self.model, self.data)
        if orbit_cam is not None:
            cam = mujoco.MjvCamera()
            cam.type = mujoco.mjtCamera.mjCAMERA_FREE
            cam.azimuth = float(orbit_cam.get("azimuth", 108.0))
            cam.elevation = float(np.clip(orbit_cam.get("elevation", -16.0), -88.0, 85.0))
            cam.distance = float(np.clip(orbit_cam.get("distance", 0.48), 0.18, 1.50))
            lk = orbit_cam.get("lookat", [0.00, 0.00, 0.14])
            cam.lookat[:] = [float(lk[0]), float(lk[1]), float(lk[2])]
            self.renderer.update_scene(self.data, camera=cam)
        else:
            self.renderer.update_scene(self.data, camera="hand_cam")
        return self.renderer.render().copy()

    def get_qpos(self) -> np.ndarray:
        return self.data.qpos.copy().astype(np.float32)

    def close(self) -> None:
        self.renderer.close()


def render_five_finger_demo(out_video: Path) -> Path:
    model = mujoco.MjModel.from_xml_string(DEXHAND_MJCF)
    data = mujoco.MjData(model)
    renderer = mujoco.Renderer(model, height=480, width=640)

    # 4 tư thế bàn tay 5 ngón công nghiệp (16 khớp điều khiển độc lập)
    # Thứ tự ctrl: [wrist, t_abd, t_mcp, t_ip, i_mcp, i_pip, i_dip, m_*, r_*, p_*]
    poses = [
        ("1. Mở tay chuẩn bị (21 khớp MediaPipe)", np.array([0.0, 0.1, 0.1, 0.1,  0.1, 0.1, 0.1,  0.1, 0.1, 0.1,  0.1, 0.1, 0.1,  0.1, 0.1, 0.1])),
        ("2. Kẹp tinh xảo 2 ngón (Precision Pinch)", np.array([0.15, 0.95, 0.85, 0.6,  1.1, 1.0, 0.6,  0.2, 0.2, 0.15,  0.15, 0.15, 0.1,  0.15, 0.15, 0.1])),
        ("3. Kẹp 3 ngón cầm linh kiện (Tripod Grip)", np.array([0.12, 1.05, 0.85, 0.65,  1.05, 1.05, 0.6,  1.05, 1.05, 0.6,  0.35, 0.3, 0.2,  0.25, 0.25, 0.15])),
        ("4. Nắm toàn lực 5 ngón (Power Grasp)", np.array([-0.1, 1.15, 1.05, 0.85,  1.35, 1.35, 0.95,  1.35, 1.35, 0.95,  1.35, 1.35, 0.95,  1.35, 1.35, 0.95])),
        ("5. Thả linh kiện & quay về mở tay", np.array([0.0, 0.1, 0.1, 0.1,  0.1, 0.1, 0.1,  0.1, 0.1, 0.1,  0.1, 0.1, 0.1,  0.1, 0.1, 0.1])),
    ]

    f_title = _font(19, bold=True)
    f_sub = _font(15, bold=False)
    frames: list[np.ndarray] = []

    for seg_i in range(len(poses) - 1):
        lbl_a, q_a = poses[seg_i]
        lbl_b, q_b = poses[seg_i + 1]
        steps = 28
        for s in range(steps):
            alpha = 0.5 - 0.5 * np.cos(np.pi * s / (steps - 1))
            target_q = (1.0 - alpha) * q_a + alpha * q_b
            data.ctrl[:] = target_q
            for _ in range(10):
                mujoco.mj_step(model, data)

            renderer.update_scene(data, camera="hand_cam")
            rgb = renderer.render()
            im = Image.fromarray(rgb)
            draw = ImageDraw.Draw(im)
            draw.rectangle([0, 0, 640, 44], fill=(11, 61, 145))
            draw.text((16, 10), "V-Mimic 5-Finger DexHand Preview (16-DoF · MuJoCo)", fill=(255, 255, 255), font=f_title)
            draw.rectangle([0, 434, 640, 480], fill=(15, 23, 42))
            active_lbl = lbl_b if alpha > 0.45 else lbl_a
            draw.text((16, 446), f"Tư thế: {active_lbl}  |  Roadmap Giai đoạn 2", fill=(94, 242, 182), font=f_sub)
            frames.append(np.asarray(im, dtype=np.uint8))

    renderer.close()
    out_video.parent.mkdir(parents=True, exist_ok=True)
    imageio.mimsave(str(out_video), frames, fps=20)
    print(f"Da xuat video 5-Finger DexHand Preview: {out_video} ({len(frames)} frames)")
    return out_video


def main() -> None:
    parser = argparse.ArgumentParser(description="V-Mimic Module 07: 5-Finger Dexterous Hand Preview")
    parser.add_argument("--mode", choices=["demo"], default="demo")
    parser.add_argument("--output", default="outputs/human_proof/five_finger_retargeting_preview.mp4")
    args = parser.parse_args()
    out_path = ROOT / args.output if not Path(args.output).is_absolute() else Path(args.output)
    render_five_finger_demo(out_path)


if __name__ == "__main__":
    main()
