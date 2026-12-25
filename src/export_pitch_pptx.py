"""
Xuất bộ 12 slide song ngữ Việt/Anh cho Vòng 1 (16:9):
  `proposal_round1/Slide_V-Mimic_Studio_VNPT_AI_2026.pptx`

Nguồn dữ liệu duy nhất:
  - Tên đội, trưởng nhóm, link và bảng thành viên: đọc từ `proposal_round1/proposal_v_mimic_full.md`.
  - Số đo hai chiều: đọc từ `outputs/v10_1_benchmarks/two_way_results.json`.
  - Hình: `proposal_round1/figures_color/station_*.png` (sinh bằng `python -m src.generate_station_figures`).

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


def _add_header(slide, kicker: str, title: str, en: str, page_num: int, dark: bool = False) -> None:
    _rect(slide, 0, 0, 13.333, 0.08, MINT if dark else VNPT_BLUE)
    _textbox(slide, 0.65, 0.22, 9.5, 0.28, kicker.upper(), size=10, bold=True, color=MINT if dark else ELECTRIC)
    _textbox(slide, 11.4, 0.22, 1.28, 0.28, f"{page_num:02d} / {TOTAL_SLIDES:02d}", size=10, bold=True, color=SLATE_LIGHT if dark else MUTED, align=PP_ALIGN.RIGHT)
    _textbox(slide, 0.65, 0.47, 12.0, 0.52, title, size=25, bold=True, color=WHITE if dark else INK)
    _textbox(slide, 0.65, 0.98, 12.0, 0.34, en, size=14, italic=True, color=SLATE_LIGHT if dark else MUTED)
    _rect(slide, 0.65, 1.40, 12.03, 0.015, DARK_BORDER if dark else BORDER)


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


def _add_bi_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    en_title: str,
    lines: list[tuple[str, str]],
    accent: RGBColor = VNPT_BLUE,
    dark: bool = False,
    body_pt: float = 14,
) -> None:
    """Thẻ song ngữ: mỗi ý một dòng tiếng Việt, ngay dưới là dòng tiếng Anh nhỏ hơn."""
    _rect(slide, x, y, w, h, DARK_CARD if dark else WHITE, border_rgb=DARK_BORDER if dark else BORDER)
    _rect(slide, x, y, w, 0.06, accent)
    tb = _textbox(slide, x + 0.2, y + 0.18, w - 0.4, h - 0.3)
    tf = tb.text_frame
    p = tf.paragraphs[0]
    _run(p, title, 17, bold=True, color=WHITE if dark else accent)
    p = tf.add_paragraph()
    _run(p, en_title, 11.5, italic=True, color=SLATE_LIGHT if dark else MUTED)
    p.space_after = Pt(9)
    for vi, en in lines:
        p = tf.add_paragraph()
        _run(p, vi, body_pt, color=WHITE if dark else INK)
        if en:
            p.space_after = Pt(1)
            p = tf.add_paragraph()
            _run(p, en, body_pt - 2.5, italic=True, color=SLATE_LIGHT if dark else MUTED)
        p.space_after = Pt(8)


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
    _run(p2, label, 12, color=SLATE_LIGHT if dark else MUTED)


def _statement(slide, y: float, vi: str, en: str, dark: bool = False, h: float = 0.86) -> None:
    """Dải kết luận của slide: một câu tiếng Việt, một câu tiếng Anh."""
    _rect(slide, 0.65, y, 12.03, h, DARK_CARD if dark else SOFT_BLUE, border_rgb=DARK_BORDER if dark else None)
    _rect(slide, 0.65, y, 0.07, h, MINT if dark else VNPT_BLUE)
    tb = _textbox(slide, 0.95, y, 11.5, h, valign=MSO_ANCHOR.MIDDLE)
    p = tb.text_frame.paragraphs[0]
    _run(p, vi, 16, bold=True, color=WHITE if dark else INK)
    p = tb.text_frame.add_paragraph()
    _run(p, en, 12, italic=True, color=SLATE_LIGHT if dark else MUTED)


def _table(slide, x: float, y: float, widths: list[float], row_h: float, rows: list[list[tuple[str, str]]]) -> None:
    """Bảng song ngữ; hàng đầu là tiêu đề. Ô = (tiếng Việt, tiếng Anh)."""
    tbl = slide.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(row_h * len(rows))).table
    for c, w in enumerate(widths):
        tbl.columns[c].width = Inches(w)
    for r, row in enumerate(rows):
        tbl.rows[r].height = Inches(row_h if r else 0.55)
        for c, (vi, en) in enumerate(row):
            cell = tbl.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = VNPT_BLUE if r == 0 else (WHITE if r % 2 else OFF_WHITE)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(0.14)
            p = cell.text_frame.paragraphs[0]
            _run(p, vi, 13.5, bold=(r == 0 or c == 0), color=WHITE if r == 0 else INK)
            if en:
                if r == 0:
                    _run(p, f"  {en}", 10.5, italic=True, color=SLATE_LIGHT)
                else:
                    _run(cell.text_frame.add_paragraph(), en, 11, italic=True, color=MUTED)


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
    blank = prs.slide_layouts[6]
    res = two_way["summary"]

    def _n(setup: str, key: str = "all_legs") -> str:
        return f"{res[setup][key]['ok']}/{res[setup][key]['n']}"

    def _slide(dark: bool = False):
        s = prs.slides.add_slide(blank)
        _set_bg(s, MIDNIGHT if dark else OFF_WHITE)
        return s

    # 1. Bìa
    s = _slide(dark=True)
    _rect(s, 0, 0, 13.333, 0.08, MINT)
    _textbox(s, 0.75, 0.75, 5.6, 0.35, "VNPT AI HACKATHON 2026  ·  TRACK 1  ·  05 PHYSICAL AI", size=12, bold=True, color=MINT)
    _textbox(s, 0.75, 1.35, 5.6, 0.85, "V-Mimic", size=50, bold=True, color=WHITE)
    _textbox(s, 0.75, 2.45, 5.5, 1.25, "Dạy robot một lần,\nđổi việc bằng lời nói", size=29, bold=True, color=WHITE)
    _textbox(s, 0.75, 3.85, 5.5, 0.45, "Teach a robot once, re-task it by talking", size=17, italic=True, color=SLATE_LIGHT)
    _textbox(s, 0.75, 4.75, 5.5, 0.75, "Robot chuẩn bị bộ thiết bị cho điểm giao dịch VNPT\nA kit-preparation robot for VNPT service points", size=13.5, color=SLATE_LIGHT)
    _textbox(s, 0.75, 6.25, 5.5, 0.4, team["team"], size=17, bold=True, color=MINT)
    _add_pic_fit(s, FIG_DIR / "station_hero.png", 6.65, 1.2, 6.1, 4.9)
    _textbox(s, 6.65, 6.2, 6.1, 0.3, "Ảnh chụp từ mô phỏng MuJoCo  ·  Captured from MuJoCo simulation", size=11, italic=True, color=SLATE_LIGHT, align=PP_ALIGN.CENTER)

    # 2. Vấn đề
    s = _slide()
    _add_header(s, "Vấn đề  ·  Problem", "Món đồ giữ nguyên, quy tắc thì đổi liên tục", "The items stay the same; the rule keeps changing", 2)
    cards = [
        ("Làm tay", "Manual work", [("Nhắc lại quy tắc cho từng ca", "Every shift is briefed again"), ("Dễ nhầm món khi đông khách", "Mix-ups at busy hours")], AMBER),
        ("Robot lập trình cứng", "Hard-coded robot", [("Đổi khay là phải gọi kỹ sư", "Swapping trays needs an engineer"), ("Sửa xong phải kiểm tra lại", "Every edit must be re-tested")], AMBER),
        ("Phát lại thao tác đã ghi", "Motion replay", [("Món đồ lệch chỗ là hỏng", "Fails once an item shifts"), ("Mô phỏng của đội: đúng 3/40 lượt", "Our simulation: 3/40 correct")], RED),
    ]
    for i, (t, e, ls, col) in enumerate(cards):
        _add_bi_card(s, 0.65 + i * 4.1, 1.75, 3.83, 3.35, t, e, ls, accent=col, body_pt=15)
    _statement(s, 5.5, "Nhân viên quầy cần tự đổi việc cho robot, ngay trong ca, không cần code.", "Counter staff need to re-task the robot themselves, during the shift, without code.")
    _textbox(s, 0.65, 6.6, 12.0, 0.4, "Đội chưa phỏng vấn nhân viên VNPT; khảo sát là việc đầu tiên của Vòng 2.  ·  VNPT staff not interviewed yet; the survey comes first in Round 2.", size=11.5, italic=True, color=MUTED)

    # 3. Cách dùng
    s = _slide()
    _add_header(s, "Giải pháp  ·  Solution", "Bốn bước, không viết code", "Four steps, no code", 3)
    steps = [
        ("1. Dạy một lần", "Teach once", [("Robot học theo món đồ, không nhớ tọa độ cố định", "Learns relative to the item, not fixed coordinates")]),
        ("2. Nói quy tắc", "Say the rule", [("“Từ nay modem luôn đặt vào khay xanh”", "“Modems always go in the blue tray from now on”")]),
        ("3. Xác nhận", "Confirm", [("Trái với bài đã dạy thì robot hỏi chọn cách nào", "If it contradicts the demo, the robot asks")]),
        ("4. Làm và tự kiểm tra", "Work and self-check", [("Trượt thì gắp lại; không chắc thì dừng", "Re-grasps after a slip; stops when unsure")]),
    ]
    for i, (t, e, ls) in enumerate(steps):
        _add_bi_card(s, 0.65 + i * 3.06, 1.75, 2.85, 3.2, t, e, ls, accent=VNPT_BLUE, body_pt=15)
    _statement(s, 5.4, "Điểm khác: mô hình ngôn ngữ chỉ đề xuất quy tắc. Kỹ năng đã kiểm định và cổng an toàn mới cho robot chuyển động.", "Our difference: the language model only proposes a rule. The verified skill and the safety gate decide on motion.", h=1.0)

    # 4. Chuỗi ảnh
    s = _slide()
    _add_header(s, "Nguyên mẫu  ·  Prototype", "Dạy khay đỏ, robot tự làm được khay xanh", "Taught the red tray, it handles the blue one by itself", 4)
    _add_pic_fit(s, FIG_DIR / "station_strip.png", 0.65, 1.65, 12.03, 3.6)
    _statement(s, 5.55, "Đổi đích chỉ là đổi quy tắc. Không cần thao tác mẫu mới.", "Changing the target only changes the rule. No new demonstration is needed.")
    _textbox(s, 0.65, 6.6, 12.0, 0.4, "Thao tác mẫu ở trạm hiện do chương trình tạo trong mô phỏng.  ·  Station demos are currently generated by a program in simulation.", size=11.5, italic=True, color=MUTED)

    # 5. Kiến trúc
    s = _slide()
    _add_header(s, "Kiến trúc  ·  Architecture", "Từ lời nói đến chuyển động, qua một cổng an toàn", "From speech to motion, through one safety gate", 5)
    _add_pic_fit(s, FIG_DIR / "station_architecture.png", 0.65, 1.65, 12.03, 3.75)
    _statement(s, 5.75, "Khối 2 chỉ xuất quy tắc theo khuôn cố định, không bao giờ gửi lệnh cho động cơ.", "Block 2 only outputs a fixed-format rule. It never sends motor commands.")

    # 6. VNPT AI
    s = _slide()
    _add_header(s, "Công nghệ VNPT  ·  VNPT technology", "VNPT AI giữ phần nghe, hiểu và bảo vệ hình ảnh", "VNPT AI handles hearing, understanding and image privacy", 6)
    _table(s, 0.65, 1.75, [2.6, 4.5, 4.93], 0.98, [
        [("Dịch vụ", "Service"), ("Vai trò", "Role"), ("Hiện trạng", "Status today")],
        [("VNPT SmartVoice", ""), ("Chuyển giọng nói tiếng Việt thành chữ", "Vietnamese speech to text"), ("Đã viết kết nối, thử với máy chủ giả lập", "Connector written, tested on a mock server")],
        [("VNPT LLM", ""), ("Đổi câu nói thành quy tắc JSON", "Turns a sentence into a JSON rule"), ("Bộ luật dự phòng đang chạy thay", "Local fallback parser runs in its place")],
        [("VNPT SmartVision", ""), ("Phát hiện và làm mờ khuôn mặt", "Detects and blurs faces"), ("Bộ làm mờ nội bộ đang chạy thay", "Local blur module runs in its place")],
    ])
    _statement(s, 5.75, "Chưa chạy bằng khóa API thật. Nối API thật là việc đầu tiên ngày 29/12.", "Not yet run with live keys. Connecting the live APIs is the first task on 29 December.")

    # 7. An toàn và hỏi lại
    s = _slide(dark=True)
    _add_header(s, "An toàn  ·  Safety", "Không chắc thì hỏi, không đoán", "When unsure, it asks. It never guesses.", 7, dark=True)
    _add_bi_card(s, 0.65, 1.75, 6.2, 4.75, "Ví dụ khi lời nói trái bài đã dạy", "When words contradict the demonstration", [
        ("Đã dạy: modem vào khay đỏ", "Taught: modem to the red tray"),
        ("Nhân viên: “Từ nay luôn đặt vào khay xanh”", "Staff: “From now on, always use the blue tray”"),
        ("Robot: “Anh/chị muốn theo bài đã dạy hay theo lời nói?”", "Robot: “Follow the demo or your words?”"),
        ("Robot đứng yên cho tới khi có câu trả lời", "The robot stays still until it is answered"),
    ], accent=MINT, dark=True, body_pt=16)
    tiles = [
        ("24/24", "tình huống mâu thuẫn, mơ hồ, thiếu khay đều dừng để hỏi\nunclear cases stopped to ask"),
        ("400/400", "lần dừng khẩn cấp không lọt lệnh nào sau khi dừng\nemergency stops with no later command"),
        ("40/40", "bố cục rõ ràng cho ra đúng khay đích\nclear layouts gave the right tray"),
    ]
    for i, (v, lab) in enumerate(tiles):
        _add_kpi_tile(s, 7.1, 1.75 + i * 1.63, 5.58, 1.49, v, lab, dark=True, val_pt=30)
    _textbox(s, 0.65, 6.7, 12.0, 0.35, "Đo trong mô phỏng, không phải chứng nhận an toàn.  ·  Measured in simulation; not a safety certification.", size=11.5, italic=True, color=SLATE_LIGHT)

    # 8. Kết quả hai chiều
    s = _slide()
    _add_header(s, "Kết quả  ·  Results", "Dạy một chiều, chạy được cả hai chiều", "Taught one way, runs both ways", 8)
    _add_pic_fit(s, FIG_DIR / "two_way_results.png", 0.65, 1.55, 12.03, 3.45)
    for i, (key, lab) in enumerate([
        ("privileged_7dof", "tay 7 bậc, biết trước vị trí\n7-DOF, ground-truth poses"),
        ("privileged_6dof", "tay 6 bậc, biết trước vị trí\n6-DOF, ground-truth poses"),
        ("camera_7dof", "tay 7 bậc, nhìn bằng camera mô phỏng\n7-DOF, simulated camera"),
    ]):
        _add_kpi_tile(s, 0.65 + i * 4.1, 5.15, 3.83, 1.4, _n(key), lab, val_pt=27)
    _textbox(s, 0.65, 6.7, 12.0, 0.35, "4 món đồ, 10 bố cục mới mỗi món. Lượt sau chỉ chạy khi lượt trước thành công.  ·  4 items, 10 unseen layouts each; a leg runs only if the previous one succeeded.", size=11, italic=True, color=MUTED)

    # 9. Tự tìm lỗi
    s = _slide()
    _add_header(s, "Trung thực kỹ thuật  ·  Engineering honesty", "Thử chiều ngược mới lộ ra lỗi đánh rơi đồ", "Testing the reverse direction exposed a dropping fault", 9)
    _add_kpi_tile(s, 0.65, 1.75, 2.75, 2.0, "4/10", "trước khi sửa\nbefore the fix", accent=RED, val_pt=38)
    _add_kpi_tile(s, 3.65, 1.75, 2.75, 2.0, "11/11", "sau khi sửa\nafter the fix", accent=EMERALD, val_pt=38)
    _textbox(s, 0.65, 3.95, 5.75, 2.4, "Chuyển modem từ khay đỏ sang khay xanh. Robot mang đồ quá nhanh; đội giới hạn còn 0,35 m/s. Đội cũng sửa hai lỗi nhìn của camera.\n\nModem, red to blue. The robot carried items too fast; speed is now capped at 0.35 m/s. Two camera faults were fixed as well.", size=15, color=INK)
    _add_bi_card(s, 6.7, 1.75, 5.98, 4.75, "Điều chưa đạt", "What does not work yet", [
        ("Vẫn có va chạm mạnh ở một phần các lượt", "Some runs still include a hard contact"),
        ("Mạng ACT-mini chưa tốt hơn cách chính", "ACT-mini shows no gain over the main path"),
        ("Bị quấy giữa chừng, nhìn bằng camera: xong 42/50 lượt", "Disturbed mid-task, using the camera: 42/50 finished"),
        ("Chưa có robot thật và người dùng thật", "No physical robot and no real users yet"),
    ], accent=AMBER, body_pt=15)

    # 10. Vòng 2
    s = _slide(dark=True)
    _add_header(s, "MVP Vòng 2  ·  Round 2 MVP", "Tạo gói thiết bị bằng cách nói và chỉ tay", "Create an equipment kit by speaking and pointing", 10, dark=True)
    _add_bi_card(s, 0.65, 1.75, 3.83, 4.0, "Tình huống", "Scenario", [
        ("“Gói Gia đình gồm cái này, cái này và cái này, bỏ vào đây”", "“The Family kit is this, this and this, put them here”"),
        ("Lần sau: “Chuẩn bị gói Gia đình”", "Next time: “Prepare the Family kit”"),
        ("Khách hủy: “Làm ngược lại”", "Customer cancels: “Do it in reverse”"),
    ], accent=MINT, dark=True)
    _add_bi_card(s, 4.75, 1.75, 3.83, 4.0, "Cách làm", "How", [
        ("Webcam nhìn tấm lót A3, giữ yên ngón tay để chọn", "Webcam over an A3 mat; hold a fingertip still"),
        ("Ghép “cái này” với chỗ đang chỉ", "Match “this” with the place pointed at"),
        ("Tô sáng các món và hộp, chờ xác nhận", "Highlight items and box, wait for approval"),
    ], accent=ELECTRIC, dark=True)
    _add_bi_card(s, 8.85, 1.75, 3.83, 4.0, "Tiêu chí hoàn thành", "Acceptance criteria", [
        ("5 người, 10 gói: đúng từ 90% số lần chỉ", "5 people, 10 kits: 90% of gestures right"),
        ("0 lần robot chạy khi chưa xác nhận", "0 motions before confirmation"),
        ("Dưới 3 giây tới màn hình xác nhận", "Under 3 s to the confirmation screen"),
    ], accent=MINT, dark=True)
    _statement(s, 6.0, "Nói và chỉ tay đã chạy cho từng món, mới thử bằng bàn tay mô phỏng. Xếp gói là bản thử mô phỏng: đủ ba món 24/25, trả đủ 18/24.", "Speech and pointing run for single items, tried only with a simulated hand. Kit prototype: 24/25 packed, 18/24 returned.", dark=True)

    # 11. Giá trị và lộ trình
    s = _slide()
    _add_header(s, "Giá trị và lộ trình  ·  Value and roadmap", "Bắt đầu ở kho gom thiết bị cho nhiều quầy", "Start at hubs that prepare kits for many counters", 11)
    _add_kpi_tile(s, 0.65, 1.75, 3.83, 1.75, "~131 bộ/ngày", "điểm hòa vốn theo giả định\nbreak-even kits per day, assumed inputs", val_pt=28)
    _textbox(s, 0.65, 3.65, 3.83, 2.6, "Giả định: trạm 150 triệu đồng trong 36 tháng, phí 3 triệu/tháng, 3 phút mỗi bộ, robot làm 70%, 60.000 đồng/giờ, 26 ngày.\n\nAssumed, not VNPT data. The pilot will replace them with measurements.", size=13, color=MUTED)
    _add_bi_card(s, 4.75, 1.75, 3.83, 4.5, "Kế hoạch Vòng 2", "Round 2 plan", [
        ("29/12: nối VNPT API, webcam và tấm lót", "Live VNPT APIs, webcam and mat"),
        ("30/12: nhiều món trong một câu, đưa gói vào Studio", "Several items per sentence, kits in Studio"),
        ("31/12: thử với 5 người", "Trial with 5 people"),
        ("01–02/01: sửa lỗi, đo lại, nộp", "Fix, re-measure, submit"),
    ], accent=ELECTRIC)
    _add_bi_card(s, 8.85, 1.75, 3.83, 4.5, "Rủi ro và cách xử lý", "Risks and responses", [
        ("Mô phỏng khác thực tế: thử tay robot nhỏ", "Sim gap: trial on a small arm"),
        ("API lỗi: chuyển sang bộ luật nội bộ", "API down: switch to local parser"),
        ("Dữ liệu cá nhân: Luật 91/2025/QH15", "Personal data: Law 91/2025/QH15"),
        ("Thư viện GPL: thay trước khi bán", "GPL library: replace before sale"),
    ], accent=AMBER)
    _textbox(s, 0.65, 6.5, 12.0, 0.4, "Mô hình kinh doanh: thuê bao theo trạm, bán kèm SmartVoice, LLM và hạ tầng VNPT.  ·  Per-station subscription, bundled with VNPT services.", size=13, bold=True, color=INK)

    # 12. Đội ngũ
    s = _slide(dark=True)
    _add_header(s, "Đội ngũ  ·  Team", "Dạy một lần, đổi việc bằng lời nói", "Teach once, re-task by talking", 12, dark=True)
    for i, (role, name, duty) in enumerate(team["members"][:4]):
        x = 0.65 + i * 3.06
        _rect(s, x, 1.75, 2.85, 2.55, DARK_CARD, border_rgb=DARK_BORDER)
        _rect(s, x, 1.75, 2.85, 0.06, MINT)
        _textbox(s, x + 0.15, 1.95, 2.55, 0.62, role, size=14, bold=True, color=MINT, align=PP_ALIGN.CENTER)
        _textbox(s, x + 0.15, 2.65, 2.55, 0.6, name, size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        _textbox(s, x + 0.15, 3.3, 2.55, 0.9, duty, size=12.5, color=SLATE_LIGHT, align=PP_ALIGN.CENTER)
    _rect(s, 0.65, 4.7, 12.03, 2.1, DARK_CARD, border_rgb=DARK_BORDER)
    _textbox(s, 0.95, 4.95, 9.3, 0.5, team["team"], size=22, bold=True, color=WHITE)
    _textbox(s, 0.95, 5.5, 9.3, 0.4, team["leader"], size=14, color=SLATE_LIGHT)
    _textbox(s, 0.95, 5.88, 9.3, 0.4, team["url"], size=14, color=MINT)
    _textbox(s, 0.95, 6.3, 9.3, 0.4, "Cảm ơn Hội đồng Giám khảo  ·  Thank you", size=13, italic=True, color=SLATE_LIGHT)
    qr = FIG_DIR / "qr_showcase_bw.png"
    if qr.exists():
        _rect(s, 10.82, 4.88, 1.6, 1.74, WHITE)
        s.shapes.add_picture(str(qr), Inches(10.92), Inches(4.93), width=Inches(1.4))
        _textbox(s, 10.82, 6.31, 1.6, 0.3, "Showcase", size=10, bold=True, color=INK, align=PP_ALIGN.CENTER)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    print(f"Da xuat 12 slide song ngu: {out_path} ({out_path.stat().st_size:,} bytes)")


def main() -> None:
    build_deck(
        ROOT / "proposal_round1" / "Slide_V-Mimic_Studio_VNPT_AI_2026.pptx",
        json.loads(TWO_WAY_JSON.read_text(encoding="utf-8")),
        _team_info(),
    )


if __name__ == "__main__":
    main()
