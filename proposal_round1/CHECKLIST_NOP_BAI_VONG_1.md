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

- [ ] Tìm chữ `[ĐIỀN`, `[Điền` và **`[Họ tên`** trong file Word và slide, bảo đảm không còn chỗ trống.
- [ ] Mở Word và PowerPoint, lưu thêm bản PDF.

## C. Kiểm tra nội dung
- [ ] Số liệu trong Word, slide, trang giới thiệu và video khớp nhau. Nguồn số: `outputs/v10_1_benchmarks/two_way_results.json`, `disturbed_results.json` (bị quấy giữa chừng), `kit_prototype_results.json` (bản thử gói thiết bị), `talk_point_results.json` (nói và chỉ tay, đo bằng bàn tay dựng 3D) và `outputs/parcel_benchmarks/results.json` (Franka Panda Parcel Sorting held-out `420/420`, bộ luật offline trên tọa độ MuJoCo).
- [ ] **[ĐỘI]** Bật micro và webcam ở trạm, tự thử nói và chỉ tay. Phần này mới thử bằng bàn tay và câu nói giả lập, chưa ai thử thật.
- [ ] Không có câu nào nói đã chạy robot thật, đã dùng API VNPT thật hoặc đã khảo sát, trừ khi đội đã làm.
- [ ] **[ĐỘI]** Xem và nộp **video chính Vòng 1**: `V-Mimic_Round1_Pitch_Demo.mp4` (~3m08s, Full HD 1080p, bản điện ảnh đã gắn logo V-Mimic mới, sửa phát âm tên thương hiệu, bổ sung hồi Kho kỹ năng & Tọa độ Vàng, bỏ dòng "VNPT - Đề 5" ở màn kết; ghi chú lời đọc bổ sung trong `round1_pitch_voiceover_script.txt`). Bản nén 720p cho trang giới thiệu nằm tại `web_showcase/assets/videos/V-Mimic_Round1_Pitch_Demo.mp4`.
- [ ] **[ĐỘI]** Bản cắt ngắn 36 giây tại trạm thiết bị: `V-Mimic_Station_Demo.mp4` (960×720, đã lồng thuyết minh tiếng Việt + nhạc nền; bản web tại `web_showcase/assets/videos/V-Mimic_Station_Demo.mp4`). Không nộp `V-Mimic_PoC_Highlight.mp4` làm video chính vì đó là câu chuyện nhà máy của bản v9.0.
- [ ] **[ĐỘI]** Video phụ dự phòng `V-Mimic_Full_Demo.mp4` (5 phút 26 giây, có phụ đề, không tiếng; lời đọc trong `full_demo_voiceover_script.txt`): để giám khảo xem thêm nếu muốn kiểm tra chi tiết 22 cảnh.
- [ ] Kiểm tra kết quả kiểm thử tự động (**268/268 đạt**: 122 bài `v10.1/v9.0` + 146 bài `Parcel Sorting`, gồm test ưu tiên VNPT AI #1 ở chế độ `auto`; nên tắt chương trình nặng khác trước khi chạy các bài có giới hạn thời gian):

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests -q
  ```

## D. Nộp bài
- [ ] Mở link trang giới thiệu và video bằng cửa sổ ẩn danh; quét thử mã QR bằng điện thoại.
- [ ] **[ĐỘI]** Nộp bài trên cổng và chụp màn hình xác nhận.

## E. Nên làm nếu còn thời gian
- [ ] **[ĐỘI]** Gửi khảo sát trong `survey_validation_questions.md` cho 3 đến 5 nhân viên quầy hoặc cửa hàng. Chỉ đưa câu trả lời thật vào mục 2.4.
- [ ] **[ĐỘI]** Hỏi BTC tên chính thức của mô hình ngôn ngữ VNPT được dùng và cách lấy khóa API.
- [ ] **[ĐỘI]** Chọn giấy phép cho kho mã. Thư viện `quadprog` dùng GPL nên cần thay trước khi bán sản phẩm đóng.
