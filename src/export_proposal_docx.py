r"""
Chuyển đổi `proposal_round1/proposal_v_mimic_full.md` thành tài liệu Word (.docx)
thuần trắng đen (Times New Roman, nền trắng chữ đen #000000):
  - Không màu sắc, không tô nền bảng/khung
  - Không ký hiệu đầu dòng (không bullet, không gạch đầu dòng)
  - Không icon / emoji
  - Không header, không footer
  - Thay khối mã Mermaid bằng bảng tóm tắt kiến trúc 5 tầng dễ đọc trong Word

Chạy bằng: .\.venv\Scripts\python.exe src\export_proposal_docx.py
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

BLACK = RGBColor(0x00, 0x00, 0x00)

# Loại bỏ toàn bộ emoji, ký hiệu trang trí & biến thể Unicode
_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0000FE00-\U0000FE0F"
    "\U0000200D"
    "\U000020E3"
    "]+",
    flags=re.UNICODE,
)


_PAGE_BREAK = "[PAGE_BREAK]"


def _clean_text(text: str) -> str:
    text = _EMOJI_RE.sub("", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    text = text.replace(r"$\pi_0$", "pi-0")
    text = text.replace("\\$", "$")
    text = text.replace("•", "")
    text = text.replace("·", "-")
    text = text.replace("↔", "<->")
    text = text.replace("≥", ">=")
    text = text.replace("≤", "<=")
    text = text.replace("×", "x")
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def _disable_headers_footers(doc: Document) -> None:
    """Bỏ hoàn toàn header và footer (không tạo tệp header/footer XML, đặt khoảng cách = 0)."""
    for sec in doc.sections:
        sec.header_distance = Cm(0)
        sec.footer_distance = Cm(0)
        sectPr = sec._sectPr
        for tag in ("w:headerReference", "w:footerReference"):
            for el in list(sectPr.findall(qn(tag))):
                sectPr.remove(el)


def _set_thin_black_table_borders(table) -> None:
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def _set_cell_margins(cell, top=80, bottom=80, left=110, right=110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for name, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _add_formatted_runs(paragraph, text: str, font_size_pt: float = 12.0, force_bold: bool = False) -> None:
    text = _clean_text(text).replace("`", "")
    tokens = re.split(r"(\*\*.*?\*\*|\*.*?\*)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            r = paragraph.add_run(tok[2:-2].replace("*", ""))
            r.bold = True
        elif tok.startswith("*") and tok.endswith("*"):
            r = paragraph.add_run(tok[1:-1].replace("*", ""))
            r.italic = True
            r.bold = force_bold
        else:
            r = paragraph.add_run(tok)
            r.bold = force_bold
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size_pt)
        r.font.color.rgb = BLACK


def _add_bw_table(doc: Document, rows: list[list[str]]) -> None:
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    _set_thin_black_table_borders(table)

    total_w_cm = 16.5
    col_w = Cm(total_w_cm / ncols)

    for r_idx, row in enumerate(rows):
        trPr = table.rows[r_idx]._tr.get_or_add_trPr()
        if r_idx == 0:
            trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
        trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

        for c_idx in range(ncols):
            cell = table.cell(r_idx, c_idx)
            cell.width = col_w
            _set_cell_margins(cell)
            cell_p = cell.paragraphs[0]
            cell_p.text = ""
            cell_p.paragraph_format.space_before = Pt(1)
            cell_p.paragraph_format.space_after = Pt(1)
            cell_p.paragraph_format.line_spacing = 1.15
            cell_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            if c_idx < len(row):
                cell_text = row[c_idx].replace("<br/>", "\n")
                _add_formatted_runs(
                    cell_p,
                    cell_text,
                    font_size_pt=10.5,
                    force_bold=(r_idx == 0),
                )

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def convert_markdown_to_docx(md_path: Path, docx_path: Path, second_md: Path | None = None) -> None:
    """`second_md` (bản tiếng Anh) được nối vào sau, bắt đầu ở trang mới."""
    lines = md_path.read_text(encoding="utf-8").splitlines()
    if second_md is not None:
        lines += [_PAGE_BREAK, *second_md.read_text(encoding="utf-8").splitlines()]
    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.font.color.rgb = BLACK
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(2.0)
        sec.left_margin = Cm(2.5)
        sec.right_margin = Cm(2.0)

    _disable_headers_footers(doc)

    i = 0
    in_code_block = False
    code_lang = ""
    code_lines: list[str] = []

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            if in_code_block:
                if code_lang.lower() == "mermaid":
                    # Thay sơ đồ Mermaid bằng bảng kiến trúc 5 tầng thuần trắng đen dễ đọc trong Word
                    arch_rows = [
                        ["Tầng hệ thống", "Thành phần chính", "Đầu vào -> Đầu ra"],
                        ["Tầng 1: Thu thập & Bảo mật", "VNPT SmartVision (Auto-Blur Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP) + VNPT SmartVoice STT", "Video/Webcam & Giọng nói tiếng Việt -> Hình ẩn danh + Văn bản"],
                        ["Tầng 2: Ngữ nghĩa & Hỏi lại", "VNPT LLM V Swift (120B) + ActiveSkillClarifier + Nhãn nguồn LIVE/LOCAL/MOCK", "Lời nói tiếng Việt + thao tác mẫu -> Quy tắc JSON cứng (dừng hỏi khi mâu thuẫn)"],
                        ["Tầng 3: Nhận thức & Kỹ năng", "RGB-D Perception (1,42 mm) + Object-Centric Skill + MediaPipe Pointing + ACT-mini (190.373 tham số CPU)", "Ảnh màu/độ sâu & chỉ tay A3 -> Quỹ đạo tương đối theo vật thể (băm SHA-256)"],
                        ["Tầng 4: Cổng an toàn thống nhất", "SafeExecutionBoundary (v10.1) + Lock-Free E-Stop + PhysicsEnvelope (Parcel Sorting)", "Mọi lệnh chuyển động (0-LLM trực tiếp) -> Lệnh đã kiểm định lực/vùng/vật cản"],
                        ["Tầng 5: Kho kỹ năng & Kiểm định", "VerifiedSkillVault / ParcelVault (SHA-256, HTTP 409) + VNPT V Flash QA + LeRobotDataset v2.1", "Kiểm định vật lý độc lập -> Kho Tọa độ Vàng & gói dữ liệu chuẩn quốc tế"],
                    ]
                    _add_bw_table(doc, arch_rows)
                else:
                    p = doc.add_paragraph()
                    p.paragraph_format.left_indent = Cm(0.5)
                    r = p.add_run("\n".join(code_lines))
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(10.5)
                    r.font.color.rgb = BLACK
                code_lines = []
                code_lang = ""
                in_code_block = False
            else:
                in_code_block = True
                code_lang = stripped[3:].strip()
            i += 1
            continue

        if in_code_block:
            code_lines.append(line)
            i += 1
            continue

        if stripped == _PAGE_BREAK:
            doc.add_page_break()
            i += 1
            continue

        if not stripped or stripped == "---":
            i += 1
            continue

        # Bảng Markdown
        if stripped.startswith("|") and stripped.endswith("|"):
            table_rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row_txt = lines[i].strip().strip("|")
                cells = [c.strip() for c in row_txt.split("|")]
                if not all(set(c.replace(":", "").replace("-", "").strip()) == set() for c in cells):
                    table_rows.append(cells)
                i += 1
            _add_bw_table(doc, table_rows)
            continue

        # Nhúng hình ảnh thuần trắng đen 300 DPI: [FIGURE:filename.png|Chú thích hình] hoặc [QR:filename.png|Chú thích]
        if (stripped.startswith("[FIGURE:") or stripped.startswith("[QR:")) and stripped.endswith("]"):
            is_qr = stripped.startswith("[QR:")
            prefix = "[QR:" if is_qr else "[FIGURE:"
            inner = stripped[len(prefix) : -1]
            parts = inner.split("|", 1)
            fig_name = parts[0].strip()
            fig_caption = parts[1].strip() if len(parts) > 1 else ""
            fig_path = md_path.parent / "figures_bw" / fig_name
            if fig_path.exists():
                p_img = doc.add_paragraph()
                p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_img.paragraph_format.space_before = Pt(4)
                p_img.paragraph_format.space_after = Pt(2)
                p_img.paragraph_format.keep_with_next = True
                p_img.add_run().add_picture(str(fig_path), width=Inches(1.65 if is_qr else 6.45))
                if fig_caption:
                    p_cap = doc.add_paragraph()
                    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p_cap.paragraph_format.space_after = Pt(8)
                    _add_formatted_runs(p_cap, f"*{fig_caption}*", font_size_pt=10.5)
            i += 1
            continue

        # Tiêu đề chính (H1)
        if stripped.startswith("# "):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            _add_formatted_runs(p, stripped[2:], font_size_pt=15.0, force_bold=True)
        # Tiêu đề mục lớn (H2)
        elif stripped.startswith("## "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(5)
            p.paragraph_format.keep_with_next = True
            _add_formatted_runs(p, stripped[3:], font_size_pt=13.5, force_bold=True)
        # Tiêu đề tiểu mục (H3)
        elif stripped.startswith("### "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            _add_formatted_runs(p, stripped[4:], font_size_pt=12.5, force_bold=True)
        # Đoạn trích dẫn (> ...) -> chuyển thành đoạn văn thẳng hàng sạch, không khung màu
        elif stripped.startswith("> "):
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(3)
            _add_formatted_runs(p, stripped[2:], font_size_pt=11.5)
        # Mọi dòng bullet (* hoặc -) -> chuyển thành đoạn văn thường KHÔNG CÓ KÝ HIỆU ĐẦU DÒNG
        elif stripped.startswith("* ") or stripped.startswith("- "):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Cm(0.75)
            p.paragraph_format.space_after = Pt(4)
            _add_formatted_runs(p, stripped[2:], font_size_pt=12.0)
        # Dòng đánh số (1. 2. 3.) -> giữ nguyên số thứ tự sạch sẽ dạng văn bản thường
        elif re.match(r"^\d+\.\s+", stripped):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Cm(0.75)
            p.paragraph_format.space_after = Pt(4)
            _add_formatted_runs(p, stripped, font_size_pt=12.0)
        else:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_after = Pt(5)
            _add_formatted_runs(p, stripped, font_size_pt=12.0)

        i += 1

    docx_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(docx_path))
    print(f"Da xuat Proposal Word trang den: {docx_path} ({docx_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    convert_markdown_to_docx(
        root / "proposal_round1" / "proposal_v_mimic_full.md",
        root / "proposal_round1" / "Proposal_V-Mimic_Studio_VNPT_AI_2026.docx",
        second_md=root / "proposal_round1" / "proposal_v_mimic_full_en.md",
    )
    handover_md = root / "HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md"
    if handover_md.exists():
        convert_markdown_to_docx(
            handover_md,
            root / "team_docs" / "05_Cam_Nang_Ban_Giao_Du_An_A_Den_Z_Cho_Lead.docx",
        )
