# 🚀 05. Kế Hoạch Thực Chiến Theo Ngày, Phân Công Team & Khung Proposal / Pitch 100 Điểm

> [!NOTE]
> **Tài liệu nghiên cứu nền giai đoạn khởi động (22/12/2026).** Trạng thái tiến độ mới nhất (25/12/2026), pháp lý (`Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP`), kịch bản Pitch mới & điểm tự chấm xem tại `team_docs/03_Phan_Cong_Cong_Viec_Va_Lich_Trinh_Team.docx`, `team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md` và `proposal_round1/slide_outline_and_script.md`.

> Bản kế hoạch tác chiến từng ngày từ **22/12/2026 đến 07/01/2027**, phân công rõ ràng cho nhóm 3–5 người, khung soạn **Proposal Vòng 1 chuẩn 100/100 điểm** và ngân hàng **12 câu hỏi phản biện gắt nhất** từ Hội đồng Giám khảo.

---

## 1. Phân Công Vai Trò Đội Thi (Khuyến Nghị 4–5 Thành Viên)

> [!IMPORTANT]
> Theo thể lệ VNPT AI Hackathon, **không được thay đổi thành viên sau khi BTC xác nhận đăng ký**. Hãy phân công rõ ai cầm đầu mảng nào ngay ngày 22/12!

| Vai trò | Số lượng | Trách nhiệm chính ở Vòng 1 (22–26/12) | Trách nhiệm chính ở Vòng 2 & Chung kết (27/12–07/01) |
| :--- | :---: | :--- | :--- |
| **1. Team Lead · Product & Business** | 1 | Chốt bài toán, viết các mục 1, 2, 3, 6 trong Proposal (TAM–SAM–SOM, đối thủ, GTM, NĐ 13), thiết kế Slide Pitch & làm đạo diễn Video Demo. | Xây bảng ROI/Unit Economics, viết phần GTM & Tài liệu kỹ thuật tổng hợp, làm diễn giả chính khi Pitching & điều phối Q&A. |
| **2. AI Vision & VNPT API Engineer** | 1 | Thiết kế luồng tích hợp **4 dịch vụ VNPT AI** (`SmartVision`, `SmartVoice`, `V Swift`, `V Flash`), dựng module MediaPipe/WiLoR trích xuất 3D Hand Pose từ video quay điện thoại. | Kết nối API Key VNPT AI chính thức qua Gateway BTC, xây **Privacy Auto-Blur**, **Think-Aloud STT + V Swift Subtask Segmenter** & **Failure Reasoner** ổn định có schema validation. |
| **3. Simulation & Robotics Engineer** | 1–2 | Dựng cảnh **Hero Task trong MuJoCo** (bàn thao tác + vật thể + 2 robot: **SO-101** & **Franka Panda**), chạy thử **Mink QP-IK retargeting** để quay cảnh PoC đính kèm Proposal Vòng 1! | Hoàn thiện **MimicGen-style Synthetic Multiplier**, **Physics Verification Gate**, xuất chuẩn **`LeRobotDataset`**, huấn luyện & đánh giá **`ACT` Policy** (50–100 rollouts Seen/Unseen + bảng metrics). |
| **4. Full-stack & UI/UX Engineer** | 1 | Thiết kế Wireframe / Mockup giao diện **V-Mimic Web Studio** đẹp mắt đưa vào Proposal & Slide Vòng 1 (ăn trọn điểm phần Thiết kế chức năng 5.1 & Phạm vi MVP 5.3). | Code **Web Studio E2E** (FastAPI + React/Next.js hoặc Streamlit tùy chỉnh cao cấp), hiển thị đồng bộ Video gốc / Auto-Blur / Pose 3D / MuJoCo Sim / HITL Duyệt nhãn / Dashboard Metrics & Export; đóng gói **Docker**. |

*(Nếu đội có 3 người: gộp Vai trò 2 & 4 hoặc san sẻ việc viết Proposal trong 2 ngày đầu.)*

---

## 2. Lộ Trình Chạy Nước Rút Từng Ngày (22/12/2026 – 07/01/2027)

### 🔥 GIAI ĐOẠN 1: VÒNG 1 — HEAT IT UP (22/12 – 26/12/2026 · Mục tiêu: Chắc suất Top 20 với điểm Proposal 90+/100)

* **Ngày 1 — 22/12 (Hôm nay — Khởi động & Chốt nền tảng):**
  * [ ] Đăng ký tài khoản trên `vnptai.io/sovereign-intelligence-now` / `hackathon.vnptai.io`, tải toàn bộ thể lệ chi tiết, template nộp bài và danh mục API chính thức mùa 2026.
  * [ ] Họp team 60 phút: chốt tên sản phẩm, chốt **Hero Task** (*Precision Insertion + Multi-step Kitting*), phân vai 4 mảng rõ ràng.
  * [ ] Tự quay **3 video mẫu bằng điện thoại** (15–20 giây/video, góc cố định rõ bàn tay + vật thể + vừa thao tác vừa thuyết minh tiếng Việt rõ ràng).
  * [ ] Cài môi trường Python lõi (`mujoco`, `mink`, `mediapipe`/`wilor`, `lerobot`).

* **Ngày 2 — 23/12 (Dựng khung Proposal + Chạy PoC sớm):**
  * [ ] Nhóm Product: hoàn thành bản nháp toàn bộ 6 phần Proposal `.docx` bám sát 18 tiểu mục (theo Khung ở Mục 3 bên dưới).
  * [ ] Nhóm Robotics + Vision: chạy thành công luồng PoC tối thiểu: *1 video bàn tay → tọa độ 3D → cánh tay Franka/SO-101 di chuyển gắp/lắp vật thể trong MuJoCo*.
  * [ ] Nhóm UI/UX: thiết kế 3 màn hình mockup đẹp mắt cho Web Studio (chụp hình đưa vào Proposal!).

* **Ngày 3 — 24/12 (Hoàn thiện Slide + Quay Video PoC Vòng 1):**
  * [ ] Nhóm Kỹ thuật: chạy thử nhân bản 10–20 quỹ đạo trong MuJoCo + ghi lại số liệu sơ bộ (**IK error, Physics Gate pass/reject**) để đưa số liệu thật vào Proposal!
  * [ ] Cả team: thiết kế **Slide trình bày Vòng 1** (12–15 slide sắc nét, giàu sơ đồ kiến trúc, bảng TAM-SAM-SOM, bảng so sánh đối thủ).
  * [ ] Quay & dựng **Video thuyết minh PoC (2–3 phút)** *(tuy không bắt buộc nhưng là vũ khí giúp vượt xa 90% đội chỉ nộp chữ!)*.

* **Ngày 4 — 25/12 (Review chéo theo thang 100 điểm & Chỉnh sửa):**
  * [ ] Tự chấm chéo Proposal `.docx` + `Slide` theo bảng kiểm 18 tiểu mục Vòng 1 (Mục 3). Kiểm tra từng câu chữ: đã nhắc đủ từ khóa Đề bài 05 (*Physical AI, Robot AI, Camera AI, vận hành, năng suất*), chủ đề *Sovereign Intelligence*, Nghị định 13/2023 chưa?
  * [ ] Khóa bản final trước 22:00 ngày 25/12.

* **Ngày 5 — 26/12 (NỘP BÀI VÒNG 1 SỚM!):**
  * [ ] Nộp bài Vòng 1 **trước hạn ít nhất 4–6 tiếng** để tránh nghẽn cổng hệ thống.

---

### ⚡ GIAI ĐOẠN 2: ĐỆM CHIẾN LƯỢC (27/12 – 28/12/2026 — "Bí kíp ăn đứt đối thủ!")

> [!TIP]
> **Đừng nghỉ ngơi chờ kết quả Top 20!** Khoảng thời gian từ khi công bố Top 20 (29/12) đến hạn nộp Vòng 2 (02/01) chỉ có **4 ngày** (lại trùng Tết Dương lịch!). Đội nào tận dụng 27–28/12 để hoàn thành sẵn 70% lõi kỹ thuật sẽ có lợi thế áp đảo tuyệt đối!

* **Ngày 6–7 (27–28/12):**
  * [ ] Hoàn thiện **MimicGen-style Synthetic Multiplier** sinh 150 episodes đạt chuẩn Physics Gate trong MuJoCo.
  * [ ] Xuất chuẩn **`LeRobotDataset`** và chạy huấn luyện thử **`ACT` Policy** trên Google Colab / GPU máy cá nhân → xác nhận **Success Rate ≥ 70%** trên vị trí Unseen!
  * [ ] Dựng sẵn khung **Web Studio (FastAPI + Frontend)** và lớp **`VNPTClientAdapter`** (chờ ngày 29/12 có API Key BTC là cắm vào chạy ngay!).

---

### 🏆 GIAI ĐOẠN 3: VÒNG 2 — HACK IT UP (29/12/2026 – 02/01/2027 · Mục tiêu: Đứng Top 1–3 chung cuộc!)

* **Ngày 8 — 29/12 (Công bố Top 20 & Tích hợp API VNPT AI thật):**
  * [ ] Nhận API Key / hạ tầng VNPT AI từ BTC → kiểm thử kết nối 4 API (`V Swift`, `V Flash`, `SmartVision`, `SmartVoice`).
  * [ ] Nối thật toàn bộ 5 tầng từ đầu đến cuối (End-to-End).

* **Ngày 9 — 30/12 (Chốt Policy tốt nhất + Cross-Embodiment + HITL UI):**
  * [ ] Hoàn thiện tính năng **1-Click Cross-Embodiment** (chuyển đổi hiển thị retargeting giữa **SO-101** và **Franka Panda / UR5e** trên cùng 1 video).
  * [ ] Chạy đủ **50–100 lượt đánh giá (Eval Rollouts)** cho cả *Seen* & *Unseen* (kèm so sánh trước/sau Domain Randomization) → khóa bảng số liệu chính thức.
  * [ ] Hoàn thiện tính năng **Human-in-the-loop (HITL)** duyệt nhãn subtask & màn hình **Physics Gate Audit Log** (hiển thị cả mẫu Pass lẫn mẫu Reject kèm giải thích lỗi từ `V Swift`).

* **Ngày 10 — 31/12 (Đóng gói, Kiểm thử cực hạn & Quay Video Demo Vòng 2):**
  * [ ] Stress-test toàn bộ luồng End-to-End ít nhất 10 lần liên tiếp (cả 3 video mẫu 1-click lẫn upload video mới) — **0 crash, 0 lỗi parse JSON**.
  * [ ] Đóng gói **Docker / Repo mã nguồn sạch** + viết **Technical Report** cực kỳ chỉn chu (kèm hướng dẫn tái lập từng bước).
  * [ ] Quay **Video Demo MVP chuẩn điện ảnh (3–5 phút)** cho thấy rõ: quay tay người → Auto-blur → Voice transcript → V Swift segmentation → MuJoCo Retargeting → 150x Synthetic Generation → Robot tự giải bài toán ở vị trí mới → Xuất LeRobot Dataset.

* **Ngày 11 — 01/01/2027 (Tối ưu & Nộp bản Final SỚM — Lợi thế Tie-Breaker!):**
  * [ ] Rà soát MVP theo thang điểm 100 của Vòng 2 (25đ AI + 30đ MVP/UX + 20đ Scalability + 25đ GTM).
  * [ ] Chuẩn bị Slide / Hồ sơ GTM + Unit Economics nộp kèm Vòng 2.
  * [ ] **Nộp phiên bản hoàn thiện trước hạn (tối 01/01 hoặc sáng 02/01)** để tránh rủi ro kỹ thuật và nắm ưu thế *nộp sớm* nếu đồng điểm!

---

### 🎤 GIAI ĐOẠN 4: CHUNG KẾT (04/01 – 07/01/2027)

* **04/01:** Nhận kết quả **Top 05 Chung kết**.
* **05–06/01:**
  * Chốt **Pitch Deck 10 phút** (tối đa 12–14 slide, chữ ít, hình & số liệu cực sắc nét).
  * Chạy thử **Live Demo + Video Backup** (luôn có chế độ fallback dự phòng mất Wi-Fi sân khấu!).
  * Tập dượt thuyết trình đúng giờ (**9 phút 30 giây** để dư 30 giây an toàn) + diễn tập phản biện toàn bộ 12 câu hỏi ở Mục 5.
* **07/01:** **Vòng Chung kết & Lễ trao giải!**

---

## 3. Khung Viết Proposal Vòng 1 Chuẩn 100/100 Điểm (Map 1-1 Với Thang Điểm BTC)

Khi soạn file `.docx` và `Slide` nộp Vòng 1, hãy đặt **đúng tên mục tương ứng với tiêu chí chấm** để Giám khảo nhìn vào là chấm điểm tối đa ngay, không phải đi tìm ý!

1. **Trang Bìa & Tóm Tắt Điều Hành (Executive Summary — 1 trang)**
   * Tên dự án, thành viên, Đề bài 05 (Physical AI), 3 con số gây ấn tượng ngay lập tức (*\$0 phần cứng thu dữ liệu · Nhân 100x+ quỹ đạo kiểm định vật lý · 100% Chủ quyền dữ liệu Việt Nam*).
2. **Phần 1: Bài Toán, Đối Tượng & Mức Độ Phù Hợp (20 điểm — Mục 1.1, 1.2, 1.3)**
   * **1.1 Phù hợp Đề bài 05 & Chủ đề Sovereign AI:** Chỉ rõ ứng dụng **Camera AI + Robot AI** nhằm tối ưu hiệu quả vận hành & nâng cao năng suất lao động cho cả **sản xuất tinh xảo** lẫn **vận hành kho bán lẻ/dịch vụ**; giải quyết bài toán chủ quyền dữ liệu công nghiệp.
   * **1.2 Đối tượng mục tiêu (Target Personas):** Chân dung 2 nhóm khách hàng B2B (*Nhà máy sản xuất điện tử/wire harness/đóng gói & SI Robotics* + *Trung tâm vận hành hậu cần bán lẻ/dịch vụ*) và 2 người dùng cuối (*Công nhân lành nghề* + *Kỹ sư tự động hóa*).
   * **1.3 Xác thực nỗi đau bằng số liệu:** Dẫn số liệu chi phí Teleop (\$120–\$340/giờ), khan hiếm dữ liệu ($\pi_0$ mới có ~10k giờ), mật độ robot Việt Nam (23–58/10k công nhân), lý do lập trình cứng thất bại với thao tác khéo léo.
3. **Phần 2: Giá Trị Đề Xuất & Tiềm Năng Thị Trường (15 điểm — Mục 2.1, 2.2, 2.3)**
   * **2.1 Giá trị cốt lõi (Value Proposition):** Biến điện thoại/Camera AI sẵn có thành nhà máy dữ liệu Robot AI; rút ngắn chu kỳ dạy kỹ năng từ nhiều tuần xuống vài giờ.
   * **2.2 Tiềm năng ứng dụng & TAM–SAM–SOM:** Dán trực tiếp bảng **TAM (\$1,31B Data / \$25B Robotics AI) – SAM (\$85–120M ASEAN/VN) – SOM (\$1,5–3M ARR)** kèm nguồn trích dẫn từ File 03.
   * **2.3 Tác động dự kiến & KPI:** Giảm >95% chi phí tạo dữ liệu, tăng tốc độ triển khai dây chuyền linh hoạt, mô phỏng bảng ROI 12 tháng cho 1 nhà máy SME.
4. **Phần 3: Đổi Mới Sáng Tạo & Mô Hình Kinh Doanh (15 điểm — Mục 3.1, 3.2, 3.3)**
   * **3.1 Phân tích bối cảnh cạnh tranh:** Dán bảng so sánh 4 nhóm đối thủ từ File 03 (*Teleop ALOHA, UMI/Sunday/Memories.ai, NVIDIA GR00T-Mimic, V-Mimic*).
   * **3.2 Ba lợi thế khác biệt cốt lõi:** (1) Zero-Hardware + Physics-Verified Synthesis; (2) **Think-Aloud Vietnamese Capture** (VNPT SmartVoice + V Swift); (3) Sovereign Privacy-by-Design (VNPT SmartVision + VNPT Cloud) + Cross-Embodiment.
   * **3.3 Mô hình tạo giá trị (Business Model):** B2B SaaS theo gói Subscription + Pay-per-1000-verified-trajectories + gói On-Premise Sovereign cho FDI/Tập đoàn + hợp tác chia doanh thu với đối tác SI Robotics & hệ sinh thái VNPT.
5. **Phần 4: Phương Pháp & Công Nghệ AI (25 điểm — TRỌNG SỐ LỚN NHẤT! Mục 4.1, 4.2, 4.3)**
   * **4.1 Cơ sở ứng dụng AI:** Tại sao bắt buộc dùng Vision-to-Action / Imitation Learning + VLM thay vì lập trình cứng hay học tăng cường thuần (RL từ đầu tốn hàng triệu bước & khó viết hàm thưởng).
   * **4.2 Kiến trúc AI lai tối ưu (15đ):** Bảng phân rã chi tiết vai trò, ưu/nhược điểm và lý do chọn từng thành phần: **4 dịch vụ VNPT AI** (`SmartVision`, `SmartVoice`, `V Swift`, `V Flash`) + **Open-source SOTA** (`WiLoR/MediaPipe`, `Mink QP-IK`, `MuJoCo`, `MimicGen-style Synthesis`, `LeRobot/ACT`).
   * **4.3 Phương pháp đánh giá chất lượng (5đ):** Khung đo 3 tầng (*Kinematic Error mm* · *Physics Validity %* · *Closed-Loop Policy Success Rate %* trên *Seen vs Unseen* và *OOD Variant Aggregation kiểu SimplerEnv* + *Stage-wise Q-score kiểu BEHAVIOR*).
6. **Phần 5: Thiết Kế Hệ Thống & Phạm Vi MVP Vòng 2 (15 điểm — Mục 5.1, 5.2, 5.3)**
   * **5.1 Chức năng & Luồng nghiệp vụ:** User Journey 5 bước + hình ảnh Mockup/Wireframe của Web Studio.
   * **5.2 Kiến trúc hệ thống:** Sơ đồ kiến trúc 5 tầng (Mermaid chuyển thành ảnh vector sắc nét độ phân giải cao!).
   * **5.3 Cam kết Phạm vi MVP cho Round 2:** Bảng rõ ràng *In-Scope (làm thật 100% trong 4 ngày Vòng 2)* vs *Out-of-Scope (lộ trình sau cuộc thi)* + **ảnh chụp/kết quả PoC ban đầu** để chứng minh đội đã chạy thật chứ không chỉ vẽ trên giấy!
7. **Phần 6: Tính Khả Thi Dữ Liệu & Quản Trị Rủi Ro (10 điểm — Mục 6.1, 6.2)**
   * **6.1 Tính khả thi dữ liệu:** Nguồn video tự quay (sạch bản quyền 100%), tài sản 3D/robot mở (MuJoCo Menagerie — Apache 2.0 / BSD), khả năng sinh hàng trăm mẫu tự động không lệ thuộc bên ngoài.
   * **6.2 Quản trị rủi ro & Tuân thủ:** Bảng 5 rủi ro + biện pháp kỹ thuật cụ thể (**NĐ 13/2023 Auto-Blur**, **Physics Safety Gate**, **Pydantic + HITL chống hallucination**, **Domain Randomization**, **Force/Torque limits**).

---

## 4. Kịch Bản Demo 4 Phút Chinh Phục Ban Giám Khảo (Vòng 2 & Chung Kết)

Cấu trúc kịch bản Demo "không kẽ hở" (mỗi phút đều có cao trào thị giác):

* **[0:00 – 0:40] Hook & Nỗi đau:** Chiếu 15 giây cảnh công nhân làm thao tác lắp ghép/đi dây khéo léo; đưa 3 con số: *Teleop tốn \$120–\$340/giờ + cần robot thật + cấm gửi video ra nước ngoài*. Giới thiệu `V-Mimic`.
* **[0:40 – 1:30] Live/Interactive Upload + VNPT AI Ingress:**
  * Kéo-thả video quay tay người (15 giây) + giọng nói tiếng Việt vào Web Studio.
  * Màn hình lập tức hiện: (1) **VNPT SmartVision** khóa mờ khuôn mặt & nhận diện vùng bàn (**Badge: Tuân thủ NĐ 13/2023 ✅**); (2) **VNPT SmartVoice** hiện phụ đề tiếng Việt kèm mốc thời gian; (3) **VNPT `V Swift`** tách timeline thành 4 kỹ năng nguyên tử (`Reach → Grasp → Align → Insert`) kèm lệnh VLA song ngữ + nút **HITL** cho phép kỹ sư chỉnh nhẹ 1 nhãn.
* **[1:30 – 2:30] Phép Màu Zero-Hardware (Retargeting + Cross-Embodiment + Physics Gate):**
  * Khung 3D hiển thị song song: **Video người (bên trái) ↔ Robot ảo MuJoCo (bên phải)** thao tác đồng bộ mượt mà.
  * **Khoảnh khắc "WOW" #1 (Cross-Embodiment):** Bấm dropdown đổi từ cánh tay giá rẻ **SO-101** sang cánh tay công nghiệp **Franka Panda** — quỹ đạo tự động cập nhật khớp nối ngay lập tức!
  * Bấm **"Generate 150 Synthetic Episodes"**: hiện thanh tiến độ + **Physics Verification Gate** lọc mẫu Pass (xanh) và mẫu Reject (đỏ — do va chạm/tuột), bấm vào 1 mẫu đỏ thấy **`V Swift` Failure Reasoner** giải thích nguyên nhân lỗi rõ ràng!
* **[2:30 – 3:30] Chứng Minh Học Thật (Closed-Loop Policy trên Bố Cục Mới):**
  * Mở tab **"Trained ACT Policy Evaluation"**: Dịch vật thể sang **vị trí & góc xoay ngẫu nhiên chưa từng thấy trong video gốc (Unseen)** → bấm chạy robot tự điều khiển hoàn thành tác vụ liên tiếp!
  * Hiện bảng Benchmark: **82% Success Rate (Unseen)**, tăng **+34%** nhờ nhân bản dữ liệu tổng hợp, xuất thành công gói **`LeRobotDataset.zip`** + Báo cáo QA sinh bởi **`V Flash`**.
* **[3:30 – 4:00] Chốt Business & Sovereign Vision:**
  * Hiện lộ trình triển khai trên **VNPT Cloud**, Unit Economics (<\$5/giờ dữ liệu) và tầm nhìn mở rộng từ sản xuất tinh xảo sang tự động hóa hậu cần bán lẻ – dịch vụ trên hạ tầng Camera AI của VNPT.

---

## 5. Ngân Hàng 12 Câu Hỏi Phản Biện Gắt Nhất Từ BGK & Cách Trả Lời Ăn Điểm

### Nhóm A: Phản biện Kỹ thuật & "Không Có Phần Cứng" (Chắc chắn sẽ bị hỏi!)

1. **Q1: *"Các bạn làm hoàn toàn trên máy tính, không có robot thật — lấy gì chứng minh dữ liệu và policy này chạy được ngoài đời thực (Sim-to-Real Gap)?"***
   * **A:** Chúng em không tuyên bố "zero-shot 100% hoàn hảo ngay lập tức ngoài nhà máy" — đó là điều thiếu trung thực về mặt khoa học. Thay vào đó, chúng em chứng minh độ tin cậy qua **3 tầng kỹ thuật chuẩn công nghiệp**: (1) **Object-Centric Retargeting + MuJoCo Physics Gate** đảm bảo mọi quỹ đạo đều khả thi về động học và giới hạn lực; (2) **Variant Aggregation kiểu SimplerEnv** — kiểm thử policy trên biến thiên ánh sáng, ma sát, khối lượng và vị trí vật thể (tăng +34% độ bền vững); (3) Đầu ra tuân thủ chuẩn mở **Hugging Face `LeRobotDataset`**, cho phép nạp trực tiếp vào robot thật (như SO-101/Franka/UR5e) để **few-shot fine-tuning chỉ với 5–10 mẫu thực tế** thay vì phải teleop hàng nghìn mẫu từ con số 0 (đã được chứng minh thực nghiệm bởi UMI, DexMimicGen và NVIDIA GR00T).

2. **Q2: *"Camera RGB thường thiếu chiều sâu (depth) và không đo được lực (force/tactile) — làm sao xử lý thao tác lắp ghép tinh xảo đòi hỏi cảm nhận lực?"***
   * **A:** Đây chính là lý do chúng em có **2 giải pháp bổ trợ**: (1) Về chiều sâu 3D: dùng mô hình phục hồi lưới bàn tay 3D (`WiLoR`) kết hợp chuẩn hóa tỷ lệ mặt phẳng bàn (planar calibration / marker vật lý hoặc kích thước tham chiếu đã biết) để giảm sai số dưới `<8mm`; (2) Về lực và tri thức ngầm: dùng **VNPT SmartVoice (Think-Aloud Capture)** ghi lại mô tả định tính của thợ lành nghề (*"ấn nhẹ, chậm lại khi chạm ngàm"*) để `V Swift` gắn nhãn giai đoạn **tuân thủ lực (compliance phase)** và tự động thiết lập ngưỡng giới hạn lực/tốc độ (impedance/force ceiling) trong bộ mô phỏng MuJoCo!

3. **Q3: *"Đây có phải chỉ là phát lại (replay) chuyển động tay người sang robot không? Nếu đặt vật thể lệch chỗ khác thì sao?"***
   * **A:** Hoàn toàn không phải replay! Chúng em tách bài toán thành 2 bước: Bước 1 chuyển quỹ đạo tay sang **hệ quy chiếu tương đối gắn với vật thể (Object-Centric)** giống nguyên lý *OKAMI/DexMimicGen* để nhân bản dữ liệu trên 150 vị trí/góc xoay khác nhau; Bước 2 dùng tập dữ liệu đó để **huấn luyện một mạng neural policy thật (`ACT`)** nhận đầu vào trực tiếp từ ảnh camera mô phỏng. Trong phần demo, đội đã đặt vật thể tại các tọa độ **chưa từng xuất hiện (Unseen)** và policy tự quan sát để điều khiển thành công.

4. **Q4: *"Nếu video người bị che khuất tay (occlusion) hoặc công nhân làm sai thao tác thì sao?"***
   * **A:** Hệ thống có **3 lớp bảo vệ**: (1) Bộ lọc làm mượt quỹ đạo (Kalman/Savitzky-Golay) nội suy các khung hình nhiễu ngắn; (2) **Physics Verification Gate** trong MuJoCo tự động phát hiện và cách ly mọi quỹ đạo bị mất tiếp xúc, va chạm hay không hoàn thành đích; (3) Cơ chế **Human-in-the-loop** trên Web Studio hiển thị cảnh báo do **`V Swift`** phân tích để kỹ sư loại bỏ video nguồn kém chất lượng trước khi nhân bản.

5. **Q5: *"Tại sao dùng MuJoCo mà không dùng NVIDIA Isaac Sim / Omniverse?"***
   * **A:** Thiết kế của chúng em tách rời lớp lõi dữ liệu (**Simulator-Agnostic Architecture**). Ở giai đoạn MVP, **MuJoCo** là lựa chọn tối ưu vì nhẹ, cài đặt nhanh, mô phỏng lực tiếp xúc cực chuẩn, chạy được ngay trên hạ tầng chi phí thấp (thậm chí không cần GPU đắt tiền để mô phỏng vật lý) — rất phù hợp với ngân sách doanh nghiệp vừa và nhỏ tại Việt Nam. Đồng thời chuẩn xuất `LeRobot` + `URDF/USD` cho phép mở rộng lên **Isaac Lab / NVIDIA Cosmos** khi triển khai quy mô nhà máy lớn trên **VNPT Cloud GPU**.

### Nhóm B: Phản biện Về Mức Độ Phù Hợp Đề Bài & VNPT AI

6. **Q6: *"Đề bài 05 Physical AI nói về điểm giao dịch, bán lẻ và không gian dịch vụ — tại sao các bạn lại tập trung vào sản xuất công nghiệp?"***
   * **A:** Điểm chung lớn nhất của Đề bài 05 là **"ứng dụng Camera AI và Robot AI nhằm tối ưu vận hành và nâng cao năng suất lao động"** tại các môi trường vật lý lặp lại. Trên thực tế, ranh giới kỹ thuật giữa *đóng gói/kitting linh kiện trong nhà máy* và *đóng gói/chia chọn đơn hàng tại kho bán lẻ (micro-fulfillment) hay xử lý bưu kiện/hồ sơ tại trung tâm dịch vụ* là **một lõi công nghệ duy nhất (High-Dexterity Manipulation)**. Chúng em chọn sản xuất tinh xảo làm mũi nhọn vì biên lợi nhuận và độ cấp thiết cao nhất tại Việt Nam, nhưng ngay trong kiến trúc đã chứng minh khả năng áp dụng trực tiếp trên **hạ tầng Camera AI sẵn có của VNPT** cho bán lẻ và không gian dịch vụ.

7. **Q7: *"Nếu bỏ các API của VNPT AI đi thì hệ thống của các bạn có còn chạy được không? Vai trò của VNPT AI có bị gượng ép không?"***
   * **A:** Nếu bỏ VNPT AI, hệ thống chỉ còn là một script động học thô — **không thể thương mại hóa tại Việt Nam** vì mất 3 năng lực sống còn: (1) Mất **VNPT SmartVision Auto-Blur** → vi phạm Nghị định 13/2023 và bị nhà máy từ chối ngay vòng bảo mật; (2) Mất **VNPT SmartVoice + `V Swift`** → không hiểu được lời hướng dẫn tiếng Việt của công nhân lành nghề, không tự tách được bước kỹ năng cho mô hình VLA và không tự giải thích được lỗi mô phỏng; (3) Mất **VNPT Cloud** → mất tính **Sovereign AI** giữ dữ liệu công nghiệp trong lãnh thổ Việt Nam.

8. **Q8: *"Làm sao các bạn kiểm soát ảo giác (hallucination) của LLM/VLM khi gán nhãn dữ liệu robot?"***
   * **A:** Chúng em áp dụng nguyên tắc **"VLM đề xuất ngữ nghĩa — Vật lý quyết định sự thật (Physics as Ground Truth)"**. `V Swift` chỉ phân rã nhãn kỹ năng theo JSON schema cố định (Pydantic), đối chiếu mốc thời gian với vận tốc bàn tay 3D, đi qua bước duyệt nhanh của kỹ sư (HITL), và cuối cùng mọi quỹ đạo đều phải vượt qua **bộ kiểm định vật lý cứng trong MuJoCo** — nên ảo giác ngôn ngữ không bao giờ gây ra chuyển động robot nguy hiểm.

### Nhóm C: Phản biện Kinh Doanh & Thương Mại Hóa (Chiếm 25đ Vòng 2!)

9. **Q9: *"Các tập đoàn lớn như NVIDIA (GR00T-Mimic) hay các startup tỷ đô Mỹ (Physical Intelligence, Sunday Robotics) đã làm rất mạnh — một đội Việt Nam cạnh tranh kiểu gì?"***
   * **A:** Chúng em **không cạnh tranh trực diện xây mô hình nền tảng tỷ đô** với Physical Intelligence hay NVIDIA — ngược lại, chúng em là **lớp "Nhà máy dữ liệu bản địa" cung cấp nhiên liệu chuẩn `LeRobot`** cho các mô hình đó! Lợi thế phòng thủ (moat) của chúng em tại Việt Nam/ASEAN gồm 3 thứ hãng ngoại không làm được: (1) **Chi phí 0 phần cứng** phù hợp SME/Tier-2; (2) **Chủ quyền dữ liệu tại Việt Nam** chạy trên VNPT Cloud tuân thủ NĐ 13; (3) **Tri thức thao tác tiếng Việt (Think-Aloud)** và tích hợp trực tiếp với các đơn vị tích hợp hệ thống (SI) địa phương.

10. **Q10: *"Ai là người trả tiền đầu tiên và họ thu hồi vốn (ROI) trong bao lâu?"***
    * **A:** Khách hàng trả tiền nhanh nhất là **2 nhóm**: (1) **Các công ty tích hợp hệ thống tự động hóa (Robotics SI)** tại Việt Nam — họ đang thiếu trầm trọng kỹ sư lập trình dây chuyền mới; dùng `V-Mimic` giúp họ rút ngắn thời gian triển khai dự án cho khách hàng từ 4 tuần xuống 1 tuần; (2) **Nhà máy điện tử / đóng gói Tier-2** tại Bắc Ninh, Bình Dương muốn tự động hóa công đoạn kitting/lắp ráp phụ mà không tốn hàng trăm nghìn USD thuê chuyên gia nước ngoài. Chi phí gói SaaS từ ~\$3.500/tháng so với chi phí thuê chuyên gia/teleop >\$20.000/dự án giúp khách hàng đạt điểm hòa vốn ngay trong **3–6 tháng đầu**.

11. **Q11: *"Nếu nhân công sợ bị robot thay thế và không chịu quay video mẫu thì sao?"***
    * **A:** Chúng em định vị hệ thống theo mô hình **Human-in-the-Loop & Upskilling**: (1) Dữ liệu khuôn mặt công nhân được ẩn danh tuyệt đối bằng VNPT SmartVision; (2) Chỉ những **tổ trưởng / chuyên gia tay nghề cao** quay video mẫu 1 lần (trong 5 phút) để lưu giữ "tay nghề vàng" làm tài sản số doanh nghiệp và giải phóng công nhân khỏi các thao tác lặp lại nhàm chán, dễ gây bệnh nghề nghiệp (hội chứng ống cổ tay, đau vai gáy) để chuyển sang giám sát dây chuyền.

12. **Q12: *"Với giải thưởng (đặc biệt là voucher 60M VNPT Cloud + 150M VNPT AI), lộ trình 6 tháng sau cuộc thi của đội là gì?"***
    * **A:** Tháng 1–2: Triển khai hạ tầng GPU trên **VNPT Cloud** nâng cấp mô phỏng song song nhiều tác vụ và tinh chỉnh `SmolVLA`/`GR00T` trên tập dữ liệu tổng hợp; Tháng 3–4: Hợp tác **Pilot thực tế (Sim-to-Real)** trên 1 cánh tay robot giá rẻ (**SO-101** ~5 triệu VNĐ) và 1 dây chuyền đóng gói/lắp ghép mẫu tại đối tác KCN/lab trường đại học; Tháng 5–6: Ra mắt phiên bản thương mại B2B tích hợp vào hệ sinh thái sản phẩm doanh nghiệp của **VNPT AI**.
