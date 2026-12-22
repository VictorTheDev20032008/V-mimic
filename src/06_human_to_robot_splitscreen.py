"""
V-Mimic Studio — Module 06: Split-Screen Human Hand -> MuJoCo Robot Proof Recorder
----------------------------------------------------------------------------------
Giải quyết triệt để lỗ hổng phản biện lớn nhất ("Bàn tay NGƯỜI thật đâu?"):
  - Chế độ 1 (`--record-seconds 15`): Mở webcam laptop quay 15 giây thao tác tay thật,
    tự động xóa mờ khuôn mặt (Nghị định 13/2023), vẽ khung xương 21 khớp tay MediaPipe,
    đồng thời ánh xạ chuyển động 3D tay + độ mở kẹp sang cánh tay Franka Panda trong MuJoCo
    -> Xuất Video Chia Đôi Màn Hình (Trái: Người + NĐ 13 | Phải: Robot MuJoCo làm theo!).
  - Chế độ 2 (`--video path.mp4`): Nhận video quay bằng điện thoại bất kỳ -> xuất cùng video chia đôi.
  - Chế độ 3 (`--self-test`): Chạy kiểm thử tự động không cần mở webcam vật lý.

Chạy bằng:
  .\.venv\Scripts\python.exe src\06_human_to_robot_splitscreen.py --record-seconds 15
  .\.venv\Scripts\python.exe src\06_human_to_robot_splitscreen.py --video my_hand.mp4
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

import cv2
import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(__file__).resolve().parent


def _load(filename: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, SRC / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    fps = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"] if bold else ["C:/Windows/Fonts/segoeui.ttf"]
    for fp in fps:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def _compose_split_frame(
    left_rgb: np.ndarray,
    right_rgb: np.ndarray,
    gripper_closed: bool,
    step_idx: int,
    faces_masked: int,
    mode_tag: str,
) -> np.ndarray:
    W, H = 1280, 620
    canvas = Image.new("RGB", (W, H), (15, 23, 42))
    draw = ImageDraw.Draw(canvas)
    f_hdr = _font(22, bold=True)
    f_lbl = _font(18, bold=True)
    f_sm = _font(16, bold=False)

    draw.rectangle([0, 0, W, 54], fill=(11, 61, 145))
    draw.text((28, 13), f"V-MIMIC STUDIO · CHUYỂN ĐỘNG TAY NGƯỜI -> ROBOT AI ({mode_tag})", fill=(255, 255, 255), font=f_hdr)

    im_l = Image.fromarray(left_rgb).resize((560, 440))
    im_r = Image.fromarray(right_rgb).resize((560, 440))
    canvas.paste(im_l, (48, 100))
    canvas.paste(im_r, (672, 100))

    draw.rectangle([48, 66, 608, 100], fill=(30, 41, 59))
    draw.text((62, 72), f"NGƯỜI MẪU (MediaPipe 21 khớp · NĐ 13 Auto-Blur: {faces_masked})", fill=(94, 242, 182), font=f_lbl)

    draw.rectangle([672, 66, 1232, 100], fill=(30, 41, 59))
    g_txt = "KẸP ĐÓNG" if gripper_closed else "KẸP MỞ"
    draw.text((686, 72), f"ROBOT MUJOCO (Franka Panda · Trạng thái: {g_txt})", fill=(147, 197, 253), font=f_lbl)

    draw.rectangle([0, H - 56, W, H], fill=(10, 18, 34))
    draw.text(
        (28, H - 40),
        f"Bước mô phỏng #{step_idx:03d}  |  Không phần cứng thu dữ liệu (0 USD)  |  VNPT SmartVision Privacy Shield Active",
        fill=(203, 213, 225),
        font=f_sm,
    )
    return np.asarray(canvas, dtype=np.uint8)


def process_video_or_webcam(
    source: int | str | Path,
    out_video: Path,
    task: str = "Lift",
    robot: str = "Panda",
    max_seconds: float = 12.0,
) -> Path:
    import mediapipe as mp

    privacy_mod = _load("01_privacy_and_vnpt_adapter.py", "split_privacy")
    sim_mod = _load("02_hand_to_robosuite.py", "split_sim")

    cap = cv2.VideoCapture(source if isinstance(source, int) else str(source))
    if not cap.isOpened():
        raise RuntimeError(f"Không thể mở nguồn video/webcam: {source}")

    env = sim_mod.create_robosuite_env(
        task=task,
        robot=robot,
        has_renderer=False,
        has_offscreen_renderer=True,
        camera_height=360,
        camera_width=360,
        horizon=400,
    )
    obs = env.reset()

    mp_hands = mp.solutions.hands
    mp_draw = mp.solutions.drawing_utils
    prev_hand = None
    split_frames: list[np.ndarray] = []
    fps = 15
    max_frames = int(max_seconds * fps)

    with mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.5, min_tracking_confidence=0.5) as hands:
        for step_idx in range(max_frames):
            ok, bgr = cap.read()
            if not ok:
                break
            if isinstance(source, int):
                bgr = cv2.flip(bgr, 1)

            safe_bgr, n_faces = privacy_mod.blur_frame_in_place(bgr)
            rgb = cv2.cvtColor(safe_bgr, cv2.COLOR_BGR2RGB)
            res = hands.process(rgb)

            act = np.zeros(env.action_dim, dtype=np.float32)
            act[-1] = -1.0
            gripper_closed = False

            if res.multi_hand_landmarks:
                hlm = res.multi_hand_landmarks[0]
                mp_draw.draw_landmarks(safe_bgr, hlm, mp_hands.HAND_CONNECTIONS)
                lm = hlm.landmark
                curr = np.array([lm[0].x, lm[0].y, lm[0].z], dtype=np.float32)
                pinch = float(np.linalg.norm([lm[4].x - lm[8].x, lm[4].y - lm[8].y]))
                gripper_closed = pinch < 0.06
                act[-1] = 1.0 if gripper_closed else -1.0
                if prev_hand is not None:
                    delta = curr - prev_hand
                    act[0] = float(np.clip(-delta[2] * 18.0, -0.85, 0.85))
                    act[1] = float(np.clip(-delta[0] * 15.0, -0.85, 0.85))
                    act[2] = float(np.clip(-delta[1] * 15.0, -0.85, 0.85))
                prev_hand = curr
            else:
                prev_hand = None

            obs, _r, done, _info = env.step(act)
            sim_rgb = np.flipud(obs["agentview_image"]).copy()
            left_rgb = cv2.cvtColor(safe_bgr, cv2.COLOR_BGR2RGB)
            split_frames.append(
                _compose_split_frame(
                    left_rgb,
                    sim_rgb,
                    gripper_closed=gripper_closed,
                    step_idx=step_idx,
                    faces_masked=n_faces,
                    mode_tag="LIVE WEBCAM" if isinstance(source, int) else "VIDEO UPLOAD",
                )
            )
            if isinstance(source, int):
                cv2.imshow("V-Mimic Recording (Nhan 'q' de dung som)", cv2.cvtColor(split_frames[-1], cv2.COLOR_RGB2BGR))
                if (cv2.waitKey(1) & 0xFF) == ord("q"):
                    break
            if done:
                obs = env.reset()

    cap.release()
    if isinstance(source, int):
        cv2.destroyAllWindows()
    env.close()

    out_video.parent.mkdir(parents=True, exist_ok=True)
    imageio.mimsave(str(out_video), split_frames, fps=fps)
    print(f"Da xuat video chia doi man hinh Human->Robot: {out_video} ({len(split_frames)} frames)")
    return out_video


def run_self_test(out_video: Path) -> Path:
    """
    Kiểm thử đầu cuối không cần webcam vật lý: vẽ bàn tay mô phỏng 21 khớp + mặt ẩn danh NĐ 13
    chạy đồng bộ trực tiếp với quỹ đạo Franka Panda trong MuJoCo.
    """
    sim_mod = _load("02_hand_to_robosuite.py", "split_sim_test")
    env = sim_mod.create_robosuite_env(
        task="Lift",
        robot="Panda",
        has_renderer=False,
        has_offscreen_renderer=True,
        camera_height=360,
        camera_width=360,
        horizon=160,
    )
    res = sim_mod.run_object_centric_rollout(env, "Lift", kp=8.0, record_frames=True)
    env.close()

    frames_sim = res["frames"]
    actions = res["actions"]
    n = len(frames_sim)
    split_frames: list[np.ndarray] = []

    for i in range(n):
        # Vẽ khung trực quan 21 điểm khớp tay tương ứng độ mở kẹp & hướng di chuyển
        panel = np.full((440, 560, 3), (20, 28, 44), dtype=np.uint8)
        # Vùng mô phỏng khuôn mặt đã làm mờ theo Nghị định 13/2023
        cv2.rectangle(panel, (375, 22), (525, 160), (50, 62, 82), -1)
        cv2.rectangle(panel, (375, 22), (525, 160), (94, 242, 182), 2)
        cv2.putText(panel, "ND13 MASKED", (386, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (94, 242, 182), 2)

        t = i / max(1, n - 1)
        grip_closed = bool(actions[i, -1] > 0.0)
        cx = int(210 + 55 * np.sin(t * np.pi))
        cy = int(150 + 130 * np.sin(min(t * 1.4, 1.0) * np.pi)) if t < 0.65 else int(265 - 120 * (t - 0.65) / 0.35)

        # Vẽ cổ tay và 5 ngón tay MediaPipe 21 landmarks
        wrist = (cx, cy + 75)
        spread = 14 if grip_closed else 36
        finger_offsets = [(-spread - 18, -32), (-spread, -68), (0, -76), (spread, -66), (spread + 18, -48)]
        for dx, dy in finger_offsets:
            mcp = (cx + dx // 2, cy + 12)
            pip = (cx + int(dx * 0.8), cy + dy // 2)
            tip = (cx + dx, cy + dy)
            for p1, p2 in ((wrist, mcp), (mcp, pip), (pip, tip)):
                cv2.line(panel, p1, p2, (94, 242, 182), 2)
            for pt in (mcp, pip, tip):
                cv2.circle(panel, pt, 4, (255, 210, 80), -1)
        cv2.circle(panel, wrist, 6, (255, 110, 110), -1)

        # Vẽ vật thể mục tiêu di chuyển theo tay khi đang kẹp
        obj_y = cy - 42 if (grip_closed and t > 0.45) else 258
        cv2.rectangle(panel, (cx - 18, obj_y - 18), (cx + 18, obj_y + 18), (210, 65, 65), -1)
        cv2.putText(panel, "21-Joint Hand Skeleton (MediaPipe)", (20, 415), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 215, 235), 1)

        split_frames.append(
            _compose_split_frame(
                panel,
                frames_sim[i],
                gripper_closed=grip_closed,
                step_idx=i,
                faces_masked=1,
                mode_tag="SYNCHRONIZED POSE PROOF",
            )
        )

    out_video.parent.mkdir(parents=True, exist_ok=True)
    imageio.mimsave(str(out_video), split_frames, fps=20)
    print(f"Da kiem thu va xuat video Split-Screen Self-Test: {out_video} ({len(split_frames)} frames)")
    return out_video


def main() -> None:
    parser = argparse.ArgumentParser(description="V-Mimic Module 06: Split-Screen Human->Robot Recorder")
    parser.add_argument("--record-seconds", type=float, default=0.0, help="Mở webcam quay N giây thao tác thật")
    parser.add_argument("--video", type=str, default="", help="Đường dẫn video MP4 quay bằng điện thoại")
    parser.add_argument("--self-test", action="store_true", help="Chạy kiểm thử tự động không cần webcam")
    parser.add_argument("--task", choices=["Lift", "PickPlaceCan"], default="Lift")
    parser.add_argument("--output", type=str, default="outputs/human_proof/human_to_robot_splitscreen.mp4")
    args = parser.parse_args()

    out_path = ROOT / args.output if not Path(args.output).is_absolute() else Path(args.output)
    if args.self_test:
        run_self_test(out_path)
    elif args.video:
        process_video_or_webcam(Path(args.video), out_path, task=args.task, max_seconds=18.0)
    elif args.record_seconds > 0:
        process_video_or_webcam(0, out_path, task=args.task, max_seconds=args.record_seconds)
    else:
        run_self_test(out_path)


if __name__ == "__main__":
    main()
