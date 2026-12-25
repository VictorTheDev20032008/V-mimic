"""
Công cụ chốt đồng bộ 1-lệnh trước khi nộp bài Vòng 1 (`finalize_submission.py`):
  1. Tạo Mã QR thuần trắng đen 300 DPI trỏ tới Website Showcase của đội.
  2. Tự động điền Tên đội, Trưởng nhóm, Thành viên, Link Website vào Proposal tiếng Việt và tiếng Anh.
     Slide đọc lại các thông tin này từ Proposal tiếng Việt.
  3. Xuất lại sạch sẽ Proposal Word thuần trắng đen (kèm Mã QR), 12 Slide Keynote `.pptx` và các file team!

Ví dụ chạy:
  .\.venv\Scripts\python.exe src\finalize_submission.py ^
      --team-name "V-Mimic Builders" ^
      --leader "Nguyen Van A - 09xx - a@uni.edu.vn" ^
      --members "Nguyen Van A - 2100001; Tran B - 2100002; Le C - 2100003; Pham D - 2100004" ^
      --website-url "https://v-mimic-vnpt-ai.netlify.app"
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def generate_bw_qr(url: str, out_path: Path) -> Path:
    params = cv2.QRCodeEncoder_Params()
    params.correction_level = cv2.QRCodeEncoder_CORRECT_LEVEL_M
    code = cv2.QRCodeEncoder_create(params).encode(url)
    code = code[np.ix_((code == 0).any(axis=1), (code == 0).any(axis=0))]  # bỏ viền có sẵn
    code = np.pad(code, 4, constant_values=255)  # viền trắng 4 ô theo chuẩn QR
    img = cv2.resize(code, None, fx=12, fy=12, interpolation=cv2.INTER_NEAREST)

    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    if decoded != url:
        raise RuntimeError(f"Mã QR đọc lại không khớp link: {decoded!r}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imencode(".png", img)[1].tofile(str(out_path))  # imwrite lỗi với đường dẫn tiếng Việt trên Windows
    print(f"Da tao Ma QR trang den: {out_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Chốt thông tin đội, tạo QR trắng đen & xuất lại toàn bộ hồ sơ Vòng 1")
    parser.add_argument("--team-name", type=str, default="", help="Tên đội thi chính thức")
    parser.add_argument("--leader", type=str, default="", help="Thông tin trưởng nhóm (Họ tên - SĐT - Email)")
    parser.add_argument("--members", type=str, default="", help="4 thành viên 'Họ tên - MSSV', cách nhau bằng dấu ;, theo thứ tự bảng ở mục 9")
    parser.add_argument("--website-url", type=str, default="", help="Link HTTPS Website Showcase sau khi deploy")
    args = parser.parse_args()

    members = [m.strip() for m in args.members.split(";") if m.strip()]
    for name in ("proposal_v_mimic_full.md", "proposal_v_mimic_full_en.md"):
        prop_md = ROOT / "proposal_round1" / name
        txt = prop_md.read_text(encoding="utf-8")
        if args.team_name:
            txt = txt.replace("[ĐIỀN TÊN ĐỘI]", args.team_name)
        if args.leader:
            txt = txt.replace("[Họ tên - SĐT - Email]", args.leader)
        for member in members:
            txt = txt.replace("[Điền họ tên - MSSV]", member, 1)
        if args.website_url:
            txt = txt.replace("[ĐIỀN LINK GITHUB PAGES / NETLIFY]", args.website_url)
        prop_md.write_text(txt, encoding="utf-8")

    if args.website_url:
        generate_bw_qr(args.website_url, ROOT / "proposal_round1" / "figures_bw" / "qr_showcase_bw.png")
        generate_bw_qr(args.website_url, ROOT / "proposal_round1" / "figures_color" / "qr_showcase_bw.png")

    py = sys.executable
    for script in ("src/export_proposal_docx.py", "src/export_pitch_pptx.py", "src/export_team_and_advisor_docs.py"):
        subprocess.run([py, str(ROOT / script)], check=True)
    print("HOAN TAT DONG BO TOAN BO HO SO VONG 1!")


if __name__ == "__main__":
    main()
