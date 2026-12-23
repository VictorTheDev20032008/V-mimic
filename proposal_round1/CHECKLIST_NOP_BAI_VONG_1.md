# Checklist Kiểm Tra Trước Khi Nộp Bài Vòng 1 (Hạn Chót: 26/12/2026)

> Rà soát lần lượt **10 bước bắt buộc** này trước khi bấm nộp ít nhất **4–6 tiếng** (khuyến nghị nộp sáng 26/12 hoặc tối 25/12) để tránh 100% lỗi mất điểm oan! *(Phiên bản hồ sơ hiện tại: **`v9.0` · `21/21 pytest PASS`**)*

## A. Kiểm Tra Điều Kiện Hợp Lệ (Bắt buộc)
- [ ] **1. Kiểm tra độ tuổi ≥ 18:** Xác nhận 100% thành viên đều đã đủ 18 tuổi theo giấy tờ tùy thân (quy định bắt buộc của VNPT AI Hackathon).
- [ ] **2. Khóa danh sách thành viên:** Kiểm tra kỹ họ tên, email, SĐT, trưởng nhóm trên cổng `hackathon.vnptai.io` (lưu ý: **không được thay đổi thành viên sau khi BTC xác nhận**).

## B. Điền Thông Tin Định Danh & Đồng Bộ 1-Lệnh
- [ ] **3. Xác nhận link Website Showcase (`web_showcase/`):** Trang Obsidian Minimalist (đã cấu hình tự deploy lên **Vercel** qua `vercel.json`, hoặc kéo thả vào [app.netlify.com/drop](https://app.netlify.com/drop)) hiển thị đầy đủ: Official Pitch Reel 720p, **4 Video Đồ họa 3D**, **15+ video MuJoCo**, bảng **Ablation `v9.0` Voice Repair & Experience Vault Recall**, và Máy tính ROI.
- [ ] **4. Chạy lệnh chốt đồng bộ & tạo Mã QR trắng đen:**
  ```powershell
  Set-Location -LiteralPath 'D:\[Project] VNPT-AI'
  .\.venv\Scripts\python.exe src\finalize_submission.py --team-name "TÊN ĐỘI" --leader "Họ Tên - SĐT - Email" --website-url "https://link-showcase-cua-doi.app"
  ```
- [ ] **5. Kiểm tra kiểm thử tự động & Video PoC 1080p 8 hồi:**
  - `proposal_round1/V-Mimic_PoC_Highlight.mp4` (**Full HD 1080p · 95,3s · 8 hồi · giọng Việt `vi-VN-NamMinhNeural`**) đã dựng sẵn, âm thanh & hình ảnh đồng bộ.
  - Chạy lại xác nhận toàn xanh:
  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests\ -v
  ```
  *(Phải đạt **`21/21 PASSED`** — bao gồm kiểm tra giới hạn từ & 0 nhãn điểm thi trong Proposal và 12 Slide).*

## C. Kiểm Tra Bộ Tệp Nộp & Quyền Truy Cập (Chống Lỗi Kinh Điển)
- [ ] **6. Xuất kèm bản PDF dự phòng:** Mở `Proposal_V-Mimic_Studio_VNPT_AI_2026.docx` (thuần trắng đen, 7 hình 300 DPI + QR) và `Slide_V-Mimic_Studio_VNPT_AI_2026.pptx` (**12 Slide Keynote `v9.0`**) trong Word/PowerPoint, kiểm tra không còn dấu `[ĐIỀN ...]`, lưu thêm bản `.pdf`.
- [ ] **7. Đăng Video PoC 1080p lên YouTube (Unlisted) hoặc Google Drive:** Mở chế độ **Anyone with the link can view** (hoặc Unlisted trên YouTube).
- [ ] **8. KIỂM TRA BẰNG TAB ẨN DANH (INCOGNITO):** Mở cửa sổ trình duyệt ẩn danh (chưa đăng nhập Google), bấm thử **Link Website Showcase** + **Link Video PoC** + quét thử **Mã QR** bằng điện thoại để chắc chắn BGK mở được 100%!
- [ ] **9. Rà soát nội dung cốt lõi `v9.0`:** Đảm bảo nhất quán số liệu trên Proposal, 12 Slide, Video & Website: Đề bài 05 (Sản xuất + Bán lẻ), 4 API VNPT AI, NĐ 13/2023, TAM–SAM–SOM, đối thủ, **±180° Tay Ngửa↔Úp**, **Voice-Guided Repair (`Say Hi 0%→100%`, `Bóng đỏ 0%→65% DR`) & Live Recall `94,0%`**, `48-DOF 22/30 · 98,4đ`, `Shadow-24 90% / OOD 91,7%`, `DexArm-22 20/20`, `Ablation 0%→91,7%`, và đội ngũ.
- [ ] **10. Nộp bài sớm trước hạn tối thiểu 4–6 tiếng** và chụp ảnh màn hình xác nhận nộp bài thành công!
