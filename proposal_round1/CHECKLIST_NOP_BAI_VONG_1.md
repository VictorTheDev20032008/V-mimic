# Checklist nộp bài Vòng 1 (hạn 26/12/2026)

Nên nộp trước hạn vài tiếng. Các mục đánh dấu **[ĐỘI]** chỉ đội mới làm được.

## A. Điều kiện hợp lệ
- [ ] **[ĐỘI]** Mọi thành viên đủ 18 tuổi, đối chiếu với giấy tờ và thể lệ trên trang cuộc thi.
- [ ] **[ĐỘI]** Họ tên, email, số điện thoại và trưởng nhóm trên cổng đăng ký đã đúng.

## B. Điền thông tin và xuất hồ sơ
- [ ] **[ĐỘI]** Đưa `web_showcase/` lên mạng và lấy link HTTPS.
- [ ] Chạy một lệnh để điền thông tin vào cả bản tiếng Việt, bản tiếng Anh và slide:

  ```powershell
  .\.venv\Scripts\python.exe src\finalize_submission.py --team-name "TÊN ĐỘI" --leader "Họ Tên - SĐT - Email" --members "A - MSSV; B - MSSV; C - MSSV; D - MSSV" --website-url "https://link-cua-doi"
  ```

- [ ] Tìm chữ `[ĐIỀN` và `[Điền` trong file Word và slide, bảo đảm không còn chỗ trống.
- [ ] Mở Word và PowerPoint, lưu thêm bản PDF.

## C. Kiểm tra nội dung
- [ ] Số liệu trong Word, slide, trang giới thiệu và video khớp nhau. Nguồn số: `outputs/v10_1_benchmarks/two_way_results.json`, `disturbed_results.json` (bị quấy giữa chừng) `kit_prototype_results.json` (bản thử gói thiết bị) và `talk_point_results.json` (nói và chỉ tay, đo bằng bàn tay dựng 3D).
- [ ] **[ĐỘI]** Bật micro và webcam ở trạm, tự thử nói và chỉ tay. Phần này mới thử bằng bàn tay và câu nói giả lập, chưa ai thử thật.
- [ ] Không có câu nào nói đã chạy robot thật, đã dùng API VNPT thật hoặc đã khảo sát, trừ khi đội đã làm.
- [ ] **[ĐỘI]** Xem và nộp video mới `V-Mimic_Station_Demo.mp4` (có phụ đề, chưa có tiếng; lời đọc gợi ý trong `video_voiceover_script.txt`). Không nộp `V-Mimic_PoC_Highlight.mp4`: đó là câu chuyện nhà máy của bản v9.0.
- [ ] **[ĐỘI]** Xem `V-Mimic_Full_Demo.mp4` (gần 5 phút rưỡi, có phụ đề, chưa có tiếng; lời đọc trong `full_demo_voiceover_script.txt`): đủ mọi tính năng, để cho giám khảo xem. Vòng 1 khuyên video 2–3 phút, nên nếu cổng nộp giới hạn thời lượng thì dùng bản ngắn 36 giây ở trên hoặc cắt bớt phần 16–22.
- [ ] Chạy kiểm thử (nên tắt chương trình nặng khác: máy quá tải làm 2 bài có giới hạn thời gian báo lỗi):

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests -q
  ```

## D. Nộp bài
- [ ] Mở link trang giới thiệu và video bằng cửa sổ ẩn danh; quét thử mã QR bằng điện thoại.
- [ ] **[ĐỘI]** Nộp bài trên cổng và chụp màn hình xác nhận.

## E. Nên làm nếu còn thời gian
- [ ] **[ĐỘI]** Gửi khảo sát trong `survey_validation_questions.md` cho 3 đến 5 nhân viên quầy hoặc cửa hàng. Chỉ đưa câu trả lời thật vào mục 2.3.
- [ ] **[ĐỘI]** Hỏi BTC tên chính thức của mô hình ngôn ngữ VNPT được dùng và cách lấy khóa API.
- [ ] **[ĐỘI]** Chọn giấy phép cho kho mã. Thư viện `quadprog` dùng GPL nên cần thay trước khi bán sản phẩm đóng.
