# HỒ SƠ ĐỀ XUẤT Ý TƯỞNG — VÒNG 1 (HEAT IT UP)
# VNPT AI HACKATHON 2026: "SOVEREIGN INTELLIGENCE, NOW!"

> **Đường đua:** Track 1 — *The Dreamer* | **Đề bài:** Số 05 — **Physical AI** (Robot AI, Camera AI, Tối ưu vận hành)
> **Sản phẩm:** **V-Mimic Studio** — *Nhà Máy Dữ Liệu Physical AI Có Chủ Quyền: Biến Video Tay Người & Lời Nói Thành Dữ Liệu Robot AI Tự Sửa Sai*
> **Đội thi:** `[ĐIỀN TÊN ĐỘI]` (Trưởng nhóm: `[Họ tên - SĐT - Email]` | Thành viên: `[3-5 sinh viên]`)
> **Showcase & Video PoC:** `[ĐIỀN LINK GITHUB PAGES / NETLIFY]` | **Ngày hoàn thiện:** `24-26/12/2026`

---

## TÓM TẮT ĐIỀU HÀNH (EXECUTIVE SUMMARY)

Sản xuất tinh xảo và hậu cần bán lẻ tại Việt Nam năm 2026 đối mặt nghịch lý tự động hóa: Bắc Ninh thiếu vượt **330.000 lao động** và lương tối thiểu vùng tăng **+7,2%** (NĐ 293/2025/NĐ-CP), nhưng thao tác lắp ráp, phân loại và đóng gói vẫn làm thủ công vì robot lập trình cứng khó đổi mẫu, còn *teleoperation* tốn **\$120-\$340/giờ** và đòi hỏi robot thật.

**V-Mimic Studio (v9.0)** là **Nhà máy Dữ liệu Physical AI có chủ quyền đầu tiên tại Việt Nam** (0 USD phần cứng thu thập), kết hợp 4 dịch vụ lõi **VNPT AI** (`SmartVision`, `SmartVoice`, `V Swift`, `V Flash` trên `VNPT Cloud`) với nhận thức **Camera Top-Down & Front 30 FPS (±180° Tay Ngửa↔Úp)**, mô phỏng **MuJoCo**, **AI Tự Sửa Sai bằng lời nói**, **Kho Kinh Nghiệm (`Experience Vault`)** và chuẩn **Hugging Face `LeRobotDataset v2.1`**:

1. **Ẩn danh Nghị định 13/2023/NĐ-CP** ngay đầu vào (`VNPT SmartVision`) và thu lời nói tiếng Việt live (`Web Speech vi-VN` + `VNPT SmartVoice`).
2. **Kiến trúc 2 Vòng Lặp Tự Học (*Talk · Show · Heal · Remember · Recall*):** `VNPT V Swift` phân giải mục đích từ lời nói → tự sửa quỹ đạo sai lệch CV/độ sâu webcam mà vẫn giữ phong cách tay người → nhân bản song song (`piecewise MimicGen`) & lọc qua **MuJoCo Physics Gate** + **5-Axis AI Critic (`V Flash`)** → lưu **Quỹ Đạo Vàng** và nhận diện tự động **`< 2 ms/frame` (`LiveSkillRecognizer`)**.
3. **Đa hình thái chuẩn thị trường:** Xuất `LeRobot v2.1` cho cả bàn tay 5 ngón thương mại (`Shadow Hand E3M5 48/24-DOF`, `Inspire`, `LEAP Hand`, `DexArm-22`) lẫn Cobot 2 ngón (`Panda`, `UR5e`), **giảm >95% chi phí tạo dữ liệu**.

**Chứng minh thực thi Vòng 1 (`v9.0` · `21/21 pytest PASS`):** (1) **Ablation Tự Sửa Sai `v9.0`:** *Say Hi* (CV lỗi 57° ngón & 54° cổ tay) từ **`0/12 (0%)` → `20/20 PASS (100% · 94,3đ)`**, Recall **`94,0%` (`0` nhận nhầm)**; *Gắp bóng đỏ* (lệch độ sâu 5,5 cm) từ **`0/12 (0% · 12,3 cm)` → `13/20 PASS (65% DR · 86,1đ · cách tâm 1,1 cm)`**. (2) **Bimanual Shadow 48-DOF Zero-Code:** **`22/30 PASS (73,3%) · 98,4/100 · 1.410 frames`**. (3) **Shadow-24:** **`18/20 PASS (90%) · OOD 11/12 (91,7%)`**. (4) **DexArm-22:** **`20/20 PASS · OOD 12/12`**. (5) **PickPlaceCan:** **`5/5 PASS`**. (6) **Ablation Vòng kín:** **`0,0% → 91,7% Unseen`**; **OOD Policy:** **`82,5% (33/40)`**.

**English Executive Summary:** *V-Mimic Studio (v9.0) is Vietnam's first sovereign, zero-hardware Physical AI Data Factory uniting VNPT AI (`SmartVision` Decree 13, `SmartVoice`, `V Swift`, `V Flash` on `VNPT Cloud`), 1.0x 2D+3D Phalanx Retargeting (`±180°` palm flip, `30 FPS`), `MuJoCo`, and Hugging Face `LeRobotDataset v2.1`. Its **2-Loop Talk · Show · Heal · Remember · Recall** engine grounds live Vietnamese speech via `V Swift` to repair broken webcam demos while preserving human style, multiplies rollouts via piecewise MimicGen + a 5-axis `V Flash` critic, and stores Golden Trajectories in a persistent **Experience Vault** with **`< 2 ms` Live Recall** (`0` false positives) plus EMA webcam calibration. Verified Round 1 results (`21/21 pytest PASS`): **Say Hi Repair `0% → 100%` (`94.3/100`, Recall `94.0%`)**, **5-Finger Ball Sorting Repair `0% → 65%` harsh DR (`1.1 cm` dead-center)**, **Bimanual 48-DOF Zero-Code `22/30 PASS` (`98.4/100`)**, **Shadow-24 `18/20` (`91.7% OOD`)**, **DexArm-22 `20/20`**, **PickPlaceCan `5/5`**, and closed-loop unseen policy **`0.0% → 91.7%`**—slashing robot data cost by >95%.*

---

## PHẦN 1: TÍNH PHÙ HỢP ĐỀ BÀI & XÁC THỰC VẤN ĐỀ

### 1.1. Bám sát Đề bài 05 & Chủ đề *"Sovereign Intelligence, NOW!"*

* **Đúng trọng tâm Physical AI (Đề bài 05):** Biến hạ tầng **Camera AI** sẵn có thành nhà máy tạo dữ liệu huấn luyện có kiểm định và tự sửa sai cho **Robot AI**, gỡ nút thắt triển khai tự động hóa linh hoạt.
* **Chiến lược "Một Lõi Công Nghệ - Hai Miền Ứng Dụng":**
  * **Miền 1 — Sản xuất tinh xảo (High-Mix):** Lắp ráp linh kiện, đóng bộ kit, vặn van, xếp chồng và căn chỉnh tại các KCN Bắc Ninh, Hải Phòng, Bình Dương.
  * **Miền 2 — Bán lẻ, Kho vận & Dịch vụ (Hệ sinh thái VNPT):** Áp dụng lõi *Phân loại - Đóng gói chia ngăn* (`ColorSort`, `PickPlaceCan`) vào kho micro-fulfillment, bưu kiện và điểm dịch vụ dùng **VNPT SmartVision**.
* **Tính cấp thiết của Chủ quyền dữ liệu:** Video dây chuyền nhà máy chứa bí mật công nghệ (IP) và hình ảnh công nhân thuộc **Nghị định 13/2023/NĐ-CP** — không thể gửi ra nền tảng nước ngoài. Toàn bộ xử lý và lưu trữ đặt nội địa trên **VNPT AI & VNPT Cloud**.

### 1.2. Đối tượng Khách hàng & Người dùng cuối

| Phân khúc | Đối tượng cụ thể | Nỗi đau hiện tại | Giá trị V-Mimic mang lại |
| :--- | :--- | :--- | :--- |
| **Khách hàng B2B #1** | Đơn vị tích hợp Robotics (SI) & Nhà máy điện tử/phụ trợ Tier-1/2 | Mất 3-4 tuần lập trình lại mỗi lần đổi mẫu; thiếu kỹ sư Robotics. | Rút ngắn dạy kỹ năng mới xuống **<1 ngày**, không dừng dây chuyền. |
| **Khách hàng B2B #2** | Chuỗi bán lẻ, kho micro-fulfillment, bưu chính hệ sinh thái VNPT | Nhân sự đóng gói biến động ~20%/năm; hàng đa kích cỡ. | Tận dụng Camera AI sẵn có tự động hóa ô chia chọn, đóng gói. |
| **Người dùng cuối #1** | Tổ trưởng / Công nhân lành nghề | Giỏi mẹo thủ công nhưng không biết lập trình hay dùng VR. | Làm mẫu tự nhiên 15-30 giây, nói tiếng Việt; AI tự sửa lệch camera. |
| **Người dùng cuối #2** | Kỹ sư tự động hóa / Kỹ sư AI | Lo dữ liệu rác, va chạm phần cứng và thiếu chuẩn định dạng. | Duyệt HITL, lọc 100% mẫu lỗi qua Physics Gate, tải `LeRobot v2.1`. |

### 1.3. Xác thực Vấn đề Bằng Số liệu Thực tế 2025-2026

1. **Khoảng trống mật độ robot (IFR World Robotics 2025/2026):** Mật độ trung bình toàn cầu đạt **152 robot/10.000 công nhân** (Hàn Quốc **1.066**, Singapore **873**, Trung Quốc **193**, Malaysia **101**, Thái Lan **84**). Việt Nam mới ở mức **23-58 (TB ~40)** dù thị trường robot nội địa đạt **\$112 triệu** (CAGR **12,8-15,8%**).
2. **Khủng hoảng nhân lực & chi phí lương:** Bắc Ninh thiếu vượt **330.000 lao động** (đào tạo nghề đáp ứng <1/3), nhiều nhà máy chi thưởng tuyển **3-8 triệu VNĐ/người** (*VnExpress / Báo Bắc Ninh*). Đồng thời, **Nghị định 293/2025/NĐ-CP** tăng lương tối thiểu vùng **+7,2%** từ 01/01/2026.
3. **Nút cổ chai dữ liệu Physical AI:** Thu dữ liệu bằng *teleoperation* trên robot thật tốn **\$120-\$340/giờ**, đòi phần cứng \$10k-\$100k+ và phải dừng sản xuất — vượt khả năng chi trả của đa số SME Việt Nam.

[FIGURE:fig2_painpoint_and_roi.png|Hình 1: Khoảng trống mật độ robot công nghiệp Việt Nam theo IFR 2025/2026 (trái) và mô phỏng chi phí, hoàn vốn ROI 12 tháng cho 3 trạm thao tác (phải).]

---

## PHẦN 2: GIÁ TRỊ ĐỀ XUẤT, THỊ TRƯỜNG & HIỆU QUẢ KINH TẾ

### 2.1. Giá trị đề xuất cốt lõi

| Rào cản cũ | Giải pháp V-Mimic Studio | Hiệu quả đo được |
| :--- | :--- | :--- |
| Đầu tư \$10k-\$100k+ thiết bị teleop | **0 USD phần cứng thu dữ liệu** (Webcam / iPhone DroidCam / Camera AI) | Tiếp cận tức thì cho mọi SME & SI Việt Nam |
| Webcam rẻ tiền lệch ngón & độ sâu | **AI Tự Sửa Sai bằng lời nói (`v9.0`) + Experience Vault Recall `< 2 ms`** | *Say Hi* `57°→8°` (`100%`), *Bóng đỏ* cách tâm `1,1 cm` |
| Mất 3-4 tuần dạy 1 mẫu mới | Nhân bản 1 video -> **30-300 quỹ đạo sạch** trong vài phút | Rút cấu hình từ **4 tuần xuống <1 ngày** |
| Rủi ro lộ IP & vi phạm NĐ 13 | **Ẩn danh `SmartVision` + Lưu trữ nội địa `VNPT Cloud`** | Đáp ứng kiểm toán nhà máy FDI & nhà nước |

### 2.2. Quy mô Thị trường (TAM - SAM - SOM) & Chỉ số ROI

* **TAM (Toàn cầu):** Dữ liệu huấn luyện Robot đạt **\$1,31 tỷ (2026)**, tiến tới **\$9,05 tỷ (2035)** với **CAGR 24,5%** (*Emergen Research*); Phần mềm AI cho Robotics đạt **~\$25 tỷ (2026)** (*MarketsandMarkets*).
* **SAM (Việt Nam & ASEAN):** Phần mềm dữ liệu, mô phỏng và tự động hóa tinh xảo ước đạt **\$85-\$120 triệu/năm**.
* **SOM (24-36 tháng đầu tại Việt Nam):** Phục vụ **30-50 khách hàng B2B** (SI Robotics, Tier-2, kho vận VNPT) gói \$3.500-\$6.000/tháng -> **\$1,5-\$3,0 triệu ARR (~38-75 tỷ VNĐ/năm)**.
* **Hiệu quả ROI (3 trạm mẫu):** Chi phí tạo dữ liệu giảm **>95%** (~\$200/giờ -> **<\$5/giờ** mô phỏng). So với ~\$130k/năm cũ, gói V-Mimic Pro (~\$48k/năm) giúp **tiết kiệm ~\$82.000 (~2,1 tỷ VNĐ/năm)**, **hòa vốn sau 4-5 tháng**.

[FIGURE:fig3_market_tam_sam_som.png|Hình 2: Phân tầng thị trường TAM - SAM - SOM (trái) và dự báo tăng trưởng thị trường Dữ liệu Huấn luyện Robot toàn cầu 2025-2035 với CAGR 24,5% (phải).]

---

## PHẦN 3: TÍNH ĐỔI MỚI SÁNG TẠO & MÔ HÌNH KINH DOANH

### 3.1. So sánh Bối cảnh Cạnh tranh

| Hạng mục | Teleop (ALOHA / VR) | Thiết bị đeo (UMI / Sunday) | Nền tảng Sim (NVIDIA Isaac) | **V-Mimic Studio (v9.0)** |
| :--- | :--- | :--- | :--- | :--- |
| **Phần cứng thu dữ liệu** | \$10k-\$100k+ | \$500-\$5k | Vision Pro + Server GPU | **0 USD (Camera sẵn có)** |
| **Kiểm định Physics Gate** | Không | Không | Cấu hình phức tạp | **Có (1-Click MuJoCo Gate)** |
| **Lời nói Việt & Tự sửa sai** | Không | Không | Không | **Có (`SmartVoice` + Repair + Recall)** |
| **Chủ quyền & NĐ 13** | Tự cấu hình | Cloud nước ngoài | Phụ thuộc stack ngoại | **100% VNPT Cloud + Auto-Blur** |
| **Đa robot từ 1 video** | Cố định 1 robot | 1 loại kẹp | Phức tạp | **`Shadow 48/24`, `DexArm-22`, `Panda/UR5e`** |

### 3.2. Ba Lợi thế Đột phá & Mô hình Kinh doanh B2B

1. **Bắt chuyển động ±180° & 2D+3D Phalanx Fusion (30 FPS):** Xoay trơn tru **Tay Ngửa (`0°`) ↔ Nghiêng (`90°`) ↔ Tay Úp (`180°`)** trên cả Front Cam lẫn Top-Down Cam (kích thước tam giác xương bàn tay suy độ cao Z bất biến khi gập 5 ngón); nắm hết biên độ chỉ trong **128 ms**.
2. **2 Vòng lặp Tự Sửa Sai & Tự Học bằng Tiếng Việt (*Talk · Show · Heal · Remember · Recall*):** `VNPT SmartVoice` + `V Swift (120B)` hiểu mục đích thật (*emote* lẫn thao tác vật lý), sửa lỗi webcam bảo toàn phong cách (kể cả **Thumb-Backstop-First** gắp 5 ngón vượt thành rổ `4,6 cm`), rồi lưu **Quỹ Đạo Vàng** vào **Experience Vault** kèm hiệu chỉnh EMA `global_cv_bias` để lần sau **tự nhận diện `< 2 ms`**.
3. **Kiểm định Vật lý & 5-Axis AI Critic:** `MuJoCo Physics Gate` đo lực thực (`mj_contactForce`, `12` cảm biến xúc giác); `V Flash (35B)` chấm 5 trục chọn Best-of-N và `V Swift` chẩn đoán lỗi.

**Doanh thu B2B:** (1) **SaaS VNPT Cloud** (*Starter* \$1.500/tháng · *Pro Factory* \$4.500/tháng); (2) **On-Premise Docker** cho FDI (\$30k-\$60k/năm); (3) **Kênh VNPT & SI** bán kèm `SmartVision` và GPU `VNPT Cloud`.

---

## PHẦN 4: PHƯƠNG PHÁP AI & KẾT QUẢ THỰC NGHIỆM CHẠY THẬT

### 4.1. Chiến lược AI Lai "85% Sẵn Có, 15% Huấn Luyện Nhẹ"

V-Mimic ứng dụng **Vision-to-Action Imitation Learning kết hợp Agentic VLM**, khai thác tối đa mô hình nền tảng đã kiểm chứng và chỉ huấn luyện policy nhẹ (`ACT` / MLP) hội tụ 20-30 phút trên GPU T4:

| Tầng công nghệ | Dịch vụ / Mô-đun | Vai trò trong mạch xử lý | Kiểm soát giới hạn kỹ thuật |
| :--- | :--- | :--- | :--- |
| **1. Bảo mật Camera** | **VNPT SmartVision** (BlazeFace fallback) | Xóa mờ mặt, thẻ nhân viên (NĐ 13) & tách ROI bàn. | Đệm biên 15%; cache hộp mặt giữ 30 FPS. |
| **2. Nghe tiếng Việt** | **VNPT SmartVoice** (`Web Speech vi-VN`) | Ghi lời nói live khi quay để hiểu mục đích & mẹo lực. | Dẫn đường **Voice-Guided Repair (`v9.0`)**. |
| **3. Ý định & Sửa sai** | **VNPT `V Swift` (120B) + `14_voice_intent_repair.py`** | Ground `VoiceIntentSpec`, sửa sai bảo toàn phong cách & chẩn đoán lỗi. | Khóa JSON **Pydantic** + duyệt **HITL**; so sánh Trước/Sau. |
| **4. Critic & Đóng gói** | **VNPT `V Flash` (35B)** | **5-Axis AI Critic** chọn Best-of-N; sinh metadata LeRobot & QA. | Cấu trúc xác định; kèm `meta/voice_intent.json`. |
| **5. Nhận thức & Kho** | **MediaPipe 2D+3D + `15_experience_vault.py`** | 21 khớp 2 tay, xoay **±180°**, **EMA `global_cv_bias`** & **Recall `< 2 ms`**. | Hysteresis 5 khung hình; **0 nhận nhầm** tay tĩnh. |
| **6. Mô phỏng Vật lý** | **MuJoCo (`Shadow 48/24`, `DexArm-22`, `robosuite`)** | 5 Map 3D, **piecewise MimicGen** (`w=1.0→0.0`), 12 xúc giác `<touch>`. | Tiếp xúc mềm `condim=4`; lọc cứng Physics Gate. |
| **7. Chuẩn hóa Policy** | **`LeRobot v2.1` + ACT/MLP** | Đóng gói Parquet + MP4 tên khớp thật `lh_*/rh_*`. | Tái lập 100%; hỗ trợ tinh chỉnh ít mẫu thật. |

**Multi-Embodiment:** Từ cùng luồng 21 khớp tay 3D (`One-Euro Filter` + **AnyTeleop & DexPilot IK**), hệ thống điều khiển **Bimanual Shadow Hand E3M5 48-DOF / 24-DOF** (CAD STL Apache-2.0 DeepMind), **DexArm-22**, lẫn **Cobot 2 ngón (`Panda`/`UR5e`)** phục vụ >85% dây chuyền SME Việt Nam.

### 4.2. Kết quả Thực nghiệm Toàn Diện Ngay Tại Vòng 1 (0 USD Phần Cứng)

Toàn bộ kết quả đo trực tiếp trên MuJoCo (vật lý thật 100%; chỉ tính PASS sau khi thả tay, rút cánh tay và chờ vật lắng 0,35s):

| Hạng mục kiểm chứng | Quy mô & Giao thức đo | Kết quả đo thực tế | Giá trị chứng minh |
| :--- | :--- | :--- | :--- |
| **1. `v9.0` Voice-Guided Repair & Recall** | *Say Hi* (lỗi CV 57° ngón, 54° cổ tay) & *Gắp bóng đỏ* (lệch 5,5 cm, DR gắt ±2,6 cm XY, ±20% ma sát) | **Say Hi: `0%→100% (20/20 · 94,3đ)`**, **`57°→8°`**, Recall **`94,0%` (0 FP)**.<br/>**Bóng đỏ: `0%→65% (13/20 · 86,1đ)`**, cách tâm **`1,1 cm`**, EMA 2 mẫu. | Tự chữa lành video webcam lỗi & tự thông minh hơn qua từng lần dạy |
| **2. `Bimanual Shadow 48-DOF` Zero-Code** | 30 lượt song song (`ball_sorting`, MimicGen + Savitzky-Golay) | **`22/30 PASS (73,3%)`** · **`98,4/100`** · **`1.410 frames`** (`lh_*/rh_*`) | Quay tự do 0 code; xuất thẳng tên khớp thương mại |
| **3. `ShadowHand-24` Tinh xảo** | 20 lượt 4 kỹ năng (*Cube, Valve, Pinch, Pour*) + OOD | **`18/20 PASS (90,0%)`** · **OOD `11/12 (91,7%)`** · 6 xúc giác | Làm chủ thao tác khéo léo trong lòng bàn tay |
| **4. `DexArm-22` Công nghiệp** | 20 lượt 4 kỹ năng (*ColorSort, Kitting, Stack, Push*) + OOD | **`20/20 PASS (100%)`** · IK **`0,46 mm`** · **OOD `12/12`** | Khép kín cánh tay 5 ngón (`1.134 frames`) |
| **5. Cobot Đóng gói (`PickPlaceCan`)** | 5 lượt gắp lon vượt vách ngăn (Panda) | **`5/5 PASS (100%)`** · Sai số **`8,78 mm`** · `20,2 N` | Giải trực tiếp bài toán bán lẻ/kho vận |
| **6. Đa hình thái (`Lift` Panda/UR5e)** | 10 lượt 2 hãng (gồm 2 mẫu stress-test cài lỗi) | **`8/10 PASS (80%)`** · Chặn sạch **`2/2 lỗi`** + V Swift patch | 1 video đa hãng; Physics Gate thật |
| **7. Ablation Vòng kín (12 Unseen)** | 2 mẫu gốc vs. 25 mẫu chưa lọc vs. V-Mimic | **`0,0%` → `41,7%` → `91,7% (Q-Score 95,8%)`** | Physics Gate đóng góp **`+50,0%`** hiệu năng |
| **8. Policy OOD (40 tập T0-T3)** | Vị trí mới, ma sát -25%, nhiễu 3mm, kết hợp | **`33/40 PASS (82,5%)`** · Stage Q-Score **`88,75%`** | Mạng neural bền vững ngoài điều kiện lý tưởng |

[FIGURE:plate_01_shadow_hand_cad_blueprint.png|Hình 3: Bản vẽ CAD cơ khí thật từ tệp STL của Shadow Dexterous Hand E3M5 trong MuJoCo (4 góc nhìn: 6 vùng xúc giác, 20 động cơ cáp gân, kẹp DexPilot 12,8 mm và Bàn thao tác 2 tay 48-DOF).]

[FIGURE:plate_03_palm_flip_and_phalanx_proof.png|Hình 4: Kiểm chứng vật lý thật xoay đủ ±180 độ Tay Ngửa (0°) <-> Tay Nghiêng (90°) <-> Tay Úp (180°) trên cả Front Cam lẫn Top-Down Cam, cùng tách bạch khớp MCP (90/0/0) và PIP (5/90/70).]

[FIGURE:fig4_ablation_and_metrics.png|Hình 5: Thực nghiệm Ablation vòng kín 12 bố cục Unseen (trái) và Kiểm chứng Đa hình thái gồm Shadow-24 (90% & OOD 91,7%), DexArm-22 (100%) và Cobots (phải).]

---

## PHẦN 5: THIẾT KẾ HỆ THỐNG, KIẾN TRÚC & PHẠM VI MVP VÒNG 2

### 5.1. Luồng Nghiệp vụ trên Real-Time Web Studio `v9.0` (`src/studio_server.py`)

Giao diện **Obsidian Minimalist** FastAPI tinh gọn **3 tab** (`Studio Capture` · `Thư viện Simulation` · `Báo cáo & Benchmarks`), hỗ trợ **Webcam Trình duyệt WebSocket (`/ws/camera`)**, **Mic tiếng Việt live (`vi-VN`)**, **Always-On 3D Digital Twin** (30 FPS Live / 20 Hz Preview, xoay Orbit bằng chuột) qua luồng Zero-Code: (1) **Chọn Tay, Map 3D & Nói mục đích** (`2 Tay 48-DOF` / `1 Tay 24-DOF`, **±180° Ngửa↔Úp**, **5 Map**: *Sắp xếp bóng, Đóng bộ, Van & Nút, Rót mẫu Lab, Bàn tự do*, ẩn danh BlazeFace NĐ 13 + 4 chip câu mẫu); (2) **Record → AI Sửa Sai → Nhân Bản** (`V Swift` ground ý định, `14_voice_intent_repair.py` sửa sai, nhân bản 30-300 lượt qua `piecewise MimicGen` + `V Flash` 5-Axis Critic); (3) **Kho Kinh Nghiệm & Thư viện Simulation** bật badge **`RECALL ĐÃ HỌC` (`< 2 ms`)**, công tắc xem video **Sau AI Sửa / Trước Sửa**, tải **`LeRobot v2.1 (.zip)`** mang tên khớp `lh_*/rh_*` kèm `meta/voice_intent.json`.

### 5.2. Cơ chế Hoạt động 5 Tầng & 5 Bản đồ Công nghiệp 3D

[FIGURE:plate_02_video_to_motion_mechanism.png|Hình 6: Cơ chế 5 tầng khép kín từ 1 video tay người (0 USD) qua khung SO(3) & Phalanx IK, mô phỏng MuJoCo 48-DOF, nhân bản ×300 & Physics Gate tới LeRobotDataset v2.1.]

[FIGURE:plate_04_bimanual_5maps_industrial.png|Hình 7: Bàn thao tác 2 tay cố định 48-DOF và 5 bản đồ công nghiệp 3D (Sắp xếp bóng, Đóng bộ, Bảng van & nút bấm, Rót mẫu Lab, Bàn tự do).]

### 5.3. Phạm vi MVP Vòng 2 (*Hack It Up*: 29/12 - 02/01/2027)

Đội đã hoàn thiện **~98% lõi kỹ thuật ngay ở Vòng 1** (**15 mô-đun Python**, `Shadow 48-DOF` ±180° Ngửa↔Úp, **Voice-Guided AI Repair & Experience Vault `v9.0`**, Web Studio Obsidian + Mic live + `/ws/camera`, `Dockerfile` + `render.yaml` + Colab, **`21/21 pytest PASS`**, Website Vercel **15+ video & 4 video đồ họa 3D** và **Video PoC Full HD 1080p 8 hồi `95,3s`**):

* **Cam kết Vòng 2 (In-Scope):** (1) Cắm **Live 100% API Key BTC** cho 4 dịch vụ VNPT AI qua `VNPTAIAdapter`; (2) Mở rộng `LeRobot v2.1` lên **100 episodes** và huấn luyện mạng **`ACT` Policy** trên GPU T4 (Colab / VNPT Cloud); (3) Kiểm thử E2E 10 lượt 0 lỗi và đóng gói Docker nộp sớm trước 02/01/2027.
* **Sau cuộc thi (Out-of-Scope):** Vật liệu mềm (`flexcomp`) và triển khai Sim-to-Real thực địa trên `LEAP Hand` / `SO-101` tại KCN Bắc Ninh, Bình Dương.

---

## PHẦN 6: TÍNH KHẢ THI DỮ LIỆU, QUẢN TRỊ RỦI RO & ĐỘI NGŨ

### 6.1. Tính khả thi dữ liệu & Quản trị rủi ro

Video đầu vào do đội tự quay sạch 100% bản quyền; mô hình dùng mã nguồn mở hợp lệ (`Shadow Hand` & `MuJoCo` Apache 2.0, `robosuite` MIT). Các rủi ro trọng yếu được khóa bằng kỹ thuật:

| Rủi ro trọng yếu | Mức độ | Cơ chế kiểm soát tích hợp sẵn |
| :--- | :--- | :--- |
| **Vi phạm NĐ 13/2023 & lộ IP** | Cao | Tự xóa mờ mặt/thẻ tại Ingress (`SmartVision`); lưu trữ 100% nội địa `VNPT Cloud` / On-Premise. |
| **Quỹ đạo lỗi / Lệch webcam** | Cao | **AI Tự Sửa Sai (`v9.0`)** + **EMA `global_cv_bias`** + **MuJoCo Physics Gate** đo lực thực, cách ly 100% mẫu lỗi. |
| **Ảo giác AI khi gắn nhãn lực** | Trung bình | Khóa JSON qua **Pydantic Schema** (1-60 N) + duyệt **HITL**; cổng lọc Recall 0 nhận nhầm. |
| **Sim-to-Real & mất mạng** | Cao | Domain Randomization khắc nghiệt + chuẩn `LeRobot v2.1` hỗ trợ tinh chỉnh ít mẫu; `VNPTAIAdapter` có fallback. |

### 6.2. Năng lực Đội ngũ Thực thi

| Vai trò | Thành viên | Trách nhiệm cốt lõi |
| :--- | :--- | :--- |
| **1. Product & Business (Lead)** | `[Điền họ tên - MSSV]` | Thị trường, B2B, ROI, Proposal & Pitching. |
| **2. Kỹ sư AI & VNPT API** | `[Điền họ tên - MSSV]` | 4 dịch vụ VNPT AI, Mic `vi-VN`, `V Swift` Repair & `V Flash` Critic. |
| **3. Kỹ sư Robotics & MuJoCo** | `[Điền họ tên - MSSV]` | `Shadow 48/24-DOF`, `DexArm-22`, Experience Vault, Physics Gate & LeRobot. |
| **4. Kỹ sư Web Studio & Media** | `[Điền họ tên - MSSV]` | Studio `v9.0` Obsidian, Showcase Vercel, 12 Slide & Video 1080p 8 hồi. |

[QR:qr_showcase_bw.png|Quét mã QR mở V-Mimic Interactive Showcase Portal: Video Thuyết minh 1080p, 4 Video Đồ họa 3D, 15+ Video MuJoCo, Ablation v9.0 & Máy tính ROI.]
