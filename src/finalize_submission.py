"""
Công cụ chốt đồng bộ 1-lệnh trước khi nộp bài Vòng 1 (`finalize_submission.py`):
  1. Tạo Mã QR thuần trắng đen 300 DPI trỏ tới Website Showcase của đội.
  2. Tự động điền Tên đội, Trưởng nhóm, Link Website vào Proposal Markdown.
  3. Xuất lại sạch sẽ Proposal Word thuần trắng đen (kèm Mã QR), 12 Slide Keynote `.pptx` và các file team!

Ví dụ chạy:
  .\.venv\Scripts\python.exe src\finalize_submission.py ^
      --team-name "V-Mimic Builders" ^
      --leader "Nguyen Van A - 09xx - a@uni.edu.vn" ^
      --website-url "https://v-mimic-vnpt-ai.netlify.app"
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import qrcode

ROOT = Path(__file__).resolve().parent.parent


def generate_bw_qr(url: str, out_path: Path) -> Path:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=12,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("L")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out_path))
    print(f"Da tao Ma QR trang den: {out_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Chốt thông tin đội, tạo QR trắng đen & xuất lại toàn bộ hồ sơ Vòng 1")
    parser.add_argument("--team-name", type=str, default="", help="Tên đội thi chính thức")
    parser.add_argument("--leader", type=str, default="", help="Thông tin trưởng nhóm (Họ tên - SĐT - Email)")
    parser.add_argument("--website-url", type=str, default="", help="Link HTTPS Website Showcase sau khi deploy")
    args = parser.parse_args()

    prop_md = ROOT / "proposal_round1" / "proposal_v_mimic_full.md"
    txt = prop_md.read_text(encoding="utf-8")

    if args.team_name:
        txt = txt.replace("[ĐIỀN TÊN ĐỘI]", args.team_name)
    if args.leader:
        txt = txt.replace("[Họ tên - SĐT - Email]", args.leader)
    if args.website_url:
        txt = txt.replace("[ĐIỀN LINK GITHUB PAGES / NETLIFY]", args.website_url)
        generate_bw_qr(args.website_url, ROOT / "proposal_round1" / "figures_bw" / "qr_showcase_bw.png")
        generate_bw_qr(args.website_url, ROOT / "proposal_round1" / "figures_color" / "qr_showcase_bw.png")

    prop_md.write_text(txt, encoding="utf-8")

    py = sys.executable
    for script in ("src/export_proposal_docx.py", "src/export_pitch_pptx.py", "src/export_team_and_advisor_docs.py"):
        subprocess.run([py, str(ROOT / script)], check=True)
    print("HOAN TAT DONG BO TOAN BO HO SO VONG 1!")


if __name__ == "__main__":
    main()
