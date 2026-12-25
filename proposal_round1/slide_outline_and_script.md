# Kịch bản thuyết trình 12 slide, Demo đa trạm & 8 Câu hỏi Phản biện (Vòng 1)

Đi kèm **`Slide_V-Mimic_Studio_VNPT_AI_2026.pptx`** (12 slide song ngữ Việt/Anh, gắn logo chính thức V-Mimic), **`V-Mimic_Round1_Pitch_Demo.mp4`** (~3 phút, video điện ảnh Full HD 1080p đã vá tên "V-Mimic", thêm hồi Kho kỹ năng & Tọa độ Vàng, bỏ dòng "VNPT - Đề 5" ở cuối), và video trạm ngắn **`V-Mimic_Station_Demo.mp4`** (36 giây có thuyết minh).

Mọi số liệu đọc trực tiếp từ `outputs/v10_1_benchmarks/two_way_results.json` và `outputs/parcel_benchmarks/results.json`.

---

## A. Lời nói theo từng slide (khoảng 5 phút)

| Slide | Nội dung | Lời nói gợi ý | Giây |
| :---: | :--- | :--- | :---: |
| **1** | Bìa + 3 số chứng minh | "V-Mimic giúp nhân viên dạy robot một lần, rồi đổi việc bằng lời nói tiếng Việt — từ quầy thiết bị VNPT tới kho bưu kiện. Đã kiểm thử tự động 267/267 bài trong mô phỏng MuJoCo." | 15 |
| **2** | Vấn đề & Dẫn chứng VN | "VNPT có ~8,5 triệu thuê bao FTTH phủ 63 tỉnh; bưu gửi cả nước đạt 4,2 tỷ (+27%), lương tối thiểu tăng +7,2% (NĐ 293/2025). Robot cứng cần kỹ sư mỗi lần đổi khay; phát lại cũ chỉ đúng 3/40 khi lệch chỗ." | 30 |
| **3** | 4 bước & So sánh cạnh tranh | "Dạy 1 lần, nói quy tắc, xác nhận, tự kiểm tra. Khác Teleop (\$10k–100k+) hay thiết bị đeo (\$500–5k), V-Mimic dùng camera sẵn có (\$0), bắt buộc hỏi lại khi mâu thuẫn và đặt an toàn ngoài LLM." | 30 |
| **4** | Nguyên mẫu lõi | "Robot chỉ được dạy đặt modem vào khay đỏ; chuyển sang khay xanh không cần dạy lại." | 20 |
| **5** | Kiến trúc `SafeExecutionBoundary` & Kho Tọa độ Vàng | "LLM chỉ đề xuất JSON cứng. Ngoài ra, kỹ năng sửa xong lưu vào ExperienceVault (Quỹ đạo Vàng 48-DOF, chữ ký 16 chiều, EMA α=0,35) để nhận diện <2 ms và gọi thẳng; ParcelVault khóa SHA-256." | 30 |
| **6** | 4 Trụ cột VNPT AI & Pháp lý | "SmartVoice nghe, V Swift 120B hiểu quy tắc/mâu thuẫn, V Flash 35B sinh metadata LeRobot/QA, SmartVision làm mờ mặt theo Luật 91/2025/QH15 & NĐ 356/2025. Nối API thật ngày 29/12." | 25 |
| **7** | An toàn & Mở rộng Parcel Sorting | "24/24 tình huống khó dừng hỏi, 400/400 E-Stop không lọt lệnh. Mở rộng sang kho bưu kiện Franka Panda: 420/420 held-out đạt (0 nguy hiểm, 0,0 N va chạm khay/vật cản), 30/30 held-out (38/38 tính cả validation) chặn LLM khai gian; Gemini thật 5/5 HTTP 200." | 30 |
| **8** | Kết quả hai chiều | "112/115 (7-DOF), 109/113 (6-DOF), 109/115 (camera RGB-D 1,42 mm) — tổng 267/267 pytest PASS cùng nền nghiên cứu 5 ngón 48-DOF v9.0." | 25 |
| **9** | Trung thực kỹ thuật | "Thử chiều ngược lộ lỗi đánh rơi modem 4/10 → giới hạn 0,35 m/s đạt 11/11; sửa 2 lỗi nhìn camera 68/82 → 109/115. Đội công bố cả kết quả âm: va chạm >38 N lúc gắp từ bàn, ACT-mini chưa vượt đường chính, chưa thử robot thật." | 30 |
| **10** | MVP Vòng 2 | "Tạo gói 3 món bằng nói + chỉ tay. Đơn món đã chạy (tay 3D: 92/120 trúng, 0 nhầm); bản thử xếp gói đạt 24/25." | 25 |
| **11** | TAM–SAM–SOM, ROI & Lộ trình | "TAM Cobot \$2,3–4,0 tỷ, Physical AI \$6,4–42 tỷ; SAM VN/ASEAN \$85–120M/năm. Hòa vốn giả định ~131 bộ/ngày nên bắt đầu ở kho gom VNPT trước, sau đó kho bưu kiện." | 25 |
| **12** | Đội ngũ & QR | "Giới thiệu 4 thành viên & mời BGK quét QR xem Showcase/Video." | 15 |

---

## B. Demo trực tiếp (2 phút: Trạm VNPT + Parcel Sorting)

Mở `http://127.0.0.1:8000` (hoặc link Cloudflare Tunnel HTTPS):
1. **0:00–0:45 (Tab Trạm VNPT `v10.1`):** Dạy modem vào khay đỏ → gõ *"Lấy từ khay đỏ bỏ sang khay xanh"* (xác nhận trước khi chạy) → gõ câu mơ hồ *"Đặt vào khay đỏ hoặc khay xanh"* (thấy dừng hỏi) → bấm E-Stop khi đang mang đồ.
2. **0:45–1:45 (Link `Parcel Sorting` → `/static/parcel.html`):** Nói/gõ *"Đưa K3 qua khay B trước, rồi chuyển sang khay A"* (thấy Physics Gate chấm PASS từng chặng) → *"Dừng khẩn!"* giữa chừng (giữ nguyên kiện, gỡ khóa không tự chạy lại) → chỉ Experience Vault.
3. **1:45–2:00:** Chỉ nhãn nguồn `LIVE_VNPT / GEMINI / LOCAL_HEURISTIC` góc phải màn hình để chứng minh minh bạch 100%.

---

## C. 8 Câu hỏi phản biện gắt nhất & Đáp án bảo vệ chặt chẽ

| Câu hỏi BGK | Trả lời ngắn, sắc, trung thực |
| :--- | :--- |
| **1. Đã chạy robot thật hay API VNPT thật chưa?** | Chưa. Toàn bộ số đo `v10.1` và `Parcel` chạy trong MuJoCo; API VNPT đã có adapter + mock test + nhãn `LIVE/LOCAL/MOCK`. Riêng Parcel Sorting đã gọi thật Gemini (`gemini-3.5-flash-lite`, 5/5 HTTP 200 cho 2 câu lệnh). Nối khóa VNPT thật là việc đầu tiên ngày 29/12. |
| **2. Vì sao cần AI nếu `ACT-mini` chưa vượt planner?** | AI không chỉ là mạng nơ-ron điều khiển khớp: AI giải quyết **hiểu câu lệnh tiếng Việt đa biến thể (phủ định, mơ hồ, tham chiếu "nó/đây"), phát hiện mâu thuẫn chủ động, nhận diện 3D RGB-D / tay chỉ MediaPipe**, và tạo dữ liệu `LeRobot v2.1`. Việc `ACT-mini` chưa thắng planner trên 1 mục tiêu cố định được báo cáo trung thực thay vì che giấu. |
| **3. Số `420/420` của Parcel Sorting có phải đo LLM Gemini?** | Không. `420/420` dùng bộ luật offline/kịch bản và tọa độ từ MuJoCo để kiểm chứng **lớp vật lý & an toàn ngoài LLM** (E-Stop, chặn khai gian 38/38, giới hạn lực ly thủy tinh 14,4 N < 18 N). Gemini mới thử 2 câu lệnh (5/5 HTTP 200). |
| **4. Số liệu thị trường lấy ở đâu? Có số nội bộ VNPT không?** | Không có số nội bộ VNPT. Các số vĩ mô lấy từ nguồn công khai (*VNPT/SGGP 8,5M FTTH; Bộ Công Thương/VECOM 4,2 tỷ bưu gửi; NĐ 293/2025 +7,2%; IFR 162/10k; Grand View/MarketsandMarkets*). Khảo sát nhân viên quầy và hòa vốn 131 bộ/ngày được ghi rõ là **chưa phỏng vấn / giả định minh họa** cần đo pilot Vòng 2. |
| **5. Có sợ bị gọi là dự án cũ / dàn trải 3 trạm không?** | Không: `v10.1` (quầy thiết bị VNPT) là **trục nộp chính duy nhất**; `Parcel Sorting` là mô-đun mở rộng chứng minh cùng kiến trúc cổng an toàn mở rộng sang kho bưu kiện (`4,2 tỷ bưu gửi/năm`); `v9.0` là nền nghiên cứu 5 ngón tách riêng trong lịch sử Git. |
| **6. Dữ liệu hình ảnh & giọng nói nhân viên có vi phạm luật VN?** | Hệ thống thiết kế theo **Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15** và **NĐ 356/2025/NĐ-CP** (hiệu lực 01/01/2026): làm mờ mặt ngay đầu vào, chạy trên VNPT Cloud nội địa, không lưu âm thanh gốc. Micro trình duyệt hiện chỉ dùng thử nội bộ. |
| **7. Có rủi ro bản quyền mã nguồn mở không?** | Đội đã kiểm kê công khai: MuJoCo/MediaPipe/OpenCV/Shadow Hand (Apache-2.0), PyTorch (BSD), FastAPI/Pydantic (MIT), `qpsolvers`/`pynput` (LGPLv3), riêng **`quadprog` (GPLv2+)** được đánh dấu rõ phải thay bằng solver Apache/BSD trước khi thương mại hóa. |
| **8. Mô phỏng khác thực tế (Sim-to-Real) thì làm sao?** | Giữ chặt giới hạn tốc độ (`0,35 m/s`) và lực kẹp; không suy số mô phỏng thành số thực; bước tiếp theo sau cuộc thi là chạy pilot trên cobot nhỏ (6/7-DOF) có kẹp mềm/cảm biến lực và 5–10 mẫu tinh chỉnh thực địa. |
