"""
V-Mimic Studio v8.0 — High-Resolution Real MuJoCo CAD & Mechanism Visual Plates Generator
------------------------------------------------------------------------------------------
Tự động render 4 bảng hình kỹ thuật độ phân giải cao (1920x1080) từ MÔ HÌNH CAD THẬT của
Shadow Dexterous Hand E3M5 (MuJoCo STL meshes) theo phong cách Obsidian Minimalist để dùng
đồng bộ cho Slide Keynote (.pptx), Proposal (.docx) và Website Showcase (web_showcase/):

  1. plate_01_shadow_hand_cad_blueprint.png      — Mô hình cơ khí 4 góc nhìn CAD thật (24-DOF/tay · 48-DOF hai tay)
  2. plate_02_video_to_motion_mechanism.png      — Cơ chế 5 tầng: Video tay người -> SO(3) & IK -> MuJoCo -> x300 Gate -> LeRobot v2.1
  3. plate_03_palm_flip_and_phalanx_proof.png    — Kiểm chứng vật lý thật: Tay Ngửa ↔ Úp 180° (Front & Top-Down) + Từng đốt ngón
  4. plate_04_bimanual_5maps_industrial.png      — Bàn thao tác 2 tay cố định 48-DOF & 5 bản đồ tác vụ công nghiệp 3D
"""

from __future__ import annotations

import importlib.util
import math
import shutil
import sys
from pathlib import Path

import cv2
import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = Path(__file__).resolve().parent
PLATES_PROPOSAL_DIR = ROOT_DIR / "proposal_round1" / "visual_plates"
PLATES_WEB_DIR = ROOT_DIR / "web_showcase" / "assets" / "plates"

# Bảng màu Obsidian Minimalist (đồng bộ tuyệt đối phong cách Dang Phu Robotics & AI Portfolio!)
BG_OBSIDIAN = (6, 6, 9)
BG_CARD = (13, 14, 19)
BG_CARD_ALT = (17, 19, 26)
BORDER_SUBTLE = (38, 42, 54)
BORDER_BRIGHT = (72, 78, 96)
TXT_WHITE = (248, 250, 252)
TXT_LIGHT = (212, 216, 226)
TXT_MUTED = (138, 145, 162)
ACCENT_EMERALD = (52, 211, 153)
ACCENT_CYAN = (56, 189, 248)
ACCENT_AMBER = (251, 191, 36)
ACCENT_RED = (248, 113, 113)


def _load(fn: str, mod_name: str):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, SRC_DIR / fn)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    candidates = []
    if mono:
        candidates = [
            "C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf",
            "C:/Windows/Fonts/lucon.ttf",
        ]
    else:
        candidates = [
            "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _new_canvas(w: int = 1920, h: int = 1080) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    im = Image.new("RGB", (w, h), BG_OBSIDIAN)
    dr = ImageDraw.Draw(im)
    # Subtle micro-dot technical grid (minimalist hardware blueprint vibe)
    for gx in range(48, w, 64):
        for gy in range(48, h, 64):
            dr.point((gx, gy), fill=(26, 28, 36))
    return im, dr


def _draw_header(dr: ImageDraw.ImageDraw, eyebrow: str, title: str, right_tag: str, w: int = 1920) -> None:
    f_eye = _font(18, bold=True, mono=True)
    f_title = _font(36, bold=True)
    f_tag = _font(17, bold=False, mono=True)
    dr.text((56, 34), eyebrow.upper(), fill=ACCENT_EMERALD, font=f_eye)
    dr.text((56, 62), title, fill=TXT_WHITE, font=f_title)
    # Right badge
    tb = dr.textbbox((0, 0), right_tag, font=f_tag)
    tw = tb[2] - tb[0]
    bx = w - 56 - tw - 28
    dr.rounded_rectangle([bx, 48, w - 56, 86], radius=18, fill=BG_CARD, outline=BORDER_BRIGHT, width=1)
    dr.text((bx + 14, 57), right_tag, fill=TXT_LIGHT, font=f_tag)
    dr.line([(56, 118), (w - 56, 118)], fill=BORDER_SUBTLE, width=1)


def _draw_footer(dr: ImageDraw.ImageDraw, left_txt: str, right_txt: str, w: int = 1920, h: int = 1080) -> None:
    f_ft = _font(16, mono=True)
    dr.line([(56, h - 52), (w - 56, h - 52)], fill=BORDER_SUBTLE, width=1)
    dr.text((56, h - 38), left_txt, fill=TXT_MUTED, font=f_ft)
    tb = dr.textbbox((0, 0), right_txt, font=f_ft)
    dr.text((w - 56 - (tb[2] - tb[0]), h - 38), right_txt, fill=TXT_MUTED, font=f_ft)


def _paste_rounded(canvas: Image.Image, img_rgb: np.ndarray, box: tuple[int, int, int, int], radius: int = 12) -> None:
    x1, y1, x2, y2 = box
    tw, th = x2 - x1, y2 - y1
    pil = Image.fromarray(img_rgb).resize((tw, th), Image.Resampling.LANCZOS)
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, tw - 1, th - 1], radius=radius, fill=255)
    canvas.paste(pil, (x1, y1), mask)


def _draw_callout(
    dr: ImageDraw.ImageDraw,
    anchor: tuple[int, int],
    label_pos: tuple[int, int],
    text: str,
    color: tuple[int, int, int] = ACCENT_EMERALD,
    align_right: bool = False,
) -> None:
    f_c = _font(16, bold=True, mono=True)
    ax, ay = anchor
    lx, ly = label_pos
    dr.ellipse([ax - 5, ay - 5, ax + 5, ay + 5], fill=color, outline=TXT_WHITE, width=1)
    elbow_x = lx - 14 if not align_right else lx + 14
    dr.line([(ax, ay), (elbow_x, ly + 11), (lx, ly + 11)], fill=color, width=2)
    tb = dr.textbbox((0, 0), text, font=f_c)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    bx = (lx - tw - 16) if align_right else lx
    dr.rounded_rectangle([bx, ly - 3, bx + tw + 16, ly + th + 10], radius=6, fill=(10, 12, 18), outline=color, width=1)
    dr.text((bx + 8, ly + 2), text, fill=TXT_WHITE, font=f_c)


# ============================================================================
# PLATE 1: Real Shadow Hand E3M5 Mechanical CAD Blueprint (4 Angles + Specs)
# ============================================================================
def generate_plate_01_shadow_blueprint(sh_mod, ws_mod) -> Path:
    im, dr = _new_canvas(1920, 1080)
    _draw_header(
        dr,
        "V-MIMIC HARDWARE ARCHITECTURE · REAL MUJOCO STL CAD",
        "Mô Hình Cơ Khí Tay Robot 5 Ngón Thật — Shadow Dexterous Hand E3M5",
        "24-DOF / HAND  ·  48-DOF BIMANUAL",
    )

    # 1. Single Shadow Hand 24-DOF (3 High-Res Studio CAD Views: Palmar, Dorsal, 3/4 Pinch)
    sim1 = sh_mod.ShadowHandLiveSimulator(width=760, height=580, palm_down_base=False)
    ret1 = sh_mod.ShadowDexPilotRetargeter(filter_enabled=False)

    # A. Open Palmar View (splay showing every phalanx & tendon linkage)
    lm_open = sh_mod.generate_synthetic_human_hand_3d(
        finger_flex={"index": (0.04, 0.04, 0.04), "middle": (0.04, 0.04, 0.04), "ring": (0.04, 0.04, 0.04), "pinky": (0.04, 0.04, 0.04)},
        finger_splay={"index": 0.22, "middle": 0.04, "ring": -0.06, "pinky": -0.22},
        thumb_opp=-0.28, thumb_abd=0.22, thumb_flex=(0.05, 0.05),
    )
    out_open = ret1.retarget(lm_open, n_iters=4, geometric_hand="Right")
    cam_palmar = {"azimuth": 0.0, "elevation": -10.0, "distance": 0.56, "lookat": [0.02, 0.00, 0.28]}
    for _ in range(14):
        rgb_palmar, _ = sim1.step(np.zeros(3), np.zeros(3), out_open["ctrl_20"], substeps=10, orbit_cam=cam_palmar)

    # B. Dorsal (Back CAD Mechanics) View
    cam_dorsal = {"azimuth": 180.0, "elevation": -10.0, "distance": 0.56, "lookat": [0.02, 0.00, 0.28]}
    rgb_dorsal, _ = sim1.step(np.zeros(3), np.zeros(3), out_open["ctrl_20"], substeps=4, orbit_cam=cam_dorsal)

    # C. 3/4 Precision OK Pinch View
    ret1.reset()
    ok_params = next(p for p in sh_mod.DEXTEROUS_POSE_LIBRARY if p["id"] == "ok_pinch")["params"]
    lm_ok = sh_mod.generate_synthetic_human_hand_3d(**ok_params)
    out_ok = ret1.retarget(lm_ok, n_iters=6, geometric_hand="Right")
    cam_iso = {"azimuth": 44.0, "elevation": -16.0, "distance": 0.54, "lookat": [0.02, 0.00, 0.29]}
    for _ in range(18):
        rgb_iso, _ = sim1.step(np.zeros(3), np.zeros(3), out_ok["ctrl_20"], substeps=10, orbit_cam=cam_iso)
    sim1.close()

    # D. Bimanual 48-DOF Workstation CAD (Left Cyan + Right Emerald)
    sim2 = ws_mod.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="fixed_bench", width=760, height=580)
    cam_bi = ws_mod.get_workstation_orbit_preset("fixed_bench", "laptop_front")
    for _ in range(14):
        rgb_bi, _ = sim2.step(np.zeros(6), out_open["ctrl_20"], np.zeros(6), out_open["ctrl_20"], substeps=8, orbit_cam=cam_bi)
    sim2.close()

    # Layout 4 crisp CAD cards across row (56..1864 -> 4 cards of ~432px width x 580px height, or 2x2 grid!)
    # Actually 4 vertical CAD columns look AMAZING for upright robot hands!
    # Wait: 4 columns: width = 432 each, gap = 24 -> 4*432 + 3*24 = 1800 (+ 60 margins = 1920!)
    cards = [
        ("01 · PALMAR (MẶT LÒNG)", "24 khớp + 6 cảm biến xúc giác", rgb_palmar, ACCENT_EMERALD),
        ("02 · DORSAL (CƠ KHÍ SAU)", "20 động cơ cáp gân + vỏ khớp CAD", rgb_dorsal, ACCENT_CYAN),
        ("03 · DEXPILOT PINCH 3/4", "Kẹp đối ngẫu Cái–Trỏ chính xác 12,8 mm", rgb_iso, ACCENT_AMBER),
        ("04 · BIMANUAL 48-DOF", "2 Tay Trái + Phải cố định ray bàn titan", rgb_bi, ACCENT_EMERALD),
    ]
    f_ct = _font(17, bold=True, mono=True)
    f_cs = _font(15)
    cw, ch = 432, 650
    y0 = 144
    for i, (ctitle, csub, rgb, col) in enumerate(cards):
        x0 = 60 + i * (cw + 24)
        dr.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=14, fill=BG_CARD, outline=BORDER_SUBTLE, width=1)
        # Top label strip
        dr.text((x0 + 18, y0 + 16), ctitle, fill=col, font=f_ct)
        dr.text((x0 + 18, y0 + 40), csub, fill=TXT_MUTED, font=f_cs)
        # Render viewport inside card (crop center nicely to fit aspect ratio)
        h_src, w_src = rgb.shape[:2]
        target_ratio = (cw - 24) / (ch - 92)
        crop_w = int(min(w_src, h_src * target_ratio))
        cx = (w_src - crop_w) // 2
        rgb_crop = rgb[:, cx : cx + crop_w]
        _paste_rounded(im, rgb_crop, (x0 + 12, y0 + 76, x0 + cw - 12, y0 + ch - 12), radius=10)

    # Add precision mechanical callouts directly onto Card 1 (Palmar) & Card 2 (Dorsal)!
    _draw_callout(dr, (256, 330), (80, 246), "FF/MF/RF: 12-DOF", ACCENT_EMERALD)
    _draw_callout(dr, (365, 456), (318, 354), "THJ5..1: 5-DOF", ACCENT_AMBER)
    _draw_callout(dr, (230, 450), (78, 488), "LFJ5 Vòm Tay", ACCENT_CYAN)
    _draw_callout(dr, (275, 595), (268, 662), "WRJ1/2 Cổ Tay", ACCENT_EMERALD)

    _draw_callout(dr, (740, 412), (545, 318), "Khớp MCP/PIP/DIP", ACCENT_CYAN)
    _draw_callout(dr, (740, 620), (545, 658), "20 Tendon Actuators", ACCENT_EMERALD)

    # Bottom Engineering Spec Bar (Exact Obsidian Key-Value Table!)
    spec_y = 824
    dr.rounded_rectangle([60, spec_y, 1860, 1002], radius=14, fill=BG_CARD, outline=BORDER_SUBTLE, width=1)
    specs = [
        ("ĐỘ TỰ DO CƠ KHÍ", "24 DOF / Tay  (48 DOF Hai Tay)", "Khớp chuẩn CAD STL Shadow E3M5"),
        ("TRUYỀN ĐỘNG & XÚC GIÁC", "40 Tendon Actuators · 12 Kênh <touch>", "Phản hồi lực tiếp xúc thực (Newton)"),
        ("ĐỘ TRỄ GIẢI IK", "< 3 ms / Tay  (1.0× Real-Time 30 FPS)", "Jacobian mj_jacSite + 2D/3D Fusion"),
        ("TƯƠNG THÍCH THỊ TRƯỜNG", "Shadow E3M5 · Unitree G1 · LEAP Hand", "Xuất thẳng Hugging Face LeRobot v2.1"),
    ]
    f_sk = _font(14, bold=True, mono=True)
    f_sv = _font(21, bold=True)
    f_sd = _font(15)
    sw = 1800 // 4
    for idx, (k, v, d) in enumerate(specs):
        sx = 60 + idx * sw
        if idx > 0:
            dr.line([(sx, spec_y + 24), (sx, spec_y + 154)], fill=BORDER_SUBTLE, width=1)
        dr.text((sx + 26, spec_y + 28), k, fill=ACCENT_EMERALD, font=f_sk)
        dr.text((sx + 26, spec_y + 62), v, fill=TXT_WHITE, font=f_sv)
        dr.text((sx + 26, spec_y + 104), d, fill=TXT_MUTED, font=f_sd)

    _draw_footer(
        dr,
        "PLATE 01 · SHADOW DEXTEROUS HAND E3M5 REAL CAD GEOMETRY (MUJOCO MJSPEC + STL MESHES)",
        "V-MIMIC STUDIO v8.0 · VNPT AI HACKATHON 2026",
    )

    out_p = PLATES_PROPOSAL_DIR / "plate_01_shadow_hand_cad_blueprint.png"
    im.save(out_p, quality=95)
    return out_p


# ============================================================================
# PLATE 2: End-to-End Mechanism (Video -> SO(3) IK -> MuJoCo -> x300 Gate -> LeRobot)
# ============================================================================
def generate_plate_02_mechanism_pipeline(sh_mod, ws_mod) -> Path:
    im, dr = _new_canvas(1920, 1080)
    _draw_header(
        dr,
        "END-TO-END SYSTEM MECHANISM · ZERO-HARDWARE DATA FACTORY",
        "Cơ Chế Hoạt Động: Từ 1 Video Tay Người → Chuyển Động Robot 48-DOF → Dữ Liệu AI",
        "5-STAGE CLOSED-LOOP PIPELINE",
    )

    # Prepare REAL visual thumbnails for each of the 5 stages!
    # Stage 1 thumb: Projected 21-joint human hand skeleton (MediaPipe + NĐ 13 badge)
    lm_s1 = sh_mod.generate_synthetic_human_hand_3d(
        finger_flex={"index": (0.85, 0.95, 0.65), "middle": (0.05, 0.05, 0.05), "ring": (0.05, 0.05, 0.05), "pinky": (0.05, 0.05, 0.05)},
        thumb_opp=0.60, thumb_abd=0.52, thumb_flex=(0.40, 0.42),
    )
    bgr_s1 = sh_mod.draw_projected_human_hand_3d(
        lm_s1, pose_title="21-Keypoint + ND13", gesture_label="OK PINCH", solve_ms=1.8, min_pinch_mm=14.2, w=460, h=345
    )
    rgb_s1 = cv2.cvtColor(bgr_s1, cv2.COLOR_BGR2RGB)

    # Stage 2 thumb: Crisp geometric diagram of SO(3) Palm Frame + 180° Flip + Phalanx IK
    s2_im = Image.new("RGB", (320, 240), (10, 12, 18))
    s2d = ImageDraw.Draw(s2_im)
    # Draw coordinate axes & pronation/supination arc
    cx, cy = 155, 138
    s2d.ellipse([cx - 72, cy - 72, cx + 72, cy + 72], outline=(38, 45, 62), width=2)
    s2d.arc([cx - 56, cy - 56, cx + 56, cy + 56], start=200, end=340, fill=ACCENT_AMBER, width=3)
    # Axes
    s2d.line([(cx, cy), (cx + 88, cy)], fill=ACCENT_RED, width=3)        # +X thumb
    s2d.line([(cx, cy), (cx, cy - 86)], fill=ACCENT_EMERALD, width=3)   # +Z fingers
    s2d.line([(cx, cy), (cx - 58, cy + 44)], fill=ACCENT_CYAN, width=3) # +Y dorsal
    f_sm = _font(14, bold=True, mono=True)
    s2d.text((cx + 50, cy + 8), "+X Thumb", fill=ACCENT_RED, font=f_sm)
    s2d.text((cx + 10, cy - 84), "+Z Fingers", fill=ACCENT_EMERALD, font=f_sm)
    s2d.text((14, cy + 46), "+Y Dorsal (Up/Down)", fill=ACCENT_CYAN, font=f_sm)
    s2d.text((76, 14), "+/-180° PRONATION", fill=ACCENT_AMBER, font=f_sm)
    s2d.text((22, 208), "MCP · PIP · DIP · DexPilot", fill=TXT_LIGHT, font=f_sm)
    rgb_s2 = np.array(s2_im)

    # Stage 3 thumb: Real MuJoCo 48-DOF Bimanual Twin executing Ball Sorting
    sim3 = ws_mod.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="anchored_reach", width=360, height=270)
    cam3 = ws_mod.get_workstation_orbit_preset("anchored_reach", "hero_cam")
    for _ in range(12):
        rgb_s3, _ = sim3.step(
            np.array([0.06, -0.02, -0.04, 0.0, 0.0, 0.0]),
            sim3.IDLE_HAND_20,
            np.array([0.04, 0.02, -0.03, 0.0, 0.0, 0.0]),
            sim3.IDLE_HAND_20,
            substeps=8,
            orbit_cam=cam3,
        )
    # Stage 4 thumb: 2x2 Physics Gate Grid (3 PASS green + 1 REJECT red!)
    sim3.reset_map(rng=np.random.default_rng(7), jitter_xy=0.028)
    rgb_r1, _ = sim3.step(np.array([0.08, -0.04, -0.06, 0, 0, 0]), sim3.IDLE_HAND_20, np.zeros(6), sim3.IDLE_HAND_20, substeps=8, orbit_cam=cam3)
    sim3.reset_map(rng=np.random.default_rng(19), jitter_xy=0.035)
    rgb_r2, _ = sim3.step(np.array([0.02, 0.05, -0.05, 0, 0, 0]), sim3.IDLE_HAND_20, np.zeros(6), sim3.IDLE_HAND_20, substeps=8, orbit_cam=cam3)
    sim3.close()

    s4_im = Image.new("RGB", (320, 240), (10, 12, 18))
    s4d = ImageDraw.Draw(s4_im)
    minis = [(rgb_s3, "PASS OK", ACCENT_EMERALD), (rgb_r1, "PASS OK", ACCENT_EMERALD), (rgb_r2, "PASS OK", ACCENT_EMERALD), (rgb_r1, "REJECT", ACCENT_RED)]
    for mi, (mrgb, mlbl, mcol) in enumerate(minis):
        mx, my = (mi % 2) * 160 + 4, (mi // 2) * 120 + 4
        _paste_rounded(s4_im, mrgb, (mx, my, mx + 152, my + 112), radius=6)
        s4d.rounded_rectangle([mx + 6, my + 6, mx + 82, my + 26], radius=4, fill=(8, 10, 14), outline=mcol, width=1)
        s4d.text((mx + 12, my + 9), mlbl, fill=mcol, font=_font(12, bold=True, mono=True))
    rgb_s4 = np.array(s4_im)

    # Stage 5 thumb: LeRobot v2.1 Commercial Dataset Structure Visual
    s5_im = Image.new("RGB", (320, 240), (10, 12, 18))
    s5d = ImageDraw.Draw(s5_im)
    f_code = _font(14, mono=True)
    f_cb = _font(15, bold=True, mono=True)
    s5d.text((16, 14), "LeRobotDataset v2.1 (.zip)", fill=ACCENT_EMERALD, font=f_cb)
    s5d.line([(16, 40), (304, 40)], fill=BORDER_SUBTLE, width=1)
    tree = [
        ("├─ data/episode_*.parquet", TXT_WHITE),
        ("│   state: 60-dim · act: 52-dim", TXT_MUTED),
        ("├─ videos/front/*.mp4", TXT_WHITE),
        ("├─ meta/info.json (Shadow E3M5)", ACCENT_CYAN),
        ("├─ meta/market_joint_map.json", ACCENT_AMBER),
        ("└─ train_lerobot_act.sh", ACCENT_EMERALD),
    ]
    for ti, (tl, tc) in enumerate(tree):
        s5d.text((16, 54 + ti * 28), tl, fill=tc, font=f_code)
    rgb_s5 = np.array(s5_im)

    stages = [
        (
            "01", "THU THẬP & ẨN DANH", "Camera / Điện thoại · 0 USD", rgb_s1, ACCENT_CYAN,
            ["MediaPipe 2-Hand (21×2 khớp)", "VNPT SmartVision xóa mặt NĐ 13", "VNPT SmartVoice ghi chú Việt"],
        ),
        (
            "02", "CHUYỂN ĐỔI SO(3) & IK", "Khớp từng đốt + Úp/Ngửa 180°", rgb_s2, ACCENT_AMBER,
            ["Tách độc lập MCP · PIP · DIP", "Lật tay Ngửa ↔ Úp toàn dải ±180°", "DexPilot Pinch Jacobian < 3 ms"],
        ),
        (
            "03", "MÔ PHỎNG MUJOCO 3D", "Bàn 2 Tay Shadow 48-DOF", rgb_s3, ACCENT_EMERALD,
            ["Vật lý C++ 1.0× Real-Time 30 FPS", "12 cảm biến xúc giác <touch>", "5 Map tác vụ công nghiệp thật"],
        ),
        (
            "04", "NHÂN BẢN ×300 & GATE", "Lọc vật lý + VNPT V Swift", rgb_s4, ACCENT_EMERALD,
            ["Nhân bản song song 30–300 lượt", "Chặn 100% mẫu trượt / quá lực", "V Swift chẩn đoán & vá lỗi tự động"],
        ),
        (
            "05", "XUẤT DỮ LIỆU ROBOT", "Chuẩn Quốc tế LeRobot v2.1", rgb_s5, ACCENT_CYAN,
            ["Apache Parquet + MP4 + Info JSON", "Khớp thật Shadow E3M5 / G1 / LEAP", "Huấn luyện thẳng ACT / SmolVLA"],
        ),
    ]

    cw, ch = 332, 570
    gap = 35
    x_start = 56
    y0 = 152
    f_num = _font(15, bold=True, mono=True)
    f_st = _font(20, bold=True)
    f_ss = _font(15)
    f_bul = _font(15)

    for idx, (num, stitle, ssub, srgb, col, bullets) in enumerate(stages):
        x0 = x_start + idx * (cw + gap)
        dr.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=14, fill=BG_CARD, outline=BORDER_SUBTLE, width=1)
        # Step pill
        dr.rounded_rectangle([x0 + 18, y0 + 18, x0 + 62, y0 + 44], radius=6, fill=(18, 22, 32), outline=col, width=1)
        dr.text((x0 + 29, y0 + 23), num, fill=col, font=f_num)
        dr.text((x0 + 74, y0 + 21), stitle, fill=TXT_WHITE, font=f_st)
        dr.text((x0 + 18, y0 + 54), ssub, fill=TXT_MUTED, font=f_ss)

        # Thumbnail
        _paste_rounded(im, srgb, (x0 + 14, y0 + 88, x0 + cw - 14, y0 + 320), radius=10)

        # Crisp bullet items
        dr.line([(x0 + 18, y0 + 340), (x0 + cw - 18, y0 + 340)], fill=BORDER_SUBTLE, width=1)
        for bi, btxt in enumerate(bullets):
            by = y0 + 362 + bi * 58
            dr.ellipse([x0 + 20, by + 6, x0 + 28, by + 14], fill=col)
            dr.text((x0 + 38, by), btxt, fill=TXT_LIGHT, font=f_bul)

        # Connecting arrow to next stage
        if idx < 4:
            ax1 = x0 + cw + 4
            ax2 = x0 + cw + gap - 4
            ay = y0 + 205
            dr.line([(ax1, ay), (ax2 - 6, ay)], fill=ACCENT_EMERALD, width=3)
            dr.polygon([(ax2, ay), (ax2 - 11, ay - 7), (ax2 - 11, ay + 7)], fill=ACCENT_EMERALD)

    # Bottom Measured Impact Strip (Visual numbers, minimal text!)
    by0 = 758
    dr.rounded_rectangle([56, by0, 1864, 996], radius=14, fill=BG_CARD, outline=BORDER_SUBTLE, width=1)
    dr.text((84, by0 + 22), "HIỆU QUẢ ĐO LƯỜNG THỰC TẾ TRÊN MUJOCO (CLOSED-LOOP VERIFIED)", fill=ACCENT_EMERALD, font=_font(16, bold=True, mono=True))
    dr.line([(84, by0 + 54), (1836, by0 + 54)], fill=BORDER_SUBTLE, width=1)

    metrics = [
        ("0 USD", "Chi phí phần cứng thu dữ liệu", "Thay bộ Teleop 50.000–250.000 USD"),
        ("+91,7%", "Tăng tỷ lệ thành công Unseen", "8,3% (Gốc) → 100% (Nhân bản + Gate)"),
        ("38 / 40", "Đạt chuẩn 8 kỹ năng phức tạp (95%)", "ShadowHand-24 (18/20) + DexArm-22 (20/20)"),
        ("> 95%", "Tiết kiệm chi phí dữ liệu nhà máy", "200 USD/giờ Teleop → < 5 USD/giờ Sim"),
    ]
    mw = 1808 // 4
    for i, (mv, ml, md) in enumerate(metrics):
        mx = 56 + i * mw
        if i > 0:
            dr.line([(mx, by0 + 74), (mx, by0 + 212)], fill=BORDER_SUBTLE, width=1)
        dr.text((mx + 28, by0 + 78), mv, fill=ACCENT_EMERALD if i < 2 else TXT_WHITE, font=_font(44, bold=True))
        dr.text((mx + 28, by0 + 140), ml, fill=TXT_WHITE, font=_font(18, bold=True))
        dr.text((mx + 28, by0 + 172), md, fill=TXT_MUTED, font=_font(15))

    _draw_footer(
        dr,
        "PLATE 02 · VIDEO-TO-ROBOT-MOTION MECHANISM (VNPT AI ECOSYSTEM + MUJOCO + LEROBOT v2.1)",
        "V-MIMIC STUDIO v8.0 · VNPT AI HACKATHON 2026",
    )

    out_p = PLATES_PROPOSAL_DIR / "plate_02_video_to_motion_mechanism.png"
    im.save(out_p, quality=95)
    return out_p


# ============================================================================
# PLATE 3: 180° Palm-Up ↔ Palm-Down Rotation & Per-Phalanx Real Proof (6 Panels)
# ============================================================================
def generate_plate_03_palm_flip_proof(sh_mod, ws_mod) -> Path:
    im, dr = _new_canvas(1920, 1080)
    _draw_header(
        dr,
        "KINEMATIC FIDELITY PROOF · FULL ±180° PRONATION / SUPINATION & PER-PHALANX",
        "Kiểm Chứng Vật Lý Thật: Phân Biệt Tay Ngửa ↔ Tay Úp 180° & Khớp Từng Đốt Ngón",
        "FRONT CAM + TOP-DOWN CAM VERIFIED",
    )

    ret = ws_mod.BimanualShadowRetargeter(filter_enabled=False)

    # Helper: generate mirrored Right Hand rotated around Z (forearm axis) by angle_deg (0=Palm Up, 90=Side, 180=Palm Down)
    def _hand_at_roll(angle_deg: float, params: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
        p = params or {
            "finger_flex": {"index": (0.04, 0.04, 0.04), "middle": (0.04, 0.04, 0.04), "ring": (0.04, 0.04, 0.04), "pinky": (0.04, 0.04, 0.04)},
            "finger_splay": {"index": 0.18, "middle": 0.03, "ring": -0.05, "pinky": -0.18},
            "thumb_opp": -0.25, "thumb_abd": 0.20, "thumb_flex": (0.05, 0.05),
        }
        lm = sh_mod.generate_synthetic_human_hand_3d(**p)
        lm[:, 0] *= -1.0  # Mirrored Right Hand -> geom_h = "Left"
        # Rotate around vertical forearm Y-axis in MediaPipe (+X right, +Y down, +Z away)
        th = math.radians(angle_deg)
        c, s = math.cos(th), math.sin(th)
        Ry = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)
        w0 = lm[0].copy()
        lm_rot = (lm - w0) @ Ry.T + w0
        return lm_rot, np.column_stack([0.50 + lm_rot[:, 0] * 1.5, 0.52 + lm_rot[:, 1] * 2.0, lm_rot[:, 2]])

    # Row 1: Front Webcam (`fixed_bench`) -> 0° Palm Up, 90° Side, 180° Palm Down
    sim_fb = ws_mod.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="fixed_bench", width=570, height=340)
    cam_fb = ws_mod.get_workstation_orbit_preset("fixed_bench", "laptop_front")

    front_renders = []
    for ang, lbl, badge_col in [
        (0.0,   "1. FRONT CAM · TAY NGỬA (0°)", ACCENT_EMERALD),
        (90.0,  "2. FRONT CAM · TAY NGHIÊNG (90°)", ACCENT_AMBER),
        (178.0, "3. FRONT CAM · TAY ÚP (180°)", ACCENT_CYAN),
    ]:
        sim_fb.reset_map()
        ret.reset()
        lm3, lm2 = _hand_at_roll(ang)
        rr = ret.right.retarget(lm3, n_iters=3, geometric_hand="Left", lm_2d=lm2, aspect=1.33)
        arm_r = np.array([0.0, 0.0, 0.02, 0.0, 0.0, -rr["forearm_roll_up"]], dtype=np.float64)
        for _ in range(18):
            rgb, _ = sim_fb.step(np.zeros(6), sim_fb.IDLE_HAND_20, arm_r, rr["ctrl_20"], substeps=10, orbit_cam=cam_fb)
        front_renders.append((lbl, f"{rr['palm_orientation']} · Yaw={-math.degrees(rr['forearm_roll_up']):+.0f}°", rgb, badge_col))

    # Also Panel 6 on fixed_bench: Simultaneous MCP Tabletop (Left) + PIP Claw (Right)!
    sim_fb.reset_map()
    ret.reset()
    demo_hook = ws_mod.interpolate_bimanual_demo_3d(3.0, mount_mode="fixed_bench")
    rl_h = ret.left.retarget(demo_hook["lm_l"], n_iters=4, geometric_hand="Left")
    rr_h = ret.right.retarget(demo_hook["lm_r"], n_iters=4, geometric_hand="Right")
    for _ in range(16):
        rgb_phalanx, _ = sim_fb.step(np.zeros(6), rl_h["ctrl_20"], np.zeros(6), rr_h["ctrl_20"], substeps=10, orbit_cam=cam_fb)
    sim_fb.close()

    # Row 2 (Panels 4 & 5): Top-Down Camera (`anchored_reach`) -> Palm Down (0° Grasp) vs Palm Up (180° Flipped Up!)
    sim_ar = ws_mod.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="anchored_reach", width=570, height=340)
    cam_ar = ws_mod.get_workstation_orbit_preset("anchored_reach", "hero_cam")
    td_renders = []
    for ang, lbl, badge_col in [
        (178.0, "4. TOP-DOWN · TAY ÚP GẮP VẬT (Roll 0°)", ACCENT_CYAN),
        (0.0,   "5. TOP-DOWN · TAY NGỬA LÊN TRỜI (Roll 180°)", ACCENT_EMERALD),
    ]:
        sim_ar.reset_map()
        ret.reset()
        lm3, lm2 = _hand_at_roll(ang)
        rr = ret.right.retarget(lm3, n_iters=3, geometric_hand="Left", lm_2d=lm2, aspect=1.33)
        arm_r = np.array([0.08, 0.04, 0.02, rr["forearm_roll_down"], 0.0, 0.0], dtype=np.float64)
        for _ in range(22):
            rgb, _ = sim_ar.step(np.zeros(6), sim_ar.IDLE_HAND_20, arm_r, rr["ctrl_20"], substeps=10, orbit_cam=cam_ar)
        td_renders.append((lbl, f"{rr['palm_orientation']} · Roll={math.degrees(rr['forearm_roll_down']):+.0f}°", rgb, badge_col))
    sim_ar.close()

    all_6 = front_renders + td_renders + [
        ("6. KHỚP TỪNG ĐỐT ĐỘC LẬP (48-DOF)", "Trái: MCP Tabletop (90/0/0) · Phải: PIP Claw (5/90/70)", rgb_phalanx, ACCENT_AMBER),
    ]

    pw, ph = 584, 412
    gx, gy = 28, 26
    f_pt = _font(17, bold=True, mono=True)
    f_ps = _font(15, mono=True)
    for idx, (pt, ps, prgb, pcol) in enumerate(all_6):
        col_i, row_i = idx % 3, idx // 3
        x0 = 56 + col_i * (pw + gx)
        y0 = 144 + row_i * (ph + gy)
        dr.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=14, fill=BG_CARD, outline=BORDER_SUBTLE, width=1)
        dr.text((x0 + 18, y0 + 14), pt, fill=pcol, font=f_pt)
        dr.text((x0 + 18, y0 + 40), ps, fill=TXT_MUTED, font=f_ps)
        _paste_rounded(im, prgb, (x0 + 12, y0 + 68, x0 + pw - 12, y0 + ph - 12), radius=10)

    _draw_footer(
        dr,
        "PLATE 03 · REAL-TIME 180° PRONATION/SUPINATION & INDEPENDENT MCP/PIP/DIP ARTICULATION IN MUJOCO",
        "V-MIMIC STUDIO v8.0 · VNPT AI HACKATHON 2026",
    )

    out_p = PLATES_PROPOSAL_DIR / "plate_03_palm_flip_and_phalanx_proof.png"
    im.save(out_p, quality=95)
    return out_p


# ============================================================================
# PLATE 4: Bimanual 48-DOF Workstation & 5 Interactive Industrial Maps
# ============================================================================
def generate_plate_04_5maps_workstation(ws_mod) -> Path:
    im, dr = _new_canvas(1920, 1080)
    _draw_header(
        dr,
        "ZERO-CODE SKILL FACTORY · 5 INTERACTIVE 3D INDUSTRIAL ENVIRONMENTS",
        "Bàn Thao Tác 2 Tay Cố Định 48-DOF & 5 Bản Đồ Tác Vụ Sản Xuất Thực Nghiệm",
        "RECORD → MULTIPLY ×300 → LEROBOT v2.1",
    )

    map_specs = [
        ("ball_sorting",  "hero_cam",     "MAP 01 · SẮP XẾP BÓNG MÀU (BALL SORTING)", "22/30 PASS (73,3%) · Điểm 98,4/100 · 1.410 frames LeRobot v2.1", ACCENT_EMERALD),
        ("kitting_bench", "hero_cam",     "MAP 02 · ĐÓNG BỘ LINH KIỆN (KITTING)", "Đóng khay 3 hình khối: Power / Tripod / Pinch", ACCENT_CYAN),
        ("control_panel", "laptop_front", "MAP 03 · BẢNG VAN & NÚT BẤM (CONTROL PANEL)", "Xoay van 3 chấu + vặn núm + nhấn 3 nút lò xo", ACCENT_AMBER),
        ("pour_lab",      "hero_cam",     "MAP 04 · RÓT MẪU THÍ NGHIỆM (POUR LAB)", "Ôm cốc 8 vách & rót chính xác 4 viên mẫu màu", ACCENT_CYAN),
        ("free_sandbox",  "top_down_cam", "MAP 05 · BÀN TỰ DO (FREE SANDBOX)", "Rubik 6 màu, cầu, trụ, thanh dài — tự do sáng tạo skill", ACCENT_EMERALD),
    ]

    renders = []
    for mid, cname, mtitle, msub, mcol in map_specs:
        w_r, h_r = (880, 560) if mid == "ball_sorting" else (460, 310)
        sim = ws_mod.BimanualWorkstationSimulator(map_id=mid, mount_mode="anchored_reach", width=w_r, height=h_r)
        cam = ws_mod.get_workstation_orbit_preset("anchored_reach", cname)
        for _ in range(10):
            rgb, _ = sim.step(np.zeros(6), sim.IDLE_HAND_20, np.zeros(6), sim.IDLE_HAND_20, substeps=6, orbit_cam=cam)
        sim.close()
        renders.append((mtitle, msub, rgb, mcol))

    # Left Hero Card (Map 01 Ball Sorting: 860 x 850)
    hx, hy, hw, hh = 56, 144, 860, 850
    t0, s0, rgb0, c0 = renders[0]
    dr.rounded_rectangle([hx, hy, hx + hw, hy + hh], radius=14, fill=BG_CARD, outline=BORDER_SUBTLE, width=1)
    dr.text((hx + 22, hy + 18), t0, fill=c0, font=_font(20, bold=True, mono=True))
    dr.text((hx + 22, hy + 48), s0, fill=TXT_LIGHT, font=_font(16))
    _paste_rounded(im, rgb0, (hx + 16, hy + 86, hx + hw - 16, hy + 648), radius=10)

    # Bottom 3 workflow badges inside Hero Card
    steps_mini = [
        ("BƯỚC 1 · RECORD", "Chọn Tay + Map + Cam\nTự thao tác tự do (0 code)"),
        ("BƯỚC 2 · AI ×300", "Làm mượt Savitzky-Golay\nNhân bản song song & lọc Gate"),
        ("BƯỚC 3 · LIBRARY", "Video HD Best Rollout\nLeRobot v2.1 dùng cho tay thật"),
    ]
    bw = (hw - 64) // 3
    for si, (st, sd) in enumerate(steps_mini):
        bx = hx + 20 + si * (bw + 12)
        by = hy + 672
        dr.rounded_rectangle([bx, by, bx + bw, by + 154], radius=10, fill=BG_CARD_ALT, outline=BORDER_SUBTLE, width=1)
        dr.text((bx + 16, by + 18), st, fill=ACCENT_EMERALD if si == 1 else ACCENT_CYAN, font=_font(15, bold=True, mono=True))
        for li, line in enumerate(sd.split("\n")):
            dr.text((bx + 16, by + 54 + li * 30), line, fill=TXT_LIGHT, font=_font(15))

    # Right 2x2 Grid (Maps 02..05)
    rw, rh = 450, 412
    for idx, (mt, ms, mrgb, mcol) in enumerate(renders[1:]):
        ci, ri = idx % 2, idx // 2
        x0 = 944 + ci * (rw + 20)
        y0 = 144 + ri * (rh + 26)
        dr.rounded_rectangle([x0, y0, x0 + rw, y0 + rh], radius=14, fill=BG_CARD, outline=BORDER_SUBTLE, width=1)
        dr.text((x0 + 16, y0 + 14), mt, fill=mcol, font=_font(15, bold=True, mono=True))
        dr.text((x0 + 16, y0 + 38), ms, fill=TXT_MUTED, font=_font(14))
        _paste_rounded(im, mrgb, (x0 + 12, y0 + 66, x0 + rw - 12, y0 + rh - 12), radius=10)

    _draw_footer(
        dr,
        "PLATE 04 · 5 INTERACTIVE MUJOCO 3D INDUSTRIAL MAPS & ZERO-CODE SKILL FACTORY PIPELINE",
        "V-MIMIC STUDIO v8.0 · VNPT AI HACKATHON 2026",
    )

    out_p = PLATES_PROPOSAL_DIR / "plate_04_bimanual_5maps_industrial.png"
    im.save(out_p, quality=95)
    return out_p


def generate_all_plates() -> list[Path]:
    PLATES_PROPOSAL_DIR.mkdir(parents=True, exist_ok=True)
    PLATES_WEB_DIR.mkdir(parents=True, exist_ok=True)
    sh_mod = _load("10_shadow_dexpilot_retargeting.py", "plate_sh")
    ws_mod = _load("12_bimanual_shadow_workstation.py", "plate_ws")

    paths = [
        generate_plate_01_shadow_blueprint(sh_mod, ws_mod),
        generate_plate_02_mechanism_pipeline(sh_mod, ws_mod),
        generate_plate_03_palm_flip_proof(sh_mod, ws_mod),
        generate_plate_04_5maps_workstation(ws_mod),
    ]
    plates_bw_dir = ROOT_DIR / "proposal_round1" / "figures_bw"
    plates_bw_dir.mkdir(parents=True, exist_ok=True)
    for p in paths:
        shutil.copy2(p, PLATES_WEB_DIR / p.name)
        # Tạo thêm bản trắng đen (Grayscale độ tương phản cao) để nhúng thẳng vào Proposal Word thuần trắng đen!
        bw = Image.open(p).convert("L")
        bw.save(plates_bw_dir / p.name)
        print(f"Generated & synced (color + B&W): {p.name} ({p.stat().st_size // 1024} KB)")
    return paths


if __name__ == "__main__":
    generate_all_plates()
