"""
V-Mimic Studio v8.1 — 3D MuJoCo CAD & Motion-Graphics Video Suite Generator
----------------------------------------------------------------------------
Tạo bộ 4 Video Đồ họa Chuyển động 3D (1280x720 · 24 FPS · H.264 yuv420p + faststart)
chạy mượt tuần hoàn để thay thế hoàn toàn ảnh tĩnh trên Website Showcase và ghép vào
Video Thuyết trình PoC 1080p:

  1. motion_01_shadow_cad_turntable.mp4     — Xoay 360° CAD thật Shadow Hand E3M5 + cử chỉ động + callout cơ khí
  2. motion_02_video_to_motion_pipeline.mp4 — Đồ họa 5 tầng động: Skeleton 21 khớp -> SO(3) 3D -> MuJoCo -> Gate -> LeRobot
  3. motion_03_palm_flip_180_animation.mp4  — Hoạt họa 3D song song: Tay Ngửa ↔ Úp 180° (Front & Top-Down) + MCP/PIP
  4. motion_04_5maps_flythrough.mp4         — Bay camera 3D mượt qua 5 bản đồ công nghiệp 48-DOF + HUD động
"""

from __future__ import annotations

import importlib.util
import math
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import imageio.v2 as imageio
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = Path(__file__).resolve().parent
OUT_PROPOSAL = ROOT_DIR / "proposal_round1" / "motion_graphics"
OUT_WEB = ROOT_DIR / "web_showcase" / "assets" / "motion"

W, H = 1280, 720
FPS = 24

# Bảng màu Obsidian Minimalist đồng bộ 100% Web & Slide
BG_OBS = (6, 6, 9)
BG_CARD = (13, 14, 19)
BG_CARD_2 = (18, 20, 28)
BORDER = (38, 42, 54)
BORDER_HI = (74, 80, 100)
WHITE = (248, 250, 252)
LIGHT = (212, 216, 226)
MUTED = (136, 142, 160)
EM = (52, 211, 153)
CY = (56, 189, 248)
AM = (251, 191, 36)
RD = (248, 113, 113)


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
    cands = (
        ["C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf"]
        if mono
        else ["C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arialbd.ttf"]
    )
    for fp in cands:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


F_EYE = _font(13, bold=True, mono=True)
F_TITLE = _font(25, bold=True)
F_SUB = _font(14, mono=True)
F_SM = _font(13, bold=True, mono=True)
F_XS = _font(12, mono=True)
F_BIG = _font(32, bold=True, mono=True)


def _make_base_grid(t: float) -> Image.Image:
    im = Image.new("RGB", (W, H), BG_OBS)
    dr = ImageDraw.Draw(im)
    # Subtle drifting bokeh stars + faint blueprint grid
    for gx in range(40, W, 64):
        for gy in range(88, H - 36, 64):
            dr.point((gx, gy), fill=(26, 28, 36))
    for k in range(22):
        sx = int((k * 173 + t * (12 + (k % 5) * 6)) % W)
        sy = int((k * 97 + 60 + math.sin(t * 1.4 + k) * 14) % (H - 40))
        r = 1 + (k % 2)
        c = 42 + (k % 4) * 14
        dr.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(c, c + 4, c + 10))
    return im


def _draw_chrome(dr: ImageDraw.ImageDraw, eyebrow: str, title: str, right_pill: str, progress: float) -> None:
    dr.text((36, 18), eyebrow, fill=EM, font=F_EYE)
    dr.text((36, 38), title, fill=WHITE, font=F_TITLE)
    tb = dr.textbbox((0, 0), right_pill, font=F_XS)
    tw = tb[2] - tb[0]
    bx = W - 36 - tw - 24
    dr.rounded_rectangle([bx, 28, W - 36, 56], radius=14, fill=BG_CARD, outline=BORDER_HI, width=1)
    dr.text((bx + 12, 35), right_pill, fill=LIGHT, font=F_XS)
    dr.line([(36, 78), (W - 36, 78)], fill=BORDER, width=1)
    # Animated bottom progress hairline
    dr.line([(36, H - 22), (W - 36, H - 22)], fill=(26, 29, 38), width=2)
    px = int(36 + (W - 72) * np.clip(progress, 0.0, 1.0))
    dr.line([(36, H - 22), (px, H - 22)], fill=EM, width=2)


def _paste_rounded(canvas: Image.Image, rgb: np.ndarray, box: tuple[int, int, int, int], radius: int = 10) -> None:
    x1, y1, x2, y2 = box
    tw, th = x2 - x1, y2 - y1
    pil = Image.fromarray(rgb).resize((tw, th), Image.Resampling.LANCZOS)
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, tw - 1, th - 1], radius=radius, fill=255)
    canvas.paste(pil, (x1, y1), mask)


def _write_web_mp4(frames_gen, out_path: Path, fps: int = FPS) -> Path:
    tmp_path = out_path.with_suffix(".tmp.mp4")
    with imageio.get_writer(str(tmp_path), fps=fps, codec="libx264", quality=7, macro_block_size=8) as w:
        for frm in frames_gen:
            w.append_data(frm)
    # Re-mux with +faststart & yuv420p for instant Safari/Chrome/iPhone web streaming!
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [
            ffmpeg, "-y", "-i", str(tmp_path),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium",
            "-movflags", "+faststart", "-an", str(out_path),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    tmp_path.unlink(missing_ok=True)
    return out_path


# ============================================================================
# MOTION 01: 360° Real Shadow Hand E3M5 CAD Turntable + Articulation + Telemetry
# ============================================================================
def render_motion_01_shadow_cad(sh_mod) -> Path:
    n_frames = FPS * 7  # 7.0s seamless 360° loop
    sim = sh_mod.ShadowHandLiveSimulator(width=720, height=580, palm_down_base=False)
    ret = sh_mod.ShadowDexPilotRetargeter(filter_enabled=False)

    # Pre-solve 4 iconic poses for smooth cyclic morphing
    def _pose_ctrl(pid: str):
        if pid == "open":
            lm = sh_mod.generate_synthetic_human_hand_3d(
                finger_flex={"index": (0.04, 0.04, 0.04), "middle": (0.04, 0.04, 0.04), "ring": (0.04, 0.04, 0.04), "pinky": (0.04, 0.04, 0.04)},
                finger_splay={"index": 0.22, "middle": 0.04, "ring": -0.06, "pinky": -0.22},
                thumb_opp=-0.28, thumb_abd=0.22, thumb_flex=(0.05, 0.05),
            )
        elif pid == "fist":
            lm = sh_mod.generate_synthetic_human_hand_3d(
                finger_flex={"index": (1.42, 1.48, 1.0), "middle": (1.45, 1.50, 1.0), "ring": (1.45, 1.50, 1.0), "pinky": (1.42, 1.48, 1.0)},
                thumb_opp=0.68, thumb_abd=0.58, thumb_flex=(0.68, 0.72),
            )
        else:
            p = next(x for x in sh_mod.DEXTEROUS_POSE_LIBRARY if x["id"] == pid)["params"]
            lm = sh_mod.generate_synthetic_human_hand_3d(**p)
        ret.reset()
        out = ret.retarget(lm, n_iters=5, geometric_hand="Right")
        return out["ctrl_20"].astype(np.float64), out["curls"]

    pose_seq = [
        ("WIDE SPLAY · XÒE 5 NGÓN", *_pose_ctrl("open")),
        ("DEXPILOT OK PINCH · 12.8 MM", *_pose_ctrl("ok_pinch")),
        ("PEACE SPLAY · TÁCH KHỚP ĐỘC LẬP", *_pose_ctrl("peace_splay")),
        ("POWER GRASP · NẮM CHẶT 24-DOF", *_pose_ctrl("fist")),
        ("WIDE SPLAY · XÒE 5 NGÓN", *_pose_ctrl("open")),
    ]

    # Warmup at pose 0
    for _ in range(10):
        sim.step(np.zeros(3), np.zeros(3), pose_seq[0][1], substeps=8)

    def _gen():
        for i in range(n_frames):
            u = i / n_frames
            az = (u * 360.0) % 360.0
            el = -12.0 - 6.0 * math.sin(2.0 * math.pi * u)
            seg_f = u * 4.0
            s_idx = min(3, int(seg_f))
            alpha = 0.5 - 0.5 * math.cos(math.pi * (seg_f - s_idx))
            c0, cur0 = pose_seq[s_idx][1], pose_seq[s_idx][2]
            c1, cur1 = pose_seq[s_idx + 1][1], pose_seq[s_idx + 1][2]
            ctrl = (1.0 - alpha) * c0 + alpha * c1
            curls = {k: (1.0 - alpha) * cur0[k] + alpha * cur1[k] for k in cur0}
            pose_lbl = pose_seq[s_idx][0] if (seg_f - s_idx) < 0.7 else pose_seq[s_idx + 1][0]

            cam = {"azimuth": az, "elevation": el, "distance": 0.56, "lookat": [0.02, 0.00, 0.28]}
            rgb, _ = sim.step(np.zeros(3), np.zeros(3), ctrl, substeps=6, orbit_cam=cam)

            im = _make_base_grid(i / FPS)
            dr = ImageDraw.Draw(im)
            _draw_chrome(
                dr,
                "REAL MUJOCO STL CAD · 360° LIVE ARTICULATION",
                "Mô Hình Cơ Khí Tay Robot 5 Ngón — Shadow Dexterous Hand E3M5",
                f"AZ {az:05.1f}° · 24-DOF / 48-DOF",
                u,
            )

            # Left 3D CAD Viewport (720x580)
            dr.rounded_rectangle([36, 94, 780, 682], radius=12, fill=BG_CARD, outline=BORDER, width=1)
            _paste_rounded(im, rgb, (44, 102, 772, 674), radius=8)
            # Corner HUD inside 3D viewport
            dr.rounded_rectangle([58, 114, 390, 144], radius=6, fill=(8, 10, 15), outline=EM, width=1)
            dr.text((70, 122), pose_lbl, fill=EM, font=F_XS)

            # Right Animated Engineering Spec & Live Joint Telemetry Panel
            rx = 804
            rw = W - 36 - rx
            dr.rounded_rectangle([rx, 94, rx + rw, 354], radius=12, fill=BG_CARD, outline=BORDER, width=1)
            dr.text((rx + 20, 112), "MECHANICAL ARCHITECTURE", fill=CY, font=F_SM)
            specs = [
                ("DEGREES OF FREEDOM", "24 DOF / Hand (48 DOF Bimanual)"),
                ("ACTUATION", "20 Tendon Actuators / Hand"),
                ("TACTILE SENSING", "12 MuJoCo <touch> Zones (N)"),
                ("IK SOLVER LATENCY", "< 3.0 ms · 1.0x Real-Time"),
                ("COMMERCIAL EXPORT", "Shadow E3M5 · Unitree G1 · LEAP"),
            ]
            for si, (sk, sv) in enumerate(specs):
                sy = 146 + si * 40
                dr.line([(rx + 20, sy - 6), (rx + rw - 20, sy - 6)], fill=(28, 31, 42), width=1)
                dr.text((rx + 20, sy), sk, fill=MUTED, font=_font(11, mono=True))
                dr.text((rx + 20, sy + 15), sv, fill=WHITE, font=_font(13, bold=True))

            # Bottom-Right Live Animated 5-Finger Phalanx Telemetry Bars
            dr.rounded_rectangle([rx, 374, rx + rw, 682], radius=12, fill=BG_CARD, outline=BORDER, width=1)
            dr.text((rx + 20, 392), "LIVE 5-FINGER PHALANX CURL", fill=EM, font=F_SM)
            fnames = [("TH · NGÓN CÁI (5-DOF)", "thumb", AM), ("FF · NGÓN TRỎ (4-DOF)", "index", EM), ("MF · NGÓN GIỮA (4-DOF)", "middle", CY), ("RF · ÁP ÚT (4-DOF)", "ring", CY), ("LF · ÚT + VÒM LFJ5", "pinky", EM)]
            for fi, (flbl, fkey, fcol) in enumerate(fnames):
                fy = 428 + fi * 48
                val = float(np.clip(curls.get(fkey, 0.0), 0.0, 1.0))
                dr.text((rx + 20, fy), flbl, fill=LIGHT, font=_font(12, mono=True))
                dr.text((rx + rw - 66, fy), f"{int(val*100):3d}%", fill=fcol, font=_font(12, bold=True, mono=True))
                bx1, bx2 = rx + 20, rx + rw - 20
                dr.rounded_rectangle([bx1, fy + 20, bx2, fy + 31], radius=5, fill=(24, 27, 36))
                fw = max(6, int((bx2 - bx1) * val))
                dr.rounded_rectangle([bx1, fy + 20, bx1 + fw, fy + 31], radius=5, fill=fcol)

            yield np.asarray(im, dtype=np.uint8)

    try:
        out = _write_web_mp4(_gen(), OUT_PROPOSAL / "motion_01_shadow_cad_turntable.mp4")
    finally:
        sim.close()
    return out


# ============================================================================
# MOTION 02: Animated 5-Stage Video -> SO(3) IK -> MuJoCo -> x300 Gate -> LeRobot
# ============================================================================
def render_motion_02_pipeline(sh_mod, ws_mod) -> Path:
    n_frames = FPS * 8  # 8.0s seamless loop
    sim = ws_mod.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="anchored_reach", width=340, height=240)
    cam = ws_mod.get_workstation_orbit_preset("anchored_reach", "hero_cam")
    ret = ws_mod.BimanualShadowRetargeter(filter_enabled=False)

    def _gen():
        for i in range(n_frames):
            u = i / n_frames
            t = u * 8.0
            # Live articulated 2-hand demo frame for Stage 1 & Stage 3!
            demo = ws_mod.interpolate_bimanual_demo_3d(t * 1.4, mount_mode="anchored_reach")
            rl = ret.left.retarget(demo["lm_l"], n_iters=2, geometric_hand="Left")
            rr = ret.right.retarget(demo["lm_r"], n_iters=2, geometric_hand="Right")
            bgr_s1 = sh_mod.draw_projected_human_hand_3d(
                demo["lm_r"], pose_title="21-Keypoint + ND13", gesture_label=rr["gesture_label"],
                solve_ms=rr["solve_ms"], min_pinch_mm=rr["min_pinch_mm"], w=360, h=270,
            )
            rgb_s1 = cv2.cvtColor(bgr_s1, cv2.COLOR_BGR2RGB)
            rgb_s3, _ = sim.step(demo["arm_l_6"], rl["ctrl_20"], demo["arm_r_6"], rr["ctrl_20"], substeps=6, orbit_cam=cam)

            im = _make_base_grid(t)
            dr = ImageDraw.Draw(im)
            _draw_chrome(
                dr,
                "ANIMATED SYSTEM MECHANISM · ZERO-HARDWARE DATA FACTORY",
                "Cơ Chế Hoạt Động: Từ 1 Video Tay Người → Robot 48-DOF → Dữ Liệu AI",
                "LIVE 5-STAGE MOTION GRAPHICS",
                u,
            )

            # 5 stage cards across 1280px (cw=216, gap=32 -> 5*216 + 4*32 = 1208, margin=36)
            cw, ch, gap, y0 = 216, 404, 32, 100
            active_stage = int((u * 5.0)) % 5

            # Stage 2 dynamic rotating SO(3) gizmo
            s2_im = Image.new("RGB", (200, 152), (10, 12, 18))
            s2d = ImageDraw.Draw(s2_im)
            cx, cy = 100, 82
            ang = math.pi * (0.5 - 0.5 * math.cos(2.0 * math.pi * u))  # 0 -> 180 -> 0 smoothly
            s2d.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], outline=(36, 42, 58), width=2)
            deg_now = int(round(math.degrees(ang)))
            s2d.arc([cx - 38, cy - 38, cx + 38, cy + 38], start=270 - deg_now, end=270, fill=AM, width=3)
            # Rotating dorsal normal & thumb X
            dx = int(42 * math.sin(ang))
            dy = int(-42 * math.cos(ang))
            s2d.line([(cx, cy), (cx + dx, cy + dy)], fill=CY, width=3)
            s2d.line([(cx, cy), (cx + 46, cy)], fill=RD, width=2)
            s2d.line([(cx, cy), (cx, cy - 48)], fill=EM, width=2)
            s2d.text((14, 10), f"SO(3) ROLL: {deg_now:3d}°", fill=AM, font=_font(12, bold=True, mono=True))
            s2d.text((14, 130), "MCP · PIP · DIP · Pinch", fill=LIGHT, font=_font(11, mono=True))
            rgb_s2 = np.array(s2_im)

            # Stage 4 dynamic Physics Gate x300 scanner
            s4_im = Image.new("RGB", (200, 152), (10, 12, 18))
            s4d = ImageDraw.Draw(s4_im)
            n_cur = int(30 + 270 * ((u * 1.4) % 1.0))
            n_pass = int(n_cur * 0.78)
            s4d.text((12, 10), f"ROLLOUTS: {n_cur:03d}/300", fill=EM, font=_font(13, bold=True, mono=True))
            s4d.text((12, 30), f"PASS: {n_pass:03d}  REJ: {n_cur - n_pass:02d}", fill=LIGHT, font=_font(11, mono=True))
            # Mini animated trial grid (6x3 dots)
            for gi in range(18):
                gx, gy = 16 + (gi % 6) * 29, 56 + (gi // 6) * 28
                is_rej = gi in (4, 11, 15)
                lit = (gi / 18.0) <= ((u * 1.4) % 1.0)
                col = (RD if is_rej else EM) if lit else (30, 34, 46)
                s4d.rounded_rectangle([gx, gy, gx + 22, gy + 20], radius=4, fill=col)
            rgb_s4 = np.array(s4_im)

            # Stage 5 animated LeRobot v2.1 packet export
            s5_im = Image.new("RGB", (200, 152), (10, 12, 18))
            s5d = ImageDraw.Draw(s5_im)
            s5d.text((12, 10), "LeRobot v2.1 (.zip)", fill=CY, font=_font(13, bold=True, mono=True))
            rows5 = [
                ("episode_*.parquet", EM if active_stage == 4 else LIGHT),
                ("state:60 · act:52", MUTED),
                ("videos/*.mp4", WHITE),
                ("info.json (E3M5)", AM),
                ("train_act.sh", EM),
            ]
            for ri, (rt, rc) in enumerate(rows5):
                s5d.text((12, 36 + ri * 22), rt, fill=rc, font=_font(11, mono=True))
            rgb_s5 = np.array(s5_im)

            cards = [
                ("01", "VIDEO & NĐ 13", "SmartVision + Voice", rgb_s1, CY, ["21×2 khớp 3D/2D", "Xóa mặt NĐ 13", "Ghi chú tiếng Việt"]),
                ("02", "SO(3) & IK", "Ngửa↔Úp ±180°", rgb_s2, AM, ["Tách MCP/PIP/DIP", "Xoay cổ tay 180°", "DexPilot < 3 ms"]),
                ("03", "MUJOCO 48-DOF", "Shadow E3M5 3D", rgb_s3, EM, ["Vật lý C++ 30 FPS", "12 kênh xúc giác", "5 Map công nghiệp"]),
                ("04", "NHÂN BẢN ×300", "Physics Gate + V Swift", rgb_s4, EM, ["Đa luồng song song", "Chặn mẫu trượt/lỗi", "Tự vá tham số"]),
                ("05", "LEROBOT v2.1", "Chuẩn Thương Mại", rgb_s5, CY, ["Parquet + MP4", "Khớp Shadow / G1", "Train ACT / VLA"]),
            ]

            for idx, (num, st, ss, srgb, col, buls) in enumerate(cards):
                x0 = 36 + idx * (cw + gap)
                hi = (idx == active_stage)
                dr.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=12, fill=BG_CARD_2 if hi else BG_CARD, outline=col if hi else BORDER, width=2 if hi else 1)
                dr.rounded_rectangle([x0 + 12, y0 + 12, x0 + 44, y0 + 34], radius=5, fill=(14, 17, 26), outline=col, width=1)
                dr.text((x0 + 20, y0 + 16), num, fill=col, font=_font(12, bold=True, mono=True))
                dr.text((x0 + 52, y0 + 15), st, fill=WHITE, font=_font(14, bold=True))
                dr.text((x0 + 12, y0 + 42), ss, fill=MUTED, font=_font(11, mono=True))
                _paste_rounded(im, srgb, (x0 + 8, y0 + 64, x0 + cw - 8, y0 + 216), radius=8)
                dr.line([(x0 + 12, y0 + 230), (x0 + cw - 12, y0 + 230)], fill=BORDER, width=1)
                for bi, bt in enumerate(buls):
                    by = y0 + 248 + bi * 46
                    dr.ellipse([x0 + 14, by + 5, x0 + 20, by + 11], fill=col)
                    dr.text((x0 + 28, by), bt, fill=LIGHT, font=_font(13))
                # Animated glowing data pulse along arrow!
                if idx < 4:
                    ax1, ax2, ay = x0 + cw + 3, x0 + cw + gap - 3, y0 + 140
                    dr.line([(ax1, ay), (ax2 - 5, ay)], fill=EM if idx <= active_stage else BORDER_HI, width=2)
                    dr.polygon([(ax2, ay), (ax2 - 8, ay - 5), (ax2 - 8, ay + 5)], fill=EM if idx <= active_stage else BORDER_HI)
                    pulse_x = int(ax1 + ((u * 5.0) % 1.0) * (ax2 - ax1))
                    dr.ellipse([pulse_x - 3, ay - 3, pulse_x + 3, ay + 3], fill=WHITE)

            # Bottom Kinetic KPI Strip
            by = 526
            dr.rounded_rectangle([36, by, W - 36, 682], radius=12, fill=BG_CARD, outline=BORDER, width=1)
            kpis = [
                ("0 USD", "Phần cứng thu dữ liệu", "Thay Teleop 50K–250K USD", EM),
                ("+91,7%", "Tăng Unseen Success", "8,3% → 100% nhờ Physics Gate", EM),
                ("38 / 40", "Đạt 8 kỹ năng tinh xảo", "Shadow-24 + DexArm-22 (95%)", WHITE),
                ("> 95%", "Tiết kiệm chi phí data", "$200/h Teleop → <$5/h Sim", CY),
            ]
            kw = (W - 72) // 4
            for ki, (kv, kl, kd, kc) in enumerate(kpis):
                kx = 36 + ki * kw
                if ki > 0:
                    dr.line([(kx, by + 22), (kx, by + 134)], fill=BORDER, width=1)
                dr.text((kx + 22, by + 22), kv, fill=kc, font=F_BIG)
                dr.text((kx + 22, by + 72), kl, fill=WHITE, font=_font(14, bold=True))
                dr.text((kx + 22, by + 98), kd, fill=MUTED, font=_font(12))

            yield np.asarray(im, dtype=np.uint8)

    try:
        out = _write_web_mp4(_gen(), OUT_PROPOSAL / "motion_02_video_to_motion_pipeline.mp4")
    finally:
        sim.close()
    return out


# ============================================================================
# MOTION 03: Live ±180° Palm-Up ↔ Palm-Down Animation (Front + Top-Down Split)
# ============================================================================
def render_motion_03_palm_flip(sh_mod, ws_mod) -> Path:
    n_frames = FPS * 7  # 7.0s smooth 0° -> 180° -> 0° cycle
    sim_fb = ws_mod.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="fixed_bench", width=580, height=400)
    sim_ar = ws_mod.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="anchored_reach", width=580, height=400)
    cam_fb = ws_mod.get_workstation_orbit_preset("fixed_bench", "laptop_front")
    cam_ar = ws_mod.get_workstation_orbit_preset("anchored_reach", "hero_cam")
    ret = ws_mod.BimanualShadowRetargeter(filter_enabled=False)

    # Pre-build open palm + MCP hook + PIP claw for left hand showcase!
    lm_open = sh_mod.generate_synthetic_human_hand_3d(
        finger_flex={"index": (0.04, 0.04, 0.04), "middle": (0.04, 0.04, 0.04), "ring": (0.04, 0.04, 0.04), "pinky": (0.04, 0.04, 0.04)},
        finger_splay={"index": 0.18, "middle": 0.03, "ring": -0.05, "pinky": -0.18},
        thumb_opp=-0.25, thumb_abd=0.20, thumb_flex=(0.05, 0.05),
    )
    lm_open_mr = lm_open.copy()
    lm_open_mr[:, 0] *= -1.0

    demo_hook = ws_mod.interpolate_bimanual_demo_3d(3.0, mount_mode="fixed_bench")
    ret.reset()
    c_mcp = ret.left.retarget(demo_hook["lm_l"], n_iters=3, geometric_hand="Left")["ctrl_20"].astype(np.float64)
    ret.reset()
    c_pip = ret.left.retarget(demo_hook["lm_r"] * np.array([-1.0, 1.0, 1.0]), n_iters=3, geometric_hand="Left")["ctrl_20"].astype(np.float64)

    def _gen():
        for i in range(n_frames):
            u = i / n_frames
            # Smooth 0° -> 180° -> 0° cosine wave
            ang_deg = 180.0 * (0.5 - 0.5 * math.cos(2.0 * math.pi * u))
            th = math.radians(ang_deg)
            c, s = math.cos(th), math.sin(th)
            Ry = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)
            lm_rot = (lm_open_mr - lm_open_mr[0]) @ Ry.T + lm_open_mr[0]

            ret.reset()
            rr = ret.right.retarget(lm_rot, n_iters=2, geometric_hand="Left")
            # Left hand smoothly morphs MCP Tabletop <-> PIP Claw!
            m_k = 0.5 - 0.5 * math.cos(4.0 * math.pi * u)
            hl = (1.0 - m_k) * c_mcp + m_k * c_pip

            # Front Cam (`fixed_bench`): 0° Ngửa -> 180° Úp
            arm_fb_r = np.array([0.0, 0.0, 0.02, 0.0, 0.0, -th], dtype=np.float64)
            rgb_fb, _ = sim_fb.step(np.zeros(6), hl, arm_fb_r, rr["ctrl_20"], substeps=8, orbit_cam=cam_fb)

            # Top-Down Cam (`anchored_reach`): 0° Úp gắp -> 180° Ngửa lên trời!
            roll_ar = math.pi - th  # when ang_deg=0 (Ngửa) -> roll=180°; when ang_deg=180 (Úp) -> roll=0°!
            arm_ar_r = np.array([0.08, 0.04, 0.02, roll_ar, 0.0, 0.0], dtype=np.float64)
            rgb_ar, _ = sim_ar.step(np.zeros(6), sim_ar.IDLE_HAND_20, arm_ar_r, rr["ctrl_20"], substeps=8, orbit_cam=cam_ar)

            ori = rr["palm_orientation"]
            ori_col = EM if "UP" in ori else (CY if "DOWN" in ori else AM)

            im = _make_base_grid(i / FPS)
            dr = ImageDraw.Draw(im)
            _draw_chrome(
                dr,
                "REAL-TIME 3D KINEMATIC ANIMATION · FULL ±180° PRONATION / SUPINATION",
                "Phân Biệt Trực Tiếp Tay Ngửa ↔ Tay Úp 180° (Front & Top-Down) + Khớp Từng Đốt",
                f"{ori} · {ang_deg:.1f}°",
                u,
            )

            # Left Panel: Front Cam (fixed_bench)
            dr.rounded_rectangle([36, 94, 626, 548], radius=12, fill=BG_CARD, outline=BORDER, width=1)
            dr.text((52, 108), "FRONT WEBCAM · RAY BÀN 48-DOF", fill=EM, font=F_SM)
            dr.text((52, 128), "Phải: Xoay 0° Ngửa → 180° Úp  |  Trái: MCP Hook ↔ PIP Claw", fill=MUTED, font=F_XS)
            _paste_rounded(im, rgb_fb, (44, 152, 618, 540), radius=8)

            # Right Panel: Top-Down Cam (anchored_reach)
            dr.rounded_rectangle([654, 94, 1244, 548], radius=12, fill=BG_CARD, outline=BORDER, width=1)
            dr.text((670, 108), "TOP-DOWN CAMERA · BÀN THAO TÁC 48-DOF", fill=CY, font=F_SM)
            dr.text((670, 128), f"Roll Cẳng Tay = {math.degrees(roll_ar):.1f}° (0° Úp gắp vật ↔ 180° Lật ngửa)", fill=MUTED, font=F_XS)
            _paste_rounded(im, rgb_ar, (662, 152, 1236, 540), radius=8)

            # Bottom Animated Orientation Dial & Live Angle Gauge
            dr.rounded_rectangle([36, 566, 1244, 682], radius=12, fill=BG_CARD, outline=BORDER, width=1)
            # Semicircle dial on left
            dcx, dcy = 148, 658
            dr.arc([dcx - 66, dcy - 66, dcx + 66, dcy + 66], start=180, end=360, fill=BORDER_HI, width=4)
            dr.arc([dcx - 66, dcy - 66, dcx + 66, dcy + 66], start=180, end=int(180 + ang_deg), fill=ori_col, width=5)
            nx = int(dcx - 54 * math.cos(th))
            ny = int(dcy - 54 * math.sin(th))
            dr.line([(dcx, dcy), (nx, ny)], fill=WHITE, width=3)
            dr.ellipse([dcx - 5, dcy - 5, dcx + 5, dcy + 5], fill=ori_col)

            dr.text((246, 586), "TRẠNG THÁI BÀN TAY THỜI GIAN THỰC", fill=MUTED, font=F_XS)
            dr.text((246, 610), f"{ori}   ({ang_deg:.1f}°)", fill=ori_col, font=_font(28, bold=True, mono=True))

            # Right 3 milestone indicator pills (100% synced with live orientation badge)
            milestones = [("0° NGỬA", "UP" in ori, EM), ("90° NGHIÊNG", "SIDE" in ori, AM), ("180° ÚP", "DOWN" in ori, CY)]
            for mi, (ml, ma, mc) in enumerate(milestones):
                mx = 760 + mi * 156
                dr.rounded_rectangle([mx, 598, mx + 142, 648], radius=8, fill=BG_CARD_2 if ma else BG_OBS, outline=mc if ma else BORDER, width=2 if ma else 1)
                dr.text((mx + 22, 614), ml, fill=mc if ma else MUTED, font=F_SM)

            yield np.asarray(im, dtype=np.uint8)

    try:
        out = _write_web_mp4(_gen(), OUT_PROPOSAL / "motion_03_palm_flip_180_animation.mp4")
    finally:
        sim_fb.close()
        sim_ar.close()
    return out


# ============================================================================
# MOTION 04: Live 3D Flythrough Across All 5 Interactive Industrial Maps
# ============================================================================
def render_motion_04_5maps_flythrough(ws_mod) -> Path:
    per_map = int(FPS * 1.6)  # 1.6s per map x 5 = 8.0s smooth loop
    maps_cfg = [
        ("ball_sorting",  "MAP 01 · SẮP XẾP BÓNG MÀU",       "22/30 PASS (73,3%) · 98,4/100 · 1.410 frames LeRobot v2.1", 10.0, 48.0, -38.0, EM),
        ("kitting_bench", "MAP 02 · ĐÓNG BỘ LINH KIỆN",      "Đóng khay 3 hình khối: Power / Tripod / Pinch Grasp",       -25.0, 20.0, -36.0, CY),
        ("control_panel", "MAP 03 · BẢNG VAN & NÚT BẤM",     "Xoay van 3 chấu công nghiệp + vặn núm + nhấn nút lò xo",   -16.0, 16.0, -44.0, AM),
        ("pour_lab",      "MAP 04 · RÓT MẪU THÍ NGHIỆM",     "Ôm cốc 8 vách & rót chính xác 4 viên mẫu vào khay hứng",    18.0, 52.0, -34.0, CY),
        ("free_sandbox",  "MAP 05 · BÀN TỰ DO (SANDBOX)",    "Rubik 6 màu, bóng, trụ, thanh dài — Zero-Code Skill Factory",-20.0, 20.0, -52.0, EM),
    ]
    total_f = per_map * len(maps_cfg)

    def _gen():
        global_i = 0
        for mi, (mid, mtitle, msub, az0, az1, el_base, mcol) in enumerate(maps_cfg):
            sim = ws_mod.BimanualWorkstationSimulator(map_id=mid, mount_mode="anchored_reach", width=1192, height=540)
            try:
                for fi in range(per_map):
                    u_m = fi / max(1, per_map - 1)
                    u_tot = global_i / total_f
                    az = az0 + (az1 - az0) * u_m
                    el = el_base + 4.0 * math.sin(math.pi * u_m)
                    cam = {"azimuth": az, "elevation": el, "distance": 0.86, "lookat": [0.10, 0.00, 0.07]}
                    # Gentle live reaching animation of both hands over the map
                    al = np.array([0.05 + 0.05 * math.sin(math.pi * u_m), -0.02 * math.cos(math.pi * u_m), -0.03 * math.sin(math.pi * u_m), 0.0, 0.0, 0.0])
                    ar = np.array([0.05 + 0.04 * math.cos(math.pi * u_m), 0.02 * math.sin(math.pi * u_m), -0.03 * math.sin(math.pi * u_m), 0.0, 0.0, 0.0])
                    rgb, _ = sim.step(al, sim.IDLE_HAND_20, ar, sim.IDLE_HAND_20, substeps=6, orbit_cam=cam)

                    im = _make_base_grid(global_i / FPS)
                    dr = ImageDraw.Draw(im)
                    _draw_chrome(
                        dr,
                        "ZERO-CODE SKILL FACTORY · LIVE 3D WORKSTATION FLYTHROUGH",
                        "5 Bản Đồ Tác Vụ Công Nghiệp 3D — Bàn 2 Tay Shadow Hand 48-DOF",
                        f"MAP {mi + 1}/5 · 48-DOF LIVE",
                        u_tot,
                    )

                    dr.rounded_rectangle([36, 94, 1244, 616], radius=12, fill=BG_CARD, outline=BORDER, width=1)
                    _paste_rounded(im, rgb, (44, 102, 1236, 608), radius=8)

                    # Floating Obsidian Overlay Tag bottom-left of viewport
                    dr.rounded_rectangle([58, 534, 790, 594], radius=10, fill=(8, 10, 15), outline=mcol, width=1)
                    dr.text((74, 543), mtitle, fill=mcol, font=_font(16, bold=True, mono=True))
                    dr.text((74, 566), msub, fill=LIGHT, font=_font(13))

                    # Bottom 5-Map Pill Selector Strip showing active highlight!
                    bw = (W - 72 - 4 * 12) // 5
                    short_names = ["01 Bóng màu", "02 Đóng bộ", "03 Van & Nút", "04 Rót Lab", "05 Tự do"]
                    for bi, sn in enumerate(short_names):
                        bx = 36 + bi * (bw + 12)
                        is_a = (bi == mi)
                        dr.rounded_rectangle([bx, 632, bx + bw, 678], radius=8, fill=BG_CARD_2 if is_a else BG_CARD, outline=mcol if is_a else BORDER, width=2 if is_a else 1)
                        dr.text((bx + 20, 646), sn, fill=WHITE if is_a else MUTED, font=F_SM)

                    global_i += 1
                    yield np.asarray(im, dtype=np.uint8)
            finally:
                sim.close()

    return _write_web_mp4(_gen(), OUT_PROPOSAL / "motion_04_5maps_flythrough.mp4")


def generate_all_motion_videos() -> list[Path]:
    OUT_PROPOSAL.mkdir(parents=True, exist_ok=True)
    OUT_WEB.mkdir(parents=True, exist_ok=True)
    sh_mod = _load("10_shadow_dexpilot_retargeting.py", "mg_sh")
    ws_mod = _load("12_bimanual_shadow_workstation.py", "mg_ws")

    outputs = [
        render_motion_01_shadow_cad(sh_mod),
        render_motion_02_pipeline(sh_mod, ws_mod),
        render_motion_03_palm_flip(sh_mod, ws_mod),
        render_motion_04_5maps_flythrough(ws_mod),
    ]
    for p in outputs:
        shutil.copy2(p, OUT_WEB / p.name)
        print(f"[MOTION OK] {p.name} -> {p.stat().st_size / 1024:.0f} KB", flush=True)
    return outputs


if __name__ == "__main__":
    generate_all_motion_videos()
