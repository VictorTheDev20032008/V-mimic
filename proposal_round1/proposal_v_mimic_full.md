# HỒ SƠ ĐỀ XUẤT Ý TƯỞNG — VÒNG 1 (HEAT IT UP)
# VNPT AI HACKATHON 2026: "SOVEREIGN INTELLIGENCE, NOW!"

> **Đường đua:** Track 1 — *The Dreamer* | **Đề bài:** Số 05 — **Physical AI** (Robot AI, Camera AI, Tối ưu vận hành)
> **Sản phẩm:** **V-Mimic Studio** — *Nhà Máy Dữ Liệu Physical AI Có Chủ Quyền: Biến Video Tay Người Thành Dữ Liệu Huấn Luyện Robot AI*
> **Đội thi:** `[ĐIỀN TÊN ĐỘI]` (Trưởng nhóm: `[Họ tên - SĐT - Email]` | Thành viên: `[3-5 sinh viên]`)
> **Showcase & Video PoC:** `[ĐIỀN LINK GITHUB PAGES / NETLIFY]` | **Ngày hoàn thiện:** `23-26/12/2026`

---

## TÓM TẮT ĐIỀU HÀNH (EXECUTIVE SUMMARY)

Sản xuất tinh xảo và hậu cần bán lẻ tại Việt Nam năm 2026 đối mặt nghịch lý tự động hóa: trong khi Bắc Ninh thiếu vượt **330.000 lao động** và lương tối thiểu vùng tăng **+7,2%** (NĐ 293/2025/NĐ-CP), các thao tác lắp ráp, phân loại và đóng gói khéo léo vẫn làm thủ công vì robot lập trình cứng bó tay khi đổi mẫu, còn thu dữ liệu Robot AI kiểu cũ (*teleoperation*) tốn **\$120-\$340/giờ** và đòi hỏi robot thật.

**V-Mimic Studio** là **Nhà máy Dữ liệu Physical AI có chủ quyền đầu tiên tại Việt Nam** (0 USD phần cứng thu thập), kết hợp 4 dịch vụ lõi **VNPT AI** (`SmartVision`, `SmartVoice`, `V Swift`, `V Flash` trên `VNPT Cloud`) với nhận thức **Camera Top-Down 30 FPS**, mô phỏng vật lý **MuJoCo** và chuẩn mở **Hugging Face `LeRobotDataset v2.1`**:

1. **Ẩn danh tự động theo Nghị định 13/2023/NĐ-CP** ngay đầu vào (`VNPT SmartVision`) và ghi nhận mẹo thao tác tiếng Việt (*Think-Aloud* qua `VNPT SmartVoice` + `V Swift`).
2. **Suy tọa độ 3D, độ cao Z và 21 khớp tay từ điện thoại đặt thẳng đứng trên bàn** (DroidCam / kéo-thả video), ánh xạ song song sang cả **Cánh tay 5 ngón 22-DOF (`DexArm-22`)** lẫn **Cobot 2 ngón công nghiệp (`Franka Panda`, `UR5e`)**.
3. **Kiểm định vật lý cứng (MuJoCo Physics Gate)** loại sạch 100% mẫu lỗi va chạm/trượt, chẩn đoán tự động bằng `VNPT V Swift` và xuất gói dữ liệu chuẩn `LeRobot v2.1` giúp **giảm >95% chi phí tạo dữ liệu**.

**Chứng minh thực thi ngay Vòng 1 (Phiên bản v7.0):** Xây dựng hoàn chỉnh **Bàn thao tác 2 tay cố định `Shadow Dexterous Hand E3M5` (48-DOF · 12 cảm biến xúc giác · 5 Map 3D)** cùng **Nhà máy Kỹ năng Zero-Code (`Simulation Library`)** nhân bản song song đa luồng (mẫu Sắp xếp bóng đạt **22/30 PASS (73,3%) · điểm 98,4/100 · 1.410 frames `LeRobot v2.1`** mang đúng tên khớp thương mại `lh_*/rh_*` tương thích `Shadow E3M5`, `Inspire RH56DFX/Unitree G1` và `LEAP Hand`); **Shadow Hand 24-DOF** đạt **18/20 PASS (90%)** & **OOD 11/12 (91,7%)**; **DexArm-22** đạt **20/20 PASS (100%)** & **OOD 12/12**; **PickPlaceCan** đạt **5/5 PASS**; **Ablation vòng kín** tăng từ **0,0% lên 91,7% Unseen** và **Policy OOD 82,5% (33/40 tập)**.

**English Executive Summary:** *V-Mimic Studio is Vietnam's first sovereign, zero-hardware Physical AI Data Factory uniting VNPT AI (`SmartVision` BlazeFace Decree 13, `SmartVoice`, `V Swift`, `V Flash` on `VNPT Cloud`), 1.0x Real-Time 2D+3D Phalanx Retargeting (`30 FPS`), `MuJoCo`, and Hugging Face `LeRobotDataset v2.1`. From a laptop webcam or overhead smartphone, operators freely demonstrate any bimanual task across **5 interactive 3D maps** on commercial **48-DOF Bimanual Shadow Dexterous Hands E3M5**, then trigger parallel multi-threaded physics multiplication (30-300 rollouts) and export market-ready `LeRobot v2.1` datasets (`lh_*/rh_*` joint schema). Verified Round 1 results achieve **22/30 PASS (98.4/100 score, 1,410 frames)** on zero-code Bimanual Ball Sorting, **18/20 PASS (90%)** and **91.7% OOD** on Shadow Hand 24-DOF skills, **20/20 PASS** on DexArm-22, **5/5 PASS** on PickPlaceCan, and a closed-loop unseen policy leap from **0.0% to 91.7%**—cutting robot data cost by >95%.*

---

## PHẦN 1: TÍNH PHÙ HỢP ĐỀ BÀI & XÁC THỰC VẤN ĐỀ

### 1.1. Bám sát Đề bài 05 & Chủ đề *"Sovereign Intelligence, NOW!"*

* **Đúng trọng tâm Physical AI (Đề bài 05):** Biến chính hạ tầng **Camera AI** sẵn có thành công cụ tạo dữ liệu huấn luyện có kiểm định cho **Robot AI**, trực tiếp giải quyết nút thắt triển khai tự động hóa linh hoạt.
* **Chiến lược "Một Lõi Công Nghệ - Hai Miền Ứng Dụng":**
  * **Miền 1 — Sản xuất tinh xảo (High-Mix):** Lắp ráp linh kiện, đóng bộ kit đa hình dạng, xếp chồng và căn chỉnh tại các KCN Bắc Ninh, Hải Phòng, Bình Dương.
  * **Miền 2 — Bán lẻ, Kho vận & Dịch vụ (Hệ sinh thái VNPT):** Áp dụng trực tiếp lõi *Phân loại - Đóng gói chia ngăn* (`ColorSort`, `PickPlaceCan`) vào kho micro-fulfillment, xử lý bưu kiện và điểm dịch vụ đang vận hành **VNPT SmartVision**.
* **Tính cấp thiết của Chủ quyền dữ liệu:** Video dây chuyền nhà máy chứa bí mật công nghệ (IP) và hình ảnh công nhân thuộc phạm vi **Nghị định 13/2023/NĐ-CP** — không thể gửi ra nền tảng nước ngoài. Toàn bộ xử lý và lưu trữ đặt nội địa trên **VNPT AI & VNPT Cloud**.

### 1.2. Đối tượng Khách hàng & Người dùng cuối

| Phân khúc | Đối tượng cụ thể | Nỗi đau hiện tại | Giá trị V-Mimic mang lại |
| :--- | :--- | :--- | :--- |
| **Khách hàng B2B #1** | Đơn vị tích hợp Robotics (SI) & Nhà máy điện tử/phụ trợ Tier-1/Tier-2 | Mất 3-4 tuần lập trình lại mỗi lần đổi mẫu sản phẩm; thiếu kỹ sư Robotics. | Rút ngắn thời gian sinh dữ liệu & dạy kỹ năng mới xuống **<1 ngày**, không dừng dây chuyền. |
| **Khách hàng B2B #2** | Chuỗi bán lẻ, kho micro-fulfillment, bưu chính hệ sinh thái VNPT | Nhân sự đóng gói biến động ~20%/năm; hàng hóa đa kích cỡ khó lập trình cứng. | Tận dụng ngay Camera AI sẵn có để tự động hóa ô chia chọn, đóng gói. |
| **Người dùng cuối #1** | Tổ trưởng / Công nhân lành nghề | Giỏi mẹo thao tác tinh xảo nhưng không biết lập trình hay dùng kính VR. | Chỉ cần làm mẫu tự nhiên 15-30 giây trước camera và nói tiếng Việt. |
| **Người dùng cuối #2** | Kỹ sư tự động hóa / Kỹ sư AI | Lo ngại dữ liệu rác, va chạm phần cứng và thiếu chuẩn định dạng huấn luyện. | Duyệt nhãn HITL, lọc 100% mẫu lỗi qua Physics Gate và tải gói `LeRobot v2.1`. |

### 1.3. Xác thực Vấn đề Bằng Số liệu Thực tế 2025-2026

1. **Khoảng trống mật độ robot (IFR World Robotics 2025/2026):** Mật độ trung bình toàn cầu đạt **152 robot/10.000 công nhân** (Hàn Quốc **1.066**, Singapore **873**, Trung Quốc **193**, Malaysia **101**, Thái Lan **84**). Việt Nam mới ở mức **23-58 (TB ~40)** dù thị trường robot trong nước đã đạt **\$112 triệu** (CAGR **12,8-15,8%**).
2. **Khủng hoảng nhân lực & áp lực chi phí lương:** Bắc Ninh ghi nhận nhu cầu vượt **330.000 lao động** (đào tạo nghề mới đáp ứng <1/3), nhiều nhà máy chi thưởng tuyển **3-8 triệu VNĐ/người** gây tình trạng nhảy xưởng (*VnExpress / Báo Bắc Ninh*). Đồng thời, **Nghị định 293/2025/NĐ-CP** tăng lương tối thiểu vùng **+7,2%** từ 01/01/2026.
3. **Nút cổ chai dữ liệu Physical AI:** Thu thập dữ liệu bằng *teleoperation* trên robot thật tốn **\$120-\$340/giờ**, yêu cầu phần cứng \$10k-\$100k+ và phải dừng sản xuất — rào cản bất khả thi với phần lớn doanh nghiệp SME Việt Nam.

[FIGURE:fig2_painpoint_and_roi.png|Hình 1: Khoảng trống mật độ robot công nghiệp Việt Nam theo IFR 2025/2026 (trái) và mô phỏng tổng chi phí, hoàn vốn ROI 12 tháng cho 3 trạm thao tác (phải).]

---

## PHẦN 2: GIÁ TRỊ ĐỀ XUẤT, THỊ TRƯỜNG & HIỆU QUẢ KINH TẾ

### 2.1. Giá trị đề xuất cốt lõi

| Rào cản cũ | Giải pháp V-Mimic Studio | Hiệu quả đo được |
| :--- | :--- | :--- |
| Đầu tư \$10k-\$100k+ thiết bị teleop | **0 USD phần cứng thu thập** (iPhone DroidCam / Webcam / Camera AI) | Tiếp cận tức thì cho mọi nhà máy SME và SI Việt Nam |
| Mất 3-4 tuần dạy 1 mẫu sản phẩm mới | Nhân bản 1 video 15 giây -> **50-150 quỹ đạo sạch** trong vài phút | Giảm thời gian cấu hình từ **4 tuần xuống <1 ngày** |
| Video 2D thiếu ngữ cảnh lực & mẹo nghề | **Think-Aloud tiếng Việt** (`SmartVoice` + `V Swift`) suy trần lực an toàn (N) | Bảo toàn tay nghề thợ Việt, tránh móp vỡ linh kiện |
| Rủi ro lộ IP & vi phạm quyền riêng tư | **Ẩn danh NĐ 13 (`SmartVision`) + Lưu trữ nội địa `VNPT Cloud`** | Đáp ứng kiểm toán bảo mật của nhà máy FDI & cơ quan nhà nước |

### 2.2. Quy mô Thị trường (TAM - SAM - SOM) & Chỉ số ROI

* **TAM (Toàn cầu):** Thị trường Dữ liệu huấn luyện Robot đạt **\$1,31 tỷ (2026)**, tiến tới **\$9,05 tỷ (2035)** với **CAGR 24,5%** (*Emergen Research*); Phần mềm AI cho Robotics đạt **~\$25 tỷ (2026)** (*MarketsandMarkets*).
* **SAM (Việt Nam & ASEAN):** Phân khúc phần mềm dữ liệu, mô phỏng và tự động hóa tinh xảo ước đạt **\$85-\$120 triệu/năm**.
* **SOM (24-36 tháng đầu tại Việt Nam):** Phục vụ **30-50 khách hàng B2B** (SI Robotics, nhà máy phụ trợ Tier-2 và đối tác kho vận VNPT) với gói trung bình \$3.500-\$6.000/tháng -> **\$1,5-\$3,0 triệu ARR (~38-75 tỷ VNĐ/năm)**.
* **Hiệu quả ROI (Doanh nghiệp mẫu 3 trạm):** Chi phí tạo dữ liệu giảm **>95%** (từ ~\$200/giờ xuống **<\$5/giờ** điện toán mô phỏng). So với ~\$130k/năm chi phí cũ (teleop + biến động nhân sự), gói V-Mimic Pro (~\$48k/năm) giúp **tiết kiệm ~\$82.000 (~2,1 tỷ VNĐ/năm)** và **hòa vốn sau 4-5 tháng**.

[FIGURE:fig3_market_tam_sam_som.png|Hình 2: Phân tầng thị trường TAM - SAM - SOM (trái) và dự báo tăng trưởng thị trường Dữ liệu Huấn luyện Robot toàn cầu 2025-2035 với CAGR 24,5% (phải).]

---

## PHẦN 3: TÍNH ĐỔI MỚI SÁNG TẠO & MÔ HÌNH KINH DOANH

### 3.1. So sánh Bối cảnh Cạnh tranh

| Hạng mục | Teleop (ALOHA / VR) | Thiết bị đeo (UMI / Sunday) | Nền tảng Sim nặng (NVIDIA Isaac) | **V-Mimic Studio (Đề xuất)** |
| :--- | :--- | :--- | :--- | :--- |
| **Phần cứng thu dữ liệu** | \$10k-\$100k+ | \$500-\$5k (kẹp/găng chuyên dụng) | Vision Pro + Server GPU | **0 USD (Điện thoại / Camera AI sẵn có)** |
| **Kiểm định vật lý tự động** | Không | Không | Có (cấu hình phức tạp) | **Có (MuJoCo Physics Gate 1-Click)** |
| **Tri thức tiếng Việt** | Không | Không | Không | **Có (VNPT SmartVoice + V Swift)** |
| **Chủ quyền & NĐ 13** | Tự cấu hình | Gửi cloud nước ngoài | Phụ thuộc stack ngoại | **100% VNPT Cloud + Auto-Blur NĐ 13** |
| **Đa robot từ 1 video** | Cố định 1 robot | Khớp 1 loại kẹp | Phức tạp | **Dual-Embodiment: DexArm-22 & Panda/UR5e** |

### 3.2. Ba Lợi thế Đột phá & Mô hình Kinh doanh B2B

1. **Hình học Camera Top-Down Overhead 30 FPS:** Đặt điện thoại quay thẳng đứng từ trên xuống mặt bàn; kích thước tam giác xương bàn tay (`lm[0,5,9,17]`) bất biến khi gập 5 ngón cho phép suy trực tiếp độ cao Z (*tay gần màn hình = cao xa bàn; tay xa màn hình = sát bàn*), tọa độ `(X, Y)` và góc xoay `Wrist Yaw` kèm hiệu chuẩn 2 điểm tức thì.
2. **Tri thức ngầm tiếng Việt (*Think-Aloud*):** Kết hợp `VNPT SmartVoice` + `VNPT V Swift (120B)` chuyển kinh nghiệm truyền miệng của thợ Việt thành kỹ năng nguyên tử song ngữ VLA và giới hạn lực an toàn (Newton).
3. **Vòng lặp Kiểm định & Chẩn đoán Khép kín:** `MuJoCo Physics Gate` lọc sạch mẫu lỗi theo lực tiếp xúc thực (`mj_contactForce`) và điều kiện lắng sau thả tay; `VNPT V Swift Failure Reasoner` tự phân tích nguyên nhân gốc và xuất bản vá tham số JSON.

**Mô hình tạo doanh thu:** (1) **B2B SaaS** trên VNPT Cloud (*Starter* \$1.500/tháng · *Pro Factory* \$4.500/tháng); (2) **Sovereign On-Premise Docker** cho nhà máy FDI (\$30k-\$60k/năm); (3) **Kênh đối tác VNPT & SI** bán kèm Camera AI `VNPT SmartVision` và hạ tầng GPU `VNPT Cloud`.

---

## PHẦN 4: PHƯƠNG PHÁP AI & KẾT QUẢ THỰC NGHIỆM CHẠY THẬT

### 4.1. Chiến lược AI Lai "85% Sẵn Có, 15% Huấn Luyện Nhẹ"

Thay vì dùng lập trình cứng (kém linh hoạt) hay Học tăng cường thuần (cần hàng triệu bước thử-sai nguy hiểm), V-Mimic ứng dụng **Vision-to-Action Imitation Learning kết hợp Agentic VLM**, khai thác tối đa mô hình nền tảng đã chứng minh và chỉ huấn luyện mạng chính sách nhẹ (`ACT` / MLP) hội tụ trong 20-30 phút trên GPU T4:

| Tầng công nghệ | Dịch vụ / Thư viện | Vai trò trong mạch xử lý | Kiểm soát giới hạn kỹ thuật |
| :--- | :--- | :--- | :--- |
| **1. Bảo mật & Camera AI** | **VNPT SmartVision** (OpenCV fallback) | Xóa mờ khuôn mặt, thẻ nhân viên (NĐ 13) & tách vùng bàn thao tác ROI. | Mở rộng vùng đệm 15% chống sót góc nghiêng; cache hộp mặt đạt 30 FPS. |
| **2. Tri thức tiếng Việt** | **VNPT SmartVoice (STT)** | Chuyển lời thuyết minh 3 miền thành văn bản gắn mốc thời gian. | Chuẩn hóa thuật ngữ & trích độ nhạy lực qua `V Swift`. |
| **3. Ngữ nghĩa & Sửa lỗi** | **VNPT LLM `V Swift` (120B)** | Tách kỹ năng nguyên tử song ngữ, trần lực (N) & chẩn đoán mẫu lỗi REJECT. | Khóa cứng JSON bằng **Pydantic Schema** + bước duyệt **HITL**. |
| **4. Đóng gói & QA** | **VNPT LLM `V Flash` (35B)** | Tự sinh metadata chuẩn LeRobot (`info.json`, `tasks.jsonl`) & báo cáo QA/ROI. | Định dạng cấu trúc xác định, độ trễ thấp. |
| **5. Nhận thức 3D 30 FPS** | **MediaPipe Hands Lite + Inverse-Depth** | Đọc 21 khớp 5 ngón, tọa độ `(X, Y, Z)` & `Wrist Yaw` từ góc nhìn Top-Down. | Bất biến độ cao khi nắm tay; hỗ trợ hiệu chuẩn nhanh 2 điểm `Sát bàn`/`Nâng cao`. |
| **6. Mô phỏng Dual-Embodiment** | **MuJoCo (`DexArm-22` & `robosuite`)** | Vận hành song song **Cánh tay 5 ngón 22-DOF** (48 Hz CPU) và **Cobot 2 ngón (`Panda`/`UR5e`)**. | Vật lý tiếp xúc mềm (`condim=4`), DLS IK <0,55 mm; lọc cứng qua Physics Gate. |
| **7. Chuẩn hóa & Policy** | **Hugging Face `LeRobot v2.1` + ACT/MLP** | Đóng gói Parquet + MP4 cho cả **22-DOF** và **7-DOF**; huấn luyện điều khiển vòng kín. | Tái lập 100%, hỗ trợ tinh chỉnh ít mẫu (*few-shot*) khi chuyển sang robot thật. |

**Chiến lược Multi-Embodiment (Shadow Hand 24-DOF · DexArm-22 · Cobots):** Trên cùng một đầu vào 21 khớp tay 3D (`multi_hand_world_landmarks` + bộ lọc thích nghi **One-Euro Filter** + tối ưu **AnyTeleop Keypoint-Vector & DexPilot Sigmoid Pinch Projection** giải trong `9-12 ms`), V-Mimic vừa điều khiển **Bàn tay giống người 24-DOF Shadow Hand CAD chính hãng** (Apache-2.0 từ Google DeepMind + cổ tay 6-DOF + 6 vùng xúc giác `<touch>`) thực thi thao tác tinh xảo vượt xa đóng-mở, vừa hỗ trợ **Cánh tay 5 ngón 22-DOF (`DexArm-22`)** và **>85% dây chuyền SME Việt Nam** dùng kẹp 2 ngón (`Panda`/`UR5e`).

### 4.2. Kết quả Thực nghiệm Toàn Diện Ngay Tại Vòng 1 (0 USD Phần Cứng)

Toàn bộ kết quả dưới đây đo trực tiếp trên MuJoCo (vật lý thật 100%, không dùng khóa ảo; chỉ tính PASS sau khi thả tay, rút cánh tay và chờ vật lắng 0,35 giây):

| Hạng mục kiểm chứng (MuJoCo / robosuite) | Quy mô & Giao thức đo | Kết quả đo thực tế | Giá trị chứng minh |
| :--- | :--- | :--- | :--- |
| **1. `Bimanual Shadow 48-DOF` — Zero-Code Skill Factory** | 30 lượt nhân bản song song đa luồng (`ball_sorting`, Domain Randomization + MimicGen + Savitzky-Golay) | **22/30 PASS (73,3%)** · Điểm **98,4/100** · **1.410 frames `LeRobot v2.1`** (`60-state/52-act/12-tactile`) | Tự quay kỹ năng bất kỳ 0 cần lập trình trước; xuất đúng tên khớp tay thật `lh_*/rh_*` |
| **2. `ShadowHand-24` — 4 Kỹ năng Tinh xảo** | 20 lượt (5 seeds/kỹ năng): `InHandCubeRotate` (124,6°), `ValveDialTurn` (107,2°), `MicroPinchInsert` (12,8mm), `BottleTiltPour` (3/3 bi) | **18/20 PASS (90,0%)** · **OOD 11/12 (91,7%)** · **LeRobot 26-DOF + 6 tactile** | Làm chủ thao tác tiếp xúc tinh xảo trong lòng bàn tay & bền vững nhiễu |
| **3. `DexArm-22` (5 Ngón) — 4 Kỹ năng Công nghiệp** | 20 lượt: `ColorSort` (0,42mm), `KittingPack` (3 hình), `PrecisionStack` (2 tầng), `PushAlign` (đẩy 4 ngón) | **20/20 PASS (100%)** · IK TB **0,46 mm** · OOD **12/12 PASS (100%)** | Khép kín cánh tay 5 ngón 22-DOF + LeRobot (1.134 frames) |
| **4. Cobot Đóng gói (`PickPlaceCan` · Panda)** | 5 lượt gắp lon vượt vách ngăn chia ô (Đề bài 05) | **5/5 PASS (100%)** · Sai số **8,78 mm** · Lực 20,2 N | Trực tiếp giải bài toán đóng gói bán lẻ/kho vận |
| **5. Đa hình thái (`Lift` · Panda & UR5e)** | 10 lượt trên 2 hãng robot (gồm 2 mẫu stress-test cài lỗi) | **8/10 PASS (80%)** · Chặn sạch **2/2 lỗi** + V Swift patch | 1 quy trình xuất đa hãng; Physics Gate hoạt động thật |
| **6. Ablation Vòng kín (12 bố cục Unseen)** | Common Random Numbers: 2 mẫu gốc vs. 25 mẫu chưa lọc vs. V-Mimic | **0,0%** -> **41,7%** -> **91,7% (Q-Score 95,8%)** | Chứng minh Physics Gate đóng góp **+50,0%** hiệu năng học |
| **7. Policy OOD Suite (40 tập Unseen T0-T3)** | T0 chuẩn (80%), T1 ma sát -25% (70%), T2 nhiễu 3mm (100%), T3 kết hợp (80%) | **33/40 PASS (82,5%)** · Stage Q-Score **88,75%** | Mạng neural bền vững trước điều kiện trơn trượt & nhiễu |

[FIGURE:plate_01_shadow_hand_cad_blueprint.png|Hình 3: Bản vẽ CAD cơ khí thật từ tệp STL của Shadow Dexterous Hand E3M5 trong MuJoCo (4 góc nhìn: Lòng bàn tay 6 vùng xúc giác, Cơ khí sau 20 động cơ cáp gân, Kẹp DexPilot 12,8 mm và Bàn thao tác 2 tay cố định 48-DOF).]

[FIGURE:plate_03_palm_flip_and_phalanx_proof.png|Hình 4: Kiểm chứng vật lý thật khả năng nhận diện & xoay đủ ±180 độ Tay Ngửa (0°) <-> Tay Nghiêng (90°) <-> Tay Úp (180°) trên cả Front Cam lẫn Top-Down Cam, cùng tách bạch khớp đốt gốc MCP (90/0/0) và đốt giữa PIP (5/90/70).]

[FIGURE:fig4_ablation_and_metrics.png|Hình 5: Thực nghiệm Ablation vòng kín 12 bố cục Unseen (trái) và Kiểm chứng Đa hình thái gồm Shadow Hand 24-DOF (90% & OOD 91,7%), DexArm-22 (100%) và Cobots (phải).]

---

## PHẦN 5: THIẾT KẾ HỆ THỐNG, KIẾN TRÚC & PHẠM VI MVP VÒNG 2

### 5.1. Luồng Nghiệp vụ trên Real-Time Web Studio v8.0 (`src/studio_server.py`)

Giao diện sản xuất FastAPI tinh gọn còn **3 tab cốt lõi** (`Studio Capture` · `Thư viện Simulation` · `Báo cáo & Benchmarks`), hỗ trợ **Webcam Trình duyệt qua WebSocket (`/ws/camera`)** lẫn Camera cục bộ, và chạy **Always-On 3D Digital Twin** (30 FPS Live / 20 Hz Preview, xoay 3D Orbit trực tiếp bằng chuột) qua quy trình Zero-Code 3 bước: (1) **Chọn Tay & Map 3D tức thì** (`2 Tay Shadow 48-DOF` trượt mượt trên ray bàn hoặc `2 Tay vươn gắp`, hỗ trợ xoay **Tay Ngửa↔Úp đủ ±180°** trên cả Front & Top-Down; **5 Map vật lý thật**: *Sắp xếp bóng, Đóng bộ, Van & Nút, Rót mẫu Lab, Bàn tự do* + ẩn danh BlazeFace NĐ 13); (2) **Record Tự Do & AI Skill Factory** (hợp nhất giải phẫu 2D+3D thời gian thực 1.0×, tự suy luận mục tiêu kèm `VNPT V Swift`, nhân bản song song 30/100/300 lượt qua MuJoCo Physics Gate); (3) **Thư viện Simulation & Xuất Chuẩn Thị Trường** phát Video HD lượt đạt điểm cao nhất, tải 1-click **`LeRobotDataset v2.1 (.zip)`** mang tên khớp chuẩn `Shadow E3M5` (`lh_*/rh_*` + bảng ánh xạ sang `Inspire RH56DFX/Unitree G1` & `LEAP Hand`) và copy lệnh huấn luyện `lerobot-train`.

### 5.2. Cơ chế Hoạt động 5 Tầng & 5 Bản đồ Công nghiệp 3D

[FIGURE:plate_02_video_to_motion_mechanism.png|Hình 6: Cơ chế hoạt động 5 tầng khép kín từ 1 video tay người (0 USD) qua khung tọa độ SO(3) & Phalanx IK, mô phỏng MuJoCo 48-DOF, nhân bản x300 & Physics Gate tới gói dữ liệu LeRobotDataset v2.1.]

[FIGURE:plate_04_bimanual_5maps_industrial.png|Hình 7: Bàn thao tác 2 tay cố định 48-DOF và 5 bản đồ tác vụ công nghiệp 3D (Sắp xếp bóng, Đóng bộ linh kiện, Bảng van & nút bấm, Rót mẫu thí nghiệm Lab, Bàn tự do).]

### 5.3. Phạm vi MVP Vòng 2 (*Hack It Up*: 29/12 - 02/01/2027)

Đội đã hoàn thiện trước **~95% phần lõi kỹ thuật ngay ở Vòng 1** (14 mô-đun Python, Bimanual Shadow Hand 48-DOF CAD Apache-2.0, phân biệt Tay Ngửa↔Úp 180°, Zero-Code Skill Factory, Web Studio 3 tab Always-On 3D + Browser Webcam WebSocket, `Dockerfile` + `render.yaml` + Colab Launcher, bộ kiểm thử `pytest` **20/20 PASS**, Showcase Obsidian **15 video** và Video PoC 1080p):

* **Cam kết hoàn thành 100% trong Vòng 2 (In-Scope):** (1) Cắm **Live 100% API Key chính thức của BTC** cho 4 dịch vụ VNPT AI qua `VNPTAIAdapter`; (2) Mở rộng lô `LeRobotDataset v2.1` lên **100 episodes** và huấn luyện đầy đủ mạng **`ACT` Policy** trên ảnh camera bằng GPU T4 (Colab / VNPT Cloud); (3) Kiểm thử toàn trình E2E 10 lượt 0 lỗi và đóng gói Docker bàn giao sớm trước 02/01/2027.
* **Lộ trình sau cuộc thi (Out-of-Scope MVP):** Mô phỏng vật liệu mềm biến dạng (`flexcomp` vải/dây cáp) và triển khai Sim-to-Real thực địa trên bàn tay mở **LEAP Hand** / cánh tay **SO-101** tại đối tác KCN Bắc Ninh/Bình Dương.

---

## PHẦN 6: TÍNH KHẢ THI DỮ LIỆU, QUẢN TRỊ RỦI RO & ĐỘI NGŨ

### 6.1. Tính khả thi dữ liệu & Quản trị rủi ro

Video đầu vào do đội tự quay sạch 100% bản quyền; tài sản mô phỏng dùng chuẩn mã nguồn mở hợp lệ (`Shadow Hand` & `MuJoCo` Apache 2.0, `robosuite` MIT). Các rủi ro trọng yếu được khóa cứng bằng kỹ thuật:

| Rủi ro trọng yếu | Mức độ | Cơ chế kiểm soát tích hợp sẵn |
| :--- | :--- | :--- |
| **Vi phạm NĐ 13/2023 & lộ IP nhà máy** | Cao | Tự xóa mờ mặt/thẻ tại tầng Ingress (`VNPT SmartVision`); 100% dữ liệu đặt nội địa trên `VNPT Cloud` / On-Premise. |
| **Quỹ đạo lỗi gây va chạm nguy hiểm** | Cao | **MuJoCo Physics Gate** + **OOD Gauntlet** đo lực thực (`mj_contactForce` & 6 cảm biến `<touch>`) và vị trí lắng sau thả tay; cách ly 100% mẫu lỗi. |
| **Ảo giác AI khi gắn nhãn kỹ năng/lực** | Trung bình | Khóa cứng đầu ra JSON qua **Pydantic Schema** (biên lực 1-60 N) + bước duyệt bắt buộc **HITL**. |
| **Khoảng cách Sim-to-Real & gián đoạn mạng** | Cao | Domain Randomization + chuẩn `LeRobot v2.1` hỗ trợ tinh chỉnh ít mẫu (5-10 mẫu thật); `VNPTAIAdapter` có fallback an toàn. |

### 6.2. Năng lực Đội ngũ Thực thi

| Vai trò | Thành viên | Trách nhiệm cốt lõi |
| :--- | :--- | :--- |
| **1. Product & Business (Lead)** | `[Điền họ tên - MSSV]` | Thị trường, mô hình B2B, ROI, Proposal & Pitching. |
| **2. Kỹ sư AI & VNPT API** | `[Điền họ tên - MSSV]` | Tích hợp 4 dịch vụ VNPT AI (`VNPTAIAdapter`), NĐ 13 & Think-Aloud. |
| **3. Kỹ sư Robotics & MuJoCo** | `[Điền họ tên - MSSV]` | `ShadowHand-24` (DexPilot IK), `DexArm-22`, đa robot `Panda/UR5e`, Physics Gate & LeRobot. |
| **4. Kỹ sư Web Studio & Media** | `[Điền họ tên - MSSV]` | Real-Time Studio 30 FPS (FastAPI), Website Showcase, 12 Slide & Video PoC 1080p. |

[QR:qr_showcase_bw.png|Quét mã QR để mở V-Mimic Interactive Showcase Portal kèm 14 Video PoC MuJoCo (gồm Shadow Hand 24-DOF 360° & 4 kỹ năng tinh xảo + DexArm-22) và Máy tính ROI.]
