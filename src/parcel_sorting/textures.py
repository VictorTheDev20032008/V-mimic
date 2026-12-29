"""Sinh texture PNG (Pillow) cho kiện hàng, biển khay, thảm, sàn. Có cache tại `outputs/parcel_assets/`.

Giao diện: `ensure_textures() -> dict[tên, đường dẫn PNG]`. Tên tệp chứa mã băm của nội dung cấu hình,
nên sửa `config.py` là texture tự vẽ lại, không cần xoá cache.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import ASSET_DIR, BINS, LOOK, PARCELS, RGB, BinSpec, ParcelSpec

TEXTURE_VERSION = 6
BADGE_COLORS: dict[str, RGB] = {
    "DỄ VỠ": (208, 40, 46),
    "HỎA TỐC": (222, 98, 14),
    "NẶNG": (62, 52, 46),
    "CHUẨN": (34, 98, 72),
}
_FONT_CANDIDATES = {
    True: ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "NotoSans-Bold.ttf"),
    False: ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "NotoSans-Regular.ttf"),
}


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in _FONT_CANDIDATES[bold]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)  # Pillow >= 10.1
    except (TypeError, OSError):
        return ImageFont.load_default()


def _fit_font(draw: ImageDraw.ImageDraw, text: str, max_w: float, max_h: float, bold: bool = True) -> ImageFont.FreeTypeFont:
    size = max(8, int(max_h))
    while size > 8:
        font = _font(size, bold)
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
        if right - left <= max_w and bottom - top <= max_h:
            return font
        size -= 2
    return _font(8, bold)


def _shade(color: RGB, k: float) -> RGB:
    return tuple(max(0, min(255, int(c * k))) for c in color)  # type: ignore[return-value]


def _ink_on(color: RGB) -> RGB:
    luma = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
    return (18, 22, 30) if luma > 140 else (255, 255, 255)


def _carton(color: RGB, w: int, h: int, seed: str) -> Image.Image:
    rng = random.Random(seed)
    img = Image.new("RGB", (w, h), color)
    d = ImageDraw.Draw(img)
    for _ in range(int(w * h / 900)):
        x, y, ln = rng.randrange(w), rng.randrange(h), rng.randrange(8, 34)
        d.line((x, y, x + ln, y), fill=_shade(color, rng.uniform(0.95, 1.05)), width=1)
    img = img.filter(ImageFilter.GaussianBlur(0.7))
    ImageDraw.Draw(img).rectangle((0, 0, w - 1, h - 1), outline=_shade(color, 0.72), width=max(3, w // 110))
    return img


def _tape(img: Image.Image, box: tuple[int, int, int, int]) -> None:
    """Dải băng keo trong mờ."""
    x0, y0, x1, y1 = box
    region = img.crop(box)
    img.paste(Image.blend(region, Image.new("RGB", region.size, (238, 222, 190)), 0.62), (x0, y0))
    d = ImageDraw.Draw(img)
    edge = (206, 186, 150)
    if x1 - x0 > y1 - y0:
        d.line((x0, y0, x1, y0), fill=edge, width=2)
        d.line((x0, y1, x1, y1), fill=edge, width=2)
    else:
        d.line((x0, y0, x0, y1), fill=edge, width=2)
        d.line((x1, y0, x1, y1), fill=edge, width=2)


def _barcode(d: ImageDraw.ImageDraw, box: tuple[int, int, int, int], seed: str) -> None:
    rng = random.Random(seed)
    x, y0, x1, y1 = box
    while x < x1:
        bar = rng.choice((2, 2, 3, 4, 6))
        d.rectangle((x, y0, min(x + bar - 1, x1), y1), fill=(16, 18, 22))
        x += bar + rng.choice((2, 3, 4, 5))


def _center_text(d: ImageDraw.ImageDraw, box: tuple[float, float, float, float], text: str, fill: RGB, bold: bool = True) -> None:
    x0, y0, x1, y1 = box
    font = _fit_font(d, text, x1 - x0, y1 - y0, bold)
    left, top, right, bottom = d.textbbox((0, 0), text, font=font)
    d.text(((x0 + x1 - (right - left)) / 2 - left, (y0 + y1 - (bottom - top)) / 2 - top), text, font=font, fill=fill)


def _parcel_top(p: ParcelSpec) -> Image.Image:
    """Mặt trên: ảnh có phương ngang = cạnh rộng, phương dọc = cạnh dài của kiện."""
    w = 640
    h = int(w * p.size_m[1] / p.size_m[0])
    img = _carton(p.color, w, h, p.id + "top")
    band = int(w * 0.13)
    _tape(img, (0, int(h * 0.03), w, int(h * 0.03) + band // 2))
    _tape(img, (0, h - int(h * 0.03) - band // 2, w, h - int(h * 0.03)))
    _tape(img, ((w - band) // 2, 0, (w + band) // 2, h))  # nét giữa của chữ H
    d = ImageDraw.Draw(img)

    # Tem vận đơn
    lx0, lx1 = int(w * 0.07), int(w * 0.93)
    ly0, ly1 = int(h * 0.15), int(h * 0.60)
    d.rounded_rectangle((lx0 + 5, ly0 + 7, lx1 + 5, ly1 + 7), 12, fill=_shade(p.color, 0.66))
    d.rounded_rectangle((lx0, ly0, lx1, ly1), 12, fill=(250, 250, 247))
    lh = ly1 - ly0
    _center_text(d, (lx0 + 18, ly0 + lh * 0.05, lx0 + (lx1 - lx0) * 0.46, ly0 + lh * 0.50), p.id, (14, 18, 26))
    _center_text(d, (lx0 + (lx1 - lx0) * 0.50, ly0 + lh * 0.08, lx1 - 16, ly0 + lh * 0.27), "V-MIMIC HUB", (92, 100, 114))
    _center_text(d, (lx0 + (lx1 - lx0) * 0.50, ly0 + lh * 0.28, lx1 - 16, ly0 + lh * 0.48), f"{p.mass_kg:.2f} kg", (14, 18, 26))
    d.line((lx0 + 14, ly0 + lh * 0.54, lx1 - 14, ly0 + lh * 0.54), fill=(196, 200, 206), width=3)
    _barcode(d, (lx0 + 34, int(ly0 + lh * 0.60), lx1 - 34, int(ly0 + lh * 0.82)), p.tracking_code)
    _center_text(d, (lx0 + 34, ly0 + lh * 0.84, lx1 - 34, ly0 + lh * 0.96), p.tracking_code, (70, 76, 88))
    if p.note_vi:  # tem nhòe
        smear = img.crop((lx0 + 20, int(ly0 + lh * 0.56), lx1 - 20, ly1 - 4)).filter(ImageFilter.GaussianBlur(9))
        img.paste(smear, (lx0 + 20, int(ly0 + lh * 0.56)))
        d = ImageDraw.Draw(img)

    badge = BADGE_COLORS.get(p.badge, (70, 76, 88))
    by0, by1 = int(h * 0.67), int(h * 0.88)
    d.rounded_rectangle((lx0, by0, lx1, by1), 14, fill=badge, outline=(255, 255, 255), width=6)
    _center_text(d, (lx0 + 24, by0 + 14, lx1 - 24, by1 - 14), p.badge, (255, 255, 255))
    return img


def _parcel_side(p: ParcelSpec, span_m: float) -> Image.Image:
    """Mặt bên: ngang = `span_m`, dọc = chiều cao kiện."""
    w = 640
    h = max(120, int(w * p.size_m[2] / span_m))
    img = _carton(p.color, w, h, f"{p.id}{span_m}")
    band = int(w * 0.13)
    _tape(img, ((w - band) // 2, 0, (w + band) // 2, int(h * 0.34)))
    d = ImageDraw.Draw(img)
    ink = _ink_on(p.color)
    if h >= 260:
        _center_text(d, (w * 0.06, h * 0.40, w * 0.40, h * 0.88), p.id, ink)
        badge = BADGE_COLORS.get(p.badge, (70, 76, 88))
        d.rounded_rectangle((w * 0.45, h * 0.46, w * 0.94, h * 0.82), 12, fill=badge, outline=(255, 255, 255), width=5)
        _center_text(d, (w * 0.48, h * 0.51, w * 0.91, h * 0.77), p.badge, (255, 255, 255))
    else:
        _center_text(d, (w * 0.05, h * 0.18, w * 0.42, h * 0.82), p.id, ink)
    return img


def _bin_sign(b: BinSpec) -> Image.Image:
    w, h = 1240, 360
    img = Image.new("RGB", (w, h), (16, 19, 26))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, h), outline=b.color, width=16)
    d.rectangle((0, 0, 54, h), fill=b.color)
    if b.hazard_rim:
        for x in range(-h, w, 88):
            d.polygon(((x, h), (x + 44, h), (x + 44 + 34, h - 34), (x + 34, h - 34)), fill=(250, 204, 21))
    _center_text(d, (92, 34, w - 40, h * 0.60), b.label_vi, (250, 251, 253))
    _center_text(d, (92, h * 0.64, w - 40, h * 0.86), b.sublabel_vi, tuple(min(255, int(c * 0.55 + 118)) for c in b.color))  # type: ignore[arg-type]
    return img


def _floor() -> Image.Image:
    n = 512
    img = Image.new("RGB", (n, n), LOOK.floor_color)
    d = ImageDraw.Draw(img)
    minor = tuple((a * 2 + b) // 3 for a, b in zip(LOOK.floor_color, LOOK.floor_grid_color))
    for i in range(0, n, n // 4):
        d.line((i, 0, i, n), fill=minor, width=2)
        d.line((0, i, n, i), fill=minor, width=2)
    d.rectangle((0, 0, n - 1, n - 1), outline=LOOK.floor_grid_color, width=3)
    return img


def _mat() -> Image.Image:
    sx, sy = LOOK.pick_mat_size_m
    w = 1100
    h = int(w * sx / sy)
    img = Image.new("RGB", (w, h), LOOK.pick_mat_color)
    d = ImageDraw.Draw(img)
    rib = _shade(LOOK.pick_mat_color, 1.18)
    for y in range(0, h, 15):
        d.line((0, y, w, y), fill=rib, width=3)
    d.rounded_rectangle((14, 14, w - 14, h - 14), 20, outline=(126, 136, 152), width=6)
    d.rectangle((w // 2 - 250, h - 62, w // 2 + 250, h - 18), fill=LOOK.pick_mat_color)
    _center_text(d, (w // 2 - 240, h - 60, w // 2 + 240, h - 22), "VÙNG GẮP", (176, 186, 200))
    return img


def _hazard() -> Image.Image:
    img = Image.new("RGB", (512, 64), (24, 25, 29))
    d = ImageDraw.Draw(img)
    for x in range(-64, 512, 64):
        d.polygon(((x, 64), (x + 32, 64), (x + 96, 0), (x + 64, 0)), fill=(247, 196, 36))
    return img


def _ruler() -> Image.Image:
    w, h = 2048, 64
    img = Image.new("RGB", (w, h), (208, 212, 218))
    d = ImageDraw.Draw(img)
    n = 132  # mỗi vạch 1 cm trên thanh 1.32 m
    for i in range(n + 1):
        x = int(i * (w - 1) / n)
        d.line((x, 0, x, 40 if i % 10 == 0 else 26 if i % 5 == 0 else 15), fill=(30, 34, 42), width=3 if i % 10 == 0 else 2)
    return img


def _estop_plate() -> Image.Image:
    img = Image.new("RGB", (360, 360), (246, 200, 32))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 359, 359), outline=(30, 30, 34), width=12)
    _center_text(d, (30, 292, 330, 340), "DỪNG KHẨN", (24, 24, 28))
    return img


def ensure_textures(asset_dir: Path = ASSET_DIR) -> dict[str, Path]:
    key = json.dumps([TEXTURE_VERSION, [asdict(p) for p in PARCELS], [asdict(b) for b in BINS], asdict(LOOK)], sort_keys=True, default=str)
    tag = hashlib.sha256(key.encode("utf-8")).hexdigest()[:10]
    out_dir = asset_dir / tag
    painters = {"floor": _floor, "mat": _mat, "hazard": _hazard, "ruler": _ruler, "estop": _estop_plate}
    for b in BINS:
        painters[f"sign_{b.id}"] = lambda b=b: _bin_sign(b)
    for p in PARCELS:
        painters[f"{p.id}_top"] = lambda p=p: _parcel_top(p)
        painters[f"{p.id}_front"] = lambda p=p: _parcel_side(p, p.size_m[0])
        painters[f"{p.id}_side"] = lambda p=p: _parcel_side(p, p.size_m[1])
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for name, paint in painters.items():
        path = out_dir / f"{name}.png"
        if not path.exists():
            img = paint()
            tmp = path.with_name(f".{name}.{random.getrandbits(32):08x}.png")
            img.save(tmp)
            tmp.replace(path)
        paths[name] = path
    return paths
