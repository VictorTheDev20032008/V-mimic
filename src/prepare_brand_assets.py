"""
Tạo bộ logo chính thức V-Mimic (sạch watermark) từ ảnh gốc do đội cung cấp.
Xuất 4 biến thể vào cả `proposal_round1/brand/` và `web_showcase/assets/brand/`:
  - `v_mimic_logo_dark.png`: nền tối đồng nhất #090B10 (RGB)
  - `v_mimic_logo_transparent.png`: nền trong suốt RGBA (cho slide tối & video)
  - `v_mimic_logo_light.png`: chữ navy #0F172A + điểm vàng #D97706, nền trong suốt (cho nền sáng/web)
  - `v_mimic_logo_bw.png`: thuần trắng đen #000000 trên #FFFFFF (cho tài liệu Word B&W)
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC_DEFAULT = Path(
    r"C:\Users\DINH PHU\.gemini\antigravity\brain\595dc85f-1b05-4485-8cf4-dd9541c11625\.user_uploaded\media_1798197285773_7233d84a.jpg"
)
OUT_DIRS = [ROOT / "proposal_round1" / "brand", ROOT / "web_showcase" / "assets" / "brand"]


def build_logos(src_path: Path = SRC_DEFAULT) -> None:
    if not src_path.exists():
        raise FileNotFoundError(src_path)

    bgr = cv2.imread(str(src_path))
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    h, w = rgb.shape[:2]

    # Sample clean background color from top corners
    bg = np.median(
        np.concatenate([rgb[:30, :30].reshape(-1, 3), rgb[:30, -30:].reshape(-1, 3)], axis=0),
        axis=0,
    )

    # 1. Remove Gemini sparkle watermark in bottom-right corner cleanly
    rgb[max(0, int(h * 0.74)) :, max(0, int(w * 0.81)) :] = bg

    # Measure perceptual brightness above background
    diff = np.maximum(0.0, rgb - bg)
    lum = 0.299 * diff[:, :, 0] + 0.587 * diff[:, :, 1] + 0.114 * diff[:, :, 2]
    max_ch = diff.max(axis=2)

    # Find tight bounding box around icon + wordmark
    mask_content = max_ch > 24.0
    ys, xs = np.where(mask_content)
    pad_x, pad_y = 26, 22
    x0 = max(0, int(xs.min()) - pad_x)
    x1 = min(w, int(xs.max()) + pad_x)
    y0 = max(0, int(ys.min()) - pad_y)
    y1 = min(h, int(ys.max()) + pad_y)

    rgb_c = rgb[y0:y1, x0:x1]
    lum_c = lum[y0:y1, x0:x1]
    max_c = max_ch[y0:y1, x0:x1]

    # Upscale 2x using high-quality Lanczos for crisp video & 300 DPI slides
    ch_h, ch_w = rgb_c.shape[:2]
    tw, th = ch_w * 2, ch_h * 2
    rgb_u = np.asarray(
        Image.fromarray(np.clip(rgb_c, 0, 255).astype(np.uint8)).resize((tw, th), Image.Resampling.LANCZOS)
        .filter(ImageFilter.UnsharpMask(radius=1.0, percent=70, threshold=3)),
        dtype=np.float32,
    )

    diff_u = np.maximum(0.0, rgb_u - bg)
    max_u = diff_u.max(axis=2)

    # Detect warm amber glow pixels (R significantly above B)
    warmth = np.clip((rgb_u[:, :, 0] - rgb_u[:, :, 2]) / 90.0, 0.0, 1.0)

    # Alpha extraction: smooth ramp from bg noise (<14) to crisp foreground (>42)
    alpha = np.clip((max_u - 13.0) / 48.0, 0.0, 1.0)
    # Keep soft amber halo smooth while keeping white edges crisp
    alpha_glow = np.clip((max_u - 6.0) / 95.0, 0.0, 1.0)
    alpha_final = np.where(warmth > 0.35, np.maximum(alpha, alpha_glow * 0.92), alpha)

    # De-multiply background color from foreground so zero dark halo appears
    safe_a = np.maximum(alpha_final[:, :, None], 0.08)
    fg_rgb = np.clip((rgb_u - bg * (1.0 - alpha_final[:, :, None])) / safe_a, 0.0, 255.0)
    # Push very bright neutral pixels slightly cleaner white
    neutral_hi = (warmth < 0.18) & (alpha_final > 0.72)
    fg_rgb[neutral_hi] = np.clip(fg_rgb[neutral_hi] * 1.06, 0, 255)

    rgba_trans = np.dstack([fg_rgb, alpha_final * 255.0]).astype(np.uint8)

    # Dark obsidian solid version (#090B10)
    obs = np.array([9.0, 11.0, 16.0], dtype=np.float32)
    dark_comp = fg_rgb * alpha_final[:, :, None] + obs * (1.0 - alpha_final[:, :, None])
    dark_pad = Image.new("RGB", (tw + 80, th + 64), (9, 11, 16))
    dark_pad.paste(Image.fromarray(np.clip(dark_comp, 0, 255).astype(np.uint8)), (40, 32))

    # Light background version: white strokes -> #0F172A, amber dots -> pure #F59E0B..#D97706 (zero gray halo!)
    navy = np.array([15.0, 23.0, 42.0], dtype=np.float32)
    amber_deep = np.array([217.0, 119.0, 6.0], dtype=np.float32)
    amber_core = np.array([251.0, 191.0, 36.0], dtype=np.float32)
    rb_diff = rgb_u[:, :, 0] - rgb_u[:, :, 2]
    is_amber_zone = rb_diff > 14.0
    # Solid crisp amber dot cores (kill outer gray smoky JPEG halo cleanly)
    amber_a = np.clip((rb_diff - 55.0) / 55.0, 0.0, 1.0)
    # Soft warm-tinted alpha instead of gray
    amber_a = np.where(amber_a > 0.0, np.clip(amber_a * 1.15, 0.0, 1.0), 0.0)
    stroke_a = np.clip((max_u - 28.0) / 60.0, 0.0, 1.0)
    # Where amber sits, blend amber over navy cleanly without smoky haze
    core_t = np.clip((rb_diff - 110.0) / 110.0, 0.0, 1.0)[:, :, None]
    amber_rgb = amber_deep * (1.0 - core_t) + amber_core * core_t
    # For pixels clearly inside the amber dot region, draw amber; elsewhere draw crisp navy
    amber_mix = np.clip((rb_diff - 22.0) / 48.0, 0.0, 1.0)[:, :, None]
    light_rgb = navy * (1.0 - amber_mix) + amber_rgb * amber_mix
    # Clean alpha: keep sharp navy strokes (where not hazy amber) + sharp amber dots
    amber_haze = is_amber_zone & (max_u < 165.0) & (rb_diff < 90.0)
    light_a = np.where(rb_diff > 45.0, np.clip((rb_diff - 45.0) / 65.0, 0.0, 1.0), np.where(amber_haze, 0.0, stroke_a))
    rgba_light = np.dstack([np.clip(light_rgb, 0, 255), np.clip(light_a, 0.0, 1.0) * 255.0]).astype(np.uint8)

    # Dark transparent version: de-halo dark gray around amber by forcing warm hue into glow pixels
    trans_rgb = fg_rgb.copy()
    glow_px = (rb_diff > 18.0) & (alpha_final < 0.90)
    trans_rgb[glow_px] = np.clip(
        amber_deep * 0.5 + amber_core * 0.5, 0, 255
    )
    rgba_trans = np.dstack([np.clip(trans_rgb, 0, 255), alpha_final * 255.0]).astype(np.uint8)

    # Pure B&W grayscale (black ink on white bg, 1-channel 'L')
    bw_a = np.clip((max_u - 22.0) / 60.0, 0.0, 1.0)
    bw_gray = np.clip(255.0 * (1.0 - bw_a), 0, 255).astype(np.uint8)
    bw_pad = Image.new("L", (tw + 60, th + 48), 255)
    bw_pad.paste(Image.fromarray(bw_gray, mode="L"), (30, 24))

    for out_dir in OUT_DIRS:
        out_dir.mkdir(parents=True, exist_ok=True)
        dark_pad.save(out_dir / "v_mimic_logo_dark.png")
        Image.fromarray(rgba_trans, mode="RGBA").save(out_dir / "v_mimic_logo_transparent.png")
        Image.fromarray(rgba_light, mode="RGBA").save(out_dir / "v_mimic_logo_light.png")
        bw_pad.save(out_dir / "v_mimic_logo_bw.png")
        print(f"Saved 4 brand logos to {out_dir} (crop={ch_w}x{ch_h} -> {tw}x{th}, bg_sampled={bg.round(1).tolist()})")


if __name__ == "__main__":
    build_logos()
