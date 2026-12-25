# Kịch bản thuyết trình 12 slide và demo trực tiếp (v10.1)

Đi kèm `Slide_V-Mimic_Studio_VNPT_AI_2026.pptx`. Slide song ngữ Việt/Anh; người nói dùng tiếng Việt, câu in nghiêng để dùng khi giám khảo hỏi bằng tiếng Anh. Tổng thời gian khoảng 5 phút.

Mọi con số trên slide 8 được đọc từ `outputs/v10_1_benchmarks/two_way_results.json`. Khi đo lại, hãy chạy lại bộ xuất slide để số tự cập nhật.

## A. Lời nói theo từng slide

| Slide | Nội dung | Lời nói gợi ý | Giây |
| :---: | :--- | :--- | :---: |
| 1 | Bìa | "Chúng em làm một robot mà nhân viên quầy có thể dạy một lần, rồi đổi việc bằng lời nói." *Teach a robot once, re-task it by talking.* | 15 |
| 2 | Vấn đề | "Modem, nguồn, cáp, SIM thì vẫn vậy. Nhưng cách chia khay đổi theo gói cước và khuyến mãi. Robot lập trình cứng cần kỹ sư cho mỗi lần đổi." | 30 |
| 3 | Bốn bước | "Dạy một lần, nói quy tắc, xác nhận, robot làm và tự kiểm tra. Mô hình ngôn ngữ chỉ đề xuất quy tắc, không chạm vào động cơ." | 30 |
| 4 | Nguyên mẫu | "Robot chỉ được dạy bước đặt vào khay đỏ. Chuyển sang khay xanh là robot tự làm." | 25 |
| 5 | Kiến trúc | "Mọi lệnh đều đi qua cùng một cổng an toàn, kể cả khi mạng nơ-ron đề xuất chuyển động." | 25 |
| 6 | VNPT AI | "SmartVoice nghe, VNPT LLM hiểu, SmartVision bảo vệ khuôn mặt. Hiện các kết nối mới thử với máy chủ giả lập; đây là việc đầu tiên của Vòng 2." | 30 |
| 7 | An toàn | "Khi lời nói trái với bài đã dạy, robot hỏi lại. 24 trên 24 tình huống khó đều dừng để hỏi." | 25 |
| 8 | Kết quả | Đọc ba con số lớn trên slide, nói rõ đây là mô phỏng. | 30 |
| 9 | Tự tìm lỗi | "Khi thử chiều ngược, robot làm rơi modem 6 trên 10 lần vì đi quá nhanh. Sửa xong, đo lại được 11 trên 11. Chúng em còn sửa hai lỗi nhìn của camera." | 25 |
| 10 | Vòng 2 | "Bước tiếp theo: nhân viên chỉ vào từng món và nói, gói Gia đình gồm cái này, cái này và cái này, bỏ vào đây. Hiện Studio đã nhận lệnh nói và chỉ tay cho từng món một, mới thử bằng bàn tay mô phỏng. Phần xếp ba món vào một hộp đã chạy thử riêng trong mô phỏng." | 30 |
| 11 | Giá trị | "Theo giả định của đội, hòa vốn ở khoảng 131 bộ mỗi ngày, nên nơi bắt đầu là kho gom thiết bị cho nhiều quầy." | 25 |
| 12 | Đội ngũ | Giới thiệu ngắn từng người và phần phụ trách. | 15 |

## B. Demo trực tiếp (90 giây)

Mở Studio ở `http://127.0.0.1:7860`, chọn trạm VNPT. Chạy thử toàn bộ một lần trước khi lên trình bày.

1. **0:00–0:25, dạy một lần.** Bấm dạy modem vào khay đỏ. Nói rõ: "Thao tác mẫu ở trạm hiện do chương trình tạo trong mô phỏng."
2. **0:25–0:50, đổi việc.** Gõ "Lấy từ khay đỏ bỏ sang khay xanh". Câu này trái bài đã dạy nên robot hỏi lại. Bấm **Theo lời nói**, đợi kiểm định lại xong rồi bấm chạy.
3. **0:50–1:10, câu mơ hồ.** Gõ "Đặt vào khay đỏ hoặc khay xanh". Bấm chạy: robot đứng yên và yêu cầu nói rõ một khay.
4. **1:10–1:30, dừng khẩn cấp.** Bấm dừng khi robot đang mang đồ, chỉ vào trạng thái đã khóa.

Nếu demo hỏng, chuyển sang slide 4 và 8, và nói thẳng là demo gặp lỗi.

## C. Câu hỏi thường gặp

| Câu hỏi | Trả lời ngắn |
| :--- | :--- |
| Đã chạy trên robot thật chưa? | Chưa. Toàn bộ số đo là mô phỏng MuJoCo. *Not yet. All figures come from simulation.* |
| Đã dùng API VNPT thật chưa? | Chưa. Kết nối đã viết và thử với máy chủ giả lập. Mỗi phản hồi đều ghi rõ nguồn. |
| Có phải đội đầu tiên làm việc này không? | Không. Dạy bằng mẫu, ra lệnh bằng ngôn ngữ và chỉ tay đều có nghiên cứu trước, từ "Put-That-There" (MIT 1980) đến GIRAF 2023. Điểm mới là cách ghép cho quầy dịch vụ Việt Nam và việc bắt buộc hỏi lại. |
| Nói và chỉ tay đã chạy chưa? | Đã chạy trong Studio cho lệnh chuyển một món. Mới đo bằng bàn tay dựng 3D: 92/120 lần trúng, 28 lần không đọc được tay, 0 lần nhầm. Chưa đo với người thật. Micro tạm dùng dịch vụ của trình duyệt, sẽ thay bằng VNPT SmartVoice. |
| Mạng nơ-ron đóng góp gì? | ACT-mini đang chạy nhưng chưa cho kết quả tốt hơn đường chính. Đội báo cáo đúng như vậy. |
| Vì sao vẫn có lượt va chạm mạnh? | Chủ yếu lúc kẹp và đặt. Robot thật cần kẹp mềm hoặc cảm biến lực; đây là rủi ro đã nêu. |
| Số hòa vốn lấy từ đâu? | Từ giả định ghi trên slide, không phải số liệu VNPT. Công thức nằm ở mục 7 của hồ sơ. |
