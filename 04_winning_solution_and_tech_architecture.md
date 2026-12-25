# 🏗️ 04. Chiến Lược Đạt Giải Tối Đa, Kiến Trúc Hệ Thống & Tech Stack Không Phần Cứng

> [!NOTE]
> **Tài liệu nghiên cứu nền giai đoạn khởi động (22/12/2026).** Kiến trúc thực tế (`FastAPI` thay `src/app_studio.py` đã xóa, `v10.1` + `Parcel Sorting` + nền `v9.0`) và pháp lý hiện hành (`Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP`) xem tại `proposal_round1/`, `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md`, `V_MIMIC_STUDIO_REPORT.md` và `team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md`.

> Thiết kế hoàn chỉnh kiến trúc kỹ thuật **Zero-Hardware** kết hợp tối ưu giữa **Hệ sinh thái VNPT AI** và **Stack Robotics/Simulation mã nguồn mở SOTA**, đảm bảo chạy mượt trên máy tính cá nhân / Laptop GPU / Cloud trong khung thời gian **4–10 ngày** của hackathon mà vẫn đạt chuẩn nghiên cứu & thương mại hóa.

---

## 1. Định Vị Sản Phẩm & Tên Gợi Ý

* **Tên dự án gợi ý (chọn 1 tên ngắn gọn, dễ nhớ, có sắc thái công nghệ + Việt Nam):**
  * **`KineticVN`** hoặc **`DexForge VN`** hoặc **`Motion2Bot AI`** hoặc **`V-Mimic`** *(gợi ý mạnh nhất: **`V-Mimic`** — "V" gắn với Việt Nam / VNPT AI, "Mimic" gắn với Imitation Learning & MimicGen; tagline: **"Sovereign Human-to-Robot Data Factory — Biến Mọi Video Thao Tác Con Người Thành Dữ Liệu Huấn Luyện Robot AI"**)*.
* **Định vị 1 câu (Elevator Pitch):**
  > *"`V-Mimic` là nền tảng **Physical AI có chủ quyền đầu tiên tại Việt Nam** ứng dụng **Camera AI & Hệ sinh thái VNPT AI**, chuyển hóa trực tiếp video thao tác khéo léo kèm thuyết minh tiếng Việt của con người thành **hàng trăm quỹ đạo huấn luyện Robot AI đã kiểm định vật lý** (chuẩn LeRobot) — **0 chi phí phần cứng, 100% bảo mật dữ liệu tại Việt Nam**, phục vụ tự động hóa sản xuất tinh xảo và vận hành bán lẻ – dịch vụ."*

---

## 2. Kiến Trúc Tổng Thể 5 Tầng (End-to-End Zero-Hardware Pipeline)

```mermaid
flowchart TD
    subgraph S1["TẦNG 1: THU THẬP ĐA PHƯƠNG THỨC & CHỦ QUYỀN DỮ LIỆU (VNPT AI)"]
        A1["Video RGB thao tác người<br/>(Smartphone / Camera xưởng)"] --> B1["VNPT SmartVision<br/>Auto-Blur mặt/thẻ NĐ 13 + ROI"]
        A2["Giọng nói thợ lành nghề<br/>(Think-Aloud tiếng Việt)"] --> B2["VNPT SmartVoice STT<br/>Chuyển lời thành text + mốc thời gian"]
    end

    subgraph S2["TẦNG 2: NHẬN THỨC 3D & PHÂN RÃ KỸ NĂNG (VISION + VLM)"]
        B1 --> C1["3D Hand & Object Tracking<br/>WiLoR / MediaPipe + SAM2 / Color-Tag"]
        B1 --> C2["VNPT LLM: V Swift (120B Multimodal)<br/>Tách Subtasks + Gắn nhãn VLA song ngữ"]
        B2 --> C2
        C1 --> D1["Object-Centric 3D Trajectory<br/>(Hệ quy chiếu tương đối theo vật thể)"]
        C2 --> D1
    end

    subgraph S3["TẦNG 3: RETARGETING & NHÂN BẢN DỮ LIỆU VẬT LÝ (ZERO-HARDWARE SIM)"]
        D1 --> E1["Cross-Embodiment Retargeting<br/>Mink QP-IK / dex-retargeting<br/>(SO-101 · Franka Panda · UR5e)"]
        E1 --> E2["Synthetic Multiplier (MimicGen-style)<br/>1 Video → 100–500 Episodes<br/>(Domain Randomization vị trí/ánh sáng/ma sát)"]
        E2 --> E3{"Physics Verification Gate<br/>(MuJoCo Engine)<br/>Kiểm tra va chạm · Trượt · Mục tiêu"}
        E3 -- "Thất bại (Reject)" --> E4["VNPT V Swift: Failure Reasoner<br/>Chẩn đoán lỗi + Gợi ý chỉnh tham số"]
        E4 -.-> E1
    end

    subgraph S4["TẦNG 4: CHUẨN HÓA DATASET & HUẤN LUYỆN POLICY THỰC"]
        E3 -- "Đạt chuẩn (Pass)" --> F1["VNPT V Flash (35B)<br/>Sinh metadata LeRobot + Báo cáo QA"]
        F1 --> F2["LeRobotDataset v2.1<br/>(Parquet + Multi-view MP4 + tasks.jsonl)"]
        F2 --> F3["Huấn luyện Robot Policy thật<br/>ACT / Diffusion Policy / SmolVLA"]
        F3 --> F4["Closed-Loop Eval trong MuJoCo<br/>(50–100 lượt trên bố cục Unseen)"]
    end

    subgraph S5["TẦNG 5: WEB STUDIO & QUẢN TRỊ CHỦ QUYỀN (MVP VÒNG 2)"]
        F4 --> G1["V-Mimic Web Studio<br/>Upload · 3D Replay · HITL Duyệt nhãn · Export"]
        F2 --> G1
    end
```

---

## 3. Bản Đồ Tích Hợp Sâu 4 Dịch Vụ VNPT AI (Ăn Trọn 15đ R1 + 20đ R2)

Mọi lời gọi VNPT AI đều phục vụ **nhiệm vụ không thể thiếu** trong chuỗi tạo dữ liệu Physical AI — tuyệt đối không nhồi nhét gượng ép:

| Dịch vụ VNPT AI | Điểm gắn vào Pipeline | Input → Output cụ thể | Giá trị ăn điểm tiêu chí chấm |
| :--- | :--- | :--- | :--- |
| **1. VNPT SmartVision** *(Camera AI)* | **Lớp Cổng vào (Ingress Gate)** | Video thô MP4 → Video đã **làm mờ khuôn mặt/thẻ tên/bảng mật** + bounding box vùng bàn thao tác (Workstation ROI) + log kiểm toán ẩn danh. | Ăn điểm **Đề bài 05 (Camera AI)** + **6.2 Quản trị rủi ro (Tuân thủ Nghị định 13/2023/NĐ-CP)** + **Chủ đề Sovereign AI**. |
| **2. VNPT SmartVoice** *(STT tiếng Việt)* | **Lớp Tri thức ngầm (Think-Aloud)** | Audio tiếng Việt của công nhân khi đang làm mẫu *(VD: "Cầm sát đầu giắc, nghiêng nhẹ rồi đẩy thẳng vào khe")* → Transcript có mốc thời gian (`[00:02.4 - 00:05.1]`). | **Đột phá sáng tạo (Tiêu chí 3.2):** Bắt được *tacit knowledge* & ý định thao tác (tốc độ chậm/nhẹ tay) mà camera RGB thuần không suy ra được! |
| **3. VNPT LLM `V Swift`** *(120B Multimodal)* | **Lớp Ngữ nghĩa & Kiểm duyệt lỗi** | (a) Keyframes video + Transcript tiếng Việt → JSON phân đoạn kỹ năng nguyên tử (`reach`, `grasp`, `orient`, `insert`, `release`) + lệnh huấn luyện VLA tiếng Việt & Anh.<br/>(b) Ảnh/log quỹ đạo bị MuJoCo đánh trượt → Giải thích nguyên nhân lỗi (`collision`, `early_release`, `ik_limit`) & đề xuất tinh chỉnh. | **Trọng số lớn nhất (Tiêu chí 4.2 — 15đ & R2 1.1 — 10đ):** Biến pipeline thành **Agentic Data Curation** khép kín thay vì script cứng! |
| **4. VNPT LLM `V Flash`** *(35B, 128K)* | **Lớp Sinh cấu hình & Đóng gói** | Bản mô tả quy trình SOP tiếng Việt + log thống kê 100 episodes → Tự động sinh file cấu hình tham số ngẫu nhiên hóa MuJoCo (JSON/XML), metadata chuẩn `LeRobot` (`info.json`, `tasks.jsonl`), và **Báo cáo Kiểm định Dữ liệu** cho kỹ sư. | Tận dụng thế mạnh tốc độ nhanh & sinh mã/JSON chuẩn của `V Flash`. |

> [!TIP]
> **Kỹ thuật chống gãy Demo (Fallback Safety):** Xây dựng lớp `VNPTClientAdapter` thống nhất hỗ trợ gọi trực tiếp API Gateway của BTC ở Vòng 2, kèm cơ chế **caching + structured JSON schema validation (Pydantic)** để đảm bảo không bao giờ bị lỗi parse hay timeout khi BGK bấm thử!

---

## 4. Chọn Tech Stack "Zero-Hardware" Tối Ưu Cho Đội Sinh Viên Năm 1 (Windows RTX 4050 6GB + Google Colab)

Đội **KHÔNG** nên sa đà vào các công cụ quá nặng (như NVIDIA Omniverse/Isaac Sim đòi 12–24GB VRAM, ROS 2 trên Windows hay tự viết MuJoCo XML vật thể mềm từ đầu). Dưới đây là stack **"Thực chiến – Ổn định – Chạy mượt 100% trên Laptop RTX 4050 6GB + Colab T4 miễn phí"**:

| Thành phần | Lựa chọn Khuyên Dùng (Primary — Đã chốt) | Có cần tự Train không? | Yêu cầu phần cứng | Lý do tối ưu cho SV năm 1 |
| :--- | :--- | :---: | :---: | :--- |
| **1. Tách chuyển động bàn tay người (Dual-Mode)** | **MediaPipe Hands** *(Chế độ A: Live Webcam Hand-Shadowing real-time + Chế độ B: Offline Video MP4)* | ❌ **Không** (Pre-trained Google) | CPU laptop (30 FPS) | Chạy cực nhẹ trên Windows; chế độ Webcam Hand-Shadowing nhìn trực tiếp tay ảo trong MuJoCo giúp **xóa sổ lỗi chiều sâu trục Z**! |
| **2. Mô phỏng Vật lý & Môi trường Công nghiệp** | **`robosuite` trên nền `MuJoCo`** *(có sẵn robot `Panda`, `UR5e`, `IIWA` & tác vụ `PickPlaceCan`, `NutAssemblyRound`, `Lift`)* | ❌ **Không** | **Chạy cực mượt trên CPU laptop!** | `pip install robosuite` là có ngay môi trường chuẩn công nghiệp, bộ điều khiển **`OSC_POSE` tích hợp sẵn** và hàm kiểm tra thành công `env._check_success()` — **không cần viết XML từ con số 0**! |
| **3. Ẩn danh, Tri thức tiếng Việt & Ngữ nghĩa** | **4 API VNPT AI:** `SmartVision` (Auto-Blur NĐ 13) + `SmartVoice` (STT tiếng Việt) + `V Swift` (tách kỹ năng & phân tích lỗi) + `V Flash` (metadata & QA report) | ❌ **Không** (API + Prompt + Pydantic) | Cloud API (0 VRAM máy local) | Đóng góp giá trị nghiệp vụ thực sự, có chế độ fallback cục bộ khi chưa gắn key Vòng 1. |
| **4. Nhân bản Dữ liệu Tổng hợp & Physics Gate** | **Object-Centric MimicGen-style Multiplier** (`src/03_synthetic_multiplier.py`, ~180 dòng Python sạch) | ❌ **Không** (Toán học + Vật lý MuJoCo) | CPU laptop (sinh 50–100 episodes trong vài phút) | Từ 1–3 demo người → biến đổi ngẫu nhiên vị trí vật thể & góc nhìn → lọc 100% quỹ đạo đạt `env._check_success() == True` và không vượt ngưỡng va chạm! |
| **5. Chuẩn dữ liệu & Huấn luyện Policy Thực** | **Hugging Face `LeRobot` (`LeRobotDataset v2.1`) + `ACT` Policy** (~50M params) | ✅ **TRAIN SIÊU NHẸ (1 lệnh CLI có sẵn!)** | **Google Colab T4 miễn phí (15GB VRAM)** (~20–30 phút) | Không cần tự viết vòng lặp PyTorch! Chạy 1 notebook `src/colab_train_act.ipynb` để chứng minh mạng neural học thật từ dữ liệu do nền tảng sinh ra! |
| **6. Giao diện MVP (Web Studio)** | **Streamlit Web Studio** (`src/app_studio.py`) tích hợp đồng bộ Video gốc / Privacy Blur / MuJoCo Render / Physics Gate Audit / HITL duyệt nhãn / Export ZIP | ❌ **Không** | Chạy local + Docker + Deploy Cloud dễ dàng | 100% Python, sinh viên năm 1 dễ tùy biến đẹp mắt trong 4 ngày Vòng 2. |

### 🧭 Ma Trận Minh Bạch: "Cần Huấn Luyện (Train) Gì & Không Cần Train Gì?"

* **85% Hệ thống KHÔNG cần tự train:** Nhận diện tay (`MediaPipe`), ẩn danh khuôn mặt (`VNPT SmartVision`), nhận diện giọng nói (`VNPT SmartVoice`), phân rã kỹ năng & chẩn đoán lỗi (`VNPT V Swift` / `V Flash`), điều khiển động học robot (`robosuite OSC_POSE`) và nhân bản dữ liệu vật lý (`MuJoCo`).
* **15% Hệ thống TRAIN SIÊU NHẸ (chỉ 1 bước duy nhất bằng 1 lệnh có sẵn):** Huấn luyện mạng **`ACT` (Action Chunking Transformer)** thông qua `lerobot-train` trên **Google Colab T4 miễn phí** với tập 50–100 episodes đã qua bộ lọc vật lý.
* **Phương án dự phòng 0-Train (Zero-Risk Fallback):** Luôn song hành lớp *Object-Centric Adaptation + V Swift Skill Verification* giúp MVP chạy xuyên suốt 100% kể cả khi chưa kịp chạy hết bước train Colab.

---

## 5. Chọn Bài Toán "Hero Demo Task" Đẹp Nhất — Khó Nhất — Khả Thi Nhất

Để đạt giải cao nhất, đội chỉ nên tập trung vào **1 Hero Task chính (đạt độ hoàn hảo 10/10)** + **1 Task phụ / Biến thể đa robot (Cross-Embodiment)** thay vì làm 5 task sơ sài.

Dưới đây là **3 ứng viên Hero Task** được chấm điểm theo độ phù hợp với cuộc thi:

### 🥇 Ứng viên #1 (KHUYÊN DÙNG SỐ 1): **"Precision Connector Insertion & Cable/Slot Routing" (Lắp Ghép Linh Kiện Chính Xác & Đi Khe Định Vị)**
* **Bối cảnh thực tế:** Lắp đầu nối điện tử / căn chỉnh chốt vào khe hẹp (peg-in-slot / connector insertion) và đặt vào khay đóng gói (kitting) — tác vụ kinh điển tại các nhà máy Samsung/Foxconn/linh kiện ô tô ở Bắc Ninh, Hải Phòng, Bình Dương.
* **Tại sao robot truyền thống khó làm?** Đòi hỏi **căn chỉnh hướng 6-DoF chính xác, tiếp xúc tinh tế (contact-rich)**; chỉ cần vật thể lệch vị trí/góc quay 2cm là kịch bản lập trình cứng đâm hỏng linh kiện.
* **Khả thi trong MuJoCo (100% làm kịp trong 4 ngày!):**
  * Dựng bàn thao tác MuJoCo siêu nét (có thể dùng mô hình cáp mềm bằng chuỗi capsule/tendon hoặc đầu nối có chốt hướng định vị + khay kitting 2 ngăn).
  * Quay video bằng điện thoại: bàn tay người cầm linh kiện, xoay đúng góc, ấn vào khe lắp ráp (vừa làm vừa nói tiếng Việt qua **VNPT SmartVoice**).
  * Pipeline tự tạo **150 quỹ đạo tổng hợp** với vị trí & góc xoay linh kiện ngẫu nhiên → train **ACT policy** → demo robot **Franka Panda** & **SO-101** tự hoàn thành lắp ghép ở vị trí hoàn toàn mới!
* **Cầu nối Đề bài 05:** Cùng lõi kỹ năng *Pick → Orient → Precision Place/Kit* áp dụng ngay cho **đóng gói kitting hàng bán lẻ / phân loại bưu kiện & hồ sơ tự động**.

### 🥈 Ứng viên #2 (Cực dễ mở rộng sang Đề bài 05 Bán lẻ/Dịch vụ): **"Multi-Step Dexterous Kitting & Sorting" (Đóng Gói Bộ Kit Đa Vật Thể Theo Yêu Cầu)**
* **Bối cảnh:** Lấy nhiều vật thể hình dạng khác nhau (hộp nhỏ, linh kiện trụ, thẻ/gói) xếp đúng chiều vào khay chia ngăn theo đơn hàng/SOP.
* **Ưu điểm:** Dễ dựng vật lý trong MuJoCo, **rất giàu tính đa bước (long-horizon)** để khoe sức mạnh **phân rã subtask của `VNPT V Swift`** và **chấm tiến độ từng giai đoạn (Q-score kiểu BEHAVIOR)**!
* **Mẹo tối ưu:** Đội hoàn toàn có thể **kết hợp Ứng viên #1 + #2 thành 1 chuỗi 2 bước liên hoàn**: *(Bước 1) Gắp & căn chỉnh linh kiện vào ngàm định vị → (Bước 2) Đóng nắp / xếp vào khay kitting hoàn thiện*! Như vậy vừa có độ khó khéo léo (precision insertion), vừa có tính đa bước cho `V Swift`, vừa liên kết thẳng đến cả **Sản xuất** lẫn **Đóng gói bán lẻ/dịch vụ**!

### 🥉 Ứng viên #3 (Mức tham vọng nâng cao — cân nhắc làm thêm nếu dư thời gian): **"Deformable Cloth / Soft-Cable Manipulation"**
* Vật lý vải/dây mềm trong MuJoCo (`flexcomp` / rope) rất ấn tượng về mặt thị giác nhưng khó ổn định va chạm và dễ tốn thời gian debug trong 4 ngày Vòng 2. **Lời khuyên:** Chỉ nên dùng dây cáp dạng *chuỗi đốt cứng khớp cầu (articulated chain)* hoặc giữ lại làm **Tầm nhìn giai đoạn 2 (Roadmap)** trong slide, còn MVP tập trung chắc thắng với **Precision Insertion + Multi-Step Kitting**!

---

## 6. Bộ Chỉ Số Đánh Giá Định Lượng (Metrics Cho Tiêu Chí 4.3 & Báo Cáo Vòng 2)

Đội nên tính toán và hiển thị trực tiếp **5 chỉ số vàng** này ngay trên giao diện Web Studio và trong Slide Pitching:

| Nhóm chỉ số | Tên chỉ số | Công thức / Cách đo | Mục tiêu MVP cần đạt |
| :--- | :--- | :--- | :---: |
| **1. Độ chính xác tái tạo** | **Kinematic Retargeting Error** | Sai số vị trí cổ tay & góc kẹp giữa quỹ đạo người (đã quy chuẩn) và đầu kẹp robot sau QP-IK (`mm` / `deg`). | `< 8 mm` vị trí, `< 5°` góc hướng |
| **2. Kiểm soát chất lượng dữ liệu** | **Physics Validity Rate (%)** | Tỷ lệ quỹ đạo tổng hợp vượt qua **MuJoCo Physics Gate** (không va chạm nguy hiểm, không tuột vật, đạt điều kiện đích). | Lọc sạch 100% mẫu lỗi; đạt tỷ lệ pass `65–85%` khi nhân bản |
| **3. Hiệu năng học thực tế** | **Closed-Loop Task Success Rate (%)** | Tỷ lệ thành công của **ACT Policy** chạy tự động trên **50 thử nghiệm ngẫu nhiên hóa (Unseen poses)** trong MuJoCo (kèm điểm từng giai đoạn: *Reach / Grasp / Align / Insert*). | `≥ 80%` trên Seen, `≥ 70%` trên Unseen |
| **4. Độ bền vững Sim-to-Real** | **OOD Variant Robustness (kiểu SimplerEnv)** | So sánh Success Rate khi có vs. không có **Domain Randomization** (nhiễu ánh sáng, ma sát ±20%, vị trí vật thể ±6cm). | Tăng `+25–40%` Success Rate nhờ tổng hợp dữ liệu |
| **5. Giá trị kinh tế (Business ROI)** | **Data Multiplication & Cost Reduction** | Hệ số nhân dữ liệu (1 video 15 giây → 150 episodes) & chi phí ước tính/giờ dữ liệu so với Teleop (\$120–\$340/giờ). | **Nhân 100x–150x dữ liệu**, giảm **>95% chi phí** (còn < \$5/giờ compute) |

---

## 7. Ma Trận Quản Trị Rủi Ro & Tuân Thủ (Ăn Trọn 5đ Tiêu Chí 6.2 & 5đ R2 1.3)

| Rủi ro trọng yếu | Mức độ | Cơ chế kiểm soát tích hợp sẵn trong hệ thống |
| :--- | :---: | :--- |
| **1. Lộ dữ liệu cá nhân công nhân & bí mật nhà máy (Nghị định 13/2023/NĐ-CP)** | Cao | **VNPT SmartVision** tự động phát hiện & xóa mờ vĩnh viễn khuôn mặt, bảng tên, biển hiệu **ngay tại tầng Ingress** trước khi lưu trữ hoặc gửi VLM; triển khai **On-Premise / VNPT Cloud** tại Việt Nam. |
| **2. Quỹ đạo retargeting sai vật lý (xuyên vật thể, tuột gắp, quá lực)** | Cao | **MuJoCo Physics Verification Gate** kiểm định 4 điều kiện cứng: (a) Không tự va chạm / va chạm bàn; (b) Lực tiếp xúc dưới ngưỡng an toàn (Force/Torque ceiling); (c) Không tuột vật giữa đường; (d) Đạt điều kiện đích BDDL. Mẫu lỗi bị cách ly tự động. |
| **3. Ảo giác (Hallucination) của VLM khi tách bước thao tác** | Trung bình | Ràng buộc đầu ra JSON bằng **Pydantic Schema**, đối chiếu chéo mốc thời gian với **tín hiệu vận tốc/tiếp xúc từ 3D Hand Pose** (velocity zero-crossing) + giao diện **Human-in-the-loop (HITL)** cho phép kỹ sư duyệt/chỉnh sửa trong 10 giây. |
| **4. Khoảng cách Sim-to-Real (Domain Gap khi đưa ra robot thật)** | Cao | Áp dụng **Domain Randomization** đa chiều (vật lý + thị giác + nhiễu cảm biến), xuất chuẩn **LeRobot** cho phép **few-shot real-world fine-tuning** (chỉ cần 5–10 mẫu thực tế khi triển khai). |
| **5. Chênh lệch hình thái tay người vs. tay kẹp robot (Embodiment Gap)** | Trung bình | Chuẩn hóa không gian hành động ở cấp độ **6-DoF End-Effector + Aperture (độ mở kẹp) theo hệ quy chiếu vật thể**, kết hợp bộ giải **Mink QP-IK** đảm bảo tôn trọng giới hạn khớp và gia tốc của từng model robot mục tiêu. |
