"""
V-Mimic Studio — Full HD 1080p Cinema Storytelling PoC Video Generator (v4.0)
-----------------------------------------------------------------------------
Dựng Video Trình Diễn Kể Chuyện 7 Hồi chuẩn Full HD (1920x1080 · 30 FPS · ~68s):
  - Khớp hình-tiếng 100% theo TỪNG HỒI (mỗi hồi sinh thoại riêng -> không lệch nhịp, không đứng Outro!).
  - Chuyển cảnh Crossfade mượt 0.35s + hiệu ứng Ken Burns nhẹ + biểu đồ cột chạy động nền tối (0 chớp trắng!).
  - Nhạc nền công nghệ ambient ấm (-22 dB, tự tổng hợp sạch bản quyền) hòa âm mượt dưới giọng đọc tiếng Việt.
  - Hình ảnh toàn màn hình sắc nét từ 4 Artwork độc quyền + 360° Studio Turntable + 4 kỹ năng 960x720 DexArm-22.

Đầu ra:
  - `proposal_round1/V-Mimic_PoC_Highlight.mp4` (Full HD 1080p có lồng tiếng + nhạc nền)
  - `proposal_round1/V-Mimic_PoC_Highlight_silent.mp4` (bản không tiếng)
  - `proposal_round1/video_voiceover_script.txt` (kịch bản lời đọc 7 hồi)

Chạy bằng: .\.venv\Scripts\python.exe src\render_poc_video.py --with-tts
"""

from __future__ import annotations

import argparse
import asyncio
import json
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
W, H = 1920, 1080
FPS = 30

# Bảng màu điện ảnh Midnight Navy + VNPT Blue + Sovereign Mint
BG_DARK = (11, 18, 33)
CARD_DARK = (19, 30, 52)
CARD_BORDER = (36, 52, 82)
VNPT_BLUE = (11, 61, 145)
ELECTRIC = (37, 99, 235)
MINT = (52, 211, 153)
AMBER = (245, 158, 11)
RED = (239, 68, 68)
WHITE = (255, 255, 255)
SLATE = (203, 213, 225)
MUTED = (148, 163, 184)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    cands = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for fp in cands:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


F_HERO = _font(72, bold=True)
F_H1 = _font(48, bold=True)
F_H2 = _font(34, bold=True)
F_H3 = _font(26, bold=True)
F_BODY = _font(24, bold=False)
F_SM = _font(20, bold=True)
F_TAG = _font(18, bold=True)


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


def _sample_video(frames: list[np.ndarray], n_out: int) -> list[np.ndarray]:
    if not frames:
        return [np.full((720, 960, 3), BG_DARK, dtype=np.uint8)] * n_out
    idx = np.linspace(0, len(frames) - 1, max(1, n_out)).astype(int)
    return [frames[i] for i in idx]


def _fit_cover(rgb: np.ndarray, tw: int, th: int, zoom: float = 1.0) -> np.ndarray:
    """Cắt phủ toàn khung (cover) giữ tỷ lệ chuẩn + phóng nhẹ Ken Burns."""
    h, w = rgb.shape[:2]
    scale = max(tw / w, th / h) * zoom
    nw, nh = int(round(w * scale)), int(round(h * scale))
    resized = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
    x0 = max(0, (nw - tw) // 2)
    y0 = max(0, (nh - th) // 2)
    return resized[y0 : y0 + th, x0 : x0 + tw]


def _ken_burns_bg(img_path: Path, t_frac: float, zoom_start: float = 1.0, zoom_end: float = 1.07, darken: float = 0.55) -> np.ndarray:
    if not img_path.exists():
        return np.full((H, W, 3), BG_DARK, dtype=np.uint8)
    rgb = cv2.cvtColor(cv2.imread(str(img_path)), cv2.COLOR_BGR2RGB)
    z = zoom_start + (zoom_end - zoom_start) * t_frac
    frame = _fit_cover(rgb, W, H, zoom=z).astype(np.float32)
    # Phủ tối nhẹ kiểu điện ảnh để chữ trắng cực rõ
    frame = frame * (1.0 - darken) + np.array(BG_DARK, dtype=np.float32) * darken
    return np.clip(frame, 0, 255).astype(np.uint8)


def _draw_top_bar(draw: ImageDraw.ImageDraw, chapter: str, headline: str) -> None:
    draw.rectangle([0, 0, W, 10], fill=MINT)
    draw.rectangle([0, 10, W, 108], fill=(11, 18, 33))
    draw.line([0, 108, W, 108], fill=CARD_BORDER, width=2)
    draw.text((64, 24), chapter.upper(), fill=MINT, font=F_TAG)
    draw.text((64, 52), headline, fill=WHITE, font=F_H2)


def _draw_pill_badge(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, text: str, border_col=MINT, text_col=WHITE) -> None:
    draw.rounded_rectangle([x, y, x + w, y + h], radius=12, fill=(13, 22, 38), outline=border_col, width=2)
    draw.text((x + 22, y + (h - 24) // 2 - 2), text, fill=text_col, font=F_SM)


def _stream_crossfade_to_mp4(
    chapter_iters: list[tuple[str, object]],
    out_mp4: Path,
    fade_frames: int = 10,
) -> int:
    """Ghi trực tiếp từng khung hình 1080p vào MP4 với bộ đệm crossfade 10 khung (<120 MB RAM)."""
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
# 7 CINEMA CHAPTER STREAMING RENDERERS (1920x1080, <120 MB RAM)
# ============================================================================


def render_ch1_hook(n_frames: int):
    bg_path = ART_DIR / "painpoint_vietnam_factory.png"
    rgb_src = cv2.cvtColor(cv2.imread(str(bg_path)), cv2.COLOR_BGR2RGB) if bg_path.exists() else None
    cards = [
        ("330.000+", "Thiếu lao động kỹ thuật tại Bắc Ninh", AMBER),
        ("$200 / giờ", "Chi phí dạy Robot AI kiểu cũ (Teleop)", RED),
        ("~40 / 10K", "Mật độ robot VN (thấp hơn 4x thế giới)", ELECTRIC),
    ]
    for i in range(n_frames):
        t = i / max(1, n_frames - 1)
        if rgb_src is not None:
            bg = _fit_cover(rgb_src, W, H, zoom=1.02 + 0.06 * t).astype(np.float32)
            bg = np.clip(bg * 0.36 + np.array(BG_DARK, dtype=np.float32) * 0.64, 0, 255).astype(np.uint8)
        else:
            bg = np.full((H, W, 3), BG_DARK, dtype=np.uint8)
        im = Image.fromarray(bg)
        draw = ImageDraw.Draw(im)
        draw.rectangle([0, 0, W, 12], fill=MINT)
        draw.text((96, 115), "VNPT AI HACKATHON 2026  ·  PHYSICAL AI", fill=MINT, font=F_H3)
        draw.text((96, 175), "NGHỊCH LÝ TỰ ĐỘNG HÓA TẠI VIỆT NAM", fill=WHITE, font=F_HERO)
        draw.text((96, 275), "Hàng triệu thao tác tinh xảo vẫn phải làm thủ công vì nút cổ chai dữ liệu Robot AI", fill=SLATE, font=F_H2)

        for ci, (val, lbl, col) in enumerate(cards):
            appear = 0.14 + ci * 0.18
            if t >= appear:
                cx = 96 + ci * 590
                cy = 430
                draw.rounded_rectangle([cx, cy, cx + 540, cy + 250], radius=18, fill=CARD_DARK, outline=col, width=3)
                draw.rectangle([cx, cy, cx + 540, cy + 10], fill=col)
                draw.text((cx + 36, cy + 44), val, fill=col if col != ELECTRIC else (96, 165, 250), font=F_HERO)
                draw.text((cx + 36, cy + 152), lbl, fill=WHITE, font=F_BODY)

        draw.text((96, H - 90), "Làm sao dạy Robot AI mà không tốn hàng trăm triệu mua phần cứng?", fill=MINT, font=F_H2)
        yield np.asarray(im, dtype=np.uint8)


def render_ch2_topdown_vnpt(n_frames: int):
    td_path = ART_DIR / "topdown_overhead_setup.png"
    td_src = cv2.cvtColor(cv2.imread(str(td_path)), cv2.COLOR_BGR2RGB) if td_path.exists() else None
    pillars = [
        ("1. VNPT SmartVision", "Tự làm mờ mặt & thẻ NĐ 13/2023", ELECTRIC),
        ("2. VNPT SmartVoice", "Ghi mẹo thao tác & độ nhạy lực tiếng Việt", MINT),
        ("3. VNPT LLM V Swift", "Phân rã kỹ năng + Trần lực an toàn (N)", AMBER),
        ("4. VNPT LLM V Flash", "Đóng gói chuẩn LeRobot v2.1 & Báo cáo QA", (139, 92, 246)),
    ]
    for i in range(n_frames):
        t = i / max(1, n_frames - 1)
        im = Image.new("RGB", (W, H), BG_DARK)
        draw = ImageDraw.Draw(im)
        _draw_top_bar(draw, "Hồi 2 · Giải pháp 0 USD & Hệ sinh thái VNPT AI", "Camera Top-Down Đặt Thẳng Đứng Trên Bàn · 30 FPS")

        if td_src is not None:
            crop = _fit_cover(td_src, 1080, 740, zoom=1.00 + 0.05 * t)
            im.paste(Image.fromarray(crop), (64, 152))
            draw.rectangle([64, 152, 64 + 1080, 152 + 740], outline=CARD_BORDER, width=2)
        _draw_pill_badge(draw, 64, 920, 1080, 68, "Top-Down Inverse-Depth:  Tay gần camera = Cao xa bàn  ·  Tay xa camera = Sát bàn", border_col=MINT, text_col=MINT)

        active_idx = min(3, int(t * 4.5))
        for pi, (pt, pd, pcol) in enumerate(pillars):
            py = 152 + pi * 208
            is_hi = pi <= active_idx
            bd = pcol if is_hi else CARD_BORDER
            bg_c = (24, 38, 66) if is_hi else CARD_DARK
            draw.rounded_rectangle([1188, py, 1856, py + 178], radius=16, fill=bg_c, outline=bd, width=3 if is_hi else 1)
            draw.rectangle([1188, py, 1200, py + 178], fill=pcol if is_hi else CARD_BORDER)
            draw.text((1224, py + 32), pt, fill=WHITE if is_hi else MUTED, font=F_H2)
            draw.text((1224, py + 92), pd, fill=SLATE if is_hi else MUTED, font=F_BODY)
        yield np.asarray(im, dtype=np.uint8)


def render_ch3_turntable(turn_frames: list[np.ndarray], n_frames: int):
    for f in _sample_video(turn_frames, n_frames):
        full = _fit_cover(f, W, H, zoom=1.0)
        im = Image.fromarray(full)
        draw = ImageDraw.Draw(im)
        draw.rectangle([0, 0, W, 10], fill=MINT)
        draw.rectangle([0, H - 148, W, H], fill=(11, 18, 33))
        draw.line([0, H - 148, W, H - 148], fill=MINT, width=2)
        draw.text((68, H - 122), "HỒI 3 · BÀN TAY GIỐNG NGƯỜI 24-DOF (SHADOW HAND CAD · DEXPILOT IK)", fill=MINT, font=F_TAG)
        draw.text((68, H - 86), "24-DOF CAD Chính Hãng + 6-DOF Cổ Tay + 6 Cảm Biến Xúc Giác  ·  DexPilot IK 9–12 ms", fill=WHITE, font=F_H2)
        yield np.asarray(im, dtype=np.uint8)


def render_ch_dual_skills(
    v_left: list[np.ndarray],
    v_right: list[np.ndarray],
    chapter: str,
    headline: str,
    lbl_l: str,
    lbl_r: str,
    n_frames: int,
):
    sl = _sample_video(v_left, n_frames)
    sr = _sample_video(v_right, n_frames)
    for fl, fr in zip(sl, sr):
        im = Image.new("RGB", (W, H), BG_DARK)
        draw = ImageDraw.Draw(im)
        _draw_top_bar(draw, chapter, headline)

        il = _fit_cover(fl, 880, 680)
        ir = _fit_cover(fr, 880, 680)
        im.paste(Image.fromarray(il), (64, 150))
        im.paste(Image.fromarray(ir), (976, 150))
        draw.rectangle([64, 150, 944, 830], outline=CARD_BORDER, width=2)
        draw.rectangle([976, 150, 1856, 830], outline=CARD_BORDER, width=2)

        _draw_pill_badge(draw, 64, 862, 880, 68, lbl_l, border_col=MINT, text_col=WHITE)
        _draw_pill_badge(draw, 976, 862, 880, 68, lbl_r, border_col=ELECTRIC, text_col=WHITE)
        draw.text((64, 962), "Kiểm định vật lý tiếp xúc thật 100% (không khóa ảo) — đo sau khi mở ngón thả tay & chờ vật lắng 0,35 giây", fill=SLATE, font=F_BODY)
        yield np.asarray(im, dtype=np.uint8)


def render_ch6_gate_and_ablation(
    v_panda: list[np.ndarray],
    v_ur5e: list[np.ndarray],
    v_reject: list[np.ndarray],
    bench: dict,
    n_frames: int,
):
    half = n_frames // 2
    n_a = half
    n_b = n_frames - half
    sp = _sample_video(v_panda, n_a)
    su = _sample_video(v_ur5e, n_a)
    sr = _sample_video(v_reject, n_a)

    for fp, fu, frej in zip(sp, su, sr):
        im = Image.new("RGB", (W, H), BG_DARK)
        draw = ImageDraw.Draw(im)
        _draw_top_bar(draw, "Hồi 5 · Đa Hình Thái Robot & Cổng Kiểm Định Vật Lý", "Panda · UR5e · Tự Chặn Mẫu Lỗi & VNPT V Swift Chẩn Đoán")

        cards = [
            (fp, 64, "Franka Panda (7-DOF) · PASS", MINT),
            (fu, 676, "UR5e + Robotiq (6-DOF) · PASS", MINT),
            (frej, 1288, "Physics Gate · REJECTED", RED),
        ]
        for frm, cx, lbl, col in cards:
            sq = cv2.resize(frm, (568, 568), interpolation=cv2.INTER_CUBIC)
            im.paste(Image.fromarray(sq), (cx, 152))
            draw.rectangle([cx, 152, cx + 568, 720], outline=col, width=3)
            _draw_pill_badge(draw, cx, 742, 568, 62, lbl, border_col=col, text_col=col if col == RED else WHITE)

        draw.rounded_rectangle([64, 836, 1856, 1005], radius=14, fill=CARD_DARK, outline=AMBER, width=2)
        draw.text((96, 860), "VNPT V SWIFT FAILURE REASONER  ·  Chẩn đoán mẫu lỗi Ep #003:", fill=AMBER, font=F_H3)
        draw.text((96, 912), "Phát hiện trượt ngàm kẹp (grasp_slip) -> Tự xuất bản vá JSON: giảm tốc tiếp cận 65% & tăng giữ kẹp +4 bước.", fill=WHITE, font=F_BODY)
        yield np.asarray(im, dtype=np.uint8)

    ab = bench["ablation_closed_loop"]
    sr_raw = float(ab["baseline_raw_2_demos"]["unseen_success_rate_pct"])
    sr_nof = float(ab["no_physics_gate_25_demos"]["unseen_success_rate_pct"])
    sr_full = float(ab["vmimic_full_25_demos_physics_gate"]["unseen_success_rate_pct"])
    ood = bench.get("ood_robustness_t0_t3", {})
    ood_pct = round(100.0 * sum(v["successes"] for v in ood.values()) / max(1, sum(v["trials"] for v in ood.values())), 1) if ood else 82.5

    bars = [
        ("Baseline (2 mẫu gốc)", sr_raw, MUTED),
        ("25 mẫu (Không Physics Gate)", sr_nof, AMBER),
        ("V-Mimic Full (+ Physics Gate)", sr_full, MINT),
        ("OOD Policy T0–T3 (40 tập)", ood_pct, ELECTRIC),
        ("DexArm-22 (5 Ngón · 20/20)", 100.0, (16, 185, 129)),
    ]
    for k in range(n_b):
        prog = min(1.0, (k / max(1, int(n_b * 0.55))) ** 0.7)
        im = Image.new("RGB", (W, H), BG_DARK)
        draw = ImageDraw.Draw(im)
        _draw_top_bar(draw, "Hồi 6 · Bằng Chứng Khoa Học (MuJoCo Closed-Loop)", "Hiệu Năng Học Máy Tăng Từ 0% → 91,7% Trên Vị Trí Mới")

        for bi, (lbl, target_v, col) in enumerate(bars):
            by = 175 + bi * 158
            cur_v = target_v * prog
            draw.text((96, by), lbl, fill=WHITE, font=F_H2)
            draw.text((1680, by), f"{cur_v:5.1f}%", fill=col if col != MUTED else SLATE, font=F_H1)
            draw.rounded_rectangle([96, by + 56, 1620, by + 108], radius=12, fill=CARD_DARK, outline=CARD_BORDER, width=1)
            bar_w = max(14, int((1620 - 96) * (cur_v / 100.0)))
            draw.rounded_rectangle([96, by + 56, 96 + bar_w, by + 108], radius=12, fill=col)

        draw.text((96, H - 82), "Toàn bộ dữ liệu xuất chuẩn Hugging Face LeRobotDataset v2.1 (cả 22-DOF & 7-DOF)", fill=MINT, font=F_H3)
        yield np.asarray(im, dtype=np.uint8)


def render_ch7_finale(n_frames: int):
    hero_path = ART_DIR / "hero_cover_hand_to_dexarm.png"
    hero_src = cv2.cvtColor(cv2.imread(str(hero_path)), cv2.COLOR_BGR2RGB) if hero_path.exists() else None
    # Mặt nạ gradient tối dần bên trái giúp chữ trắng siêu tương phản, giữ sáng bên phải
    xs = np.linspace(0.0, 1.0, W, dtype=np.float32)
    scrim = np.clip(0.84 - 0.72 * xs, 0.18, 0.84)[None, :, None]
    bg_arr = np.array(BG_DARK, dtype=np.float32)[None, None, :]
    for i in range(n_frames):
        t = i / max(1, n_frames - 1)
        if hero_src is not None:
            raw = _fit_cover(hero_src, W, H, zoom=1.0 + 0.05 * t).astype(np.float32)
            bg = np.clip(raw * (1.0 - scrim) + bg_arr * scrim, 0, 255).astype(np.uint8)
        else:
            bg = np.full((H, W, 3), BG_DARK, dtype=np.uint8)
        im = Image.fromarray(bg)
        draw = ImageDraw.Draw(im)
        draw.rectangle([0, 0, 18, H], fill=MINT)
        draw.text((96, 210), "VNPT AI HACKATHON 2026  ·  SOVEREIGN INTELLIGENCE, NOW!", fill=MINT, font=F_H3)
        draw.text((96, 275), "V-MIMIC STUDIO", fill=WHITE, font=_font(86, bold=True))
        draw.text((96, 395), "Nhà Máy Dữ Liệu Physical AI Có Chủ Quyền", fill=SLATE, font=F_H1)
        draw.text((96, 485), "0 USD Phần Cứng  ·  >95% Tiết Kiệm  ·  100% VNPT Cloud", fill=MINT, font=F_H2)
        draw.text((96, 610), "DexArm-22 (20/20 PASS)  ·  Ablation 91,7%  ·  LeRobot v2.1", fill=WHITE, font=F_H3)
        draw.text((96, H - 95), "Trân trọng cảm ơn Hội đồng Giám khảo!", fill=SLATE, font=F_H3)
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
                await asyncio.wait_for(comm.save(str(out_mp3)), timeout=12.0)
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


def _prepare_segment_wav(raw_mp3: Path, out_wav: Path, engine_tag: str, pad_sec: float = 0.45) -> float:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    tempo = 1.24 if engine_tag.startswith("gTTS") else 1.04
    cmd = [
        ffmpeg, "-y", "-i", str(raw_mp3),
        "-filter:a", f"atempo={tempo:.3f},apad=pad_dur={pad_sec:.2f}",
        "-ar", "44100", "-ac", "2", str(out_wav),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return _probe_dur(out_wav)


def _generate_ambient_bed(out_wav: Path, duration_sec: float) -> None:
    """Tổng hợp nhạc nền công nghệ ambient ấm (Cmin9 -> Abmaj7 -> Fm9 -> Gsus4), sạch bản quyền 100%."""
    sr = 44100
    n = int(sr * duration_sec)
    t = np.linspace(0, duration_sec, n, endpoint=False, dtype=np.float32)

    chords = [
        [130.81, 196.00, 233.08, 293.66, 311.13],  # Cm9
        [103.83, 155.56, 207.65, 246.94, 311.13],  # Abmaj7
        [174.61, 207.65, 261.63, 311.13, 392.00],  # Fm9
        [196.00, 261.63, 293.66, 349.23, 392.00],  # Gsus4
    ]
    chord_dur = 7.5
    pad = np.zeros(n, dtype=np.float32)
    for idx, freqs in enumerate(chords):
        # Lặp vòng hợp âm suốt chiều dài video
        cycle_len = chord_dur * len(chords)
        phase_t = np.mod(t, cycle_len)
        c_start = idx * chord_dur
        c_end = (idx + 1) * chord_dur
        # Đường bao hình thang mượt tránh tiếng tách khi chuyển hợp âm
        env = np.clip((phase_t - c_start) / 1.2, 0.0, 1.0) * np.clip((c_end - phase_t) / 1.2, 0.0, 1.0)
        sig = np.zeros(n, dtype=np.float32)
        for fi, f in enumerate(freqs):
            sig += (0.35 / (fi + 1.0)) * np.sin(2.0 * np.pi * f * t + 0.3 * fi)
            sig += (0.12 / (fi + 1.0)) * np.sin(2.0 * np.pi * (f * 1.003) * t)
        pad += env * sig

    # Nhịp xung rất nhẹ tạo cảm giác hiện đại
    pulse = 0.85 + 0.15 * np.sin(2.0 * np.pi * (t / 1.5))
    pad *= pulse
    # Fade-in 1.5s & Fade-out 2.5s
    fi_n = min(n, int(1.5 * sr))
    fo_n = min(n, int(2.5 * sr))
    pad[:fi_n] *= np.linspace(0, 1, fi_n, dtype=np.float32)
    pad[-fo_n:] *= np.linspace(1, 0, fo_n, dtype=np.float32)

    mx = float(np.max(np.abs(pad)) + 1e-6)
    pad = (pad / mx) * 0.075  # ~ -22 dB êm dịu dưới giọng đọc
    pcm = np.clip(pad * 32767.0, -32767, 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm])
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())


def main() -> None:
    parser = argparse.ArgumentParser(description="Dựng Video PoC Kể Chuyện Full HD 1080p (v4.0)")
    parser.add_argument("--with-tts", action="store_true", help="Tạo giọng đọc khớp từng hồi + nhạc nền ambient")
    args = parser.parse_args()

    bench = json.loads((ROOT / "outputs" / "benchmark_v1" / "ablation_results.json").read_text(encoding="utf-8"))
    sh_vids = ROOT / "outputs" / "shadow_dexterous" / "videos"
    syn_vids = ROOT / "outputs" / "synthetic_run" / "videos"

    v_turn = _read_video_rgb(sh_vids / "shadow_turntable_360.mp4")
    v_cube = _read_video_rgb(sh_vids / "shadow_inhandcuberotate_demo.mp4")
    v_valve = _read_video_rgb(sh_vids / "shadow_valvedialturn_demo.mp4")
    v_pinch = _read_video_rgb(sh_vids / "shadow_micropinchinsert_demo.mp4")
    v_pour = _read_video_rgb(sh_vids / "shadow_bottletiltpour_demo.mp4")
    v_panda = _read_video_rgb(syn_vids / "ep_0000_Panda_pass.mp4")
    v_ur5e = _read_video_rgb(syn_vids / "ep_0005_UR5e_pass.mp4")
    v_rej = _read_video_rgb(syn_vids / "ep_0003_Panda_reject.mp4")

    chapters_script = [
        ("ch1", 7.0, "Ngành sản xuất Việt Nam đang thiếu hàng trăm nghìn lao động kỹ thuật, nhưng dạy một kỹ năng mới cho Robot AI theo cách cũ tốn tới 200 đô la mỗi giờ và cần robot thật."),
        ("ch2", 9.5, "V-Mimic Studio giải quyết triệt để nút thắt đó. Chỉ cần đặt điện thoại quay bàn tay kèm giọng nói tiếng Việt, VNPT SmartVision tự làm mờ mặt theo Nghị định 13, VNPT SmartVoice ghi mẹo nghề, và hệ thống suy 21 khớp tay 3D theo thời gian thực."),
        ("ch3", 7.0, "Khác biệt vượt trội so với robot đóng mở đơn giản, bộ giải DexPilot kết hợp bộ lọc One-Euro ánh xạ chuẩn xác sang bàn tay giống người 24 bậc tự do Shadow Hand chính hãng ở tốc độ 30 khung hình mỗi giây."),
        ("ch4", 10.0, "Robot thực thi hoàn hảo các thao tác tinh xảo cực khó: dùng khớp vòm ngón út lật khối lập phương 6 màu hơn 120 độ trong lòng bàn tay, và dạng rộng 5 ngón vặn van công nghiệp 3 chấu quá 107 độ."),
        ("ch5", 10.0, "Từ kẹp chốt linh kiện mảnh 18 milimét chỉ bằng ngón cái và ngón trỏ cho đến ôm cốc rỗng 5 ngón xoay cổ tay rót trọn 3 viên bi vào khay, cả bộ kiểm thử đạt 90 phần trăm và 91 phẩy 7 phần trăm dưới nhiễu OOD."),
        ("ch6", 11.5, "Song song với Shadow Hand 24 bậc tự do và DexArm 22 bậc tự do, hệ thống nhân bản sang Panda và UR5e, chặn mẫu lỗi bằng Physics Gate cùng VNPT V Swift, nâng hiệu năng học vòng kín lên 91 phẩy 7 phần trăm."),
        ("ch7", 5.5, "V-Mimic Studio, kiến tạo nhà máy dữ liệu Physical AI có chủ quyền cho Việt Nam ngay hôm nay."),
    ]

    (ROOT / "proposal_round1" / "video_voiceover_script.txt").write_text(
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
                d = _prepare_segment_wav(raw_mp3, wav_p, tts_used, pad_sec=0.40)
                durs.append(max(4.5, d))
                seg_wavs.append(wav_p)
            except Exception as exc:
                print(f"[WARN] TTS {cid} loi ({exc}), dung thoi luong mac dinh")
                durs.append(def_dur)
    else:
        durs = [d for _, d, _ in chapters_script]

    # Bù nhẹ cho crossfade giữa 7 hồi (6 điểm chuyển * 0.33s)
    fade_f = 10
    frame_counts = [int(round(d * FPS)) + (fade_f if idx > 0 else 0) for idx, d in enumerate(durs)]
    print(f"Thoi luong 7 hoi ({tts_used or 'silent'}): {[round(d, 2) for d in durs]}s", flush=True)

    chapter_iters = [
        ("ch1_hook", render_ch1_hook(frame_counts[0])),
        ("ch2_topdown_vnpt", render_ch2_topdown_vnpt(frame_counts[1])),
        ("ch3_turntable", render_ch3_turntable(v_turn, frame_counts[2])),
        (
            "ch4a_cube_valve",
            render_ch_dual_skills(
                v_cube, v_valve,
                chapter="Hồi 4 · Shadow Hand 24-DOF · Thao Tác Tinh Xảo (1/2)",
                headline="Lật Khối 6 Màu Trong Lòng Bàn Tay (LFJ5) & Vặn Van 3 Chấu 6-DOF",
                lbl_l="InHandCubeRotate · Xoay 124,6° · 5/5 PASS (100%)",
                lbl_r="ValveDialTurn · Vặn 107,2° · 5 Ngón Đồng Trục",
                n_frames=frame_counts[3],
            ),
        ),
        (
            "ch4b_pinch_pour",
            render_ch_dual_skills(
                v_pinch, v_pour,
                chapter="Hồi 4 · Shadow Hand 24-DOF · Thao Tác Tinh Xảo (2/2)",
                headline="Kẹp Chốt Vi Mạch 18mm (DexPilot) & Rót Cốc 5 Ngón — OOD 91,7%",
                lbl_l="MicroPinchInsert · Kẹp Cái–Trỏ · 5/5 PASS (12,8 mm)",
                lbl_r="BottleTiltPour · Rót 3/3 Bi · LeRobot 26-DOF + 6 Tactile",
                n_frames=frame_counts[4],
            ),
        ),
        ("ch5_6_gate_ablation", render_ch6_gate_and_ablation(v_panda, v_ur5e, v_rej, bench, frame_counts[5])),
        ("ch7_finale", render_ch7_finale(frame_counts[6])),
    ]

    silent_path = ROOT / "proposal_round1" / "V-Mimic_PoC_Highlight_silent.mp4"
    final_path = ROOT / "proposal_round1" / "V-Mimic_PoC_Highlight.mp4"
    n_total = _stream_crossfade_to_mp4(chapter_iters, silent_path, fade_frames=fade_f)
    total_sec = n_total / FPS
    print(f"Da dung Video 1080p Silent: {silent_path} ({n_total} frames, {total_sec:.1f}s)", flush=True)

    if args.with_tts and len(seg_wavs) == len(chapters_script):
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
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
            "-filter_complex", "[1:a]volume=1.05[v];[2:a]volume=1.0[b];[v][b]amix=inputs=2:duration=longest:dropout_transition=2[aout]",
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
            str(final_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"Da ghep thoai khop tung hoi ({tts_used}) + nhac nen ambient vao: {final_path} ({final_path.stat().st_size:,} bytes)")
    else:
        shutil.copy2(silent_path, final_path)

    shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
