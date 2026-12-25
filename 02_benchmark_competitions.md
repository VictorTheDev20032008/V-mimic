# 🌍 02. Phân Tích Các Cuộc Thi Physical AI & Robotics Tương Đồng

> [!NOTE]
> **Tài liệu nghiên cứu nền giai đoạn khởi động (22/12/2026).** Số liệu, phạm vi sản phẩm và pháp lý hiện hành (`Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP`, thay thế `NĐ 13/2023`) xem tại `proposal_round1/`, `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md` và `team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md`.

> Tổng hợp các cuộc thi và benchmark hàng đầu về **Physical AI, Imitation Learning, Simulation-to-Real & Data-centric Robotics** trên thế giới và tại Việt Nam (2025–2026) để đúc kết tiêu chuẩn kỹ thuật, cách chấm điểm và chiến lược giúp một đội **không có phần cứng (Zero-Hardware)** thuyết phục hoàn toàn giám khảo.

---

## 1. Các Cuộc Thi & Benchmark Quốc Tế Tiêu Biểu

### 1.1. Hugging Face LeRobot Worldwide Hackathon & NVIDIA Isaac GR00T Challenges (2025–2026)

Đây là chuỗi hackathon có tinh thần gần nhất với dự án của đội: ứng dụng **Imitation Learning / Vision-Language-Action (VLA)** vào thao tác vật lý với nguồn lực tinh gọn.

* **Các đội thắng giải tiêu biểu:**
  * *Firebreathing Rubber Duckies (Giải Nhất):* Kết hợp cánh tay giá rẻ **SO-ARM100 / SO-101** + **NVIDIA Isaac GR00T** cho tác vụ phối hợp pick-and-place.
  * *UIUC SIGRobotics (Vô địch Mỹ):* Điều khiển hai tay (bimanual) kết hợp huấn luyện cloud + suy luận tối ưu.
  * *Các đội Simulation-First / Hybrid (LeIsaac, MuJoCo-LeRobot):* Dùng môi trường mô phỏng để **sinh dữ liệu tổng hợp, kiểm thử edge-case và tinh chỉnh policy (ACT / SmolVLA / GR00T)** trước khi triển khai, chứng minh không cần phần cứng đắt đỏ vẫn tạo được đột phá.
* **4 trụ cột chấm điểm cốt lõi:**
  1. **Hiệu năng định lượng (Quantitative Execution):** Tỷ lệ thành công (**Task Success Rate %**), độ bền vững trước nhiễu ngoài phân phối (**OOD Generalization**: đổi ánh sáng, đổi vị trí vật thể, nhiễu nền), và độ trễ suy luận (**Inference Latency**).
  2. **Chuẩn hóa hệ sinh thái (Ecosystem Synergy):** Dữ liệu phải xuất đúng định dạng chuẩn công nghiệp (**`LeRobotDataset`** / Parquet + MP4 + `meta/info.json`), mô hình huấn luyện tái lập được.
  3. **Tính đột phá giải quyết nút cổ chai (Non-obvious Innovation):** BGK cực kỳ đánh giá cao các giải pháp giải quyết **thiếu hụt dữ liệu (data scarcity)** và kết hợp VLM suy luận cấp cao với bộ điều khiển vận động cấp thấp.
  4. **Độ hoàn thiện End-to-End & Khả năng tái lập (Reproducibility):** Không chấp nhận PoC rời rạc; đòi hỏi quy trình khép kín từ thu thập/xử lý dữ liệu → huấn luyện → đánh giá rollout → phân tích chế độ lỗi (**Failure Modes**).

### 1.2. Các Benchmark Chuẩn Công Nghiệp Về Mô Phỏng Physical AI

Đội nên **mượn chính phương pháp đánh giá (Evaluation Protocol)** từ 4 benchmark danh tiếng này để đưa vào **Tiêu chí 4.3 (Phương pháp đánh giá chất lượng & hiệu quả — 5đ)** và báo cáo kết quả Vòng 2:

| Benchmark | Trọng tâm bài toán | Phương pháp đánh giá "đắt giá" đội có thể áp dụng |
| :--- | :--- | :--- |
| **ManiSkill 3 / ManiSkill-ViTac** | Thao tác giàu tiếp xúc (*contact-rich manipulation*), lắp ráp tinh xảo, tích hợp thị giác – xúc giác. | Đo **lực tiếp xúc / độ ổn định quỹ đạo** và tỷ lệ hoàn thành tác vụ chính xác trong môi trường vật lý tốc độ cao. |
| **BEHAVIOR-1K (Stanford / CoRL)** | Tác vụ đa bước dài hạn (*long-horizon*). | **Đánh giá tiến độ từng giai đoạn (Stage-wise Partial Credit / Q-score):** Thay vì chỉ chấm 0/1 (thành công/thất bại), chấm từng mốc: *Reach → Grasp → Align → Insert → Release* (rất thuyết phục khi báo cáo lỗi!). |
| **RoboCasa365** | Tổng quát hóa đa tác vụ (~65 kỹ năng nguyên tử + ~300 tác vụ ghép). | Kiểm thử trên **bố cục đã thấy (Seen)** vs **chưa thấy (Unseen Layouts)** để chứng minh mô hình thực sự học kỹ năng chứ không học vẹt tọa độ. |
| **SimplerEnv** | Đánh giá độ tin cậy của mô phỏng so với đời thực (Real-to-Sim proxy). | **Variant Aggregation Evaluation:** Đánh giá policy trên nhiều biến thể ngẫu nhiên hóa (ánh sáng, màu bàn, nhiễu nền, ma sát, vị trí vật thể) — chuẩn vàng cho các dự án Zero-Hardware! |

---

## 2. Các Cuộc Thi Tương Đồng Tại Việt Nam (2025–2026)

| Cuộc thi | Đơn vị tổ chức | Trọng tâm liên quan | Bài học rút ra cho thị trường & BGK Việt Nam |
| :--- | :--- | :--- | :--- |
| **Vietnam AI Open Hackathon 2026** | Viettel + NVIDIA + Sovico (6/2026) | GenAI, Agentic AI & **Physical AI** trên hạ tầng GPU H200. | Các tập đoàn viễn thông – công nghệ lớn Việt Nam (Viettel, VNPT) đang đua nhau xây dựng **hạ tầng Sovereign AI & Physical AI** → dự án gắn với **VNPT Cloud + Sovereign Data** cực kỳ hợp khẩu vị lãnh đạo chấm thi. |
| **Vietnam AI Innovation Challenge (VAIC) 2026** | NIC + Meta + FPT + AI for Vietnam (7/2026) | 48h hackathon giải bài toán công nghiệp thực tế (*Digital Twins*, *Smart Automation*). | BGK Việt Nam đánh giá rất cao các bài toán **Digital Twin & Tự động hóa nhà máy** có khả năng triển khai cho doanh nghiệp sản xuất nội địa & FDI. |
| **FPT Schools AI & Robotics Challenge (FANROC)** | FPT Education | Kết hợp AI + Robotics thực chiến. | Phần lớn dự án học sinh/sinh viên VN mới dừng ở robot chạy theo luật cứng (line-following, rule-based) → một hệ thống **Imitation Learning học trực tiếp từ video con người** tạo ra khoảng cách công nghệ vượt trội. |
| **Zalo AI Challenge** | Zalo AI | Computer Vision, NLP, Speech tiếng Việt với độ chính xác thực chiến. | Nhấn mạnh dữ liệu & ngữ cảnh **đặc thù Việt Nam** (tiếng Việt, môi trường vận hành tại VN) thay vì bê nguyên demo nước ngoài. |

---

## 3. Ma Trận So Sánh Tiêu Chí: Quốc Tế vs. VNPT AI Hackathon

| Trục đánh giá | Hackathon Robotics Quốc tế (LeRobot / NVIDIA) | VNPT AI Hackathon 2026 (Track 1 — The Dreamer) | Điểm giao thoa giúp đội tối đa hóa điểm số |
| :--- | :---: | :---: | :--- |
| **Hiệu năng kỹ thuật & Số liệu định lượng** | Rất cao (40–50%) | Cao (25% R1 · 25% R2) | Phải có **Success Rate %**, **Physical Validity %**, **Seen vs Unseen eval** — không nói suông! |
| **Tích hợp hệ sinh thái BTC** | Cao (LeRobot / Isaac) | **Cực cao (bắt buộc qua API VNPT AI)** | Kết hợp **chuẩn mở LeRobot + MuJoCo** với **4 dịch vụ VNPT AI** (`V Swift`, `V Flash`, `SmartVision`, `SmartVoice`). |
| **Thương mại hóa & Mô hình kinh doanh** | Trung bình (15–20%) | **Rất cao (30% R1 · 45% R2 gồm GTM + Scalability)** | Chuẩn bị **TAM–SAM–SOM**, Unit Economics, lộ trình Pilot KCN Việt Nam & mở rộng dịch vụ VNPT. |
| **Quản trị rủi ro, Bảo mật & Chủ quyền AI** | Trung bình | **Bắt buộc (Chủ đề Sovereign AI + NĐ 13/2023)** | Đưa **Privacy Auto-Blur**, **Physics Safety Gate** & **On-premise/VNPT Cloud** thành tính năng nổi bật ngay trên UI. |
| **Trải nghiệm sản phẩm (UI/UX & E2E Flow)** | Trung bình | **Rất cao (30% R2 cho MVP & UX)** | Không demo bằng màn hình terminal đen! Đóng gói thành **Web Studio trực quan**, kéo-thả video chạy xuyên suốt E2E. |

---

## 4. Playbook Giúp Đội "Zero-Hardware" Thắng Đội Có Phần Cứng

Kinh nghiệm từ các cuộc thi Physical AI cho thấy **nhiều đội có phần cứng thật lại thua** vì robot kẹt cơ khí, lệch camera trên sân khấu, hoặc chỉ làm được 1 động tác lập trình cứng nhàm chán. Ngược lại, đội **Zero-Hardware** sẽ thắng áp đảo nếu đáp ứng đủ **5 tiêu chuẩn vàng**:

1. **Chứng minh "Closed-Loop Learning", tuyệt đối không làm "Open-Loop Animation":**
   * *Sai lầm chết người:* Chỉ lấy pose tay người → ép cánh tay robot ảo di chuyển y hệt (playback). BGK kỹ thuật sẽ hỏi ngay: *"Dịch vật thể đi 5cm thì robot có làm được không?"*
   * *Cách thắng:* Dùng dữ liệu retargeting để **nhân bản theo tọa độ vật thể (Object-Centric MimicGen)** → **huấn luyện một mạng neural policy thật (`ACT` / `Diffusion Policy`)** → dịch vật thể sang **vị trí hoàn toàn mới (Unseen)** và chứng minh policy tự điều khiển robot hoàn thành tác vụ!
2. **Tạo "Cross-Embodiment Wow Moment" (Điểm mạnh độc quyền của phần mềm!):**
   * Đội có phần cứng chỉ demo được trên 1 cánh tay robot duy nhất.
   * Đội mình từ **CÙNG 1 VIDEO CON NGƯỜI**, chỉ cần đổi dropdown trong Web Studio là xuất ngay dữ liệu huấn luyện cho **2–3 loại robot khác nhau** (ví dụ: cánh tay giáo dục/SME **SO-101** giá ~\$200 ↔ cánh tay công nghiệp **Franka Emika Panda / UR5e** ↔ **bàn tay đa ngón**). Điều này chứng minh giá trị của một *nền tảng dữ liệu phần mềm* vượt xa một con robot đơn lẻ!
3. **Đo lường độ sẵn sàng Sim-to-Real một cách khoa học (Variant Aggregation kiểu SimplerEnv):**
   * Chạy đánh giá tự động trên 4 tầng nhiễu: (T0) Chuẩn; (T1) Dịch chuyển vị trí/góc vật thể; (T2) Thay đổi ma sát/khối lượng vật thể; (T3) Thay đổi ánh sáng & góc camera. Trình bày bảng so sánh tỷ lệ thành công trước và sau **Domain Randomization**!
4. **Chuẩn hóa dữ liệu đầu ra để cắm thẳng vào phần cứng thật bất cứ lúc nào:**
   * Xuất trực tiếp chuẩn **`LeRobotDataset` (Hugging Face)** kèm file mô tả `URDF/MJCF` và script kiểm chứng — để trả lời đanh thép câu hỏi *"Khi có robot thật thì triển khai thế nào?"*: *"Chỉ cần nạp bộ trọng số/dataset xuất từ nền tảng vào robot thật tương thích LeRobot/ROS2 và fine-tune nhẹ (few-shot) trên môi trường thực."*
5. **Trình diễn phân tích chế độ lỗi (Failure Mode Analysis):**
   * Cho BGK xem cả trường hợp quỹ đạo bị **Physics Verification Gate** tự động loại bỏ (do va chạm, tuột vật, vượt giới hạn mô-men xoắn) và cách `V Swift` giải thích lỗi. Điều này chứng minh hệ thống có **tư duy kỹ thuật trưởng thành (engineering rigor)** và ăn trọn 5/5 điểm tiêu chí **Kiểm soát giới hạn & rủi ro AI**.
