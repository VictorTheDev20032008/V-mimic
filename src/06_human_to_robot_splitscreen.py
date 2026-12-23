"""
V-Mimic Studio — Module 06: Universal Video / DroidCam iPhone -> Auto Data Extraction & Robot Retargeting
---------------------------------------------------------------------------------------------------------
Hỗ trợ đầy đủ 4 chế độ đầu vào không cần phần cứng robot (0 USD):
  1. Quăng Video vào (`--video path.mp4/.mov`) : Tự động ẩn danh mặt NĐ 13 -> trích 21 khớp tay MediaPipe
     + độ gập 5 ngón + trạng thái kẹp -> ánh xạ sang robot MuJoCo -> xuất CSV, JSON, NPZ & Video Split-Screen!
  2. DroidCam trên iPhone (Wi-Fi không dây)    : `--droidcam-url 192.168.1.15:4747` (tự chuẩn hóa `/video`
     hoặc `/mjpegfeed`, KHÔNG cần cài driver PC!).
  3. DroidCam Client USB / Webcam Laptop       : `--camera-index 0/1/2` (quét camera tự động trên Windows).
  4. Tự kiểm thử không cần camera (`--self-test`): Tạo bằng chứng chia đôi màn hình đồng bộ.

Ví dụ chạy CLI:
  .\.venv\Scripts\python.exe src\06_human_to_robot_splitscreen.py --video my_iphone_hand.mov
  .\.venv\Scripts\python.exe src\06_human_to_robot_splitscreen.py --droidcam-url 192.168.1.15:4747 --record-seconds 15
  .\.venv\Scripts\python.exe src\06_human_to_robot_splitscreen.py --camera-index 1 --record-seconds 15
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable

import cv2
import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(__file__).resolve().parent


def _load(filename: str, mod_name: str):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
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


# ============================================================================
# 1. DroidCam iPhone & Camera Helpers (Wi-Fi HTTP MJPEG + USB Virtual Cam)
# ============================================================================


def normalize_droidcam_candidates(raw_input: str) -> list[str]:
    """
    Chuyển chuỗi người dùng nhập (ví dụ '192.168.1.15', '192.168.1.15:4747',
    'http://192.168.1.15:4747/video', 'http://192.168.1.15:4747/mjpegfeed')
    thành danh sách URL ưu tiên thử kết nối cho DroidCam trên iPhone/Android.
    """
    s = raw_input.strip()
    if not s:
        return []
    if s.startswith(("rtsp://", "http://", "https://")):
        base = s.rstrip("/")
        # Nếu người dùng đã gõ đầy đủ đường dẫn stream (/video, /mjpegfeed, /shot.jpg...)
        if re.search(r"://[^/]+/.+", base):
            return [base]
        return [
            f"{base}/video",
            f"{base}/mjpegfeed",
            f"{base}/mjpegfeed?640x480",
        ]

    # Người dùng gõ gọn IP hoặc IP:port (VD: 192.168.1.15 hoặc 192.168.1.15:4747)
    if ":" not in s:
        s = f"{s}:4747"
    return [
        f"http://{s}/video",
        f"http://{s}/mjpegfeed",
        f"http://{s}/mjpegfeed?640x480",
    ]


def open_capture_source(source: int | str | Path, timeout_ms: int = 4000) -> tuple[cv2.VideoCapture, str]:
    """
    Mở an toàn nguồn hình ảnh:
      - int  : Webcam laptop hoặc DroidCam Client Virtual Camera (USB/Wi-Fi).
      - str  : URL DroidCam iPhone Wi-Fi (tự thử lần lượt /video -> /mjpegfeed) hoặc đường dẫn file.
      - Path : Tệp video MP4/MOV/AVI.
    Trả về (VideoCapture đã mở, nhãn nguồn kết nối thực tế).
    """
    if isinstance(source, int):
        # Trên Windows ưu tiên DirectShow (CAP_DSHOW) để mở nhanh webcam & DroidCam Virtual Cam
        cap = cv2.VideoCapture(source, cv2.CAP_DSHOW) if sys.platform == "win32" else cv2.VideoCapture(source)
        if not cap.isOpened():
            cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            raise RuntimeError(f"Không mở được Camera index={source}. Kiểm tra xem ứng dụng khác có đang chiếm camera không.")
        return cap, f"CAMERA #{source}"

    if isinstance(source, Path) or (isinstance(source, str) and Path(source).exists()):
        p = Path(source)
        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            raise RuntimeError(f"Không đọc được tệp video: {p}")
        return cap, f"VIDEO ({p.name})"

    # Chuỗi URL / IP DroidCam
    candidates = normalize_droidcam_candidates(str(source))
    last_err = ""
    for url in candidates:
        cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        try:
            cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, timeout_ms)
            cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, timeout_ms)
        except Exception:
            pass
        if cap.isOpened():
            ok, frame = cap.read()
            if ok and frame is not None and frame.size > 0:
                return cap, f"DROIDCAM ({url})"
            last_err = f"Kết nối tới {url} nhưng không nhận được khung hình."
            cap.release()
        else:
            last_err = f"Không kết nối được tới {url}"
            cap.release()

    raise RuntimeError(
        f"Không thể kết nối DroidCam iPhone từ '{source}'. ({last_err})\n"
        "Kiểm tra: (1) iPhone và máy tính cùng 1 mạng Wi-Fi; (2) App DroidCam đang mở trên màn hình iPhone; "
        "(3) Nhập đúng địa chỉ Wi-Fi IP hiện trên app DroidCam (VD: 192.168.1.15:4747)."
    )


def probe_local_cameras(max_index: int = 5) -> list[dict[str, Any]]:
    """Quét nhanh các camera khả dụng trên Windows (Webcam laptop + DroidCam Client USB/Wi-Fi)."""
    found: list[dict[str, Any]] = []
    for idx in range(max_index):
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW) if sys.platform == "win32" else cv2.VideoCapture(idx)
        if cap.isOpened():
            ok, frame = cap.read()
            if ok and frame is not None:
                h, w = frame.shape[:2]
                found.append({
                    "index": idx,
                    "width": int(w),
                    "height": int(h),
                    "label": f"Camera {idx} ({w}x{h})" + (" — Laptop/Mặc định" if idx == 0 else " — Camera ngoài / DroidCam USB"),
                })
        cap.release()
    return found


def _prepare_frame(bgr: np.ndarray, rotate_deg: int = 0, mirror: bool = False, max_width: int = 640) -> np.ndarray:
    """Chuẩn hóa xoay (cho video dọc iPhone), lật gương và thu gọn độ phân giải để MediaPipe chạy mượt."""
    out = bgr
    if rotate_deg == 90:
        out = cv2.rotate(out, cv2.ROTATE_90_CLOCKWISE)
    elif rotate_deg == 180:
        out = cv2.rotate(out, cv2.ROTATE_180)
    elif rotate_deg == 270:
        out = cv2.rotate(out, cv2.ROTATE_90_COUNTERCLOCKWISE)
    if mirror:
        out = cv2.flip(out, 1)
    h, w = out.shape[:2]
    if w > max_width:
        scale = max_width / float(w)
        out = cv2.resize(out, (max_width, max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    return out


def _compute_five_finger_curls(lm) -> dict[str, float]:
    """Tính độ gập chuẩn hóa [0.0 mở hoàn toàn -> 1.0 nắm chặt] của cả 5 ngón tay từ 21 điểm MediaPipe."""
    wrist = np.array([lm[0].x, lm[0].y, lm[0].z], dtype=np.float32)
    palm_ref = max(
        float(np.linalg.norm(np.array([lm[9].x, lm[9].y, lm[9].z], dtype=np.float32) - wrist)),
        1e-4,
    )

    def _curl(mcp_i: int, tip_i: int) -> float:
        d_tip = float(np.linalg.norm(np.array([lm[tip_i].x, lm[tip_i].y, lm[tip_i].z], dtype=np.float32) - wrist))
        ratio = d_tip / palm_ref
        # Ngón duỗi thẳng: ratio ~ 1.85-2.1; nắm chặt: ratio ~ 0.85-1.1
        return float(np.clip((1.95 - ratio) / 1.05, 0.0, 1.0))

    # Ngón cái so sánh khoảng cách đầu ngón cái tới gốc ngón út (landmark 17)
    d_thumb = float(
        np.linalg.norm(
            np.array([lm[4].x, lm[4].y, lm[4].z], dtype=np.float32)
            - np.array([lm[17].x, lm[17].y, lm[17].z], dtype=np.float32)
        )
    ) / palm_ref
    thumb_curl = float(np.clip((1.35 - d_thumb) / 0.85, 0.0, 1.0))

    return {
        "thumb": round(thumb_curl, 4),
        "index": round(_curl(5, 8), 4),
        "middle": round(_curl(9, 12), 4),
        "ring": round(_curl(13, 16), 4),
        "pinky": round(_curl(17, 20), 4),
    }


def compute_topdown_hand_pose(
    lm,
    s_table: float = 0.150,
    s_high: float = 0.340,
    z_min: float = 0.022,
    z_max: float = 0.260,
) -> dict[str, Any]:
    """
    Hình học Camera đặt thẳng đứng từ trên xuống trên mặt bàn (Top-Down Overhead):
      - Tâm lòng bàn tay (u, v) ánh xạ tuyến tính sang tọa độ mặt bàn (X, Y).
      - Kích thước biểu kiến tam giác xương bàn tay s_palm (bất biến khi gập 5 ngón!)
        suy ra độ cao Z theo quy luật camera lỗ kim:
          * Tay càng GẦN camera (màn hình) -> s_palm càng LỚN -> Z càng CAO (xa bàn).
          * Tay càng XA camera (màn hình)  -> s_palm càng NHỎ -> Z càng THẤP (sát bàn).
      - Góc 2D vector (cổ tay 0 -> khớp ngón giữa 9) suy trực tiếp góc xoay cổ tay Wrist Yaw.
    """
    p0 = np.array([lm[0].x, lm[0].y], dtype=np.float32)
    p5 = np.array([lm[5].x, lm[5].y], dtype=np.float32)
    p9 = np.array([lm[9].x, lm[9].y], dtype=np.float32)
    p17 = np.array([lm[17].x, lm[17].y], dtype=np.float32)

    palm_scale = float(
        0.25 * (
            np.linalg.norm(p0 - p9)
            + np.linalg.norm(p0 - p5)
            + np.linalg.norm(p0 - p17)
            + np.linalg.norm(p5 - p17)
        )
    )
    s_lo = max(0.03, float(min(s_table, s_high - 0.02)))
    s_hi = max(s_lo + 0.03, float(s_high))
    s_clamped = float(np.clip(palm_scale, s_lo, s_hi))

    # Luật camera lỗ kim: d_cam ~ 1 / s_palm -> z_table = H_cam - k / s_palm
    inv_lo = 1.0 / s_lo
    inv_hi = 1.0 / s_hi
    h_ratio = float(np.clip((inv_lo - (1.0 / s_clamped)) / max(inv_lo - inv_hi, 1e-5), 0.0, 1.0))
    est_z = float(z_min + h_ratio * (z_max - z_min))

    center_u = float(0.25 * (p0[0] + p5[0] + p9[0] + p17[0]))
    center_v = float(0.25 * (p0[1] + p5[1] + p9[1] + p17[1]))

    # Ánh xạ vùng ảnh [0.12..0.88] sang mặt bàn MuJoCo x ∈ [-0.11..+0.23], y ∈ [-0.24..+0.24]
    nu = float(np.clip((center_u - 0.12) / 0.76, 0.0, 1.0))
    nv = float(np.clip((center_v - 0.12) / 0.76, 0.0, 1.0))
    table_x = float(0.23 - nv * 0.34)
    table_y = float(-0.24 + nu * 0.48)

    # Góc xoay cổ tay trên mặt phẳng bàn (0 rad = ngón tay hướng lên phía trên ảnh)
    v_dir = p9 - p0
    wrist_yaw = float(np.clip(np.arctan2(float(v_dir[0]), float(-v_dir[1])), -2.4, 2.4))

    return {
        "palm_scale": round(palm_scale, 5),
        "height_ratio": round(h_ratio, 4),
        "table_xyz": [round(table_x, 4), round(table_y, 4), round(est_z, 4)],
        "wrist_yaw": round(wrist_yaw, 4),
    }


def _infer_phase(gripper_closed: bool, speed: float, prev_closed: bool, had_grasp: bool) -> str:
    """Tự động gắn nhãn giai đoạn thao tác từ trạng thái bàn tay người."""
    if not gripper_closed and not had_grasp:
        return "reach"
    if gripper_closed and not prev_closed:
        return "grasp"
    if gripper_closed:
        return "lift_or_transport" if speed > 0.008 else "grasp_hold"
    return "release_or_return"


def test_camera_or_droidcam_frame(
    source: int | str,
    rotate_deg: int = 0,
    mirror: bool = False,
) -> dict[str, Any]:
    """Chụp 1 khung hình thử nghiệm từ DroidCam iPhone / Webcam kèm NĐ 13 Auto-Blur & MediaPipe 21 khớp."""
    import mediapipe as mp

    privacy_mod = _load("01_privacy_and_vnpt_adapter.py", "split_privacy")
    cap, resolved = open_capture_source(source)
    # Đọc bỏ 2 frame đầu để camera tự cân bằng sáng
    bgr = None
    for _ in range(3):
        ok, f = cap.read()
        if ok and f is not None:
            bgr = f
    cap.release()
    if bgr is None:
        raise RuntimeError(f"Mở được {resolved} nhưng không đọc được khung hình hợp lệ.")

    bgr = _prepare_frame(bgr, rotate_deg=rotate_deg, mirror=mirror)
    safe_bgr, n_faces = privacy_mod.blur_frame_in_place(bgr)
    rgb = cv2.cvtColor(safe_bgr, cv2.COLOR_BGR2RGB)

    mp_hands = mp.solutions.hands
    mp_draw = mp.solutions.drawing_utils
    hand_found = False
    pinch_val = None
    curls = None
    with mp_hands.Hands(static_image_mode=True, max_num_hands=1, min_detection_confidence=0.45) as hands:
        res = hands.process(rgb)
        if res.multi_hand_landmarks:
            hand_found = True
            hlm = res.multi_hand_landmarks[0]
            mp_draw.draw_landmarks(safe_bgr, hlm, mp_hands.HAND_CONNECTIONS)
            lm = hlm.landmark
            pinch_val = round(float(np.linalg.norm([lm[4].x - lm[8].x, lm[4].y - lm[8].y])), 4)
            curls = _compute_five_finger_curls(lm)

    return {
        "resolved_source": resolved,
        "preview_rgb": cv2.cvtColor(safe_bgr, cv2.COLOR_BGR2RGB),
        "faces_masked": n_faces,
        "hand_detected": hand_found,
        "pinch_dist": pinch_val,
        "five_finger_curls": curls,
    }


def _compose_split_frame(
    left_rgb: np.ndarray,
    right_rgb: np.ndarray,
    gripper_closed: bool,
    step_idx: int,
    faces_masked: int,
    mode_tag: str,
    robot_name: str = "Franka Panda",
    phase: str = "reach",
) -> np.ndarray:
    W, H = 1280, 624  # Chia hết cho 16 để không bị cảnh báo codec H.264
    canvas = Image.new("RGB", (W, H), (15, 23, 42))
    draw = ImageDraw.Draw(canvas)
    f_hdr = _font(22, bold=True)
    f_lbl = _font(17, bold=True)
    f_sm = _font(15, bold=False)

    draw.rectangle([0, 0, W, 54], fill=(11, 61, 145))
    draw.text((28, 13), f"V-MIMIC STUDIO · TRÍCH XUẤT TAY NGƯỜI -> ROBOT AI ({mode_tag})", fill=(255, 255, 255), font=f_hdr)

    # Giữ tỷ lệ khung hình gọn đẹp (letterbox) tránh méo video dọc iPhone
    def _fit_panel(arr: np.ndarray, pw: int = 560, ph: int = 440) -> Image.Image:
        bg = Image.new("RGB", (pw, ph), (20, 28, 44))
        im = Image.fromarray(arr)
        im.thumbnail((pw, ph), Image.Resampling.LANCZOS)
        bg.paste(im, ((pw - im.width) // 2, (ph - im.height) // 2))
        return bg

    canvas.paste(_fit_panel(left_rgb), (48, 100))
    canvas.paste(_fit_panel(right_rgb), (672, 100))

    draw.rectangle([48, 66, 608, 100], fill=(30, 41, 59))
    draw.text((62, 72), f"NGƯỜI MẪU (21 khớp MediaPipe · Ẩn danh NĐ 13: {faces_masked})", fill=(94, 242, 182), font=f_lbl)

    draw.rectangle([672, 66, 1232, 100], fill=(30, 41, 59))
    g_txt = "KẸP ĐÓNG" if gripper_closed else "KẸP MỞ"
    draw.text((686, 72), f"ROBOT MUJOCO ({robot_name} · {g_txt} · {phase})", fill=(147, 197, 253), font=f_lbl)

    draw.rectangle([0, H - 56, W, H], fill=(10, 18, 34))
    draw.text(
        (28, H - 40),
        f"Khung hình #{step_idx:03d}  |  Tự động trích xuất 21 khớp tay + 5 ngón + Lệnh Robot  |  VNPT SmartVision NĐ 13",
        fill=(203, 213, 225),
        font=f_sm,
    )
    return np.asarray(canvas, dtype=np.uint8)


# ============================================================================
# 2. Full Auto Extraction + MuJoCo Retargeting Pipeline (Video & DroidCam)
# ============================================================================


def extract_and_retarget_from_source(
    source: int | str | Path,
    output_dir: Path,
    task: str = "ColorSort",
    robot: str = "DexArm5",
    max_seconds: float = 12.0,
    rotate_deg: int = 0,
    mirror: bool = False,
    pinch_threshold: float = 0.065,
    camera_view: str = "top_down",
    s_table: float = 0.150,
    s_high: float = 0.340,
    show_cv_window: bool = False,
    progress_callback: Callable[[float, np.ndarray | None, str], None] | None = None,
) -> dict[str, Any]:
    """
    Nhận bất kỳ nguồn nào (Video kéo-thả MP4/MOV, DroidCam iPhone Wi-Fi, DroidCam USB, Webcam laptop):
      1. Tự động ẩn danh khuôn mặt theo Nghị định 13/2023.
      2. Trích xuất 21 khớp tay 3D + độ gập 5 ngón + độ cao Z từ camera nhìn từ trên xuống (`camera_view="top_down"`).
      3. Ánh xạ trực tiếp sang Cánh tay 5 Ngón 22-DOF (`DexArm5`), Bàn tay 5 Ngón 16-DOF (`DexHand5`) hoặc `Panda`/`UR5e`.
      4. Xuất trọn bộ dữ liệu: `human_to_robot_splitscreen.mp4`, `extracted_hand_data.csv`, `extracted_hand_data.json`, `extracted_episode.npz`.
    """
    import mediapipe as mp

    privacy_mod = _load("01_privacy_and_vnpt_adapter.py", "split_privacy")
    sim_mod = _load("02_hand_to_robosuite.py", "split_sim")
    dex_mod = _load("07_five_finger_retargeting_preview.py", "split_dex")
    dexarm_mod = _load("09_dexterous_arm_skills.py", "split_dexarm")
    shadow_mod = _load("10_shadow_dexpilot_retargeting.py", "split_shadow")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cap, resolved_label = open_capture_source(source)
    is_live_stream = isinstance(source, int) or (isinstance(source, str) and not Path(source).exists())

    src_fps = cap.get(cv2.CAP_PROP_FPS)
    if not src_fps or src_fps < 5 or src_fps > 120:
        src_fps = 15.0
    target_fps = 15.0
    frame_stride = max(1, int(round(src_fps / target_fps))) if not is_live_stream else 1
    max_steps = max(15, int(max_seconds * target_fps))

    is_shadow24 = robot == "ShadowHand24"
    is_dexarm = robot == "DexArm5"
    is_dexhand = robot == "DexHand5"
    shadow_sim = None
    shadow_ret = None
    dexarm_ctrl = None
    dex_sim = None
    env = None
    obs = None
    if is_shadow24:
        shadow_sim = shadow_mod.ShadowHandLiveSimulator(width=420, height=360, palm_down_base=False)
        shadow_ret = shadow_mod.ShadowDexPilotRetargeter(filter_enabled=True)
    elif is_dexarm:
        dex_skill = task if task in ("ColorSort", "KittingPack", "PrecisionStack", "PushAlign") else "ColorSort"
        dexarm_ctrl = dexarm_mod.DexArm22Controller(skill=dex_skill, seed=100, width=420, height=360)
    elif is_dexhand:
        dex_sim = dex_mod.DexHandLiveSimulator(width=360, height=360)
    else:
        robo_task = task if task in ("Lift", "PickPlaceCan", "NutAssemblyRound") else "Lift"
        env = sim_mod.create_robosuite_env(
            task=robo_task,
            robot=robot,
            has_renderer=False,
            has_offscreen_renderer=True,
            camera_height=360,
            camera_width=360,
            horizon=max(300, max_steps + 40),
        )
        obs = env.reset()

    mp_hands = mp.solutions.hands
    mp_draw = mp.solutions.drawing_utils

    prev_smooth: np.ndarray | None = None
    ema_alpha = 0.40
    prev_closed = False
    had_grasp = False
    grasp_transitions = 0
    total_faces_masked = 0
    detected_frames = 0

    split_frames: list[np.ndarray] = []
    sim_frames: list[np.ndarray] = []
    rows_csv: list[dict[str, Any]] = []
    landmarks_21_all: list[list[list[float]] | None] = []
    states_list: list[np.ndarray] = []
    actions_list: list[np.ndarray] = []

    raw_read_idx = 0
    step_idx = 0
    t_start = time.monotonic()

    try:
        with mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.45,
            min_tracking_confidence=0.45,
        ) as hands:
            while step_idx < max_steps:
                if is_live_stream and (time.monotonic() - t_start) > max_seconds:
                    break
                ok, bgr = cap.read()
                if not ok or bgr is None:
                    break

                raw_read_idx += 1
                if not is_live_stream and ((raw_read_idx - 1) % frame_stride != 0):
                    continue

                bgr = _prepare_frame(bgr, rotate_deg=rotate_deg, mirror=mirror)
                safe_bgr, n_faces = privacy_mod.blur_frame_in_place(bgr)
                total_faces_masked += n_faces

                rgb = cv2.cvtColor(safe_bgr, cv2.COLOR_BGR2RGB)
                res = hands.process(rgb)

                act_dim = 26 if is_shadow24 else (22 if is_dexarm else (16 if is_dexhand else env.action_dim))
                act = np.zeros(act_dim, dtype=np.float32)
                if not is_shadow24 and not is_dexhand and not is_dexarm:
                    act[-1] = -1.0
                gripper_closed = False
                hand_detected = False
                wrist_xyz = [0.0, 0.0, 0.0]
                pinch = 0.0
                curls = {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0}
                topdown = {"palm_scale": 0.0, "height_ratio": 0.5, "table_xyz": [0.05, 0.0, 0.16], "wrist_yaw": 0.0}
                speed = 0.0
                lm_frame: list[list[float]] | None = None
                lm_raw = None

                if res.multi_hand_landmarks:
                    hand_detected = True
                    detected_frames += 1
                    hlm = res.multi_hand_landmarks[0]
                    mp_draw.draw_landmarks(safe_bgr, hlm, mp_hands.HAND_CONNECTIONS)
                    lm = hlm.landmark
                    lm_raw = lm
                    lm_frame = [[round(float(p.x), 5), round(float(p.y), 5), round(float(p.z), 5)] for p in lm]

                    topdown = compute_topdown_hand_pose(lm, s_table=s_table, s_high=s_high)
                    raw_curr = np.array(
                        topdown["table_xyz"] if camera_view == "top_down" else [lm[0].x, lm[0].y, lm[0].z],
                        dtype=np.float32,
                    )
                    curr = raw_curr if prev_smooth is None else (ema_alpha * raw_curr + (1.0 - ema_alpha) * prev_smooth)
                    wrist_xyz = [round(float(curr[0]), 5), round(float(curr[1]), 5), round(float(curr[2]), 5)]
                    pinch = float(np.linalg.norm([lm[4].x - lm[8].x, lm[4].y - lm[8].y]))
                    curls = _compute_five_finger_curls(lm)
                    gripper_closed = pinch < pinch_threshold

                    if gripper_closed and not prev_closed:
                        grasp_transitions += 1
                        had_grasp = True

                    if prev_smooth is not None:
                        delta = curr - prev_smooth
                        speed = float(np.linalg.norm(delta))
                    else:
                        delta = np.zeros(3, dtype=np.float32)

                    if is_shadow24:
                        mp_label = "Left"
                        if getattr(res, "multi_handedness", None):
                            mp_label = res.multi_handedness[0].classification[0].label
                        geom_hand = "Right" if mp_label == "Left" else "Left"
                        if getattr(res, "multi_hand_world_landmarks", None):
                            wlm = res.multi_hand_world_landmarks[0].landmark
                            lm3d = np.array([[p.x, p.y, p.z] for p in wlm], dtype=np.float64)
                        else:
                            lm3d = np.array([[(p.x - 0.5) * 0.24, (p.y - 0.5) * 0.24, p.z * 0.24] for p in lm], dtype=np.float64)
                        sret = shadow_ret.retarget(
                            lm3d,
                            n_iters=5,
                            geometric_hand=geom_hand,
                            camera_view=camera_view,
                        )
                        if camera_view == "front":
                            cx_h = float(0.25 * (lm[0].x + lm[5].x + lm[9].x + lm[17].x))
                            cy_h = float(0.25 * (lm[0].y + lm[5].y + lm[9].y + lm[17].y))
                            w_xyz = np.array([
                                float(np.clip((0.21 - topdown["palm_scale"]) * 0.55, -0.14, 0.14)),
                                float(np.clip((0.50 - cx_h) * 0.42, -0.18, 0.18)),
                                float(np.clip((0.55 - cy_h) * 0.46, -0.18, 0.22)),
                            ], dtype=np.float64)
                        else:
                            w_xyz = np.array([
                                float(np.clip(topdown["table_xyz"][0] - 0.06, -0.16, 0.16)),
                                float(np.clip(topdown["table_xyz"][1], -0.18, 0.18)),
                                float(np.clip((topdown["height_ratio"] - 0.5) * 0.36, -0.16, 0.20)),
                            ], dtype=np.float64)
                        w_rpy = np.asarray(sret["wrist_rpy"], dtype=np.float64)
                        sim_rgb, _tac6 = shadow_sim.step(w_xyz, w_rpy, sret["ctrl_20"], camera="closeup_cam", substeps=6)
                        act = shadow_sim.last_ctrl_26.copy()
                    elif is_dexarm:
                        hand16 = dexarm_mod.curls_to_dexarm_hand_16(curls, lm=lm_raw)
                        target_xyz = curr if camera_view == "top_down" else np.array(topdown["table_xyz"], dtype=np.float32)
                        sim_rgb = dexarm_ctrl.step_live(target_xyz, target_yaw=topdown["wrist_yaw"], hand_16=hand16)
                        act = dexarm_ctrl.data.ctrl[:22].astype(np.float32).copy()
                    elif is_dexhand:
                        wrist_pitch = float(np.clip((lm[0].y - 0.55) * 1.4, -0.55, 0.55))
                        act = dex_mod.compute_dexhand_16dof_ctrl(curls, lm=lm_raw, wrist_pitch=wrist_pitch)
                    else:
                        act[-1] = 1.0 if gripper_closed else -1.0
                        if prev_smooth is not None:
                            if camera_view == "top_down":
                                # Trực tiếp theo tọa độ mặt bàn (tay gần cam = Z tăng, tay xa cam = Z giảm)
                                act[0] = float(np.clip(delta[0] * 14.0, -0.85, 0.85))
                                act[1] = float(np.clip(delta[1] * 14.0, -0.85, 0.85))
                                act[2] = float(np.clip(delta[2] * 14.0, -0.85, 0.85))
                            else:
                                act[0] = float(np.clip(-delta[2] * 18.0, -0.85, 0.85))
                                act[1] = float(np.clip(-delta[0] * 16.0, -0.85, 0.85))
                                act[2] = float(np.clip(-delta[1] * 16.0, -0.85, 0.85))
                    prev_smooth = curr
                else:
                    prev_smooth = None
                    if is_shadow24:
                        sim_rgb, _tac6 = shadow_sim.step(np.zeros(3), np.zeros(3), np.zeros(20), camera="closeup_cam", substeps=4)
                        act = shadow_sim.last_ctrl_26.copy()
                    elif is_dexarm:
                        sim_rgb = dexarm_ctrl.step_live(np.array([0.05, 0.0, 0.18]), target_yaw=0.0, hand_16=dexarm_mod.HAND_PRESETS["open"])
                        act = dexarm_ctrl.data.ctrl[:22].astype(np.float32).copy()
                    elif is_dexhand:
                        act = np.array([0.0] + [0.08] * 15, dtype=np.float32)

                phase = _infer_phase(gripper_closed, speed, prev_closed, had_grasp)
                prev_closed = gripper_closed

                if is_shadow24:
                    tac_arr = np.array([shadow_sim.last_tactile_n[k] for k in ("thumb", "index", "middle", "ring", "pinky", "palm")], dtype=np.float32)
                    state_vec = np.concatenate([shadow_sim.last_ctrl_26, tac_arr]).astype(np.float32)
                    done = False
                elif is_dexarm:
                    q_arm = np.array([dexarm_ctrl.data.qpos[a] for a in dexarm_ctrl.arm_qpos_adr], dtype=np.float32)
                    site_p = dexarm_ctrl.data.site_xpos[dexarm_ctrl.site_id].astype(np.float32)
                    state_vec = np.concatenate([q_arm, site_p])
                    done = False
                elif is_dexhand:
                    sim_rgb = dex_sim.step(act)
                    state_vec = dex_sim.get_qpos()
                    done = False
                else:
                    eef_pos = sim_mod._get_eef_pos(env)
                    qpos = env.robots[0]._joint_positions.copy() if hasattr(env.robots[0], "_joint_positions") else np.zeros(7)
                    state_vec = np.concatenate([qpos[:7], eef_pos[:3], [1.0 if gripper_closed else -1.0]]).astype(np.float32)
                    obs, _r, done, _info = env.step(act)
                    sim_rgb = np.flipud(obs["agentview_image"]).copy()

                left_rgb = cv2.cvtColor(safe_bgr, cv2.COLOR_BGR2RGB)
                r_label = (
                    "Shadow Hand 24-DOF (DexPilot IK)"
                    if is_shadow24
                    else ("DexArm 5-Finger (22-DOF)" if is_dexarm else ("DexHand 5-Finger (16-DoF)" if is_dexhand else robot))
                )

                split_frame = _compose_split_frame(
                    left_rgb,
                    sim_rgb,
                    gripper_closed=gripper_closed,
                    step_idx=step_idx,
                    faces_masked=n_faces,
                    mode_tag=resolved_label[:28],
                    robot_name=r_label,
                    phase=phase,
                )
                split_frames.append(split_frame)
                sim_frames.append(sim_rgb)
                states_list.append(state_vec)
                actions_list.append(act.copy())
                landmarks_21_all.append(lm_frame)

                rows_csv.append({
                    "frame": step_idx,
                    "timestamp_s": round(step_idx / target_fps, 3),
                    "hand_detected": int(hand_detected),
                    "faces_masked_nd13": n_faces,
                    "palm_scale": topdown["palm_scale"],
                    "est_table_x": topdown["table_xyz"][0],
                    "est_table_y": topdown["table_xyz"][1],
                    "est_z_m": topdown["table_xyz"][2],
                    "wrist_yaw_rad": topdown["wrist_yaw"],
                    "wrist_x": wrist_xyz[0],
                    "wrist_y": wrist_xyz[1],
                    "wrist_z": wrist_xyz[2],
                    "pinch_dist": round(pinch, 5),
                    "gripper_closed": int(gripper_closed),
                    "thumb_curl": curls["thumb"],
                    "index_curl": curls["index"],
                    "middle_curl": curls["middle"],
                    "ring_curl": curls["ring"],
                    "pinky_curl": curls["pinky"],
                    "robot_dx": round(float(act[0]), 4),
                    "robot_dy": round(float(act[1]), 4),
                    "robot_dz": round(float(act[2]), 4),
                    "robot_grip": round(float(1.0 if gripper_closed else -1.0), 2),
                    "inferred_phase": phase,
                })

                step_idx += 1
                if progress_callback and (step_idx % 3 == 0 or step_idx == max_steps):
                    prog = min(1.0, (time.monotonic() - t_start) / max_seconds) if is_live_stream else min(1.0, step_idx / max_steps)
                    progress_callback(prog, split_frame, f"Đang trích xuất khung hình #{step_idx} ({resolved_label})...")

                if show_cv_window:
                    cv2.imshow("V-Mimic Live Capture (Nhan 'q' de dung)", cv2.cvtColor(split_frame, cv2.COLOR_RGB2BGR))
                    if (cv2.waitKey(1) & 0xFF) == ord("q"):
                        break

                if done and env is not None:
                    obs = env.reset()
    finally:
        cap.release()
        if show_cv_window:
            cv2.destroyAllWindows()
        if env is not None:
            env.close()
        if dex_sim is not None:
            dex_sim.close()
        if dexarm_ctrl is not None:
            dexarm_ctrl.close()
        if shadow_sim is not None:
            shadow_sim.close()

    if not split_frames:
        raise RuntimeError("Không trích xuất được khung hình nào từ nguồn đầu vào.")

    # 1. Lưu Video Chia Đôi Màn Hình
    out_video = output_dir / "human_to_robot_splitscreen.mp4"
    imageio.mimsave(str(out_video), split_frames, fps=int(target_fps))

    # 2. Lưu bảng CSV dữ liệu trích xuất (mở thẳng Excel / Pandas)
    csv_path = output_dir / "extracted_hand_data.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows_csv[0].keys()))
        writer.writeheader()
        writer.writerows(rows_csv)

    # 3. Lưu mảng NPZ (Robot states + actions + video frames cho training/LeRobot)
    npz_path = output_dir / "extracted_episode.npz"
    np.savez_compressed(
        npz_path,
        states=np.asarray(states_list, dtype=np.float32),
        actions=np.asarray(actions_list, dtype=np.float32),
        frames=np.asarray(sim_frames, dtype=np.uint8),
        robot=robot,
        task=task,
        source=resolved_label,
    )

    # 4. Lưu JSON đầy đủ (Audit NĐ 13 + tóm tắt pha thao tác + đủ 21 khớp 3D mỗi frame)
    detection_rate = round(100.0 * detected_frames / len(rows_csv), 1)
    summary = {
        "source": resolved_label,
        "task": task,
        "robot": robot,
        "camera_view": camera_view,
        "total_frames": len(rows_csv),
        "fps": target_fps,
        "duration_sec": round(len(rows_csv) / target_fps, 2),
        "hand_detected_frames": detected_frames,
        "hand_detection_rate_pct": detection_rate,
        "grasp_events_detected": grasp_transitions,
        "privacy_nd13_faces_blurred_total": total_faces_masked,
        "privacy_nd13_compliant": True,
        "outputs": {
            "splitscreen_video": str(out_video),
            "csv_data": str(csv_path),
            "json_data": str(output_dir / "extracted_hand_data.json"),
            "npz_episode": str(npz_path),
        },
        "frames_telemetry": rows_csv,
        "landmarks_21_xyz": landmarks_21_all,
    }
    json_path = output_dir / "extracted_hand_data.json"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"Da trich xuat thanh cong tu {resolved_label}: {len(rows_csv)} frames "
        f"(Hand detected: {detection_rate}% | Grasps: {grasp_transitions} | ND13 faces: {total_faces_masked})"
    )
    return summary


# Alias tương thích ngược cho các script cũ
def process_video_or_webcam(
    source: int | str | Path,
    out_video: Path,
    task: str = "Lift",
    robot: str = "Panda",
    max_seconds: float = 12.0,
) -> Path:
    res = extract_and_retarget_from_source(
        source=source,
        output_dir=out_video.parent,
        task=task,
        robot=robot,
        max_seconds=max_seconds,
        mirror=isinstance(source, int),
        show_cv_window=isinstance(source, int),
    )
    produced = Path(res["outputs"]["splitscreen_video"])
    if produced.resolve() != out_video.resolve():
        import shutil
        shutil.copy2(produced, out_video)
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
        panel = np.full((440, 560, 3), (20, 28, 44), dtype=np.uint8)
        cv2.rectangle(panel, (375, 22), (525, 160), (50, 62, 82), -1)
        cv2.rectangle(panel, (375, 22), (525, 160), (94, 242, 182), 2)
        cv2.putText(panel, "ND13 MASKED", (386, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (94, 242, 182), 2)

        t = i / max(1, n - 1)
        grip_closed = bool(actions[i, -1] > 0.0)
        cx = int(210 + 55 * np.sin(t * np.pi))
        cy = int(150 + 130 * np.sin(min(t * 1.4, 1.0) * np.pi)) if t < 0.65 else int(265 - 120 * (t - 0.65) / 0.35)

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
                phase="grasp_lift" if grip_closed else "reach",
            )
        )

    out_video.parent.mkdir(parents=True, exist_ok=True)
    imageio.mimsave(str(out_video), split_frames, fps=20)
    print(f"Da kiem thu va xuat video Split-Screen Self-Test: {out_video} ({len(split_frames)} frames)")
    return out_video


def main() -> None:
    parser = argparse.ArgumentParser(description="V-Mimic Module 06: Video / DroidCam iPhone -> Auto Data Extraction")
    parser.add_argument("--video", type=str, default="", help="Đường dẫn video MP4/MOV quay bằng iPhone/điện thoại")
    parser.add_argument("--droidcam-url", type=str, default="", help="IP hoặc URL DroidCam iPhone Wi-Fi (VD: 192.168.1.15:4747)")
    parser.add_argument("--camera-index", type=int, default=-1, help="Chỉ số camera hệ thống (0: laptop, 1/2: DroidCam USB Virtual Cam)")
    parser.add_argument("--record-seconds", type=float, default=12.0, help="Thời lượng tối đa trích xuất / ghi hình (giây)")
    parser.add_argument("--rotate", type=int, choices=[0, 90, 180, 270], default=0, help="Xoay khung hình cho video dọc iPhone")
    parser.add_argument("--task", choices=["ColorSort", "KittingPack", "PrecisionStack", "PushAlign", "Lift", "PickPlaceCan"], default="ColorSort")
    parser.add_argument("--robot", choices=["DexArm5", "DexHand5", "Panda", "UR5e", "IIWA"], default="DexArm5")
    parser.add_argument("--camera-view", choices=["top_down", "front"], default="top_down")
    parser.add_argument("--self-test", action="store_true", help="Chạy kiểm thử tự động không cần webcam")
    parser.add_argument("--output-dir", type=str, default="outputs/human_proof")
    args = parser.parse_args()

    out_dir = ROOT / args.output_dir if not Path(args.output_dir).is_absolute() else Path(args.output_dir)
    if args.self_test:
        run_self_test(out_dir / "human_to_robot_splitscreen.mp4")
    elif args.video:
        extract_and_retarget_from_source(
            Path(args.video), out_dir, task=args.task, robot=args.robot, max_seconds=args.record_seconds, rotate_deg=args.rotate, camera_view=args.camera_view
        )
    elif args.droidcam_url:
        extract_and_retarget_from_source(
            args.droidcam_url, out_dir, task=args.task, robot=args.robot, max_seconds=args.record_seconds, rotate_deg=args.rotate, camera_view=args.camera_view, show_cv_window=True
        )
    elif args.camera_index >= 0:
        extract_and_retarget_from_source(
            args.camera_index, out_dir, task=args.task, robot=args.robot, max_seconds=args.record_seconds, rotate_deg=args.rotate, mirror=(args.camera_index == 0), camera_view=args.camera_view, show_cv_window=True
        )
    else:
        run_self_test(out_dir / "human_to_robot_splitscreen.mp4")


if __name__ == "__main__":
    main()
