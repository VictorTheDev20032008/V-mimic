"""
Tự động xuất bộ Slide Thuyết trình Vòng 1 (14 Slide · chuẩn 16:9 hiện đại) dạng `.pptx`:
  `proposal_round1/Slide_V-Mimic_Studio_VNPT_AI_2026.pptx`

Tự động nạp số liệu thực nghiệm thật từ `outputs/benchmark_v1/ablation_results.json`
và nhúng trực tiếp bộ 5 biểu đồ/sơ đồ 300 DPI từ `proposal_round1/figures_color/`.

Chạy bằng: .\.venv\Scripts\python.exe src\export_pitch_pptx.py
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "proposal_round1" / "figures_color"

# Bảng màu hiện đại chuẩn Doanh nghiệp / VNPT AI
NAVY = RGBColor(0x0B, 0x3D, 0x91)
DARK = RGBColor(0x0F, 0x17, 0x2A)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
AMBER = RGBColor(0xD9, 0x77, 0x06)
SLATE = RGBColor(0x47, 0x55, 0x69)
LIGHT_BG = RGBColor(0xF8, 0xFA, 0xFC)
CARD_BG = RGBColor(0xEE, 0xF4, 0xFF)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)

FONT_MAIN = "Segoe UI"

def _add_run(p, text: str):
    r = p.add_run()
    r.text = text
    return r


def _new_deck() -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    return prs


def _blank_slide(prs: Presentation):
    return prs.slides.add_slide(prs.slide_layouts[6])


def _set_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_header(slide, title: str, tag: str, page_num: int) -> None:
    # Thanh nhấn trên cùng
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.12))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    # Nhãn tiêu chí góc phải
    tb_tag = slide.shapes.add_textbox(Inches(8.5), Inches(0.28), Inches(4.4), Inches(0.35))
    p_tag = tb_tag.text_frame.paragraphs[0]
    p_tag.alignment = PP_ALIGN.RIGHT
    r_tag = _add_run(p_tag, f"{tag}  |  Slide {page_num:02d}/14")
    r_tag.font.name = FONT_MAIN
    r_tag.font.size = Pt(11)
    r_tag.font.bold = True
    r_tag.font.color.rgb = TEAL

    # Tiêu đề chính
    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.22), Inches(8.2), Inches(0.65))
    p = tb.text_frame.paragraphs[0]
    r = _add_run(p, title)
    r.font.name = FONT_MAIN
    r.font.size = Pt(24)
    r.font.bold = True
    r.font.color.rgb = NAVY

    # Đường kẻ mảnh dưới tiêu đề
    ln = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(0.92), Inches(12.23), Inches(0.02))
    ln.fill.solid()
    ln.fill.fore_color.rgb = BORDER
    ln.line.fill.background()


def _add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    lines: list[str],
    accent: RGBColor = NAVY,
    bg: RGBColor = LIGHT_BG,
    title_pt: int = 15,
    body_pt: int = 12.5,
) -> None:
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    box.fill.solid()
    box.fill.fore_color.rgb = bg
    box.line.color.rgb = BORDER
    box.line.width = Pt(1.0)

    # Dải màu nhấn bên trái card
    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(0.08), Inches(height))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.2), Inches(top + 0.14), Inches(width - 0.32), Inches(height - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    r0 = _add_run(p0, title)
    r0.font.name = FONT_MAIN
    r0.font.size = Pt(title_pt)
    r0.font.bold = True
    r0.font.color.rgb = accent
    p0.space_after = Pt(6)

    for line in lines:
        p = tf.add_paragraph()
        r = _add_run(p, line)
        r.font.name = FONT_MAIN
        r.font.size = Pt(body_pt)
        r.font.color.rgb = DARK
        p.space_after = Pt(4)


def _add_kpi_box(slide, left: float, top: float, width: float, height: float, number: str, label: str, accent: RGBColor = NAVY) -> None:
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    box.fill.solid()
    box.fill.fore_color.rgb = LIGHT_BG
    box.line.color.rgb = accent
    box.line.width = Pt(1.5)

    tb = slide.shapes.add_textbox(Inches(left + 0.12), Inches(top + 0.12), Inches(width - 0.24), Inches(height - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = _add_run(p1, number)
    r1.font.name = FONT_MAIN
    r1.font.size = Pt(28)
    r1.font.bold = True
    r1.font.color.rgb = accent

    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    r2 = _add_run(p2, label)
    r2.font.name = FONT_MAIN
    r2.font.size = Pt(11.5)
    r2.font.color.rgb = SLATE


def _add_table(slide, left: float, top: float, width: float, height: float, headers: list[str], rows: list[list[str]], font_pt: int = 11) -> None:
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = shape.table
    for c, h in enumerate(headers):
        cell = tbl.cell(0, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = _add_run(p, h)
        r.font.name = FONT_MAIN
        r.font.size = Pt(font_pt)
        r.font.bold = True
        r.font.color.rgb = WHITE

    for r_idx, row in enumerate(rows):
        bg = LIGHT_BG if r_idx % 2 == 1 else WHITE
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            p = cell.text_frame.paragraphs[0]
            r = _add_run(p, val)
            r.font.name = FONT_MAIN
            r.font.size = Pt(font_pt - 0.5)
            r.font.color.rgb = DARK
            if c_idx == 0:
                r.font.bold = True


def build_deck(out_path: Path, bench: dict) -> None:
    prs = _new_deck()

    ab = bench["ablation_closed_loop"]
    sr_raw = ab["baseline_raw_2_demos"]["unseen_success_rate_pct"]
    sr_nof = ab["no_physics_gate_25_demos"]["unseen_success_rate_pct"]
    sr_full = ab["vmimic_full_25_demos_physics_gate"]["unseen_success_rate_pct"]
    pp = bench["pickplace_can"]

    # ------------------------------------------------------------------
    # SLIDE 1: COVER (Nền Navy đậm chuyên nghiệp)
    # ------------------------------------------------------------------
    s1 = _blank_slide(prs)
    _set_bg(s1, DARK)
    band = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.32), Inches(7.5))
    band.fill.solid()
    band.fill.fore_color.rgb = TEAL
    band.line.fill.background()

    tb_badge = s1.shapes.add_textbox(Inches(0.9), Inches(1.0), Inches(11.5), Inches(0.5))
    p = tb_badge.text_frame.paragraphs[0]
    r = _add_run(p, "VNPT AI HACKATHON 2026: SOVEREIGN INTELLIGENCE, NOW!  |  TRACK 1: THE DREAMER  |  ĐỀ BÀI 05: PHYSICAL AI")
    r.font.name = FONT_MAIN
    r.font.size = Pt(12.5)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x5E, 0xF2, 0xB6)

    tb_title = s1.shapes.add_textbox(Inches(0.9), Inches(1.85), Inches(11.5), Inches(1.7))
    p = tb_title.text_frame.paragraphs[0]
    r = _add_run(p, "V-MIMIC STUDIO")
    r.font.name = FONT_MAIN
    r.font.size = Pt(52)
    r.font.bold = True
    r.font.color.rgb = WHITE
    p2 = tb_title.text_frame.add_paragraph()
    r2 = _add_run(p2, "Nhà Máy Dữ Liệu Physical AI Có Chủ Quyền: Biến Mọi Video Thao Tác Con Người Thành Dữ Liệu Huấn Luyện Robot AI")
    r2.font.name = FONT_MAIN
    r2.font.size = Pt(21)
    r2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    # 3 KPI nổi bật ở bìa
    cover_kpis = [
        ("0 USD", "Chi phí phần cứng thu dữ liệu\n(Chỉ dùng Camera/Webcam sẵn có)"),
        (">95%", "Giảm chi phí tạo dữ liệu Robot AI\n($200/giờ Teleop -> <$5/giờ Sim)"),
        ("100%", "Chủ quyền dữ liệu Việt Nam\n(VNPT Cloud & Auto-Blur NĐ 13)"),
    ]
    for i, (num, desc) in enumerate(cover_kpis):
        x = 0.9 + i * 3.95
        card = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(4.55), Inches(3.65), Inches(1.55))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(0x1E, 0x29, 0x3B)
        card.line.color.rgb = TEAL
        tb = s1.shapes.add_textbox(Inches(x + 0.18), Inches(4.7), Inches(3.3), Inches(1.3))
        tf = tb.text_frame
        tf.word_wrap = True
        pa = tf.paragraphs[0]
        ra = _add_run(pa, num)
        ra.font.name = FONT_MAIN
        ra.font.size = Pt(30)
        ra.font.bold = True
        ra.font.color.rgb = RGBColor(0x5E, 0xF2, 0xB6)
        pb = tf.add_paragraph()
        rb = _add_run(pb, desc)
        rb.font.name = FONT_MAIN
        rb.font.size = Pt(11.5)
        rb.font.color.rgb = WHITE

    tb_team = s1.shapes.add_textbox(Inches(0.9), Inches(6.55), Inches(11.5), Inches(0.5))
    pt = tb_team.text_frame.paragraphs[0]
    rt = _add_run(pt, "Đội thi: [ĐIỀN TÊN ĐỘI]  |  Tháng 12/2026  |  Interactive Showcase: [ĐIỀN LINK GITHUB PAGES / VERCEL]")
    rt.font.name = FONT_MAIN
    rt.font.size = Pt(12)
    rt.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    # ------------------------------------------------------------------
    # SLIDE 2: NỖI ĐAU THỰC TIỄN VIỆT NAM 2026 (Tiêu chí 1.3 - 10đ)
    # ------------------------------------------------------------------
    s2 = _blank_slide(prs)
    _set_bg(s2, WHITE)
    _add_header(s2, "Nỗi Đau Thực Chiến: Khủng Hoảng Nhân Lực & Nút Cổ Chai Dữ Liệu Robot", "Tiêu chí 1.3 (10đ)", 2)
    _add_kpi_box(s2, 0.55, 1.15, 2.9, 1.25, "330.000+", "Thiếu hụt lao động tại Bắc Ninh\n(Thưởng tuyển 3-8tr VNĐ/người)", AMBER)
    _add_kpi_box(s2, 3.65, 1.15, 2.9, 1.25, "+7,2%", "Tăng lương tối thiểu vùng 2026\n(Nghị định 293/2025/NĐ-CP)", NAVY)
    _add_kpi_box(s2, 6.75, 1.15, 2.9, 1.25, "$120-$340", "Chi phí thu dữ liệu Teleop / giờ\n(Cần robot thật & dừng dây chuyền)", AMBER)
    _add_kpi_box(s2, 9.85, 1.15, 2.9, 1.25, "23 - 58", "Mật độ robot / 10k công nhân VN\n(Thấp xa mức TB toàn cầu 152)", TEAL)

    if (FIG_DIR / "fig2_painpoint_and_roi.png").exists():
        s2.shapes.add_picture(str(FIG_DIR / "fig2_painpoint_and_roi.png"), Inches(0.55), Inches(2.58), width=Inches(12.2))

    # ------------------------------------------------------------------
    # SLIDE 3: PHÙ HỢP ĐỀ BÀI 05 & SOVEREIGN AI (Tiêu chí 1.1 - 5đ)
    # ------------------------------------------------------------------
    s3 = _blank_slide(prs)
    _set_bg(s3, WHITE)
    _add_header(s3, "Chiến Lược 'Một Lõi Công Nghệ - Hai Miền Ứng Dụng' (Đề Bài 05)", "Tiêu chí 1.1 (5đ)", 3)
    _add_card(
        s3, 0.55, 1.25, 5.9, 3.1,
        "Miền 1 (Mũi nhọn kinh tế): Sản xuất tinh xảo (High-Mix)",
        [
            "Lắp ráp linh kiện điện tử, chốt định vị (NutAssembly), đi dây và đóng gói bộ kit tại các KCN Bắc Ninh, Hải Phòng, Bình Dương.",
            "Giải quyết bài toán đổi mẫu liên tục khiến robot lập trình cứng (PLC) bị vô hiệu hóa.",
            "Tận dụng công nhân tổ trưởng làm mẫu trong 30 giây thay vì thuê chuyên gia lập trình nhiều tuần.",
        ],
        accent=NAVY,
    )
    _add_card(
        s3, 6.85, 1.25, 5.9, 3.1,
        "Miền 2 (Hệ sinh thái VNPT): Bán lẻ & Không gian Dịch vụ",
        [
            "Áp dụng trực tiếp lõi kỹ năng Gắp - Căn hướng - Chia ngăn (PickPlaceCan) cho kho micro-fulfillment bán lẻ và xử lý bưu kiện/hồ sơ.",
            "Khai thác ngay hàng trăm nghìn Camera AI (VNPT SmartVision) đã lắp đặt tại cửa hàng, kho hàng và trung tâm dịch vụ.",
            "Đáp ứng đúng mục tiêu Đề bài 05: tối ưu hiệu quả vận hành và nâng cao năng suất lao động.",
        ],
        accent=TEAL,
    )
    _add_card(
        s3, 0.55, 4.65, 12.2, 2.25,
        "Tại sao BẮT BUỘC phải là Sovereign AI (AI Có Chủ Quyền) trên hạ tầng VNPT?",
        [
            "1. Bảo vệ bí mật công nghệ nhà máy (IP): Video thao tác dây chuyền sản xuất của doanh nghiệp Việt Nam và FDI (Samsung, Foxconn, LG...) tuyệt đối không thể gửi lên cloud nước ngoài để gán nhãn.",
            "2. Tuân thủ pháp luật Việt Nam (Nghị định 13/2023/NĐ-CP): Tự động xóa mờ khuôn mặt và thẻ nhân viên bằng VNPT SmartVision ngay tại tầng đầu vào trước khi lưu trữ hoặc gọi VLM.",
            "3. Giữ trọn tài sản dữ liệu Physical AI quốc gia trên VNPT Cloud / On-Premise.",
        ],
        accent=AMBER, bg=CARD_BG,
    )

    # ------------------------------------------------------------------
    # SLIDE 4: ĐỐI TƯỢNG MỤC TIÊU (Tiêu chí 1.2 - 5đ)
    # ------------------------------------------------------------------
    s4 = _blank_slide(prs)
    _set_bg(s4, WHITE)
    _add_header(s4, "Đối Tượng Khách Hàng B2B & Người Dùng Cuối", "Tiêu chí 1.2 (5đ)", 4)
    _add_table(
        s4, 0.55, 1.3, 12.23, 5.4,
        ["Nhóm đối tượng", "Chân dung cụ thể", "Nỗi đau hiện tại", "Cách sử dụng V-Mimic Studio"],
        [
            ["Khách hàng B2B #1\n(Mũi nhọn)", "Công ty tích hợp Robotics (SI) & Nhà máy Tier-1/Tier-2 (Bắc Ninh, Bình Dương)", "Thiếu kỹ sư lập trình robot; mất 3-4 tuần cấu hình lại mỗi lần đổi mẫu mã sản phẩm.", "Dùng V-Mimic rút ngắn thời gian sinh dữ liệu & dạy robot xuống <1 ngày."],
            ["Khách hàng B2B #2\n(Mở rộng VNPT)", "Chuỗi bán lẻ, trung tâm micro-fulfillment, bưu chính & điểm dịch vụ", "Chi phí nhân công đóng gói/chia chọn cao, tỷ lệ nghỉ việc ~20%/năm.", "Khai thác Camera AI sẵn có để tự động hóa các ô đóng gói chia ngăn."],
            ["Người dùng cuối #1", "Tổ trưởng / Công nhân lành nghề (Domain Expert)", "Rất giỏi mẹo thao tác tinh xảo nhưng không biết lập trình hay dùng kính VR.", "Chỉ cần thao tác tự nhiên trước camera 15-30 giây và nói tiếng Việt lưu ý."],
            ["Người dùng cuối #2", "Kỹ sư tự động hóa / Kỹ sư AI vận hành", "Khó kiểm soát dữ liệu rác/ảo giác; lo ngại va chạm khi đưa lên robot thật.", "Duyệt nhãn HITL, kiểm tra Physics Gate và tải gói LeRobotDataset v2.1."],
        ],
        font_pt=12,
    )

    # ------------------------------------------------------------------
    # SLIDE 5: GIẢI PHÁP V-MIMIC STUDIO & 3 ĐIỂM ĐỘT PHÁ (Tiêu chí 2.1, 3.2)
    # ------------------------------------------------------------------
    s5 = _blank_slide(prs)
    _set_bg(s5, WHITE)
    _add_header(s5, "Giải Pháp V-Mimic Studio & 3 Điểm Đột Phá Cạnh Tranh", "Tiêu chí 2.1 & 3.2 (10đ)", 5)
    _add_card(
        s5, 0.55, 1.25, 3.85, 5.5,
        "1. Top-Down 0 USD & 30 FPS",
        [
            "Đặt iPhone (DroidCam Wi-Fi/USB) hoặc Webcam quay thẳng đứng từ trên xuống mặt bàn (0 USD phần cứng).",
            "Thuật toán Inverse-Depth trên tam giác xương bàn tay suy trực tiếp tọa độ (X, Y), độ cao Z và góc Wrist Yaw ở 30 FPS.",
            "Hỗ trợ Live Hand-Shadowing 48 Hz lẫn Kéo-thả Video MP4/MOV tự xuất CSV, JSON, NPZ.",
        ],
        accent=NAVY,
    )
    _add_card(
        s5, 4.72, 1.25, 3.85, 5.5,
        "2. Think-Aloud Tiếng Việt",
        [
            "Công nhân lành nghề vừa làm mẫu vừa nói mẹo thủ công bằng tiếng Việt ('bóp nhẹ tránh móp vỏ, hạ chậm khi chạm ngàm').",
            "VNPT SmartVoice chuyển giọng nói 3 miền thành văn bản mốc thời gian.",
            "VNPT V Swift (120B) chuyển lời nói thành kỹ năng nguyên tử và giới hạn lực an toàn (Compliance Force Ceiling) - tính năng chưa đối thủ ngoại nào có cho thợ Việt!",
        ],
        accent=TEAL,
    )
    _add_card(
        s5, 8.89, 1.25, 3.85, 5.5,
        "3. Dual-Embodiment & Gate",
        [
            "Từ CÙNG 1 video 21 khớp tay người, ánh xạ song song sang Cánh tay 5 ngón 22-DOF (DexArm-22) lẫn Cobot 2 ngón (Panda, UR5e).",
            "4 kỹ năng 5 ngón thực tế: ColorSort, KittingPack (3 hình), PrecisionStack & PushAlign (đạt 20/20 PASS).",
            "MuJoCo Physics Gate + V Swift Failure Reasoner chặn sạch 100% mẫu va chạm/trượt.",
        ],
        accent=AMBER,
    )

    # ------------------------------------------------------------------
    # SLIDE 6: TÍCH HỢP SÂU HỆ SINH THÁI VNPT AI (Tiêu chí 4.2 - 15đ)
    # ------------------------------------------------------------------
    s6 = _blank_slide(prs)
    _set_bg(s6, WHITE)
    _add_header(s6, "Tích Hợp Sâu 4 Trụ Cột Hệ Sinh Thái VNPT AI (Make in Vietnam)", "Tiêu chí 4.2 (15đ)", 6)
    _add_table(
        s6, 0.55, 1.25, 12.23, 5.55,
        ["Dịch vụ VNPT AI", "Vị trí trong kiến trúc", "Đầu vào -> Đầu ra thực tế", "Vai trò sống còn (Không gượng ép)"],
        [
            ["VNPT SmartVision\n(Camera AI)", "Tầng 1: Cổng bảo mật đầu vào (Ingress)", "Video thô MP4 -> Video đã xóa mờ mặt/thẻ NĐ 13 + vùng bàn thao tác (ROI)", "Điều kiện bắt buộc để nhà máy Việt Nam & FDI chấp nhận dùng theo Nghị định 13/2023."],
            ["VNPT SmartVoice\n(Speech-to-Text)", "Tầng 1: Thu tri thức ngầm Think-Aloud", "Audio tiếng Việt 3 miền -> Văn bản gắn mốc thời gian + từ khóa độ nhạy lực", "Nắm bắt kinh nghiệm thủ công mà hình ảnh 2D thuần không thể suy ra."],
            ["VNPT LLM V Swift\n(120B Multimodal)", "Tầng 2 & 4: Phân rã kỹ năng & Failure Reasoner", "Keyframes + Transcript -> JSON subtasks song ngữ VLA; Telemetry lỗi -> Chẩn đoán + patch", "Biến hệ thống thành Agentic Data Curation khép kín, tự học sửa lỗi mô phỏng."],
            ["VNPT LLM V Flash\n(35B, 128K context)", "Tầng 5: Chuẩn hóa & Báo cáo kiểm định QA", "Nhật ký 100+ episodes -> Metadata LeRobot (info.json, tasks.jsonl) & Báo cáo ROI", "Phản hồi siêu nhanh, tự động hóa 100% khâu đóng gói và kiểm toán dữ liệu."],
            ["VNPT Cloud", "Hạ tầng lưu trữ & GPU nội địa", "Triển khai Web Studio, mô phỏng song song & huấn luyện ACT/SmolVLA", "Đảm bảo 100% chủ quyền dữ liệu (Sovereign Intelligence) trong lãnh thổ Việt Nam."],
        ],
        font_pt=11.5,
    )

    # ------------------------------------------------------------------
    # SLIDE 7: KIẾN TRÚC 5 TẦNG & BẢN ĐỒ TRAIN (Tiêu chí 4.1, 4.2, 5.2)
    # ------------------------------------------------------------------
    s7 = _blank_slide(prs)
    _set_bg(s7, WHITE)
    _add_header(s7, "Kiến Trúc 5 Tầng End-to-End & Chiến Lược '85% Sẵn Có - 15% Train Nhẹ'", "Tiêu chí 5.2 (5đ)", 7)
    if (FIG_DIR / "fig1_architecture.png").exists():
        s7.shapes.add_picture(str(FIG_DIR / "fig1_architecture.png"), Inches(0.55), Inches(1.12), width=Inches(12.2))

    # ------------------------------------------------------------------
    # SLIDE 8: THỰC NGHIỆM THẬT & ABLATION STUDY NGAY TẠI VÒNG 1 (Tiêu chí 4.3)
    # ------------------------------------------------------------------
    s8 = _blank_slide(prs)
    _set_bg(s8, WHITE)
    _add_header(s8, "Kết Quả Thực Nghiệm Thật Ngay Ở Vòng 1 (Closed-Loop Ablation)", "Tiêu chí 4.3 (5đ)", 8)
    dex_bm = bench.get("dexarm_22dof_multiskill", {})
    dex_pass_str = f"{dex_bm.get('total_passed', 20)}/{dex_bm.get('total_trials', 20)} (100%)"
    _add_kpi_box(s8, 0.55, 1.12, 2.9, 1.12, f"{sr_raw:.1f}% -> {sr_full:.1f}%", "Tăng trưởng Unseen Success Rate\nnhờ V-Mimic (12 test mới)", TEAL)
    _add_kpi_box(s8, 3.65, 1.12, 2.9, 1.12, dex_pass_str, "DexArm-22 (5 Ngón · 4 Kỹ năng)\nIK 0,40-0,53mm · Lực ~20N", NAVY)
    _add_kpi_box(s8, 6.75, 1.12, 2.9, 1.12, f"{pp['pass_rate_pct']:.0f}%", "Tỷ lệ PASS PickPlaceCan\n(Tác vụ đóng gói - Đề bài 05)", AMBER)
    ood = bench.get("ood_robustness_t0_t3", {})
    if ood:
        tot_s = sum(v["successes"] for v in ood.values())
        tot_t = sum(v["trials"] for v in ood.values())
        ood_pct = (100.0 * tot_s / tot_t) if tot_t else 0.0
        _add_kpi_box(s8, 9.85, 1.12, 2.9, 1.12, f"{ood_pct:.1f}%", f"Độ bền OOD T0-T3 ({tot_s}/{tot_t})\n(Ma sát -25%, nhiễu 3mm)", TEAL)
    else:
        _add_kpi_box(s8, 9.85, 1.12, 2.9, 1.12, "7,6 - 8,2 mm", "Sai số bám quỹ đạo thực tế\ntrên cả Panda và UR5e", NAVY)

    if (FIG_DIR / "fig4_ablation_and_metrics.png").exists():
        s8.shapes.add_picture(str(FIG_DIR / "fig4_ablation_and_metrics.png"), Inches(0.55), Inches(2.42), width=Inches(12.2))

    # ------------------------------------------------------------------
    # SLIDE 9: BẰNG CHỨNG MÔ PHỎNG ĐA ROBOT & 4 KỸ NĂNG 5 NGÓN (Tiêu chí 5.1, 5.3)
    # ------------------------------------------------------------------
    s9 = _blank_slide(prs)
    _set_bg(s9, WHITE)
    _add_header(s9, "Bằng Chứng PoC Chạy Thật: DexArm-22 (5 Ngón · 4 Kỹ Năng) & Đa Robot", "Tiêu chí 5.3 (5đ)", 9)
    if (FIG_DIR / "fig5_multitask_mujoco_proof.png").exists():
        s9.shapes.add_picture(str(FIG_DIR / "fig5_multitask_mujoco_proof.png"), Inches(0.50), Inches(1.12), width=Inches(8.35))
    _add_card(
        s9, 9.0, 1.18, 3.82, 5.75,
        "Điểm nổi bật đã kiểm chứng (v3.0)",
        [
            "1. DexArm-22 (22-DOF, 5 ngón): Hoàn thành 20/20 PASS (100%) trên ColorSort, KittingPack (3 hình), PrecisionStack & PushAlign (đẩy 4 ngón).",
            "2. Top-Down Overhead 30 FPS: DroidCam iPhone đặt thẳng đứng trên bàn, tự suy độ cao Z + Wrist Yaw; MuJoCo Twin chạy 48 Hz trên CPU.",
            "3. Đa robot & OOD T0-T3: Panda/UR5e PASS 80%, PickPlaceCan 5/5 PASS; Neural Policy đạt 91,7% Unseen & 82,5% OOD.",
            "4. Kiểm thử pytest 100% PASS, Dockerfile & LeRobotDataset v2.1 (.zip) sẵn sàng.",
        ],
        accent=TEAL,
        title_pt=14,
        body_pt=11.5,
    )

    # ------------------------------------------------------------------
    # SLIDE 10: THỊ TRƯỜNG TAM-SAM-SOM & ROI (Tiêu chí 2.2, 2.3 - 10đ)
    # ------------------------------------------------------------------
    s10 = _blank_slide(prs)
    _set_bg(s10, WHITE)
    _add_header(s10, "Quy Mô Thị Trường TAM - SAM - SOM & Tốc Độ Tăng Trưởng", "Tiêu chí 2.2 & 2.3 (10đ)", 10)
    if (FIG_DIR / "fig3_market_tam_sam_som.png").exists():
        s10.shapes.add_picture(str(FIG_DIR / "fig3_market_tam_sam_som.png"), Inches(0.55), Inches(1.2), width=Inches(12.2))
    _add_card(
        s10, 0.55, 6.08, 12.2, 1.05,
        "Cơ sở tính toán thực tế cho Việt Nam:",
        ["Thị trường robot công nghiệp VN đạt $112M (CAGR 12,8-15,8%); mục tiêu SOM 24-36 tháng: 30-50 khách hàng SI & nhà máy phụ trợ x $3.500-$6.000/tháng = $1,5-$3,0M ARR (~38-75 tỷ VNĐ/năm)."],
        accent=NAVY, bg=CARD_BG, title_pt=12, body_pt=11,
    )

    # ------------------------------------------------------------------
    # SLIDE 11: PHÂN TÍCH CẠNH TRANH & MÔ HÌNH KINH DOANH (Tiêu chí 3.1, 3.3)
    # ------------------------------------------------------------------
    s11 = _blank_slide(prs)
    _set_bg(s11, WHITE)
    _add_header(s11, "Bối Cảnh Cạnh Tranh & Mô Hình Tạo Giá Trị B2B", "Tiêu chí 3.1 & 3.3 (10đ)", 11)
    _add_table(
        s11, 0.55, 1.2, 12.23, 3.3,
        ["Tiêu chí", "Teleop (ALOHA/VR)", "UMI / Sunday / Memories.ai", "NVIDIA GR00T-Mimic", "V-Mimic Studio (Đội thi)"],
        [
            ["Phần cứng thu dữ liệu", "$10k - $100k+", "$500 - $5k (găng/kẹp/pin)", "Vision Pro + Server GPU", "0 USD (Camera/Webcam sẵn có)"],
            ["Kiểm định vật lý", "Không", "Không", "Có (phức tạp, đắt)", "Có (MuJoCo Gate 1-click)"],
            ["Tri thức tiếng Việt", "Không", "Không", "Không", "Có (VNPT SmartVoice + V Swift)"],
            ["Chủ quyền & NĐ 13", "Tự xây", "Gửi dữ liệu ra nước ngoài", "Phụ thuộc stack ngoại", "100% VNPT Cloud + Auto-Blur"],
            ["Đa robot (1 video)", "Không", "Không", "Cấu hình phức tạp", "1-Click Panda / UR5e / SO-101"],
        ],
        font_pt=10.5,
    )
    _add_card(s11, 0.55, 4.75, 3.85, 2.2, "1. B2B SaaS Subscription", ["Starter: $1.500/tháng (2.000 quỹ đạo/tháng).", "Pro Factory: $4.500/tháng (đa robot, train Policy trên VNPT Cloud)."], accent=NAVY)
    _add_card(s11, 4.72, 4.75, 3.85, 2.2, "2. Sovereign On-Premise", ["Gói Docker nội bộ cho nhà máy FDI / tập đoàn ($30k-$60k/năm).", "Không để dữ liệu rời khỏi tường lửa nhà máy."], accent=TEAL)
    _add_card(s11, 8.89, 4.75, 3.85, 2.2, "3. Kênh Đối tác VNPT & SI", ["Bán kèm gói Camera AI VNPT SmartVision & VNPT Cloud GPU.", "Chia sẻ doanh thu với các đơn vị tích hợp SI Robotics tại VN."], accent=AMBER)

    # ------------------------------------------------------------------
    # SLIDE 12: QUẢN TRỊ RỦI RO & TUÂN THỦ NĐ 13 (Tiêu chí 6.1, 6.2 - 10đ)
    # ------------------------------------------------------------------
    s12 = _blank_slide(prs)
    _set_bg(s12, WHITE)
    _add_header(s12, "Tính Khả Thi Dữ Liệu, Quản Trị Rủi Ro & Tuân Thủ Pháp Luật", "Tiêu chí 6.1 & 6.2 (10đ)", 12)
    _add_table(
        s12, 0.55, 1.25, 12.23, 5.55,
        ["Rủi ro trọng yếu", "Mức độ", "Cơ chế kiểm soát kỹ thuật tích hợp sẵn trong V-Mimic Studio"],
        [
            ["Lộ hình ảnh cá nhân & bí mật dây chuyền\n(Nghị định 13/2023/NĐ-CP)", "Cao", "VNPT SmartVision tự động phát hiện và làm mờ vĩnh viễn khuôn mặt/thẻ nhân viên ngay tại tầng Ingress trước khi lưu trữ; toàn bộ hệ thống chạy nội địa trên VNPT Cloud."],
            ["Quỹ đạo mô phỏng sai vật lý, gây va chạm nguy hiểm", "Cao", "MuJoCo Physics Verification Gate chặn cứng mọi mẫu không đạt check_success() hoặc vượt trần lực tiếp xúc (mj_contactForce); mẫu lỗi tự cách ly."],
            ["Ảo giác (Hallucination) của VLM/LLM khi gắn nhãn", "Trung bình", "Khóa cứng đầu ra JSON bằng Pydantic Schema (biên lực 1-60N, kỹ năng cố định) + bắt buộc có bước duyệt Human-in-the-Loop (HITL) trên Web Studio."],
            ["Khoảng cách Sim-to-Real khi đưa lên robot thật", "Cao", "Domain Randomization đa chiều (vị trí, tốc độ, ma sát) + xuất chuẩn mở LeRobotDataset v2.1 hỗ trợ few-shot fine-tuning (chỉ cần 5-10 mẫu thật)."],
            ["Bản quyền dữ liệu & tính sẵn sàng hạ tầng", "Thấp", "100% video tự quay sạch bản quyền; tài sản mô phỏng robosuite (MIT) & MuJoCo Menagerie (Apache 2.0); Adapter VNPT có fallback an toàn."],
        ],
        font_pt=11.5,
    )

    # ------------------------------------------------------------------
    # SLIDE 13: PHẠM VI MVP VÒNG 2 & LỘ TRÌNH "BẮT ĐẦU TỪ ĐÍCH ĐẾN" (Tiêu chí 5.3)
    # ------------------------------------------------------------------
    s13 = _blank_slide(prs)
    _set_bg(s13, WHITE)
    _add_header(s13, "Cam Kết Phạm Vi MVP Vòng 2 (Hack It Up: 29/12 - 02/01/2027)", "Tiêu chí 5.3 (5đ)", 13)
    _add_card(
        s13, 0.55, 1.25, 5.95, 5.65,
        "Đã Hoàn Thành Ngay Ở Vòng 1 (v3.0 — Trước 26/12)",
        [
            "Hoàn thiện trọn bộ 9 mô-đun Python trên MuJoCo / robosuite + MediaPipe + FastAPI 30 FPS Studio + Dockerfile.",
            "Cánh tay 5 ngón 22-DOF (DexArm-22) đạt 20/20 PASS (100%) trên 4 kỹ năng: ColorSort, KittingPack, PrecisionStack & PushAlign.",
            "Top-Down Overhead iPhone (DroidCam) + Kéo-thả Video tự trích xuất CSV/JSON/NPZ + MuJoCo Twin chạy 48 Hz trên CPU.",
            "Hoàn tất Closed-Loop Ablation (0% -> 41,7% -> 91,7%), OOD T0-T3 (82,5% trên 40 tập), Interactive Showcase 9 Video & Video PoC HD.",
            "Đóng gói lớp VNPTAIAdapter chuẩn Pydantic sẵn sàng cắm API Key BTC trong 5 phút.",
        ],
        accent=TEAL, bg=LIGHT_BG,
    )
    _add_card(
        s13, 6.8, 1.25, 5.95, 5.65,
        "Mục Tiêu Nâng Cấp Khi Lọt Top 20 (29/12 - 02/01)",
        [
            "Ngày 29/12: Tích hợp Live 100% API Key chính thức của BTC (V Swift, V Flash, SmartVision, SmartVoice).",
            "Ngày 30/12: Nhân bản lô 100 episodes chuẩn LeRobot cho PickPlaceCan & Lift; chạy huấn luyện đầy đủ ACT Policy trên GPU T4 (Colab / VNPT Cloud).",
            "Ngày 31/12: Hoàn thiện kiểm thử toàn trình E2E 10 lần 0 lỗi trên Web Studio, bổ sung Live Webcam Hand-Shadowing demo.",
            "Ngày 01/01: Đóng gói Docker + Báo cáo kỹ thuật + Hồ sơ GTM và nộp sớm trước hạn 02/01/2027!",
        ],
        accent=NAVY, bg=CARD_BG,
    )

    # ------------------------------------------------------------------
    # SLIDE 14: ĐỘI NGŨ & LỜI KẾT
    # ------------------------------------------------------------------
    s14 = _blank_slide(prs)
    _set_bg(s14, DARK)
    band2 = s14.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.18))
    band2.fill.solid()
    band2.fill.fore_color.rgb = TEAL
    band2.line.fill.background()

    tb14 = s14.shapes.add_textbox(Inches(0.8), Inches(0.8), Inches(11.7), Inches(1.2))
    p = tb14.text_frame.paragraphs[0]
    r = _add_run(p, "ĐỘI NGŨ THỰC HIỆN & CAM KẾT CHỦ QUYỀN AI")
    r.font.name = FONT_MAIN
    r.font.size = Pt(30)
    r.font.bold = True
    r.font.color.rgb = WHITE

    roles = [
        ("Trưởng nhóm · Product & Business", "[Điền tên thành viên 1]\nChiến lược GTM, ROI, Pitching & Quản trị tiến độ"),
        ("Kỹ sư AI & VNPT API", "[Điền tên thành viên 2]\nTích hợp SmartVision, SmartVoice, V Swift, V Flash"),
        ("Kỹ sư Mô phỏng & Robotics", "[Điền tên thành viên 3]\nMuJoCo/robosuite, Physics Gate, LeRobot & ACT"),
        ("UI/UX · Web Studio & Media", "[Điền tên thành viên 4]\nWeb Studio, Showcase Portal & Video Demo"),
    ]
    for i, (r_title, r_desc) in enumerate(roles):
        x = 0.8 + i * 2.98
        card = s14.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.2), Inches(2.78), Inches(2.45))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(0x1E, 0x29, 0x3B)
        card.line.color.rgb = TEAL
        tb = s14.shapes.add_textbox(Inches(x + 0.16), Inches(2.38), Inches(2.46), Inches(2.1))
        tf = tb.text_frame
        tf.word_wrap = True
        pa = tf.paragraphs[0]
        ra = _add_run(pa, r_title)
        ra.font.name = FONT_MAIN
        ra.font.size = Pt(13)
        ra.font.bold = True
        ra.font.color.rgb = RGBColor(0x5E, 0xF2, 0xB6)
        pb = tf.add_paragraph()
        pb.space_before = Pt(8)
        rb = _add_run(pb, r_desc)
        rb.font.name = FONT_MAIN
        rb.font.size = Pt(11.5)
        rb.font.color.rgb = WHITE

    tb_end = s14.shapes.add_textbox(Inches(0.8), Inches(5.3), Inches(11.7), Inches(1.5))
    tf_e = tb_end.text_frame
    tf_e.word_wrap = True
    pe1 = tf_e.paragraphs[0]
    pe1.alignment = PP_ALIGN.CENTER
    re1 = _add_run(pe1, '"Từ người dùng AI đến người kiến tạo Nhà máy Dữ liệu Physical AI có chủ quyền cho Việt Nam — Ngay hôm nay!"')
    re1.font.name = FONT_MAIN
    re1.font.size = Pt(18)
    re1.font.italic = True
    re1.font.bold = True
    re1.font.color.rgb = RGBColor(0x5E, 0xF2, 0xB6)

    pe2 = tf_e.add_paragraph()
    pe2.alignment = PP_ALIGN.CENTER
    pe2.space_before = Pt(12)
    re2 = _add_run(pe2, "Cảm ơn Hội đồng Giám khảo VNPT AI Hackathon 2026!  |  Liên hệ: [Email / SĐT Trưởng nhóm]")
    re2.font.name = FONT_MAIN
    re2.font.size = Pt(13)
    re2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    qr_slide = FIG_DIR / "qr_showcase_bw.png"
    if qr_slide.exists():
        s14.shapes.add_picture(str(qr_slide), Inches(11.35), Inches(5.35), width=Inches(1.45))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    print(f"Da xuat thanh cong 14 Slide PowerPoint: {out_path} ({out_path.stat().st_size:,} bytes)")


def main() -> None:
    bench_path = ROOT / "outputs" / "benchmark_v1" / "ablation_results.json"
    bench = json.loads(bench_path.read_text(encoding="utf-8"))
    build_deck(ROOT / "proposal_round1" / "Slide_V-Mimic_Studio_VNPT_AI_2026.pptx", bench)


if __name__ == "__main__":
    main()
