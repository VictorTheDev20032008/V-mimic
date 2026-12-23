# 🏆 VNPT AI Hackathon 2026 — V-Mimic Studio (Track 1: The Dreamer · Physical AI)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/VictorTheDev20032008/V-mimic/blob/main/deploy_colab_live_studio.ipynb)

> **🚀 Chạy V-Mimic Studio 3D (48-DOF + 5 Map + Browser Webcam + Skill Factory) MIỄN PHÍ 0 USD:** Xem 3 cách triển khai không cần thẻ tín dụng tại **[DEPLOY_FREE_CLOUD.md](./DEPLOY_FREE_CLOUD.md)** (1-Click `.bat` Cloudflare Tunnel 30 FPS · Google Colab 12,7 GB RAM · Render.com Free 24/7).

> **Tài liệu làm việc trung tâm (Single Source of Truth)** của đội thi cho **VNPT AI Hackathon 2026: "Sovereign Intelligence, NOW!"** — **Track 1: The Dreamer (Đề bài 05: Physical AI)**.
>
> **Định hướng cốt lõi của đội:** Xây dựng nền tảng **chuyển đổi video chuyển động của con người thành dữ liệu huấn luyện Robot AI (Physical AI Data Factory)** phục vụ tự động hóa các quy trình sản xuất & vận hành phức tạp, đòi hỏi sự khéo léo lặp đi lặp lại mà robot truyền thống chưa bắt chước được — **100% thực thi bằng phần mềm & mô phỏng (Zero-Hardware)**, tích hợp sâu hệ sinh thái **VNPT AI**.
>
> **📌 Bắt đầu tại đây cho Trưởng nhóm / Non-Tech Lead:** Đọc ngay [HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md](./HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md) (bản Word trắng đen: `team_docs/05_Cam_Nang_Ban_Giao_Du_An_A_Den_Z_Cho_Lead.docx`) để hiểu từ A đến Z toàn bộ dự án, công nghệ phía sau, kết quả đo thật và công dụng của từng tệp tin! · Nhật ký cập nhật: [CHANGELOG.md](./CHANGELOG.md) · Checklist nộp Vòng 1: [CHECKLIST_NOP_BAI_VONG_1.md](./proposal_round1/CHECKLIST_NOP_BAI_VONG_1.md).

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
| **R1** | [proposal_round1/proposal_v_mimic_full.md](./proposal_round1/proposal_v_mimic_full.md) & [Slide_V-Mimic_Studio_VNPT_AI_2026.pptx](./proposal_round1/Slide_V-Mimic_Studio_VNPT_AI_2026.pptx) | **Gói bài nộp Vòng 1 v7.0 (hạn 26/12/2026):** Proposal súc tích (~3.600 từ, thuần trắng đen, 0 nhãn điểm thi) + **12 Slide Keynote thẩm mỹ cao** + **Video PoC Full HD 1080p Storytelling** + Website Showcase **15 video** + Thư mời GVHD 1 trang A4. | Chỉnh thông tin thành viên (`finalize_submission.py`) & nộp cổng BTC trước 26/12! |
| **CODE** | `src/` (`01`..`13`, `studio_server.py`, `studio_ui/`, `colab_train_act.ipynb`) & `assets/shadow_hand/` | **Mã nguồn Production v7.0 chạy thật trên Windows (`17/17 pytest PASS`):** Always-On Live 3D **Bimanual Shadow Hand E3M5 48-DOF** (`left_hand.xml` + `right_hand.xml`, 2 chế độ `Khóa cẳng tay` / `2 Tay vươn gắp`, 5 Map 3D tương tác, 1.0× Real-Time 2D+3D Phalanx Fusion), **Zero-Code Skill Factory** nhân bản song song 30/100/300 lượt (`22/30 PASS · 98,4/100 · LeRobot v2.1` tên khớp thị trường `lh_*/rh_*` + `Simulation Library`), **Shadow Hand 24-DOF** (`18/20 PASS · OOD 91,7%`), **DexArm-22** (`20/20 PASS`), Cobots (`Panda`/`UR5e`), **Web Studio 3 Tab tinh gọn** (lazy-boot 0 robosuite, BlazeFace NĐ 13) & Notebook Colab. | Mở Studio 30 FPS: `.\.venv\Scripts\uvicorn.exe src.studio_server:app --port 8000` |

---

## ⏱️ Đồng Hồ Đếm Ngược Quan Trọng (Timeline Chính Thức)

> [!CAUTION]
> **Hôm nay là 22/12/2026** — ngày khai mạc và mở cổng nộp bài! Đội chỉ còn **4 ngày** để nộp Proposal Vòng 1 (26/12) và **4 ngày sau khi có kết quả Top 20** (29/12 → 02/01/2027) để nộp MVP Vòng 2. Vì vậy, đội **PHẢI xây sẵn lõi kỹ thuật song song ngay từ Vòng 1**, không đợi đến ngày 29/12 mới bắt đầu code!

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

## 🎯 5 Nguyên Tắc "Sống Còn" Để Đạt Giải Tối Đa (North Star)

1. **Cầu nối thông minh với Đề bài 05 (Tránh mất điểm oan ở Tiêu chí 1.1):**
   Đề bài 05 của VNPT nhấn mạnh *"ứng dụng Robot AI, Camera AI nhằm tự động hóa quy trình phục vụ / tối ưu hiệu quả vận hành / nâng cao năng suất lao động tại các điểm giao dịch, cửa hàng bán lẻ và không gian dịch vụ"*.
   👉 **Chiến lược:** Định vị sản phẩm là **Nền tảng Nhà máy Dữ liệu Physical AI có chủ quyền (Sovereign Physical AI Data Factory)** dùng **Camera AI** phổ thông để dạy **Robot AI** các thao tác khéo léo lặp lại — **thị trường mũi nhọn là sản xuất tinh xảo & đóng gói/kitting công nghiệp**, đồng thời chứng minh **kiến trúc mở rộng trực tiếp sang hậu cần bán lẻ, phân loại bưu kiện/hồ sơ và không gian dịch vụ (back-of-house fulfillment)** theo đúng hệ sinh thái VNPT.
2. **Tích hợp VNPT AI sâu và "không gượng ép" (Chiếm 15đ Vòng 1 + 20đ Vòng 2):**
   Không chỉ gắn chatbot cho có! Tích hợp **4 trụ cột VNPT AI** vào đúng mạch dữ liệu Physical AI:
   - **VNPT SmartVision (Camera AI):** Tự động làm mờ mặt/thẻ nhân viên/vùng nhạy cảm (tuân thủ **Nghị định 13/2023/NĐ-CP**) & nhận diện vùng thao tác.
   - **VNPT SmartVoice (STT tiếng Việt):** Công nhân lành nghề vừa làm mẫu vừa thuyết minh mẹo thủ công bằng tiếng Việt (*"Think-Aloud Capture"*) → gắn nhãn ý định thao tác (tacit knowledge).
   - **VNPT LLM `V Swift` (Multimodal 120B):** Phân tách video thao tác dài thành các kỹ năng nguyên tử (subtask segmentation), sinh nhãn ngôn ngữ song ngữ cho mô hình VLA, và tự động kiểm duyệt nguyên nhân lỗi khi mô phỏng thất bại.
   - **VNPT LLM `V Flash` (35B, 128K context):** Tự động sinh cấu hình môi trường MuJoCo/metadata chuẩn `LeRobot` và báo cáo chất lượng dữ liệu.
3. **Đóng kín vòng lặp "Zero-Hardware → Real Policy" (Chứng minh không phải chỉ làm hoạt hình 3D):**
   Không dừng ở mức rút trích khung xương bàn tay! Phải chạy trọn vẹn: **Video người → Pose 3D → Retargeting sang Robot trong MuJoCo → Nhân bản 1 demo thành 100+ quỹ đạo có kiểm định vật lý (Physics Gate) → Xuất dataset chuẩn `LeRobot` → Huấn luyện policy thật (`ACT` / `Diffusion Policy`) → Robot tự giải bài toán trong môi trường ngẫu nhiên hóa (Domain Randomization) với tỷ lệ thành công (Success Rate %) định lượng**.
4. **Đánh trúng chủ đề "Sovereign Intelligence, NOW!" (AI có chủ quyền):**
   Video dây chuyền sản xuất là **bí mật công nghệ cốt lõi (IP)** và chứa **dữ liệu sinh trắc công nhân** — doanh nghiệp Việt Nam và nhà máy FDI **không thể gửi video lên cloud nước ngoài**. Nền tảng chạy on-premise / **VNPT Cloud** + ẩn danh bằng **VNPT SmartVision** giải quyết triệt để bài toán chủ quyền dữ liệu công nghiệp.
5. **Tối ưu điểm Vòng 2 từ ngày đầu tiên:**
   Thứ hạng xét giải chung cuộc phụ thuộc quyết định vào chất lượng **MVP Vòng 2** (tổng 100 điểm, trong đó Hoàn thiện MVP = 30đ, AI = 25đ, Chiến lược thị trường = 25đ, Triển khai & Mở rộng = 20đ). UX mượt mà, luồng End-to-End không gãy, và bộ số liệu benchmark định lượng là chìa khóa giành Giải Nhất (**150 triệu tiền mặt + 210 triệu voucher hạ tầng**).

---

## ⚡ Hành Động Ngay Hôm Nay (Ngày 22/12/2026)

- [ ] **Kiểm tra cổng chính thức:** Truy cập `vnptai.io/sovereign-intelligence-now` và `hackathon.vnptai.io` để tải chính xác mẫu Proposal (`.docx`/`.pptx`), danh mục API chính thức của mùa 2026 và xác nhận mọi quy định cập nhật mới nhất.
- [ ] **Chốt tên đội, trưởng nhóm & 3–5 thành viên đa kỹ năng** (AI/Robotics, Simulation/ML, Full-stack/VNPT API, Product/Business) — lưu ý **không đổi thành viên sau khi BTC xác nhận**.
- [ ] **Chốt 1 "Hero Task" duy nhất** để dồn 100% nguồn lực (gợi ý mạnh nhất trong [04_winning_solution_and_tech_architecture.md](./04_winning_solution_and_tech_architecture.md): *Lắp ghép đầu nối / đi dây linh kiện chính xác* hoặc *Phân loại & đóng gói bưu kiện/vật thể phức tạp*).
- [ ] **Phân công song song:** 1–2 người viết Proposal theo khung 100 điểm ([05_execution_roadmap_and_templates.md](./05_execution_roadmap_and_templates.md)); 2–3 người dựng nhanh PoC MediaPipe/WiLoR → MuJoCo để quay Video PoC đính kèm ngay Vòng 1.
