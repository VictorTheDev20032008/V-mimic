"""
Xuất bộ 12 slide tối giản, trực quan, thuần tiếng Việt cho Vòng 1 (16:9):
  `proposal_round1/Slide_V-Mimic_Studio_VNPT_AI_2026.pptx`

Phong cách: VNPT Deep-Blue Keynote (ít chữ, số liệu lớn, hình thật từ mô phỏng MuJoCo).
Nguồn dữ liệu duy nhất:
  - Tên đội, trưởng nhóm, link và bảng thành viên: đọc từ `proposal_round1/proposal_v_mimic_full.md`.
  - Số đo hai chiều: đọc từ `outputs/v10_1_benchmarks/two_way_results.json`.
  - Ảnh mô phỏng: `proposal_round1/figures_color/station_*.png` & `docs/parcel_sorting/previews/three_quarter.png`.

Chạy bằng: .\\.venv\\Scripts\\python.exe src\\export_pitch_pptx.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "proposal_round1" / "figures_color"
GEN_DIR = FIG_DIR / "_slide_gen"
PROPOSAL_MD = ROOT / "proposal_round1" / "proposal_v_mimic_full.md"
TWO_WAY_JSON = ROOT / "outputs" / "v10_1_benchmarks" / "two_way_results.json"
PANDA_PREVIEW = ROOT / "docs" / "parcel_sorting" / "previews" / "three_quarter.png"

# Bảng màu VNPT Deep-Blue Keynote
NAVY_DEEP = RGBColor(0x05, 0x0F, 0x2B)
CARD_BG = RGBColor(0x0B, 0x1D, 0x46)
CARD_BG_HI = RGBColor(0x10, 0x2B, 0x66)
CARD_BORDER = RGBColor(0x23, 0x46, 0x8C)
CARD_BORDER_HI = RGBColor(0x38, 0xBD, 0xF8)

VNPT_BLUE = RGBColor(0x1D, 0x4E, 0xD8)
ELECTRIC = RGBColor(0x3B, 0x82, 0xF6)
CYAN = RGBColor(0x38, 0xBD, 0xF8)
MINT = RGBColor(0x34, 0xD3, 0x99)
AMBER = RGBColor(0xFB, 0xBF, 0x24)
CORAL = RGBColor(0xFB, 0x71, 0x85)
RED_STOP = RGBColor(0xEF, 0x44, 0x44)

WHITE = RGBColor(0xFF, 0xFF, 0xFF)
SOFT_TEXT = RGBColor(0xCB, 0xD5, 0xE1)
MUTED = RGBColor(0x94, 0xA3, 0xB8)

FONT = "Segoe UI"
TOTAL_SLIDES = 12


# ---------------------------------------------------------------------------
# Sinh đồ họa & ảnh cắt sạch nền tối cho Slide
# ---------------------------------------------------------------------------


def _generate_slide_assets(res: dict[str, Any]) -> dict[str, Path]:
    """Sinh nền gradient VNPT xanh đậm, ảnh cắt sạch không chữ thừa, và biểu đồ tối giản."""
    GEN_DIR.mkdir(parents=True, exist_ok=True)
    out: dict[str, Path] = {}

    # 1. Nền gradient VNPT Deep-Blue (1920x1080)
    bg_path = GEN_DIR / "bg_vnpt_blue.png"
    w, h = 1920, 1080
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn, yn = xx / w, yy / h
    # Gradient gốc từ xanh navy đậm (#040C24) -> xanh VNPT (#0A2463) ở góc phải
    glow1 = np.exp(-(((xn - 0.82) / 0.48) ** 2 + ((yn - 0.35) / 0.52) ** 2))
    glow2 = np.exp(-(((xn - 0.18) / 0.45) ** 2 + ((yn - 0.88) / 0.45) ** 2))
    r = np.clip(4 + 12 * glow1 + 6 * glow2, 0, 255)
    g = np.clip(12 + 40 * glow1 + 18 * glow2, 0, 255)
    b = np.clip(36 + 98 * glow1 + 48 * glow2, 0, 255)
    arr = np.stack([r, g, b], axis=-1).astype(np.uint8)
    Image.fromarray(arr).save(bg_path, optimize=True)
    out["bg"] = bg_path

    # 2. Cắt sạch 4 khung ảnh từ station_strip.png (loại bỏ 100% dải tiêu đề trắng phía trên & bo góc)
    strip_src = FIG_DIR / "station_strip.png"
    if strip_src.exists():
        with Image.open(strip_src) as im:
            sw, sh = im.size
            g_arr = np.asarray(im.convert("RGB"))
            # Vùng chữ trên nền trắng chỉ có < 20% pixel khác trắng; vùng ảnh 3D có > 85% pixel khác trắng
            non_white_row = (g_arr.mean(axis=2) < 240).mean(axis=1)
            y_indices = np.where(non_white_row > 0.75)[0]
            y0 = int(y_indices[0]) + 4 if len(y_indices) else int(sh * 0.16)
            y1 = int(y_indices[-1]) - 4 if len(y_indices) else int(sh * 0.96)
            sub = g_arr[y0:y1]
            col_dark = (sub.mean(axis=2) < 240).mean(axis=0) > 0.75
            segs: list[tuple[int, int]] = []
            in_seg = False
            s0 = 0
            for ci, flag in enumerate(col_dark):
                if flag and not in_seg:
                    s0 = ci
                    in_seg = True
                elif not flag and in_seg:
                    if ci - s0 > sw // 10:
                        segs.append((s0, ci))
                    in_seg = False
            if in_seg and sw - s0 > sw // 10:
                segs.append((s0, sw))
            for idx, (x0, x1) in enumerate(segs[:4], 1):
                crop = im.crop((x0 + 3, y0, x1 - 3, y1)).convert("RGBA")
                cw, ch = crop.size
                mask = Image.new("L", (cw, ch), 0)
                ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw, ch), radius=18, fill=255)
                crop.putalpha(mask)
                p = GEN_DIR / f"strip_{idx}.png"
                crop.save(p, optimize=True)
                out[f"strip_{idx}"] = p

    # 3. Biểu đồ Waffle 3/40 cho Slide 2
    waffle_path = GEN_DIR / "waffle_3_40.png"
    fig, ax = plt.subplots(figsize=(5.4, 2.3), dpi=240)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")
    for idx in range(40):
        row = 3 - (idx // 10)
        col = idx % 10
        filled = idx < 3
        rect = mpatches.FancyBboxPatch(
            (col * 1.08, row * 1.08),
            0.82,
            0.82,
            boxstyle="round,pad=0.04,rounding_size=0.16",
            facecolor="#FB7185" if filled else "#0F2654",
            edgecolor="#FDA4AF" if filled else "#27498A",
            linewidth=1.6 if filled else 1.1,
        )
        ax.add_patch(rect)
    ax.set_xlim(-0.15, 10.85)
    ax.set_ylim(-0.15, 4.35)
    ax.set_aspect("equal")
    ax.axis("off")
    plt.tight_layout(pad=0.05)
    fig.savefig(waffle_path, transparent=True, dpi=240)
    plt.close(fig)
    out["waffle_3_40"] = waffle_path

    # 4. Biểu đồ cột ngang 2 chiều (Đúng khay vs Đạt sạch < 38 N) cho Slide 7
    chart_path = GEN_DIR / "chart_two_way_dark.png"
    labels = [
        "Tay 7 bậc\n(Camera mô phỏng)",
        "Tay 6 bậc\n(Chuyển giao chéo)",
        "Tay 7 bậc\n(Biết trước vị trí)",
    ]
    keys = ["camera_7dof", "privileged_6dof", "privileged_7dof"]
    ok_vals = [100.0 * res[k]["all_legs"]["ok"] / res[k]["all_legs"]["n"] for k in keys]
    cl_vals = [100.0 * res[k]["all_legs_clean"]["ok"] / res[k]["all_legs_clean"]["n"] for k in keys]
    ok_txt = [f"{res[k]['all_legs']['ok']}/{res[k]['all_legs']['n']} ({v:.1f}%)" for k, v in zip(keys, ok_vals)]
    cl_txt = [f"{res[k]['all_legs_clean']['ok']}/{res[k]['all_legs_clean']['n']} ({v:.1f}%)" for k, v in zip(keys, cl_vals)]

    fig, ax = plt.subplots(figsize=(7.6, 3.85), dpi=260)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")
    y = np.arange(len(labels))
    bar_h = 0.34
    bars1 = ax.barh(y + bar_h / 2 + 0.02, ok_vals, height=bar_h, color="#38BDF8", edgecolor="none", label="Đặt đúng khay (2 chiều)")
    bars2 = ax.barh(y - bar_h / 2 - 0.02, cl_vals, height=bar_h, color="#34D399", edgecolor="none", label="Đạt sạch (lực < 38 N)")

    for b, t in zip(bars1, ok_txt):
        ax.text(b.get_width() + 1.8, b.get_y() + b.get_height() / 2, t, va="center", ha="left", color="#F8FAFC", fontsize=11.5, fontweight="bold", family="Segoe UI")
    for b, t in zip(bars2, cl_txt):
        ax.text(b.get_width() + 1.8, b.get_y() + b.get_height() / 2, t, va="center", ha="left", color="#A7F3D0", fontsize=11, fontweight="bold", family="Segoe UI")

    ax.set_yticks(y)
    ax.set_yticklabels(labels, color="#E2E8F0", fontsize=11.5, fontweight="bold", family="Segoe UI")
    ax.set_xlim(0, 126)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], color="#94A3B8", fontsize=10, family="Segoe UI")
    ax.xaxis.grid(True, color="#1E3A73", linestyle="--", linewidth=0.8, alpha=0.8)
    ax.set_axisbelow(True)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color("#27498A")
    leg = ax.legend(loc="upper center", bbox_to_anchor=(0.45, 1.15), ncol=2, frameon=False, fontsize=11)
    for text in leg.get_texts():
        text.set_color("#E2E8F0")
    plt.tight_layout(pad=0.35)
    fig.savefig(chart_path, transparent=True, dpi=260)
    plt.close(fig)
    out["chart_two_way"] = chart_path

    # 5. Bo góc mượt cho ảnh hero & Panda để gắn vào nền tối sang trọng
    for key, src in [("hero", FIG_DIR / "station_hero.png"), ("panda", PANDA_PREVIEW)]:
        if src.exists():
            with Image.open(src).convert("RGBA") as im:
                rw, rh = im.size
                mask = Image.new("L", (rw, rh), 0)
                draw = ImageDraw.Draw(mask)
                rad = max(18, min(rw, rh) // 24)
                draw.rounded_rectangle((0, 0, rw, rh), radius=rad, fill=255)
                im.putalpha(mask)
                p = GEN_DIR / f"rounded_{key}.png"
                im.save(p, optimize=True)
                out[key] = p

    return out


# ---------------------------------------------------------------------------
# Helpers dựng hình PowerPoint gọn sạch
# ---------------------------------------------------------------------------


def _run(p, text: str, size: float, bold: bool = False, italic: bool = False, color: RGBColor = WHITE):
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    return r


def _rect(slide, x: float, y: float, w: float, h: float, fill_rgb: RGBColor, border_rgb: RGBColor | None = None, border_pt: float = 1.1, rounded: bool = True, radius: float = 0.08):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(st, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_rgb
    if rounded:
        try:
            sh.adjustments[0] = radius
        except Exception:
            pass
    if border_rgb is not None:
        sh.line.color.rgb = border_rgb
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    return sh


def _textbox(slide, x: float, y: float, w: float, h: float, text: str = "", size: float = 15, bold: bool = False, italic: bool = False, color: RGBColor = WHITE, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Pt(2)
    if text:
        p = tf.paragraphs[0]
        p.alignment = align
        _run(p, text, size, bold=bold, italic=italic, color=color)
    return tb


def _add_pic_fit(slide, img_path: Path | None, x: float, y: float, max_w: float, max_h: float) -> None:
    if not img_path or not img_path.exists():
        return
    with Image.open(img_path) as im:
        iw, ih = im.size
    ar = iw / max(1, ih)
    box_ar = max_w / max(0.01, max_h)
    if ar >= box_ar:
        w = max_w
        h = w / ar
    else:
        h = max_h
        w = h * ar
    px = x + (max_w - w) / 2.0
    py = y + (max_h - h) / 2.0
    slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), width=Inches(w), height=Inches(h))


def _new_slide(prs: Presentation, bg_path: Path):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.shapes.add_picture(str(bg_path), Inches(0), Inches(0), width=Inches(13.333), height=Inches(7.5))
    return s


def _add_header(slide, section: str, title: str, page_num: int, subtitle: str = "") -> None:
    # Logo chữ gọn góc trái + nhãn phần + số trang góc phải
    _textbox(slide, 0.65, 0.30, 3.0, 0.32, "V-Mimic", size=12, bold=True, color=CYAN)
    _textbox(slide, 9.2, 0.30, 2.7, 0.32, section, size=11.5, bold=True, color=MUTED, align=PP_ALIGN.RIGHT)
    _textbox(slide, 12.0, 0.30, 0.68, 0.32, f"{page_num:02d}", size=11.5, bold=True, color=CYAN, align=PP_ALIGN.RIGHT)
    _textbox(slide, 0.65, 0.66, 12.0, 0.62, title, size=31, bold=True, color=WHITE)
    if subtitle:
        _textbox(slide, 0.65, 1.28, 12.0, 0.36, subtitle, size=14.5, color=SOFT_TEXT)


def _badge(slide, x: float, y: float, w: float, text: str, bg: RGBColor = CARD_BG_HI, border: RGBColor = CYAN, color: RGBColor = WHITE, size: float = 11.5) -> None:
    _rect(slide, x, y, w, 0.34, bg, border_rgb=border, border_pt=1.0, rounded=True, radius=0.45)
    _textbox(slide, x + 0.08, y + 0.02, w - 0.16, 0.30, text, size=size, bold=True, color=color, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)


def _kpi_card(slide, x: float, y: float, w: float, h: float, value: str, label: str, sub: str = "", accent: RGBColor = CYAN, val_size: float = 44) -> None:
    _rect(slide, x, y, w, h, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.2, rounded=True, radius=0.09)
    _rect(slide, x + 0.22, y + 0.18, 0.55, 0.06, accent, rounded=True, radius=0.5)
    _textbox(slide, x + 0.22, y + 0.34, w - 0.44, 0.92, value, size=val_size, bold=True, color=accent)
    _textbox(slide, x + 0.22, y + 1.26, w - 0.44, 0.55, label, size=15.5, bold=True, color=WHITE)
    if sub:
        _textbox(slide, x + 0.22, y + h - 0.48, w - 0.44, 0.36, sub, size=12, color=MUTED)


def _kpi_row_card(slide, x: float, y: float, w: float, h: float, value: str, label: str, sub: str, accent: RGBColor = CYAN) -> None:
    """Thẻ KPI nằm ngang (số lớn bên trái, tiêu đề & chú thích bên phải) không bao giờ đè chữ."""
    _rect(slide, x, y, w, h, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.2, rounded=True, radius=0.10)
    _rect(slide, x, y + 0.16, 0.08, h - 0.32, accent, rounded=True, radius=0.5)
    _textbox(slide, x + 0.22, y + 0.14, 1.98, h - 0.28, value, size=34, bold=True, color=accent, valign=MSO_ANCHOR.MIDDLE)
    _textbox(slide, x + 2.25, y + 0.22, w - 2.42, 0.48, label, size=15.5, bold=True, color=WHITE)
    _textbox(slide, x + 2.25, y + 0.72, w - 2.42, h - 0.84, sub, size=12.5, color=SOFT_TEXT)


def _team_info() -> dict[str, Any]:
    """Đọc tên đội, trưởng nhóm, link và thành viên từ proposal để slide luôn khớp hồ sơ."""
    txt = PROPOSAL_MD.read_text(encoding="utf-8")

    def _field(label: str) -> str:
        m = re.search(rf"\*\*{re.escape(label)}:\*\*\s*([^|\n]+)", txt)
        return m.group(1).strip() if m else ""

    section = txt[txt.index("## 9."):]
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in section.splitlines() if ln.startswith("|")]
    return {
        "team": _field("Đội thi"),
        "leader": _field("Trưởng nhóm"),
        "url": _field("Trang giới thiệu và video"),
        "members": rows[2:],
    }


def build_deck(out_path: Path, two_way: dict[str, Any], team: dict[str, Any]) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    res = two_way["summary"]
    assets = _generate_slide_assets(res)
    bg = assets["bg"]

    def _n(setup: str, key: str = "all_legs") -> str:
        return f"{res[setup][key]['ok']}/{res[setup][key]['n']}"

    # =========================================================================
    # SLIDE 01 — BÌA (Siêu tối giản, đúng phong cách VNPT Deep-Blue)
    # =========================================================================
    s = _new_slide(prs, bg)
    _textbox(s, 0.72, 0.42, 4.0, 0.35, "V-Mimic", size=16, bold=True, color=CYAN)
    _textbox(s, 7.6, 0.42, 5.05, 0.55, "VNPT AI Hackathon 2026\nTrack 1 · Đề bài 05 Physical AI", size=12.5, color=SOFT_TEXT, align=PP_ALIGN.RIGHT)

    _textbox(s, 0.72, 1.35, 6.2, 2.55, "Dặn robot\nbằng một câu\ntiếng Việt", size=50, bold=True, color=WHITE)

    # Thanh prompt giả lập câu lệnh tiếng Việt
    _rect(s, 0.72, 4.25, 5.85, 0.78, CARD_BG_HI, border_rgb=CYAN, border_pt=1.5, rounded=True, radius=0.5)
    _textbox(s, 1.0, 4.38, 4.7, 0.52, "“Luôn đặt modem vào khay đỏ”", size=18, bold=True, color=WHITE, valign=MSO_ANCHOR.MIDDLE)
    _rect(s, 5.90, 4.37, 0.54, 0.54, CYAN, rounded=True, radius=0.5)
    _textbox(s, 5.90, 4.37, 0.54, 0.54, "↑", size=20, bold=True, color=NAVY_DEEP, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    _textbox(s, 0.72, 5.42, 6.0, 0.42, "Trạm soạn bộ thiết bị Internet VNPT", size=19, bold=True, color=MINT)
    _textbox(s, 0.72, 5.90, 6.0, 0.55, "Dạy một lần · Đổi quy tắc không cần viết code\nNguyên mẫu chạy trong mô phỏng vật lý MuJoCo", size=13.5, color=MUTED)

    # Ảnh 3D trạm robot bên phải
    _rect(s, 7.05, 1.35, 5.62, 5.15, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.3, rounded=True, radius=0.06)
    _add_pic_fit(s, assets.get("hero"), 7.20, 1.50, 5.32, 4.38)
    _badge(s, 7.28, 6.00, 1.65, "● Mô phỏng 3D", bg=NAVY_DEEP, border=CARD_BORDER, color=SOFT_TEXT, size=11)
    _textbox(s, 9.05, 6.02, 3.45, 0.32, "Modem · Nguồn 12V · Cáp · SIM", size=11.5, color=MUTED, align=PP_ALIGN.RIGHT)

    # =========================================================================
    # SLIDE 02 — VẤN ĐỀ (Số liệu cực lớn + Waffle 3/40 trực quan)
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "Vấn đề", "Đổi gói cước là đổi bộ thiết bị", 2, "Món đồ giữ nguyên, nhưng cách chia khay đổi liên tục theo khuyến mãi.")

    # 3 thẻ gói mới gọn gàng phía trên bên trái
    for i, (ico, name) in enumerate([("📶", "Wi-Fi 7"), ("📺", "MyTV"), ("📷", "Camera AI")]):
        x = 0.65 + i * 2.02
        _rect(s, x, 1.92, 1.86, 1.18, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.1, rounded=True, radius=0.14)
        _textbox(s, x, 2.04, 1.86, 0.45, ico, size=22, align=PP_ALIGN.CENTER)
        _textbox(s, x, 2.55, 1.86, 0.40, name, size=15.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    _textbox(s, 0.65, 3.22, 6.0, 0.30, "Gói cước mới 12/2026 · Khi đổi quy tắc, robot lập trình cứng phải gọi kỹ sư sửa code", size=11.5, color=MUTED)

    # Khối KPI đỏ lớn 3/40 + Waffle
    _rect(s, 0.65, 3.68, 6.05, 3.18, CARD_BG, border_rgb=CORAL, border_pt=1.4, rounded=True, radius=0.08)
    _textbox(s, 0.92, 3.88, 2.6, 1.25, "3/40", size=62, bold=True, color=CORAL)
    _add_pic_fit(s, assets.get("waffle_3_40"), 3.55, 4.02, 2.92, 1.35)
    _textbox(s, 0.92, 5.45, 5.5, 0.45, "lượt đặt đúng khay khi robot lặp động tác cũ", size=17, bold=True, color=WHITE)
    _textbox(s, 0.92, 5.98, 5.5, 0.65, "Chỉ cần đồ lệch vị trí vài cm, cách phát lại tọa độ cố định hỏng 92,5% (37/40 lượt).", size=13, color=SOFT_TEXT)

    # Ảnh minh họa bên phải + 3 điểm đau ngắn gọn
    _rect(s, 7.05, 1.92, 5.62, 4.94, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.2, rounded=True, radius=0.07)
    _add_pic_fit(s, assets.get("strip_1") or assets.get("hero"), 7.25, 2.10, 5.22, 3.15)
    for idx, (t, d) in enumerate([
        ("Làm tay:", "dễ nhầm món khi đông khách, đổi ca phải nhắc lại."),
        ("Lập trình cứng:", "mỗi lần đổi khay lại phải thuê kỹ sư chỉnh mã."),
    ]):
        py = 5.42 + idx * 0.62
        tb = _textbox(s, 7.30, py, 5.15, 0.56)
        p = tb.text_frame.paragraphs[0]
        _run(p, t + " ", 14, bold=True, color=AMBER)
        _run(p, d, 14, color=SOFT_TEXT)

    # =========================================================================
    # SLIDE 03 — GIẢI PHÁP & SO SÁNH CẠNH TRANH (Ăn trọn Tiêu chí 3.1 — ít chữ)
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "Giải pháp & Khác biệt", "Khác ở lúc không chắc & khi đổi việc", 3, "Nhân viên đổi việc trong ca · Quản lý khóa kỹ năng đạt chuẩn · Khách hàng nhận đúng bộ thiết bị.")

    # Tiêu đề cột
    col_x = [0.85, 4.15, 6.85, 9.85]
    col_w = [3.10, 2.50, 2.80, 2.65]
    for cx, cw, htxt in zip(col_x[1:], col_w[1:], ["Khi đổi quy tắc", "Khi mơ hồ / mâu thuẫn", "LLM chạm động cơ?"]):
        _textbox(s, cx, 1.88, cw, 0.36, htxt, size=13.5, bold=True, color=MUTED, align=PP_ALIGN.CENTER)

    comp_rows = [
        ("Lập trình cứng", "Thuê kỹ sư sửa mã", "Vẫn chạy sai", "Không", False),
        ("Điều khiển từ xa (Teleop)", "Thu lại toàn bộ mẫu", "Không có sẵn", "Không", False),
        ("LLM ra lệnh trực tiếp", "Đổi bằng lời nói", "Dễ đoán bừa", "Có (rủi ro lực)", False),
        ("V-Mimic (Đề xuất)", "1 câu tiếng Việt", "Bắt buộc dừng & hỏi", "Không · qua Cổng An Toàn", True),
    ]
    for idx, (name, c1, c2, c3, is_us) in enumerate(comp_rows):
        ry = 2.34 + idx * 1.12
        rh = 1.06 if is_us else 0.96
        _rect(
            s,
            0.65,
            ry,
            12.03,
            rh,
            VNPT_BLUE if is_us else CARD_BG,
            border_rgb=CYAN if is_us else CARD_BORDER,
            border_pt=2.0 if is_us else 1.1,
            rounded=True,
            radius=0.14,
        )
        _textbox(s, col_x[0], ry + 0.14, col_w[0], rh - 0.28, name, size=18 if is_us else 16, bold=True, color=WHITE, valign=MSO_ANCHOR.MIDDLE)
        vals = [(c1, WHITE if is_us else SOFT_TEXT), (c2, MINT if is_us else SOFT_TEXT), (c3, MINT if is_us else (CORAL if "Có" in c3 else SOFT_TEXT))]
        for cx, cw, (val, clr) in zip(col_x[1:], col_w[1:], vals):
            _textbox(s, cx, ry + 0.14, cw, rh - 0.28, val, size=16 if is_us else 14.5, bold=is_us, color=clr, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # =========================================================================
    # SLIDE 04 — CÁCH HOẠT ĐỘNG (4 bước thật bằng ảnh MuJoCo cắt sạch)
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "Cách dùng", "Dạy 1 lần · Đổi đích không cần dạy lại", 4, "Robot học vị trí kẹp theo món đồ — không ghi nhớ tọa độ cố định trên bàn.")

    steps4 = [
        ("1", "Bố cục mới", "Modem đặt lệch vị trí cũ", assets.get("strip_1"), CYAN),
        ("2", "Tự nhận & gắp", "Camera RGB-D định vị 1,42 mm", assets.get("strip_2"), CYAN),
        ("3", "Vào khay đỏ", "Đúng bài đã dạy ban đầu", assets.get("strip_3"), MINT),
        ("4", "Sang khay xanh", "Đổi đích bằng 1 câu tiếng Việt", assets.get("strip_4"), ELECTRIC),
    ]
    for i, (num, title, sub, img, acc) in enumerate(steps4):
        x = 0.65 + i * 3.06
        _rect(s, x, 1.95, 2.86, 4.05, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.1, rounded=True, radius=0.08)
        _add_pic_fit(s, img, x + 0.14, 2.10, 2.58, 2.30)
        _rect(s, x + 0.18, 4.58, 0.42, 0.42, acc, rounded=True, radius=0.5)
        _textbox(s, x + 0.18, 4.58, 0.42, 0.42, num, size=15, bold=True, color=NAVY_DEEP, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        _textbox(s, x + 0.72, 4.58, 2.00, 0.42, title, size=16.5, bold=True, color=WHITE, valign=MSO_ANCHOR.MIDDLE)
        _textbox(s, x + 0.18, 5.12, 2.50, 0.70, sub, size=13.5, color=SOFT_TEXT)

    _rect(s, 0.65, 6.26, 12.03, 0.64, CARD_BG_HI, border_rgb=CYAN, border_pt=1.1, rounded=True, radius=0.25)
    _textbox(s, 0.90, 6.32, 11.5, 0.52, "Điểm khác biệt: chỉ cần dạy 1 chiều (bàn → khay đỏ), robot tự chuyển được cả hai chiều đỏ ↔ xanh.", size=15, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # =========================================================================
    # SLIDE 05 — KIẾN TRÚC (Sơ đồ trực quan 1 dòng ngang + Cổng an toàn)
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "Kiến trúc", "Mọi lệnh đều qua một cổng an toàn", 5, "Mô hình ngôn ngữ chỉ đề xuất quy tắc — không bao giờ chạm trực tiếp vào động cơ.")

    # Các khối VNPT ở hàng trên (đứt nét / nhãn Vòng 2)
    vnpt_pills = [
        (0.65, "VNPT SmartVoice", "Nghe tiếng Việt"),
        (3.45, "VNPT LLM (V Swift)", "Hiểu quy tắc JSON"),
        (8.90, "VNPT SmartVision", "Làm mờ mặt · Luật 91/2025"),
    ]
    for x, t, sub in vnpt_pills:
        _rect(s, x, 1.98, 2.55, 0.88, CARD_BG_HI, border_rgb=CYAN, border_pt=1.2, rounded=True, radius=0.20)
        _textbox(s, x + 0.10, 2.06, 2.35, 0.36, t, size=13.5, bold=True, color=CYAN, align=PP_ALIGN.CENTER)
        _textbox(s, x + 0.10, 2.42, 2.35, 0.34, sub, size=11.5, color=SOFT_TEXT, align=PP_ALIGN.CENTER)
        _textbox(s, x + 1.10, 2.86, 0.35, 0.36, "↓", size=18, bold=True, color=CYAN, align=PP_ALIGN.CENTER)

    # Hàng pipeline chính ở giữa
    blocks = [
        (0.65, 2.55, "1. Lời nói & Chỉ tay", "Micro · Webcam A3\nhoặc gõ tiếng Việt", CARD_BG, CARD_BORDER),
        (3.45, 2.55, "2. Hỏi lại & Quy tắc", "Mâu thuẫn → dừng hỏi\nkhông bao giờ đoán", CARD_BG, CARD_BORDER),
        (6.25, 2.40, "3. Kho Kỹ năng", "Kiểm định 5/5 · SHA-256\nXuất LeRobot v2.1", CARD_BG, CARD_BORDER),
    ]
    for x, w, t, sub, bgc, bdc in blocks:
        _rect(s, x, 3.24, w, 1.72, bgc, border_rgb=bdc, border_pt=1.2, rounded=True, radius=0.10)
        _textbox(s, x + 0.14, 3.44, w - 0.28, 0.42, t, size=15.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        _textbox(s, x + 0.14, 3.96, w - 0.28, 0.85, sub, size=13, color=SOFT_TEXT, align=PP_ALIGN.CENTER)

    # Mũi tên nối ngang
    for ax in (3.20, 6.00, 8.66, 11.46):
        _textbox(s, ax - 0.04, 3.88, 0.32, 0.45, "→", size=20, bold=True, color=CYAN, align=PP_ALIGN.CENTER)

    # Khối Cổng an toàn nổi bật
    _rect(s, 8.90, 3.16, 2.55, 1.88, VNPT_BLUE, border_rgb=MINT, border_pt=2.0, rounded=True, radius=0.12)
    _textbox(s, 8.95, 3.30, 2.45, 0.45, "🛡️", size=24, align=PP_ALIGN.CENTER)
    _textbox(s, 8.95, 3.78, 2.45, 0.42, "Cổng An Toàn", size=17.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    _textbox(s, 8.95, 4.22, 2.45, 0.72, "Lực · Vùng làm việc\nVật cản · E-Stop", size=12.5, color=SOFT_TEXT, align=PP_ALIGN.CENTER)

    # Robot đích bên phải
    _rect(s, 11.72, 3.24, 1.00, 1.72, CARD_BG_HI, border_rgb=MINT, border_pt=1.5, rounded=True, radius=0.15)
    _textbox(s, 11.72, 3.65, 1.00, 0.90, "🤖\nRobot", size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

    # Nút dừng khẩn cấp cắt trực tiếp vào Cổng an toàn
    _textbox(s, 9.95, 5.10, 0.45, 0.42, "↑", size=22, bold=True, color=RED_STOP, align=PP_ALIGN.CENTER)
    _rect(s, 9.05, 5.54, 2.25, 0.62, RED_STOP, rounded=True, radius=0.5)
    _textbox(s, 9.05, 5.56, 2.25, 0.58, "DỪNG KHẨN CẤP (0 tick)", size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Chú thích dưới trái
    _textbox(s, 0.65, 5.56, 8.0, 0.85, "Minh bạch nguồn AI: mọi phản hồi đều gắn nhãn LIVE_VNPT · LOCAL_HEURISTIC · MOCK_CONTRACT.\nKhông có khóa API thật thì tự chuyển sang bộ luật nội bộ, không giấu trạng thái dự phòng.", size=13, color=SOFT_TEXT)

    # =========================================================================
    # SLIDE 06 — HỆ SINH THÁI VNPT AI (3 thẻ lớn siêu rõ + ưu tiên #1)
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "Hệ sinh thái VNPT AI", "VNPT AI ưu tiên số 1, sẵn sàng cắm khóa", 6, "Toàn bộ cấu phần nghe – hiểu – bảo vệ hình ảnh đều thiết kế xoay quanh hệ sinh thái VNPT.")

    vnpt_cards = [
        ("🎙️", "VNPT SmartVoice", "Nghe lệnh tiếng Việt trực tiếp tại trạm", "Đã viết kết nối & kiểm thử giả lập.\nKhông bịa câu khi mất kết nối.", CYAN),
        ("🧠", "VNPT LLM (V Swift)", "Đặt ưu tiên số 1 ở chế độ auto", "Trả JSON theo khuôn cố định.\nĐổi quy tắc & điều phối nhiều bước.", MINT),
        ("👁️", "VNPT SmartVision", "Làm mờ khuôn mặt ngay tại biên", "Tuân thủ Luật 91/2025/QH15.\nChỉ lưu tọa độ khớp tay & quy tắc.", ELECTRIC),
    ]
    for i, (ico, title, line1, line2, acc) in enumerate(vnpt_cards):
        x = 0.65 + i * 4.10
        _rect(s, x, 1.98, 3.83, 3.92, CARD_BG, border_rgb=acc, border_pt=1.3, rounded=True, radius=0.08)
        _rect(s, x + 0.25, 2.24, 0.72, 0.72, CARD_BG_HI, border_rgb=acc, border_pt=1.2, rounded=True, radius=0.5)
        _textbox(s, x + 0.25, 2.24, 0.72, 0.72, ico, size=24, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        _textbox(s, x + 0.25, 3.16, 3.35, 0.45, title, size=20, bold=True, color=WHITE)
        _textbox(s, x + 0.25, 3.68, 3.35, 0.65, line1, size=14.5, bold=True, color=acc)
        _textbox(s, x + 0.25, 4.46, 3.35, 1.15, line2, size=13.5, color=SOFT_TEXT)

    _rect(s, 0.65, 6.18, 12.03, 0.72, CARD_BG_HI, border_rgb=AMBER, border_pt=1.2, rounded=True, radius=0.22)
    _textbox(s, 0.90, 6.26, 11.5, 0.56, "Trung thực Vòng 1: Chưa chạy với khóa API thật (chờ BTC cấp ngày 29/12). Đã kiểm chứng hợp đồng HTTP 200/500 và ưu tiên VNPT #1 bằng test tự động.", size=13.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # =========================================================================
    # SLIDE 07 — KẾT QUẢ HAI CHIỀU + TRUNG THỰC KỸ THUẬT
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "Kết quả đo", "Dạy 1 chiều, chạy đúng cả 2 chiều", 7, "Mỗi món dạy 1 lần (bàn → đỏ), sau đó đo 10 bố cục mới: bàn → đỏ → xanh → đỏ.")

    # Cột trái: 2 KPI anh hùng (cân gọn để chừa chỗ thanh trung thực bên dưới)
    _kpi_card(s, 0.65, 1.88, 4.15, 2.08, _n("camera_7dof"), "đặt đúng khay (Camera RGB-D)", "CI 95%: 89,1–97,6% · sai số 1,42 mm", accent=CYAN, val_size=48)
    _kpi_card(s, 0.65, 4.14, 4.15, 2.08, _n("camera_7dof", "all_legs_clean"), "đạt sạch không va chạm (< 38 N)", "Sửa lỗi rơi đồ (4/10 → 11/11) nhờ kẹp 0,35 m/s", accent=MINT, val_size=48)

    # Cột phải: Biểu đồ cột ngang nền tối cực rõ
    _rect(s, 5.05, 1.88, 7.63, 4.34, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.2, rounded=True, radius=0.07)
    _add_pic_fit(s, assets.get("chart_two_way"), 5.18, 1.98, 7.36, 3.65)
    _textbox(s, 5.25, 5.72, 7.20, 0.38, "Đều vượt 94% đúng khay trên tay 7 bậc, tay 6 bậc và camera mô phỏng.", size=13, color=SOFT_TEXT, align=PP_ALIGN.CENTER)

    # Thanh Trung thực kỹ thuật gọn ở đáy (1 dòng sắc nét)
    _rect(s, 0.65, 6.42, 12.03, 0.58, CARD_BG_HI, border_rgb=AMBER, border_pt=1.1, rounded=True, radius=0.28)
    tb_hon = _textbox(s, 0.85, 6.46, 11.63, 0.50, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    ph = tb_hon.text_frame.paragraphs[0]
    _run(ph, "Trung thực giới hạn: ", 12.5, bold=True, color=AMBER)
    _run(ph, "Chưa thử robot thật / người thật · Còn va chạm khi gắp từ bàn (22/40) · ACT-mini (190K tham số) chưa vượt đường chính.", 12.5, color=WHITE)

    # =========================================================================
    # SLIDE 08 — AN TOÀN & HỎI LẠI (ĐÃ SỬA 31/50 → 42/50 & 44/50!)
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "An toàn & Trung thực", "Không chắc thì hỏi · Bấm dừng là dừng", 8, "Tất cả đo độc lập trong mô phỏng MuJoCo — không dùng suy đoán thay cho kiểm chứng.")

    # Khối anh hùng 400/400 E-Stop phía trên
    _rect(s, 0.65, 1.92, 12.03, 1.95, CARD_BG_HI, border_rgb=CORAL, border_pt=1.4, rounded=True, radius=0.09)
    _rect(s, 0.95, 2.48, 0.85, 0.85, RED_STOP, rounded=True, radius=0.5)
    _textbox(s, 0.95, 2.48, 0.85, 0.85, "■", size=28, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    _textbox(s, 2.02, 2.15, 4.4, 1.35, "400/400", size=64, bold=True, color=WHITE)
    _textbox(s, 6.35, 2.28, 6.0, 0.55, "lần bấm dừng khẩn cấp, 0 lệnh lọt qua", size=22, bold=True, color=WHITE)
    _textbox(s, 6.35, 2.92, 6.0, 0.65, "Tín hiệu E-Stop tách khỏi khóa phần mềm giao diện (độ trễ tối đa 0 tick).\nKiểm tra hình thức đủ 7 tính chất an toàn trên toàn bộ 325 trạng thái.", size=13.5, color=SOFT_TEXT)

    # 3 thẻ KPI phía dưới
    _kpi_card(s, 0.65, 4.15, 3.83, 2.55, "24/24", "ca mơ hồ hoặc mâu thuẫn\nđều dừng lại để hỏi", "0 lần tự ý đổi sang khay khác", accent=CYAN, val_size=46)
    _kpi_card(s, 4.75, 4.15, 3.83, 2.55, "42/50", "tự gỡ sự cố bằng camera\n(44/50 khi biết vị trí)", "Các lượt còn lại đều tự dừng an toàn", accent=MINT, val_size=46)
    _kpi_card(s, 8.85, 4.15, 3.83, 2.55, "91/2025", "tuân thủ Luật Bảo vệ\ndữ liệu cá nhân (NĐ 356)", "Làm mờ mặt tại biên · 0 ảnh khách hàng", accent=AMBER, val_size=44)

    # =========================================================================
    # SLIDE 09 — KHIÊN VẬT LÝ ĐA BƯỚC (Mảnh ghép Parcel Sorting tách bạch)
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "Khiên vật lý · Nền tảng Vòng 2", "Khiên vật lý chặn AI khai gian & va chạm", 9, "Kiểm chứng riêng trên cánh tay Franka Panda (MuJoCo) để chuẩn bị ghép vào bài toán gói nhiều món.")

    # Trái: ảnh 3D Panda thật
    _rect(s, 0.65, 1.95, 6.55, 4.82, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.2, rounded=True, radius=0.07)
    _add_pic_fit(s, assets.get("panda"), 0.80, 2.10, 6.25, 3.92)
    _textbox(s, 0.85, 6.18, 6.15, 0.40, "Franka Panda · 6 kiện · 4 khay · E-Stop · Giải IK toàn đường bay ~40 ms", size=12.5, color=SOFT_TEXT, align=PP_ALIGN.CENTER)

    # Phải: 3 KPI nằm ngang cực sắc (số trái, chữ phải — 0 đè chữ)
    _kpi_row_card(s, 7.45, 1.95, 5.23, 1.48, "420/420", "14 kịch bản held-out", "Chuỗi X→B→A, dời vật chồng, né vật cản (seed 9101–9130, bộ luật offline).", accent=CYAN)
    _kpi_row_card(s, 7.45, 3.62, 5.23, 1.48, "0,0 N", "va chạm bàn, khay, vật cản", "Đo trên cả 532 lượt · hàng dễ vỡ K1 đỉnh 14,4 N (ngưỡng 18 N).", accent=MINT)
    _kpi_row_card(s, 7.45, 5.29, 5.23, 1.48, "38/38", "chặn AI tự khai \"đã xong\"", "Physics Gate chỉ công nhận sau khi vật nằm yên đúng chỗ.", accent=AMBER)

    # =========================================================================
    # SLIDE 10 — MVP VÒNG 2 (Đúng trọng tâm: Tạo gói 3 món bằng nói & chỉ tay)
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "MVP Vòng 2 (29/12 – 02/01)", "Tạo gói 3 món bằng nói và chỉ tay", 10, "Nhân viên chỉ từng món trên tấm lót A3 và nói: “Gói Gia đình gồm cái này, cái này, bỏ vào đây”.")

    v2_cards = [
        ("01", "Nói & Chỉ tay A3", "Đã chạy cho từng món\n(92/120 tay 3D, 0 nhầm)", "Vòng 2: nhận nhiều món trong 1 câu\nvà thử trực tiếp trên 5 người thật.", CYAN),
        ("02", "Hợp nhất Khiên 0,0 N", "Bản thử xếp 3 món:\n24/25 đủ gói · 18/24 trả đủ", "Ghép Physics Envelope của Panda\nđể hết rớt nguồn 12V & va chạm.", MINT),
        ("03", "VNPT API & Tiêu chí đạt", "Nối live SmartVoice, LLM,\nSmartVision bằng khóa BTC", "≥ 90% chỉ tay đúng · < 3 giây\n0 chuyển động khi chưa xác nhận.", ELECTRIC),
    ]
    for i, (num, title, now_txt, next_txt, acc) in enumerate(v2_cards):
        x = 0.65 + i * 4.10
        _rect(s, x, 1.95, 3.83, 4.25, CARD_BG, border_rgb=acc, border_pt=1.3, rounded=True, radius=0.08)
        _textbox(s, x + 0.24, 2.15, 1.0, 0.50, num, size=24, bold=True, color=acc)
        _textbox(s, x + 0.24, 2.68, 3.35, 0.45, title, size=19, bold=True, color=WHITE)
        _rect(s, x + 0.24, 3.22, 3.35, 1.15, CARD_BG_HI, border_rgb=CARD_BORDER, border_pt=0.9, rounded=True, radius=0.12)
        _textbox(s, x + 0.36, 3.34, 3.10, 0.95, now_txt, size=13.5, bold=True, color=SOFT_TEXT)
        _textbox(s, x + 0.24, 4.58, 3.35, 1.35, next_txt, size=14, color=WHITE)

    _rect(s, 0.65, 6.42, 12.03, 0.56, CARD_BG_HI, border_rgb=CARD_BORDER_HI, border_pt=1.0, rounded=True, radius=0.30)
    _textbox(s, 0.85, 6.46, 11.63, 0.48, "Lịch 4 ngày: 29/12 Nối VNPT API & tấm lót  →  30/12 Ghép Khiên & gói 3 món  →  31/12 Thử 5 người  →  01–02/01 Đo & nộp sớm", size=12.5, bold=True, color=CYAN, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # =========================================================================
    # SLIDE 11 — QUY MÔ & KINH TẾ (Đồng bộ 100% với Proposal & Hình 6)
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "Thị trường & Kinh tế", "Bắt đầu từ kho gom thiết bị VNPT", 11, "Triển khai tại kho gom cho nhiều quầy giúp đạt điểm hòa vốn nhanh, rồi mở rộng ra kho bưu kiện.")

    # Trái: 2 chỉ số bối cảnh VN 2025-2026 + Điểm khởi đầu hòa vốn
    _rect(s, 0.65, 1.95, 6.20, 4.88, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.2, rounded=True, radius=0.08)

    _rect(s, 0.90, 2.18, 5.70, 1.32, VNPT_BLUE, border_rgb=CYAN, border_pt=1.4, rounded=True, radius=0.10)
    _textbox(s, 1.15, 2.24, 5.20, 0.68, "~8,5 triệu", size=38, bold=True, color=WHITE)
    _textbox(s, 1.15, 2.94, 5.20, 0.44, "thuê bao FTTH VNPT (#1 thị phần · phủ 63 tỉnh · VNPT/SGGP)", size=12.5, color=SOFT_TEXT)

    _rect(s, 0.90, 3.68, 5.70, 1.32, CARD_BG_HI, border_rgb=ELECTRIC, border_pt=1.2, rounded=True, radius=0.10)
    _textbox(s, 1.15, 3.74, 5.20, 0.68, "4,2 tỷ bưu gửi/năm", size=32, bold=True, color=CYAN)
    _textbox(s, 1.15, 4.44, 5.20, 0.44, "tại Việt Nam năm 2025 (+27% · Bộ Công Thương / VECOM)", size=12.5, color=SOFT_TEXT)

    _rect(s, 0.90, 5.18, 5.70, 1.42, CARD_BG, border_rgb=MINT, border_pt=1.5, rounded=True, radius=0.12)
    _textbox(s, 1.15, 5.26, 5.20, 0.38, "Điểm khởi đầu: 1 kho gom VNPT", size=15.5, bold=True, color=MINT)
    _textbox(s, 1.15, 5.66, 5.20, 0.36, "Hòa vốn ~131 bộ/ngày (giả định minh họa)", size=14, bold=True, color=WHITE)
    _textbox(s, 1.15, 6.06, 5.20, 0.34, "Trạm 150 trđ/36th · 3 phút/bộ · hiệu suất 70% · lương tối thiểu +7,2%", size=11, color=MUTED)

    # Phải: 2 thẻ gọn (TAM-SAM-SOM + Mô hình kinh doanh, Mở rộng 5 ngón & Rủi ro)
    _rect(s, 7.15, 1.95, 5.53, 2.30, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.2, rounded=True, radius=0.08)
    _textbox(s, 7.42, 2.12, 5.0, 0.38, "Quy mô thị trường (TAM – SAM – SOM)", size=16.5, bold=True, color=CYAN)
    tb = _textbox(s, 7.42, 2.58, 5.05, 1.56)
    p = tb.text_frame.paragraphs[0]
    _run(p, "• TAM (2026): ", 13.0, bold=True, color=WHITE)
    _run(p, "Cobot 2,3–4,0 tỷ · Physical AI 6,4–42 tỷ USD.", 13.0, color=SOFT_TEXT)
    p2 = tb.text_frame.add_paragraph()
    p2.space_before = Pt(8)
    _run(p2, "• SAM (VN & ASEAN): ", 13.0, bold=True, color=WHITE)
    _run(p2, "~85–120 tr USD/năm · IFR 162/10k.", 13.0, color=SOFT_TEXT)
    p3 = tb.text_frame.add_paragraph()
    p3.space_before = Pt(8)
    _run(p3, "• SOM (24–36 tháng): ", 13.0, bold=True, color=WHITE)
    _run(p3, "20–40 trạm kho VNPT & bưu kiện.", 13.0, color=SOFT_TEXT)

    _rect(s, 7.15, 4.50, 5.53, 2.33, CARD_BG, border_rgb=MINT, border_pt=1.2, rounded=True, radius=0.08)
    _textbox(s, 7.42, 4.66, 5.0, 0.38, "Kinh doanh, Mở rộng & Rủi ro", size=16.5, bold=True, color=MINT)
    tb2 = _textbox(s, 7.42, 5.12, 5.05, 1.58)
    p = tb2.text_frame.paragraphs[0]
    _run(p, "• Thuê bao: ", 13.0, bold=True, color=WHITE)
    _run(p, "3–15 trđ/trạm/tháng + VNPT Cloud/AI.", 13.0, color=SOFT_TEXT)
    p2 = tb2.text_frame.add_paragraph()
    p2.space_before = Pt(8)
    _run(p2, "• Mở rộng: ", 13.0, bold=True, color=WHITE)
    _run(p2, "Kho VNPT → Bưu kiện → Lab 5 ngón (Shadow).", 13.0, color=SOFT_TEXT)
    p3 = tb2.text_frame.add_paragraph()
    p3.space_before = Pt(8)
    _run(p3, "• Rủi ro: ", 13.0, bold=True, color=WHITE)
    _run(p3, "Thử tay thật sau thi · Thay GPL trước khi bán.", 13.0, color=SOFT_TEXT)

    # =========================================================================
    # SLIDE 12 — ĐỘI NGŨ & QUÉT MÃ SHOWCASE
    # =========================================================================
    s = _new_slide(prs, bg)
    _add_header(s, "Đội ngũ & Demo", "Dạy một lần, đổi việc bằng lời nói", 12, "268/268 bài kiểm thử tự động PASS · Sẵn sàng kết nối VNPT AI cho Vòng 2.")

    for i, (role, name, duty) in enumerate(team["members"][:4]):
        x = 0.65 + i * 3.06
        _rect(s, x, 1.98, 2.86, 2.35, CARD_BG, border_rgb=CARD_BORDER, border_pt=1.2, rounded=True, radius=0.08)
        _rect(s, x + 0.20, 2.12, 0.50, 0.06, MINT, rounded=True, radius=0.5)
        _textbox(s, x + 0.18, 2.28, 2.50, 0.52, role, size=14.5, bold=True, color=CYAN)
        _textbox(s, x + 0.18, 2.84, 2.50, 0.50, name, size=15, bold=True, color=WHITE)
        _textbox(s, x + 0.18, 3.38, 2.50, 0.78, duty, size=13, color=SOFT_TEXT)

    _rect(s, 0.65, 4.65, 12.03, 2.20, CARD_BG_HI, border_rgb=CYAN, border_pt=1.4, rounded=True, radius=0.08)
    _textbox(s, 0.98, 4.92, 9.2, 0.55, team["team"], size=24, bold=True, color=WHITE)
    _textbox(s, 0.98, 5.52, 9.2, 0.38, f"Trưởng nhóm: {team['leader']}", size=14.5, color=SOFT_TEXT)
    _textbox(s, 0.98, 5.92, 9.2, 0.38, f"Showcase & Video: {team['url']}", size=14.5, bold=True, color=MINT)
    _textbox(s, 0.98, 6.34, 9.2, 0.34, "Cảm ơn Hội đồng Giám khảo VNPT AI Hackathon 2026!", size=13.5, italic=True, color=MUTED)

    qr = FIG_DIR / "qr_showcase_bw.png"
    if qr.exists():
        _rect(s, 10.76, 4.82, 1.65, 1.85, WHITE, rounded=True, radius=0.08)
        s.shapes.add_picture(str(qr), Inches(10.87), Inches(4.88), width=Inches(1.43))
        _textbox(s, 10.76, 6.34, 1.65, 0.28, "Quét xem Demo", size=10.5, bold=True, color=NAVY_DEEP, align=PP_ALIGN.CENTER)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    print(f"Da xuat 12 slide toi gian VNPT Deep-Blue: {out_path} ({out_path.stat().st_size:,} bytes)")


def main() -> None:
    build_deck(
        ROOT / "proposal_round1" / "Slide_V-Mimic_Studio_VNPT_AI_2026.pptx",
        json.loads(TWO_WAY_JSON.read_text(encoding="utf-8")),
        _team_info(),
    )


if __name__ == "__main__":
    main()
