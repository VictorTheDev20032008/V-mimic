# V-Mimic — Dạy robot một lần, đổi việc bằng lời nói

VNPT AI Hackathon 2026, Track 1, đề bài 05 (Physical AI).

Robot chuẩn bị bộ thiết bị (modem, nguồn 12V, hộp cáp, bộ SIM) cho điểm giao dịch VNPT. Nhân viên dạy mỗi món một lần, rồi đổi cách chia khay bằng tiếng Việt. Câu nói mơ hồ hoặc trái bài đã dạy thì robot dừng và hỏi lại.

> **Phạm vi:** nguyên mẫu chạy trong mô phỏng MuJoCo. Chưa có robot thật, chưa có người dùng thật, chưa chạy bằng khóa API thật của VNPT. Lệnh ở trạm nhận bằng micro (qua dịch vụ nhận giọng nói của trình duyệt), webcam chỉ tay hoặc gõ chữ; phần nói và chỉ tay chưa thử với người thật.

| Đo trên bố cục mới (4 món, 3 chiều, 10 bố cục mỗi món) | Đặt đúng khay | Khoảng tin cậy 95% |
| :--- | :--- | :--- |
| Tay 7 bậc, biết trước vị trí | 112/115 | 92,6–99,1% |
| Tay 6 bậc, biết trước vị trí | 109/113 | 91,3–98,6% |
| Tay 7 bậc, nhìn bằng camera mô phỏng | 109/115 | 89,1–97,6% |

- **Hồ sơ Vòng 1:** [đề xuất tiếng Việt](./proposal_round1/proposal_v_mimic_full.md), [tiếng Anh](./proposal_round1/proposal_v_mimic_full_en.md), [checklist nộp bài](./proposal_round1/CHECKLIST_NOP_BAI_VONG_1.md)
- **Kiểm toán chéo & chấm điểm VNPT AI (25/12/2026):** [06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md](./team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md)
- **Số liệu và kết quả chưa đạt:** [BENCHMARK_RESULTS.md](./docs/v10.1_upgrade/BENCHMARK_RESULTS.md), [NEGATIVE_RESULTS.md](./docs/v10.1_upgrade/NEGATIVE_RESULTS.md)
- **Cho trưởng nhóm:** [HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md](./HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md)
- **Chạy thử miễn phí trên mạng:** [DEPLOY_FREE_CLOUD.md](./DEPLOY_FREE_CLOUD.md)

---

## 📦 Parcel Sorting: ra lệnh bằng tiếng Việt cho Franka Panda (25/12/2026)

Bạn nói "đưa K3 qua khay B trước, rồi chuyển sang khay A". LLM tự chọn từng bước, một lớp kiểm tra vật lý chặn bước nguy hiểm, và phép đo trong MuJoCo quyết định đã xong hay chưa. Không có mạng thì trạm chạy bằng bộ luật offline.

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 8000
# rồi mở http://127.0.0.1:8000/static/parcel.html
```

| Bạn muốn | Mở |
| :--- | :--- |
| Chạy và thuyết trình trong 2 phút | [V_MIMIC_DEMO_GUIDE.md](./V_MIMIC_DEMO_GUIDE.md) |
| Hiểu cách hệ thống hoạt động | [V_MIMIC_STUDIO_REPORT.md](./V_MIMIC_STUDIO_REPORT.md) |
| Xem số đo và các kết quả âm | [V_MIMIC_PARCEL_BENCHMARK.md](./V_MIMIC_PARCEL_BENCHMARK.md) |
| Đổi kiện, khay, camera, bộ não | [EDITABLE_CONFIG_GUIDE.md](./docs/parcel_sorting/EDITABLE_CONFIG_GUIDE.md) |
| Biết việc còn dở | [HANDOFF.md](./docs/parcel_sorting/HANDOFF.md) |

Chế độ này tách khỏi Studio v9.0 và trạm thiết bị VNPT v10.1. Số liệu của ba phần không so sánh trực tiếp với nhau được.

---

## 📂 Cấu trúc Bộ Dữ Liệu Làm Việc (Knowledge Base)

| # | Tài liệu | Mục đích sử dụng trong cuộc thi | Khi nào dùng? |
| :--- | :--- | :--- | :--- |
| **01** | [01_competition_playbook.md](./01_competition_playbook.md) | Thể lệ chi tiết, lịch trình, giải thưởng **1,5 tỷ VNĐ**, **thang điểm 100 điểm từng tiểu mục** cho Vòng 1 (*Heat It Up*) và Vòng 2 (*Hack It Up*), hệ sinh thái API VNPT AI, phân tích Quán quân 2025. | Đọc đầu tiên; bám sát khi viết Proposal Vòng 1 & kiểm duyệt MVP Vòng 2. |
| **02** | [02_benchmark_competitions.md](./02_benchmark_competitions.md) | Phân tích các cuộc thi Physical AI tương đồng toàn cầu (LeRobot, NVIDIA GR00T, ManiSkill, BEHAVIOR, RoboCasa, SimplerEnv) và tại Việt Nam (Viettel–NVIDIA, FPT VAIC, Zalo AI) + bài học giúp đội **Zero-Hardware** thắng đội có phần cứng. | Tham khảo tiêu chuẩn chấm điểm kỹ thuật, định dạng demo & chuẩn benchmark. |
| **03** | [03_market_and_sota_research.md](./03_market_and_sota_research.md) | Quy mô thị trường & số liệu **TAM–SAM–SOM** (Global & Việt Nam), bản đồ đối thủ (Physical Intelligence, Sunday Robotics, Memories.ai, NVIDIA GR00T/Cosmos, Lightwheel, UMI, Phantom, VideoMimic...) & khoảng trống thị trường Việt Nam. | Dùng trực tiếp cho tiêu chí **2.2 (TAM-SAM-SOM)** và **3.1 (Phân tích cạnh tranh)**. |
| **04** | [04_winning_solution_and_tech_architecture.md](./04_winning_solution_and_tech_architecture.md) | Chiến lược định vị ăn trọn điểm Đề bài 05, kiến trúc **5 tầng Zero-Hardware** (kèm sơ đồ Mermaid), bản đồ tích hợp sâu **4 dịch vụ VNPT AI**, tech stack tối ưu cho Laptop GPU/Cloud, 3 bài toán Hero Demo & khung quản trị rủi ro. | Dùng trực tiếp cho tiêu chí **4.x (Phương pháp AI)**, **5.x (Kiến trúc)**, **6.x (Rủi ro)** và code MVP Vòng 2. |
| **05** | [05_execution_roadmap_and_templates.md](./05_execution_roadmap_and_templates.md) | Lộ trình chạy nước rút từng ngày (**22/12/2026 – 07/01/2027**), phân công vai trò team, khung viết **Proposal Vòng 1 chuẩn 100 điểm**, kịch bản Demo Vòng 2 và **12 câu hỏi phản biện gắt nhất** từ BGK kèm cách trả lời. | Dùng hàng ngày để điều phối team, viết docx/slide, làm video và luyện pitch. |
| **06** | [06_open_source_references_and_training_guide.md](./06_open_source_references_and_training_guide.md) | Cẩm nang mã nguồn mở chuẩn **SV năm 1**, hướng dẫn cài Windows RTX 4050 sạch lỗi, bản đồ **cần train gì / không cần train gì** và quy trình 1-click train `ACT` trên Google Colab. | Dùng ngay khi cài máy, chạy PoC và chuẩn bị bước train Colab Vòng 2. |
| **R1** | [proposal_round1/](./proposal_round1/) | Hồ sơ Vòng 1 bản v10.1 (hạn 26/12/2026): đề xuất song ngữ, 12 slide, video mô phỏng, checklist, bộ câu hỏi khảo sát. | Điền các ô `[ĐIỀN ...]` rồi nộp. |
| **CODE** | `src/vmimic_v10/`, `src/studio_server.py`, `src/studio_ui/`, `tests/` | Sản phẩm dự thi v10.1. Các tệp `src/01`..`15` là nghiên cứu nền v9.0 về bàn tay robot 5 ngón, không phải phần chính của hồ sơ. | Chạy thử, đo lại, phát triển Vòng 2. |

---

> *Lưu ý:* Các tệp **`01`–`06_*.md`** bên dưới là tài liệu nghiên cứu nền giai đoạn khởi động (**22/12/2026**). Hồ sơ dự thi, cơ sở pháp lý (`Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP`) và số liệu hiện hành ngày **25/12/2026** nằm tại `proposal_round1/`, `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md`, `V_MIMIC_*.md` và `team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md`.

## 🚀 Chạy trên máy

Cài đặt đầy đủ cho **cả `v10.1` lẫn `Parcel Sorting`** dùng **`src\requirements-v10-cpu.txt`** (có sẵn PyTorch CPU; cài riêng `src\requirements.txt` sẽ thiếu `torch` và làm tắt `/api/v10/*`). Khuyến nghị chạy local thống nhất trên cổng **`8000`** cho cả hai trạm (riêng `Dockerfile` mặc định cổng **`7860`**):

```powershell
# Mở Studio (dùng chung cổng 8000): tab "Trạm VNPT (Lõi v10.1)" tại http://127.0.0.1:8000
# và Điều phối Đa kiện · Khiên Vật Lý (Parcel Sorting) tại http://127.0.0.1:8000/static/parcel.html
.\.venv\Scripts\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 8000

# Chạy bộ kiểm thử (hồ sơ hợp nhất: 268/268 = 122 v10.1/v9.0 + 146 Parcel Sorting)
# Lưu ý: bài cũ test_v60 từng trượt trên Python 3.12 Windows (docs/parcel_sorting/BLOCKERS.md)
.\.venv\Scripts\python.exe -m pytest tests -q --basetemp=.venv\pytest-tmp

# Đo lại bảng kết quả hai chiều ở trên
.\.venv\Scripts\python.exe -m src.vmimic_v10.benchmark_two_way --n 10 --workers 4

# Đo phần nói và chỉ tay bằng bàn tay dựng 3D (khoảng 1 phút)
.\.venv\Scripts\python.exe -m src.vmimic_v10.benchmark_talk_point

# Vẽ lại hình và quay lại video mô phỏng
.\.venv\Scripts\python.exe -m src.generate_station_figures
.\.venv\Scripts\python.exe -m src.generate_station_figures --video

# Quay lại video đủ tính năng (nên chạy trong bản sao của dự án, vì có ghi thêm kỹ năng vào kho)
.\.venv\Scripts\python.exe -m src.record_feature_demo --out V-Mimic_Full_Demo.mp4
```

**Thử trong Studio:** dạy modem vào khay đỏ, gõ "Từ nay luôn đặt vào khay xanh", trả lời câu hỏi của robot, rồi bấm chạy.

**Thử nói và chỉ tay** (Chrome hoặc Edge, mở bằng địa chỉ `127.0.0.1` để trình duyệt cho dùng micro và webcam):

1. Dạy một món ở ô 2, ví dụ modem.
2. Ở ô "Ra lệnh bằng lời và chỉ tay", bấm **Bật micro** và **Bật chỉ tay**.
3. Webcam trước mặt: đưa ngón trỏ vào khung hình, nhìn chấm tròn chạy trên hình robot. Webcam nhìn xuống: in tấm lót A3, rồi bấm 4 góc số 1, 2, 3, 4 trên hình webcam.
4. Giữ yên ngón tay ở modem, nói "bỏ cái này", rồi giữ yên ở khay và nói "vào đây". Không có webcam thì nói "chuyển modem sang khay xanh".
5. Robot nhắc lại lệnh. Nói "đúng rồi" hoặc bấm **Đồng ý, chạy**. Sau đó thử "chuyển nó sang khay đỏ", "làm ngược lại" và "dừng".

---

## ⏱️ Đồng Hồ Đếm Ngược Quan Trọng (Timeline Chính Thức)

> [!CAUTION]
> **Cập nhật 25/12/2026 — chỉ còn 1 ngày trước hạn nộp Vòng 1 (26/12/2026)!** Vòng 2 (*Hack It Up*) diễn ra trong 4 ngày sau công bố Top 20 (**29/12/2026 → 02/01/2027**). Xem ngay danh sách việc cần làm & điểm tự chấm tại [06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md](./team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md) và [CHECKLIST_NOP_BAI_VONG_1.md](./proposal_round1/CHECKLIST_NOP_BAI_VONG_1.md).

| Mốc thời gian | Sự kiện | Sản phẩm cần chốt |
| :--- | :--- | :--- |
| **22/12/2026** | Khai mạc & mở cổng nộp bài Vòng 1 | Chốt đăng ký đội (không đổi thành viên sau xác nhận), kiểm tra danh mục API chính thức trên `vnptai.io/sovereign-intelligence-now`. |
| **26/12/2026** | **Đóng cổng đăng ký & nộp bài Vòng 1 (Heat It Up)** | Nộp Proposal (`.docx` + `Slide`) chuẩn 100 điểm + **Video PoC 2–3 phút** (khuyến khích mạnh để bứt phá vào Top 20). |
| **27/12/2026** | Chấm bài Vòng 1 | Chạy trước pipeline PoC (MediaPipe/WiLoR + MuJoCo + LeRobot) để tiết kiệm thời gian cho Vòng 2. |
| **29/12/2026** | **Công bố Top 20** vào Vòng 2 (*Hack It Up*) | Nhận API Key VNPT AI chính thức, bước vào sprint hoàn thiện MVP 96 giờ. |
| **02/01/2027** | **Đóng cổng nộp bài Vòng 2 (Hack It Up)** | Nộp MVP hoàn chỉnh vận hành E2E + Video Demo + Tài liệu kỹ thuật (lưu ý: **nộp sớm trước hạn để có lợi thế tie-breaker** và dự phòng lỗi!). |
| **04/01/2027** | **Công bố Top 05** vào Chung kết | Tinh chỉnh Pitch Deck, diễn tập Demo + Q&A phản biện. |
| **07/01/2027** | **Vòng Chung kết & Lễ trao giải** | Thuyết trình, Live Demo & bảo vệ sản phẩm trước Hội đồng Giám khảo. |

---

## 🎯 Nguyên tắc làm hồ sơ

1. **Bám đề 05:** điểm giao dịch và cửa hàng đứng trước; nhà máy chỉ là hướng mở rộng.
2. **VNPT AI làm việc thật:** SmartVoice nghe, VNPT LLM hiểu quy tắc, SmartVision bảo vệ khuôn mặt. Tên model LLM phải lấy đúng từ danh mục BTC công bố.
3. **Mô hình ngôn ngữ không điều khiển động cơ:** nó chỉ đề xuất quy tắc, cổng an toàn quyết định lệnh nào được chạy.
4. **Chỉ nêu số đã đo:** kèm số lượt, khoảng tin cậy và ghi rõ đo trong mô phỏng. Phần chưa làm thì nói là chưa làm.
5. **Dữ liệu cá nhân:** theo Luật số 91/2025/QH15 và Nghị định 356/2025/NĐ-CP.

---

## ⚡ Việc còn lại trước hạn 26/12/2026

Xem [checklist nộp bài](./proposal_round1/CHECKLIST_NOP_BAI_VONG_1.md). Các mục có nhãn **[ĐỘI]** chỉ đội làm được: tên đội, thành viên và MSSV, link trang giới thiệu, khảo sát thật, giấy phép mã nguồn.
