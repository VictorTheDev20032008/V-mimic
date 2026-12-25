"""
Nâng cấp video điện ảnh `v-mimic-thuyet-minh.mp4` (chỉ đọc từ bản gốc, không sửa file gốc):
  1. Gắn logo chính thức V-Mimic (đã xóa watermark Gemini) ở cảnh mở đầu (`27.8s–31.6s`)
     và vá phát âm "vi-mi-mi-xê" -> "Vi Mi-mích" bằng `edge-tts:vi-VN-NamMinhNeural`.
  2. Chèn hồi mới ~15s tại đúng khoảng lặng `61.30s` (sau `20/20`, trước "Rồi chúng tôi bỏ luôn phần làm mẫu"):
     giới thiệu Kho kỹ năng (`ExperienceVault` 48-DOF + `ParcelVault` SHA-256) và cơ chế dự đoán `< 2 ms`
     rồi lấy thẳng **Tọa độ Vàng** (`load_golden_trajectory` / `RecallBrain`).
  3. Thay màn hình kết thúc (`165.5s–173.5s`): gắn logo V-Mimic chính thức + "Tay nghề ở lại.",
     **bỏ hoàn toàn dòng "VNPT AI Hackathon 2026 · Đề bài 05: Physical AI"** để định vị thương hiệu dài hạn.

Xuất:
  - `proposal_round1/V-Mimic_Round1_Pitch_Demo.mp4` (1920×1080, 24 fps, H.264 + AAC 192k, +faststart)
  - `web_showcase/assets/videos/V-Mimic_Round1_Pitch_Demo.mp4` (1280×720, CRF 25, AAC 128k, +faststart)
  - `proposal_round1/round1_pitch_voiceover_script.txt`
"""

from __future__ import annotations

import asyncio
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
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC_VIDEO = Path(r"D:\[Project] VMimic Original\v-mimic-thuyet-minh.mp4")
LOGO_TRANS = ROOT / "proposal_round1" / "brand" / "v_mimic_logo_transparent.png"
OUT_MASTER = ROOT / "proposal_round1" / "V-Mimic_Round1_Pitch_Demo.mp4"
OUT_WEB = ROOT / "web_showcase" / "assets" / "videos" / "V-Mimic_Round1_Pitch_Demo.mp4"
SCRIPT_OUT = ROOT / "proposal_round1" / "round1_pitch_voiceover_script.txt"

W, H = 1920, 1080
FPS = 24
SR = 48000

# Bảng màu điện ảnh khớp 100% với v-mimic-thuyet-minh.mp4
OBS = (4, 5, 8)
CARD = (14, 17, 24)
CARD_2 = (20, 24, 34)
BORDER = (46, 52, 68)
AMBER = (245, 178, 56)
AMBER_HI = (255, 212, 106)
RED = (248, 113, 113)
MINT = (52, 211, 153)
WHITE = (244, 246, 250)
SLATE = (182, 190, 204)
MUTED = (120, 128, 144)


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


F_KICK = _font(22, bold=True)
F_TITLE = _font(48, bold=True)
F_H2 = _font(30, bold=True)
F_H3 = _font(24, bold=True)
F_BODY = _font(22)
F_MONO = _font(20, mono=True)
F_MONO_B = _font(20, bold=True, mono=True)
F_SM = _font(19)
F_TAGLINE = _font(44, bold=True)
F_CREDIT = _font(21, mono=True)
F_PILL = _font(24, bold=False)
F_KPI = _font(56, bold=True)


def _ease_out(u: float) -> float:
    u = float(np.clip(u, 0.0, 1.0))
    return 1.0 - (1.0 - u) ** 3


def _smoothstep(a: float, b: float, x: float) -> float:
    t = float(np.clip((x - a) / max(1e-6, b - a), 0.0, 1.0))
    return t * t * (3.0 - 2.0 * t)


def _probe_dur(path: Path) -> float:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    p = subprocess.run([ff, "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


async def _tts(text: str, out_mp3: Path, rate: str = "+6%") -> str:
    import edge_tts

    last_err: Exception | None = None
    for attempt in range(1, 13):
        try:
            comm = edge_tts.Communicate(text=text, voice="vi-VN-NamMinhNeural", rate=rate)
            await asyncio.wait_for(comm.save(str(out_mp3)), timeout=30.0)
            if out_mp3.exists() and out_mp3.stat().st_size > 4000:
                return f"edge-tts:vi-VN-NamMinhNeural(try={attempt})"
        except Exception as exc:
            last_err = exc
            print(f"  [retry {attempt}/12] NamMinhNeural transient error: {type(exc).__name__}", flush=True)
            await asyncio.sleep(1.5 + min(3.0, attempt * 0.35))
    raise RuntimeError(f"Failed to synthesize vi-VN-NamMinhNeural after 12 tries: {last_err}")


def _load_wav_stereo_48k(path: Path, tempo: float = 1.0, tmp_dir: Path | None = None) -> np.ndarray:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    dst = (tmp_dir or path.parent) / f"{path.stem}_48k.wav"
    cmd = [ff, "-y", "-i", str(path)]
    if abs(tempo - 1.0) > 0.01:
        cmd.extend(["-filter:a", f"atempo={np.clip(tempo, 0.75, 1.45):.3f}"])
    cmd.extend(["-ar", str(SR), "-ac", "2", str(dst)])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with wave.open(str(dst), "rb") as wf:
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return pcm.reshape(-1, 2)


def _trim_silence(wav: np.ndarray, thr: float = 0.008) -> np.ndarray:
    energy = np.max(np.abs(wav), axis=1)
    idx = np.where(energy > thr)[0]
    if len(idx) == 0:
        return wav
    s = max(0, int(idx[0]) - int(0.03 * SR))
    e = min(len(wav), int(idx[-1]) + int(0.05 * SR))
    return wav[s:e]


def _synth_pad_stereo(n_samples: int) -> np.ndarray:
    t = np.arange(n_samples, dtype=np.float32) / SR
    chords = [
        [130.81, 196.00, 261.63, 293.66],
        [110.00, 164.81, 220.00, 261.63],
    ]
    half = n_samples / 2.0
    pos = np.arange(n_samples, dtype=np.float32)
    pad = np.zeros(n_samples, dtype=np.float32)
    for idx, freqs in enumerate(chords):
        c0, c1 = idx * half, (idx + 1) * half
        env = np.clip((pos - c0 + 1.0 * SR) / (1.8 * SR), 0.0, 1.0) * np.clip((c1 - pos + 1.0 * SR) / (1.8 * SR), 0.0, 1.0)
        sig = np.zeros(n_samples, dtype=np.float32)
        for fi, f in enumerate(freqs):
            sig += (0.35 / (fi + 1.0)) * np.sin(2.0 * np.pi * f * t)
            sig += (0.10 / (fi + 1.0)) * np.sin(2.0 * np.pi * (f * 1.0025) * t + 0.4)
        pad += env * sig
    fi, fo = min(n_samples, int(0.8 * SR)), min(n_samples, int(1.0 * SR))
    pad[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    pad[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    mx = float(np.max(np.abs(pad)) + 1e-6)
    pad = (pad / mx) * 0.055  # khớp độ êm ambient phim gốc
    return np.column_stack([pad, pad])


def _write_wav(path: Path, stereo: np.ndarray) -> None:
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


# ============================================================================
# VISUAL HELPERS
# ============================================================================


def _load_logo(target_w: int) -> Image.Image:
    im = Image.open(LOGO_TRANS).convert("RGBA")
    iw, ih = im.size
    th = max(1, int(round(ih * (target_w / iw))))
    return im.resize((target_w, th), Image.Resampling.LANCZOS)


def _feathered_dark_mask(x0: int, y0: int, x1: int, y1: int, feather: int = 44) -> np.ndarray:
    m = np.zeros((H, W), dtype=np.float32)
    m[y0:y1, x0:x1] = 1.0
    if feather > 0:
        img = Image.fromarray((m * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=feather))
        m = np.asarray(img, dtype=np.float32) / 255.0
    return m[:, :, None]


def _composite_rgba(rgb_frame: np.ndarray, rgba_img: Image.Image, cx: int, cy: int, opacity: float = 1.0) -> np.ndarray:
    op = float(np.clip(opacity, 0.0, 1.0))
    if op <= 0.002:
        return rgb_frame
    arr = np.asarray(rgba_img, dtype=np.float32)
    lw, lh = arr.shape[1], arr.shape[0]
    x0 = cx - lw // 2
    y0 = cy - lh // 2
    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    cw = min(lw - sx0, W - dx0)
    ch = min(lh - sy0, H - dy0)
    if cw <= 0 or ch <= 0:
        return rgb_frame
    out = rgb_frame.astype(np.float32)
    a = (arr[sy0 : sy0 + ch, sx0 : sx0 + cw, 3:4] / 255.0) * op
    fg = arr[sy0 : sy0 + ch, sx0 : sx0 + cw, :3]
    out[dy0 : dy0 + ch, dx0 : dx0 + cw] = out[dy0 : dy0 + ch, dx0 : dx0 + cw] * (1.0 - a) + fg * a
    return np.clip(out, 0, 255).astype(np.uint8)


def _draw_obsidian_grid() -> Image.Image:
    im = Image.new("RGB", (W, H), OBS)
    dr = ImageDraw.Draw(im)
    for gx in range(0, W, 64):
        dr.line([(gx, 0), (gx, H)], fill=(12, 15, 22), width=1)
    for gy in range(0, H, 64):
        dr.line([(0, gy), (W, gy)], fill=(12, 15, 22), width=1)
    return im


def _draw_subtitle_pill(dr: ImageDraw.ImageDraw, text: str, opacity: float = 1.0) -> None:
    if opacity < 0.05 or not text:
        return
    tw = dr.textbbox((0, 0), text, font=F_PILL)[2]
    pw = tw + 74
    px = (W - pw) // 2
    py = 966
    dr.rounded_rectangle([px, py, px + pw, py + 56], radius=28, fill=(18, 20, 26), outline=(56, 62, 76), width=1)
    dr.ellipse([px + 24, py + 23, px + 34, py + 33], fill=AMBER)
    dr.text((px + 48, py + 11), text, fill=WHITE, font=F_PILL)


def _render_vault_chapter(n_frames: int, split_frame: int) -> list[np.ndarray]:
    """2 cinematic beats matching v-mimic-thuyet-minh.mp4 exact obsidian + amber language."""
    grid_base = _draw_obsidian_grid()
    frames: list[np.ndarray] = []

    for i in range(n_frames):
        im = grid_base.copy()
        dr = ImageDraw.Draw(im)

        if i < split_frame:
            # --- BEAT A: KHO KINH NGHIỆM (ExperienceVault & ParcelVault) ---
            u = i / max(1, split_frame - 1)
            fade = min(_smoothstep(0.0, 0.09, u), 1.0 - _smoothstep(0.92, 1.0, u))

            dr.ellipse([110, 88, 122, 100], fill=AMBER)
            dr.text((136, 78), "KHO KỸ NĂNG ĐÃ LƯU TRỮ  ·  EXPERIENCE VAULT", fill=AMBER, font=F_KICK)
            dr.text((110, 122), "Sửa xong một lần — lưu thành Tọa Độ Vàng", fill=WHITE, font=F_TITLE)
            dr.text((110, 188), "Sau khi AI sửa lỗi & vượt Physics Gate, kỹ năng không biến mất theo phiên chạy mà được cất vào kho dài hạn.", fill=SLATE, font=F_BODY)

            cards = [
                (
                    110, 272, 535, 340, AMBER, "01 · QUỸ ĐẠO VÀNG 48-DOF",
                    "golden_traj.npz",
                    [
                        "• arm_l / arm_r (6 khớp mỗi tay)",
                        "• hand_l / hand_r (20 khớp mỗi bàn)",
                        "• Đã lọc va chạm & sai số bằng mô phỏng",
                        "• Gọi ra chạy thẳng — không run lại IK mơ hồ",
                    ],
                ),
                (
                    692, 272, 535, 340, AMBER_HI, "02 · CHỮ KÝ ĐỘNG HỌC 16 CHIỀU",
                    "raw_signature_16 & repaired",
                    [
                        "• Độ cong trung bình & biên độ 5 ngón tay",
                        "• Tỉ lệ ngửa / úp bàn tay (PALM UP / DOWN)",
                        "• Năng lượng vẫy cổ tay (sway ≥ 0,25)",
                        "• Tách rạch ròi cử chỉ động và tay đứng yên",
                    ],
                ),
                (
                    1274, 272, 535, 340, MINT, "03 · TỰ HIỆU CHUẨN CAMERA",
                    "cv_calibration.json (EMA)",
                    [
                        "• Học sai lệch hệ thống camera: global_cv_bias",
                        "• Cập nhật EMA α = 0,35, kẹp biên an toàn",
                        "• Biên XYZ ≤ ±5 cm · Biên ngón ≤ ±0,25",
                        "• Lần dạy kỹ năng mới sau chuẩn hơn ngay từ đầu",
                    ],
                ),
            ]
            for idx, (cx, cy, cw, ch, col, kick, fn, bullets) in enumerate(cards):
                ap = _ease_out((u - idx * 0.14) * 3.4)
                yy = cy + int((1.0 - ap) * 28)
                dr.rounded_rectangle([cx, yy, cx + cw, yy + ch], radius=16, fill=CARD, outline=col if ap > 0.7 else BORDER, width=2 if ap > 0.7 else 1)
                dr.ellipse([cx + 28, yy + 32, cx + 40, yy + 44], fill=col)
                dr.text((cx + 52, yy + 24), kick, fill=col, font=_font(18, bold=True))
                dr.text((cx + 28, yy + 68), fn, fill=WHITE, font=F_H2)
                dr.line([(cx + 28, yy + 116), (cx + cw - 28, yy + 116)], fill=BORDER, width=1)
                by = yy + 138
                for b in bullets:
                    dr.text((cx + 28, by), b, fill=SLATE, font=_font(20))
                    by += 44

            # Bottom strip: ParcelVault SHA-256
            ap_b = _ease_out((u - 0.36) * 3.0)
            by0 = 656 + int((1.0 - ap_b) * 20)
            dr.rounded_rectangle([110, by0, W - 110, by0 + 236], radius=16, fill=CARD_2, outline=BORDER, width=1)
            dr.rectangle([110, by0 + 20, 117, by0 + 216], fill=AMBER)
            dr.text((146, by0 + 26), "KHO NIÊM PHONG FRANKA PANDA  ·  PARCEL VAULT (src/parcel_sorting/parcel_vault.py)", fill=AMBER, font=_font(19, bold=True))
            stages = [
                ("EXPERIMENTAL", "Phiên sạch qua Physics Gate\n(Phiên lỗi → quarantine/)", BORDER, SLATE),
                ("KIỂM CHỨNG ĐA SEED", "1 vi phạm an toàn = REJECTED\nTính Wilson CI 95%", AMBER, WHITE),
                ("VERIFIED · SHA-256", "bundle_digest + validation.digest\n+ physics_fingerprint", AMBER_HI, WHITE),
                ("RECALL & LEROBOT v2.1", "Chạy thẳng không gọi lại LLM\nXuất chuẩn Parquet huấn luyện", MINT, WHITE),
            ]
            for j, (st, desc, ecol, tcol) in enumerate(stages):
                sx = 146 + j * 412
                sy = by0 + 78
                dr.rounded_rectangle([sx, sy, sx + 372, sy + 128], radius=12, fill=CARD, outline=ecol, width=1)
                dr.text((sx + 20, sy + 18), st, fill=ecol, font=_font(19, bold=True, mono=True))
                dr.multiline_text((sx + 20, sy + 56), desc, fill=tcol, font=_font(18), spacing=6)
                if j < 3:
                    dr.line([(sx + 374, sy + 64), (sx + 408, sy + 64)], fill=AMBER, width=3)
                    dr.polygon([(sx + 412, sy + 64), (sx + 398, sy + 56), (sx + 398, sy + 72)], fill=AMBER)

            _draw_subtitle_pill(dr, "Mỗi kỹ năng sửa xong lưu Quỹ Đạo Vàng 48-DOF, chữ ký 16 chiều & sai lệch camera.")
            arr = np.asarray(im, dtype=np.float32) * fade
            frames.append(np.clip(arr, 0, 255).astype(np.uint8))

        else:
            # --- BEAT B: DỰ ĐOÁN < 2 MS -> LẤY THẲNG TỌA ĐỘ VÀNG ---
            j = i - split_frame
            nb = max(1, n_frames - split_frame)
            u = j / max(1, nb - 1)
            fade = min(_smoothstep(0.0, 0.08, u), 1.0 - _smoothstep(0.91, 1.0, u))

            dr.ellipse([110, 88, 122, 100], fill=AMBER)
            dr.text((136, 78), "TRUY XUẤT THỜI GIAN THỰC  ·  LIVE SKILL RECOGNIZER", fill=AMBER, font=F_KICK)
            dr.text((110, 122), "Dự đoán hành động → Lấy thẳng Tọa Độ Vàng", fill=WHITE, font=F_TITLE)

            # Left panel: Rolling 24-frame matcher
            lx, ly, lw, lh = 110, 224, 770, 686
            dr.rounded_rectangle([lx, ly, lx + lw, ly + lh], radius=18, fill=CARD, outline=BORDER, width=2)
            dr.text((lx + 36, ly + 28), "01 · Nhận diện cử chỉ (< 2 ms / khung)", fill=AMBER, font=F_H3)
            dr.text((lx + 36, ly + 66), "Cửa sổ trượt 24 khung hình (~1,2 s) · 0,68·Weighted-L1 + 0,32·Cosine", fill=MUTED, font=_font(18))

            # Animated similarity curve crossing 0.80 threshold
            gx0, gy0, gx1, gy1 = lx + 42, ly + 132, lx + lw - 42, ly + 402
            dr.rounded_rectangle([gx0, gy0, gx1, gy1], radius=12, fill=(9, 11, 16), outline=(36, 42, 56), width=1)
            # Dashed 80% threshold
            ty = gy1 - int(0.80 * (gy1 - gy0))
            for dx in range(gx0 + 10, gx1 - 10, 24):
                dr.line([(dx, ty), (min(gx1 - 10, dx + 12), ty)], fill=AMBER, width=2)
            dr.text((gx0 + 14, ty - 28), "Ngưỡng kích hoạt: 0,80", fill=AMBER, font=_font(16, mono=True))

            prog = _ease_out(min(1.0, u * 1.45))
            n_pts = max(2, int(prog * 80))
            pts = []
            for k in range(n_pts):
                tt = k / 79.0
                val = 0.24 + 0.70 * _smoothstep(0.08, 0.56, tt) + 0.018 * math.sin(tt * 28.0)
                val = float(np.clip(val, 0.05, 0.98))
                px = gx0 + 18 + tt * (gx1 - gx0 - 36)
                py = gy1 - val * (gy1 - gy0)
                pts.append((px, py))
            if len(pts) >= 2:
                dr.line(pts, fill=AMBER_HI, width=4)
                dr.ellipse([pts[-1][0] - 8, pts[-1][1] - 8, pts[-1][0] + 8, pts[-1][1] + 8], fill=AMBER_HI)

            cur_sim = 0.24 + 0.70 * _smoothstep(0.08, 0.56, prog)
            matched = cur_sim >= 0.80
            streak = min(5, max(0, int((u - 0.30) * 18))) if matched else 0
            dr.text((lx + 38, ly + 428), f"{int(round(cur_sim * 100))}%", fill=AMBER_HI if matched else SLATE, font=F_KPI)
            dr.text((lx + 190, ly + 440), "Tương đồng chữ ký 16 chiều", fill=WHITE, font=F_H3)
            dr.text((lx + 190, ly + 476), "Khóa chống nhầm tay tĩnh/động: sway ≥ 0,25", fill=MUTED, font=_font(18))

            # 5-frame Hysteresis indicators
            dr.text((lx + 38, ly + 528), "Hysteresis chống rung (5 khung liên tiếp):", fill=SLATE, font=_font(19))
            for h_i in range(5):
                hx = lx + 38 + h_i * 134
                hy = ly + 572
                lit = h_i < streak
                dr.rounded_rectangle([hx, hy, hx + 116, hy + 56], radius=10, fill=(44, 34, 14) if lit else (19, 22, 30), outline=AMBER_HI if lit else BORDER, width=2 if lit else 1)
                dr.text((hx + 18, hy + 15), f"F{h_i + 1} {'✓' if lit else '·'}", fill=AMBER_HI if lit else MUTED, font=F_MONO_B)

            # Animated glowing amber transfer beam Left -> Right
            triggered = streak >= 5
            beam_u = _smoothstep(0.42, 0.65, u)
            dr.line([(lx + lw + 8, 560), (lx + lw + 152, 560)], fill=(54, 46, 30), width=4)
            if beam_u > 0.02:
                bx = int(lx + lw + 8 + beam_u * 144)
                dr.line([(lx + lw + 8, 560), (bx, 560)], fill=AMBER_HI, width=5)
                dr.ellipse([bx - 11, 549, bx + 11, 571], fill=AMBER_HI)
            dr.polygon([(lx + lw + 158, 560), (lx + lw + 138, 548), (lx + lw + 138, 572)], fill=AMBER_HI if triggered else BORDER)

            # Right panel: Golden Trajectory Retrieval
            rx, ry, rw, rh = 1040, 224, 770, 686
            dr.rounded_rectangle([rx, ry, rx + rw, ry + rh], radius=18, fill=CARD, outline=AMBER_HI if triggered else BORDER, width=2)
            dr.text((rx + 36, ry + 28), "02 · Gọi thẳng Tọa Độ Vàng", fill=MINT if triggered else AMBER, font=F_H3)
            dr.text((rx + 36, ry + 66), "load_golden_trajectory(vault_id)  ·  Không bắt chước mơ hồ", fill=MUTED, font=_font(18))

            tx0, ty0, tx1, ty1 = rx + 42, ry + 132, rx + rw - 42, ry + 402
            dr.rounded_rectangle([tx0, ty0, tx1, ty1], radius=12, fill=(9, 11, 16), outline=(36, 42, 56), width=1)
            # Raw noisy camera trace (red dashed)
            raw_pts = []
            gold_pts = []
            mid_y = (ty0 + ty1) / 2.0
            for k in range(60):
                tt = k / 59.0
                xx = tx0 + 24 + tt * (tx1 - tx0 - 48)
                yy_g = mid_y - math.sin(tt * math.pi * 2.5) * 78.0
                yy_r = yy_g + math.sin(tt * 31.0) * 26.0 + math.cos(tt * 17.0) * 18.0
                gold_pts.append((xx, yy_g))
                raw_pts.append((xx, yy_r))
            for k in range(0, len(raw_pts) - 1, 2):
                dr.line([raw_pts[k], raw_pts[k + 1]], fill=(140, 66, 66), width=2)
            dr.text((tx0 + 18, ty0 + 14), "---  Tín hiệu camera thô (nhiễu & giật)", fill=RED, font=_font(16))
            # Golden trajectory lights up when triggered
            g_prog = int(_ease_out((u - 0.45) * 2.5) * len(gold_pts))
            if g_prog >= 2:
                dr.line(gold_pts[:g_prog], fill=AMBER_HI, width=5)
                ex, ey = gold_pts[g_prog - 1]
                dr.ellipse([ex - 10, ey - 10, ex + 10, ey + 10], fill=AMBER_HI)
            dr.text((tx0 + 18, ty1 - 34), "———  golden_traj.npz (48-DOF mượt, đã kiểm định)", fill=AMBER_HI, font=_font(16))

            # Code readout box
            dr.rounded_rectangle([rx + 42, ry + 432, rx + rw - 42, ry + 572], radius=12, fill=(9, 11, 16), outline=BORDER, width=1)
            code_lines = [
                'if streak >= 5 and sim >= 0.80:',
                '    traj = load_golden_trajectory(vault_id)',
                '    # arm_l/r (6) + hand_l/r (20) -> 48-DOF',
                '    run_verified_motion(traj)  # < 2 ms match',
            ]
            cy_c = ry + 448
            for ln in code_lines:
                dr.text((rx + 62, cy_c), ln, fill=MINT if "load_golden" in ln else SLATE, font=F_MONO)
                cy_c += 29

            # ParcelVault bridge note
            dr.rounded_rectangle([rx + 42, ry + 592, rx + rw - 42, ry + 654], radius=10, fill=CARD_2, outline=BORDER, width=1)
            dr.text((rx + 62, ry + 609), "ParcelVault: VERIFIED (SHA-256) → RecallBrain chạy qua cổng an toàn", fill=AMBER, font=_font(18, bold=True))

            _draw_subtitle_pill(dr, "So khớp 24 khung < 2 ms, giữ 5 khung liên tiếp, gọi thẳng Tọa Độ Vàng ra chạy.")
            arr = np.asarray(im, dtype=np.float32) * fade
            frames.append(np.clip(arr, 0, 255).astype(np.uint8))

    return frames


# ============================================================================
# MAIN PIPELINE
# ============================================================================


def main() -> None:
    if not SRC_VIDEO.exists():
        raise FileNotFoundError(SRC_VIDEO)

    tmp = ROOT / "proposal_round1" / "_tmp_cinema_upgrade"
    tmp.mkdir(parents=True, exist_ok=True)
    ff = imageio_ffmpeg.get_ffmpeg_exe()

    # 1. Extract original stereo 48kHz audio
    orig_wav = tmp / "orig_stereo.wav"
    subprocess.run([ff, "-y", "-i", str(SRC_VIDEO), "-ar", str(SR), "-ac", "2", str(orig_wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with wave.open(str(orig_wav), "rb") as wf:
        orig_audio = (np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0).reshape(-1, 2)

    # 2. Synthesize brand-fix intro line + Vault chapter narration (same NamMinhNeural!)
    fix_mp3 = tmp / "fix_intro.mp3"
    fix_text = "Vì thế, chúng tôi làm ra Vi Mi-mích."
    v_used = asyncio.run(_tts(fix_text, fix_mp3, rate="+6%"))
    fix_wav = _trim_silence(_load_wav_stereo_48k(fix_mp3, tempo=1.0, tmp_dir=tmp))
    # Fit cleanly inside [28.14s, 30.48s] = 2.34s slot
    slot_len = int(2.34 * SR)
    if len(fix_wav) > slot_len:
        tempo = min(1.38, len(fix_wav) / (slot_len - int(0.05 * SR)))
        fix_wav = _trim_silence(_load_wav_stereo_48k(fix_mp3, tempo=tempo, tmp_dir=tmp))
    # Match RMS loudness of original narrator in [28.14..30.62s]
    s_fix0, s_fix1 = int(28.14 * SR), int(30.62 * SR)
    orig_rms = float(np.sqrt(np.mean(orig_audio[s_fix0:s_fix1] ** 2) + 1e-12))
    fix_rms = float(np.sqrt(np.mean(fix_wav ** 2) + 1e-12))
    fix_wav = fix_wav * float(np.clip(orig_rms / fix_rms, 0.75, 1.35))

    vault_a_txt = "Mỗi kỹ năng sửa xong được lưu vào Kho Kinh Nghiệm: gồm Quỹ Đạo Vàng 48 bậc tự do, chữ ký động học 16 chiều và độ lệch camera để các lần dạy sau chuẩn hơn."
    vault_b_txt = "Khi bạn giơ tay làm lại, hệ thống so khớp 24 khung hình dưới 2 mili-giây, giữ vững 5 khung liên tiếp, rồi lấy thẳng Tọa Độ Vàng ra chạy mượt mà, không còn bắt chước mơ hồ."
    va_mp3, vb_mp3 = tmp / "vault_a.mp3", tmp / "vault_b.mp3"
    asyncio.run(_tts(vault_a_txt, va_mp3, rate="+6%"))
    asyncio.run(_tts(vault_b_txt, vb_mp3, rate="+6%"))
    va_wav = _trim_silence(_load_wav_stereo_48k(va_mp3, tempo=1.0, tmp_dir=tmp))
    vb_wav = _trim_silence(_load_wav_stereo_48k(vb_mp3, tempo=1.0, tmp_dir=tmp))

    # Match loudness cleanly to original narrator
    narr_ref_rms = float(np.sqrt(np.mean(orig_audio[int(32 * SR) : int(56 * SR)] ** 2) + 1e-12))
    va_wav *= float(np.clip(narr_ref_rms / (np.sqrt(np.mean(va_wav ** 2) + 1e-12)), 0.75, 1.25))
    vb_wav *= float(np.clip(narr_ref_rms / (np.sqrt(np.mean(vb_wav ** 2) + 1e-12)), 0.75, 1.25))

    pad_pre = int(0.45 * SR)
    pad_mid = int(0.55 * SR)
    pad_end = int(0.55 * SR)
    n_vault_a_audio = pad_pre + len(va_wav) + pad_mid
    n_vault_b_audio = len(vb_wav) + pad_end
    n_vault_audio = n_vault_a_audio + n_vault_b_audio
    vault_dur = n_vault_audio / SR
    split_dur = n_vault_a_audio / SR
    n_vault_frames = int(round(vault_dur * FPS))
    split_frame = int(round(split_dur * FPS))
    print(f"Voice ({v_used}): fix={len(fix_wav)/SR:.2f}s | vault_A={split_dur:.2f}s | vault_B={vault_dur-split_dur:.2f}s | total_insert={vault_dur:.2f}s ({n_vault_frames} frames)", flush=True)

    # Save voiceover script update
    SCRIPT_OUT.write_text(
        "\n\n".join(
            [
                "[INTRO BRAND FIX · 00:28–00:30] " + fix_text,
                "[CHÈN MỚI · KHO KỸ NĂNG — BEAT A] " + vault_a_txt,
                "[CHÈN MỚI · TRUY XUẤT TỌA ĐỘ VÀNG — BEAT B] " + vault_b_txt,
                "[NGUỒN] Phần còn lại kế thừa nguyên bản thuyết minh điện ảnh từ v-mimic-thuyet-minh.mp4 (đã thay logo mới & bỏ dòng 'VNPT AI Hackathon 2026 · Đề bài 05' ở màn kết).",
            ]
        ),
        encoding="utf-8",
    )

    # 3. Build patched full audio track (Part1 [0..61.30s] + Vault + Part2 [61.30s..end])
    splice_sec = 61.30
    splice_s = int(round(splice_sec * SR))
    part1_a = orig_audio[:splice_s].copy()
    # Duck old "Vì thế, chúng tôi làm ra vi-mi-mi-xê" smoothly (0.02 floor kills any "xê" echo)
    ramp = int(0.08 * SR)
    duck_env = np.ones(s_fix1 - s_fix0, dtype=np.float32) * 0.02
    duck_env[:ramp] = np.linspace(1.0, 0.02, ramp, dtype=np.float32)
    duck_env[-ramp:] = np.linspace(0.02, 1.0, ramp, dtype=np.float32)
    part1_a[s_fix0:s_fix1] *= duck_env[:, None]
    place_n = min(len(fix_wav), s_fix1 - s_fix0)
    fade_f = min(int(0.03 * SR), place_n // 6)
    fw = fix_wav[:place_n].copy()
    fw[:fade_f] *= np.linspace(0.0, 1.0, fade_f, dtype=np.float32)[:, None]
    fw[-fade_f:] *= np.linspace(1.0, 0.0, fade_f, dtype=np.float32)[:, None]
    part1_a[s_fix0 : s_fix0 + place_n] += fw * 0.96

    # Build Vault chapter stereo audio
    vault_a = _synth_pad_stereo(n_vault_audio)
    vault_a[pad_pre : pad_pre + len(va_wav)] += va_wav * 0.94
    b0 = n_vault_a_audio
    vault_a[b0 : b0 + len(vb_wav)] += vb_wav * 0.94

    part2_a = orig_audio[splice_s:].copy()
    # Gentle 40ms seam fade on part1 tail / part2 head
    seam = int(0.04 * SR)
    part1_a[-seam:] *= np.linspace(1.0, 0.0, seam, dtype=np.float32)[:, None]
    part2_a[:seam] *= np.linspace(0.0, 1.0, seam, dtype=np.float32)[:, None]

    full_audio = np.concatenate([part1_a, vault_a, part2_a], axis=0)
    full_audio_wav = tmp / "full_audio.wav"
    _write_wav(full_audio_wav, full_audio)

    # 4. Prepare logo overlays, seamless full-width intro band, and clean 165.0s dot plate for ending
    logo_intro = _load_logo(980)
    logo_end = _load_logo(1040)
    # Full-width vertical feathered band eliminates corner seams & hides lower edge of old wordmark
    mask_intro = _feathered_dark_mask(0, 250, W, 675, feather=24)

    cap_plate = cv2.VideoCapture(str(SRC_VIDEO))
    cap_plate.set(cv2.CAP_PROP_POS_FRAMES, int(round(165.0 * FPS)))
    ok_p, bgr_p = cap_plate.read()
    cap_plate.release()
    if not ok_p:
        raise RuntimeError("Could not capture clean 165.0s ending plate")
    end_plate_rgb = cv2.cvtColor(bgr_p, cv2.COLOR_BGR2RGB).astype(np.float32)

    # Render clean Vault frames
    print("Dang ve hoi moi Kho Ky Nang & Toa Do Vang...", flush=True)
    vault_frames = _render_vault_chapter(n_vault_frames, split_frame)

    # 5. Stream original video frame-by-frame, patching Intro + splicing Vault + patching Ending
    silent_mp4 = tmp / "upgraded_silent.mp4"
    cap = cv2.VideoCapture(str(SRC_VIDEO))
    splice_frame = int(round(splice_sec * FPS))
    obs_arr = np.array(OBS, dtype=np.float32)

    # Pre-render ending text layer (transparent RGBA) — ZERO "VNPT - đề 5"!
    end_txt_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    edr = ImageDraw.Draw(end_txt_layer)
    t_str = "Tay nghề ở lại."
    tw = edr.textbbox((0, 0), t_str, font=F_TAGLINE)[2]
    edr.text(((W - tw) // 2, 668), t_str, fill=(244, 246, 250, 255), font=F_TAGLINE)
    c_str = "Giọng đọc được tạo bằng AI  ·  Hình ảnh robot: mô phỏng MuJoCo của dự án"
    cw = edr.textbbox((0, 0), c_str, font=F_CREDIT)[2]
    edr.text(((W - cw) // 2, 848), c_str, fill=(138, 146, 162, 235), font=F_CREDIT)

    print("Dang ghep video 1080p @ 24fps...", flush=True)
    f_idx = 0
    written = 0
    with imageio.get_writer(str(silent_mp4), fps=FPS, codec="libx264", quality=8, macro_block_size=8) as writer:
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            t = f_idx / FPS

            # Splice Vault chapter right at splice_frame
            if f_idx == splice_frame:
                for vf in vault_frames:
                    writer.append_data(vf)
                    written += 1

            # Patch Intro Logo Reveal (27.70s .. 31.72s)
            if 27.70 <= t <= 31.72:
                op = min(_smoothstep(27.70, 28.50, t), 1.0 - _smoothstep(31.42, 31.72, t))
                m_op = min(_smoothstep(27.62, 27.86, t), 1.0 - _smoothstep(31.46, 31.72, t))
                base = rgb.astype(np.float32) * (1.0 - mask_intro * m_op) + obs_arr * (mask_intro * m_op)
                rgb = _composite_rgba(np.clip(base, 0, 255).astype(np.uint8), logo_intro, W // 2, 465, opacity=op)

            # Patch Ending Brand Card (165.05s .. 173.50s) BEFORE old "V" appears — ZERO flash, ZERO ghost text, ZERO "VNPT - đề 5"!
            elif t >= 165.05:
                blend_plate = _smoothstep(165.05, 165.40, t)
                bg_dim = 1.0 - 0.68 * _smoothstep(165.65, 166.45, t)
                bg_final_out = 1.0 - _smoothstep(172.00, 173.05, t)
                plate_now = obs_arr + (end_plate_rgb - obs_arr) * (bg_dim * bg_final_out)
                base = rgb.astype(np.float32) * (1.0 - blend_plate) + plate_now * blend_plate
                logo_op = _smoothstep(165.90, 166.70, t)
                txt_op = min(_smoothstep(166.25, 167.05, t), 1.0 - _smoothstep(172.00, 172.65, t))
                end_logo_dim = 0.28 + 0.72 * (1.0 - _smoothstep(172.30, 173.45, t))
                rgb = _composite_rgba(np.clip(base, 0, 255).astype(np.uint8), logo_end, W // 2, 460, opacity=logo_op * end_logo_dim)
                if txt_op > 0.01:
                    rgb = _composite_rgba(rgb, end_txt_layer, W // 2, H // 2, opacity=txt_op)

            writer.append_data(rgb)
            written += 1
            f_idx += 1

    cap.release()
    print(f"Written {written} frames ({written/FPS:.2f}s) -> muxing audio...", flush=True)

    # 6. Mux H.264 yuv420p master (1080p) + compact 720p web copy
    subprocess.run(
        [
            ff, "-y",
            "-i", str(silent_mp4),
            "-i", str(full_audio_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(OUT_MASTER),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"MASTER 1080p: {OUT_MASTER} ({OUT_MASTER.stat().st_size:,} bytes, {_probe_dur(OUT_MASTER):.2f}s)", flush=True)

    OUT_WEB.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ff, "-y", "-i", str(OUT_MASTER),
            "-vf", "scale=1280:720",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "25", "-preset", "medium", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "128k",
            str(OUT_WEB),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"WEB 720p: {OUT_WEB} ({OUT_WEB.stat().st_size:,} bytes, {_probe_dur(OUT_WEB):.2f}s)", flush=True)

    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
