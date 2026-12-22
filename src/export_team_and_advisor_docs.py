"""
Xuất bộ 3 tài liệu Microsoft Word (.docx) thuần TRẮNG ĐEN chuẩn văn bản học thuật Việt Nam:
  - Font: Times New Roman, chữ đen #000000, nền trắng 100% (không màu sắc, không tô nền)
  - Không có ký hiệu đầu dòng (không bullet, không gạch đầu dòng)
  - Không có icon / emoji
  - Không có header, không có footer
  - Canh lề A4 chuẩn, bảng kẻ khung đen mảnh sạch sẽ, không ngắt dòng giữa bảng

Gồm 3 file trong `team_docs/`:
  1. 01_Thu_Moi_GVHD_VNPT_AI_2026.docx
  2. 02_Tong_Quan_Du_An_Cho_Thanh_Vien.docx
  3. 03_Phan_Cong_Cong_Viec_Va_Lich_Trinh_Team.docx

Chạy bằng: .\.venv\Scripts\python.exe src\export_team_and_advisor_docs.py
"""

from __future__ import annotations

from pathlib import Path

import cv2
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

BLACK = RGBColor(0x00, 0x00, 0x00)


def _disable_headers_footers(doc: Document) -> None:
    """Bỏ hoàn toàn header và footer (không tạo tệp header/footer XML, đặt khoảng cách = 0)."""
    for sec in doc.sections:
        sec.header_distance = Cm(0)
        sec.footer_distance = Cm(0)
        sectPr = sec._sectPr
        for tag in ("w:headerReference", "w:footerReference"):
            for el in list(sectPr.findall(qn(tag))):
                sectPr.remove(el)


def _init_bw_doc(top_cm: float = 2.0, bottom_cm: float = 2.0, left_cm: float = 2.5, right_cm: float = 2.0) -> Document:
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.font.color.rgb = BLACK
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.2

    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(top_cm)
        sec.bottom_margin = Cm(bottom_cm)
        sec.left_margin = Cm(left_cm)
        sec.right_margin = Cm(right_cm)

    _disable_headers_footers(doc)
    return doc


def _set_cell_margins(cell, top=75, bottom=75, left=100, right=100) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for name, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table, visible: bool = True) -> None:
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    if visible:
        xml = (
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            "</w:tblBorders>"
        )
    else:
        xml = (
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
            '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
            "</w:tblBorders>"
        )
    tblPr.append(parse_xml(xml))


def _add_title(doc: Document, title: str, subtitle: str | None = None) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    r.bold = True
    r.font.name = "Times New Roman"
    r.font.size = Pt(14.5)
    r.font.color.rgb = BLACK

    if subtitle:
        ps = doc.add_paragraph()
        ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ps.paragraph_format.space_after = Pt(8)
        rs = ps.add_run(subtitle)
        rs.italic = True
        rs.font.name = "Times New Roman"
        rs.font.size = Pt(11)
        rs.font.color.rgb = BLACK


def _add_heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Times New Roman"
    r.font.size = Pt(12.5)
    r.font.color.rgb = BLACK


def _add_para(
    doc: Document,
    bold_lead: str = "",
    body: str = "",
    indent_cm: float = 0.0,
    justify: bool = True,
    font_size_pt: float = 12.0,
    space_after_pt: float = 5.0,
) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else WD_ALIGN_PARAGRAPH.LEFT
    if indent_cm > 0:
        p.paragraph_format.first_line_indent = Cm(indent_cm)
    p.paragraph_format.space_after = Pt(space_after_pt)
    if bold_lead:
        r1 = p.add_run(bold_lead)
        r1.bold = True
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(font_size_pt)
        r1.font.color.rgb = BLACK
    if body:
        r2 = p.add_run(body)
        r2.font.name = "Times New Roman"
        r2.font.size = Pt(font_size_pt)
        r2.font.color.rgb = BLACK


def _add_bw_box(doc: Document, title: str, lines: list[tuple[str, str]], font_size_pt: float = 11.0) -> None:
    """Hộp tóm tắt viền đen mảnh, nền trắng 100%, không tô màu, không bullet."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl, visible=True)
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.5)
    _set_cell_margins(cell, top=90, bottom=90, left=140, right=140)

    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_after = Pt(4)
    rt = p0.add_run(title)
    rt.bold = True
    rt.font.name = "Times New Roman"
    rt.font.size = Pt(font_size_pt + 0.5)
    rt.font.color.rgb = BLACK

    for idx, (lead, txt) in enumerate(lines):
        p = cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(2 if idx < len(lines) - 1 else 0)
        p.paragraph_format.line_spacing = 1.15
        if lead:
            r1 = p.add_run(lead)
            r1.bold = True
            r1.font.name = "Times New Roman"
            r1.font.size = Pt(font_size_pt)
            r1.font.color.rgb = BLACK
        r2 = p.add_run(txt)
        r2.font.name = "Times New Roman"
        r2.font.size = Pt(font_size_pt)
        r2.font.color.rgb = BLACK

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def _add_bw_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths_cm: list[float],
    font_size_pt: float = 10.5,
) -> None:
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl, visible=True)

    # Header row (nền trắng, chữ đen in đậm, lặp header nếu sang trang)
    hdr_trPr = tbl.rows[0]._tr.get_or_add_trPr()
    hdr_trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    hdr_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.width = Cm(col_widths_cm[c_idx])
        _set_cell_margins(cell, top=75, bottom=75, left=95, right=95)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h_text)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size_pt)
        r.font.color.rgb = BLACK

    for r_idx, row in enumerate(rows):
        trPr = tbl.rows[r_idx + 1]._tr.get_or_add_trPr()
        trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.width = Cm(col_widths_cm[c_idx])
            _set_cell_margins(cell, top=65, bottom=65, left=95, right=95)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(font_size_pt)
            r.font.color.rgb = BLACK
            if c_idx == 0:
                r.bold = True

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


# ============================================================================
# FILE 1: THƯ MỜI GIẢNG VIÊN HƯỚNG DẪN (THUẦN TRẮNG ĐEN, GỌN ĐẸP 1 TRANG A4)
# ============================================================================


def build_advisor_invitation(out_path: Path) -> None:
    doc = _init_bw_doc(top_cm=1.7, bottom_cm=1.7, left_cm=2.4, right_cm=2.0)

    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_date.paragraph_format.space_after = Pt(6)
    rd = p_date.add_run("[Hà Nội / TP.HCM], ngày ... tháng 12 năm 2026")
    rd.italic = True
    rd.font.name = "Times New Roman"
    rd.font.size = Pt(11.5)
    rd.font.color.rgb = BLACK

    _add_title(
        doc,
        "THƯ MỜI GIẢNG VIÊN HƯỚNG DẪN",
        'Cuộc thi VNPT AI Hackathon 2026: "Sovereign Intelligence, NOW!" (Track 1: The Dreamer - Physical AI)',
    )

    _add_para(doc, "Kính gửi: ", "Thầy/Cô [Học hàm, Học vị + Họ và tên Giảng viên]", justify=False, space_after_pt=2)
    _add_para(doc, "Đơn vị: ", "[Khoa / Viện / Bộ môn - Tên Trường Đại học]", justify=False, space_after_pt=8)

    _add_para(
        doc,
        "",
        "Chúng em là nhóm sinh viên năm nhất [Tên Khoa/Trường], gồm [số lượng, ví dụ: 4] thành viên thuộc đội thi "
        "[Tên đội]. Hiện tại, nhóm chúng em đang đăng ký tham gia cuộc thi VNPT AI Hackathon 2026 tại bảng đấu "
        "Track 1 - The Dreamer (Đề bài 05: Physical AI) với mong muốn xây dựng một giải pháp AI thực tiễn có chiều sâu "
        "kỹ thuật và tính ứng dụng cao tại Việt Nam.",
        indent_cm=0.8,
        font_size_pt=11.5,
    )

    _add_bw_box(
        doc,
        "TÓM TẮT ĐỀ TÀI: V-MIMIC STUDIO - NHÀ MÁY DỮ LIỆU PHYSICAL AI CÓ CHỦ QUYỀN",
        [
            (
                "Bài toán: ",
                "Việc tự động hóa các thao tác sản xuất và đóng gói khéo léo lặp lại bằng Robot AI đang bị nghẽn tại khâu thu thập dữ liệu (phương pháp teleoperation tiêu tốn 120 đến 340 USD mỗi giờ, cần phần cứng robot đắt đỏ và không thể gửi video dây chuyền ra máy chủ nước ngoài theo Nghị định 13/2023/NĐ-CP).",
            ),
            (
                "Giải pháp: ",
                "V-Mimic Studio chuyển đổi trực tiếp video thao tác bàn tay quay từ camera đặt thẳng đứng trên mặt bàn (iPhone/Webcam) kèm lời thuyết minh tiếng Việt của công nhân lành nghề (0 USD phần cứng thu thập) thành hàng trăm quỹ đạo huấn luyện Robot AI đã kiểm định vật lý trên mô phỏng MuJoCo cho cả Cánh tay 5 ngón 22-DOF (DexArm-22) lẫn Cobot 2 ngón (Panda, UR5e), tích hợp hệ sinh thái VNPT AI (SmartVision, SmartVoice, V Swift, V Flash) và xuất chuẩn Hugging Face LeRobotDataset v2.1.",
            ),
            (
                "Tiến độ hiện tại: ",
                "Nhóm đã hoàn thiện toàn bộ gói nộp Vòng 1 (Phiên bản v3.0: Proposal Word, 14 Slide thuyết trình, Website Showcase 9 video, Real-Time Web Studio 30 FPS FastAPI và Video PoC có thuyết minh) cùng kết quả kiểm chứng thật trên MuJoCo không cần phần cứng: Cánh tay 5 ngón 22-DOF (DexArm-22) đạt 20/20 PASS (100%) trên 4 kỹ năng công nghiệp (ColorSort, KittingPack 3 hình, PrecisionStack và PushAlign đẩy 4 ngón; sai số IK 0,40-0,53 mm, lực ~20 N); PickPlaceCan đạt 5/5 PASS (100%); lô đa robot Panda/UR5e đạt 8/10 PASS; Ablation học máy vòng kín tăng tỷ lệ thành công Unseen từ 0,0% lên 91,7%; kiểm thử OOD T0-T3 đạt 82,5% (33/40 tập).",
            ),
        ],
        font_size_pt=10.5,
    )

    _add_para(
        doc,
        "",
        "Vì cả nhóm đều là sinh viên năm nhất, đã chủ động triển khai phần lập trình và mô phỏng cơ bản nhưng vẫn rất cần "
        "sự định hướng học thuật và kinh nghiệm chuyên môn để hoàn thiện đề tài chặt chẽ nhất trước Hội đồng Giám khảo, "
        "chúng em kính mời Thầy/Cô đồng hành cùng đội với vai trò Giảng viên Hướng dẫn. Cụ thể, nhóm mong nhận được "
        "sự góp ý ngắn gọn của Thầy/Cô ở ba mốc chính:",
        indent_cm=0.8,
        font_size_pt=11.5,
        space_after_pt=4,
    )

    _add_para(doc, "1. Rà soát Proposal Vòng 1 (trước ngày 26/12/2026): ", "Góp ý về tính chặt chẽ khoa học, phạm vi bài toán và cách trình bày theo thang điểm 100 của Ban Tổ Chức.", indent_cm=0.8, font_size_pt=11.5, space_after_pt=3)
    _add_para(doc, "2. Định hướng hoàn thiện MVP Vòng 2 (29/12/2026 - 02/01/2027): ", "Tư vấn phương pháp đánh giá mô phỏng, huấn luyện Policy và tính khả thi khi áp dụng tại doanh nghiệp.", indent_cm=0.8, font_size_pt=11.5, space_after_pt=3)
    _add_para(doc, "3. Góp ý phản biện vòng Chung kết (04/01 - 07/01/2027): ", "Gợi ý các câu hỏi chuyên sâu mà Hội đồng Giám khảo có thể đặt ra khi nhóm thuyết trình.", indent_cm=0.8, font_size_pt=11.5, space_after_pt=5)

    _add_para(
        doc,
        "",
        "Nhóm cam kết chủ động toàn bộ quá trình triển khai và chuẩn bị sẵn tài liệu tóm tắt trước mỗi buổi trao đổi "
        "nhằm tiết kiệm tối đa thời gian của Thầy/Cô (chỉ cần 1 đến 2 buổi góp ý ngắn khoảng 20 đến 30 phút trực tuyến hoặc trực tiếp). "
        "Nhóm xin gửi đính kèm bản đề xuất chi tiết để Thầy/Cô tiện tham khảo. Chúng em rất mong nhận được sự đồng hành của Thầy/Cô và xin kính chúc Thầy/Cô nhiều sức khỏe.",
        indent_cm=0.8,
        font_size_pt=11.5,
        space_after_pt=10,
    )

    # Khối liên hệ & chữ ký không viền
    tbl_sig = doc.add_table(rows=1, cols=2)
    tbl_sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl_sig, visible=False)
    c_l, c_r = tbl_sig.cell(0, 0), tbl_sig.cell(0, 1)
    c_l.width = Cm(9.5)
    c_r.width = Cm(7.0)

    pl = c_l.paragraphs[0]
    pl.paragraph_format.line_spacing = 1.15
    rl1 = pl.add_run("Thông tin liên hệ đại diện đội thi:\n")
    rl1.bold = True
    rl1.font.name = "Times New Roman"
    rl1.font.size = Pt(10.5)
    rl1.font.color.rgb = BLACK
    rl2 = pl.add_run(
        "Trưởng nhóm: [Họ và tên] (MSSV: [........])\n"
        "Lớp / Khoa: [................]\n"
        "Điện thoại / Zalo: [09xx xxx xxx]\n"
        "Email: [email@university.edu.vn]"
    )
    rl2.font.name = "Times New Roman"
    rl2.font.size = Pt(10.5)
    rl2.font.color.rgb = BLACK

    pr = c_r.paragraphs[0]
    pr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pr.paragraph_format.line_spacing = 1.15
    rr1 = pr.add_run("Trân trọng kính mời,\n")
    rr1.italic = True
    rr1.font.name = "Times New Roman"
    rr1.font.size = Pt(11)
    rr1.font.color.rgb = BLACK
    rr2 = pr.add_run("ĐẠI DIỆN ĐỘI THI [TÊN ĐỘI]\n\n\n")
    rr2.bold = True
    rr2.font.name = "Times New Roman"
    rr2.font.size = Pt(11)
    rr2.font.color.rgb = BLACK
    rr3 = pr.add_run("[Họ và tên Trưởng nhóm]")
    rr3.bold = True
    rr3.font.name = "Times New Roman"
    rr3.font.size = Pt(11)
    rr3.font.color.rgb = BLACK

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))


# ============================================================================
# FILE 2: CẨM NANG HIỂU NHANH DỰ ÁN CHO THÀNH VIÊN (THUẦN TRẮNG ĐEN)
# ============================================================================


def build_member_overview(out_path: Path, proof_img_color: Path) -> None:
    doc = _init_bw_doc(top_cm=2.0, bottom_cm=2.0, left_cm=2.5, right_cm=2.0)

    _add_title(
        doc,
        "TÀI LIỆU GIỚI THIỆU TỔNG QUAN DỰ ÁN: V-MIMIC STUDIO",
        "Tài liệu nội bộ dành cho thành viên đội thi - VNPT AI Hackathon 2026 (Track 1: The Dreamer - Physical AI)",
    )

    _add_bw_box(
        doc,
        "TÓM TẮT DỰ ÁN TRONG 30 GIÂY",
        [
            (
                "",
                "Thay vì đầu tư hàng trăm triệu đồng mua cánh tay robot và thiết bị cảm biến đeo tay để dạy robot thao tác nhà máy, "
                "V-Mimic Studio cho phép công nhân lành nghề chỉ cần quay video bàn tay làm mẫu bằng điện thoại hoặc webcam và nói tiếng Việt "
                "hướng dẫn các lưu ý kỹ thuật. Hệ thống tự động xóa mờ khuôn mặt bảo mật, phân tích từng bước thao tác bằng hệ sinh thái VNPT AI, "
                "sau đó nhân bản thành hàng trăm dữ liệu mô phỏng trong máy tính (MuJoCo) để huấn luyện Robot AI. Toàn bộ quy trình chạy trên máy tính, "
                "không cần phần cứng robot.",
            )
        ],
        font_size_pt=11.0,
    )

    _add_heading(doc, "1. Thông tin cuộc thi và mục tiêu của đội")
    _add_para(doc, "Cuộc thi: ", 'VNPT AI Hackathon 2026 với chủ đề "Sovereign Intelligence, NOW!" (Trí tuệ nhân tạo có chủ quyền do người Việt làm chủ).', indent_cm=0.7)
    _add_para(doc, "Đường đua và đề bài: ", "Track 1 - The Dreamer (xây dựng sản phẩm ứng dụng MVP dựa trên hệ sinh thái VNPT AI), chọn Đề bài 05: Physical AI (ứng dụng Robot AI và Camera AI nhằm tối ưu vận hành và nâng cao năng suất lao động).", indent_cm=0.7)
    _add_para(doc, "Cơ cấu giải thưởng Track 1: ", "Giải Nhất gồm 150 triệu đồng tiền mặt và 210 triệu đồng voucher VNPT AI/Cloud; Giải Nhì gồm 100 triệu đồng tiền mặt và 140 triệu đồng voucher; Giải Ba gồm 50 triệu đồng tiền mặt và 80 triệu đồng voucher.", indent_cm=0.7)
    _add_para(doc, "Bài học thực tế: ", "Đội Quán quân Track 1 mùa giải 2025 (Quarter Zip) cũng là nhóm sinh viên năm nhất. Yếu tố quyết định là giải quyết đúng vấn đề thực tế, sản phẩm demo chạy mượt và bám sát thang điểm 100 của Ban Tổ Chức.", indent_cm=0.7)

    _add_heading(doc, "2. Hệ thống hoạt động như thế nào? (Quy trình 5 bước)")
    _add_bw_table(
        doc,
        ["Bước", "Công đoạn", "Mô tả dễ hiểu", "Công nghệ sử dụng"],
        [
            ["Bước 1", "Quay video và ẩn danh", "Công nhân quay thao tác tay bằng điện thoại hoặc webcam kèm thuyết minh tiếng Việt. Hệ thống tự động làm mờ khuôn mặt để tuân thủ Nghị định 13/2023/NĐ-CP.", "VNPT SmartVision và VNPT SmartVoice"],
            ["Bước 2", "Phân tách bước và duyệt HITL", "AI xem video kết hợp lời nói để tách thành từng bước nhỏ (Vươn tới, Kẹp nhẹ, Nâng lên, Đặt vào vị trí) và suy ra giới hạn lực an toàn. Kỹ sư duyệt nhanh trước khi chạy.", "VNPT V Swift (120B) và giao diện HITL"],
            ["Bước 3", "Chuyển tay người thành robot ảo", "AI trích 21 điểm khớp bàn tay người rồi điều khiển cánh tay robot ảo trong mô phỏng làm theo. Từ cùng một video có thể xuất sang nhiều loại robot khác nhau (Panda, UR5e).", "Google MediaPipe và MuJoCo / robosuite"],
            ["Bước 4", "Nhân bản dữ liệu và lọc lỗi vật lý", "Từ 1 đến 3 lần làm mẫu, hệ thống đổi ngẫu nhiên vị trí vật thể để tạo hàng trăm tập dữ liệu. Cổng kiểm định vật lý (Physics Gate) tự loại bỏ mẫu bị trượt hoặc va chạm và AI giải thích nguyên nhân lỗi.", "Object-Centric Multiplier, MuJoCo Physics Gate và VNPT V Swift"],
            ["Bước 5", "Đóng gói và huấn luyện Robot AI", "Xuất toàn bộ dữ liệu sạch thành tệp chuẩn quốc tế LeRobot (.zip) để đưa lên Google Colab miễn phí chạy một lệnh huấn luyện mạng AI điều khiển robot.", "VNPT V Flash, Hugging Face LeRobot và ACT Policy"],
        ],
        col_widths_cm=[1.8, 3.2, 7.6, 3.9],
    )

    _add_heading(doc, "3. Cả nhóm có cần tự huấn luyện (train) mô hình AI phức tạp không?")
    _add_para(
        doc,
        "Câu trả lời là KHÔNG cần tự lập trình mạng nơ-ron từ đầu: ",
        "85% hệ thống sử dụng các mô hình đã huấn luyện sẵn và API của VNPT AI (MediaPipe bắt khớp tay, VNPT SmartVision ẩn danh khuôn mặt, VNPT SmartVoice nhận diện tiếng Việt, VNPT V Swift và V Flash phân tích bước và xuất báo cáo, MuJoCo chạy vật lý). "
        "Phần duy nhất cần huấn luyện ở Vòng 2 là mạng ACT Policy siêu nhẹ bằng đúng một tệp Notebook có sẵn (src/colab_train_act.ipynb) chạy trên Google Colab GPU T4 miễn phí trong khoảng 20 đến 30 phút.",
        indent_cm=0.7,
    )

    _add_heading(doc, "4. Kết quả chạy thử nghiệm thực tế (PoC v3.0) trên máy tính")
    _add_para(
        doc,
        "",
        "Hệ thống đã được lập trình và chạy thử nghiệm hoàn chỉnh trên máy tính Windows không có phần cứng robot. "
        "Kết quả thực nghiệm thực tế phiên bản v3.0: Cánh tay công nghiệp 5 ngón 22 bậc tự do (DexArm-22) đạt 20/20 PASS (100%) trên 4 kỹ năng công nghiệp sau kiểm định thả tay và lắng ổn định gồm phân loại 3 màu (ColorSort 5/5), đóng gói 3 hình khối với 3 tư thế Power/Tripod/Pinch (KittingPack 5/5), xếp chồng 2 tầng (PrecisionStack 5/5) và đẩy phẳng 4 ngón không kẹp (PushAlign 5/5) với sai số IK chỉ 0,40 đến 0,53 mm và lực tiếp xúc êm khoảng 20 N. "
        "Song song đó, tác vụ đóng gói chia ngăn PickPlaceCan đạt 5/5 PASS (100%, sai số 8,78 mm); lô đa robot Franka Panda và UR5e đạt 8/10 PASS; "
        "thực nghiệm Ablation học máy vòng kín trên 12 vị trí Unseen đạt 91,7% thành công (so với 0,0% khi chỉ dùng 2 demo gốc và 41,7% khi không lọc Physics Gate); "
        "kiểm thử OOD T0-T3 đạt 82,5% (33/40 tập); cùng giao diện Real-Time Studio 30 FPS (FastAPI) hỗ trợ DroidCam iPhone Top-Down Overhead và kéo thả video tự trích xuất dữ liệu.",
        indent_cm=0.7,
    )
    _add_para(
        doc,
        "Giải đáp nhanh - Kiến trúc Dual-Embodiment (Cánh tay 5 ngón DexArm-22 song hành cùng Cobot 2 ngón Panda/UR5e): ",
        "Trên cùng một đầu vào Camera Top-Down đặt thẳng đứng trên mặt bàn (tay gần camera là cao xa bàn, tay xa camera là sát bàn) đọc 21 khớp của cả 5 ngón tay, hệ thống xuất đồng thời dữ liệu cho cả Cánh tay 5 ngón 22-DOF (DexArm-22, chạy 48 Hz trên CPU) phục vụ thao tác khéo léo đa hình dạng lẫn Cobot 2 ngón công nghiệp (Panda, UR5e) tối ưu chi phí cho hơn 85% nhà máy SME Việt Nam.",
        indent_cm=0.7,
    )

    # Chuyển ảnh bằng chứng sang trắng đen (grayscale) trước khi nhúng vào file Word
    if proof_img_color.exists():
        bw_img_path = out_path.parent / "_tmp_proof_bw.png"
        img_gray = cv2.imread(str(proof_img_color), cv2.IMREAD_GRAYSCALE)
        if img_gray is not None:
            cv2.imwrite(str(bw_img_path), img_gray)
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_after = Pt(2)
            p_img.add_run().add_picture(str(bw_img_path), width=Inches(6.0))
            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_after = Pt(6)
            rc = p_cap.add_run("Hình 1: Kết quả mô phỏng thực tế trên MuJoCo (v3.0): 4 kỹ năng Cánh tay 5 ngón DexArm-22 (ColorSort, KittingPack, PrecisionStack, PushAlign - 20/20 PASS), UR5e Cross-Embodiment và V-Mimic Neural Policy tự hành Unseen.")
            rc.italic = True
            rc.font.name = "Times New Roman"
            rc.font.size = Pt(10)
            rc.font.color.rgb = BLACK
            bw_img_path.unlink(missing_ok=True)

    _add_heading(doc, "5. Giải nghĩa nhanh 8 thuật ngữ cốt lõi của dự án")
    _add_bw_table(
        doc,
        ["Thuật ngữ", "Giải thích ngắn gọn bằng ngôn ngữ thông thường"],
        [
            ["Physical AI", "Trí tuệ nhân tạo có khả năng hiểu quy luật vật lý và điều khiển thiết bị hoặc robot trong thế giới thực."],
            ["Teleoperation (Teleop)", "Phương pháp thu dữ liệu cũ: con người mặc thiết bị cảm biến hoặc kính VR điều khiển trực tiếp robot thật (tốn 120 đến 340 USD mỗi giờ)."],
            ["MuJoCo / robosuite", "Phần mềm mô phỏng vật lý (trọng lực, ma sát, va chạm) cho phép vận hành cánh tay robot ảo ngay trên máy tính cá nhân."],
            ["Cross-Embodiment", "Khả năng dùng cùng một video thao tác người để tạo dữ liệu huấn luyện cho nhiều loại robot khác nhau (Franka Panda, UR5e, SO-101)."],
            ["Physics Verification Gate", "Cổng kiểm định vật lý tự động kiểm tra xem quỹ đạo có hoàn thành nhiệm vụ, có bị trượt vật hay vượt quá ngưỡng lực an toàn không."],
            ["Think-Aloud Capture", "Cách ghi dữ liệu kết hợp giọng nói tiếng Việt của công nhân khi thao tác mẫu để giữ lại kinh nghiệm thực tế và giới hạn lực kẹp."],
            ["LeRobotDataset v2.1", "Định dạng dữ liệu robot chuẩn quốc tế của Hugging Face, giúp nạp trực tiếp vào các bộ khung huấn luyện Robot AI."],
            ["HITL (Human-in-the-Loop)", "Cơ chế cho phép kỹ sư kiểm tra và xác nhận lại nhãn kỹ năng do AI sinh ra trước khi xuất bộ dữ liệu cuối cùng."],
        ],
        col_widths_cm=[4.5, 12.0],
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))


# ============================================================================
# FILE 3: PHÂN CÔNG CÔNG VIỆC & LỊCH TRÌNH CHẠY NƯỚC RÚT (THUẦN TRẮNG ĐEN)
# ============================================================================


def build_roles_and_roadmap(out_path: Path) -> None:
    doc = _init_bw_doc(top_cm=2.0, bottom_cm=2.0, left_cm=2.5, right_cm=2.0)

    _add_title(
        doc,
        "PHÂN CÔNG CÔNG VIỆC VÀ LỊCH TRÌNH TRIỂN KHAI ĐỘI THI",
        "Dự án V-Mimic Studio - VNPT AI Hackathon 2026 (Thời gian: 22/12/2026 đến 07/01/2027)",
    )

    _add_bw_box(
        doc,
        "BA QUY TẮC BẮT BUỘC CỦA CUỘC THI MỌI THÀNH VIÊN CẦN GHI NHỚ",
        [
            ("1. Hạn nộp Vòng 1 là ngày 26/12/2026: ", "Toàn đội phải hoàn tất và nộp bài trước hạn ít nhất 4 đến 6 tiếng để tránh nghẽn hệ thống."),
            ("2. Khóa danh sách thành viên: ", "Không được phép thay đổi thành viên sau khi Ban Tổ Chức đã xác nhận đăng ký."),
            ("3. Chuẩn bị sớm cho Vòng 2 (hạn 02/01/2027): ", "Kết quả Vòng 2 quyết định thứ hạng xét giải và ưu tiên đội nộp sớm hơn nếu đồng điểm; toàn đội cần tận dụng ngày 27 và 28/12 để dựng sẵn phần lõi MVP."),
        ],
        font_size_pt=10.5,
    )

    _add_heading(doc, "1. Bảng phân công 4 vai trò chính trong nhóm")
    _add_bw_table(
        doc,
        ["Vai trò", "Thành viên", "Nhiệm vụ Vòng 1 (22/12 - 26/12)", "Nhiệm vụ Vòng 2 và Chung kết (27/12 - 07/01)"],
        [
            [
                "1. Trưởng nhóm - Product & Business",
                "[Điền tên]",
                "Đăng ký đội trên cổng BTC và gửi Thư mời GVHD. Hoàn thiện Proposal Word (proposal_v_mimic_full.md -> .docx) đủ 18 tiểu mục 100 điểm. Rà soát số liệu thị trường và ROI.",
                "Hoàn thiện phần Chiến lược tiếp cận thị trường (25 điểm Vòng 2). Trình bày chính phần Pitch Deck 10 phút và điều phối luyện tập 12 câu hỏi phản biện.",
            ],
            [
                "2. Kỹ sư AI & Tích hợp VNPT API",
                "[Điền tên]",
                "Kiểm tra danh mục API chính thức của BTC trên hackathon.vnptai.io. Quay 3 video bàn tay kèm tiếng Việt rõ nét để thử nghiệm MediaPipe và tính năng làm mờ khuôn mặt.",
                "Tích hợp API Key VNPT AI thật (V Swift, V Flash, SmartVision, SmartVoice) vào tệp .env ngay ngày 29/12. Kiểm thử độ ổn định JSON Schema để không lỗi lúc demo.",
            ],
            [
                "3. Kỹ sư Mô phỏng & Robotics",
                "[Điền tên]",
                "Chạy thử src/02_hand_to_robosuite.py (bao gồm chế độ webcam) và src/03_synthetic_multiplier.py. Mở rộng thử tác vụ PickPlaceCan hoặc NutAssemblyRound nếu kịp tiến độ.",
                "Sinh bộ dữ liệu 50 đến 100 quỹ đạo đạt chuẩn LeRobotDataset. Chạy tệp src/colab_train_act.ipynb trên Google Colab T4 miễn phí để lấy số liệu Success Rate thực tế.",
            ],
            [
                "4. Phụ trách UI/UX, Slide & Video",
                "[Điền tên]",
                "Thiết kế 14 slide thuyết trình theo proposal_round1/slide_outline_and_script.md. Quay màn hình Web Studio (src/app_studio.py) và dựng Video PoC dài 2,5 phút có phụ đề.",
                "Hoàn thiện giao diện Web Studio (src/app_studio.py) mượt mà, dễ dùng cho BGK. Dựng Video Demo 4 phút và phương án video dự phòng phòng trường hợp mất mạng.",
            ],
        ],
        col_widths_cm=[3.0, 2.2, 5.65, 5.65],
        font_size_pt=10.0,
    )

    _add_heading(doc, "2. Lịch trình chi tiết theo ngày (22/12/2026 - 07/01/2027)")
    _add_bw_table(
        doc,
        ["Thời gian", "Giai đoạn", "Mục tiêu hoàn thành bắt buộc"],
        [
            ["22/12/2026", "Khởi động", "Chốt danh sách đội trên cổng BTC. Gửi Thư mời GVHD. Cả nhóm đọc xong Tài liệu tổng quan dự án và họp 45 phút chốt phân công."],
            ["23/12/2026", "Vòng 1", "Điền thông tin đội và cập nhật Proposal (.docx) theo góp ý của GVHD. Quay 3 video bàn tay mẫu và chạy thử chế độ Webcam Hand-Shadowing."],
            ["24/12/2026", "Vòng 1", "Hoàn thiện bộ 14 Slide thuyết trình (chèn ảnh thật từ mô phỏng MuJoCo). Quay và dựng hoàn chỉnh Video PoC dài 2,5 phút."],
            ["25/12/2026", "Vòng 1", "Họp toàn đội rà soát chéo đủ 18 tiểu mục 100 điểm. Chỉnh sửa lỗi chính tả, trình bày và chốt bản cuối cùng trước 22 giờ."],
            ["26/12/2026", "Nộp Vòng 1", "Nộp Proposal (.docx và Slide) kèm Video PoC lên cổng BTC trước hạn ít nhất 4 đến 6 tiếng."],
            ["27 - 28/12/2026", "Chuẩn bị Vòng 2", "Sinh trước 50 đến 100 quỹ đạo sạch và chạy thử quy trình huấn luyện trên Google Colab T4 để chủ động thời gian."],
            ["29/12/2026", "Top 20 - Vòng 2", "Nhận kết quả Top 20 và API Key VNPT AI chính thức. Cắm API Key vào tệp .env và kiểm thử toàn bộ 4 dịch vụ VNPT AI."],
            ["30 - 31/12/2026", "Hoàn thiện MVP", "Khóa bảng số liệu đánh giá (Seen và Unseen). Nâng cấp Web Studio. Chạy kiểm thử toàn trình 10 lần không lỗi và quay Video Demo 4 phút."],
            ["01 - 02/01/2027", "Nộp Vòng 2", "Đóng gói sạch mã nguồn, Tài liệu kỹ thuật và Hồ sơ thương mại hóa. Nộp bài sớm vào tối 01/01 hoặc sáng 02/01 để nắm lợi thế."],
            ["04 - 07/01/2027", "Chung kết", "Công bố Top 05 ngày 04/01. Diễn tập thuyết trình 9 phút 30 giây và luyện 12 câu hỏi phản biện cùng GVHD. Thi Chung kết ngày 07/01."],
        ],
        col_widths_cm=[2.9, 2.9, 10.7],
        font_size_pt=10.0,
    )

    _add_heading(doc, "3. Hướng dẫn cài đặt và chạy thử trên máy tính thành viên")
    _add_para(
        doc,
        "",
        "Toàn bộ mã nguồn đã có sẵn trong thư mục dự án. Thành viên dùng Windows có thể chạy mở giao diện Web Studio "
        "bằng các câu lệnh sau trên PowerShell:",
        indent_cm=0.7,
        space_after_pt=4,
    )
    _add_bw_box(
        doc,
        "CÂU LỆNH CHẠY TRÊN WINDOWS POWERSHELL",
        [
            ("Bước 1 (Vào thư mục dự án): ", 'Set-Location -LiteralPath "d:\\[Project] VNPT-AI"'),
            ("Bước 2 (Chỉ chạy lần đầu trên máy mới): ", "uv venv --python 3.10 .venv  và  uv pip install --python .\\.venv\\Scripts\\python.exe -r src\\requirements.txt"),
            ("Bước 3 (Mở Real-Time Studio 30 FPS tại http://127.0.0.1:8000): ", ".\\.venv\\Scripts\\uvicorn.exe src.studio_server:app --host 127.0.0.1 --port 8000"),
        ],
        font_size_pt=10.0,
    )

    _add_heading(doc, "4. Danh mục tài liệu làm việc trong thư mục dự án")
    _add_para(doc, "1. proposal_round1/Proposal_V-Mimic_Studio_VNPT_AI_2026.docx: ", "Bản Word hoàn chỉnh Proposal Vòng 1 (v3.0, chỉ cần điền tên đội và thành viên).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "2. proposal_round1/slide_outline_and_script.md: ", "Dàn ý 14 Slide và kịch bản quay Video PoC dài 2,5 phút.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "3. Các tệp 01 đến 06 (*.md): ", "Kho dữ liệu nghiên cứu gốc gồm thể lệ, thang điểm 100, số liệu thị trường TAM-SAM-SOM, phân tích đối thủ và 12 câu hỏi phản biện.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "4. Thư mục src/: ", "Mã nguồn chạy thực tế gồm 9 mô-đun Python (01 đến 09 gồm DexArm-22 5 ngón + Real-Time FastAPI Studio 30 FPS + Export/Finalize) và sổ tay Google Colab (colab_train_act.ipynb).", indent_cm=0.7, space_after_pt=3)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))


# ============================================================================
# FILE 4: NHẬT KÝ CẬP NHẬT DỰ ÁN (UPDATE LOG THUẦN TRẮNG ĐEN GỬI THÀNH VIÊN)
# ============================================================================


def build_update_log(out_path: Path) -> None:
    doc = _init_bw_doc(top_cm=2.0, bottom_cm=2.0, left_cm=2.5, right_cm=2.0)

    _add_title(
        doc,
        "NHẬT KÝ CẬP NHẬT TIẾN ĐỘ DỰ ÁN (UPDATE LOG)",
        "Dự án V-Mimic Studio - VNPT AI Hackathon 2026 (Cập nhật mới nhất: 23/12/2026 - Phiên bản v3.0)",
    )

    _add_bw_box(
        doc,
        "TÓM TẮT TRẠNG THÁI HIỆN TẠI ĐỂ CẢ ĐỘI NẮM NHANH",
        [
            ("Trạng thái gói nộp Vòng 1 (hạn 26/12/2026): ", "Đã hoàn thành 98% trọn gói v3.0 gồm Cánh tay 5 ngón 22-DOF (DexArm-22) đạt 20/20 PASS trên 4 kỹ năng công nghiệp, Camera Top-Down Overhead 30 FPS Studio (DroidCam iPhone + Drag-Drop Video), Proposal Word trắng đen nhúng 5 biểu đồ 300 DPI, 14 Slide PowerPoint, Video PoC HD có lồng tiếng Việt và Website Showcase 9 video."),
            ("Việc còn lại duy nhất cả đội cần chốt ngày 23 - 24/12: ", "Kiểm tra điều kiện đủ 18 tuổi cho tất cả thành viên; chốt tên đội và họ tên MSSV từng bạn; quay 15 giây tay thật đặt điện thoại Top-Down trên bàn; kéo thả web_showcase lên Netlify Drop lấy link gắn Mã QR và nộp sớm trước 26/12."),
        ],
        font_size_pt=10.5,
    )

    _add_heading(doc, "1. Lịch sử các phiên bản đã hoàn thành")
    _add_bw_table(
        doc,
        ["Phiên bản", "Thời điểm", "Các nâng cấp và kết quả kiểm chứng chính"],
        [
            [
                "v0.1 - v1.0",
                "22/12/2026\n(Lõi PoC)",
                "Nghiên cứu toàn tập VNPT AI 2026 (01 đến 06). Dựng môi trường Python 3.10 sạch qua uv, hoàn thiện 5 mô-đun src/01..04, chạy lô đa robot Panda và UR5e (8/10 PASS, sai số 7,6 - 8,2 mm), xuất LeRobotDataset v2.1 và chuẩn hóa toàn bộ file Word thuần trắng đen.",
            ],
            [
                "v2.0 - v2.1",
                "22/12/2026\n(Nâng cấp R1)",
                "Chạy PickPlaceCan 5/5 PASS (100%, sai số 8,78 mm), Ablation vòng kín 12 bố cục Unseen tăng từ 0,0% lên 91,7% (Q-Score 95,8%), kiểm thử nhiễu OOD T0-T3 đạt 82,5% (33/40 tập), dựng 10 hình 300 DPI, 14 Slide, Video PoC lồng tiếng Việt, Website Showcase và Cẩm nang bàn giao A-Z cho Lead.",
            ],
            [
                "v2.2 - v2.3",
                "23/12/2026\n(30 FPS Studio)",
                "Nâng cấp toàn diện sang V-Mimic Real-Time Studio 30 FPS trên FastAPI (src/studio_server.py + src/studio_ui/) tách 3 luồng chống lag hoàn toàn, hỗ trợ kéo-thả Video MP4/MOV tự trích xuất CSV/JSON/NPZ và kết nối trực tiếp DroidCam iPhone (Wi-Fi IP và USB), làm sạch 100% UI/UX chuẩn production cho BGK.",
            ],
            [
                "v3.0\n(Mới nhất)",
                "23/12/2026\n(DexArm-22 &\nTop-Down)",
                "Xây dựng hoàn chỉnh Cánh tay công nghiệp 5 ngón 22-DOF (V-Mimic DexArm-22: 6-DOF DLS IK + 16-DOF bàn tay 5 ngón đối diện, đệm mềm condim=4, chạy live 48 Hz trên CPU) trong src/09_dexterous_arm_skills.py. Đạt 20/20 PASS (100%) trên 4 kỹ năng công nghiệp sau kiểm định thả tay và lắng ổn định: ColorSort (5/5, IK 0,42mm), KittingPack 3 hình Power/Tripod/Pinch (5/5, IK 0,40mm), PrecisionStack xếp chồng 2 tầng (5/5, IK 0,53mm) và PushAlign đẩy phẳng 4 ngón (5/5, IK 0,48mm). Triển khai hình học Camera Top-Down đặt thẳng đứng trên mặt bàn (tay gần camera = cao xa bàn, tay xa camera = sát bàn) kèm hiệu chuẩn nhanh 2 điểm ngay trên Studio 30 FPS và đồng bộ toàn bộ Proposal, 14 Slide, Video PoC, Website 9 video & Team Docs.",
            ],
        ],
        col_widths_cm=[2.1, 2.5, 11.9],
        font_size_pt=9.6,
    )

    _add_heading(doc, "2. Danh mục tệp mới nhất từng thành viên cần mở xem")
    _add_para(doc, "1. proposal_round1/Proposal_V-Mimic_Studio_VNPT_AI_2026.docx: ", "Bản Proposal Word thuần trắng đen v3.0 đã nhúng đủ 5 biểu đồ trắng đen 300 DPI (gồm 4 kỹ năng DexArm-22), English Executive Summary, bảng Ablation và OOD T0-T3.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "2. proposal_round1/Slide_V-Mimic_Studio_VNPT_AI_2026.pptx: ", "Bộ 14 Slide thuyết trình 16:9 thiết kế hiện đại, cập nhật đủ chỉ số v3.0 (DexArm-22 20/20 PASS & Top-Down 30 FPS Studio).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "3. proposal_round1/V-Mimic_PoC_Highlight.mp4: ", "Video PoC HD 720p có lồng giọng thuyết minh tiếng Việt trình chiếu đầy đủ 4 kỹ năng 5 ngón DexArm-22, đa robot, Physics Gate và Ablation 91,7%.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "4. web_showcase/index.html: ", "Website Showcase tương tác có 9 video mô phỏng thật (gồm 4 video DexArm-22), bảng OOD T0-T3, trình xem JSON 4 API VNPT AI và Máy tính ROI.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "5. src/studio_server.py (Real-Time Studio 30 FPS): ", "Chạy bằng lệnh uvicorn src.studio_server:app --port 8000 để kết nối DroidCam iPhone đặt thẳng đứng trên bàn hoặc kéo-thả video tự trích xuất dữ liệu 22-DOF.", indent_cm=0.7, space_after_pt=3)

    _add_heading(doc, "3. Hành động ngay ngày 23 - 24/12 cho cả đội")
    _add_para(doc, "Bước 1 (Kiểm tra hợp lệ): ", "Xác nhận tất cả thành viên đủ 18 tuổi và điền tên vào bảng phân công ở tệp 03.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 2 (Quay 15 giây tay thật): ", "Chạy lệnh src/06_human_to_robot_splitscreen.py --record-seconds 15 để có video bàn tay thật của thành viên điều khiển cánh tay Panda.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 3 (Deploy Website & Chốt QR): ", "Kéo thả web_showcase lên Netlify Drop lấy link HTTPS, chạy src/finalize_submission.py để tự điền tên đội, chèn Mã QR trắng đen và xuất lại bản cuối.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 4 (Kiểm tra Ẩn danh & Nộp sớm): ", "Mở link Website và Video bằng tab Ẩn danh (Incognito) xác nhận xem được 100%, nộp lên cổng BTC trước hạn ngày 26/12 tối thiểu 4 đến 6 tiếng.", indent_cm=0.7, space_after_pt=3)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    out_dir = root / "team_docs"
    proof_img = root / "proposal_round1" / "figures_color" / "fig5_multitask_mujoco_proof.png"
    if not proof_img.exists():
        proof_img = root / "proposal_round1" / "poc_cross_embodiment_proof.png"

    f1 = out_dir / "01_Thu_Moi_GVHD_VNPT_AI_2026.docx"
    f2 = out_dir / "02_Tong_Quan_Du_An_Cho_Thanh_Vien.docx"
    f3 = out_dir / "03_Phan_Cong_Cong_Viec_Va_Lich_Trinh_Team.docx"
    f4 = out_dir / "04_Nhat_Ky_Cap_Nhat_Du_An.docx"

    build_advisor_invitation(f1)
    build_member_overview(f2, proof_img)
    build_roles_and_roadmap(f3)
    build_update_log(f4)

    for f in (f1, f2, f3, f4):
        print(f"Da xuat file Word trang den: {f} ({f.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
