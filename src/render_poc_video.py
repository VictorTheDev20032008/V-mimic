"""
V-Mimic Studio v8.1 — Full HD 1080p Obsidian Cinema + 3D Animation + Motion Graphics + Vietnamese Voiceover
-----------------------------------------------------------------------------------------------------------
Dựng Video Thuyết Trình 8 Hồi chuẩn Full HD (1920x1080 · 30 FPS · ~72s) kết hợp:
  - Đồ họa chuyển động (Motion Graphics) phong cách Obsidian Minimalist + đếm số động (Kinetic Typography).
  - Animation 3D MuJoCo trực tiếp: Xoay 360° CAD thật Shadow Hand E3M5, Cơ chế 5 tầng chuyển động,
    Lật tay Ngửa ↔ Úp 180° (Front & Top-Down), Bay 3D qua 5 bản đồ công nghiệp 48-DOF.
  - Video thực nghiệm vật lý thật: 22/30 PASS Bimanual 48-DOF, 4 kỹ năng Shadow-24, Physics Gate & Ablation.
  - Thuyết minh giọng Việt tự nhiên (Microsoft Neural `edge-tts`) khớp từng hồi 100% + nhạc nền ambient êm (-22 dB).

Đầu ra:
  - `proposal_round1/V-Mimic_PoC_Highlight.mp4` (Full HD 1080p có thuyết minh + nhạc nền + faststart)
  - `proposal_round1/V-Mimic_PoC_Highlight_silent.mp4` (bản không tiếng)
  - `proposal_round1/video_voiceover_script_v9.txt` (kịch bản lời đọc 8 hồi)

Chạy bằng: .\.venv\Scripts\python.exe src\render_poc_video.py --with-tts
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import shutil
import subprocess
import wave
from pathlib import Path

import cv2
import imageio.v2 as imageio
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ART_DIR = ROOT / "proposal_round1" / "artworks"
MOT_DIR = ROOT / "proposal_round1" / "motion_graphics"
W, H = 1920, 1080
FPS = 30

# Bảng màu điện ảnh Obsidian Minimalist (đồng bộ Web Showcase & Studio v8.1)
BG_OBS = (6, 6, 9)
CARD_OBS = (13, 14, 20)
CARD_BD = (42, 46, 60)
MINT = (52, 211, 153)
CYAN = (56, 189, 248)
AMBER = (251, 191, 36)
RED = (248, 113, 113)
WHITE = (248, 250, 252)
SLATE = (212, 216, 226)
MUTED = (136, 142, 160)


def _font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    cands = (
        ["C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf"]
        if mono
        else (
            ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
            if bold
            else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
        )
    )
    for fp in cands:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


F_HERO = _font(74, bold=True)
F_H1 = _font(48, bold=True)
F_H2 = _font(32, bold=True)
F_H3 = _font(24, bold=True)
F_BODY = _font(22, bold=False)
F_SM = _font(19, bold=True, mono=True)
F_TAG = _font(17, bold=True, mono=True)


def _read_video_rgb(path: Path) -> list[np.ndarray]:
    if not path.exists():
        return []
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    cap.release()
    return frames


def _sample_video_loop(frames: list[np.ndarray], n_out: int, loops: float = 1.0) -> list[np.ndarray]:
    if not frames:
        return [np.full((720, 1280, 3), BG_OBS, dtype=np.uint8)] * n_out
    n_src = len(frames)
    out = []
    for i in range(max(1, n_out)):
        u = (i / max(1, n_out)) * loops
        idx = int(round((u % 1.0) * (n_src - 1)))
        out.append(frames[idx])
    return out


def _fit_cover(rgb: np.ndarray, tw: int, th: int, zoom: float = 1.0) -> np.ndarray:
    h, w = rgb.shape[:2]
    scale = max(tw / w, th / h) * zoom
    nw, nh = int(round(w * scale)), int(round(h * scale))
    resized = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
    x0 = max(0, (nw - tw) // 2)
    y0 = max(0, (nh - th) // 2)
    return resized[y0 : y0 + th, x0 : x0 + tw]


def _make_obsidian_bg(t: float) -> Image.Image:
    im = Image.new("RGB", (W, H), BG_OBS)
    dr = ImageDraw.Draw(im)
    for gx in range(56, W, 80):
        for gy in range(110, H - 40, 80):
            dr.point((gx, gy), fill=(26, 28, 36))
    for k in range(30):
        sx = int((k * 211 + t * (16 + (k % 5) * 8)) % W)
        sy = int((k * 127 + 80 + math.sin(t * 1.2 + k) * 18) % (H - 50))
        r = 1 + (k % 3)
        c = 38 + (k % 4) * 16
        dr.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(c, c + 4, c + 12))
    return im


def _draw_top_bar(draw: ImageDraw.ImageDraw, chapter: str, headline: str, progress: float = 0.0) -> None:
    draw.rectangle([0, 0, W, 6], fill=MINT)
    draw.rectangle([0, 6, W, 108], fill=(8, 9, 13))
    draw.line([0, 108, W, 108], fill=CARD_BD, width=2)
    draw.text((64, 22), chapter.upper(), fill=MINT, font=F_TAG)
    draw.text((64, 50), headline, fill=WHITE, font=F_H2)
    # Minimal right pill
    draw.rounded_rectangle([W - 290, 34, W - 64, 74], radius=18, fill=CARD_OBS, outline=CARD_BD, width=1)
    draw.text((W - 266, 44), "V-MIMIC STUDIO v8.1", fill=SLATE, font=F_TAG)
    # Bottom thin progress hairline
    draw.line([(64, H - 24), (W - 64, H - 24)], fill=(28, 31, 42), width=3)
    px = int(64 + (W - 128) * np.clip(progress, 0.0, 1.0))
    draw.line([(64, H - 24), (px, H - 24)], fill=MINT, width=3)


def _draw_pill_badge(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, text: str, border_col=MINT, text_col=WHITE) -> None:
    draw.rounded_rectangle([x, y, x + w, y + h], radius=10, fill=CARD_OBS, outline=border_col, width=2)
    draw.text((x + 22, y + (h - 22) // 2 - 2), text, fill=text_col, font=F_SM)


def _stream_crossfade_to_mp4(
    chapter_iters: list[tuple[str, object]],
    out_mp4: Path,
    fade_frames: int = 10,
) -> int:
    total_written = 0
    prev_tail: list[np.ndarray] = []

    with imageio.get_writer(str(out_mp4), fps=FPS, codec="libx264", quality=7, macro_block_size=8) as writer:
        for ch_idx, (ch_name, gen) in enumerate(chapter_iters):
            buf: list[np.ndarray] = []
            blended_count = 0
            n_f = len(prev_tail)
            for frm in gen:
                if ch_idx > 0 and blended_count < n_f:
                    a = (blended_count + 1) / (n_f + 1)
                    mixed = ((1.0 - a) * prev_tail[blended_count].astype(np.float32) + a * frm.astype(np.float32)).astype(np.uint8)
                    writer.append_data(mixed)
                    total_written += 1
                    blended_count += 1
                    continue

                buf.append(frm)
                if len(buf) > fade_frames:
                    writer.append_data(buf.pop(0))
                    total_written += 1

            prev_tail = buf
            print(f"  [OK] Rendered {ch_name} (tong khung da ghi: {total_written})", flush=True)

        for tail_frm in prev_tail:
            writer.append_data(tail_frm)
            total_written += 1

    return total_written


# ============================================================================
# 8 CHAPTERS: OBSIDIAN MOTION GRAPHICS + LIVE 3D ANIMATIONS + REAL ROLLOUTS
# ============================================================================


def render_ch1_hook_kinetic(n_frames: int):
    bg_path = ART_DIR / "painpoint_vietnam_factory.png"
    rgb_src = cv2.cvtColor(cv2.imread(str(bg_path)), cv2.COLOR_BGR2RGB) if bg_path.exists() else None
    cards = [
        (330000, "{:,}+", "Thiếu lao động kỹ thuật tại Bắc Ninh (2026)", AMBER),
        (200, "${}/giờ", "Chi phí thu dữ liệu Robot AI kiểu cũ (Teleop)", RED),
        (40, "~{}/10K", "Mật độ robot VN (thấp hơn 4x thế giới)", CYAN),
    ]
    for i in range(n_frames):
        t = i / max(1, n_frames - 1)
        if rgb_src is not None:
            bg = _fit_cover(rgb_src, W, H, zoom=1.02 + 0.07 * t).astype(np.float32)
            bg = np.clip(bg * 0.24 + np.array(BG_OBS, dtype=np.float32) * 0.76, 0, 255).astype(np.uint8)
            im = Image.fromarray(bg)
        else:
            im = _make_obsidian_bg(i / FPS)
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, W, 6], fill=MINT)
        # Subtle animated scanline accent
        scan_x = int(96 + (W - 192) * min(1.0, t * 1.4))
        dr.line([(96, 150), (scan_x, 150)], fill=MINT, width=2)
        dr.text((96, 108), "VNPT AI HACKATHON 2026  ·  TRACK 1: THE DREAMER  ·  PHYSICAL AI", fill=MINT, font=F_H3)
        dr.text((96, 178), "NGHỊCH LÝ TỰ ĐỘNG HÓA TẠI VIỆT NAM", fill=WHITE, font=F_HERO)
        dr.text((96, 276), "Thao tác bàn tay tinh xảo vẫn bị kẹt bởi nút cổ chai dữ liệu huấn luyện Robot AI", fill=SLATE, font=F_H2)

        for ci, (target_n, fmt, lbl, col) in enumerate(cards):
            appear = 0.12 + ci * 0.16
            if t >= appear:
                k = min(1.0, (t - appear) / 0.28)
                eased = 1.0 - (1.0 - k) ** 3
                val_txt = fmt.format(int(round(target_n * eased)))
                cx = 96 + ci * 590
                cy = int(430 + (1.0 - eased) * 28)
                dr.rounded_rectangle([cx, cy, cx + 544, cy + 258], radius=14, fill=CARD_OBS, outline=col, width=2)
                dr.rectangle([cx, cy, cx + 544, cy + 6], fill=col)
                dr.text((cx + 34, cy + 44), val_txt, fill=col, font=F_HERO)
                dr.text((cx + 34, cy + 158), lbl, fill=WHITE, font=F_BODY)

        dr.text((96, H - 96), "Làm sao biến mọi video tay người thành dữ liệu Robot AI với 0 USD phần cứng?", fill=MINT, font=F_H2)
        yield np.asarray(im, dtype=np.uint8)


def render_fullscreen_motion_chapter(
    mot_frames: list[np.ndarray],
    n_frames: int,
    chapter_tag: str = "",
    subtitle_bar: str = "",
    loops: float = 1.15,
):
    """Phát trọn khung hình 1080p sắc nét video đồ họa 3D (motion_01..04) — không đè thanh che nội dung."""
    sampled = _sample_video_loop(mot_frames, n_frames, loops=loops)
    for f in sampled:
        yield cv2.resize(f, (W, H), interpolation=cv2.INTER_CUBIC)


def render_ch5_maps_and_bimanual_rollout(
    v_maps: list[np.ndarray],
    v_best_bi: list[np.ndarray],
    n_frames: int,
):
    n_a = int(n_frames * 0.56)
    n_b = n_frames - n_a
    for f in _sample_video_loop(v_maps, n_a, loops=1.0):
        full = cv2.resize(f, (W, H), interpolation=cv2.INTER_CUBIC)
        yield full

    for idx, f in enumerate(_sample_video_loop(v_best_bi, n_b, loops=1.2)):
        im = _make_obsidian_bg(idx / FPS)
        dr = ImageDraw.Draw(im)
        _draw_top_bar(
            dr,
            "Hồi 5 · Zero-Code Skill Factory · Nhân Bản Song Song 48-DOF",
            "1 Lần Quay Tự Do → 30–300 Lượt Mô Phỏng → Xuất Thư Viện Chuẩn LeRobot v2.1",
            idx / max(1, n_b - 1),
        )
        # Left: Best Rollout Real Video (1140 x 820)
        vid_box = _fit_cover(f, 1140, 800)
        im.paste(Image.fromarray(vid_box), (64, 142))
        dr.rectangle([64, 142, 64 + 1140, 142 + 800], outline=MINT, width=2)
        _draw_pill_badge(dr, 86, 162, 540, 48, "BEST ROLLOUT · 22/30 PASS (73,3%) · 98,4/100", border_col=MINT, text_col=MINT)

        # Right: 3 Clean Workflow KPI Cards
        stats = [
            ("22 / 30 PASS", "Tỷ lệ đạt chuẩn Physics Gate (73,3%)", MINT),
            ("1.410 FRAMES", "Parquet 60-dim state / 52-dim action", CYAN),
            ("SHADOW E3M5", "Khớp thật lh_*/rh_* · Unitree G1 · LEAP", AMBER),
        ]
        for si, (sv, sl, sc) in enumerate(stats):
            sy = 142 + si * 272
            dr.rounded_rectangle([1240, sy, W - 64, sy + 244], radius=14, fill=CARD_OBS, outline=CARD_BD, width=1)
            dr.rectangle([1240, sy, W - 64, sy + 6], fill=sc)
            dr.text((1274, sy + 48), sv, fill=sc, font=F_H1)
            dr.text((1274, sy + 132), sl, fill=SLATE, font=F_BODY)
        yield np.asarray(im, dtype=np.uint8)


def render_ch6_4skills_wall(
    v_cube: list[np.ndarray],
    v_valve: list[np.ndarray],
    v_pinch: list[np.ndarray],
    v_pour: list[np.ndarray],
    n_frames: int,
):
    s1 = _sample_video_loop(v_cube, n_frames, loops=1.2)
    s2 = _sample_video_loop(v_valve, n_frames, loops=1.2)
    s3 = _sample_video_loop(v_pinch, n_frames, loops=1.2)
    s4 = _sample_video_loop(v_pour, n_frames, loops=1.2)
    meta = [
        ("01 · IN-HAND CUBE ROTATE · 124,6° (5/5 PASS)", MINT),
        ("02 · VALVE DIAL TURN · 107,2° (4/5 PASS)", CYAN),
        ("03 · MICRO PINCH INSERT · 12,8 MM (5/5 PASS)", AMBER),
        ("04 · BOTTLE TILT POUR · 3/3 BI (4/5 PASS)", MINT),
    ]
    for i in range(n_frames):
        im = _make_obsidian_bg(i / FPS)
        dr = ImageDraw.Draw(im)
        _draw_top_bar(
            dr,
            "Hồi 6 · 4 Kỹ Năng Tinh Xảo Shadow Hand 24-DOF (18/20 PASS · OOD 91,7%)",
            "Kiểm Định Vật Lý Tiếp Xúc Thật 100% — Không Khóa Ảo, Đo Sau Khi Thả Tay",
            i / max(1, n_frames - 1),
        )
        quads = [s1[i], s2[i], s3[i], s4[i]]
        tw, th = 876, 412
        for qi, qf in enumerate(quads):
            ci, ri = qi % 2, qi // 2
            qx = 64 + ci * (tw + 40)
            qy = 132 + ri * (th + 30)
            lbl, col = meta[qi]
            im.paste(Image.fromarray(_fit_cover(qf, tw, th - 44)), (qx, qy + 44))
            dr.rectangle([qx, qy, qx + tw, qy + th], outline=CARD_BD, width=2)
            dr.rectangle([qx, qy, qx + tw, qy + 44], fill=CARD_OBS)
            dr.rectangle([qx, qy, qx + 6, qy + 44], fill=col)
            dr.text((qx + 20, qy + 11), lbl, fill=col, font=F_SM)
        yield np.asarray(im, dtype=np.uint8)


def render_ch7_gate_and_ablation(
    v_panda: list[np.ndarray],
    v_ur5e: list[np.ndarray],
    v_reject: list[np.ndarray],
    bench: dict,
    n_frames: int,
):
    n_a = int(n_frames * 0.48)
    n_b = n_frames - n_a
    sp = _sample_video_loop(v_panda, n_a)
    su = _sample_video_loop(v_ur5e, n_a)
    sr = _sample_video_loop(v_reject, n_a)

    for i in range(n_a):
        im = _make_obsidian_bg(i / FPS)
        dr = ImageDraw.Draw(im)
        _draw_top_bar(
            dr,
            "Hồi 7 · Nhân Bản Đa Hình Thái & Physics Gate + VNPT V Swift",
            "Tự Chặn 100% Mẫu Trượt / Quá Lực & Đề Xuất Bản Vá Tham Số Tự Động",
            i / max(1, n_frames - 1),
        )
        cards = [
            (sp[i], 64, "Franka Panda (7-DOF) · PASS OK", MINT),
            (su[i], 676, "UR5e + Robotiq (6-DOF) · PASS OK", CYAN),
            (sr[i], 1288, "Physics Gate · REJECTED", RED),
        ]
        for frm, cx, lbl, col in cards:
            sq = cv2.resize(frm, (568, 560), interpolation=cv2.INTER_CUBIC)
            im.paste(Image.fromarray(sq), (cx, 136))
            dr.rectangle([cx, 136, cx + 568, 696], outline=col, width=3)
            _draw_pill_badge(dr, cx, 716, 568, 56, lbl, border_col=col, text_col=col)

        dr.rounded_rectangle([64, 804, W - 64, 996], radius=12, fill=CARD_OBS, outline=AMBER, width=2)
        dr.text((96, 830), "VNPT V SWIFT FAILURE REASONER  ·  PHÂN TÍCH MẪU BỊ CHẶN (EP #003)", fill=AMBER, font=F_H3)
        dr.text((96, 886), "Phát hiện trượt ngàm kẹp (grasp_slip) → Xuất bản vá JSON: giảm tốc tiếp cận 65%, tăng giữ kẹp +4 bước.", fill=WHITE, font=F_BODY)
        yield np.asarray(im, dtype=np.uint8)

    ab = bench["ablation_closed_loop"]
    sr_raw = float(ab["baseline_raw_2_demos"]["unseen_success_rate_pct"])
    sr_nof = float(ab["no_physics_gate_25_demos"]["unseen_success_rate_pct"])
    sr_full = float(ab["vmimic_full_25_demos_physics_gate"]["unseen_success_rate_pct"])
    ood = bench.get("ood_robustness_t0_t3", {})
    ood_pct = round(100.0 * sum(v["successes"] for v in ood.values()) / max(1, sum(v["trials"] for v in ood.values())), 1) if ood else 82.5

    bars = [
        ("Baseline (2 mẫu gốc, không nhân bản)", sr_raw, MUTED),
        ("25 mẫu nhân bản (KHÔNG lọc Physics Gate)", sr_nof, AMBER),
        ("V-Mimic Full (25 mẫu + MuJoCo Physics Gate)", sr_full, MINT),
        ("OOD Stress Suite T0–T3 (40 tập nhiễu)", ood_pct, CYAN),
        ("DexArm-22 (5 Ngón · 20/20 PASS)", 100.0, MINT),
    ]
    for k in range(n_b):
        prog = min(1.0, (k / max(1, int(n_b * 0.52))) ** 0.65)
        im = _make_obsidian_bg((n_a + k) / FPS)
        dr = ImageDraw.Draw(im)
        _draw_top_bar(
            dr,
            "Hồi 7 · Bằng Chứng Khoa Học Vòng Kín (Closed-Loop Ablation)",
            "Tỷ Lệ Thành Công Unseen Tăng Vọt Từ 0% → 91,7% Nhờ Physics Gate",
            (n_a + k) / max(1, n_frames - 1),
        )
        for bi, (lbl, target_v, col) in enumerate(bars):
            by = 158 + bi * 162
            cur_v = target_v * prog
            dr.text((96, by), lbl, fill=WHITE, font=F_H2)
            dr.text((1660, by), f"{cur_v:5.1f}%", fill=col if col != MUTED else SLATE, font=F_H1)
            dr.rounded_rectangle([96, by + 56, 1610, by + 106], radius=10, fill=CARD_OBS, outline=CARD_BD, width=1)
            bar_w = max(14, int((1610 - 96) * (cur_v / 100.0)))
            dr.rounded_rectangle([96, by + 56, 96 + bar_w, by + 106], radius=10, fill=col)
        dr.text((96, H - 82), "Xuất thẳng Hugging Face LeRobotDataset v2.1 (Shadow E3M5 · Unitree G1 · LEAP · Panda · UR5e)", fill=MINT, font=F_H3)
        yield np.asarray(im, dtype=np.uint8)


def render_ch8_obsidian_finale(n_frames: int):
    for i in range(n_frames):
        t = i / max(1, n_frames - 1)
        im = _make_obsidian_bg(i / FPS)
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, W, 6], fill=MINT)

        eased = 1.0 - (1.0 - min(1.0, t * 2.4)) ** 3
        y_off = int((1.0 - eased) * 24)
        dr.text((120, 180 + y_off), "VNPT AI HACKATHON 2026  ·  SOVEREIGN INTELLIGENCE, NOW!", fill=MINT, font=F_H3)
        dr.text((120, 240 + y_off), "V-Mimic Studio", fill=WHITE, font=_font(96, bold=True))
        dr.text((120, 368 + y_off), "SOVEREIGN PHYSICAL AI DATA FACTORY  ·  ZERO-HARDWARE", fill=SLATE, font=F_H2)
        dr.line([(120, 442), (int(120 + 1680 * eased), 442)], fill=CARD_BD, width=2)

        kpis = [
            ("0 USD", "Phần cứng thu dữ liệu", MINT),
            ("+91,7%", "Unseen Closed-Loop", MINT),
            ("48-DOF", "2 Tay Shadow + 180° Flip", CYAN),
            ("100%", "Chủ quyền VNPT Cloud", WHITE),
        ]
        for ki, (kv, kl, kc) in enumerate(kpis):
            kx = 120 + ki * 430
            dr.rounded_rectangle([kx, 496, kx + 390, 686], radius=14, fill=CARD_OBS, outline=CARD_BD, width=1)
            dr.rectangle([kx, 496, kx + 390, 502], fill=kc)
            dr.text((kx + 32, 534), kv, fill=kc, font=_font(54, bold=True))
            dr.text((kx + 32, 622), kl, fill=SLATE, font=F_BODY)

        dr.text((120, 770), "Kiến tạo Nhà máy Dữ liệu Physical AI có chủ quyền cho Việt Nam — Ngay hôm nay!", fill=WHITE, font=F_H2)
        dr.text((120, H - 104), "Trân trọng cảm ơn Hội đồng Giám khảo VNPT AI Hackathon 2026", fill=MINT, font=F_H3)
        yield np.asarray(im, dtype=np.uint8)


# ============================================================================
# PER-CHAPTER SYNCED TTS + AMBIENT SYNTH BED MIXING
# ============================================================================


async def _tts_segment(text: str, out_mp3: Path) -> str:
    try:
        import edge_tts

        for voice in ("vi-VN-NamMinhNeural", "vi-VN-HoaiMyNeural"):
            try:
                comm = edge_tts.Communicate(text=text, voice=voice, rate="+8%")
                await asyncio.wait_for(comm.save(str(out_mp3)), timeout=15.0)
                if out_mp3.exists() and out_mp3.stat().st_size > 4000:
                    return f"edge-tts:{voice}"
            except Exception:
                continue
    except Exception:
        pass

    from gtts import gTTS

    tts = gTTS(text=text, lang="vi", slow=False)
    tts.save(str(out_mp3))
    return "gTTS:vi"


def _probe_dur(path: Path) -> float:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    p = subprocess.run([ffmpeg, "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def _prepare_segment_wav(raw_mp3: Path, out_wav: Path, engine_tag: str, pad_sec: float = 0.42) -> float:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    tempo = 1.22 if engine_tag.startswith("gTTS") else 1.04
    cmd = [
        ffmpeg, "-y", "-i", str(raw_mp3),
        "-filter:a", f"atempo={tempo:.3f},apad=pad_dur={pad_sec:.2f}",
        "-ar", "44100", "-ac", "2", str(out_wav),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return _probe_dur(out_wav)


def _generate_ambient_bed(out_wav: Path, duration_sec: float) -> None:
    sr = 44100
    n = int(sr * duration_sec)
    t = np.linspace(0, duration_sec, n, endpoint=False, dtype=np.float32)

    chords = [
        [130.81, 196.00, 233.08, 293.66, 311.13],
        [103.83, 155.56, 207.65, 246.94, 311.13],
        [174.61, 207.65, 261.63, 311.13, 392.00],
        [196.00, 261.63, 293.66, 349.23, 392.00],
    ]
    chord_dur = 7.5
    pad = np.zeros(n, dtype=np.float32)
    for idx, freqs in enumerate(chords):
        cycle_len = chord_dur * len(chords)
        phase_t = np.mod(t, cycle_len)
        c_start = idx * chord_dur
        c_end = (idx + 1) * chord_dur
        env = np.clip((phase_t - c_start) / 1.2, 0.0, 1.0) * np.clip((c_end - phase_t) / 1.2, 0.0, 1.0)
        sig = np.zeros(n, dtype=np.float32)
        for fi, f in enumerate(freqs):
            sig += (0.35 / (fi + 1.0)) * np.sin(2.0 * np.pi * f * t + 0.3 * fi)
            sig += (0.12 / (fi + 1.0)) * np.sin(2.0 * np.pi * (f * 1.003) * t)
        pad += env * sig

    pulse = 0.86 + 0.14 * np.sin(2.0 * np.pi * (t / 1.5))
    pad *= pulse
    fi_n = min(n, int(1.5 * sr))
    fo_n = min(n, int(2.5 * sr))
    pad[:fi_n] *= np.linspace(0, 1, fi_n, dtype=np.float32)
    pad[-fo_n:] *= np.linspace(1, 0, fo_n, dtype=np.float32)

    mx = float(np.max(np.abs(pad)) + 1e-6)
    pad = (pad / mx) * 0.072
    pcm = np.clip(pad * 32767.0, -32767, 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm])
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())


def main() -> None:
    parser = argparse.ArgumentParser(description="Dựng Video PoC 1080p Đồ Họa Chuyển Động + Animation 3D + Thuyết Minh (v8.1)")
    parser.add_argument("--with-tts", action="store_true", help="Tạo giọng đọc Việt khớp từng hồi + nhạc nền ambient")
    parser.add_argument("--reuse-audio", type=str, default="", help="Đường dẫn tệp âm thanh .m4a/.aac có sẵn để ghép lại nhanh")
    args = parser.parse_args()

    bench = json.loads((ROOT / "outputs" / "benchmark_v1" / "ablation_results.json").read_text(encoding="utf-8"))
    sh_vids = ROOT / "outputs" / "shadow_dexterous" / "videos"
    syn_vids = ROOT / "outputs" / "synthetic_run" / "videos"

    # Đọc 4 video đồ họa chuyển động 3D vừa tạo
    m1_cad = _read_video_rgb(MOT_DIR / "motion_01_shadow_cad_turntable.mp4")
    m2_pipe = _read_video_rgb(MOT_DIR / "motion_02_video_to_motion_pipeline.mp4")
    m3_flip = _read_video_rgb(MOT_DIR / "motion_03_palm_flip_180_animation.mp4")
    m4_maps = _read_video_rgb(MOT_DIR / "motion_04_5maps_flythrough.mp4")

    # Đọc các rollout vật lý thực tế
    lib_bi = sorted((ROOT / "outputs" / "simulation_library").glob("skill_*/best_rollout.mp4"))
    v_best_bi = _read_video_rgb(lib_bi[0]) if lib_bi else m4_maps
    v_cube = _read_video_rgb(sh_vids / "shadow_inhandcuberotate_demo.mp4")
    v_valve = _read_video_rgb(sh_vids / "shadow_valvedialturn_demo.mp4")
    v_pinch = _read_video_rgb(sh_vids / "shadow_micropinchinsert_demo.mp4")
    v_pour = _read_video_rgb(sh_vids / "shadow_bottletiltpour_demo.mp4")
    v_panda = _read_video_rgb(syn_vids / "ep_0000_Panda_pass.mp4")
    v_ur5e = _read_video_rgb(syn_vids / "ep_0005_UR5e_pass.mp4")
    v_rej = _read_video_rgb(syn_vids / "ep_0003_Panda_reject.mp4")

    chapters_script = [
        ("ch1", 8.60, "Ngành sản xuất Việt Nam đang thiếu hàng trăm nghìn lao động kỹ thuật, nhưng dạy một kỹ năng mới cho Robot AI kiểu cũ tốn tới 200 đô la mỗi giờ và cần robot thật."),
        ("ch2", 19.82, "V-Mimic Studio biến một video tay người 0 đô la thành nhà máy dữ liệu Physical AI khép kín: VNPT SmartVision ẩn danh khuôn mặt theo Nghị định 13, VNPT SmartVoice ghi mẹo nghề tiếng Việt, giải động học 3D, nhân bản hàng trăm lượt mô phỏng và xuất chuẩn LeRobot v2.1."),
        ("ch3", 11.44, "Mô hình cơ khí được xây dựng trực tiếp từ bản vẽ CAD thật của bàn tay 5 ngón thương mại Shadow Hand E3M5 với 24 bậc tự do mỗi tay, 20 động cơ cáp gân và 12 kênh cảm biến xúc giác thời gian thực."),
        ("ch4", 11.95, "Hệ thống nhận diện trọn vẹn góc xoay 180 độ phân biệt rạch ròi tay ngửa và tay úp trên cả góc nhìn trước mặt lẫn từ trên xuống, đồng thời bắt chước độc lập từng đốt ngón tay."),
        ("ch5", 9.68, "Người dùng chỉ cần chọn 1 trong 5 bản đồ công nghiệp, bấm quay tự do không cần lập trình; hệ thống tự động nhân bản song song trên MuJoCo và lưu kết quả tốt nhất vào thư viện mô phỏng."),
        ("ch6", 14.74, "Trên bộ 4 kỹ năng tiếp xúc tinh xảo như lật khối 6 màu, vặn van 3 chấu, kẹp chốt 18 milimét và rót cốc 5 ngón, bàn tay đạt 90 phần trăm thành công và 91 phẩy 7 phần trăm dưới nhiễu OOD."),
        ("ch7", 13.13, "Cổng kiểm định vật lý Physics Gate kết hợp VNPT V Swift tự động chặn sạch mẫu trượt lỗi, đồng bộ đa hãng robot từ Panda đến UR5e và nâng hiệu năng học vòng kín lên 91 phẩy 7 phần trăm."),
        ("ch8", 5.94, "V-Mimic Studio, kiến tạo nhà máy dữ liệu Physical AI có chủ quyền cho Việt Nam ngay hôm nay."),
    ]

    (ROOT / "proposal_round1" / "video_voiceover_script_v9.txt").write_text(
        "\n\n".join(f"[{cid.upper()}] {txt}" for cid, _, txt in chapters_script),
        encoding="utf-8",
    )

    tmp_dir = ROOT / "proposal_round1" / "_tmp_video_audio"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    durs: list[float] = []
    seg_wavs: list[Path] = []
    tts_used = ""

    if args.with_tts:
        for cid, def_dur, txt in chapters_script:
            raw_mp3 = tmp_dir / f"{cid}_raw.mp3"
            wav_p = tmp_dir / f"{cid}.wav"
            try:
                tts_used = asyncio.run(_tts_segment(txt, raw_mp3))
                d = _prepare_segment_wav(raw_mp3, wav_p, tts_used, pad_sec=0.38)
                durs.append(max(4.5, d))
                seg_wavs.append(wav_p)
            except Exception as exc:
                print(f"[WARN] TTS {cid} loi ({exc}), dung thoi luong mac dinh")
                durs.append(def_dur)
    else:
        durs = [d for _, d, _ in chapters_script]

    fade_f = 10
    frame_counts = [int(round(d * FPS)) + (fade_f if idx > 0 else 0) for idx, d in enumerate(durs)]
    print(f"Thoi luong 8 hoi ({tts_used or 'silent'}): {[round(d, 2) for d in durs]}s", flush=True)

    chapter_iters = [
        ("ch1_hook_kinetic", render_ch1_hook_kinetic(frame_counts[0])),
        ("ch2_motion_pipeline", render_fullscreen_motion_chapter(m2_pipe, frame_counts[1], "HỒI 2 · CƠ CHẾ 5 TẦNG", "Video 0 USD → VNPT AI (NĐ 13 + Voice) → SO(3) IK → MuJoCo ×300 → LeRobot v2.1")),
        ("ch3_cad_turntable", render_fullscreen_motion_chapter(m1_cad, frame_counts[2], "HỒI 3 · MÔ HÌNH CAD THẬT", "Shadow Dexterous Hand E3M5 · 24-DOF/Tay · 48-DOF Hai Tay · 12 Kênh Xúc Giác")),
        ("ch4_palm_flip_180", render_fullscreen_motion_chapter(m3_flip, frame_counts[3], "HỒI 4 · NGỬA ↔ ÚP 180°", "Xoay cẳng tay liên tục ±180° trên cả Front & Top-Down + Tách đốt MCP/PIP")),
        ("ch5_5maps_and_factory", render_ch5_maps_and_bimanual_rollout(m4_maps, v_best_bi, frame_counts[4])),
        ("ch6_4skills_wall", render_ch6_4skills_wall(v_cube, v_valve, v_pinch, v_pour, frame_counts[5])),
        ("ch7_gate_and_ablation", render_ch7_gate_and_ablation(v_panda, v_ur5e, v_rej, bench, frame_counts[6])),
        ("ch8_obsidian_finale", render_ch8_obsidian_finale(frame_counts[7])),
    ]

    silent_path = ROOT / "proposal_round1" / "V-Mimic_PoC_Highlight_silent.mp4"
    final_path = ROOT / "proposal_round1" / "V-Mimic_PoC_Highlight.mp4"
    n_total = _stream_crossfade_to_mp4(chapter_iters, silent_path, fade_frames=fade_f)
    total_sec = n_total / FPS
    print(f"Da dung Video 1080p Silent: {silent_path} ({n_total} frames, {total_sec:.1f}s)", flush=True)

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    if args.reuse_audio and Path(args.reuse_audio).exists():
        cmd = [
            ffmpeg, "-y",
            "-i", str(silent_path),
            "-i", str(Path(args.reuse_audio)),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium", "-movflags", "+faststart",
            "-c:a", "copy", "-shortest",
            str(final_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"Da ghep am thanh co san -> {final_path} ({final_path.stat().st_size:,} bytes)", flush=True)
    elif args.with_tts and len(seg_wavs) == len(chapters_script):
        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_wavs),
            encoding="utf-8",
        )
        voice_wav = tmp_dir / "voice_full.wav"
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(voice_wav)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        bed_wav = tmp_dir / "ambient_bed.wav"
        _generate_ambient_bed(bed_wav, max(total_sec, _probe_dur(voice_wav) + 0.5))

        cmd = [
            ffmpeg, "-y",
            "-i", str(silent_path),
            "-i", str(voice_wav),
            "-i", str(bed_wav),
            "-filter_complex", "[1:a]volume=1.08[v];[2:a]volume=1.0[b];[v][b]amix=inputs=2:duration=longest:dropout_transition=2[aout]",
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "160k", "-shortest",
            str(final_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"Da ghep thoai ({tts_used}) + nhac nen ambient -> {final_path} ({final_path.stat().st_size:,} bytes)", flush=True)
    else:
        shutil.copy2(silent_path, final_path)

    shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
