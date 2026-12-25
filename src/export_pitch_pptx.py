"""
Xuất bộ 12 slide song ngữ Việt/Anh cho Vòng 1 (16:9) — bản bảo vệ toàn diện:
  `proposal_round1/Slide_V-Mimic_Studio_VNPT_AI_2026.pptx`

Nguồn dữ liệu duy nhất:
  - Tên đội, trưởng nhóm, link và bảng thành viên: `proposal_round1/proposal_v_mimic_full.md`.
  - Số đo hai chiều: `outputs/v10_1_benchmarks/two_way_results.json`.
  - Số đo mở rộng Parcel Sorting: `outputs/parcel_benchmarks/results.json`.
  - Hình: `proposal_round1/figures_color/{station_*,two_way_results,parcel_safety_proof,market_and_scale}.png`.

Chạy bằng: .\\.venv\\Scripts\\python.exe src\\export_pitch_pptx.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "proposal_round1" / "figures_color"
PROPOSAL_MD = ROOT / "proposal_round1" / "proposal_v_mimic_full.md"
TWO_WAY_JSON = ROOT / "outputs" / "v10_1_benchmarks" / "two_way_results.json"
PARCEL_JSON = ROOT / "outputs" / "parcel_benchmarks" / "results.json"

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


def _rect(slide, x: float, y: float, w: float, h: float, fill_rgb: RGBColor, border_rgb: RGBColor | None = None, border_pt: float = 1.0):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_rgb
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


def _add_header(slide, kicker: str, title: str, en: str, page_num: int, dark: bool = False) -> None:
    _rect(slide, 0, 0, 13.333, 0.08, MINT if dark else VNPT_BLUE)
    _textbox(slide, 0.65, 0.20, 9.5, 0.26, kicker.upper(), size=9.5, bold=True, color=MINT if dark else ELECTRIC)
    _textbox(slide, 11.4, 0.20, 1.28, 0.26, f"{page_num:02d} / {TOTAL_SLIDES:02d}", size=9.5, bold=True, color=SLATE_LIGHT if dark else MUTED, align=PP_ALIGN.RIGHT)
    _textbox(slide, 0.65, 0.45, 12.0, 0.48, title, size=23.5, bold=True, color=WHITE if dark else INK)
    _textbox(slide, 0.65, 0.93, 12.0, 0.30, en, size=13, italic=True, color=SLATE_LIGHT if dark else MUTED)
    _rect(slide, 0.65, 1.30, 12.03, 0.015, DARK_BORDER if dark else BORDER)


def _add_pic_fit(slide, img_path: Path, x: float, y: float, max_w: float, max_h: float) -> None:
    if not img_path.exists():
        return
    from PIL import Image

    with Image.open(img_path) as im:
        iw, ih = im.size
    ar = iw / max(1, ih)
    box_ar = max_w / max(0.01, max_h)
    if ar >= box_ar:
        w, h = max_w, max_w / ar
    else:
        h, w = max_h, max_h * ar
    slide.shapes.add_picture(str(img_path), Inches(x + (max_w - w) / 2.0), Inches(y + (max_h - h) / 2.0), width=Inches(w), height=Inches(h))


def _add_bi_card(
    slide, x: float, y: float, w: float, h: float,
    title: str, en_title: str, lines: list[tuple[str, str]],
    accent: RGBColor = VNPT_BLUE, dark: bool = False, body_pt: float = 13.0, title_pt: float = 15.5,
) -> None:
    _rect(slide, x, y, w, h, DARK_CARD if dark else WHITE, border_rgb=DARK_BORDER if dark else BORDER)
    _rect(slide, x, y, w, 0.055, accent)
    tb = _textbox(slide, x + 0.18, y + 0.16, w - 0.36, h - 0.26)
    tf = tb.text_frame
    p = tf.paragraphs[0]
    _run(p, title, title_pt, bold=True, color=WHITE if dark else accent)
    p = tf.add_paragraph()
    _run(p, en_title, 10.5, italic=True, color=SLATE_LIGHT if dark else MUTED)
    p.space_after = Pt(7)
    for vi, en in lines:
        p = tf.add_paragraph()
        _run(p, vi, body_pt, color=WHITE if dark else INK)
        if en:
            p.space_after = Pt(1)
            p = tf.add_paragraph()
            _run(p, en, max(9.5, body_pt - 2.3), italic=True, color=SLATE_LIGHT if dark else MUTED)
        p.space_after = Pt(6)


def _add_kpi_tile(
    slide, x: float, y: float, w: float, h: float,
    value: str, label: str, accent: RGBColor = VNPT_BLUE, dark: bool = False, val_pt: float = 24, lbl_pt: float = 10.8,
) -> None:
    _rect(slide, x, y, w, h, DARK_CARD if dark else WHITE, border_rgb=DARK_BORDER if dark else BORDER)
    _rect(slide, x, y, w, 0.055, accent)
    tb = slide.shapes.add_textbox(Inches(x + 0.10), Inches(y + 0.10), Inches(w - 0.20), Inches(h - 0.16))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    _run(p1, value, val_pt, bold=True, color=accent if not dark else MINT)
    p1.space_after = Pt(2)
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    _run(p2, label, lbl_pt, color=SLATE_LIGHT if dark else MUTED)


def _statement(slide, y: float, vi: str, en: str, dark: bool = False, h: float = 0.80, vi_pt: float = 14.0, en_pt: float = 11.0, x: float = 0.65, w: float = 12.03) -> None:
    _rect(slide, x, y, w, h, DARK_CARD if dark else SOFT_BLUE, border_rgb=DARK_BORDER if dark else BORDER)
    _rect(slide, x, y, 0.07, h, MINT if dark else VNPT_BLUE)
    tb = _textbox(slide, x + 0.24, y, w - 0.36, h, valign=MSO_ANCHOR.MIDDLE)
    p = tb.text_frame.paragraphs[0]
    _run(p, vi, vi_pt, bold=True, color=WHITE if dark else INK)
    p = tb.text_frame.add_paragraph()
    _run(p, en, en_pt, italic=True, color=SLATE_LIGHT if dark else MUTED)


def _table(slide, x: float, y: float, widths: list[float], row_h: float, rows: list[list[tuple[str, str]]], hdr_h: float = 0.50, font_pt: float = 12.0) -> None:
    tbl = slide.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(hdr_h + row_h * (len(rows) - 1))).table
    for c, w in enumerate(widths):
        tbl.columns[c].width = Inches(w)
    for r, row in enumerate(rows):
        tbl.rows[r].height = Inches(row_h if r else hdr_h)
        for c, (vi, en) in enumerate(row):
            cell = tbl.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = VNPT_BLUE if r == 0 else (WHITE if r % 2 else OFF_WHITE)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(0.12)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            p = cell.text_frame.paragraphs[0]
            _run(p, vi, font_pt if r else font_pt + 0.5, bold=(r == 0 or c == 0), color=WHITE if r == 0 else INK)
            if en:
                if r == 0:
                    _run(p, f"  {en}", font_pt - 2.0, italic=True, color=SLATE_LIGHT)
                else:
                    _run(cell.text_frame.add_paragraph(), en, max(9.0, font_pt - 2.2), italic=True, color=MUTED)


def _team_info() -> dict[str, Any]:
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


def _parcel_heldout() -> str:
    data = json.loads(PARCEL_JSON.read_text(encoding="utf-8"))
    rows = [r for r in data["summary"] if r["split"] == "held_out"]
    return f"{sum(r['as_expected'] for r in rows)}/{sum(r['n'] for r in rows)}"


def build_deck(out_path: Path, two_way: dict[str, Any], parcel_str: str, team: dict[str, Any]) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    res = two_way["summary"]

    def _n(setup: str, key: str = "all_legs") -> str:
        return f"{res[setup][key]['ok']}/{res[setup][key]['n']}"

    def _slide(dark: bool = False):
        s = prs.slides.add_slide(blank)
        _set_bg(s, MIDNIGHT if dark else OFF_WHITE)
        return s

    # 1. Bìa (Dark Cinema Hero — Official V-Mimic Brand Lockup)
    s = _slide(dark=True)
    _rect(s, 0, 0, 13.333, 0.08, MINT)
    _textbox(s, 0.72, 0.56, 5.7, 0.30, "VNPT AI HACKATHON 2026  ·  TRACK 1  ·  05 PHYSICAL AI", size=10.5, bold=True, color=MINT)
    _add_pic_fit(s, ROOT / "proposal_round1" / "brand" / "v_mimic_logo_transparent.png", 0.66, 0.96, 4.95, 1.72)
    _textbox(s, 0.72, 2.74, 5.6, 0.96, "Dạy robot một lần,\nđổi việc bằng lời nói", size=24, bold=True, color=WHITE)
    _textbox(s, 0.72, 3.74, 5.6, 0.36, "Tay nghề ở lại.  ·  Teach once, re-task by talking", size=13.5, italic=True, color=RGBColor(245, 178, 56))
    _textbox(s, 0.72, 4.18, 5.6, 0.60, "Từ bàn tay 5 ngón → kho bưu kiện → quầy thiết bị VNPT\nChủ quyền dữ liệu trên VNPT Cloud (Luật 91/2025/QH15)", size=11.5, color=SLATE_LIGHT)
    for i, (val, lbl, col) in enumerate([
        (_n("privileged_7dof"), "2 chiều (7-DOF)\nTwo-way unseen", MINT),
        (parcel_str, "Parcel held-out\n0 unsafe actions", ELECTRIC),
        ("267/267", "Kiểm thử đạt\nPytest verified", MINT),
    ]):
        _add_kpi_tile(s, 0.72 + i * 1.92, 4.94, 1.78, 1.12, val, lbl, accent=col, dark=True, val_pt=20, lbl_pt=9.5)
    _textbox(s, 0.72, 6.42, 5.6, 0.38, team["team"], size=16, bold=True, color=MINT)
    _add_pic_fit(s, FIG_DIR / "station_hero.png", 6.55, 1.10, 6.18, 5.05)
    _textbox(s, 6.55, 6.26, 6.18, 0.30, "Ảnh chụp trực tiếp từ mô phỏng MuJoCo  ·  Captured from MuJoCo simulation", size=10.5, italic=True, color=SLATE_LIGHT, align=PP_ALIGN.CENTER)

    # 2. Vấn đề & Dẫn chứng thị trường VN (2024-2026)
    s = _slide()
    _add_header(s, "Bối cảnh & Vấn đề  ·  Problem & Market Evidence", "Món đồ giữ nguyên, quy tắc đổi liên tục — Áp lực vận hành tăng mạnh", "Items stay fixed while rules change — rising operational pressure in Vietnam", 2)
    cards = [
        ("Làm tay", "Manual work", [("Nhắc lại quy tắc mỗi ca", "Every shift is briefed again"), ("Dễ nhầm món giờ cao điểm", "Mix-ups during peak hours")], AMBER),
        ("Robot lập trình cứng", "Hard-coded PLC", [("Đổi khay phải gọi kỹ sư", "Swapping trays needs an engineer"), ("Thiếu kỹ sư tích hợp tại VN", "Shortage of robotics integrators")], AMBER),
        ("Phát lại thao tác cũ", "Motion replay", [("Vật lệch chỗ là hỏng ngay", "Fails once an item shifts"), ("Mô phỏng đội: 3/40 lượt (7,5%)", "Our simulation: 3/40 (7.5%)")], RED),
    ]
    for i, (t, e, ls, col) in enumerate(cards):
        _add_bi_card(s, 0.65 + i * 4.1, 1.55, 3.83, 2.85, t, e, ls, accent=col, body_pt=13.5)
    _textbox(s, 0.65, 4.62, 12.0, 0.30, "DẪN CHỨNG THỊ TRƯỜNG THỨ CẤP (2024–2026)  ·  VERIFIED SECONDARY SOURCES", size=10, bold=True, color=VNPT_BLUE)
    for i, (v, l, c) in enumerate([
        ("8,5M", "Thuê bao FTTH VNPT\n#1 thị phần · 63 tỉnh", VNPT_BLUE),
        ("4,2 tỷ", "Bưu gửi VN (2025, +27%)\n>90% hàng TMĐT (BCT)", EMERALD),
        ("+7,2%", "Lương tối thiểu vùng 2026\nNĐ 293/2025/NĐ-CP", AMBER),
        ("162/10K", "Mật độ robot toàn cầu (IFR)\nTeleop: $120–340/giờ", ELECTRIC),
    ]):
        _add_kpi_tile(s, 0.65 + i * 3.06, 4.98, 2.85, 1.38, v, l, accent=c, val_pt=25, lbl_pt=10.5)
    _textbox(s, 0.65, 6.56, 12.0, 0.42, "Nguồn: VNPT/SGGP, Bộ Công Thương/VECOM, NĐ 293/2025/NĐ-CP, IFR World Robotics. Đội chưa phỏng vấn nhân viên quầy VNPT — khảo sát nằm đầu lộ trình Vòng 2.", size=10.5, italic=True, color=MUTED)

    # 3. Giải pháp & So sánh cạnh tranh
    s = _slide()
    _add_header(s, "Giải pháp & Khác biệt  ·  Solution & Competition", "Bốn bước không viết code — An toàn nằm ngoài mô hình ngôn ngữ", "Four steps, no code — safety sits outside the language model", 3)
    steps = [
        ("1. Dạy một lần", "Teach once", [("Học theo vật thể & khay, không nhớ tọa độ cứng", "Relative to item & tray, not fixed coordinates")]),
        ("2. Nói quy tắc", "Say the rule", [("“Từ nay modem luôn đặt vào khay xanh”", "“Always put modems in the blue tray”")]),
        ("3. Xác nhận", "Confirm", [("Trái bài đã dạy → hỏi lại, không đoán", "Conflict with demo → asks first")]),
        ("4. Tự kiểm tra", "Self-check", [("Trượt gắp lại; thiếu khay dừng báo lý do", "Re-grasps on slip; halts if unsure")]),
    ]
    for i, (t, e, ls) in enumerate(steps):
        _add_bi_card(s, 0.65 + i * 3.06, 1.50, 2.85, 2.38, t, e, ls, accent=VNPT_BLUE, body_pt=12.5, title_pt=14.5)
    _table(s, 0.65, 4.10, [2.75, 2.15, 2.15, 2.25, 2.73], 0.56, [
        [("So sánh cạnh tranh", "Criterion"), ("Teleop / VR", ""), ("UMI / Sunday", ""), ("NVIDIA Isaac", ""), ("V-Mimic Studio", "")],
        [("Phần cứng thu dữ liệu", "Capture hardware"), ("$10k–$100k+", ""), ("$500–$5k", ""), ("Vision Pro + GPU", ""), ("$0 (camera sẵn có)", "")],
        [("Hỏi lại khi mâu thuẫn", "Conflict abstention"), ("Không / No", ""), ("Không / No", ""), ("Không đảm bảo", ""), ("Bắt buộc (24/24)", "")],
        [("Chủ quyền & Luật VN", "Sovereign compliance"), ("Tự dựng", ""), ("Cloud ngoại", ""), ("Stack ngoại", ""), ("VNPT Cloud + 91/2025", "")],
    ], hdr_h=0.46, font_pt=11.0)
    _textbox(s, 0.65, 6.50, 12.0, 0.40, "Kế thừa nền tảng nghiên cứu: Put-That-There (MIT 1980), GIRAF (CoRL 2023), OKAMI, DexMimicGen. Khác biệt: ghép an toàn cho quầy & kho Việt Nam.", size=10.5, italic=True, color=MUTED)

    # 4. Nguyên mẫu lõi
    s = _slide()
    _add_header(s, "Nguyên mẫu lõi  ·  Core Prototype", "Dạy khay đỏ, robot tự làm được khay xanh", "Taught the red tray, it handles the blue one by itself", 4)
    _add_pic_fit(s, FIG_DIR / "station_strip.png", 0.65, 1.52, 12.03, 3.85)
    _statement(s, 5.56, "Đổi đích chỉ là đổi quy tắc tiếng Việt. Không cần thao tác mẫu mới.", "Changing the target only changes the rule. No new demonstration is needed.")
    _textbox(s, 0.65, 6.54, 12.0, 0.36, "Thao tác mẫu ở trạm hiện do chương trình tạo trong mô phỏng MuJoCo.  ·  Station demos are currently generated in MuJoCo simulation.", size=11, italic=True, color=MUTED)

    # 5. Kiến trúc hệ thống & Kho kỹ năng (Tọa độ Vàng)
    s = _slide()
    _add_header(s, "Kiến trúc & Kho kỹ năng  ·  Architecture & Golden Vault", "Cổng an toàn duy nhất & cơ chế lấy Tọa độ Vàng", "One SafeExecutionBoundary + Golden Trajectory recall (< 2 ms)", 5)
    _add_pic_fit(s, FIG_DIR / "station_architecture.png", 0.65, 1.44, 12.03, 3.00)
    _textbox(s, 0.65, 4.54, 12.0, 0.28, "KHO KỸ NĂNG & TRUY XUẤT TỌA ĐỘ VÀNG  ·  EXPERIENCE VAULT (48-DOF) & PARCEL VAULT (SHA-256)", size=9.8, bold=True, color=VNPT_BLUE)
    vault_cards = [
        ("1. Lưu Kho sau kiểm định", "Store after Physics Gate", [("golden_traj.npz (48-DOF) + chữ ký 16 chiều", "Raw & repaired signatures + EMA CV bias (α = 0,35)")], VNPT_BLUE),
        ("2. Dự đoán < 2 ms/khung", "Live match (24-frame window)", [("L1 + Cosine ≥ 0,80 · Hysteresis 5/5 khung", "Static vs wave lock (sway ≥ 0,25) prevents misreads")], AMBER),
        ("3. Chạy Tọa độ Vàng & SHA-256", "Golden recall & sealed vault", [("load_golden_trajectory() · Parcel RecallBrain", "VERIFIED SHA-256 bundle_digest · LeRobot v2.1")], EMERALD),
    ]
    for i, (t, e, ls, acc) in enumerate(vault_cards):
        _add_bi_card(s, 0.65 + i * 4.10, 4.86, 3.83, 1.56, t, e, ls, accent=acc, body_pt=10.6, title_pt=13.0)
    _statement(s, 6.56, "LLM chỉ xuất JSON cố định, không chạm động cơ — cử chỉ quen gọi thẳng Tọa độ Vàng thay vì bắt chước mơ hồ.", "LLMs output fixed JSON only — known skills recall verified golden trajectories directly.", h=0.68, vi_pt=11.4, en_pt=9.5)

    # 6. Hệ sinh thái VNPT AI (4 Trụ cột) & Chủ quyền dữ liệu
    s = _slide()
    _add_header(s, "Hệ sinh thái VNPT AI  ·  4 Sovereign Pillars", "VNPT AI đảm nhiệm nghe, hiểu, kiểm định & bảo vệ dữ liệu", "VNPT AI handles hearing, reasoning, QA and privacy on domestic cloud", 6)
    _table(s, 0.65, 1.55, [2.75, 4.35, 4.93], 0.88, [
        [("Dịch vụ VNPT AI", "Service"), ("Vai trò trong mạch xử lý", "Role"), ("Trạng thái trung thực hôm nay", "Status today")],
        [("VNPT SmartVoice", "Speech-to-Text"), ("Nghe tiếng Việt tại quầy/kho thành văn bản", "Vietnamese STT for commands & tips"), ("Adapter thử mock; tạm dùng Web Speech trình duyệt", "Connector mock-tested; browser mic stands in")],
        [("VNPT V Swift (120B)", "Multimodal LLM"), ("Hiểu quy tắc, phát hiện phủ định & mâu thuẫn", "Rule JSON + conflict/negation grounding"), ("Bộ luật nội bộ đang chạy; adapter thử mock", "Local fallback runs; adapter mock-tested")],
        [("VNPT V Flash (35B)", "Fast LLM"), ("Sinh metadata LeRobot v2.1 & báo cáo QA", "LeRobot v2.1 metadata & QA reports"), ("Adapter sẵn sàng từ nền v9.0; chưa khóa live", "Adapter ready (v9.0); no live key yet")],
        [("VNPT SmartVision", "Camera AI"), ("Tự làm mờ mặt & bảo vệ hình ảnh nhân viên", "Face/ID blurring at ingress"), ("Bộ làm mờ nội bộ đang chạy; chưa khóa live", "Local blur runs; SmartVision not yet live")],
    ], hdr_h=0.48, font_pt=11.5)
    _statement(s, 5.78, "Mọi phản hồi gắn nhãn LIVE_VNPT / LOCAL_HEURISTIC / MOCK_CONTRACT. Tuân thủ Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP trên VNPT Cloud.", "Every call reports its true source (LIVE / LOCAL / MOCK). Nối API thật của BTC là việc đầu tiên ngày 29/12.", dark=True, h=0.92, vi_pt=13.5, en_pt=10.8)

    # 7. An toàn & Mở rộng đa trạm Parcel Sorting (Dark)
    s = _slide(dark=True)
    _add_header(s, "An toàn & Đa trạm  ·  Safety & Scalability", "Không chắc thì hỏi — Mở rộng sang kho bưu kiện an toàn", "Never guesses — same safety gate scales to parcel hubs", 7, dark=True)
    _add_pic_fit(s, FIG_DIR / "parcel_safety_proof.png", 0.55, 1.48, 12.23, 4.18)
    for i, (val, lab, acc) in enumerate([
        ("24/24", "Dừng hỏi khi mâu thuẫn\nConflicts paused (v10.1)", MINT),
        ("400/400", "E-Stop không lọt lệnh\nLock-free E-Stop (0 tick)", ELECTRIC),
        (parcel_str, "Parcel held-out (0 nguy hiểm)\n0,0 N va chạm · K1 ≤ 14,4 N", MINT),
        ("30/30*", "Chặn LLM khai gian (held-out)\n38/38 tính cả 8 validation · Gemini 5/5", AMBER),
    ]):
        _add_kpi_tile(s, 0.65 + i * 3.06, 5.82, 2.85, 1.24, val, lab, accent=acc, dark=True, val_pt=24, lbl_pt=9.6)
    _textbox(s, 0.65, 7.12, 12.0, 0.30, "*2 câu lệnh gemini-3.5-flash-lite (1,1–3,9 s). Benchmark Parcel đọc tọa độ từ MuJoCo & dùng bộ luật offline — không phải chứng nhận phần cứng.", size=9.2, italic=True, color=SLATE_LIGHT)

    # 8. Kết quả hai chiều & Nền tảng thống nhất
    s = _slide()
    _add_header(s, "Kết quả đo  ·  Measured Results", "Dạy một chiều, chạy cả hai chiều trên bố cục chưa gặp", "Taught one way, runs both ways on unseen layouts", 8)
    _add_pic_fit(s, FIG_DIR / "two_way_results.png", 0.65, 1.46, 12.03, 3.45)
    for i, (key, lab, ci) in enumerate([
        ("privileged_7dof", "Tay 7 bậc, biết vị trí · 7-DOF GT", "CI 95%: 92,6–99,1% · Không va mạnh: 89/115"),
        ("privileged_6dof", "Tay 6 bậc, biết vị trí · 6-DOF GT", "CI 95%: 91,3–98,6% · Không va mạnh: 82/113"),
        ("camera_7dof", "Tay 7 bậc, camera RGB-D · 1,42 mm", "CI 95%: 89,1–97,6% · Không va mạnh: 85/115"),
    ]):
        _add_kpi_tile(s, 0.65 + i * 4.1, 5.05, 3.83, 1.32, _n(key), f"{lab}\n{ci}", val_pt=26, lbl_pt=9.6)
    _statement(s, 6.50, "Tổng kiểm thử tự động: 267/267 PASS (122 v10.1/v9.0 + 145 Parcel Sorting). Nền nghiên cứu 5 ngón v9.0 (48-DOF ±180°, LeRobot v2.1) sẵn sàng tích hợp.", "267/267 automated tests passing. 5-finger 48-DOF research foundation kept separate from the counter station.", h=0.72, vi_pt=11.8, en_pt=9.6)

    # 9. Trung thực kỹ thuật & Lỗi đã tự tìm ra
    s = _slide()
    _add_header(s, "Trung thực kỹ thuật  ·  Engineering Honesty", "Thử chiều ngược lộ ra lỗi đánh rơi — Công bố cả kết quả âm", "Reverse testing exposed a drop fault — negative results disclosed", 9)
    _add_kpi_tile(s, 0.65, 1.55, 2.75, 1.80, "4/10", "modem đỏ → xanh\ntrước khi sửa", accent=RED, val_pt=36, lbl_pt=11)
    _add_kpi_tile(s, 3.65, 1.55, 2.75, 1.80, "11/11", "modem đỏ → xanh\ngiới hạn 0,35 m/s", accent=EMERALD, val_pt=36, lbl_pt=11)
    _add_bi_card(s, 0.65, 3.58, 5.75, 3.10, "Hai lỗi nhìn đã sửa (68/82 → 109/115)", "Two camera fixes on fresh unseen layouts", [
        ("1. Tay robot che camera → dời tay trước khi chụp", "Arm now clears the frame before capture (~1 cm shift fixed)"),
        ("2. Hộp cáp gần vuông xoay sai 26° → còn 0,2°", "Square pack yaw error reduced from 26° to 0.2°"),
        ("Quấy giữa chừng: 44/50 (GT) · 42/50 (camera)", "Mid-task disturbances (up from 31/50); rest stop safely"),
    ], accent=VNPT_BLUE, body_pt=12.0, title_pt=13.5)
    _add_bi_card(s, 6.68, 1.55, 6.00, 5.13, "Điều chưa đạt & chưa kiểm chứng", "Honest limitations & unverified items", [
        ("Va chạm mạnh (>38 N) khi gắp từ bàn: 22/40 lượt", "Hard contacts on table picks (vs. 4/75 tray-to-tray)"),
        ("Nguồn 12V là món yếu nhất với camera (25/29)", "12V adapter weakest under simulated RGB-D"),
        ("ACT-mini & bộ nhớ lỗi chưa vượt đường chính (p = 1,0)", "No gain over deterministic planner on 1 fixed goal"),
        ("Parcel Sorting chưa dùng camera; Gemini mới thử 2 câu", "Parcel uses sim poses; only 2 live Gemini commands run"),
        ("Chưa có robot thật, khóa VNPT live & người dùng thật", "Simulation only; no live VNPT keys or human trial yet"),
    ], accent=AMBER, body_pt=12.2, title_pt=14.5)

    # 10. MVP Vòng 2: Nói và chỉ tay tạo gói 3 món (Dark)
    s = _slide(dark=True)
    _add_header(s, "MVP Vòng 2  ·  Round 2 MVP", "Tạo gói thiết bị bằng cách nói và chỉ tay", "Create an equipment kit by speaking and pointing", 10, dark=True)
    _add_bi_card(s, 0.65, 1.58, 3.83, 3.95, "Tình huống", "Scenario", [
        ("“Gói Gia đình gồm cái này, cái này và cái này, bỏ vào đây”", "“The Family kit is this, this and this, put them here”"),
        ("Lần sau: “Chuẩn bị gói Gia đình”", "Next time: “Prepare the Family kit”"),
        ("Khách hủy: “Làm ngược lại”", "Cancel: “Do it in reverse”"),
    ], accent=MINT, dark=True, body_pt=13.0)
    _add_bi_card(s, 4.75, 1.58, 3.83, 3.95, "Cách làm", "How", [
        ("Webcam trên tấm lót A3; giữ ngón trỏ để chọn", "Overhead webcam on A3 mat; hold fingertip"),
        ("Ghép “cái này” với chỗ đang chỉ theo thời gian", "Time-align “this” with pointed spot"),
        ("Tô sáng hộp & món, hỏi nếu 2 món sát nhau", "Highlight box & items; ask if ambiguous"),
    ], accent=ELECTRIC, dark=True, body_pt=13.0)
    _add_bi_card(s, 8.85, 1.58, 3.83, 3.95, "Tiêu chí hoàn thành", "Acceptance criteria", [
        ("5 người × 2 gói: đúng ≥90% lần chỉ", "5 users, 10 kits: ≥90% gesture accuracy"),
        ("0 chuyển động khi chưa xác nhận", "0 motions before approval"),
        ("<3 giây từ dứt lời đến xác nhận", "Under 3 s to confirmation prompt"),
    ], accent=MINT, dark=True, body_pt=13.0)
    _statement(s, 5.76, "Nói + chỉ tay đơn món đo bằng tay 3D: 92/120 trúng, 0 nhầm. Bản thử CLI xếp gói 3 món: đủ gói 24/25, trả đủ 18/24 (camera).", "Single-item talk+point (3D hand): 92/120 hit, 0 misread. Standalone kit prototype: 24/25 packed, 18/24 camera returned.", dark=True, h=0.92, vi_pt=12.8, en_pt=10.5)

    # 11. Thị trường TAM-SAM-SOM, Hòa vốn & Lộ trình Vòng 2
    s = _slide()
    _add_header(s, "Thị trường, Kinh tế & Rủi ro  ·  Market, ROI & Roadmap", "TAM–SAM–SOM, điểm hòa vốn kho gom & lộ trình 29/12–02/01", "Market sizing, hub break-even and Round 2 execution plan", 11)
    _add_pic_fit(s, FIG_DIR / "market_and_scale.png", 0.55, 1.44, 7.65, 3.55)
    _statement(s, 5.10, "Hòa vốn minh họa: ~131 bộ/ngày tại kho gom (trạm 150M/36T, phí 3M/T, 3p/bộ, 70%, 60k/h).", "Break-even ~131 kits/day (assumed inputs, not VNPT data) — start at hubs, then parcel sorting (4.2B/yr).", h=0.84, vi_pt=10.8, en_pt=9.2, x=0.65, w=7.50)
    _textbox(s, 0.65, 6.08, 7.50, 0.86, "Mô hình kinh doanh: (1) SaaS theo trạm trên VNPT Cloud; (2) On-Premise Docker cho kho/FDI bảo mật; (3) Bán kèm SmartVoice, V Swift, V Flash, SmartVision qua kênh VNPT & SI.\nMở rộng: Kho thiết bị VNPT → Trung tâm bưu kiện/TMĐT → Trạm đóng gói SME.", size=10.2, color=INK)
    _add_bi_card(s, 8.38, 1.48, 4.30, 2.75, "Lộ trình Vòng 2 (29/12–02/01)", "Round 2 sprint", [
        ("29/12: Khóa VNPT live + thử webcam thật", "Live VNPT keys + real webcam trial"),
        ("30/12: Nhận nhiều món + đưa gói vào Studio", "Multi-item sentence + Studio integration"),
        ("31/12: Đặt tên gói & thử 5 người", "Kit naming + 5-user trial"),
        ("01–02/01: Sửa, đo lại, quay & nộp sớm", "Fix, re-measure, video & submit early"),
    ], accent=ELECTRIC, body_pt=10.8, title_pt=13.5)
    _add_bi_card(s, 8.38, 4.38, 4.30, 2.55, "Pháp lý & Rủi ro", "Law & risks", [
        ("Luật 91/2025/QH15 & NĐ 356/2025", "Effective 01/01/2026 on VNPT Cloud"),
        ("API lỗi: fallback nội bộ + nhãn rõ", "Local parser + visible FALLBACK tag"),
        ("Nguồn mở: thay quadprog (GPL) khi bán", "Replace GPL library before commercial sale"),
    ], accent=AMBER, body_pt=10.8, title_pt=13.5)

    # 12. Đội ngũ & Thương hiệu dài hạn (Dark Cinema Finale)
    s = _slide(dark=True)
    _add_header(s, "Đội ngũ & Thương hiệu  ·  Team & Brand", "V-Mimic — Tay nghề ở lại.", "Teach once, re-task by talking — built beyond one competition", 12, dark=True)
    for i, (role, name, duty) in enumerate(team["members"][:4]):
        x = 0.65 + i * 3.06
        _rect(s, x, 1.58, 2.85, 2.55, DARK_CARD, border_rgb=DARK_BORDER)
        _rect(s, x, 1.58, 2.85, 0.06, MINT if i % 2 == 0 else ELECTRIC)
        _textbox(s, x + 0.15, 1.80, 2.55, 0.58, role, size=13.5, bold=True, color=MINT, align=PP_ALIGN.CENTER)
        _textbox(s, x + 0.15, 2.46, 2.55, 0.52, name, size=13.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        _textbox(s, x + 0.15, 3.06, 2.55, 0.92, duty, size=11.5, color=SLATE_LIGHT, align=PP_ALIGN.CENTER)
    _rect(s, 0.65, 4.46, 12.03, 2.42, DARK_CARD, border_rgb=DARK_BORDER)
    _add_pic_fit(s, ROOT / "proposal_round1" / "brand" / "v_mimic_logo_transparent.png", 0.95, 4.68, 3.95, 1.38)
    _textbox(s, 0.98, 6.14, 3.9, 0.42, "Tay nghề ở lại.", size=15.5, bold=True, color=RGBColor(245, 178, 56))
    _textbox(s, 5.25, 4.78, 5.25, 0.46, team["team"], size=21, bold=True, color=WHITE)
    _textbox(s, 5.25, 5.32, 5.25, 0.36, team["leader"], size=13, color=SLATE_LIGHT)
    _textbox(s, 5.25, 5.70, 5.25, 0.36, team["url"], size=13, color=MINT)
    _textbox(s, 5.25, 6.16, 5.25, 0.36, "Trân trọng cảm ơn  ·  Thank you", size=12, italic=True, color=SLATE_LIGHT)
    qr = FIG_DIR / "qr_showcase_bw.png"
    if qr.exists():
        _rect(s, 10.82, 4.84, 1.6, 1.74, WHITE)
        s.shapes.add_picture(str(qr), Inches(10.92), Inches(4.89), width=Inches(1.4))
        _textbox(s, 10.82, 6.27, 1.6, 0.3, "Showcase", size=10, bold=True, color=INK, align=PP_ALIGN.CENTER)
    else:
        _rect(s, 10.68, 4.95, 1.75, 1.50, MIDNIGHT, border_rgb=MINT, border_pt=1.2)
        _textbox(s, 10.72, 5.14, 1.67, 0.56, "267 / 267", size=19, bold=True, color=MINT, align=PP_ALIGN.CENTER)
        _textbox(s, 10.72, 5.76, 1.67, 0.52, "Tests PASS\nMuJoCo Verified", size=10, color=SLATE_LIGHT, align=PP_ALIGN.CENTER)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    print(f"Da xuat 12 slide song ngu (bao ve toan dien): {out_path} ({out_path.stat().st_size:,} bytes)")


def main() -> None:
    build_deck(
        ROOT / "proposal_round1" / "Slide_V-Mimic_Studio_VNPT_AI_2026.pptx",
        json.loads(TWO_WAY_JSON.read_text(encoding="utf-8")),
        _parcel_heldout(),
        _team_info(),
    )


if __name__ == "__main__":
    main()
