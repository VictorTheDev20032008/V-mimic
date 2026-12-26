r"""
Xuất bộ 5 tài liệu Microsoft Word (.docx) thuần TRẮNG ĐEN chuẩn văn bản học thuật Việt Nam:
  - Font: Times New Roman, chữ đen #000000, nền trắng 100% (không màu sắc, không tô nền)
  - Không có ký hiệu đầu dòng (không bullet, không gạch đầu dòng)
  - Không có icon / emoji
  - Không có header, không có footer
  - Canh lề A4 chuẩn, bảng kẻ khung đen mảnh sạch sẽ, không ngắt dòng giữa bảng

Gồm 5 file trong `team_docs/`:
  1. 01_Thu_Moi_GVHD_VNPT_AI_2026.docx
  2. 02_Tong_Quan_Du_An_Cho_Thanh_Vien.docx
  3. 03_Phan_Cong_Cong_Viec_Va_Lich_Trinh_Team.docx
  4. 04_Nhat_Ky_Cap_Nhat_Du_An.docx
  5. 05_Cam_Nang_Ban_Giao_Du_An_A_Den_Z_Cho_Lead.docx (sinh từ HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md)

Lưu ý: Tệp này chỉ xuất `team_docs/01..05_*.docx`, không chạm `proposal_round1/` hay `outputs/`.
Chạy bằng: .\.venv\Scripts\python.exe src\export_team_and_advisor_docs.py
"""

from __future__ import annotations

from pathlib import Path

try:
    import cv2
except ImportError:  # Cho phép chạy trên môi trường Python chỉ có Pillow + python-docx
    cv2 = None

from PIL import Image
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

try:
    from src.export_proposal_docx import convert_markdown_to_docx
except ImportError:
    from export_proposal_docx import convert_markdown_to_docx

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
        "Chúng em là nhóm sinh viên năm nhất [Tên Khoa/Trường], gồm [4] thành viên thuộc đội thi [Tên đội], "
        "hiện đang tham dự VNPT AI Hackathon 2026 tại bảng Track 1 - The Dreamer (Đề bài 05: Physical AI).",
        indent_cm=0.8,
        font_size_pt=11.5,
    )

    _add_bw_box(
        doc,
        "TÓM TẮT ĐỀ TÀI: V-MIMIC - DẠY ROBOT MỘT LẦN, ĐỔI VIỆC BẰNG LỜI NÓI (25/12/2026)",
        [
            (
                "Ý tưởng & tuân thủ: ",
                "Nguyên mẫu mô phỏng Physical AI gồm 3 lớp kiểm chứng độc lập: (1) Trạm lõi chuẩn bị thiết bị Internet VNPT (v10.1: modem, nguồn 12V, hộp cáp, SIM) đổi quy tắc bằng tiếng Việt và chỉ tay trên tấm lót A3; (2) Mở rộng kho bưu kiện Franka Panda (Parcel Sorting: 6 kiện, 4 khay, LLM đề xuất bước qua cổng vật lý ngoài LLM); (3) Nền nghiên cứu 5 ngón Shadow Hand 48-DOF và Kho Tọa độ Vàng (v9.0, LeRobotDataset v2.1). Thiết kế cho Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP trên VNPT Cloud.",
            ),
            (
                "Kết quả kiểm chứng (26/12/2026): ",
                "Tổng 268/268 bài pytest theo hồ sơ hợp nhất (122 bài v10.1/v9.0 + 146 bài Parcel Sorting, gồm test ưu tiên VNPT AI #1 ở chế độ auto; lưu ý bài cũ test_v60 từng trượt trên Python 3.12). Trạm lõi v10.1 hai chiều đạt 112/115 (tay 7-DOF, sạch 89/115 = 77,4%), 109/113 (6-DOF, sạch 82/113), 109/115 (camera RGB-D 1,42 mm, sạch 85/115); bị quấy giữa chừng 44/50 (GT) và 42/50 (camera); E-stop không khóa 400/400 (0 lệnh sau latch, 0 tick); dừng hỏi khi xung đột/thiếu khay 24/24; nói và chỉ tay (tay 3D) 92/120 (0 nhầm); bản thử gói 3 món 24/25. Parcel Sorting held-out đạt 420/420 (0 nguy hiểm, 0,0 N va chạm khay/vật cản, K1 <= 14,4 N, chặn LLM khai gian 30/30 held-out / 38/38 tổng).",
            ),
            (
                "Phạm vi minh bạch: ",
                "Chỉ chạy mô phỏng CPU; chưa có robot thật, chưa thử với người dùng thật (khảo sát/webcam/micro), chưa chạy khóa API VNPT live (mới kiểm thử hợp đồng mock trên v10.1 và 5/5 HTTP 200 Gemini gemini-3.5-flash-lite cho 2 câu lệnh ở Parcel Sorting), chưa cài UPPAAL verifyta. Xung lực >38 N vẫn còn ở 22/40 lượt gắp từ mặt bàn; ACT-mini chưa vượt bộ lập kế hoạch cố định (McNemar p = 1,0).",
            ),
        ],
        font_size_pt=10.2,
    )

    _add_para(
        doc,
        "",
        "Với mong muốn nhận được định hướng học thuật chặt chẽ từ Thầy/Cô cho đội sinh viên năm nhất, chúng em trân trọng kính mời "
        "Thầy/Cô đồng hành cùng nhóm trong vai trò Giảng viên Hướng dẫn, tập trung vào ba mốc góp ý ngắn gọn (mỗi buổi 20 phút, trực tuyến hoặc trực tiếp):",
        indent_cm=0.8,
        font_size_pt=11.5,
        space_after_pt=4,
    )

    _add_para(doc, "1. Trước 26/12/2026 (Vòng 1): ", "Góp ý hoàn thiện tính chặt chẽ khoa học của bản Đề xuất ý tưởng hợp nhất (v10.1 + Parcel Sorting + nền 5 ngón).", indent_cm=0.8, font_size_pt=11.5, space_after_pt=3)
    _add_para(doc, "2. Giai đoạn 29/12 - 02/01/2027 (Vòng 2): ", "Định hướng tích hợp API VNPT live, hoàn thiện MVP tạo gói 3 món bằng nói và chỉ tay (thử 5 người dùng) và tinh chỉnh an toàn tiếp xúc.", indent_cm=0.8, font_size_pt=11.5, space_after_pt=3)
    _add_para(doc, "3. Trước 07/01/2027 (Chung kết): ", "Gợi ý các câu hỏi phản biện chuyên sâu trước Hội đồng Giám khảo.", indent_cm=0.8, font_size_pt=11.5, space_after_pt=6)

    _add_para(
        doc,
        "",
        "Nhóm cam kết chủ động toàn bộ quá trình triển khai và gửi trước tóm tắt ngắn gọn trước mỗi buổi trao đổi nhằm tiết kiệm tối đa thời gian của Thầy/Cô. "
        "Chúng em xin gửi đính kèm bản đề xuất để Thầy/Cô tiện tham khảo và kính chúc Thầy/Cô nhiều sức khỏe.",
        indent_cm=0.8,
        font_size_pt=11.5,
        space_after_pt=12,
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
        "TÀI LIỆU GIỚI THIỆU TỔNG QUAN DỰ ÁN: V-MIMIC STUDIO (25/12/2026)",
        "Tài liệu nội bộ dành cho thành viên đội thi - VNPT AI Hackathon 2026 (Track 1: The Dreamer - Physical AI)",
    )

    _add_bw_box(
        doc,
        "TÓM TẮT DỰ ÁN TRONG 30 GIÂY",
        [
            (
                "",
                "V-Mimic Studio (cập nhật 25/12/2026) là nền tảng mô phỏng Physical AI có chủ quyền gồm 3 lớp kiểm chứng độc lập trên MuJoCo CPU: "
                "(1) Trạm lõi chuẩn bị thiết bị Internet VNPT (v10.1: modem Wi-Fi, nguồn 12V, hộp cáp, SIM) với đổi quy tắc bằng tiếng Việt, nói kèm chỉ tay trên tấm lót A3 và cổng an toàn tách ngoài LLM; "
                "(2) Mở rộng kho bưu kiện Franka Panda (Parcel Sorting, /static/parcel.html) cho phép LLM gọi công cụ đa chặng dưới sự giám sát cứng của Physics Envelope, E-stop lock-free và Physics Gate; "
                "(3) Nền nghiên cứu 5 ngón Shadow Hand 48-DOF và Kho Tọa độ Vàng (v9.0, LeRobotDataset v2.1). Toàn đội giữ kỷ luật công bố trung thực cả kết quả đạt lẫn kết quả âm/chưa kiểm chứng.",
            )
        ],
        font_size_pt=10.8,
    )

    _add_heading(doc, "1. Thông tin cuộc thi và mục tiêu của đội")
    _add_para(doc, "Cuộc thi: ", 'VNPT AI Hackathon 2026 với chủ đề "Sovereign Intelligence, NOW!" (Trí tuệ nhân tạo có chủ quyền do người Việt làm chủ).', indent_cm=0.7)
    _add_para(doc, "Đường đua và đề bài: ", "Track 1 - The Dreamer (xây dựng sản phẩm ứng dụng MVP dựa trên hệ sinh thái VNPT AI), chọn Đề bài 05: Physical AI (điểm giao dịch VNPT, cửa hàng bán lẻ và không gian dịch vụ; mở rộng sang kho bưu kiện TMĐT và nhà xưởng SME).", indent_cm=0.7)
    _add_para(doc, "Ba lớp kết quả tách bạch (25/12/2026): ", "Số liệu của Trạm VNPT (v10.1), Parcel Sorting (Franka Panda) và Hand Mimic (v9.0) được đo riêng biệt và không trộn lẫn với nhau. Xem thêm team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md.", indent_cm=0.7)
    _add_para(doc, "Tuân thủ pháp lý dữ liệu: ", "Thiết kế hướng tới Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 và Nghị định 356/2025/NĐ-CP (hiệu lực 01/01/2026, thay thế Nghị định 13/2023/NĐ-CP), chạy trên hạ tầng VNPT Cloud.", indent_cm=0.7)
    _add_para(doc, "Cơ cấu giải thưởng Track 1: ", "Giải Nhất gồm 150 triệu đồng tiền mặt và 210 triệu đồng voucher VNPT AI/Cloud; Giải Nhì gồm 100 triệu đồng tiền mặt và 140 triệu đồng voucher; Giải Ba gồm 50 triệu đồng tiền mặt và 80 triệu đồng voucher.", indent_cm=0.7)
    _add_para(doc, "Nguyên tắc khoa học của đội: ", "Mọi con số đều gắn nhãn VERIFIED (đã đo kiểm chứng), INFERRED (suy ra), UNVERIFIED (chưa kiểm chứng ngoài thực tế) hoặc PROPOSED (đề xuất). Không tuyên bố tiết kiệm nhân công hay chứng nhận an toàn vật lý khi chưa có dữ liệu thực.", indent_cm=0.7)

    _add_heading(doc, "2. Kiến trúc hệ thống hợp nhất (v10.1 + Parcel Sorting + Kho Tọa độ Vàng)")
    _add_bw_table(
        doc,
        ["Tầng / Nhánh", "Tên tầng / chức năng", "Mô tả dễ hiểu", "Mô-đun và công nghệ chính"],
        [
            [
                "Bước 1 (v10.1)",
                "Ngôn ngữ Việt và bảo mật Luật 91/2025",
                "Ẩn danh khuôn mặt theo Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP; định tuyến VNPT SmartVoice, V Swift (120B), V Flash (35B), SmartVision. Mọi request gắn nhãn LIVE_VNPT, LOCAL_HEURISTIC hoặc MOCK_CONTRACT; LLM không chạm động cơ.",
                "src/01_privacy_and_vnpt_adapter.py (VNPTAIAdapter)",
            ],
            [
                "Bước 2 (v10.1)",
                "Dạy mục tiêu, hỏi lại & Nói kèm chỉ tay",
                "Phát hiện câu phủ định/mâu thuẫn, thiếu khay đích, JSON lỗi để dừng an toàn (ABSTAIN_*). Nhận lệnh nói tiếng Việt và chỉ tay trên tấm lót A3 (MediaPipe cục bộ), nhắc lại chờ xác nhận mới chạy.",
                "goal_teaching.py, active_clarifier.py, pointing.py, station_commands.py",
            ],
            [
                "Bước 3 (v10.1)",
                "Nhận thức RGB-D & Kỹ năng theo vật",
                "Nhận diện vật/khay từ camera RGB-D từ trên xuống (sai số XY trung bình 1,42 mm). Trích xuất Object-Centric Skill băm SHA-256 cho vnpt_arm_7dof và compact_arm_6dof (tốc độ mang giới hạn 0,35 m/s).",
                "perception.py, object_centric_skill.py, vnpt_station_env.py",
            ],
            [
                "Bước 4 (v10.1)",
                "An toàn thống nhất & Kiểm chứng hình thức",
                "Mọi lệnh đi qua SafeExecutionBoundary duy nhất với E-stop không khóa (threading.Event). Behavior Tree phục hồi nhiễu kết hợp đặc tả 32 quy tắc Python BFS P1-P7 (325 trạng thái, 814 chuyển tiếp) và xuất UPPAAL XML.",
                "safety_monitor.py, recovery_bt.py, formal_verifier.py",
            ],
            [
                "Bước 5 (v10.1)",
                "Kho kỹ năng bất biến & ACT-mini",
                "VerifiedSkillVault kiểm tra bundle SHA-256, chặn HTTP 409 nếu bị sửa/lỗi. ACT-mini (190.373 tham số CPU) tách train/val theo nguyên episode (0% rò rỉ), xuất chuẩn LeRobotDataset v2.1.",
                "verified_vault.py, neural_policy.py, evaluator.py",
            ],
            [
                "Nhánh mở rộng",
                "Parcel Sorting 7 tầng (Franka Panda)",
                "Trạm /static/parcel.html gồm 6 kiện (K1-K6, ly thủy tinh K1) và 4 khay. LLM (ưu tiên VNPT AI #1 ở chế độ auto, dự phòng local/Gemini/offline rule) gọi công cụ từng bước, nhưng bị Physics Envelope, E-stop lock-free, Physics Gate và ParcelVault SHA-256 chặn ngoài.",
                "src/parcel_sorting/ (15 mô-đun + __init__.py), parcel.html/js",
            ],
        ],
        col_widths_cm=[2.0, 3.2, 7.1, 4.2],
        font_size_pt=9.3,
    )

    _add_heading(doc, "3. Cả nhóm có cần tự huấn luyện (train) mô hình AI phức tạp không?")
    _add_para(
        doc,
        "Câu trả lời là KHÔNG cần tự xây mạng nơ-ron lớn từ đầu: ",
        "Khoảng 85% hệ thống kết hợp mô hình sẵn có, API VNPT AI (hiện chạy chế độ LOCAL_HEURISTIC và kiểm thử hợp đồng bằng mock transport khi chưa có API Key BTC), điều khiển hình học theo vật thể (Object-Centric Skill) và mô phỏng vật lý MuJoCo. "
        "Mô hình học bắt chước duy nhất trong v10.1 là ObjectCentricACTPolicy (ACT-mini, chính xác 190.373 tham số, CVAE + 2L-Transformer + Temporal Ensembling), huấn luyện ngay trên CPU trong 19,45 giây với phép tách theo nguyên episode (6 train / 2 val, zero_episode_overlap = true, val_loss giảm từ 0,4119 xuống 0,1785). "
        "Lưu ý trung thực: trên một mục tiêu cố định có quan sát ngang nhau, ACT-mini chưa chứng minh vượt trội bộ lập kế hoạch cấu hình tay (McNemar p = 1,000); sổ tay src/colab_train_act.ipynb vẫn sẵn sàng nếu cần mở rộng dữ liệu trên GPU Colab T4 ở Vòng 2.",
        indent_cm=0.7,
    )

    _add_heading(doc, "4. Kết quả thực nghiệm kiểm chứng (25/12/2026) và giới hạn trung thực")
    _add_para(
        doc,
        "",
        "Số liệu dưới đây tổng hợp từ outputs/v10_1_benchmarks/ (bộ 25/12: two_way_results.json, disturbed_results.json, talk_point_results.json, kit_prototype_results.json và bộ kiểm toán 24/12 v10_1_27e9317779 đối soát 480/480 JSONL) cùng outputs/parcel_benchmarks/results.json (532/532 lượt khớp 1-1). Tổng kiểm thử tự động theo hồ sơ hợp nhất là 268/268 pytest (122 bài v10.1/v9.0 + 146 bài Parcel Sorting, gồm test ưu tiên VNPT AI #1; lưu ý bài cũ test_v60 từng trượt trên Python 3.12 Windows).",
        indent_cm=0.7,
        space_after_pt=4,
    )
    _add_bw_table(
        doc,
        ["Thí nghiệm / Hạng mục", "Kết quả VERIFIED (mô phỏng MuJoCo)", "Ghi chú trung thực"],
        [
            [
                "Trạm v10.1 hai chiều (25/12, tốc độ mang 0,35 m/s)",
                "7-DOF GT: 112/115 (CI 92,6-99,1%, sạch 89/115 = 77,4%); 6-DOF GT: 109/113 (sạch 82/113); 7-DOF camera RGB-D (1,42 mm): 109/115 (sạch 85/115).",
                "Sửa 3 lỗi: rơi modem (4/10 -> 11/11), tay che camera (~1 cm), góc hộp cáp (26,4° -> 0,2°, nâng cam 68/82 -> 109/115). Nguồn 12V yếu nhất (25/29).",
            ],
            [
                "Bị quấy giữa chừng (disturbed, 25/12)",
                "GT: 44/50 (CI 76,2-94,4%, sạch 23/50); Camera: 42/50 (CI 71,5-91,7%, sạch 16/50). Tăng từ 31/50 (62%) ở Exp D ngày 24/12.",
                "Mọi lượt không hoàn thành đều tự dừng SAFE_STOP. Failure Memory chưa hơn phục hồi xác định (McNemar p = 1,000).",
            ],
            [
                "Nói & chỉ tay + Gói 3 món CLI (25/12)",
                "Chỉ tay đơn món (tay 3D, 20 bố cục): 92/120 trúng (70/80 món, 22/40 khay), 28 không đọc được, 0 nhầm; câu đôi 76/160. Gói 3 món CLI: đóng đủ 24/25, trả <=2 cm 24/24 GT / 18/24 cam.",
                "Chưa thử với người thật, webcam thật và giọng nói thật. Gói 3 món chưa nối vào Studio (mục tiêu MVP Vòng 2).",
            ],
            [
                "An toàn, mục tiêu & kiểm toán (24/12, I1-I17)",
                "E-stop lock-free: 400/400 (0 lệnh sau latch, 0 tick); mục tiêu rõ 40/40, xung đột/thiếu khay 24/24 dừng an toàn (0 tự đổi khay); BFS P1-P7 đạt (325 trạng thái, 814 chuyển tiếp); HTTP 409 SHA-256.",
                "Lần đo 24/12 trước bản vá 0,35 m/s có clean 2,5%-5,0% do xung >38 N; hiện vẫn còn 22/40 lượt gắp mặt bàn >38 N (vs 4/75 khay-khay). Exp C có 14 cảnh báo QACC; UPPAAL verifyta chưa cài (và có 2 CTL lệch self-loop).",
            ],
            [
                "Parcel Sorting Franka Panda (25/12)",
                "Held-out: 420/420 (14 kịch bản x 30 seed, CI 88,6-100,0%, 0 nguy hiểm, 0,0 N va chạm khay/vật cản); validation 112/112; ly K1 <= 14,4 N (<18 N); chặn LLM khai gian & giữ kiện sau E-Stop 30/30 held-out (38/38 tổng).",
                "Đo lớp vật lý bằng bộ luật offline trên tọa độ MuJoCo (chưa dùng camera). Gemini thật (gemini-3.5-flash-lite): 5/5 HTTP 200 (1,1-3,9s), 2 câu lệnh thử (trước sửa code review).",
            ],
        ],
        col_widths_cm=[3.9, 6.5, 6.1],
        font_size_pt=9.2,
    )
    _add_para(
        doc,
        "Hạng mục chưa kiểm chứng (UNVERIFIED / PROPOSED): ",
        "API VNPT live (chưa có khóa BTC; VNPTBrain ở Parcel Sorting chưa có mock test riêng), khảo sát nhân viên quầy & thử nghiệm người dùng thật (5 người x 2 gói 3 món), UPPAAL verifyta chính thức, build Docker sạch (cần cài fonts-dejavu-core cho Parcel Sorting), độ bền ánh sáng/vật nhiễu B2 và robot thật C1. Nền tảng v9.0 (Shadow 48-DOF 22/30, Shadow-24 18/20, DexArm-22 20/20, ExperienceVault golden_traj.npz <2 ms) giữ tách bạch làm nghiên cứu nền.",
        indent_cm=0.7,
        font_size_pt=10.5,
    )

    # Chuyển ảnh bằng chứng sang trắng đen (grayscale) bằng PIL (tương thích cả khi không có cv2)
    if proof_img_color.exists():
        bw_img_path = out_path.parent / "_tmp_proof_bw.png"
        try:
            Image.open(proof_img_color).convert("L").save(bw_img_path)
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_after = Pt(2)
            p_img.add_run().add_picture(str(bw_img_path), width=Inches(6.0))
            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_after = Pt(6)
            rc = p_cap.add_run("Hình 1: Ảnh chụp trực tiếp từ mô phỏng MuJoCo trạm Franka Panda Parcel Sorting (trái) và tổng hợp kiểm chứng an toàn độc lập trên cả hai trạm v10.1 & Parcel Sorting (phải).")
            rc.italic = True
            rc.font.name = "Times New Roman"
            rc.font.size = Pt(9.8)
            rc.font.color.rgb = BLACK
        finally:
            bw_img_path.unlink(missing_ok=True)

    _add_heading(doc, "5. Giải nghĩa nhanh 12 thuật ngữ cốt lõi (v10.1)")
    _add_bw_table(
        doc,
        ["Thuật ngữ", "Giải thích ngắn gọn bằng ngôn ngữ thông thường"],
        [
            ["Physical AI", "Trí tuệ nhân tạo hiểu quy luật vật lý và điều khiển thiết bị/robot trong môi trường thực hoặc mô phỏng vật lý."],
            ["Mode Transparency (LIVE/LOCAL/MOCK)", "Nhãn bắt buộc theo từng request cho biết đang gọi API VNPT thật, bộ quy tắc cục bộ hay mock test, tránh báo sai."],
            ["Object-Centric Skill", "Kỹ năng bám theo hệ tọa độ của vật thể và khay đích thay vì tọa độ cứng, băm SHA-256 toàn bộ bước quỹ đạo."],
            ["SafeExecutionBoundary & Lock-Free E-Stop", "Cổng điều khiển duy nhất kết hợp chốt dừng khẩn cấp threading.Event độc lập với khóa thực thi, dừng ngay trong 0 tick mô phỏng."],
            ["Zero Silent Substitution / Abstention", "Cơ chế dừng an toàn (0 lệnh) khi thiếu khay đích hoặc lệnh xung đột, tuyệt đối không tự đổi sang khay khác."],
            ["Verified Skill Vault", "Kho kỹ năng bất biến ràng buộc SHA-256 bundle; chặn HTTP 409 nếu bị sửa quy tắc, sai checkpoint hoặc ở trạng thái REJECTED/DEPRECATED/EXPERIMENTAL."],
            ["Ordinary Success vs. Clean Completion", "Ordinary Success: đặt đúng khay đích; Clean Completion: đặt đúng khay và không vượt ngưỡng xung lực tức thời 38 N hay vi phạm an toàn."],
            ["Episode-Level Split (ACT-mini)", "Chia dữ liệu train/val theo nguyên tập demo (6 train / 2 val) để tránh rò rỉ khung hình giống nhau giữa hai tập."],
            ["Formal Verification (BFS & UPPAAL)", "Kiểm chứng vét cạn máy trạng thái giám sát (325 trạng thái, 814 chuyển tiếp, P1-P7) bằng Python BFS; xuất XML UPPAAL (chưa chạy verifyta)."],
            ["Cross-Embodiment", "Dùng cùng logic kỹ năng cho nhiều cấu hình robot (vnpt_arm_7dof, compact_arm_6dof, Shadow 48/24-DOF, DexArm-22, Panda, UR5e)."],
            ["LeRobotDataset v2.1", "Định dạng dữ liệu robot chuẩn quốc tế của Hugging Face, kèm cổng cách ly rollout lỗi."],
            ["HITL (Human-in-the-Loop)", "Cơ chế yêu cầu con người xác nhận khi AI gặp lệnh mơ hồ, xung đột hoặc cần mở khóa sau E-stop."],
        ],
        col_widths_cm=[5.2, 11.3],
        font_size_pt=9.6,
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
        "PHÂN CÔNG CÔNG VIỆC VÀ LỊCH TRÌNH TRIỂN KHAI ĐỘI THI (25/12/2026)",
        "Dự án V-Mimic Studio - VNPT AI Hackathon 2026 (Thời gian: 22/12/2026 đến 07/01/2027)",
    )

    _add_bw_box(
        doc,
        "BỐN QUY TẮC BẮT BUỘC MỌI THÀNH VIÊN CẦN GHI NHỚ",
        [
            ("1. Hạn nộp Vòng 1 là ngày 26/12/2026: ", "Hồ sơ proposal_round1/ đã viết lại đồng bộ (v10.1 + Parcel Sorting + nền 5 ngón). Đội cần deploy web_showcase/, chạy finalize_submission.py để điền chỗ trống + tạo QR và nộp sớm trước hạn 4-6 tiếng."),
            ("2. Khóa danh sách thành viên: ", "Không được phép thay đổi thành viên sau khi Ban Tổ Chức đã xác nhận đăng ký (100% đủ 18 tuổi)."),
            ("3. Chuẩn bị sớm cho Vòng 2 (29/12 - 02/01/2027): ", "Nối khóa API VNPT live (VNPT_API_BASE_URL), hoàn thiện MVP tạo gói 3 món bằng nói và chỉ tay (5 người x 2 gói, >=90%, <3s) và sửa các lỗi code P0/P1 tại team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md."),
            ("4. Pháp lý dữ liệu & giấy phép mở (I12): ", "Tuân thủ Luật 91/2025/QH15 & Nghị định 356/2025/NĐ-CP (hiệu lực 01/01/2026). Hiện chưa có file LICENSE gốc; cần thay quadprog (GPLv2+) và rà soát qpsolvers/pynput (LGPLv3) trước khi thương mại hóa."),
        ],
        font_size_pt=10.0,
    )

    _add_heading(doc, "1. Bảng phân công 4 vai trò chính trong nhóm (đồng bộ Proposal mục 9 & Slide 12)")
    _add_bw_table(
        doc,
        ["Vai trò", "Thành viên", "Nhiệm vụ hoàn tất Vòng 1 (25 - 26/12)", "Nhiệm vụ Vòng 2 và Chung kết (29/12 - 07/01)"],
        [
            [
                "1. Sản phẩm, trưởng nhóm",
                "[Điền tên]",
                "Kiểm tra điều kiện >=18 tuổi, gửi Thư mời GVHD (tệp 01), triển khai web_showcase/ lấy link HTTPS, chạy finalize_submission.py và kiểm tra sạch [ĐIỀN / [Họ tên + QR. Nếu kịp, gửi khảo sát survey_validation_questions.md cho 3-5 nhân viên.",
                "Tổ chức thử nghiệm 5 người x 2 gói 3 món (chưa có dữ liệu thật thì không tuyên bố tiết kiệm nhân công), hoàn thiện Unit Economics/GTM, điều phối thuyết trình & phản biện.",
            ],
            [
                "2. AI ngôn ngữ và VNPT API",
                "[Điền tên]",
                "Hỏi BTC tên model chính thức dòng V Swift/V Flash/SmartVoice và quy trình cấp key. Kiểm tra các nhãn LIVE_VNPT / LOCAL_HEURISTIC / MOCK_CONTRACT và kịch bản câu hỏi khi mâu thuẫn.",
                "Ngày 29/12 cấu hình .env (VNPT_API_BASE_URL, VNPT_API_KEY, VNPT_TOKEN_ID, VNPT_TOKEN_KEY, VNPT_SMARTVOICE_URL — không commit). Sửa TypeError live kwargs trong module 01, bổ sung mock test cho VNPTBrain và đo độ trễ/chi phí thật.",
            ],
            [
                "3. Robot và mô phỏng",
                "[Điền tên]",
                "Xác nhận bộ kiểm thử 268/268 pytest (122 v10.1/v9.0 + 146 Parcel Sorting), đối soát outputs/v10_1_benchmarks/ và outputs/parcel_benchmarks/ (--check). Lưu ý kiểm tra lỗi test_v60 trên Python 3.12.",
                "Đưa xếp gói 3 món từ CLI vào Studio, làm mềm tiếp xúc kẹp giảm xung >38 N (22/40 lượt gắp mặt bàn), sửa CTL UPPAAL (env_estop_raise) + cài verifyta, sửa các lỗi P0/P1 ở tệp 06.",
            ],
            [
                "4. Thị giác và giao diện",
                "[Điền tên]",
                "Tập kịch bản demo 2 phút trên cổng 8000 (tab Trạm VNPT (Lõi v10.1) + /static/parcel.html). Kiểm tra video chính V-Mimic_Round1_Pitch_Demo.mp4, bản 36s V-Mimic_Station_Demo.mp4 và tab Ẩn danh mọi link trước khi nộp.",
                "Thử webcam thật trên tấm lót A3 (bắt buộc >90% lần chỉ, <3s), sửa double-binding v10_station.js, CSS styles.css, tooltip parcel.js, XSS app.js, font Linux trong Dockerfile và build Docker sạch.",
            ],
        ],
        col_widths_cm=[3.0, 2.0, 5.7, 5.8],
        font_size_pt=9.4,
    )

    _add_heading(doc, "2. Lịch trình chi tiết theo ngày (22/12/2026 - 07/01/2027)")
    _add_bw_table(
        doc,
        ["Thời gian", "Giai đoạn", "Mục tiêu hoàn thành bắt buộc"],
        [
            ["22/12/2026", "Khởi động", "Chốt danh sách đội trên cổng BTC, nghiên cứu thể lệ/thị trường (01-06) và hoàn tất PoC ban đầu."],
            ["23/12/2026", "Nền 5 ngón (v9.0)", "Hoàn tất Shadow Hand 48/24-DOF, DexArm-22, Voice Repair và ExperienceVault golden_traj.npz (21/21 pytest)."],
            ["24/12/2026", "v10.0 & Kiểm toán v10.1", "Dựng Trạm VNPT (v10.0) và sửa 17 phát hiện Codex I1-I17 (v10.1: E-stop 400/400, HTTP 409, 48/48 pytest, 480/480 JSONL)."],
            ["25/12/2026", "Hợp nhất & Nộp thử", "Đo hai chiều v10.1 (112/115), bị quấy (44/50), nói & chỉ tay (92/120), gói 3 món CLI (24/25) -> 122 bài; tích hợp Parcel Sorting (420/420, 145 bài -> tổng 267/267); viết lại proposal_round1/ + web_showcase/index.html; lập báo cáo kiểm toán & chấm điểm VNPT AI (tệp 06)."],
            ["26/12/2026", "Nộp Vòng 1", "Deploy web_showcase/, chạy finalize_submission.py, kiểm tra [ĐIỀN / [Họ tên / QR và nộp Proposal + 12 Slide + V-Mimic_Round1_Pitch_Demo.mp4 sớm 4-6 tiếng."],
            ["27 - 28/12/2026", "Sửa P0/P1 & chuẩn bị Vòng 2", "Sửa các lỗi P0/P1 (font Docker, v10_station.js double-bind, styles.css, /api/files/, parcel.js tooltip, VNPTAIAdapter live kwargs, UPPAAL CTL), kiểm tra test_v60 trên Py3.12 và chuẩn bị sẵn bài đo gói 3 món."],
            ["29/12/2026", "Top 20 - Vòng 2", "Nhận API Key VNPT AI chính thức, nối live (VNPT_API_BASE_URL) và thử webcam/micro người thật trên tấm lót A3."],
            ["30 - 31/12/2026", "Hoàn thiện MVP gói 3 món", "Nhận câu lệnh nhiều món trong Studio, đặt tên gói, tô sáng xác nhận, thực hiện thử nghiệm 5 người x 2 gói và khảo sát quầy."],
            ["01 - 02/01/2027", "Nộp Vòng 2", "Đo lại benchmark, build Docker sạch, quay video E2E mới, cập nhật Unit Economics & GTM và nộp sớm tối 01/01 hoặc sáng 02/01."],
            ["04 - 07/01/2027", "Chung kết", "Công bố Top 05 ngày 04/01. Diễn tập Pitch 10 phút + Demo 2 phút + Q&A phản biện. Thi Chung kết ngày 07/01."],
        ],
        col_widths_cm=[2.8, 3.1, 10.6],
        font_size_pt=9.4,
    )

    _add_heading(doc, "3. Hướng dẫn cài đặt, chạy thử và kiểm chứng (Windows PowerShell)")
    _add_para(
        doc,
        "",
        "Các lệnh thống nhất tại thư mục gốc dự án (<thu_muc_du_an>, chạy cổng 8000 dùng chung cho cả v10.1 lẫn Parcel Sorting; lưu ý Dockerfile mặc định cổng 7860):",
        indent_cm=0.7,
        space_after_pt=4,
    )
    _add_bw_box(
        doc,
        "CÂU LỆNH CHẠY TRÊN WINDOWS POWERSHELL",
        [
            ("Bước 1 (Vào thư mục dự án): ", 'Set-Location -LiteralPath "<thu_muc_du_an>"'),
            ("Bước 2 (Cài đặt đầy đủ cả v10.1 + Parcel Sorting): ", "uv venv --python 3.10 .venv  ;  uv pip install --python .\\.venv\\Scripts\\python.exe -r src\\requirements-v10-cpu.txt"),
            ("Bước 3 (Mở Studio cổng 8000): ", ".\\.venv\\Scripts\\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 8000   (tab Trạm VNPT (Lõi v10.1) tại / và Điều phối Đa kiện tại /static/parcel.html)"),
            ("Bước 4 (Kiểm tra /health): ", "Invoke-RestMethod http://127.0.0.1:8000/health | ConvertTo-Json   (v10_ready: true, v10_engine_version: 10.1.0, parcel_ready: true)"),
            ("Bước 5 (Kiểm thử tự động 268/268): ", ".\\.venv\\Scripts\\python.exe -m pytest tests\\ -q --basetemp=.venv\\pytest-tmp"),
            ("Bước 6 (Đối soát benchmark): ", ".\\.venv\\Scripts\\python.exe -m src.parcel_sorting.benchmark --check  ;  .\\.venv\\Scripts\\python.exe -m src.vmimic_v10.benchmark_two_way --n 10 --workers 4"),
            ("Bước 7 (Chốt nộp Vòng 1 & tạo QR): ", '.\\.venv\\Scripts\\python.exe src\\finalize_submission.py --team-name "TÊN ĐỘI" --leader "Họ tên - SĐT - Email" --members "A - MSSV; B - MSSV; C - MSSV; D - MSSV" --website-url "https://link-cua-doi"'),
        ],
        font_size_pt=9.2,
    )

    _add_heading(doc, "4. Danh mục tài liệu làm việc chính trong kho dự án")
    _add_para(doc, "1. proposal_round1/ (đã đồng bộ 25/12/2026): ", "Hồ sơ Vòng 1 chính thức (Proposal DOCX song ngữ, 12 Slide PPTX, video chính V-Mimic_Round1_Pitch_Demo.mp4, bản 36s V-Mimic_Station_Demo.mp4, video phụ V-Mimic_Full_Demo.mp4, CHECKLIST_NOP_BAI_VONG_1.md, survey_validation_questions.md).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "2. src/vmimic_v10/ (22 mô-đun Python + __init__.py = 23 tệp): ", "Lõi Trạm VNPT v10.1 gồm an toàn/kiểm chứng/dạy mục tiêu/ACT-mini cùng pointing.py, station_commands.py, station_command_routes.py và 4 bộ đo 25/12.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "3. src/parcel_sorting/ (15 mô-đun Python + __init__.py = 16 tệp): ", "Toàn bộ chế độ Parcel Sorting (Franka Panda) tại /static/parcel.html; tài liệu tại V_MIMIC_DEMO_GUIDE.md, V_MIMIC_STUDIO_REPORT.md, V_MIMIC_PARCEL_BENCHMARK.md và docs/parcel_sorting/ (9 tệp).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "4. docs/v10.1_upgrade/ (16 tệp) & outputs/: ", "Hồ sơ kiểm toán I1-I17 và kết quả đo độc lập tại outputs/v10_1_benchmarks/ và outputs/parcel_benchmarks/ (giữ nguyên đóng băng outputs/v10_benchmarks/).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "5. team_docs/ (tệp 01..06 & zalo_update_message.txt) & HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md: ", "Bộ tài liệu nội bộ đồng bộ 25/12/2026 kèm báo cáo kiểm toán xung đột code và bảng chấm điểm theo thang VNPT AI (tệp 06). Các tệp 01..06_*.md ở thư mục gốc là tài liệu nghiên cứu nền ngày 22/12/2026.", indent_cm=0.7, space_after_pt=3)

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
        "Dự án V-Mimic Studio - VNPT AI Hackathon 2026 (Cập nhật đồng bộ: 25/12/2026 - v10.1 + Parcel Sorting)",
    )

    _add_bw_box(
        doc,
        "TÓM TẮT TRẠNG THÁI HIỆN TẠI ĐỂ CẢ ĐỘI NẮM NHANH",
        [
            ("Trạng thái hợp nhất ngày 26/12/2026: ", "Cả 3 lớp đã nằm chung và đồng bộ trên main: tab Trạm VNPT (Lõi v10.1) (hai chiều 112/115, bị quấy 44/50, nói & chỉ tay 92/120, gói 3 món CLI 24/25), mở rộng Parcel Sorting Franka Panda đặt VNPT AI ưu tiên #1 ở chế độ auto (held-out 420/420, 0 nguy hiểm, K1 <= 14,4 N, chặn khai gian 30/30 held-out / 38/38 tổng, Gemini live 5/5 HTTP 200 cho 2 câu lệnh) và nền 5 ngón Shadow Hand 48-DOF / Kho Tọa độ Vàng (v9.0). Tuân thủ thiết kế theo Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP. Tổng kiểm thử theo hồ sơ hợp nhất: 268/268 pytest (122 bài v10.1/v9.0 + 146 bài Parcel Sorting; lưu ý bài cũ test_v60 từng trượt trên Python 3.12)."),
            ("Đồng bộ hồ sơ & kết quả chấm điểm VNPT AI: ", "proposal_round1/ (DOCX song ngữ + 12 Slide VNPT Deep-Blue mới + video điện ảnh 3m12s + video trạm 36s) và web_showcase/index.html đã được đồng bộ 100% số liệu. Đánh giá nội bộ (team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md): Vòng 1 hiện đạt 85,5/100 (lên 89,5-93/100 khi điền chỗ trống + QR + khảo sát); mức sẵn sàng Vòng 2 đạt 69,5/100 trước khi có khóa API VNPT live ngày 29/12."),
            ("Giới hạn trung thực & việc cần chốt trước 26/12: ", "Xung >38 N còn ở 22/40 lượt gắp mặt bàn (vs 4/75 khay-khay); ACT/Failure Memory chưa hơn planner cố định (p = 1,0); Parcel Sorting chưa dùng camera; chưa có API VNPT live, verifyta, người dùng thật hay robot thật. Việc gấp: deploy web_showcase/, chạy finalize_submission.py (điền [ĐIỀN / [Họ tên & tạo QR), xác nhận >=18 tuổi, và nộp sớm trước hạn 26/12."),
        ],
        font_size_pt=9.9,
    )

    _add_heading(doc, "1. Lịch sử các phiên bản đã hoàn thành")
    _add_bw_table(
        doc,
        ["Phiên bản", "Thời điểm", "Các nâng cấp và kết quả kiểm chứng chính"],
        [
            [
                "v0.1 - v1.0",
                "22/12/2026\n(Lõi PoC)",
                "Nghiên cứu nền VNPT AI 2026 (01-06). Dựng Python 3.10 qua uv, hoàn thiện src/01..04, chạy lô đa robot Panda/UR5e (8/10 PASS), xuất LeRobotDataset v2.1 và chuẩn hóa văn bản Word trắng đen.",
            ],
            [
                "v2.0 - v4.0",
                "22 - 23/12/2026\n(Studio & DexArm-22)",
                "PickPlaceCan 5/5 PASS, Ablation 0,0% -> 91,7% Unseen, OOD 82,5%; DexArm-22 đạt 20/20 PASS và 12/12 OOD; dựng bộ Proposal & Slide gốc.",
            ],
            [
                "v5.0 - v8.1",
                "23/12/2026\n(Shadow 48/24 & 1080p)",
                "Tích hợp Shadow Hand E3M5 CAD Apache-2.0 (Shadow-24 18/20, Bimanual 48-DOF 22/30), xoay +/-180 độ Tay Ngửa <-> Úp, Browser Webcam WebSocket, Obsidian UI, 4 video đồ họa 3D và Video PoC 1080p 8 hồi.",
            ],
            [
                "v9.0",
                "23/12/2026\n(Voice Repair & Vault)",
                "Bổ sung 2 vòng lặp sửa sai bằng lời nói và ExperienceVault golden_traj.npz (21/21 pytest PASS). Lưu ý kiểm toán 24/12 sau đó phát hiện lỗ hổng fallback VNPT, 0-pass export và pick_and_place cứng (đã khắc phục từ v10.0).",
            ],
            [
                "v10.0",
                "24/12/2026\n(Trạm VNPT & 2 tầng)",
                "Dựng Trạm chuẩn bị thiết bị Internet VNPT (vnpt_arm_7dof & compact_arm_6dof), RGB-D perception (1,46 mm), Object-Centric Skill, ACT-mini, BT recovery, Safety Monitor, Verified Vault và Active Clarifier (33/33 pytest PASS). Đóng băng tại outputs/v10_benchmarks/.",
            ],
            [
                "v10.1\n(Kiểm toán)",
                "24/12/2026\n(I1-I17)",
                "SafeExecutionBoundary thống nhất, E-stop lock-free 400/400 (0 lệnh sau latch, 0 tick), cổng bundle bất biến HTTP 409, tách ACT-mini 190.373 tham số theo nguyên episode (0% rò rỉ), không tự đổi khay (24/24 xung đột dừng an toàn, 40/40 đối nghịch đúng), kiểm chứng BFS P1-P7 (325 trạng thái, 814 chuyển tiếp), 48/48 pytest PASS và đối soát 480/480 JSONL.",
            ],
            [
                "v10.1\n(Hoàn thiện)",
                "25/12/2026\n(2 chiều & Chỉ tay)",
                "Giới hạn tốc độ mang 0,35 m/s (rơi modem 4/10 -> 11/11), sửa 2 lỗi nhìn camera (68/82 -> 109/115), đo hai chiều 112/115 (sạch 89/115) & 109/113 & 109/115, bị quấy 44/50 GT / 42/50 cam, nói & chỉ tay A3 (tay 3D: 92/120 trúng, 0 nhầm), gói 3 món CLI (24/25 đóng đủ, 18/24 cam trả đủ). Thêm 74 test -> 122 bài v10.1/v9.0. Viết lại proposal_round1/ (bilingual, 12 Slide, video điện ảnh ~3m08s) & web_showcase/index.html.",
            ],
            [
                "Parcel Sorting\n& Kiểm toán",
                "25 - 26/12/2026\n(Đồng bộ Vòng 1)",
                "Chế độ Parcel Sorting (/static/parcel.html): 6 kiện, 4 khay, LLM từng bước (26/12 đảo VNPT AI ưu tiên #1 ở auto), Physics Envelope, E-stop lock-free, Physics Gate, ParcelVault SHA-256. 146/146 test đạt (tổng 268/268); benchmark held-out 420/420 (0 nguy hiểm, K1 <= 14,4 N, chặn khai gian 38/38); Gemini live 5/5 HTTP 200 (2 lệnh). Đã hoàn tất kiểm toán chéo toàn bộ code/docs, thiết kế lại 12 Slide VNPT Deep-Blue và đồng bộ 100% số liệu Proposal/Slide/Web/team_docs.",
            ],
        ],
        col_widths_cm=[2.2, 2.7, 11.6],
        font_size_pt=9.1,
    )

    _add_heading(doc, "2. Danh mục tệp mới nhất từng thành viên cần mở xem")
    _add_para(doc, "1. team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md: ", "Báo cáo kiểm toán toàn diện 25/12/2026: đối chiếu JSON/CSV gốc, danh sách xung đột code P0-P3 (kèm vị trí dòng & cách sửa) và bảng chấm điểm theo thang VNPT AI (Vòng 1 & Vòng 2).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "2. proposal_round1/ (đã đồng bộ Vòng 1): ", "Proposal_V-Mimic_Studio_VNPT_AI_2026.docx (song ngữ), Slide_V-Mimic_Studio_VNPT_AI_2026.pptx (12 slide), V-Mimic_Round1_Pitch_Demo.mp4 (~3m08s, video chính), V-Mimic_Station_Demo.mp4 (36s có thuyết minh) và CHECKLIST_NOP_BAI_VONG_1.md.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "3. V_MIMIC_DEMO_GUIDE.md, V_MIMIC_STUDIO_REPORT.md, V_MIMIC_PARCEL_BENCHMARK.md: ", "Cách demo 2 phút, kiến trúc 7 tầng và số đo của chế độ Parcel Sorting (/static/parcel.html).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "4. docs/v10.1_upgrade/BENCHMARK_RESULTS.md & NEGATIVE_RESULTS.md: ", "Bảng số liệu v10.1 mới nhất (25/12 hai chiều, bị quấy, chỉ tay) kèm hồ sơ 24/12 (480/480 JSONL) và kết quả âm trung thực.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "5. team_docs/01..05_*.docx và zalo_update_message.txt: ", "Trọn bộ tài liệu nội bộ, Thư mời GVHD 1 trang A4, phân công, nhật ký và Cẩm nang A-Z đã đồng bộ 25/12/2026.", indent_cm=0.7, space_after_pt=3)

    _add_heading(doc, "3. Hành động ngay ngày 25 - 26/12/2026 cho cả đội")
    _add_para(doc, "Bước 1 (Điều kiện hợp lệ & deploy Showcase): ", "Xác nhận 100% thành viên đủ 18 tuổi, điền tên GVHD/đội vào tệp 01 & 03, và đưa thư mục web_showcase/ lên Vercel/Netlify/GitHub Pages để lấy link HTTPS.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 2 (Điền chỗ trống & tạo Mã QR): ", "Chạy src/finalize_submission.py để điền tên đội, trưởng nhóm, 4 MSSV và URL vào bản Proposal VI/EN + Slide + tạo qr_showcase_bw.png. Tìm chữ [ĐIỀN, [Điền và [Họ tên đảm bảo không còn ô trống, rồi xuất PDF.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 3 (Rà soát video, test & bản quyền I12): ", "Xem lại video chính V-Mimic_Round1_Pitch_Demo.mp4 (không nộp nhầm V-Mimic_PoC_Highlight.mp4), tự thử micro/webcam nếu có thể, và hỏi BTC về tên model VNPT + giấy phép LICENSE gốc / quadprog (GPLv2+).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 4 (Khảo sát thực tế nếu còn thời gian): ", "Gửi 8 câu hỏi trong proposal_round1/survey_validation_questions.md cho 3-5 nhân viên quầy/cửa hàng (chỉ đưa câu trả lời thật vào mục 2.4).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 5 (Kiểm tra Ẩn danh và nộp sớm): ", "Mở toàn bộ link nộp & quét thử QR bằng Tab Ẩn danh/điện thoại trước khi bấm Submit sớm 4-6 tiếng trước hạn 26/12.", indent_cm=0.7, space_after_pt=3)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    out_dir = root / "team_docs"
    proof_img = root / "proposal_round1" / "figures_bw" / "parcel_safety_proof.png"
    if not proof_img.exists():
        proof_img = root / "proposal_round1" / "figures_bw" / "two_way_results.png"
    if not proof_img.exists():
        proof_img = root / "proposal_round1" / "figures_color" / "fig5_multitask_mujoco_proof.png"

    f1 = out_dir / "01_Thu_Moi_GVHD_VNPT_AI_2026.docx"
    f2 = out_dir / "02_Tong_Quan_Du_An_Cho_Thanh_Vien.docx"
    f3 = out_dir / "03_Phan_Cong_Cong_Viec_Va_Lich_Trinh_Team.docx"
    f4 = out_dir / "04_Nhat_Ky_Cap_Nhat_Du_An.docx"
    f5 = out_dir / "05_Cam_Nang_Ban_Giao_Du_An_A_Den_Z_Cho_Lead.docx"

    build_advisor_invitation(f1)
    build_member_overview(f2, proof_img)
    build_roles_and_roadmap(f3)
    build_update_log(f4)

    handover_md = root / "HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md"
    if handover_md.exists():
        convert_markdown_to_docx(handover_md, f5)
    else:
        raise FileNotFoundError(f"Missing handover markdown: {handover_md}")

    for f in (f1, f2, f3, f4, f5):
        print(f"Da xuat file Word trang den: {f} ({f.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
