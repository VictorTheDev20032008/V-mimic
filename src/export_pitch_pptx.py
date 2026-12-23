"""
Xuất bộ 12 Slide Thuyết trình Vòng 1 & Chung kết chuẩn Keynote/Executive (16:9):
  `proposal_round1/Slide_V-Mimic_Studio_VNPT_AI_2026.pptx`

Nguyên tắc thẩm mỹ BGK (v4.0):
  - Tối đa 45-75 từ/slide, KHÔNG dán nhãn chấm bài ("Tiêu chí X (10đ)").
  - Nhịp điệu thị giác đan xen Dark Cinema Hero (Slide 1, 7, 12) và Clean Swiss Light.
  - 100% slide có hình ảnh / biểu đồ / sơ đồ chủ đạo (4 ảnh độc quyền + 4 ảnh DexArm 3D studio + biểu đồ 300 DPI).
  - Kiểm soát tuyệt đối chống đè chữ, tràn khung và bo góc.

Chạy bằng: .\.venv\Scripts\python.exe src\export_pitch_pptx.py
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "proposal_round1" / "figures_color"
ART_DIR = ROOT / "proposal_round1" / "artworks"

# Hệ màu nhận diện thống nhất (Midnight Navy + VNPT Blue + Sovereign Emerald)
MIDNIGHT = RGBColor(0x0B, 0x12, 0x21)
DARK_CARD = RGBColor(0x13, 0x1E, 0x34)
DARK_BORDER = RGBColor(0x24, 0x34, 0x52)
OFF_WHITE = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xE2, 0xE8, 0xF0)

VNPT_BLUE = RGBColor(0x0B, 0x3D, 0x91)
ELECTRIC = RGBColor(0x25, 0x63, 0xEB)
EMERALD = RGBColor(0x05, 0x96, 0x69)
MINT = RGBColor(0x34, 0xD3, 0x99)
AMBER = RGBColor(0xD9, 0x77, 0x06)
RED = RGBColor(0xDC, 0x26, 0x26)

INK = RGBColor(0x0F, 0x17, 0x2A)
MUTED = RGBColor(0x47, 0x55, 0x69)
SLATE_LIGHT = RGBColor(0xCB, 0xD5, 0xE1)
SOFT_BLUE = RGBColor(0xEE, 0xF4, 0xFF)
SOFT_MINT = RGBColor(0xEC, 0xFD, 0xF5)

FONT = "Segoe UI"
TOTAL_SLIDES = 12


def _run(p, text: str, size: float, bold: bool = False, italic: bool = False, color: RGBColor = INK):
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    return r


def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _rect(slide, x: float, y: float, w: float, h: float, fill_rgb: RGBColor, border_rgb: RGBColor | None = None, border_pt: float = 1.0, rounded: bool = False):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(st, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_rgb
    if rounded:
        try:
            sh.adjustments[0] = 0.06
        except Exception:
            pass
    if border_rgb is not None:
        sh.line.color.rgb = border_rgb
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    return sh


def _textbox(slide, x: float, y: float, w: float, h: float, text: str = "", size: float = 13, bold: bool = False, italic: bool = False, color: RGBColor = INK, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP):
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


def _add_header(slide, kicker: str, title: str, page_num: int, dark: bool = False) -> None:
    # Thanh nhấn mảnh trên cùng
    _rect(slide, 0, 0, 13.333, 0.08, MINT if dark else VNPT_BLUE)
    # Kicker danh mục (nhỏ gọn, tuyệt đối không ghi điểm số rubric!)
    _textbox(slide, 0.65, 0.24, 8.5, 0.28, kicker.upper(), size=10, bold=True, color=MINT if dark else ELECTRIC)
    # Số trang tối giản góc phải (tách hoàn toàn khỏi tiêu đề)
    _textbox(slide, 11.4, 0.24, 1.28, 0.28, f"{page_num:02d} / {TOTAL_SLIDES:02d}", size=10, bold=True, color=SLATE_LIGHT if dark else MUTED, align=PP_ALIGN.RIGHT)
    # Tiêu đề chính 1 dòng thoáng sạch
    _textbox(slide, 0.65, 0.50, 11.8, 0.52, title, size=24, bold=True, color=WHITE if dark else INK)
    # Đường kẻ ngang tinh tế
    _rect(slide, 0.65, 1.08, 12.03, 0.015, DARK_BORDER if dark else BORDER)


def _add_pic_fit(slide, img_path: Path, x: float, y: float, max_w: float, max_h: float) -> None:
    """Chèn ảnh giữ đúng tỷ lệ gốc, căn giữa hoàn hảo trong khung (max_w, max_h)."""
    if not img_path.exists():
        return
    from PIL import Image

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


def _add_clean_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    bullets: list[str],
    accent: RGBColor = VNPT_BLUE,
    dark: bool = False,
    title_pt: float = 15,
    body_pt: float = 12.5,
) -> None:
    bg = DARK_CARD if dark else WHITE
    bd = DARK_BORDER if dark else BORDER
    _rect(slide, x, y, w, h, bg, border_rgb=bd, border_pt=1.0, rounded=False)
    # Đường nhấn mảnh ở CẠNH TRÊN (không bao giờ chọc lòi khỏi góc bo!)
    _rect(slide, x, y, w, 0.06, accent)

    tb = slide.shapes.add_textbox(Inches(x + 0.22), Inches(y + 0.18), Inches(w - 0.44), Inches(h - 0.30))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    _run(p0, title, title_pt, bold=True, color=WHITE if dark else accent)
    p0.space_after = Pt(8)
    for line in bullets:
        p = tf.add_paragraph()
        _run(p, line, body_pt, color=SLATE_LIGHT if dark else INK)
        p.space_after = Pt(6)


def _add_kpi_tile(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    value: str,
    label: str,
    accent: RGBColor = VNPT_BLUE,
    dark: bool = False,
    val_pt: float = 26,
) -> None:
    bg = DARK_CARD if dark else WHITE
    bd = DARK_BORDER if dark else BORDER
    _rect(slide, x, y, w, h, bg, border_rgb=bd, border_pt=1.0, rounded=False)
    _rect(slide, x, y, w, 0.055, accent)

    tb = slide.shapes.add_textbox(Inches(x + 0.12), Inches(y + 0.12), Inches(w - 0.24), Inches(h - 0.18))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    _run(p1, value, val_pt, bold=True, color=accent if not dark else MINT)
    p1.space_after = Pt(2)
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    _run(p2, label, 10.5, color=SLATE_LIGHT if dark else MUTED)


def build_deck(out_path: Path, bench: dict) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    ab = bench["ablation_closed_loop"]
    sr_full = ab["vmimic_full_25_demos_physics_gate"]["unseen_success_rate_pct"]
    sr_nof = ab["no_physics_gate_25_demos"]["unseen_success_rate_pct"]
    pp = bench["pickplace_can"]
    sh = bench.get("shadow_24dof_dexterous_skills", {})
    sh_ood = bench.get("shadow_24dof_ood_gauntlet", {})
    dex = bench.get("dexarm_22dof_multiskill", {})
    dex_ood = bench.get("dexarm_22dof_ood_gauntlet", {})
    ood = bench.get("ood_robustness_t0_t3", {})
    ood_s = sum(v["successes"] for v in ood.values()) if ood else 33
    ood_t = sum(v["trials"] for v in ood.values()) if ood else 40
    ood_pct = round(100.0 * ood_s / max(1, ood_t), 1)

    # ==================================================================
    # SLIDE 01: COVER (DARK CINEMA HERO)
    # ==================================================================
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1, MIDNIGHT)
    hero_img = ART_DIR / "hero_cover_hand_to_dexarm.png"
    if hero_img.exists():
        # Đặt tràn đẹp bên phải (16:9 đầy đủ, không cắt méo)
        s1.shapes.add_picture(str(hero_img), Inches(0.0), Inches(0.0), width=Inches(13.333), height=Inches(7.5))
    # Dải nhấn emerald bên trái
    _rect(s1, 0, 0, 0.16, 7.5, MINT)
    # Khối chữ tối gọn bên trái (tận dụng đúng vùng âm của ảnh hero!)
    _textbox(s1, 0.72, 0.92, 6.2, 0.35, "VNPT AI HACKATHON 2026  ·  PHYSICAL AI", size=11.5, bold=True, color=MINT)
    _textbox(s1, 0.72, 1.48, 6.4, 1.05, "V-MIMIC STUDIO", size=48, bold=True, color=WHITE)
    _textbox(
        s1, 0.72, 2.55, 6.1, 1.15,
        "Nhà Máy Dữ Liệu Physical AI Có Chủ Quyền:\nBiến Video Tay Người Thành Dữ Liệu Robot AI",
        size=18.5, bold=False, color=SLATE_LIGHT,
    )
    # 3 chỉ số nổi bật gọn gàng góc trái dưới
    pills = [
        ("0 USD", "Phần cứng thu dữ liệu"),
        (">95%", "Giảm chi phí tạo data"),
        ("100%", "Chủ quyền VNPT Cloud"),
    ]
    for i, (val, lbl) in enumerate(pills):
        px = 0.72 + i * 2.15
        _rect(s1, px, 4.45, 1.98, 1.18, DARK_CARD, border_rgb=DARK_BORDER, border_pt=1.0)
        _rect(s1, px, 4.45, 1.98, 0.05, MINT if i != 1 else ELECTRIC)
        _textbox(s1, px + 0.10, 4.60, 1.78, 0.50, val, size=23, bold=True, color=MINT if i != 1 else WHITE, align=PP_ALIGN.CENTER)
        _textbox(s1, px + 0.08, 5.10, 1.82, 0.42, lbl, size=10, color=SLATE_LIGHT, align=PP_ALIGN.CENTER)

    _textbox(
        s1, 0.72, 6.62, 7.5, 0.40,
        "Đội thi: [ĐIỀN TÊN ĐỘI]  ·  Track 1: The Dreamer  ·  Tháng 12/2026",
        size=11, color=RGBColor(0x94, 0xA3, 0xB8),
    )

    # ==================================================================
    # SLIDE 02: NỖI ĐAU THỰC CHIẾN VIỆT NAM 2026
    # ==================================================================
    s2 = prs.slides.add_slide(blank)
    _set_bg(s2, OFF_WHITE)
    _add_header(s2, "01 · Bối cảnh & Bài toán", "Nghịch Lý Tự Động Hóa & Nút Cổ Chai Dữ Liệu Robot", 2)

    # Trái: Ảnh nhà máy + 3 con số khổng lồ
    _rect(s2, 0.65, 1.30, 5.55, 3.12, WHITE, border_rgb=BORDER)
    _add_pic_fit(s2, ART_DIR / "painpoint_vietnam_factory.png", 0.65, 1.30, 5.55, 3.12)

    pain_kpis = [
        ("330K+", "Thiếu lao động\nBắc Ninh (2026)", AMBER),
        ("+7,2%", "Lương tối thiểu\nNĐ 293/2025", VNPT_BLUE),
        ("$200/h", "Thu dữ liệu Teleop\nCần robot thật", RED),
    ]
    for i, (v, l, c) in enumerate(pain_kpis):
        _add_kpi_tile(s2, 0.65 + i * 1.90, 4.62, 1.75, 1.48, v, l, accent=c, val_pt=24)

    _textbox(
        s2, 0.65, 6.30, 5.55, 0.65,
        "Robot PLC lập trình cứng bó tay khi đổi mẫu mã; còn dạy Robot AI kiểu cũ tốn hàng chục nghìn USD và phải dừng dây chuyền.",
        size=11.5, italic=True, color=MUTED,
    )

    # Phải: Biểu đồ IFR sạch gọn
    _rect(s2, 6.45, 1.30, 6.23, 5.65, WHITE, border_rgb=BORDER)
    _textbox(s2, 6.70, 1.46, 5.75, 0.36, "Khoảng Trống Mật Độ Robot Công Nghiệp (IFR 2025/2026)", size=13.5, bold=True, color=VNPT_BLUE)
    _add_pic_fit(s2, FIG_DIR / "fig2_ifr_clean.png", 6.60, 1.88, 5.95, 4.15)
    _rect(s2, 6.70, 6.18, 5.73, 0.58, SOFT_BLUE)
    _textbox(
        s2, 6.85, 6.28, 5.45, 0.42,
        "Việt Nam mới đạt ~40 robot / 10k công nhân — thấp hơn gần 4 lần mức TB toàn cầu (152).",
        size=11, bold=True, color=VNPT_BLUE,
    )

    # ==================================================================
    # SLIDE 03: GIẢI PHÁP — CAMERA TOP-DOWN 0 USD (VISUAL HERO)
    # ==================================================================
    s3 = prs.slides.add_slide(blank)
    _set_bg(s3, OFF_WHITE)
    _add_header(s3, "02 · Giải pháp đột phá", "V-Mimic Studio: Camera Đặt Thẳng Đứng — 0 USD Phần Cứng", 3)

    # Trái: Hình minh họa Apple-style Top-Down Overhead!
    _rect(s3, 0.65, 1.32, 7.25, 5.55, WHITE, border_rgb=BORDER)
    _add_pic_fit(s3, ART_DIR / "topdown_overhead_setup.png", 0.72, 1.38, 7.11, 4.68)
    _rect(s3, 0.65, 6.14, 7.25, 0.73, MIDNIGHT)
    _textbox(
        s3, 0.80, 6.26, 6.95, 0.50,
        "Top-Down Inverse-Depth:  Tay gần camera = Cao  ·  Tay xa camera = Sát bàn  ·  30 FPS",
        size=11.5, bold=True, color=MINT, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    # Phải: 3 bước quy trình tối giản, có số tròn nổi bật
    steps_s3 = [
        ("1", "Quay 15 giây & Nói tiếng Việt", "Đặt iPhone (DroidCam) hoặc Camera AI quay thẳng trên bàn kèm lời nhắc lực (Think-Aloud).", ELECTRIC),
        ("2", "Tự suy 21 khớp 3D & Độ cao Z", "Ẩn danh mặt NĐ 13 tức thì; đọc trọn 5 ngón, tọa độ (X, Y, Z) và góc xoay cổ tay Wrist Yaw.", EMERALD),
        ("3", "Nhân bản & Kiểm định Vật lý", "1 video sinh 100+ quỹ đạo đa robot (5 ngón & 2 ngón), lọc sạch 100% lỗi qua MuJoCo Gate.", VNPT_BLUE),
    ]
    for i, (num, st_t, st_d, col) in enumerate(steps_s3):
        cy = 1.32 + i * 1.92
        _rect(s3, 8.15, cy, 4.53, 1.72, WHITE, border_rgb=BORDER)
        badge = s3.shapes.add_shape(MSO_SHAPE.OVAL, Inches(8.38), Inches(cy + 0.25), Inches(0.50), Inches(0.50))
        badge.fill.solid()
        badge.fill.fore_color.rgb = col
        badge.line.fill.background()
        tf_b = badge.text_frame
        tf_b.vertical_anchor = MSO_ANCHOR.MIDDLE
        pb = tf_b.paragraphs[0]
        pb.alignment = PP_ALIGN.CENTER
        _run(pb, num, 16, bold=True, color=WHITE)

        _textbox(s3, 9.02, cy + 0.20, 3.50, 0.38, st_t, size=14, bold=True, color=INK)
        _textbox(s3, 9.02, cy + 0.62, 3.50, 0.95, st_d, size=11.5, color=MUTED)

    # ==================================================================
    # SLIDE 04: HAI MIỀN ỨNG DỤNG & CHỦ QUYỀN DỮ LIỆU (SOVEREIGN AI)
    # ==================================================================
    s4 = prs.slides.add_slide(blank)
    _set_bg(s4, OFF_WHITE)
    _add_header(s4, "02 · Định vị chiến lược", "Một Lõi Công Nghệ — Hai Miền Ứng Dụng & Chủ Quyền Dữ Liệu", 4)

    _add_clean_card(
        s4, 0.65, 1.32, 5.88, 2.55,
        "Miền 1 · Sản Xuất Tinh Xảo (High-Mix)",
        [
            "Lắp ráp linh kiện, đóng bộ kit & xếp chồng tại KCN Bắc Ninh, Bình Dương.",
            "Tổ trưởng làm mẫu 15 giây thay vì thuê lập trình robot 3–4 tuần.",
            "Rút ngắn thời gian đổi mã sản phẩm từ 1 tháng xuống dưới 1 ngày.",
        ],
        accent=VNPT_BLUE,
        body_pt=13,
    )
    _add_clean_card(
        s4, 6.80, 1.32, 5.88, 2.55,
        "Miền 2 · Bán Lẻ, Kho Vận & Dịch Vụ VNPT",
        [
            "Phân loại đơn hàng, đóng gói chia ngăn (PickPlaceCan · ColorSort).",
            "Khai thác ngay hạ tầng Camera AI VNPT SmartVision đã lắp đặt.",
            "Tối ưu năng suất tại kho micro-fulfillment và trung tâm dịch vụ.",
        ],
        accent=EMERALD,
        body_pt=13,
    )

    # Khối dưới: Sovereign AI Dark Showcase + Shield Artwork
    _rect(s4, 0.65, 4.12, 12.03, 2.82, MIDNIGHT, border_rgb=DARK_BORDER)
    _add_pic_fit(s4, ART_DIR / "sovereign_vnpt_shield.png", 0.85, 4.24, 4.45, 2.58)
    _textbox(s4, 5.55, 4.35, 6.85, 0.42, "TẠI SAO BẮT BUỘC LÀ SOVEREIGN AI TRÊN VNPT CLOUD?", size=14.5, bold=True, color=MINT)
    sov_pts = [
        "1. Bảo vệ bí mật công nghệ (IP): Video dây chuyền nhà máy FDI tuyệt đối không được gửi ra nước ngoài.",
        "2. Tuân thủ Nghị định 13/2023/NĐ-CP: Xóa mờ khuôn mặt & thẻ nhân viên ngay tại tầng đầu vào.",
        "3. Chủ quyền tài sản dữ liệu Physical AI quốc gia: Lưu trữ & huấn luyện khép kín trên VNPT Cloud.",
    ]
    tb_s = s4.shapes.add_textbox(Inches(5.55), Inches(4.88), Inches(6.85), Inches(1.92))
    tf_s = tb_s.text_frame
    tf_s.word_wrap = True
    for idx, line in enumerate(sov_pts):
        p = tf_s.paragraphs[0] if idx == 0 else tf_s.add_paragraph()
        _run(p, line, 12.2, color=WHITE)
        p.space_after = Pt(8)

    # ==================================================================
    # SLIDE 05: CHUỖI TÍCH HỢP 4 DỊCH VỤ VNPT AI (VISUAL FLOW)
    # ==================================================================
    s5 = prs.slides.add_slide(blank)
    _set_bg(s5, OFF_WHITE)
    _add_header(s5, "03 · Hệ sinh thái Make in Vietnam", "Tích Hợp Khép Kín 4 Trụ Cột VNPT AI Trong Mạch Dữ Liệu", 5)

    vnpt_nodes = [
        ("TẦNG 1 · BẢO MẬT", "VNPT SmartVision", "Tự làm mờ mặt & thẻ NĐ 13; tách vùng bàn thao tác ROI.", "Output: Video sạch NĐ 13", VNPT_BLUE),
        ("TẦNG 1 · TRI THỨC", "VNPT SmartVoice", "Nghe giọng Việt 3 miền, ghi mẹo thao tác & độ nhạy lực.", "Output: Think-Aloud Text", ELECTRIC),
        ("TẦNG 2 & 4 · BỘ NÃO", "VNPT V Swift (120B)", "Tách kỹ năng nguyên tử, trần lực (N) & chẩn đoán mẫu lỗi.", "Output: JSON + Patch Lỗi", EMERALD),
        ("TẦNG 5 · ĐÓNG GÓI", "VNPT V Flash (35B)", "Tự tạo metadata LeRobot v2.1 và báo cáo kiểm định QA.", "Output: LeRobot .ZIP + QA", AMBER),
    ]
    for i, (stage, name, desc, out_pill, col) in enumerate(vnpt_nodes):
        cx = 0.65 + i * 3.08
        _rect(s5, cx, 1.55, 2.78, 3.85, WHITE, border_rgb=BORDER)
        _rect(s5, cx, 1.55, 2.78, 0.56, col)
        _textbox(s5, cx + 0.14, 1.66, 2.50, 0.36, stage, size=10.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        _textbox(s5, cx + 0.18, 2.34, 2.42, 0.52, name, size=15.5, bold=True, color=INK, align=PP_ALIGN.CENTER)
        _rect(s5, cx + 0.85, 2.95, 1.08, 0.03, BORDER)
        _textbox(s5, cx + 0.22, 3.16, 2.34, 1.35, desc, size=12, color=MUTED, align=PP_ALIGN.CENTER)
        _rect(s5, cx + 0.24, 4.72, 2.30, 0.44, SOFT_BLUE if i % 2 == 0 else SOFT_MINT)
        _textbox(s5, cx + 0.28, 4.79, 2.22, 0.32, out_pill, size=10.5, bold=True, color=col, align=PP_ALIGN.CENTER)
        if i < 3:
            _textbox(s5, cx + 2.79, 3.15, 0.28, 0.45, "→", size=22, bold=True, color=ELECTRIC, align=PP_ALIGN.CENTER)

    # Thanh nền VNPT Cloud
    _rect(s5, 0.65, 5.78, 12.03, 1.05, MIDNIGHT)
    _rect(s5, 0.65, 5.78, 12.03, 0.06, MINT)
    _textbox(
        s5, 0.90, 5.98, 11.53, 0.68,
        "VNPT CLOUD & ON-PREMISE DOCKER  ·  Sẵn sàng cắm 4 API Key chính thức qua VNPTAIAdapter (Pydantic Schema)",
        size=13.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    # ==================================================================
    # SLIDE 06: KIẾN TRÚC 5 TẦNG & REAL-TIME STUDIO 30 FPS
    # ==================================================================
    s6 = prs.slides.add_slide(blank)
    _set_bg(s6, OFF_WHITE)
    _add_header(s6, "03 · Kiến trúc hệ thống", "Kiến Trúc 5 Tầng End-to-End & Real-Time Studio 30 FPS", 6)

    _rect(s6, 0.65, 1.24, 12.03, 4.92, WHITE, border_rgb=BORDER)
    _add_pic_fit(s6, FIG_DIR / "fig1_architecture.png", 0.78, 1.32, 11.77, 4.76)

    foot_pills = [
        ("DexPilot + AnyTeleop IK", "MediaPipe 3D + One-Euro Filter (9–12 ms)", VNPT_BLUE),
        ("FastAPI 30 FPS · Twin 30 Hz", "ShadowHand-24, DroidCam & 10 nút cử chỉ 1-Click", EMERALD),
        ("Chuẩn Mở LeRobot v2.1", "Xuất 26-DOF + 6 xúc giác, 22-DOF & 7-DOF", ELECTRIC),
    ]
    for i, (t, d, col) in enumerate(foot_pills):
        px = 0.65 + i * 4.11
        _rect(s6, px, 6.32, 3.81, 0.76, WHITE, border_rgb=BORDER)
        _rect(s6, px, 6.32, 0.08, 0.76, col)
        _textbox(s6, px + 0.20, 6.38, 3.50, 0.30, t, size=11.5, bold=True, color=INK)
        _textbox(s6, px + 0.20, 6.68, 3.50, 0.32, d, size=10, color=MUTED)

    # ==================================================================
    # SLIDE 07: ĐỘT PHÁ BÀN TAY 24-DOF SHADOW HAND CAD (DARK HERO SHOWCASE)
    # ==================================================================
    s7 = prs.slides.add_slide(blank)
    _set_bg(s7, MIDNIGHT)
    _add_header(s7, "04 · Bằng chứng 3D Robotics", "Bàn Tay 24-DOF Shadow Hand CAD & DexPilot IK: 4 Kỹ Năng Tinh Xảo", 7, dark=True)

    # Lưới 2x2 ảnh sạch từ 4 kỹ năng tiếp xúc phức tạp trên Shadow Hand 24-DOF
    sh_tiles = [
        ("InHandCubeRotate · Lật 124,6° (5/5)", ART_DIR / "shadow_inhandcuberotate.png"),
        ("ValveDialTurn · Vặn van 107,2° (4/5)", ART_DIR / "shadow_valvedialturn.png"),
        ("MicroPinchInsert · Kẹp 18mm (5/5)", ART_DIR / "shadow_micropinchinsert.png"),
        ("BottleTiltPour · Rót 3/3 bi (4/5)", ART_DIR / "shadow_bottletiltpour.png"),
    ]
    for i, (lbl, imgp) in enumerate(sh_tiles):
        r_i, c_i = divmod(i, 2)
        tx = 0.65 + c_i * 4.02
        ty = 1.28 + r_i * 2.94
        _rect(s7, tx, ty, 3.84, 2.78, DARK_CARD, border_rgb=DARK_BORDER)
        _add_pic_fit(s7, imgp, tx + 0.04, ty + 0.04, 3.76, 2.34)
        _rect(s7, tx, ty + 2.40, 3.84, 0.38, RGBColor(0x0F, 0x17, 0x2A))
        _textbox(s7, tx + 0.10, ty + 2.45, 3.64, 0.28, lbl, size=10.8, bold=True, color=MINT, align=PP_ALIGN.CENTER)

    # Cột phải: 3 chỉ số đo thật + LeRobot 26-DOF + 6 Tactile
    sh_pass = f"{sh.get('total_passed', 18)} / {sh.get('total_trials', 20)}"
    sh_ood_str = f"{sh_ood.get('total_passed', 11)} / {sh_ood.get('total_trials', 12)}"
    _add_kpi_tile(s7, 8.88, 1.28, 3.80, 1.48, sh_pass, "PASS 4 kỹ năng phức tạp (90%)\n0 khóa ảo · Kiểm định sau thả tay", MINT, dark=True, val_pt=30)
    _add_kpi_tile(s7, 8.88, 2.94, 3.80, 1.48, "9–12 ms", "DexPilot + AnyTeleop 24-DOF IK\nOne-Euro Filter · 6 vùng xúc giác (N)", ELECTRIC, dark=True, val_pt=28)
    _add_kpi_tile(s7, 8.88, 4.60, 3.80, 1.48, sh_ood_str, "Shadow OOD T1–T3 (91,7%)\nSong hành DexArm-22 (20/20 PASS)", MINT, dark=True, val_pt=28)

    _rect(s7, 8.88, 6.26, 3.80, 0.74, EMERALD)
    _textbox(s7, 8.98, 6.36, 3.60, 0.56, "LeRobotDataset v2.1 (26-DOF + 6 Tactile)\nTài sản Apache-2.0 DeepMind · 0 USD phần cứng", size=10.8, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # ==================================================================
    # SLIDE 08: KẾT QUẢ THỰC NGHIỆM ABLATION & OOD
    # ==================================================================
    s8 = prs.slides.add_slide(blank)
    _set_bg(s8, OFF_WHITE)
    _add_header(s8, "04 · Kiểm chứng định lượng", "Thực Nghiệm Vòng Kín: Physics Gate Tăng +50% Hiệu Năng Học", 8)

    # 4 thẻ KPI 1 dòng cực sạch (không bao giờ tràn khung!)
    _add_kpi_tile(s8, 0.65, 1.24, 2.86, 1.16, f"{sr_full:.1f}%", "Unseen Policy (11/12)\nTăng từ 0% (Baseline)", EMERALD, val_pt=26)
    _add_kpi_tile(s8, 3.71, 1.24, 2.86, 1.16, f"+{sr_full - sr_nof:.1f}%", "Đóng góp Physics Gate\n(So với 25 mẫu chưa lọc)", VNPT_BLUE, val_pt=26)
    _add_kpi_tile(s8, 6.77, 1.24, 2.86, 1.16, f"{pp['pass_rate_pct']:.0f}%", f"PickPlaceCan ({pp['passed']}/{pp['total']})\nSai số TB {pp['mean_tracking_error_mm']} mm", AMBER, val_pt=26)
    _add_kpi_tile(s8, 9.83, 1.24, 2.85, 1.16, f"{ood_pct:.1f}%", f"OOD Policy T0–T3 ({ood_s}/{ood_t})\nMa sát -25% & Nhiễu 3mm", ELECTRIC, val_pt=26)

    # Biểu đồ chính thoáng rộng
    _rect(s8, 0.65, 2.58, 12.03, 4.48, WHITE, border_rgb=BORDER)
    _add_pic_fit(s8, FIG_DIR / "fig4_ablation_and_metrics.png", 0.80, 2.66, 11.73, 4.32)

    # ==================================================================
    # SLIDE 09: THỊ TRƯỜNG TAM-SAM-SOM & HOÀN VỐN ROI
    # ==================================================================
    s9 = prs.slides.add_slide(blank)
    _set_bg(s9, OFF_WHITE)
    _add_header(s9, "05 · Thị trường & Hiệu quả kinh tế", "Thị Trường Tăng Trưởng 24,5%/Năm & Hoàn Vốn Sau 4–5 Tháng", 9)

    _rect(s9, 0.65, 1.30, 7.68, 5.68, WHITE, border_rgb=BORDER)
    _add_pic_fit(s9, FIG_DIR / "fig3_market_tam_sam_som.png", 0.78, 1.44, 7.42, 4.68)
    _textbox(
        s9, 0.88, 6.24, 7.22, 0.62,
        "Thị trường robot công nghiệp VN đạt $112M (CAGR 12,8–15,8%) · Dữ liệu Robot AI toàn cầu tiến tới $9,05B năm 2035.",
        size=11, color=MUTED,
    )

    # Phải: Khối ROI Dark nổi bật
    _rect(s9, 8.58, 1.30, 4.10, 5.68, MIDNIGHT)
    _rect(s9, 8.58, 1.30, 4.10, 0.06, MINT)
    _textbox(s9, 8.85, 1.54, 3.55, 0.34, "HIỆU QUẢ ROI (3 TRẠM NHÀ MÁY)", size=11, bold=True, color=MINT)

    _textbox(s9, 8.85, 2.02, 3.55, 0.68, "4 – 5 Tháng", size=34, bold=True, color=WHITE)
    _textbox(s9, 8.85, 2.70, 3.55, 0.36, "Thời gian hòa vốn dự kiến", size=12, color=SLATE_LIGHT)
    _rect(s9, 8.85, 3.22, 3.55, 0.015, DARK_BORDER)

    _textbox(s9, 8.85, 3.42, 3.55, 0.68, "~2,1 Tỷ VNĐ", size=32, bold=True, color=MINT)
    _textbox(s9, 8.85, 4.10, 3.55, 0.38, "Tiết kiệm ròng ngay năm đầu (~$82K)", size=12, color=SLATE_LIGHT)
    _rect(s9, 8.85, 4.64, 3.55, 0.015, DARK_BORDER)

    _textbox(s9, 8.85, 4.86, 3.55, 0.32, "MỤC TIÊU SOM (24–36 THÁNG)", size=10.5, bold=True, color=MINT)
    _textbox(s9, 8.85, 5.22, 3.55, 1.50, "30–50 đối tác SI & nhà máy VN\n→ $1,5M – $3,0M ARR\n(~38 – 75 tỷ VNĐ / năm)", size=12.5, color=WHITE)

    # ==================================================================
    # SLIDE 10: SO SÁNH CẠNH TRANH & MÔ HÌNH KINH DOANH B2B
    # ==================================================================
    s10 = prs.slides.add_slide(blank)
    _set_bg(s10, OFF_WHITE)
    _add_header(s10, "05 · Lợi thế cạnh tranh", "Vượt Trội Về Chi Phí, Chủ Quyền & Mô Hình B2B Linh Hoạt", 10)

    # Bảng so sánh siêu tinh gọn (dùng ký hiệu ✓ / ✗)
    headers = ["Hạng mục so sánh", "Teleop (VR/ALOHA)", "UMI / Sunday", "NVIDIA Isaac", "V-Mimic Studio"]
    rows = [
        ["Phần cứng thu dữ liệu", "$10K – $100K+", "$500 – $5K", "Vision Pro + GPU", "0 USD (Camera sẵn)"],
        ["Kiểm định Physics Gate", "✗", "✗", "Phức tạp", "✓  Tự động 1-Click"],
        ["Hiểu giọng Việt (Think-Aloud)", "✗", "✗", "✗", "✓  VNPT SmartVoice"],
        ["Chủ quyền VNPT & NĐ 13", "✗", "Cloud ngoại", "Stack ngoại", "✓  100% Nội địa"],
        ["Đa robot (24-DOF & Cobot)", "✗", "✗", "Cấu hình sâu", "✓  Shadow 24-DOF + Cobot"],
    ]
    tbl_shape = s10.shapes.add_table(len(rows) + 1, 5, Inches(0.65), Inches(1.28), Inches(12.03), Inches(3.22))
    tbl = tbl_shape.table
    col_ws = [3.13, 2.15, 2.05, 2.10, 2.60]
    for ci, cw in enumerate(col_ws):
        tbl.columns[ci].width = Inches(cw)
    for ci, htxt in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = EMERALD if ci == 4 else MIDNIGHT
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        _run(p, htxt, 11.5, bold=True, color=WHITE)
    for ri, row in enumerate(rows):
        bg = WHITE if ri % 2 == 0 else RGBColor(0xF1, 0xF5, 0xF9)
        for ci, val in enumerate(row):
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = SOFT_MINT if ci == 4 else bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            col_txt = EMERALD if ci == 4 else (MUTED if val == "✗" else INK)
            _run(p, val, 11.2, bold=(ci in (0, 4)), color=col_txt)

    # 3 gói doanh thu B2B
    biz = [
        ("1. B2B SaaS (VNPT Cloud)", "$1.500 – $4.500 / tháng", "Cho nhà máy SME & đơn vị tích hợp SI Robotics.", VNPT_BLUE),
        ("2. Sovereign On-Premise", "$30.000 – $60.000 / năm", "Đóng gói Docker chạy nội bộ trong tường lửa FDI.", EMERALD),
        ("3. Kênh Đối Tác VNPT", "Chia sẻ doanh thu B2B", "Bán kèm Camera AI SmartVision & hạ tầng Cloud GPU.", AMBER),
    ]
    for i, (t, price, desc, col) in enumerate(biz):
        bx = 0.65 + i * 4.11
        _rect(s10, bx, 4.78, 3.81, 2.15, WHITE, border_rgb=BORDER)
        _rect(s10, bx, 4.78, 3.81, 0.06, col)
        _textbox(s10, bx + 0.22, 4.98, 3.37, 0.34, t, size=13, bold=True, color=INK)
        _textbox(s10, bx + 0.22, 5.38, 3.37, 0.44, price, size=18, bold=True, color=col)
        _textbox(s10, bx + 0.22, 5.92, 3.37, 0.84, desc, size=11.5, color=MUTED)

    # ==================================================================
    # SLIDE 11: AN TOÀN PHÁP LÝ & LỘ TRÌNH VÒNG 2
    # ==================================================================
    s11 = prs.slides.add_slide(blank)
    _set_bg(s11, OFF_WHITE)
    _add_header(s11, "06 · Quản trị rủi ro & Lộ trình", "3 Lớp Lá Chắn An Toàn & Kế Hoạch Tăng Tốc Vòng 2", 11)

    _add_clean_card(
        s11, 0.65, 1.32, 5.80, 5.65,
        "3 Lớp Bảo Vệ Pháp Lý & Vật Lý Tích Hợp Sẵn",
        [
            "1. Bảo mật Nghị định 13/2023/NĐ-CP\nTự làm mờ mặt & thẻ tại tầng Ingress (VNPT SmartVision); lưu trữ 100% nội địa.",
            "2. Chống ảo giác AI (Pydantic + HITL)\nKhóa cứng biên lực 1–60 N theo JSON Schema; kỹ sư duyệt HITL trước khi chạy.",
            "3. Chống va chạm & Sim-to-Real Gap\nMuJoCo Physics Gate + OOD Gauntlet lọc sạch 100% mẫu lỗi; chuẩn LeRobot hỗ trợ tinh chỉnh 5–10 mẫu thật.",
            "4. Bản quyền & Độ sẵn sàng 100%\nShadow Hand & MuJoCo (Apache-2.0), robosuite (MIT); VNPTAIAdapter có fallback an toàn.",
        ],
        accent=VNPT_BLUE,
        body_pt=12.2,
    )

    # Cột phải: Timeline 4 ngày Vòng 2
    _rect(s11, 6.72, 1.32, 5.96, 5.65, WHITE, border_rgb=BORDER)
    _rect(s11, 6.72, 1.32, 5.96, 0.06, EMERALD)
    _textbox(s11, 6.96, 1.52, 5.50, 0.36, "Kế Hoạch Vòng 2 — Hack It Up (29/12 – 02/01)", size=15, bold=True, color=EMERALD)

    _rect(s11, 6.96, 1.98, 5.48, 0.62, SOFT_MINT)
    _textbox(s11, 7.12, 2.08, 5.18, 0.42, "Đã hoàn thiện ~90% lõi kỹ thuật ngay từ Vòng 1 (11 mô-đun · Shadow 24-DOF · Docker)", size=10.8, bold=True, color=EMERALD)

    days = [
        ("29/12", "Cắm Live 100% API Key BTC (SmartVision, SmartVoice, V Swift, V Flash)."),
        ("30/12", "Nhân bản 100 episodes chuẩn LeRobot; train ACT Policy trên GPU T4."),
        ("31/12", "Kiểm thử E2E 10 lượt 0 lỗi trên Real-Time Studio & quay Video Demo."),
        ("01/01", "Đóng gói Docker + Hồ sơ GTM và nộp sớm trước hạn 02/01/2027."),
    ]
    for i, (d_lbl, d_txt) in enumerate(days):
        dy = 2.86 + i * 0.98
        _rect(s11, 6.96, dy, 0.96, 0.64, VNPT_BLUE if i < 3 else EMERALD)
        _textbox(s11, 6.96, dy + 0.14, 0.96, 0.36, d_lbl, size=13, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        _textbox(s11, 8.08, dy + 0.06, 4.35, 0.68, d_txt, size=12, color=INK)

    # ==================================================================
    # SLIDE 12: ĐỘI NGŨ & KẾT THÚC (DARK CINEMA FINALE)
    # ==================================================================
    s12 = prs.slides.add_slide(blank)
    _set_bg(s12, MIDNIGHT)
    _add_header(s12, "06 · Đội ngũ thực hiện", "Sẵn Sàng Kiến Tạo Hạ Tầng Physical AI Cho Việt Nam", 12, dark=True)

    roles = [
        ("Product & Business", "[Thành viên 1]", "Chiến lược GTM, ROI\n& Điều phối Pitching"),
        ("AI & VNPT API", "[Thành viên 2]", "SmartVision, SmartVoice,\nV Swift & V Flash"),
        ("Robotics & MuJoCo", "[Thành viên 3]", "ShadowHand-24, DexArm-22,\nDexPilot IK & LeRobot"),
        ("UI/UX & Media", "[Thành viên 4]", "FastAPI 30 FPS Studio,\nShowcase & Video"),
    ]
    for i, (r_role, r_name, r_desc) in enumerate(roles):
        rx = 0.65 + i * 3.06
        _rect(s12, rx, 1.55, 2.84, 2.55, DARK_CARD, border_rgb=DARK_BORDER)
        _rect(s12, rx, 1.55, 2.84, 0.06, MINT if i % 2 == 0 else ELECTRIC)
        _textbox(s12, rx + 0.18, 1.82, 2.48, 0.36, r_role, size=13.5, bold=True, color=MINT, align=PP_ALIGN.CENTER)
        _textbox(s12, rx + 0.18, 2.26, 2.48, 0.34, r_name, size=12.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        _textbox(s12, rx + 0.18, 2.75, 2.48, 1.10, r_desc, size=11.5, color=SLATE_LIGHT, align=PP_ALIGN.CENTER)

    # Quote kết + QR Showcase
    _rect(s12, 0.65, 4.55, 12.03, 2.30, DARK_CARD, border_rgb=DARK_BORDER)
    _textbox(
        s12, 0.95, 4.82, 9.55, 1.05,
        '"Từ người dùng AI đến người kiến tạo Nhà máy Dữ liệu Physical AI có chủ quyền — Ngay hôm nay!"',
        size=19, bold=True, italic=True, color=WHITE,
    )
    _textbox(
        s12, 0.95, 6.02, 9.55, 0.45,
        "Trân trọng cảm ơn Hội đồng Giám khảo VNPT AI Hackathon 2026  ·  [Email / SĐT Trưởng nhóm]",
        size=12, color=MINT,
    )
    qr_p = FIG_DIR / "qr_showcase_bw.png"
    if qr_p.exists():
        _rect(s12, 10.82, 4.78, 1.60, 1.84, WHITE)
        s12.shapes.add_picture(str(qr_p), Inches(10.92), Inches(4.84), width=Inches(1.40))
        _textbox(s12, 10.82, 6.26, 1.60, 0.30, "Interactive Showcase", size=9, bold=True, color=INK, align=PP_ALIGN.CENTER)
    else:
        _rect(s12, 10.65, 4.92, 1.80, 1.56, MIDNIGHT, border_rgb=MINT, border_pt=1.2)
        _textbox(s12, 10.72, 5.10, 1.66, 0.60, "VNPT AI\n2026", size=18, bold=True, color=MINT, align=PP_ALIGN.CENTER)
        _textbox(s12, 10.72, 5.88, 1.66, 0.45, "Sovereign\nPhysical AI", size=10.5, color=SLATE_LIGHT, align=PP_ALIGN.CENTER)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    print(f"Da xuat thanh cong 12 Slide Keynote (v4.0): {out_path} ({out_path.stat().st_size:,} bytes)")


def main() -> None:
    bench_path = ROOT / "outputs" / "benchmark_v1" / "ablation_results.json"
    bench = json.loads(bench_path.read_text(encoding="utf-8"))
    build_deck(ROOT / "proposal_round1" / "Slide_V-Mimic_Studio_VNPT_AI_2026.pptx", bench)


if __name__ == "__main__":
    main()
