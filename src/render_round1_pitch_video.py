"""
V-Mimic Studio — Round 1 Full HD Pitch & Demo Video + Narrated Station Demo
---------------------------------------------------------------------------
Tạo hai video có thuyết minh tiếng Việt Neural TTS (`vi-VN-NamMinhNeural` -> fallback
`vi-VN-HoaiMyNeural` -> `gTTS`) và nhạc nền ambient êm (-22 dB):

1. `proposal_round1/V-Mimic_Round1_Pitch_Demo.mp4` (1920x1080 · 30 FPS · ~2m20s, 8 hồi)
   - Bản nén 720p cho web: `web_showcase/assets/videos/V-Mimic_Round1_Pitch_Demo.mp4`
   - Kịch bản lời đọc: `proposal_round1/round1_pitch_voiceover_script.txt`
2. `proposal_round1/V-Mimic_Station_Demo.mp4` (giữ nguyên khung hình gốc 960x720, thêm thoại + nhạc nền)
   - Đồng bộ sang: `web_showcase/assets/videos/V-Mimic_Station_Demo.mp4`

Chạy:
    .\\.venv\\Scripts\\python.exe src\\render_round1_pitch_video.py
"""

from __future__ import annotations

import argparse
import asyncio
import math
import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Iterator

import cv2
import imageio.v2 as imageio
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
PROP = ROOT / "proposal_round1"
FIG = PROP / "figures_color"
MOT = PROP / "motion_graphics"
WEB_VID = ROOT / "web_showcase" / "assets" / "videos"

W, H = 1920, 1080
FPS = 30

# Bảng màu Obsidian & Swiss Blue (đồng bộ Keynote 12 slide)
BG = (7, 10, 18)
PANEL = (13, 19, 34)
PANEL_2 = (18, 26, 46)
BORDER = (43, 55, 82)
BLUE = (37, 99, 235)
VNPT = (11, 61, 145)
MINT = (52, 211, 153)
CYAN = (56, 189, 248)
AMBER = (251, 191, 36)
RED = (248, 113, 113)
WHITE = (248, 250, 252)
SLATE = (203, 213, 225)
MUTED = (148, 163, 184)


def _font(size: int, bold: bool = False, mono: bool = False, italic: bool = False) -> ImageFont.FreeTypeFont:
    if mono:
        cands = ["C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf"]
    elif italic:
        cands = ["C:/Windows/Fonts/segoeuii.ttf", "C:/Windows/Fonts/ariali.ttf"]
    elif bold:
        cands = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
    else:
        cands = ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    for fp in cands:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


F_HERO = _font(82, bold=True)
F_H1 = _font(48, bold=True)
F_H2 = _font(30, bold=True)
F_H3 = _font(23, bold=True)
F_BODY = _font(21)
F_BODY_B = _font(21, bold=True)
F_SUB = _font(22)
F_SUB_EN = _font(17, italic=True)
F_SM = _font(18, bold=True, mono=True)
F_TAG = _font(16, bold=True, mono=True)
F_KPI = _font(54, bold=True)
F_KPI_SM = _font(38, bold=True)


# ============================================================================
# VIDEO / IMAGE HELPERS
# ============================================================================


def _read_video_range(path: Path, t_start: float = 0.0, t_end: float | None = None, max_w: int = 1280) -> list[np.ndarray]:
    if not path.exists():
        return []
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    s_idx = max(0, int(round(t_start * fps)))
    e_idx = total if t_end is None else min(total, int(round(t_end * fps)))
    cap.set(cv2.CAP_PROP_POS_FRAMES, s_idx)
    out: list[np.ndarray] = []
    # Lấy mẫu thưa nhẹ khi đoạn nguồn dài để giảm RAM
    span = max(1, e_idx - s_idx)
    step = max(1, span // 420)
    idx = s_idx
    while idx < e_idx:
        ok, bgr = cap.read()
        if not ok:
            break
        if (idx - s_idx) % step == 0:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            if w > max_w:
                nh = int(round(h * (max_w / w)))
                rgb = cv2.resize(rgb, (max_w, nh), interpolation=cv2.INTER_AREA)
            out.append(rgb)
        idx += 1
    cap.release()
    return out


def _sample_idx(frames: list[np.ndarray], i: int, n_out: int, loops: float = 1.0) -> np.ndarray:
    if not frames:
        return np.full((720, 1280, 3), BG, dtype=np.uint8)
    u = (i / max(1, n_out - 1)) * loops
    pos = min(len(frames) - 1, int(round((u if loops <= 1.0 else (u % 1.0)) * (len(frames) - 1))))
    return frames[pos]


def _fit_contain_pil(img: Image.Image, tw: int, th: int, bg_rgb=PANEL) -> Image.Image:
    canvas = Image.new("RGB", (tw, th), bg_rgb)
    iw, ih = img.size
    scale = min(tw / max(1, iw), th / max(1, ih))
    nw, nh = max(1, int(round(iw * scale))), max(1, int(round(ih * scale)))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas.paste(resized, ((tw - nw) // 2, (th - nh) // 2))
    return canvas


def _fit_cover_rgb(rgb: np.ndarray, tw: int, th: int) -> Image.Image:
    h, w = rgb.shape[:2]
    scale = max(tw / max(1, w), th / max(1, h))
    nw, nh = int(round(w * scale)), int(round(h * scale))
    resized = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
    x0 = max(0, (nw - tw) // 2)
    y0 = max(0, (nh - th) // 2)
    return Image.fromarray(resized[y0 : y0 + th, x0 : x0 + tw])


def _fit_contain_rgb(rgb: np.ndarray, tw: int, th: int, bg_rgb=PANEL) -> Image.Image:
    return _fit_contain_pil(Image.fromarray(rgb), tw, th, bg_rgb=bg_rgb)


def _bg(t: float) -> Image.Image:
    im = Image.new("RGB", (W, H), BG)
    dr = ImageDraw.Draw(im)
    for gx in range(60, W, 96):
        for gy in range(120, H - 110, 96):
            dr.point((gx, gy), fill=(26, 35, 56))
    for k in range(22):
        sx = int((k * 239 + t * (14 + (k % 4) * 6)) % W)
        sy = int((k * 131 + 100 + math.sin(t * 0.9 + k) * 14) % (H - 120))
        r = 1 + (k % 2)
        dr.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(32 + (k % 3) * 14, 48 + (k % 3) * 16, 76))
    return im


def _wrap_text(dr: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if dr.textbbox((0, 0), cand, font=font)[2] <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _chrome(
    dr: ImageDraw.ImageDraw,
    chapter_tag: str,
    headline: str,
    progress: float,
    sub_vi: str,
    sub_en: str = "",
) -> None:
    dr.rectangle([0, 0, W, 6], fill=MINT)
    dr.rectangle([0, 6, W, 106], fill=(9, 13, 24))
    dr.line([0, 106, W, 106], fill=BORDER, width=2)
    dr.text((64, 21), chapter_tag.upper(), fill=MINT, font=F_TAG)
    dr.text((64, 48), headline, fill=WHITE, font=F_H2)
    dr.rounded_rectangle([W - 318, 33, W - 64, 73], radius=18, fill=PANEL, outline=BORDER, width=1)
    dr.text((W - 294, 44), "V-MIMIC STUDIO · v10.1", fill=SLATE, font=F_TAG)

    # Thanh phụ đề gọn gàng dưới đáy
    if sub_vi:
        dr.rectangle([0, H - 102, W, H - 12], fill=(6, 9, 16))
        dr.line([0, H - 102, W, H - 102], fill=(32, 43, 66), width=1)
        lines = _wrap_text(dr, sub_vi, F_SUB, W - 140)
        y = H - 89 if len(lines) == 1 and sub_en else H - 93
        for ln in lines[:2]:
            tw = dr.textbbox((0, 0), ln, font=F_SUB)[2]
            dr.text(((W - tw) // 2, y), ln, fill=WHITE, font=F_SUB)
            y += 27
        if sub_en and len(lines) <= 1:
            tw = dr.textbbox((0, 0), sub_en, font=F_SUB_EN)[2]
            dr.text(((W - tw) // 2, H - 50), sub_en, fill=MUTED, font=F_SUB_EN)

    # Thanh tiến độ mảnh
    dr.rectangle([0, H - 12, W, H], fill=(10, 14, 24))
    dr.line([(64, H - 6), (W - 64, H - 6)], fill=(30, 41, 63), width=4)
    px = int(64 + (W - 128) * float(np.clip(progress, 0.0, 1.0)))
    dr.line([(64, H - 6), (px, H - 6)], fill=MINT, width=4)


def _card(dr: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, accent=MINT, fill=PANEL, radius: int = 14) -> None:
    dr.rounded_rectangle([x, y, x + w, y + h], radius=radius, fill=fill, outline=BORDER, width=1)
    dr.rectangle([x + 12, y, x + w - 12, y + 5], fill=accent)


def _ease_out(u: float) -> float:
    u = float(np.clip(u, 0.0, 1.0))
    return 1.0 - (1.0 - u) ** 3


# ============================================================================
# 8 CHAPTER RENDERERS
# ============================================================================


def render_ch1_hook(n: int, p0: float, p1: float, sub_vi: str, sub_en: str) -> Iterator[np.ndarray]:
    kpis = [
        (8.5, " triệu", "Thuê bao FTTH VNPT", "#1 thị phần · 63 tỉnh (SGGP 2025)", CYAN),
        (4.2, " tỷ", "Bưu gửi VN / năm (2025)", "+27% · >90% TMĐT (Bộ Công Thương)", MINT),
        (7.2, "%", "Lương tối thiểu vùng 2026", "NĐ 293/2025 · Vùng I: 5,31M/tháng", AMBER),
        (162, "/10K", "Mật độ robot toàn cầu", "IFR World Robotics · Teleop $120–340/h", BLUE),
    ]
    for i in range(n):
        u = i / max(1, n - 1)
        im = _bg(i / FPS)
        dr = ImageDraw.Draw(im)
        e = _ease_out(u * 2.2)
        y_off = int((1.0 - e) * 24)
        dr.rectangle([0, 0, W, 6], fill=MINT)
        dr.text((96, 130 + y_off), "VNPT AI HACKATHON 2026  ·  TRACK 1: THE DREAMER  ·  ĐỀ BÀI 05: PHYSICAL AI", fill=MINT, font=F_TAG)
        dr.text((96, 174 + y_off), "V-Mimic Studio", fill=WHITE, font=F_HERO)
        dr.text((96, 276 + y_off), "Dạy robot một lần, đổi việc bằng lời nói", fill=SLATE, font=F_H1)
        dr.text((96, 340 + y_off), "Teach a robot once, re-task it by talking  ·  Từ quầy thiết bị VNPT đến kho bưu kiện", fill=MUTED, font=F_H3)
        dr.line([(96, 404), (int(96 + 1728 * e), 404)], fill=BORDER, width=2)

        for idx, (target, suffix, title, note, col) in enumerate(kpis):
            appear = _ease_out((u - 0.10 - idx * 0.09) * 3.0)
            kx = 96 + idx * 438
            ky = 450 + int((1.0 - appear) * 28)
            _card(dr, kx, ky, 408, 250, accent=col)
            val = target * appear
            if isinstance(target, int):
                vstr = f"{int(round(val))}{suffix}"
            else:
                vstr = f"{val:.1f}".replace(".", ",") + suffix
                if idx == 2:
                    vstr = "+" + vstr
            dr.text((kx + 30, ky + 42), vstr, fill=col, font=F_KPI)
            dr.text((kx + 30, ky + 132), title, fill=WHITE, font=F_H3)
            dr.text((kx + 30, ky + 174), note, fill=MUTED, font=_font(18))

        dr.rounded_rectangle([96, 756, W - 96, 868], radius=12, fill=PANEL_2, outline=BORDER, width=1)
        dr.rectangle([96, 756, 104, 868], fill=MINT)
        dr.text((132, 780), "Món đồ giữ nguyên, nhưng quy tắc chia khay đổi liên tục — quay video & nói tiếng Việt thay vì gọi kỹ sư.", fill=WHITE, font=F_H3)
        dr.text((132, 822), "Dữ liệu thứ cấp 2024–2026 (VNPT, Bộ Công Thương, NĐ 293/2025, IFR). Nguyên mẫu chạy trong mô phỏng MuJoCo.", fill=MUTED, font=_font(18))

        _chrome(dr, "Hồi 01 · Bối cảnh Việt Nam", "Vì sao Việt Nam cần Physical AI không lập trình lại?", p0 + u * (p1 - p0), sub_vi, sub_en)
        yield np.asarray(im, dtype=np.uint8)


def render_ch2_arch(n: int, p0: float, p1: float, sub_vi: str, sub_en: str) -> Iterator[np.ndarray]:
    arch_raw = Image.open(FIG / "station_architecture.png").convert("RGB")
    arch_box = _fit_contain_pil(arch_raw, 1740, 470, bg_rgb=(255, 255, 255))
    pillars = [
        ("VNPT SmartVoice", "Nghe tiếng Việt thành lệnh", "Mock test · tạm dùng Web Speech", CYAN),
        ("VNPT V Swift (120B)", "Hiểu quy tắc & bắt mâu thuẫn", "Luật nội bộ chạy · adapter mock", BLUE),
        ("VNPT V Flash (35B)", "Metadata LeRobot v2.1 & QA", "Adapter v9.0 sẵn · chờ khóa live", MINT),
        ("VNPT SmartVision", "Che mờ mặt tại biên (Luật 91/2025)", "Bộ làm mờ nội bộ đang chạy", AMBER),
    ]
    for i in range(n):
        u = i / max(1, n - 1)
        im = _bg(i / FPS)
        dr = ImageDraw.Draw(im)
        # Hộp sơ đồ kiến trúc trắng sạch để dễ đọc
        dr.rounded_rectangle([84, 134, W - 84, 622], radius=16, fill=(255, 255, 255), outline=BORDER, width=2)
        im.paste(arch_box, (90, 142))

        for idx, (name, role, st, col) in enumerate(pillars):
            px = 84 + idx * 442
            py = 656
            active = idx == min(3, int(u * 4.4))
            _card(dr, px, py, 422, 182, accent=col, fill=PANEL_2 if active else PANEL)
            if active:
                dr.rounded_rectangle([px, py, px + 422, py + 182], radius=14, outline=col, width=2)
            dr.text((px + 24, py + 24), name, fill=col, font=F_H3)
            dr.text((px + 24, py + 68), role, fill=WHITE, font=F_BODY)
            dr.text((px + 24, py + 114), st, fill=MUTED, font=_font(17, italic=True))

        dr.rounded_rectangle([84, 862, W - 84, 938], radius=10, fill=(11, 29, 54), outline=BLUE, width=1)
        dr.text((116, 886), "Tuân thủ Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 & NĐ 356/2025 (hiệu lực 01/01/2026)  ·  LLM chỉ xuất JSON, không chạm động cơ.", fill=WHITE, font=F_BODY_B)

        _chrome(dr, "Hồi 02 · Kiến trúc chủ quyền", "4 trụ VNPT AI + Một cổng an toàn SafeExecutionBoundary", p0 + u * (p1 - p0), sub_vi, sub_en)
        yield np.asarray(im, dtype=np.uint8)


def render_ch3_station(station_frames: list[np.ndarray], n: int, p0: float, p1: float, sub_vi: str, sub_en: str) -> Iterator[np.ndarray]:
    side_kpis = [
        ("112 / 115", "Tay 7 bậc · biết vị trí", "CI 95%: 92,6–99,1% · 89/115 sạch", MINT),
        ("109 / 113", "Tay 6 bậc · biết vị trí", "CI 95%: 91,3–98,6% · 82/113 sạch", CYAN),
        ("109 / 115", "Tay 7 bậc · camera RGB-D", "Sai số TB 1,42 mm · 85/115 sạch", BLUE),
        ("400 / 400", "E-Stop & 24/24 hỏi lại", "0 lệnh lọt sau phanh khẩn", AMBER),
    ]
    for i in range(n):
        u = i / max(1, n - 1)
        im = _bg(i / FPS)
        dr = ImageDraw.Draw(im)
        # Video mô phỏng trạm bên trái (lớn, trung thực)
        dr.rounded_rectangle([64, 134, 1364, 944], radius=16, fill=(10, 14, 24), outline=BORDER, width=2)
        frm = _sample_idx(station_frames, i, n, loops=1.0)
        im.paste(_fit_contain_rgb(frm, 1280, 780, bg_rgb=(10, 14, 24)), (74, 148))
        dr.rounded_rectangle([88, 160, 476, 198], radius=8, fill=(8, 12, 22), outline=MINT, width=1)
        dr.text((104, 169), "LIVE SIM · V-MIMIC_STATION_DEMO.MP4", fill=MINT, font=_font(15, bold=True, mono=True))

        # Cột KPI bên phải
        for idx, (val, t1, t2, col) in enumerate(side_kpis):
            kx, ky = 1396, 134 + idx * 208
            _card(dr, kx, ky, 460, 186, accent=col)
            dr.text((kx + 28, ky + 24), val, fill=col, font=F_KPI_SM)
            dr.text((kx + 28, ky + 88), t1, fill=WHITE, font=F_H3)
            dr.text((kx + 28, ky + 130), t2, fill=MUTED, font=_font(18))

        _chrome(dr, "Hồi 03 · Nguyên mẫu lõi v10.1", "Dạy khay đỏ — tự làm khay xanh & hỏi lại khi mâu thuẫn", p0 + u * (p1 - p0), sub_vi, sub_en)
        yield np.asarray(im, dtype=np.uint8)


def render_ch4_perception_kit(
    perc_frames: list[np.ndarray], kit_frames: list[np.ndarray], n: int, p0: float, p1: float, sub_vi: str, sub_en: str
) -> Iterator[np.ndarray]:
    for i in range(n):
        u = i / max(1, n - 1)
        im = _bg(i / FPS)
        dr = ImageDraw.Draw(im)

        # Khung trái: Camera RGB-D & né vật cản giữa chừng
        dr.rounded_rectangle([64, 136, 946, 720], radius=16, fill=(10, 14, 24), outline=CYAN, width=2)
        im.paste(_fit_contain_rgb(_sample_idx(perc_frames, i, n, 1.0), 860, 504, bg_rgb=(10, 14, 24)), (75, 150))
        dr.text((84, 668), "RGB-D Overhead + Né vật cản giữa chừng (44/50 GT · 42/50 cam)", fill=CYAN, font=F_BODY_B)

        # Khung phải: Bản thử xếp gói 3 món "Gói Gia đình"
        dr.rounded_rectangle([974, 136, 1856, 720], radius=16, fill=(10, 14, 24), outline=MINT, width=2)
        im.paste(_fit_contain_rgb(_sample_idx(kit_frames, i, n, 1.0), 860, 504, bg_rgb=(10, 14, 24)), (985, 150))
        dr.text((994, 668), "Bản thử gói 3 món (CLI): 24/25 đóng đủ · 18/24 trả đủ bằng camera", fill=MINT, font=F_BODY_B)

        # Hàng thẻ tóm tắt bên dưới
        bottom = [
            ("92 / 120", "Nói + chỉ tay (tay 3D giả lập)", "70/80 món · 22/40 khay · 0 nhầm món", MINT),
            ("24 / 25", "Đóng gói Gia đình 3 món", "Khách hủy → trả đủ 24/24 GT · 18/24 cam", CYAN),
            ("Vòng 2 MVP", "Đo 5 người × 2 gói thật", "Webcam A3 · <3 s hỏi xác nhận · 0 chạy trước", AMBER),
        ]
        for idx, (v, l1, l2, col) in enumerate(bottom):
            bx = 64 + idx * 604
            _card(dr, bx, 750, 584, 186, accent=col)
            dr.text((bx + 28, 774), v, fill=col, font=F_KPI_SM)
            dr.text((bx + 28, 836), l1, fill=WHITE, font=F_H3)
            dr.text((bx + 28, 880), l2, fill=MUTED, font=_font(18))

        _chrome(dr, "Hồi 04 · Thị giác & MVP Vòng 2", "Quấy giữa chừng vẫn tự hồi phục — Nói & chỉ tay tạo gói 3 món", p0 + u * (p1 - p0), sub_vi, sub_en)
        yield np.asarray(im, dtype=np.uint8)


def render_ch5_parcel(parcel_frames: list[np.ndarray], n: int, p0: float, p1: float, sub_vi: str, sub_en: str) -> Iterator[np.ndarray]:
    kpis = [
        ("420 / 420", "Held-out 14 nhóm × 30 seed", "0 nguy hiểm · CI 88,6–100%", MINT),
        ("0,0 N", "Va chạm khay & vật cản", "Ly dễ vỡ K1: ≤ 14,4 N (<18 N)", CYAN),
        ("38 / 38", "Chặn LLM khai gian & E-Stop", "0 rơi kiện sau phanh khẩn", AMBER),
        ("5 / 5*", "Smoke test Gemini live", "gemini-3.5-flash-lite · 1,1–3,9 s", BLUE),
    ]
    for i in range(n):
        u = i / max(1, n - 1)
        im = _bg(i / FPS)
        dr = ImageDraw.Draw(im)

        dr.rounded_rectangle([64, 134, 1320, 868], radius=16, fill=(10, 14, 24), outline=MINT, width=2)
        im.paste(_fit_cover_rgb(_sample_idx(parcel_frames, i, n, 1.0), 1236, 696), (74, 144))
        lbl_txt = "MUJOCO PANDA · “Đưa K3 qua khay B trước, rồi chuyển sang khay A”"
        lbl_font = _font(15, bold=True, mono=True)
        lbl_w = dr.textbbox((0, 0), lbl_txt, font=lbl_font)[2] + 34
        dr.rounded_rectangle([88, 158, 88 + lbl_w, 200], radius=8, fill=(8, 12, 22), outline=MINT, width=1)
        dr.text((104, 168), lbl_txt, fill=MINT, font=lbl_font)

        for idx, (val, t1, t2, col) in enumerate(kpis):
            kx, ky = 1352, 134 + idx * 188
            _card(dr, kx, ky, 504, 170, accent=col)
            dr.text((kx + 26, ky + 18), val, fill=col, font=F_KPI_SM)
            dr.text((kx + 26, ky + 80), t1, fill=WHITE, font=_font(21, bold=True))
            dr.text((kx + 26, ky + 118), t2, fill=MUTED, font=_font(17))

        dr.rounded_rectangle([64, 888, 1856, 946], radius=10, fill=PANEL_2, outline=BORDER, width=1)
        dr.text((92, 904), "*Lưu ý trung thực: 420/420 đo lớp vật lý bằng bộ luật/kịch bản offline trên tọa độ MuJoCo (chưa qua camera); Gemini live mới thử 2 câu lệnh.", fill=SLATE, font=_font(18))

        _chrome(dr, "Hồi 05 · Mở rộng đa trạm (Parcel Sorting)", "Cùng cổng an toàn — mở rộng sang kho bưu kiện Franka Panda", p0 + u * (p1 - p0), sub_vi, sub_en)
        yield np.asarray(im, dtype=np.uint8)


def render_ch6_foundation(cad_frames: list[np.ndarray], flip_frames: list[np.ndarray], n: int, p0: float, p1: float, sub_vi: str, sub_en: str) -> Iterator[np.ndarray]:
    for i in range(n):
        u = i / max(1, n - 1)
        im = _bg(i / FPS)
        dr = ImageDraw.Draw(im)

        dr.rounded_rectangle([64, 138, 946, 706], radius=16, fill=(10, 14, 24), outline=CYAN, width=2)
        im.paste(_fit_cover_rgb(_sample_idx(cad_frames, i, n, 1.4), 860, 496), (75, 148))
        dr.text((88, 660), "Shadow Dexterous Hand E3M5 · 24-DOF/tay · 48-DOF hai tay", fill=CYAN, font=F_BODY_B)

        dr.rounded_rectangle([974, 138, 1856, 706], radius=16, fill=(10, 14, 24), outline=MINT, width=2)
        im.paste(_fit_cover_rgb(_sample_idx(flip_frames, i, n, 1.4), 860, 496), (985, 148))
        dr.text((998, 660), "Theo dõi xoay cổ tay ±180° (ngửa ↔ úp) & xuất LeRobotDataset v2.1", fill=MINT, font=F_BODY_B)

        _card(dr, 64, 738, 1792, 198, accent=BLUE)
        dr.text((98, 766), "Nền nghiên cứu v9.0 — tách biệt trung thực với trạm thiết bị VNPT v10.1", fill=WHITE, font=F_H2)
        dr.text((98, 822), "• Studio đã có đường ghi video tay người → giải động học 48-DOF → lọc vật lý → Kho kinh nghiệm → xuất chuẩn LeRobotDataset v2.1.", fill=SLATE, font=F_BODY)
        dr.text((98, 864), "• Dữ liệu trạm v10.1 (tay 6/7-DOF), Parcel Sorting (Franka Panda) và nền 5 ngón v9.0 được báo cáo riêng từng mục để không lẫn số liệu.", fill=MUTED, font=F_BODY)

        _chrome(dr, "Hồi 06 · Nền nghiên cứu 5 ngón (v9.0)", "Khả năng dài hạn: Bimanual 48-DOF Shadow Hand & LeRobot v2.1", p0 + u * (p1 - p0), sub_vi, sub_en)
        yield np.asarray(im, dtype=np.uint8)


def render_ch7_honesty_market(n: int, p0: float, p1: float, sub_vi: str, sub_en: str) -> Iterator[np.ndarray]:
    tw_box = _fit_contain_pil(Image.open(FIG / "two_way_results.png").convert("RGB"), 864, 340, bg_rgb=(255, 255, 255))
    mk_box = _fit_contain_pil(Image.open(FIG / "market_and_scale.png").convert("RGB"), 864, 340, bg_rgb=(255, 255, 255))
    for i in range(n):
        u = i / max(1, n - 1)
        im = _bg(i / FPS)
        dr = ImageDraw.Draw(im)

        dr.rounded_rectangle([64, 134, 948, 502], radius=14, fill=(255, 255, 255), outline=BORDER, width=2)
        im.paste(tw_box, (74, 148))
        dr.rounded_rectangle([972, 134, 1856, 502], radius=14, fill=(255, 255, 255), outline=BORDER, width=2)
        im.paste(mk_box, (982, 148))

        # Trái: Trung thực kỹ thuật & kết quả âm
        _card(dr, 64, 526, 884, 410, accent=AMBER)
        dr.text((94, 550), "Công bố cả lỗi đã sửa lẫn kết quả chưa đạt", fill=AMBER, font=F_H3)
        items_l = [
            "• Lỗi rơi khi quay ngược: 4/10 → 11/11 sau khi giới hạn tốc độ 0,35 m/s.",
            "• Hai lỗi camera RGB-D sửa xong: 68/82 → 109/115 (che tay & xoay hộp 26°→0,2°).",
            "• Chưa đạt: va chạm >38 N trên mặt bàn (22/40 lượt); nguồn 12V yếu nhất (25/29).",
            "• Kết quả âm: ACT-mini (190K tham số) & bộ nhớ lỗi chưa vượt bộ lập kế hoạch (p = 1,0).",
            "• Chưa kiểm chứng: robot thật, khóa VNPT live, phỏng vấn & thử nghiệm người dùng thật.",
        ]
        y = 594
        f_bul = _font(18)
        for ln in items_l:
            for wl in _wrap_text(dr, ln, f_bul, 824):
                dr.text((94, y), wl, fill=SLATE, font=f_bul)
                y += 26
            y += 4

        # Phải: Kinh tế học minh họa & độ tin cậy kỹ thuật
        _card(dr, 972, 526, 884, 410, accent=MINT)
        dr.text((1002, 550), "Mô hình kinh tế minh họa & Bằng chứng mã nguồn", fill=MINT, font=F_H3)
        stats_r = [
            ("267 / 267", "Kiểm thử tự động PASS", "122 (v10.1/v9.0) + 145 (Parcel)", MINT),
            ("~131 bộ/ngày", "Hòa vốn minh họa kho gom", "150M/36T · phí 3M/T · 60k/giờ*", CYAN),
        ]
        for j, (sv, st1, st2, col) in enumerate(stats_r):
            sx = 1002 + j * 416
            dr.rounded_rectangle([sx, 606, sx + 394, 742], radius=12, fill=PANEL_2, outline=BORDER, width=1)
            dr.text((sx + 22, 622), sv, fill=col, font=F_KPI_SM)
            dr.text((sx + 22, 676), st1, fill=WHITE, font=_font(18, bold=True))
            dr.text((sx + 22, 706), st2, fill=MUTED, font=_font(15))
        dr.text((1002, 770), "Đường bán: (1) SaaS VNPT Cloud · (2) On-Premise Docker · (3) Bán kèm AI VNPT.", fill=SLATE, font=_font(19))
        dr.text((1002, 812), "Mở rộng: Kho thiết bị VNPT → Trung tâm bưu kiện (4,2 tỷ/năm) → Trạm đóng gói SME.", fill=SLATE, font=_font(19))
        dr.text((1002, 858), "*Số hòa vốn là giả định minh họa, cần thay bằng đo đạc thực tế khi thí điểm Vòng 2.", fill=MUTED, font=_font(17, italic=True))

        _chrome(dr, "Hồi 07 · Trung thực kỹ thuật & Kinh tế", "Kiểm chứng rõ ràng, không giấu lỗi — Lộ trình thương mại hóa VN", p0 + u * (p1 - p0), sub_vi, sub_en)
        yield np.asarray(im, dtype=np.uint8)


def render_ch8_finale(n: int, p0: float, p1: float, sub_vi: str, sub_en: str) -> Iterator[np.ndarray]:
    for i in range(n):
        u = i / max(1, n - 1)
        im = _bg(i / FPS)
        dr = ImageDraw.Draw(im)
        e = _ease_out(u * 2.5)
        y_off = int((1.0 - e) * 20)
        dr.rectangle([0, 0, W, 6], fill=MINT)

        dr.text((112, 178 + y_off), "VNPT AI HACKATHON 2026  ·  SOVEREIGN PHYSICAL AI", fill=MINT, font=F_H3)
        dr.text((112, 232 + y_off), "V-Mimic Studio", fill=WHITE, font=_font(96, bold=True))
        dr.text((112, 356 + y_off), "Dạy một lần, đổi việc bằng lời nói", fill=SLATE, font=F_H1)
        dr.line([(112, 434), (int(112 + 1696 * e), 434)], fill=BORDER, width=2)

        tiles = [
            ("112 / 115", "2 chiều chưa gặp (7-DOF)", MINT),
            ("420 / 420", "Parcel Sorting held-out", CYAN),
            ("267 / 267", "Kiểm thử tự động PASS", MINT),
            ("29/12–02/01", "Khóa VNPT live & 5 người thử", AMBER),
        ]
        for j, (v, lab, col) in enumerate(tiles):
            tx = 112 + j * 432
            _card(dr, tx, 492, 400, 194, accent=col)
            dr.text((tx + 28, 526), v, fill=col, font=_font(44, bold=True))
            dr.text((tx + 28, 608), lab, fill=SLATE, font=F_BODY)

        dr.text((112, 756), "Nối khóa API thật của BTC là việc đầu tiên ngày 29/12 · Sẵn sàng trình diễn trực tiếp hai trạm.", fill=WHITE, font=F_H2)
        dr.text((112, 822), "Trân trọng cảm ơn Hội đồng Giám khảo VNPT AI Hackathon 2026  ·  github.com/VictorTheDev20032008/V-mimic", fill=MINT, font=F_H3)

        _chrome(dr, "Hồi 08 · Tổng kết", "Sẵn sàng cho Vòng 2 — Nối VNPT AI live & thí điểm 5 người dùng", p0 + u * (p1 - p0), sub_vi, sub_en)
        yield np.asarray(im, dtype=np.uint8)


# ============================================================================
# TTS + AMBIENT AUDIO + FFMPEG MUXING
# ============================================================================


async def _tts_segment(text: str, out_mp3: Path) -> str:
    try:
        import edge_tts

        for voice in ("vi-VN-NamMinhNeural", "vi-VN-HoaiMyNeural"):
            try:
                comm = edge_tts.Communicate(text=text, voice=voice, rate="+8%")
                await asyncio.wait_for(comm.save(str(out_mp3)), timeout=25.0)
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


def _prepare_segment_wav(raw_mp3: Path, out_wav: Path, engine_tag: str, pad_sec: float = 0.45, target_max: float | None = None) -> float:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    tempo = 1.18 if engine_tag.startswith("gTTS") else 1.03
    if target_max is not None:
        raw_d = _probe_dur(raw_mp3)
        if raw_d > 0.2 and (raw_d / tempo) > (target_max - 0.12):
            tempo = min(1.48, max(tempo, raw_d / max(0.5, target_max - 0.12)))
    flt = f"atempo={tempo:.3f},apad=pad_dur={pad_sec:.2f}"
    cmd = [ffmpeg, "-y", "-i", str(raw_mp3), "-filter:a", flt, "-ar", "44100", "-ac", "2", str(out_wav)]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return _probe_dur(out_wav)


def _generate_ambient_bed(out_wav: Path, duration_sec: float) -> None:
    sr = 44100
    n = int(sr * max(2.0, duration_sec))
    t = np.linspace(0, duration_sec, n, endpoint=False, dtype=np.float32)
    chords = [
        [130.81, 196.00, 233.08, 293.66],
        [103.83, 155.56, 207.65, 246.94],
        [174.61, 207.65, 261.63, 311.13],
        [196.00, 261.63, 293.66, 349.23],
    ]
    chord_dur = 7.5
    pad = np.zeros(n, dtype=np.float32)
    cycle_len = chord_dur * len(chords)
    phase_t = np.mod(t, cycle_len)
    for idx, freqs in enumerate(chords):
        cs, ce = idx * chord_dur, (idx + 1) * chord_dur
        env = np.clip((phase_t - cs) / 1.2, 0.0, 1.0) * np.clip((ce - phase_t) / 1.2, 0.0, 1.0)
        sig = np.zeros(n, dtype=np.float32)
        for fi, f in enumerate(freqs):
            sig += (0.35 / (fi + 1.0)) * np.sin(2.0 * np.pi * f * t + 0.3 * fi)
            sig += (0.10 / (fi + 1.0)) * np.sin(2.0 * np.pi * (f * 1.003) * t)
        pad += env * sig
    pad *= 0.88 + 0.12 * np.sin(2.0 * np.pi * (t / 1.8))
    fi_n, fo_n = min(n, int(1.4 * sr)), min(n, int(2.2 * sr))
    pad[:fi_n] *= np.linspace(0, 1, fi_n, dtype=np.float32)
    pad[-fo_n:] *= np.linspace(1, 0, fo_n, dtype=np.float32)
    mx = float(np.max(np.abs(pad)) + 1e-6)
    pad = (pad / mx) * 0.070  # êm dịu (~ -23 dB dưới giọng đọc)
    pcm = np.clip(pad * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(np.column_stack([pcm, pcm]).tobytes())


def _stream_crossfade(chapters: list[Iterator[np.ndarray]], out_mp4: Path, fade_frames: int = 10) -> int:
    total_written = 0
    prev_tail: list[np.ndarray] = []
    with imageio.get_writer(str(out_mp4), fps=FPS, codec="libx264", quality=7, macro_block_size=8) as writer:
        for ch_idx, gen in enumerate(chapters):
            buf: list[np.ndarray] = []
            blended = 0
            n_f = len(prev_tail)
            for frm in gen:
                if ch_idx > 0 and blended < n_f:
                    a = (blended + 1) / (n_f + 1)
                    mixed = ((1.0 - a) * prev_tail[blended].astype(np.float32) + a * frm.astype(np.float32)).astype(np.uint8)
                    writer.append_data(mixed)
                    total_written += 1
                    blended += 1
                    continue
                buf.append(frm)
                if len(buf) > fade_frames:
                    writer.append_data(buf.pop(0))
                    total_written += 1
            if ch_idx < len(chapters) - 1:
                prev_tail = buf
            else:
                for frm in buf:
                    writer.append_data(frm)
                    total_written += 1
                prev_tail = []
    return total_written


# ============================================================================
# DELIVERABLE B: ADD SYNCED VIETNAMESE VOICEOVER TO V-Mimic_Station_Demo.mp4
# ============================================================================


def narrate_station_demo() -> None:
    src = PROP / "V-Mimic_Station_Demo.mp4"
    if not src.exists():
        raise FileNotFoundError(src)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    dur = _probe_dur(src) or 36.44
    tmp = PROP / "_tmp_station_audio"
    tmp.mkdir(parents=True, exist_ok=True)
    backup = tmp / "station_silent_backup.mp4"
    shutil.copy2(src, backup)

    # Khớp đúng mốc chuyển cảnh đo bằng OpenCV: [0.00, 3.48, 13.44, 19.44, 31.44, 36.44]
    segments = [
        (0.05, 3.35, "Đây là V-Mimic. Dạy robot một lần, đổi việc bằng lời nói."),
        (3.55, 9.75, "Robot được dạy một lần đặt modem vào khay đỏ. Khi đồ và khay đổi chỗ, robot vẫn đặt đúng."),
        (13.52, 5.80, "Khi lời nói trái với bài đã dạy, robot không đoán mà dừng và hỏi lại trước."),
        (19.55, 11.75, "Sau khi xác nhận, robot chuyển modem sang khay xanh rồi quay lại khay đỏ mà không cần dạy thêm."),
        (31.52, 4.75, "Kết quả mô phỏng: tay bảy bậc đạt 112 trên 115, camera đạt 109 trên 115."),
    ]
    filter_parts = []
    inputs = ["-i", str(backup)]
    mix_labels = []
    used = ""
    for i, (start_s, slot_s, txt) in enumerate(segments):
        raw_mp3 = tmp / f"st_{i}.mp3"
        wav_p = tmp / f"st_{i}.wav"
        used = asyncio.run(_tts_segment(txt, raw_mp3))
        _prepare_segment_wav(raw_mp3, wav_p, used, pad_sec=0.08, target_max=slot_s)
        inputs.extend(["-i", str(wav_p)])
        delay_ms = int(round(start_s * 1000))
        lbl = f"s{i}"
        filter_parts.append(f"[{i+1}:a]adelay={delay_ms}|{delay_ms},volume=1.08[{lbl}]")
        mix_labels.append(f"[{lbl}]")

    bed_wav = tmp / "station_bed.wav"
    _generate_ambient_bed(bed_wav, dur + 0.5)
    bed_idx = len(segments) + 1
    inputs.extend(["-i", str(bed_wav)])
    filter_parts.append(f"[{bed_idx}:a]volume=0.85[bed]")
    # Put [bed] first so amix duration=first spans the full video length
    all_labels = ["[bed]", *mix_labels]
    filter_parts.append("".join(all_labels) + f"amix=inputs={len(all_labels)}:duration=first:normalize=0[aout]")

    out_tmp = tmp / "station_narrated.mp4"
    cmd = [
        ffmpeg, "-y", *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "medium", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "160k", "-shortest",
        str(out_tmp),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.copy2(out_tmp, src)
    WEB_VID.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_tmp, WEB_VID / "V-Mimic_Station_Demo.mp4")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Da long tieng ({used}) -> {src} ({src.stat().st_size:,} bytes, {dur:.2f}s)")


# ============================================================================
# DELIVERABLE A: FULL HD 1080P ROUND 1 PITCH & DEMO VIDEO
# ============================================================================


def build_round1_pitch_video(parcel_clip: Path) -> None:
    chapters = [
        (
            "CH1",
            "VNPT dẫn đầu 8,5 triệu thuê bao FTTH, còn bưu gửi Việt Nam đạt 4,2 tỷ kiện năm 2025 và lương tối thiểu vùng vừa tăng 7,2 phần trăm. Khi quy tắc chia khay đổi liên tục, doanh nghiệp không thể gọi kỹ sư lập trình lại robot mỗi ca.",
            "8,5 triệu FTTH VNPT · 4,2 tỷ bưu gửi VN (+27%) · Lương tối thiểu +7,2% (NĐ 293/2025) — không thể gọi kỹ sư mỗi ca.",
            "8.5M VNPT FTTH · 4.2B VN parcels/yr · +7.2% 2026 min wage",
        ),
        (
            "CH2",
            "V-Mimic Studio ghép bốn trụ VNPT AI gồm SmartVoice, V Swift, V Flash và SmartVision trên một cổng an toàn duy nhất. Mô hình ngôn ngữ chỉ đề xuất quy tắc JSON, không chạm động cơ; dữ liệu xử lý trên VNPT Cloud theo Luật Bảo vệ dữ liệu cá nhân 91 năm 2025.",
            "4 trụ VNPT AI + SafeExecutionBoundary duy nhất · Tuân thủ Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP.",
            "4 VNPT AI pillars + one safety boundary · Sovereign compliance",
        ),
        (
            "CH3",
            "Đây là cảnh quay trực tiếp từ mô phỏng MuJoCo. Robot chỉ học một lần thao tác đặt modem vào khay đỏ. Khi đồ và khay đổi chỗ, nó vẫn làm đúng; gặp câu lệnh trái bài đã dạy thì dừng và hỏi lại trước, rồi tự chuyển sang khay xanh đạt 112 trên 115 lượt ở tay bảy bậc và 109 trên 115 khi nhìn bằng camera.",
            "Dạy một lần khay đỏ → mâu thuẫn dừng hỏi (24/24) → chuyển khay xanh không dạy lại (112/115 GT · 109/115 RGB-D).",
            "Teach red once → conflict asks (24/24) → unseen blue transfer",
        ),
        (
            "CH4",
            "Khi vật cản xuất hiện giữa chừng, camera độ sâu trên bàn giúp robot tự tìm đường mới và hồi phục 42 trên 50 lượt. Ở MVP Vòng 2, nhân viên nói và chỉ tay để gom Gói Gia đình ba món; bản thử đơn món hiện đạt 92 trên 120 lượt trúng và không nhầm món nào.",
            "Tự né vật cản (42/50 cam) · Nói & chỉ tay 92/120 (0 nhầm) · Bản thử gói 3 món: 24/25 đóng đủ, 18/24 trả đủ.",
            "Obstacle replanning · Talk+point 92/120 · Kit prototype",
        ),
        (
            "CH5",
            "Cùng một cổng an toàn đó, đội mở rộng sang trạm phân loại bưu kiện Franka Panda. Đây là lượt chạy thật: đưa K3 qua khay B rồi sang khay A. Kiểm thử vật lý offline trên 420 lượt tách biệt đạt không hành động nguy hiểm, không va chạm và chặn 38 trên 38 lượt mô hình khai gian.",
            "Franka Panda thật: “K3 → B → A” · 420/420 held-out (0 nguy hiểm) · 38/38 chặn LLM khai gian · K1 ≤ 14,4 N.",
            "Real Panda sim clip · Offline rule benchmark · Gemini live 5/5*",
        ),
        (
            "CH6",
            "Song song đó, đội giữ riêng nền nghiên cứu bàn tay năm ngón 48 bậc tự do Shadow Hand E3M5, nhận diện góc xoay cổ tay cộng trừ 180 độ và xuất chuẩn LeRobot v2.1. Hai nhánh được báo cáo tách bạch để không trộn lẫn số liệu.",
            "Nền nghiên cứu v9.0 tách bạch: 48-DOF Shadow Hand E3M5 · Xoay cổ tay ±180° · Chuẩn LeRobotDataset v2.1.",
            "Separate v9.0 5-finger foundation · 48-DOF ±180° · LeRobot v2.1",
        ),
        (
            "CH7",
            "Chúng tôi công bố cả lỗi đã tự sửa như lỗi rơi khi quay ngược từ 4 trên 10 lên 11 trên 11, lẫn kết quả chưa đạt như va chạm trên mặt bàn hay ACT-mini chưa vượt bộ lập kế hoạch. Toàn bộ 267 bài kiểm thử tự động đều đạt; điểm hòa vốn kho gom minh họa khoảng 131 bộ mỗi ngày.",
            "267/267 pytest PASS · Sửa rơi 4/10→11/11 · Công bố kết quả âm (22/40 va mặt bàn, ACT-mini p=1,0) · ~131 bộ/ngày*.",
            "267/267 tests · Negative results disclosed · Hub break-even*",
        ),
        (
            "CH8",
            "Chưa có robot thật hay khóa VNPT live trong Vòng 1. Ngay ngày 29 tháng 12, đội sẽ nối API thật của ban tổ chức và thử nghiệm với năm người dùng. V-Mimic Studio, dạy một lần, đổi việc bằng lời nói. Trân trọng cảm ơn Hội đồng Giám khảo.",
            "Bước đầu ngày 29/12: nối khóa VNPT AI live & thử 5 người dùng thật · V-Mimic Studio.",
            "Dec 29: connect live VNPT APIs & 5-user trial · Thank you",
        ),
    ]

    (PROP / "round1_pitch_voiceover_script.txt").write_text(
        "\n\n".join(f"[{cid}] {nar}" for cid, nar, _, _ in chapters),
        encoding="utf-8",
    )

    tmp = PROP / "_tmp_pitch_audio"
    tmp.mkdir(parents=True, exist_ok=True)
    durs: list[float] = []
    seg_wavs: list[Path] = []
    tts_used = ""
    for cid, nar, _, _ in chapters:
        raw_mp3 = tmp / f"{cid}.mp3"
        wav_p = tmp / f"{cid}.wav"
        tts_used = asyncio.run(_tts_segment(nar, raw_mp3))
        d = _prepare_segment_wav(raw_mp3, wav_p, tts_used, pad_sec=0.42)
        durs.append(max(6.0, d))
        seg_wavs.append(wav_p)

    print(f"TTS ({tts_used}) durations: {[round(d, 2) for d in durs]}s  TOTAL={sum(durs):.1f}s", flush=True)

    # Đọc các đoạn video thật
    print("Dang nap video nguon...", flush=True)
    st_frames = _read_video_range(PROP / "V-Mimic_Station_Demo.mp4", 3.5, 31.3, max_w=1280)
    perc_frames = _read_video_range(PROP / "V-Mimic_Full_Demo.mp4", 88.0, 114.0, max_w=960)
    kit_frames = _read_video_range(PROP / "V-Mimic_Full_Demo.mp4", 298.0, 325.0, max_w=960)
    parcel_frames = _read_video_range(parcel_clip, 0.0, None, max_w=1280)
    cad_frames = _read_video_range(MOT / "motion_01_shadow_cad_turntable.mp4", 0.0, None, max_w=960)
    flip_frames = _read_video_range(MOT / "motion_03_palm_flip_180_animation.mp4", 0.0, None, max_w=960)

    fade_f = 10
    total_d = sum(durs)
    bounds: list[tuple[float, float]] = []
    acc = 0.0
    for d in durs:
        bounds.append((acc / total_d, (acc + d) / total_d))
        acc += d
    fc = [int(round(d * FPS)) + (fade_f if idx > 0 else 0) for idx, d in enumerate(durs)]

    gens = [
        render_ch1_hook(fc[0], *bounds[0], chapters[0][2], chapters[0][3]),
        render_ch2_arch(fc[1], *bounds[1], chapters[1][2], chapters[1][3]),
        render_ch3_station(st_frames, fc[2], *bounds[2], chapters[2][2], chapters[2][3]),
        render_ch4_perception_kit(perc_frames, kit_frames, fc[3], *bounds[3], chapters[3][2], chapters[3][3]),
        render_ch5_parcel(parcel_frames, fc[4], *bounds[4], chapters[4][2], chapters[4][3]),
        render_ch6_foundation(cad_frames, flip_frames, fc[5], *bounds[5], chapters[5][2], chapters[5][3]),
        render_ch7_honesty_market(fc[6], *bounds[6], chapters[6][2], chapters[6][3]),
        render_ch8_finale(fc[7], *bounds[7], chapters[7][2], chapters[7][3]),
    ]

    silent_mp4 = tmp / "pitch_silent.mp4"
    final_mp4 = PROP / "V-Mimic_Round1_Pitch_Demo.mp4"
    web_mp4 = WEB_VID / "V-Mimic_Round1_Pitch_Demo.mp4"
    WEB_VID.mkdir(parents=True, exist_ok=True)

    print("Dang ket xuat 1920x1080 @ 30 FPS...", flush=True)
    n_total = _stream_crossfade(gens, silent_mp4, fade_frames=fade_f)
    total_sec = n_total / FPS

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    concat_txt = tmp / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_wavs), encoding="utf-8")
    voice_wav = tmp / "voice_full.wav"
    subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(voice_wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    bed_wav = tmp / "ambient_bed.wav"
    _generate_ambient_bed(bed_wav, max(total_sec, _probe_dur(voice_wav) + 0.5))

    subprocess.run(
        [
            ffmpeg, "-y",
            "-i", str(silent_mp4), "-i", str(voice_wav), "-i", str(bed_wav),
            "-filter_complex", "[1:a]volume=1.08[v];[2:a]volume=1.0[b];[v][b]amix=inputs=2:duration=longest:dropout_transition=2[aout]",
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "160k", "-shortest",
            str(final_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"Da xuat 1080p -> {final_mp4} ({final_mp4.stat().st_size:,} bytes, {total_sec:.1f}s)", flush=True)

    # Bản gọn 720p cho web_showcase
    subprocess.run(
        [
            ffmpeg, "-y", "-i", str(final_mp4),
            "-vf", "scale=1280:720",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "27", "-preset", "medium", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "128k",
            str(web_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"Da xuat 720p web -> {web_mp4} ({web_mp4.stat().st_size:,} bytes)", flush=True)
    shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--parcel-clip", type=str, default=str(PROP / "_tmp_parcel_clip.mp4"))
    parser.add_argument("--skip-station", action="store_true")
    parser.add_argument("--skip-pitch", action="store_true")
    args = parser.parse_args()

    if not args.skip_station:
        narrate_station_demo()
    if not args.skip_pitch:
        build_round1_pitch_video(Path(args.parcel_clip))


if __name__ == "__main__":
    main()
