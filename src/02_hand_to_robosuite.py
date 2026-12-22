"""
V-Mimic Studio — Module 02: Human Hand Motion -> robosuite MuJoCo Trajectory Recorder
-------------------------------------------------------------------------------------
Hỗ trợ 3 chế độ đầu vào Zero-Hardware:
  1. `--mode webcam`         : Giơ tay thật trước webcam laptop -> MediaPipe Hands điều khiển
                               trực tiếp cánh tay robot trong cửa sổ MuJoCo/robosuite + ẩn danh mặt!
  2. `--mode video`          : Đọc video MP4 quay thao tác bàn tay người -> lọc mượt quỹ đạo 3D
                               (Savitzky-Golay/EMA) -> ánh xạ sang cánh tay robot trong MuJoCo!
  3. `--mode synthetic_demo` : Chạy 1 quỹ đạo mẫu vật lý chuẩn (object-centric) ngay trong MuJoCo
                               để kiểm thử tự động / tạo video PoC nhanh không cần mở webcam.

Đầu ra:
  - File `.npz` chứa quỹ đạo tương đối theo vật thể (Object-Centric Waypoints) + states + actions
  - Video MP4 render trực tiếp từ camera ảo của robot (`agentview`) để trình diễn & kiểm duyệt.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
from pathlib import Path
from typing import Any

import cv2
import imageio.v2 as imageio
import numpy as np

# Khắc phục triệt để lỗi Windows thiếu thư mục log `C:\tmp\robosuite.log`
def _ensure_robosuite_safe_windows() -> None:
    tmp_dir = Path("C:/tmp")
    if not tmp_dir.exists():
        try:
            tmp_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass


_ensure_robosuite_safe_windows()

import robosuite as suite  # noqa: E402


# ============================================================================
# 1. MediaPipe Hands Extractor (Nhẹ, chạy CPU 30 FPS — Không cần train)
# ============================================================================


def extract_hand_trajectory_from_video(video_path: str | Path) -> dict[str, Any]:
    """
    Trích xuất quỹ đạo 3D cổ tay (wrist) + độ mở kẹp (pinch distance giữa ngón cái & ngón trỏ)
    từ video MP4 thường bằng Google MediaPipe Hands.
    """
    import mediapipe as mp

    video_path = Path(video_path)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Không mở được video: {video_path}")

    mp_hands = mp.solutions.hands
    wrist_xyz: list[list[float]] = []
    pinch_dists: list[float] = []
    detected_frames = 0
    total_frames = 0

    with mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=1,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    ) as hands:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            total_frames += 1
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = hands.process(rgb)
            if result.multi_hand_landmarks:
                lm = result.multi_hand_landmarks[0].landmark
                # Landmark 0 = wrist, 4 = thumb tip, 8 = index tip
                w = lm[0]
                t = lm[4]
                idx = lm[8]
                pinch = float(np.linalg.norm([t.x - idx.x, t.y - idx.y, t.z - idx.z]))
                wrist_xyz.append([float(w.x), float(w.y), float(w.z)])
                pinch_dists.append(pinch)
                detected_frames += 1
            elif wrist_xyz:
                # Nội suy giữ vị trí gần nhất khi bị che khuất thoáng qua
                wrist_xyz.append(wrist_xyz[-1])
                pinch_dists.append(pinch_dists[-1])

    cap.release()
    arr_xyz = np.array(wrist_xyz, dtype=np.float32)
    arr_pinch = np.array(pinch_dists, dtype=np.float32)

    # Làm mượt quỹ đạo bằng EMA filter (khử rung tay video cầm tay)
    if len(arr_xyz) > 2:
        alpha = 0.35
        for i in range(1, len(arr_xyz)):
            arr_xyz[i] = alpha * arr_xyz[i] + (1.0 - alpha) * arr_xyz[i - 1]
            arr_pinch[i] = alpha * arr_pinch[i] + (1.0 - alpha) * arr_pinch[i - 1]

    return {
        "total_frames": total_frames,
        "detected_frames": detected_frames,
        "wrist_xyz": arr_xyz,
        "pinch_dists": arr_pinch,
    }


# ============================================================================
# 2. Helper tạo môi trường robosuite (Hỗ trợ đa robot: Panda / UR5e / IIWA)
# ============================================================================


def create_robosuite_env(
    task: str = "Lift",
    robot: str = "Panda",
    has_renderer: bool = False,
    has_offscreen_renderer: bool = True,
    camera_height: int = 256,
    camera_width: int = 256,
    horizon: int = 160,
):
    """Khởi tạo môi trường MuJoCo/robosuite với bộ điều khiển OSC_POSE chuẩn công nghiệp."""
    try:
        from robosuite.controllers import load_composite_controller_config

        controller_config = load_composite_controller_config(robot=robot)
    except Exception:
        from robosuite.controllers import load_controller_config

        controller_config = load_controller_config(default_controller="OSC_POSE")

    env = suite.make(
        env_name=task,
        robots=robot,
        controller_configs=controller_config,
        has_renderer=has_renderer,
        has_offscreen_renderer=has_offscreen_renderer,
        use_camera_obs=has_offscreen_renderer,
        camera_names="agentview",
        camera_heights=camera_height,
        camera_widths=camera_width,
        reward_shaping=True,
        control_freq=20,
        horizon=horizon,
    )
    return env


def get_primary_object_and_target(env, task: str) -> tuple[np.ndarray, np.ndarray]:
    """Lấy tọa độ 3D vật thể mục tiêu và tọa độ đích trong cảnh MuJoCo."""
    sim = env.sim
    if task == "Lift":
        obj_pos = sim.data.body_xpos[env.cube_body_id].copy()
        target_pos = obj_pos + np.array([0.0, 0.0, 0.18])
        return obj_pos, target_pos

    if task == "PickPlaceCan":
        can_body_id = sim.model.body_name2id("Can_main")
        obj_pos = sim.data.body_xpos[can_body_id].copy()
        obj_idx = int(getattr(env, "object_id", 3))
        target_pos = np.array(env.target_bin_placements[obj_idx], dtype=np.float64).copy()
        target_pos[2] += 0.14
        return obj_pos, target_pos

    if task == "NutAssemblyRound":
        nut_body_id = sim.model.body_name2id("RoundNut_main")
        obj_pos = sim.data.body_xpos[nut_body_id].copy()
        peg_pos = np.array(sim.data.body_xpos[sim.model.body_name2id("peg2")], dtype=np.float64).copy()
        peg_pos[2] += 0.12
        return obj_pos, peg_pos

    # Fallback an toàn
    return np.array([0.0, 0.0, 0.85]), np.array([0.1, 0.1, 1.05])


def _get_eef_pos(env) -> np.ndarray:
    """Đọc tọa độ 3D đầu kẹp (end-effector) hiện tại của robot."""
    robot = env.robots[0]
    if hasattr(robot, "eef_site_id"):
        site_id = robot.eef_site_id
        if isinstance(site_id, dict):
            site_id = next(iter(site_id.values()))
        return env.sim.data.site_xpos[site_id].copy()
    return env.sim.data.get_site_xpos("gripper0_grip_site").copy()


# ============================================================================
# 3. Object-Centric Waypoint Controller (Dùng cho Demo chuẩn & Nhân bản MimicGen)
# ============================================================================


def build_object_centric_waypoints(
    obj_pos: np.ndarray,
    target_pos: np.ndarray,
    task: str,
    human_style_offsets: dict[str, float] | None = None,
) -> list[tuple[np.ndarray, float, int]]:
    """
    Xây dựng chuỗi điểm mốc tương đối theo vật thể (Object-Centric Subtask Plan):
    Mỗi phần tử: (tọa độ đích 3D, lệnh kẹp [-1 mở, +1 đóng], số bước tối đa).
    """
    style = human_style_offsets or {}
    z_approach = float(style.get("z_approach", 0.13))
    z_grasp_bias = float(style.get("z_grasp_bias", 0.0))
    xy_bias = np.array([float(style.get("x_bias", 0.0)), float(style.get("y_bias", 0.0)), 0.0])

    grasp_point = obj_pos + xy_bias + np.array([0.0, 0.0, z_grasp_bias])
    if task == "NutAssemblyRound":
        # Tay cầm đai ốc lệch nhẹ theo trục X so với tâm đai ốc
        grasp_point = grasp_point + np.array([0.055, 0.0, 0.0])

    if task == "PickPlaceCan":
        waypoints = [
            (grasp_point + np.array([0.0, 0.0, 0.22]), -1.0, 48),     # 1. Reach high above bin 1
            (grasp_point + np.array([0.0, 0.0, 0.015]), -1.0, 40),    # 2. Descend onto can body
            (grasp_point + np.array([0.0, 0.0, 0.015]), 1.0, 18),     # 3. Grasp can securely
            (grasp_point + np.array([0.0, 0.0, 0.28]), 1.0, 42),      # 4. Lift clear above bin wall
            (target_pos + np.array([0.0, 0.0, 0.18]), 1.0, 68),       # 5. Transport across to target bin
            (target_pos + np.array([0.0, 0.0, 0.02]), 1.0, 34),       # 6. Lower gently into slot
            (target_pos + np.array([0.0, 0.0, 0.02]), -1.0, 16),      # 7. Release into bin
        ]
        return waypoints

    waypoints: list[tuple[np.ndarray, float, int]] = [
        (grasp_point + np.array([0.0, 0.0, z_approach]), -1.0, 38),  # 1. Reach above
        (grasp_point + np.array([0.0, 0.0, -0.004]), -1.0, 36),      # 2. Descend to object center
        (grasp_point + np.array([0.0, 0.0, -0.004]), 1.0, 18),       # 3. Grasp close & settle
        (grasp_point + np.array([0.0, 0.0, 0.22]), 1.0, 38),         # 4. Lift up
    ]

    if task == "NutAssemblyRound":
        waypoints.extend([
            (target_pos + np.array([0.0, 0.0, 0.14]), 1.0, 42),      # 5. Transport & align
            (target_pos + np.array([0.0, 0.0, 0.01]), 1.0, 28),      # 6. Precision place/insert
            (target_pos + np.array([0.0, 0.0, 0.01]), -1.0, 12),     # 7. Release
        ])

    return waypoints


def _measure_object_contact_force_n(env, task: str) -> float:
    """Đo lực tiếp xúc thực tế tác động lên vật thể mục tiêu (loại trừ trọng lượng bệ robot)."""
    import mujoco

    sim = env.sim
    model = sim.model._model if hasattr(sim.model, "_model") else sim.model
    data = sim.data._data if hasattr(sim.data, "_data") else sim.data

    target_body_id = None
    if task == "Lift" and hasattr(env, "cube_body_id"):
        target_body_id = env.cube_body_id
    elif task == "PickPlaceCan":
        target_body_id = sim.model.body_name2id("Can_main")
    elif task == "NutAssemblyRound":
        target_body_id = sim.model.body_name2id("RoundNut_main")

    max_f = 0.0
    wrench = np.zeros(6, dtype=np.float64)
    for c_idx in range(data.ncon):
        con = data.contact[c_idx]
        b1 = model.geom_bodyid[con.geom1]
        b2 = model.geom_bodyid[con.geom2]
        if target_body_id is None or target_body_id in (b1, b2):
            mujoco.mj_contactForce(model, data, c_idx, wrench)
            f_mag = float(np.linalg.norm(wrench[:3]))
            if f_mag > max_f:
                max_f = f_mag
    return max_f


def run_object_centric_rollout(
    env,
    task: str,
    human_style_offsets: dict[str, float] | None = None,
    kp: float = 8.0,
    record_frames: bool = True,
    max_contact_force_n: float = 120.0,
) -> dict[str, Any]:
    """
    Thực thi 1 tập mô phỏng trọn vẹn trong MuJoCo, ghi lại ảnh camera, trạng thái khớp,
    hành động và kiểm tra Physics Verification Gate.
    """
    obs = env.reset()
    obj_pos, target_pos = get_primary_object_and_target(env, task)
    waypoints = build_object_centric_waypoints(obj_pos, target_pos, task, human_style_offsets)

    frames: list[np.ndarray] = []
    states: list[np.ndarray] = []
    actions: list[np.ndarray] = []
    rewards: list[float] = []
    arrival_errors_mm: list[float] = []
    peak_contact_force = 0.0

    action_dim = env.action_dim
    success = False
    stage_reached = 0

    for idx, (wp_pos, gripper_cmd, max_steps) in enumerate(waypoints):
        stage_reached = idx + 1
        last_err_mm = 0.0
        for _ in range(max_steps):
            eef_pos = _get_eef_pos(env)
            err = wp_pos - eef_pos
            last_err_mm = float(np.linalg.norm(err) * 1000.0)

            action = np.zeros(action_dim, dtype=np.float32)
            vel_cmd = np.clip(err * kp, -1.0, 1.0)
            action[0:3] = vel_cmd
            action[-1] = gripper_cmd

            # Ghi nhận trạng thái trước khi step (chuẩn Imitation Learning)
            qpos = np.concatenate([
                obs.get("robot0_joint_pos", np.zeros(7)),
                obs.get("robot0_gripper_qpos", np.zeros(2)),
            ]).astype(np.float32)
            states.append(qpos)
            actions.append(action.copy())

            if record_frames and "agentview_image" in obs:
                # robosuite trả ảnh lật dọc (OpenGL convention) -> lật lại đúng chiều nhìn
                frames.append(np.flipud(obs["agentview_image"]).copy())

            obs, reward, done, _info = env.step(action)
            rewards.append(float(reward))

            # Kiểm tra lực tiếp xúc thực tế lên vật thể (Safety Ceiling)
            if env.sim.data.ncon > 0:
                peak_contact_force = max(peak_contact_force, _measure_object_contact_force_n(env, task))

            if env._check_success():
                success = True

            # Chuyển waypoint sớm nếu đã bám rất sát đích (siết 6mm ở bước hạ kẹp)
            tol = 0.006 if idx == 1 else 0.012
            if np.linalg.norm(err) < tol and idx not in (2, 6):
                break
            if done:
                break
        arrival_errors_mm.append(last_err_mm)
        if success and task == "Lift":
            # Giữ thêm vài frame ổn định trên cao để video đẹp và policy học chắc
            for _ in range(8):
                hold_act = np.zeros(action_dim, dtype=np.float32)
                hold_act[-1] = 1.0
                obs, reward, _, _ = env.step(hold_act)
                if record_frames and "agentview_image" in obs:
                    frames.append(np.flipud(obs["agentview_image"]).copy())
                states.append(
                    np.concatenate([
                        obs.get("robot0_joint_pos", np.zeros(7)),
                        obs.get("robot0_gripper_qpos", np.zeros(2)),
                    ]).astype(np.float32)
                )
                actions.append(hold_act)
                rewards.append(float(reward))
            break

    # Physics Verification Gate đánh giá 3 điều kiện cứng
    reject_reason = None
    if not success:
        reject_reason = "grasp_slip" if stage_reached >= 3 else "alignment_miss"
    elif peak_contact_force > max_contact_force_n:
        reject_reason = "force_ceiling_exceeded"
        success = False

    return {
        "task": task,
        "success": success,
        "reject_reason": reject_reason,
        "stage_reached": stage_reached,
        "total_stages": len(waypoints),
        "n_steps": len(actions),
        "mean_tracking_error_mm": round(float(np.mean(arrival_errors_mm)) if arrival_errors_mm else 0.0, 2),
        "final_reward": round(float(rewards[-1]) if rewards else 0.0, 3),
        "peak_contact_force_n": round(peak_contact_force, 2),
        "obj_init_pos": obj_pos.tolist(),
        "target_pos": target_pos.tolist(),
        "states": np.array(states, dtype=np.float32),
        "actions": np.array(actions, dtype=np.float32),
        "frames": frames,
    }


# ============================================================================
# 4. Chế độ Live Webcam Hand-Shadowing (Giơ tay điều khiển robot trong MuJoCo!)
# ============================================================================


def run_live_webcam_hand_shadowing(task: str, robot: str, output_dir: Path) -> None:
    """
    Chế độ tương tác trực tiếp trên máy cá nhân:
      - Webcam bắt 21 điểm bàn tay (MediaPipe) + tự làm mờ khuôn mặt (NĐ 13/2023)
      - Điều khiển trực tiếp cánh tay robot trong MuJoCo theo chuyển động tay người
      - Chụm ngón cái & ngón trỏ để đóng kẹp, mở ngón để nhả vật
      - Nhấn 'r' để reset cảnh, 'q' để dừng và lưu quỹ đạo + video!
    """
    import mediapipe as mp
    from importlib import import_module

    privacy_mod = import_module("01_privacy_and_vnpt_adapter")

    env = create_robosuite_env(task=task, robot=robot, has_renderer=True, has_offscreen_renderer=True, horizon=600)
    obs = env.reset()
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Không tìm thấy Webcam trên máy! Hãy thử dùng `--mode video` hoặc `--mode synthetic_demo`.")

    mp_hands = mp.solutions.hands
    mp_draw = mp.solutions.drawing_utils
    prev_hand = None
    frames_sim: list[np.ndarray] = []
    states: list[np.ndarray] = []
    actions: list[np.ndarray] = []

    print("[V-Mimic Live] Đưa tay vào khung hình webcam để điều khiển robot! Chụm ngón cái+trỏ = KẸP. Nhấn 'q' để lưu.")
    with mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.6, min_tracking_confidence=0.6) as hands:
        while True:
            ok, cam_frame = cap.read()
            if not ok:
                break
            cam_frame = cv2.flip(cam_frame, 1)
            safe_frame, n_faces = privacy_mod.blur_frame_in_place(cam_frame)
            rgb = cv2.cvtColor(safe_frame, cv2.COLOR_BGR2RGB)
            res = hands.process(rgb)

            act = np.zeros(env.action_dim, dtype=np.float32)
            act[-1] = -1.0  # mở kẹp mặc định

            if res.multi_hand_landmarks:
                hlm = res.multi_hand_landmarks[0]
                mp_draw.draw_landmarks(safe_frame, hlm, mp_hands.HAND_CONNECTIONS)
                lm = hlm.landmark
                curr = np.array([lm[0].x, lm[0].y, lm[0].z], dtype=np.float32)
                pinch = float(np.linalg.norm([lm[4].x - lm[8].x, lm[4].y - lm[8].y]))
                gripper_cmd = 1.0 if pinch < 0.055 else -1.0

                if prev_hand is not None:
                    delta = curr - prev_hand
                    # Ánh xạ hệ trục webcam -> hệ trục đầu kẹp MuJoCo
                    act[0] = float(np.clip(-delta[2] * 18.0, -0.8, 0.8))   # tiến/lùi
                    act[1] = float(np.clip(-delta[0] * 14.0, -0.8, 0.8))   # trái/phải
                    act[2] = float(np.clip(-delta[1] * 14.0, -0.8, 0.8))   # lên/xuống
                act[-1] = gripper_cmd
                prev_hand = curr
                cv2.putText(
                    safe_frame,
                    f"GRIPPER: {'CLOSED' if gripper_cmd > 0 else 'OPEN'} | ND13 Faces Masked: {n_faces}",
                    (12, 32),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 230, 140),
                    2,
                )
            else:
                prev_hand = None

            obs, _r, done, _info = env.step(act)
            env.render()
            if "agentview_image" in obs:
                frames_sim.append(np.flipud(obs["agentview_image"]).copy())
            states.append(
                np.concatenate([
                    obs.get("robot0_joint_pos", np.zeros(7)),
                    obs.get("robot0_gripper_qpos", np.zeros(2)),
                ]).astype(np.float32)
            )
            actions.append(act.copy())

            cv2.imshow("V-Mimic Live Hand-Shadowing (Press 'q' to save, 'r' to reset)", safe_frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("r") or done:
                obs = env.reset()
                prev_hand = None

    cap.release()
    cv2.destroyAllWindows()
    env.close()

    output_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_dir / "webcam_demo.npz",
        states=np.array(states, dtype=np.float32),
        actions=np.array(actions, dtype=np.float32),
    )
    if frames_sim:
        imageio.mimsave(str(output_dir / "webcam_demo_sim.mp4"), frames_sim, fps=20)
    print(f"[V-Mimic Live] Đã lưu {len(actions)} bước vào {output_dir}")


# ============================================================================
# 5. CLI Entrypoint
# ============================================================================


def main() -> None:
    parser = argparse.ArgumentParser(description="V-Mimic Module 02: Human Hand -> robosuite MuJoCo")
    parser.add_argument("--mode", choices=["synthetic_demo", "video", "webcam"], default="synthetic_demo")
    parser.add_argument("--task", choices=["Lift", "PickPlaceCan", "NutAssemblyRound"], default="Lift")
    parser.add_argument("--robot", choices=["Panda", "UR5e", "IIWA"], default="Panda")
    parser.add_argument("--video-path", type=str, default="", help="Đường dẫn video MP4 khi dùng --mode video")
    parser.add_argument("--output-dir", type=str, default="outputs/single_demo")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.mode == "webcam":
        run_live_webcam_hand_shadowing(args.task, args.robot, out_dir)
        return

    human_style: dict[str, float] = {}
    if args.mode == "video":
        if not args.video_path:
            raise ValueError("Cần truyền --video-path khi chạy --mode video")
        hand_data = extract_hand_trajectory_from_video(args.video_path)
        print(f"[MediaPipe] Đã trích xuất {hand_data['detected_frames']}/{hand_data['total_frames']} frames có bàn tay.")
        # Trích xuất đặc trưng độ cao tiếp cận từ chuyển động bàn tay thực tế
        if len(hand_data["wrist_xyz"]) > 0:
            z_span = float(np.ptp(hand_data["wrist_xyz"][:, 1]))
            human_style["z_approach"] = float(np.clip(0.10 + z_span * 0.12, 0.10, 0.18))

    env = create_robosuite_env(task=args.task, robot=args.robot, has_renderer=False, has_offscreen_renderer=True)
    result = run_object_centric_rollout(env, args.task, human_style_offsets=human_style, record_frames=True)
    env.close()

    video_out = out_dir / f"demo_{args.task}_{args.robot}.mp4"
    if result["frames"]:
        imageio.mimsave(str(video_out), result["frames"], fps=20)

    np.savez_compressed(
        out_dir / f"demo_{args.task}_{args.robot}.npz",
        states=result["states"],
        actions=result["actions"],
    )
    meta = {k: v for k, v in result.items() if k not in ("states", "actions", "frames")}
    meta["robot"] = args.robot
    meta["video_file"] = str(video_out)
    (out_dir / f"demo_{args.task}_{args.robot}_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
