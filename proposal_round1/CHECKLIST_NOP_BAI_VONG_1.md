# Checklist Kiểm Tra Trước Khi Nộp Bài Vòng 1 (Hạn Chót: 26/12/2026)

> Rà soát lần lượt **10 bước bắt buộc** này trước khi bấm nộp ít nhất **4–6 tiếng** (khuyến nghị nộp sáng 26/12 hoặc tối 25/12) để tránh 100% lỗi mất điểm oan!

## A. Kiểm Tra Điều Kiện Hợp Lệ (Bắt buộc)
- [ ] **1. Kiểm tra độ tuổi ≥ 18:** Xác nhận 100% thành viên đều đã đủ 18 tuổi theo giấy tờ tùy thân (quy định bắt buộc của VNPT AI Hackathon).
- [ ] **2. Khóa danh sách thành viên:** Kiểm tra kỹ họ tên, email, SĐT, trưởng nhóm trên cổng `hackathon.vnptai.io` (lưu ý: **không được thay đổi thành viên sau khi BTC xác nhận**).

## B. Điền Thông Tin Định Danh & Đồng Bộ 1-Lệnh
- [ ] **3. Deploy Website Showcase miễn phí (30 giây):** Kéo thả thư mục `web_showcase/` vào [app.netlify.com/drop](https://app.netlify.com/drop) để lấy link HTTPS công khai.
- [ ] **4. Chạy lệnh chốt đồng bộ & tạo Mã QR trắng đen:**
  ```powershell
  .\.venv\Scripts\python.exe src\finalize_submission.py --team-name "TÊN ĐỘI" --leader "Họ Tên - SĐT - Email" --website-url "https://link-netlify-cua-doi.app"
  ```
- [ ] **5. Quay 15 giây cảnh tay người thật (rất khuyên làm!):**
  ```powershell
  .\.venv\Scripts\python.exe src\06_human_to_robot_splitscreen.py --record-seconds 15
  .\.venv\Scripts\python.exe src\build_showcase_assets.py
  .\.venv\Scripts\python.exe src\render_poc_video.py --with-tts
  ```

## C. Kiểm Tra Bộ Tệp Nộp & Quyền Truy Cập (Chống Lỗi Kinh Điển)
- [ ] **6. Xuất kèm bản PDF dự phòng:** Mở `Proposal_V-Mimic_Studio_VNPT_AI_2026.docx` và `Slide_V-Mimic_Studio_VNPT_AI_2026.pptx` trong Word/PowerPoint, kiểm tra lại không còn dấu `[ĐIỀN ...]`, lưu thêm bản `.pdf` phòng trường hợp cổng BTC yêu cầu PDF hoặc chống nhảy font.
- [ ] **7. Đăng Video PoC lên YouTube (Unlisted) hoặc Google Drive:** Mở chế độ **Anyone with the link can view** (hoặc Unlisted trên YouTube).
- [ ] **8. KIỂM TRA BẰNG TAB ẨN DANH (INCOGNITO):** Mở cửa sổ trình duyệt ẩn danh (chưa đăng nhập Google), bấm thử **Link Website Showcase** + **Link Video PoC** + quét thử **Mã QR** bằng điện thoại để chắc chắn BGK mở được 100%!
- [ ] **9. Rà soát đủ 18 tiểu mục 100 điểm:** Đảm bảo có đủ: Đề bài 05 (Sản xuất + Bán lẻ), 4 API VNPT AI, NĐ 13/2023, TAM–SAM–SOM, bảng đối thủ, bảng kết quả thực nghiệm thật (`PickPlaceCan`, `Ablation`, `OOD T0–T3`) và phần Năng lực đội ngũ.
- [ ] **10. Nộp bài sớm trước hạn tối thiểu 4–6 tiếng** và chụp ảnh màn hình xác nhận nộp bài thành công!
