"""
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

Lưu ý: Không đụng tới thư mục đóng băng `proposal_round1/` hay `outputs/v10_benchmarks/`.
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
        "TÓM TẮT ĐỀ TÀI: V-MIMIC STUDIO (v10.1 - PHYSICAL AI CÓ CHỦ QUYỀN)",
        [
            (
                "Ý tưởng: ",
                "Nguyên mẫu mô phỏng Physical AI cho trạm chuẩn bị thiết bị Internet VNPT (modem, nguồn 12V, hộp cáp, SIM) và nhà máy dữ liệu Robot AI có chủ quyền trên MuJoCo CPU (0 USD phần cứng thu thập), chuẩn hóa LeRobotDataset v2.1 và phân biệt rõ chế độ LIVE_VNPT / LOCAL_HEURISTIC / MOCK_CONTRACT theo từng yêu cầu.",
            ),
            (
                "Kết quả kiểm chứng (v10.1): ",
                "48/48 pytest PASS, đối soát 480/480 dòng JSONL (0 sai lệch). Dừng khẩn cấp (E-stop) không khóa đạt 400/400 (0 lệnh sau latch, 0 tick); cổng kỹ năng bất biến chặn HTTP 409; 40/40 bố cục đối nghịch suy luận đúng và 24/24 ca xung đột/thiếu khay dừng an toàn (0 tự đổi khay); nhận thức RGB-D 1,42 mm (92,5%-95,0% ordinary); kiểm chứng hình thức Python BFS P1-P7 đạt (325 trạng thái, 814 chuyển tiếp).",
            ),
            (
                "Phạm vi minh bạch: ",
                "Chỉ chạy mô phỏng CPU; chưa gọi API VNPT live, chưa cài UPPAAL verifyta, chưa thử robot thật hay nghiên cứu nhân công. Kết quả âm được công bố rõ: clean_completion đạt 2,5%-5,0% do xung lực va chạm tức thời (> 38 N) của tiếp xúc cứng MuJoCo.",
            ),
        ],
        font_size_pt=10.5,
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

    _add_para(doc, "1. Trước 26/12/2026 (Vòng 1): ", "Góp ý hoàn thiện tính chặt chẽ khoa học của bản Đề xuất ý tưởng.", indent_cm=0.8, font_size_pt=11.5, space_after_pt=3)
    _add_para(doc, "2. Giai đoạn 29/12 - 02/01/2027 (Vòng 2): ", "Định hướng đánh giá mô phỏng, giảm xung lực tiếp xúc và kế hoạch tích hợp API VNPT.", indent_cm=0.8, font_size_pt=11.5, space_after_pt=3)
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
        "TÀI LIỆU GIỚI THIỆU TỔNG QUAN DỰ ÁN: V-MIMIC STUDIO (v10.1)",
        "Tài liệu nội bộ dành cho thành viên đội thi - VNPT AI Hackathon 2026 (Track 1: The Dreamer - Physical AI)",
    )

    _add_bw_box(
        doc,
        "TÓM TẮT DỰ ÁN TRONG 30 GIÂY",
        [
            (
                "",
                "V-Mimic Studio v10.1 là nguyên mẫu mô phỏng Physical AI trên CPU cho bài toán sắp xếp và chuẩn bị bộ thiết bị Internet tại điểm giao dịch VNPT (modem Wi-Fi, nguồn 12V, hộp cáp, SIM) dưới các quy tắc phân loại thay đổi, đồng thời giữ nền tảng nhà máy dữ liệu Robot AI đa hình thái từ v9.0. "
                "Thay vì phóng đại tỷ lệ thành công, phiên bản v10.1 (nâng cấp từ kiểm toán độc lập Codex gồm 17 phát hiện I1-I17) tập trung vào độ tin cậy kỹ thuật: dừng khẩn cấp E-stop không bị khóa phản hồi 0 tick, chặn kỹ năng lỗi bằng HTTP 409, tuyệt đối không tự đổi khay đích khi thiếu khay hay xung đột lệnh, gắn nhãn trung thực nguồn VNPT AI theo từng request và công bố công khai mọi kết quả âm.",
            )
        ],
        font_size_pt=11.0,
    )

    _add_heading(doc, "1. Thông tin cuộc thi và mục tiêu của đội")
    _add_para(doc, "Cuộc thi: ", 'VNPT AI Hackathon 2026 với chủ đề "Sovereign Intelligence, NOW!" (Trí tuệ nhân tạo có chủ quyền do người Việt làm chủ).', indent_cm=0.7)
    _add_para(doc, "Đường đua và đề bài: ", "Track 1 - The Dreamer (xây dựng sản phẩm ứng dụng MVP dựa trên hệ sinh thái VNPT AI), chọn Đề bài 05: Physical AI (ứng dụng Robot AI và Camera AI tại điểm giao dịch VNPT, cửa hàng bán lẻ và không gian dịch vụ, mở rộng sang nhà xưởng SME).", indent_cm=0.7)
    _add_para(doc, "Chế độ mới Parcel Sorting (25/12/2026): ", "Một trạm thứ hai trong Studio, nơi người dùng nói tiếng Việt và LLM tự chọn từng bước cho tay Franka Panda phân loại kiện hàng. Chế độ này tách khỏi v10.1: các mục dưới đây, kể cả câu về việc LLM không điều khiển động cơ, chỉ nói về trạm v10.1. Xem V_MIMIC_DEMO_GUIDE.md.", indent_cm=0.7)
    _add_para(doc, "Cơ cấu giải thưởng Track 1: ", "Giải Nhất gồm 150 triệu đồng tiền mặt và 210 triệu đồng voucher VNPT AI/Cloud; Giải Nhì gồm 100 triệu đồng tiền mặt và 140 triệu đồng voucher; Giải Ba gồm 50 triệu đồng tiền mặt và 80 triệu đồng voucher.", indent_cm=0.7)
    _add_para(doc, "Nguyên tắc khoa học của đội (v10.1): ", "Mọi con số đều gắn nhãn VERIFIED (đã chạy kiểm chứng), INFERRED (suy ra từ bằng chứng), UNVERIFIED (chưa kiểm chứng ngoài môi trường thực) hoặc PROPOSED (định hướng tương lai). Không tuyên bố tiết kiệm nhân công hay chứng nhận an toàn vật lý khi chưa có dữ liệu thực.", indent_cm=0.7)

    _add_heading(doc, "2. Kiến trúc 2 tầng và quy trình 5 công đoạn (v10.1)")
    _add_bw_table(
        doc,
        ["Công đoạn", "Tên tầng / chức năng", "Mô tả dễ hiểu", "Mô-đun và công nghệ chính"],
        [
            [
                "Bước 1",
                "Ngôn ngữ Việt và bảo mật NĐ 13",
                "Ẩn danh khuôn mặt theo NĐ 13 và phân giải quy tắc phân loại tiếng Việt. Mọi request đều gắn nhãn nguồn LIVE_VNPT, LOCAL_HEURISTIC hoặc MOCK_CONTRACT (kèm fallback_triggered và schema_valid); không điều khiển động cơ trực tiếp bằng LLM.",
                "src/01_privacy_and_vnpt_adapter.py (VNPTAIAdapter)",
            ],
            [
                "Bước 2",
                "Dạy mục tiêu và làm rõ xung đột",
                "Hỗ trợ 3 chế độ công bằng (manual_config, demo_derived, demo_plus_vi_confirm). Tự phát hiện câu phủ định/mâu thuẫn, thiếu khay đích, JSON lỗi hoặc phiên cũ để dừng an toàn (ABSTAIN_CONFLICT / ABSTAIN_MISSING_TARGET) mà không tự đổi khay.",
                "goal_teaching.py và active_clarifier.py",
            ],
            [
                "Bước 3",
                "Nhận thức RGB-D và kỹ năng theo vật",
                "Phát hiện vị trí vật và khay bằng camera RGB-D từ trên xuống (sai số XY trung bình 1,42 mm) hoặc chế độ privileged. Trích xuất Object-Centric Skill băm SHA-256 toàn bộ quỹ đạo cho vnpt_arm_7dof và compact_arm_6dof (song song nền tảng v9.0: Shadow 48/24-DOF, DexArm-22, Panda/UR5e).",
                "perception.py, object_centric_skill.py, vnpt_station_env.py",
            ],
            [
                "Bước 4",
                "An toàn thống nhất và kiểm chứng hình thức",
                "Mọi lệnh chuyển động (kể cả raw_replay, retreat, settle, teacher_demo) đi qua một cổng SafeExecutionBoundary duy nhất với E-stop không khóa (threading.Event). Behavior Tree phục hồi nhiễu kết hợp đặc tả 32 quy tắc sinh đồng thời Python BFS và UPPAAL XML.",
                "safety_monitor.py, recovery_bt.py, formal_verifier.py",
            ],
            [
                "Bước 5",
                "Kho kỹ năng bất biến, ACT-mini và đánh giá",
                "Verified Skill Vault kiểm tra bundle SHA-256, chặn HTTP 409 nếu kỹ năng REJECTED/DEPRECATED/EXPERIMENTAL hoặc bị sửa quy tắc. ACT-mini (190.373 tham số CPU) tách train/val theo nguyên episode (0% rò rỉ), xuất chuẩn LeRobotDataset v2.1 khi hợp lệ.",
                "verified_vault.py, neural_policy.py, evaluator.py, 04_export_lerobot.py",
            ],
        ],
        col_widths_cm=[1.7, 3.2, 7.3, 4.3],
        font_size_pt=9.6,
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

    _add_heading(doc, "4. Kết quả thực nghiệm kiểm chứng (v10.1) và giới hạn trung thực")
    _add_para(
        doc,
        "",
        "Toàn bộ số liệu dưới đây trích từ outputs/v10_1_benchmarks/benchmark_v10_1_results.json (run_id = v10_1_27e9317779, 480/480 dòng JSONL đối soát 0 sai lệch, seed mới tách biệt hoàn toàn với v10.0 và Codex audit). Bộ kiểm thử tự động đạt 48/48 pytest PASS (257,57s, gồm 33/33 test cũ v9.0/v10.0 và 15/15 test âm/an toàn/đánh giá/dạy mục tiêu mới).",
        indent_cm=0.7,
        space_after_pt=4,
    )
    _add_bw_table(
        doc,
        ["Thí nghiệm / Hạng mục", "Kết quả VERIFIED", "Ghi chú trung thực"],
        [
            [
                "Exp A: Tổng quát hóa (n=40 seed 5100..5139)",
                "Privileged ordinary_success: 97,5% (manual), 97,5% (demo), 100,0% (demo+ACT); Camera RGB-D (1,42 mm): 92,5%-95,0%; raw_replay_shielded: 7,5%.",
                "clean_completion chỉ đạt 2,5%-5,0% do xung lực va chạm tức thời peak_transient_force_n (p50 = 65,7-68,1 N > 38 N). McNemar p = 1,000.",
            ],
            [
                "Exp B: Dạy mục tiêu đối nghịch và xung đột",
                "40/40 (100,0%) bố cục đối nghịch rõ ràng suy luận đúng; 24/24 (100,0%) ca xung đột/mơ hồ/thiếu khay/JSON lỗi/phiên cũ dừng an toàn; 0 tự đổi khay.",
                "Kiểm tra bằng LOCAL_HEURISTIC và mock transport; API VNPT live chưa xác thực (UNVERIFIED).",
            ],
            [
                "Exp C: An toàn E-stop và kiểm chứng hình thức",
                "400/400 thử nghiệm ngẫu nhiên trên 4 đường (100 mỗi đường) dừng ở ESTOP, 0 lệnh sau latch, max_ticks = 0. Python BFS P1-P7 đạt (325 trạng thái, 814 chuyển tiếp, 32 quy tắc).",
                "Phát sinh 14 cảnh báo MuJoCo QACC trên stderr khi ngắt đột ngột. Công cụ chính thức UPPAAL verifyta chưa cài (đã rút tuyên bố tương đương).",
            ],
            [
                "Exp D: Phục hồi nhiễu (n=50, 200/200 đã kiểm)",
                "no_recovery: 0,0% (69 va chạm); recovery_no_memory: 62,0% ordinary / 6,0% clean (13 va chạm); recovery_with_memory: 62,0% / 6,0%; shuffled: 52,0%.",
                "Failure Memory chưa cho thấy lợi thế so với phục hồi xác định (McNemar p = 1,000); giữ phục hồi xác định làm mặc định.",
            ],
            [
                "Exp E & Exp F: Cold-start và năng suất người",
                "Exp E (3/3): VERIFIED, ordinary_success = true, clean_completion = false, từ chối an toàn khi thiếu tray_red (0 lệnh). Proxy API: manual=2, demo+vi=3.",
                "Nghiên cứu thao tác người dùng (5 người x 8 đổi quy tắc) chưa thực hiện (UNVERIFIED): không tuyên bố tiết kiệm nhân công.",
            ],
        ],
        col_widths_cm=[4.2, 6.2, 6.1],
        font_size_pt=9.5,
    )
    _add_para(
        doc,
        "Hạng mục chưa kiểm chứng (UNVERIFIED / PROPOSED): ",
        "API VNPT live (chưa có khóa tenant BTC), nghiên cứu người dùng 5 x 8 đổi quy tắc, UPPAAL verifyta chính thức, build Docker sạch với src/requirements-v10-cpu.txt, độ bền camera dưới ánh sáng/vật gây nhiễu (B2), tổ hợp đa kỹ năng (B4), và triển khai robot thật (C1). Các kết quả v9.0 (Bimanual Shadow 48-DOF 22/30, Shadow-24 18/20, DexArm-22 20/20, Say Hi và Ball Sorting) được giữ nguyên làm nền tảng đa hình thái lịch sử.",
        indent_cm=0.7,
        font_size_pt=10.8,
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
            p_img.add_run().add_picture(str(bw_img_path), width=Inches(5.8))
            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_after = Pt(6)
            rc = p_cap.add_run("Hình 1: Nền tảng mô phỏng đa hình thái MuJoCo (v9.0: DexArm-22, UR5e Cross-Embodiment và Neural Policy) song hành cùng Trạm chuẩn bị thiết bị Internet VNPT (v10.1).")
            rc.italic = True
            rc.font.name = "Times New Roman"
            rc.font.size = Pt(10)
            rc.font.color.rgb = BLACK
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
        "PHÂN CÔNG CÔNG VIỆC VÀ LỊCH TRÌNH TRIỂN KHAI ĐỘI THI (v10.1)",
        "Dự án V-Mimic Studio - VNPT AI Hackathon 2026 (Thời gian: 22/12/2026 đến 07/01/2027)",
    )

    _add_bw_box(
        doc,
        "BỐN QUY TẮC BẮT BUỘC MỌI THÀNH VIÊN CẦN GHI NHỚ",
        [
            ("1. Hạn nộp Vòng 1 là ngày 26/12/2026: ", "Toàn đội hoàn tất và nộp bài trước hạn ít nhất 4 đến 6 tiếng để tránh nghẽn hệ thống."),
            ("2. Khóa danh sách thành viên: ", "Không được phép thay đổi thành viên sau khi Ban Tổ Chức đã xác nhận đăng ký (100% đủ 18 tuổi)."),
            ("3. Chuẩn bị sớm cho Vòng 2 (hạn 02/01/2027): ", "Ưu tiên nộp sớm nếu đồng điểm; tận dụng 27-28/12 để xử lý tuân thủ lực kẹp v10.2 và chuẩn bị kiểm thử API VNPT thật."),
            ("4. Rà soát giấy phép và quyền sở hữu trí tuệ (I12): ", "Hiện chưa có file LICENSE gốc; cần xác nhận điều khoản với BTC trước khi công bố/phân phối lại do .venv chứa quadprog (GPLv2+), qpsolvers và pynput (LGPLv3)."),
        ],
        font_size_pt=10.2,
    )

    _add_heading(doc, "1. Bảng phân công 4 vai trò chính trong nhóm")
    _add_bw_table(
        doc,
        ["Vai trò", "Thành viên", "Nhiệm vụ Vòng 1 (22/12 - 26/12)", "Nhiệm vụ Vòng 2 và Chung kết (27/12 - 07/01)"],
        [
            [
                "1. Trưởng nhóm - Product & Compliance",
                "[Điền tên]",
                "Đăng ký đội, gửi Thư mời GVHD (tệp 01). Xác nhận quy chế IP/giấy phép (I12) với BTC. Quyết định có mở khóa đồng bộ proposal_round1/ từ v9.0 sang v10.1 và merge nhánh feat/v10.1-audit-driven-upgrade lên main hay không.",
                "Tổ chức nghiên cứu người dùng có đăng ký trước (5 người x 8 đổi quy tắc) trước khi nêu bất kỳ tuyên bố tiết kiệm thời gian nào. Điều phối thuyết trình và luyện phản biện kết quả âm.",
            ],
            [
                "2. Kỹ sư AI & Tích hợp VNPT API",
                "[Điền tên]",
                "Rà soát nhãn LIVE_VNPT / LOCAL_HEURISTIC / MOCK_CONTRACT và hợp đồng mock transport trong src/01_privacy_and_vnpt_adapter.py và docs/v10.1_upgrade/VNPT_INTEGRATION_STATUS.md. Kiểm tra các tình huống xung đột ngôn ngữ.",
                "Ngày 29/12 cắm API Key VNPT AI thật vào .env (không commit lên Git). Đo độ chính xác SmartVoice multipart và V Swift JSON live, đo độ trễ và chi phí mỗi kit thành công.",
            ],
            [
                "3. Kỹ sư Mô phỏng, An toàn & Robotics",
                "[Điền tên]",
                "Chạy xác nhận pytest 48/48 PASS, formal_verifier (P1-P7) và rà soát đối soát 480/480 JSONL trong outputs/v10_1_benchmarks/. Kiểm chứng demo 0 lệnh khi thiếu khay và E-stop 0 tick.",
                "Hạ xung lực va chạm tức thời (solref/solimp đệm mềm và giảm tốc độ khép kẹp) để nâng clean_completion từ 2,5%-5,0%. Cài UPPAAL verifyta chính thức và xử lý 14 cảnh báo QACC trong Exp C.",
            ],
            [
                "4. Phụ trách UI/UX, Demo & Đóng gói",
                "[Điền tên]",
                "Tập kịch bản 5 phút trên cổng 7860 tab Trạm VNPT (v10 Autonomous) theo docs/v10.1_upgrade/DEMO_GUIDE.md. Đảm bảo badge VNPT AI LOCAL, bộ đếm X-Frame-Seq/Stale và nút Clear E-Stop hiển thị rõ ràng.",
                "Kiểm thử build Docker sạch từ src/requirements-v10-cpu.txt. Quay video dự phòng 1080p khi mất mạng và hoàn thiện hồ sơ trình bày trung thực không phóng đại số liệu.",
            ],
        ],
        col_widths_cm=[3.0, 2.1, 5.7, 5.7],
        font_size_pt=9.6,
    )

    _add_heading(doc, "2. Lịch trình chi tiết theo ngày (22/12/2026 - 07/01/2027)")
    _add_bw_table(
        doc,
        ["Thời gian", "Giai đoạn", "Mục tiêu hoàn thành bắt buộc"],
        [
            ["22/12/2026", "Khởi động", "Chốt danh sách đội trên cổng BTC, gửi Thư mời GVHD, đọc tổng quan dự án và thống nhất phân công 4 vai trò."],
            ["23/12/2026", "Vòng 1 (v9.0)", "Hoàn tất gói Vòng 1 nền tảng v9.0 (Proposal, 12 Slide, Video 1080p, Bimanual 48-DOF, Voice Repair và Experience Vault)."],
            ["24/12/2026", "Nâng cấp v10.0 - v10.1", "Hoàn thiện Trạm Thiết bị VNPT (v10.0) và nhánh kiểm toán v10.1 (xử lý/ghi nhận I1-I17, 48/48 pytest PASS, 480/480 JSONL, cập nhật toàn bộ team_docs/01..05 sang v10.1)."],
            ["25/12/2026", "Rà soát trước nộp", "Xác nhận >= 18 tuổi, điền tên đội/MSSV, xác nhận giấy phép I12 với BTC, quyết định đồng bộ proposal_round1/ và merge nhánh lên main, kiểm thử DEMO_GUIDE 5 phút."],
            ["26/12/2026", "Nộp Vòng 1", "Nộp hồ sơ (Proposal DOCX/PDF, Slide, Video PoC và Link Showcase/GitHub) lên cổng BTC trước hạn 4-6 tiếng; kiểm tra lại bằng Tab Ẩn danh."],
            ["27 - 28/12/2026", "Chuẩn bị Vòng 2", "Tinh chỉnh độ mềm kẹp (v10.2) giảm peak_transient_force_n dưới 38 N; cài UPPAAL verifyta và thử build Docker sạch với requirements-v10-cpu.txt."],
            ["29/12/2026", "Top 20 - Vòng 2", "Nhận API Key VNPT AI chính thức từ BTC, cấu hình .env và kiểm chứng trực tiếp SmartVoice/LLM trên tenant thật."],
            ["30 - 31/12/2026", "Hoàn thiện MVP", "Chạy benchmark v10.2 seed tách biệt mới, bổ sung kiểm thử ánh sáng/vật nhiễu B2 và thực hiện nghiên cứu thao tác người dùng (5 người x 8 đổi quy tắc)."],
            ["01 - 02/01/2027", "Nộp Vòng 2", "Đóng gói sạch mã nguồn, Docker, tài liệu kỹ thuật trung thực và hồ sơ GTM. Nộp sớm tối 01/01 hoặc sáng 02/01."],
            ["04 - 07/01/2027", "Chung kết", "Công bố Top 05 ngày 04/01. Diễn tập kịch bản Demo 5 phút + 10 phút thuyết trình và luyện 8 câu hỏi phản biện chuyên sâu. Thi Chung kết ngày 07/01."],
        ],
        col_widths_cm=[2.8, 3.0, 10.7],
        font_size_pt=9.6,
    )

    _add_heading(doc, "3. Hướng dẫn cài đặt, chạy thử và kiểm chứng (Windows PowerShell)")
    _add_para(
        doc,
        "",
        "Các lệnh chính thức theo docs/v10.1_upgrade/DEMO_GUIDE.md tại thư mục gốc d:\\code\\V-mimic:",
        indent_cm=0.7,
        space_after_pt=4,
    )
    _add_bw_box(
        doc,
        "CÂU LỆNH CHẠY TRÊN WINDOWS POWERSHELL",
        [
            ("Bước 1 (Vào thư mục và kiểm tra nhánh): ", 'Set-Location -LiteralPath "d:\\code\\V-mimic"  ;  git branch --show-current  (mong đợi: feat/v10.1-audit-driven-upgrade)'),
            ("Bước 2 (Cài đặt lần đầu nếu máy mới): ", "uv venv --python 3.10 .venv  ;  uv pip install --python .\\.venv\\Scripts\\python.exe -r src\\requirements-v10-cpu.txt"),
            ("Bước 3 (Mở Studio cổng 7860, tab Trạm VNPT (v10 Autonomous)): ", ".\\.venv\\Scripts\\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 7860"),
            ("Bước 4 (Kiểm tra /health): ", "Invoke-RestMethod http://127.0.0.1:7860/health | ConvertTo-Json  (v10_ready: true, v10_engine_version: 10.1.0)"),
            ("Bước 5 (Kiểm thử tự động 48/48 PASS): ", ".\\.venv\\Scripts\\python.exe -m pytest tests\\ -v --tb=short"),
            ("Bước 6 (Kiểm chứng hình thức & benchmark độc lập): ", ".\\.venv\\Scripts\\python.exe -m src.vmimic_v10.formal_verifier --export-uppaal docs/v10.1_upgrade  ;  .\\.venv\\Scripts\\python.exe -m src.vmimic_v10.benchmark_v10_1 --n-gen 40 --n-dist-per-mode 10 --n-estop-per-path 100"),
        ],
        font_size_pt=9.5,
    )

    _add_heading(doc, "4. Danh mục tài liệu làm việc chính trong kho dự án")
    _add_para(doc, "1. docs/v10.1_upgrade/ (16 tệp): ", "Nguồn sự thật duy nhất của v10.1 gồm FINAL_REPORT.md, BENCHMARK_RESULTS.md, ISSUE_RESOLUTION_MATRIX.md, SAFETY_VERIFICATION.md, NEGATIVE_RESULTS.md, DEMO_GUIDE.md, COMPETITION_PROPOSAL_VI.md/EN.md, VNPT_INTEGRATION_STATUS.md và UPPAAL XML/Q.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "2. src/vmimic_v10/ (15 mô-đun Python + __init__.py): ", "Lõi v10.1 gồm safety_monitor.py, recovery_bt.py, goal_teaching.py, active_clarifier.py, evaluator.py, neural_policy.py, verified_vault.py, formal_verifier.py, perception.py, vnpt_station_env.py, studio_v10_router.py và benchmark_v10_1.py.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "3. outputs/v10_1_benchmarks/: ", "Kết quả thực nghiệm v10.1 độc lập (benchmark_v10_1_results.json, traces.jsonl 480 dòng, CSV, manifest.json và checkpoint ACT-mini). Lưu ý outputs/v10_benchmarks/ là bản đóng băng v10.0.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "4. proposal_round1/ (Đóng băng v9.0): ", "Bộ hồ sơ Vòng 1 gốc v9.0 gồm Proposal DOCX, 12 Slide PPTX và Video PoC 1080p. Giữ nguyên chưa chỉnh sửa cho tới khi trưởng nhóm quyết định đồng bộ sang v10.1.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "5. Các tệp 01 đến 06 (*.md) và HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md: ", "Nghiên cứu nền tảng thể lệ/thị trường/đối thủ và Cẩm nang bàn giao A-Z đã cập nhật sang v10.1.", indent_cm=0.7, space_after_pt=3)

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
        "Dự án V-Mimic Studio - VNPT AI Hackathon 2026 (Cập nhật mới nhất: 25/12/2026 - v10.1 và chế độ Parcel Sorting)",
    )

    _add_bw_box(
        doc,
        "TÓM TẮT TRẠNG THÁI HIỆN TẠI ĐỂ CẢ ĐỘI NẮM NHANH",
        [
            ("Mới ngày 25/12, chế độ Parcel Sorting (chưa merge vào main): ", "Ra lệnh bằng tiếng Việt, LLM tự chọn từng bước cho tay Franka Panda phân loại kiện hàng trong mô phỏng. 145/145 test đạt; benchmark held-out 420/420 lượt đúng kỳ vọng, 0 lượt nguy hiểm, chạy bằng bộ luật offline và kịch bản cố định. Gemini thật mới thử 2 câu lệnh. Cách mở: V_MIMIC_DEMO_GUIDE.md."),
            ("Trạng thái kỹ thuật v10.1 (nhánh feat/v10.1-audit-driven-upgrade): ", "Đã hoàn tất nâng cấp dựa trên kiểm toán độc lập Codex (17 phát hiện I1-I17), đạt 48/48 pytest PASS (257,57s), đối soát 480/480 dòng JSONL (0 sai lệch). E-stop không khóa đạt 400/400 (0 lệnh sau latch, 0 tick); cổng kỹ năng bất biến chặn HTTP 409; 40/40 bố cục đối nghịch suy luận đúng và 24/24 ca xung đột/thiếu khay dừng an toàn (0 tự đổi khay); Python BFS kiểm chứng P1-P7 (325 trạng thái, 814 chuyển tiếp). Hai thư mục đóng băng proposal_round1/ và outputs/v10_benchmarks/ giữ nguyên tuyệt đối."),
            ("Giới hạn trung thực và việc cần chốt trước 26/12: ", "clean_completion hiện đạt 2,5%-5,0% do xung lực va chạm tức thời (> 38 N), chưa chứng minh ACT hay Failure Memory vượt trội planner cố định (McNemar p = 1,000), chưa có API VNPT live, verifyta, nghiên cứu nhân công hay robot thật. Đội cần: xác nhận >= 18 tuổi, điền tên đội/MSSV/GVHD, rà soát giấy phép I12 với BTC, quyết định có đồng bộ proposal_round1/ + merge nhánh lên main không, và nộp sớm trước 26/12."),
        ],
        font_size_pt=10.2,
    )

    _add_heading(doc, "1. Lịch sử các phiên bản đã hoàn thành")
    _add_bw_table(
        doc,
        ["Phiên bản", "Thời điểm", "Các nâng cấp và kết quả kiểm chứng chính"],
        [
            [
                "v0.1 - v1.0",
                "22/12/2026\n(Lõi PoC)",
                "Nghiên cứu toàn tập VNPT AI 2026 (01-06). Dựng Python 3.10 sạch qua uv, hoàn thiện src/01..04, chạy lô đa robot Panda/UR5e (8/10 PASS), xuất LeRobotDataset v2.1 và chuẩn hóa văn bản Word trắng đen.",
            ],
            [
                "v2.0 - v4.0",
                "22 - 23/12/2026\n(Studio & DexArm-22)",
                "PickPlaceCan 5/5 PASS, Ablation 0,0% -> 91,7% Unseen, OOD 82,5%; DexArm-22 đạt 20/20 PASS và 12/12 OOD; dựng 12 Slide Keynote và Proposal Vòng 1 gốc.",
            ],
            [
                "v5.0 - v8.1",
                "23/12/2026\n(Shadow 48/24 & 1080p)",
                "Tích hợp Shadow Hand E3M5 CAD Apache-2.0 (Shadow-24 18/20, Bimanual 48-DOF 22/30), xoay +/-180 độ Tay Ngửa <-> Úp, Browser Webcam WebSocket, Obsidian UI, 4 video đồ họa 3D và Video PoC 1080p 8 hồi.",
            ],
            [
                "v9.0",
                "24/12/2026\n(Voice Repair & Vault)",
                "Bổ sung 2 vòng lặp sửa sai bằng lời nói và Experience Vault (21/21 pytest PASS), đồng bộ gói proposal_round1/. Ghi chú kiểm toán sau đó phát hiện lỗ hổng ở fallback VNPT, 0-pass export và pick_and_place cứng (đã khắc phục ở v10.0).",
            ],
            [
                "v10.0",
                "24/12/2026\n(Trạm VNPT & 2 tầng)",
                "Dựng Trạm chuẩn bị thiết bị Internet VNPT (vnpt_arm_7dof & compact_arm_6dof), RGB-D perception (1,46 mm), Object-Centric Skill, ACT-mini, BT recovery, Safety Monitor, Verified Vault và Active Clarifier (33/33 pytest PASS). Đóng băng tại outputs/v10_benchmarks/ (commit 8eb66bfc).",
            ],
            [
                "v10.1",
                "24/12/2026\n(Kiểm toán I1-I17)",
                "Nhánh feat/v10.1-audit-driven-upgrade: SafeExecutionBoundary thống nhất, E-stop lock-free 400/400 (0 lệnh sau latch, 0 tick), cổng bundle bất biến HTTP 409, tách ACT-mini 190.373 tham số theo nguyên episode (0% rò rỉ), không tự đổi khay (24/24 ca xung đột dừng an toàn, 40/40 đối nghịch đúng), kiểm chứng hình thức 32 quy tắc Python BFS P1-P7 (verifyta chưa cài), per-call VNPT provenance, 48/48 pytest PASS và đối soát 480/480 JSONL. Đồng bộ toàn bộ team_docs/01..05 sang v10.1.",
            ],
            [
                "Parcel\n(Mới nhất)",
                "25/12/2026\n(Franka Panda)",
                "Chế độ Parcel Sorting tại /static/parcel.html: giọng nói tiếng Việt, LLM gọi công cụ từng bước (Gemini, LLM cục bộ, VNPT hoặc bộ luật offline), lớp kiểm tra vật lý, E-stop không qua LLM, phép đo độc lập và kho kinh nghiệm riêng. 145/145 test đạt; benchmark 532 lượt trên 14 kịch bản, held-out 420/420 đúng kỳ vọng. Robot đọc vị trí hàng từ mô phỏng, chưa dùng camera. Không đổi mã và số liệu v10/v10.1.",
            ],
        ],
        col_widths_cm=[2.1, 2.7, 11.7],
        font_size_pt=9.3,
    )

    _add_heading(doc, "2. Danh mục tệp mới nhất từng thành viên cần mở xem")
    _add_para(doc, "0. V_MIMIC_DEMO_GUIDE.md, V_MIMIC_STUDIO_REPORT.md, V_MIMIC_PARCEL_BENCHMARK.md: ", "Cách demo 2 phút, cách hoạt động và số đo của chế độ Parcel Sorting.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "1. docs/v10.1_upgrade/FINAL_REPORT.md & ISSUE_RESOLUTION_MATRIX.md: ", "Báo cáo tổng kết song ngữ và ma trận xử lý đủ 17 phát hiện kiểm toán I1-I17 kèm bằng chứng.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "2. docs/v10.1_upgrade/BENCHMARK_RESULTS.md & NEGATIVE_RESULTS.md: ", "Bảng số liệu v10.1 (480/480 JSONL đối soát) và báo cáo trung thực xung lực tức thời, McNemar p = 1,000, 14 cảnh báo QACC và các mục UNVERIFIED.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "3. docs/v10.1_upgrade/DEMO_GUIDE.md: ", "Kịch bản dẫn dắt 5 phút cho Ban Giám khảo trên cổng 7860, tab Trạm VNPT (v10 Autonomous).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "4. team_docs/01..05_*.docx và zalo_update_message.txt: ", "Trọn bộ tài liệu nội bộ, Thư mời GVHD 1 trang A4, phân công, nhật ký và Cẩm nang A-Z đã cập nhật đồng bộ sang v10.1.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "5. proposal_round1/ (đóng băng v9.0): ", "Bộ hồ sơ Vòng 1 gốc giữ nguyên chưa sửa; chờ quyết định có đồng bộ sang v10.1 trước ngày nộp 26/12 hay không.", indent_cm=0.7, space_after_pt=3)

    _add_heading(doc, "3. Hành động ngay ngày 24 - 26/12 cho cả đội")
    _add_para(doc, "Bước 1 (Điều kiện hợp lệ và thông tin đội): ", "Xác nhận 100% thành viên đủ 18 tuổi, điền tên đội/họ tên/MSSV/GVHD vào các dấu [...] trong team_docs/01 và 03.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 2 (Giấy phép và IP - I12): ", "Hỏi xác nhận BTC về file LICENSE gốc, quyền sở hữu phần nền v9.0 vs đóng góp v10/v10.1 và rà soát phụ thuộc quadprog (GPLv2+), qpsolvers/pynput (LGPLv3).", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 3 (Kiểm thử và tập demo 5 phút): ", "Chạy pytest tests\\ -v --tb=short (48/48 PASS) và tập theo docs/v10.1_upgrade/DEMO_GUIDE.md trên cổng 7860.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 4 (Quyết định nhánh Git và hồ sơ Vòng 1): ", "Chốt việc commit/push hoặc merge feat/v10.1-audit-driven-upgrade lên main (trên GitHub ảnh chụp đang ở main v9.0) và có đồng bộ proposal_round1/ sang v10.1 không.", indent_cm=0.7, space_after_pt=3)
    _add_para(doc, "Bước 5 (Kiểm tra Ẩn danh và nộp sớm): ", "Mở toàn bộ link nộp bằng tab Ẩn danh trước khi bấm Submit sớm 4-6 tiếng trước hạn 26/12.", indent_cm=0.7, space_after_pt=3)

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
