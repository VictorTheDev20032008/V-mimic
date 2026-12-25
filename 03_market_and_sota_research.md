# 📊 03. Nghiên Cứu Thị Trường, Đối Thủ & Công Nghệ Lõi (Human-to-Robot Data)

> [!NOTE]
> **Tài liệu nghiên cứu nền giai đoạn khởi động (22/12/2026).** Số liệu thị trường cập nhật 2024–2026 (`8,5M` FTTH, `4,2 tỷ` bưu gửi, `NĐ 293/2025`, `IFR 162/10k`) và pháp lý hiện hành (`Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP`, thay thế `NĐ 13/2023`) xem tại `proposal_round1/proposal_v_mimic_full.md`, `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md` và `team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md`.

> Tài liệu cung cấp toàn bộ dữ liệu định lượng cho **Tiêu chí 1.3 (Xác thực vấn đề)**, **Tiêu chí 2.2 (TAM–SAM–SOM)** và **Tiêu chí 3.1 (Phân tích bối cảnh cạnh tranh)** trong Proposal Vòng 1 và phần Chiến lược tiếp cận thị trường (25đ) ở Vòng 2.

---

## 1. Bức Tranh Vĩ Mô: Tại Sao "Dữ Liệu Chuyển Động Người" Là Nút Cổ Chai Nghìn Tỷ Của Physical AI?

* **Nghịch lý khan hiếm dữ liệu (The Robotics Data Bottleneck):**
  Trong khi các mô hình ngôn ngữ lớn (LLM) như Llama 3 được huấn luyện trên **~15 nghìn tỷ token văn bản** có sẵn trên Internet, các mô hình nền tảng robot tiên tiến nhất thế giới như **$\pi_0$ của Physical Intelligence** mới chỉ tiếp cận khoảng **~10.000 giờ dữ liệu robot** — chênh lệch hàng triệu lần về quy mô.
* **Phương pháp thu thập hiện tại (Teleoperation) quá đắt và không mở rộng được:**
  * Điều khiển từ xa bằng bộ đồ motion-capture / kính VR / cánh tay chủ–tớ (ALOHA, VR teleop) đòi hỏi **phải có robot vật lý đứng chờ** trong phòng lab.
  * Chi phí thu thập dữ liệu teleoperation dao động khoảng **\$120–\$340/giờ** (dù đã giảm so với trước năm 2025 nhưng vẫn quá cao cho doanh nghiệp sản xuất vừa và nhỏ).
  * Không thể triển khai ghi dữ liệu ngay trên dây chuyền đang chạy của nhà máy vì gây gián đoạn sản xuất và không bắt kịp tốc độ khéo léo tự nhiên của đôi tay người.
* **Bước ngoặt công nghệ 2025–2026:** Toàn ngành Physical AI đang chuyển dịch mạnh từ *"chế tạo bộ điều khiển teleop tốt hơn"* sang ***"chuyển hóa trực tiếp video thao tác tự nhiên của con người + mô phỏng vật lý thành dữ liệu huấn luyện robot (Human Video → Sim-Verified Robot Data)"***.

---

## 2. Quy Mô Thị Trường & Bảng TAM – SAM – SOM (Dùng Trực Tiếp Cho Proposal)

### 2.1. Số liệu thị trường toàn cầu (2025–2030+)

| Phân khúc thị trường | 2025 | 2026 | Dự báo tương lai | CAGR | Nguồn tham khảo |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Ngành Robot Toàn Cầu (Tổng thể)** | ~\$90,2B (2024) | ~\$104B+ | **\$205,5B** (2030) | ~15,0% | GlobalData |
| **Thị trường Smart Robots / Physical AI** | \$16,2B | ~\$20B+ | **\$42,8B** (2030) / **\$441B+** (2036) | ~21,5% | MarketsandMarkets / Gartner |
| **Phần mềm AI cho Robotics (Robotics AI Software)** | \$21,0B | ~\$25,0B | **\$70,8B** (2032) | ~19,0% | MarketsandMarkets |
| **Thị trường Dữ liệu Huấn luyện Robot (Robot Training Data)** | **\$1,05B** | **\$1,31B** | **>\$9,0B** (giữa thập niên 2030) | **~24,5%** | Emergen Research |
| **Thị trường Sinh dữ liệu tổng hợp (Synthetic Data Generation)** | \$412M–\$510M | \$528M–\$710M | **\$1,79B** (2030) – **\$3,67B** (2031) | **28,4%–38,9%** | Grand View / Mordor / GMI |

### 2.2. Thị trường Tự động hóa & Sản xuất tại Việt Nam (Mỏ vàng địa phương)

* **Quy mô thị trường Robot công nghiệp Việt Nam:** Đạt khoảng **\$112 triệu** (2025–2026), tăng trưởng **CAGR 12,8%–15,8%/năm** hướng tới 2030 (*Ken Research / 6Wresearch / VnEconomy*).
* **Khoảng trống mật độ robot cực lớn:** Mật độ robot tại Việt Nam mới ở mức **23–58 robot / 10.000 công nhân sản xuất**, thấp hơn nhiều so với **Thái Lan (~84)** và **Malaysia (~101)** → dư địa tự động hóa khổng lồ khi chi phí lao động tăng và làn sóng dịch chuyển chuỗi cung ứng **China+1**.
* **2 Hành lang công nghiệp trọng điểm:**
  * **Miền Bắc (~47% nhu cầu — Hà Nội, Bắc Ninh, Hải Phòng, Thái Nguyên):** Trung tâm lắp ráp điện tử & bán dẫn toàn cầu (Samsung, LG, Foxconn, hệ sinh thái cung ứng Apple, quỹ ITSI của Đạo luật CHIPS Hoa Kỳ).
  * **Miền Nam (~41% nhu cầu — TP.HCM, Bình Dương, Đồng Nai):** Ô tô, cơ khí, hàng tiêu dùng, dệt may, da giày, đóng gói & logistics.
* **3 nhóm quy trình sản xuất "nỗi đau" lớn nhất tại Việt Nam (lặp lại, khéo léo cao, robot truyền thống bó tay):**
  1. **Lắp ráp điện tử & Bộ dây điện (Wire Harness / Connector / Cable Routing):** Dây mềm, biến dạng phi tuyến, cần lực cắm vừa đủ và cảm nhận khớp nối — hiện gần như **100% thủ công** ở nhà máy cung ứng ô tô & điện tử.
  2. **Đóng gói, chia chọn & hoàn thiện (High-Mix Packaging, Kitting & Micro-Fulfillment):** Sản phẩm đa dạng kích cỡ/vật liệu mềm (túi, hộp, tem nhãn, linh kiện nhỏ) — chung điểm giao cắt trực tiếp với **kho bán lẻ & trung tâm dịch vụ (Đề bài 05 VNPT)**!
  3. **Dệt may & Da giày (Garment & Footwear Manipulation):** Việt Nam nằm top đầu xuất khẩu toàn cầu, nhưng thao tác cầm nắm/gấp/căn chỉnh vật liệu mềm (vải, da) vẫn là nút cổ chai lớn nhất chưa tự động hóa được.
* **Nút cổ chai thực sự tại Việt Nam:** Không còn là thiếu phần cứng cánh tay robot (cobot giá rẻ ngày càng phổ biến), mà là **thiếu kỹ sư tích hợp hệ thống (SI)** có thể lập trình và dạy kỹ năng tinh xảo cho từng dây chuyền nhỏ/thay đổi mẫu mã liên tục.

### 2.3. Khung TAM – SAM – SOM gợi ý cho Proposal (Vòng 1 Tiêu chí 2.2)

| Tầng | Phạm vi định nghĩa | Quy mô ước tính | Cơ sở tính toán |
| :--- | :--- | :---: | :--- |
| **TAM** *(Toàn cầu)* | Thị trường Dữ liệu huấn luyện Robot & Phần mềm AI Robotics toàn cầu | **\$1,31 tỷ** *(riêng Data, 2026)* → **\$9B+** *(2035)* *(hoặc \$25B tính cả Robotics AI Software)* | Emergen Research (2026); CAGR 24,5%. |
| **SAM** *(ASEAN & Việt Nam)* | Doanh nghiệp sản xuất công nghiệp tinh xảo (điện tử, wire harness, đóng gói), SI Robotics và chuỗi bán lẻ/logistics đang chuyển đổi số tại Việt Nam & ASEAN | **~\$85–\$120 triệu / năm** *(phần mềm + dịch vụ dữ liệu & mô phỏng tự động hóa)* | Chiếm ~15–20% tổng chi tiêu tích hợp tự động hóa & robotics khu vực (VN riêng phần cứng đã \$112M, ASEAN gấp ~5–6 lần). |
| **SOM** *(Mục tiêu 24–36 tháng đầu tại VN)* | 30–50 doanh nghiệp tiên phong (nhà máy Tier-1/Tier-2 tại Bắc Ninh, Bình Dương; các đối tác SI Robotics; và hệ sinh thái vận hành kho/dịch vụ đối tác VNPT) | **\$1,5–\$3,0 triệu ARR** *(~38–75 tỷ VNĐ/năm)* | 40 khách hàng doanh nghiệp × gói SaaS/Data Factory trung bình \$3.500–\$6.000/tháng (bao gồm Cloud compute + sinh dữ liệu + cập nhật policy). |

---

## 3. Bản Đồ Đối Thủ & Các Giải Pháp Đã Có Trên Thị Trường (2025–2026)

### 3.1. Nhóm 1: Các "Gã Khổng Lồ" Mô Hình Nền Tảng VLA (Foundation Models)

| Đơn vị | Sản phẩm / Hướng đi | Quy mô & Điểm mạnh | Điểm yếu / Khoảng trống tại Việt Nam |
| :--- | :--- | :--- | :--- |
| **Physical Intelligence ($\pi$)** | Mô hình $\pi_0$ / cross-embodiment VLA | Định giá **\$5,6 tỷ** (gọi vốn \$600M+); huấn luyện trên 10.000+ giờ dữ liệu đa robot. | Đóng mã nguồn / dịch vụ đắt đỏ cho tập đoàn lớn tại Mỹ; **không giải quyết chủ quyền dữ liệu VN** hay SOP tiếng Việt. |
| **Skild AI** | General-purpose embodied brain | Gọi vốn kỷ lục **\$1,4 tỷ**; trí tuệ đa hình thái robot. | Tập trung mô hình nền tảng khép kín, không bán công cụ tự tạo dữ liệu giá rẻ cho SME Việt Nam. |
| **Figure AI** | Humanoid Figure + mạng thu video **Index** | Tự xây chuỗi khép kín phần cứng + dữ liệu video con người. | Phần cứng độc quyền đắt đỏ; doanh nghiệp VN không thể áp dụng cho cánh tay/cobot sẵn có. |

### 3.2. Nhóm 2: Các Startup "Human-to-Robot Data" & Thu Thập Không Cần Robot (Đối Thủ Trực Tiếp!)

| Đơn vị / Nền tảng | Cơ chế hoạt động | Điểm mạnh | Hạn chế lớn |
| :--- | :--- | :--- | :--- |
| **Sunday Robotics** *(từ nhóm tác giả UMI)* | **Skill Capture Gloves** & công cụ cầm tay khớp với tay kẹp robot *Memo* + thuê người thu dữ liệu tại nhà. | Tỷ lệ tổng quát hóa cực cao ngoài môi trường thật, không cần robot khi thu dữ liệu. | **Vẫn cần phần cứng đeo tay/găng chuyên dụng**; tập trung việc nhà (household), không phải sản xuất/vận hành VN. |
| **Memories.ai** *(cựu kỹ sư Meta)* | Mạng lưới nhân công đeo camera **LUCI Pin** ghi hình thao tác POV (sản xuất, sửa chữa, nấu ăn). | Dữ liệu thực tế đa dạng quy mô lớn. | Cần thiết bị đeo riêng + gửi video qua mạng lưới bên thứ ba → **vi phạm bảo mật nhà máy & chủ quyền dữ liệu (NĐ 13)**. |
| **XDOF / Dexset / AXIS Robotics / Scale AI** | Dịch vụ thu thập & gán nhãn dữ liệu thao tác công nghiệp (teleop + ego/exo camera + sim2real). | Chất lượng cao, theo đơn đặt hàng B2B. | **Chi phí dịch vụ rất cao** (hàng chục–trăm nghìn USD/dự án); phụ thuộc nhân lực teleop, không phải phần mềm tự phục vụ (self-serve). |
| **Mimic Robotics** | **Video Action Models (VAM)** biến video người thành điều khiển bàn tay khéo léo. | Tiên phong về VAM trực tiếp từ video. | Đóng gói độc quyền đi kèm phần cứng bàn tay robot của hãng. |

### 3.3. Nhóm 3: Nền Tảng Mô Phỏng & Sinh Dữ Liệu Tổng Hợp

| Nền tảng | Cơ chế hoạt động | Điểm mạnh | Hạn chế cho doanh nghiệp Việt Nam |
| :--- | :--- | :--- | :--- |
| **NVIDIA Isaac Lab + GR00T-Mimic + GR00T-Dreams (Cosmos)** | Nhân bản vài chục demo người thành hàng chục nghìn quỹ đạo vật lý + mô hình thế giới **Cosmos** tạo biến thể hình ảnh. | Tiêu chuẩn đỉnh cao về hiệu năng & quy mô GPU. | **Đòi hỏi hạ tầng phần cứng nặng (RTX 4090/A100/H100 + Omniverse)**, quy trình kỹ thuật phức tạp (cần kỹ sư Robotics chuyên sâu), thiếu lớp ngôn ngữ/tuân thủ pháp lý Việt Nam. |
| **Lightwheel** | Cung cấp tài sản mô phỏng 3D, môi trường đánh giá & quỹ đạo tổng hợp cho các lab lớn. | Tài sản 3D chất lượng rất cao. | Tập trung làm nhà cung cấp asset/sim cho lab Mỹ/Trung, không chuyển đổi trực tiếp từ video camera sẵn có tại xưởng VN. |

### 3.4. Nhóm 4: Các Công Trình & Pipeline Mã Nguồn Mở SOTA (2024–2026) — "Đứng Trên Vai Người Khổng Lồ"

Đội mình cần nắm rõ và **trích dẫn thông minh** trong Proposal để chứng minh năng lực nghiên cứu sâu:

1. **UMI / DexUMI (Stanford / Columbia):** Dùng kẹp cầm tay + GoPro + SLAM chứng minh dữ liệu con người chuyển zero-shot sang robot cực hiệu quả.
2. **Phantom (Stanford):** Tách pose bàn tay từ video người → xóa tay người bằng inpainting → ghép cánh tay robot ảo để huấn luyện policy không cần phần cứng thật.
3. **VideoMimic (CoRL):** Tái dựng 4D người + môi trường từ 1 video monocular bình thường → retarget sang humanoid trong mô phỏng vật lý.
4. **OKAMI:** Học kỹ năng thao tác chỉ từ **1 video RGB-D** thông qua **Object-Aware Retargeting** (tách quỹ đạo theo hệ quy chiếu của vật thể để thích nghi khi vật thể đổi chỗ!).
5. **DexMimicGen (NVIDIA / UT Austin / UCSD):** Biến ~60 demo gốc thành hàng chục nghìn quỹ đạo tổng hợp hai tay khéo léo bằng cách tách tác vụ thành các đoạn gắn với vật thể (object-centric subtasks) và tự lọc quỹ đạo đạt điều kiện thành công trong simulator!
6. **EgoMimic / DexCap / HumanPlus:** Học kết hợp (co-training) video góc nhìn thứ nhất của người với dữ liệu robot.
7. **Bộ công cụ mở chạy mượt trên laptop/cloud:**
   * **Pose 3D bàn tay/người:** `HaMeR` (Hand Mesh Recovery), `WiLoR` (nhanh, chuẩn 3D MANO), `MediaPipe Hands` (siêu nhẹ, chạy CPU).
   * **Retargeting & IK:** `dex-retargeting`, `Mink` (MuJoCo Inverse Kinematics dựa trên QP/DAQP).
   * **Mô phỏng vật lý:** `MuJoCo` (nhẹ, chuẩn công nghiệp, chạy được cả CPU lẫn trình duyệt qua WASM), `Genesis` (nhanh trên GPU), `ManiSkill 3`.
   * **Chuẩn dữ liệu & Policy nhẹ:** **Hugging Face `LeRobot`** với **`ACT`** (chỉ cần 2–6GB VRAM!), **`Diffusion Policy`** (8–14GB VRAM), **`SmolVLA`** (~450M tham số, 10–16GB VRAM).

---

## 4. Ma Trận So Sánh Cạnh Tranh (Đưa Thẳng Vào Slide & Proposal Vòng 1!)

| Tiêu chí so sánh | Teleop truyền thống (ALOHA / VR) | Thiết bị đeo / Cầm tay (UMI / Sunday / Memories.ai) | Nền tảng Sim nặng (NVIDIA GR00T-Mimic) | **Giải pháp của đội (Sovereign H2R Data Factory)** |
| :--- | :---: | :---: | :---: | :---: |
| **Chi phí phần cứng thu dữ liệu** | Rất cao (\$10k–\$100k+) | Trung bình (\$500–\$5k/bộ) | Cao (Cần Apple Vision Pro + Server GPU) | **\$0 (Dùng smartphone / Camera AI sẵn có)** |
| **Gây gián đoạn dây chuyền thật** | Có (cần dừng/lắp robot) | Ít (công nhân phải đeo thiết bị vướng víu) | Trung bình | **Không (Quay thao tác tự nhiên tại chỗ)** |
| **Kiểm định vật lý tự động (tránh dữ liệu ảo/gãy)** | Phụ thuộc người điều khiển | Không (dữ liệu thô dễ nhiễu) | Có (Isaac Lab) | **Có (MuJoCo Physics Verification Gate nhẹ, nhanh)** |
| **Khai thác tri thức ngầm tiếng Việt (Think-Aloud)** | ❌ Không | ❌ Không | ❌ Không | **✅ Có (VNPT SmartVoice + V Swift gắn nhãn thao tác)** |
| **Chủ quyền dữ liệu & Tuân thủ NĐ 13/2023 VN** | Tùy triển khai | ❌ Video gửi ra cloud nước ngoài | Khó (phụ thuộc stack ngoại) | **✅ 100% Sovereign (VNPT Cloud + SmartVision Auto-Blur)** |
| **Hỗ trợ đa robot từ 1 video (Cross-Embodiment)** | ❌ Gắn cứng 1 robot | ❌ Khớp 1 loại kẹp | Có (phức tạp) | **✅ 1-Click đổi URDF/MJCF (SO-101, Franka, UR5e)** |
| **Độ dễ dùng cho kỹ sư nhà máy SME Việt Nam** | Thấp | Trung bình | Thấp (cần chuyên gia Robotics) | **Cao (Web Studio kéo-thả + Trợ lý tiếng Việt)** |

---

## 5. Kết Luận Về Khoảng Trống Thị Trường (The Winning White Space)

Thị trường toàn cầu đã chứng minh nhu cầu tỷ đô cho **Human-to-Robot Data**, nhưng đang tồn tại **3 khoảng trống chí mạng tại Việt Nam & Đông Nam Á** mà đội mình đánh trúng 100%:

1. **Khoảng trống Chi phí & Phần cứng (Zero-Hardware Gap):** Nhà máy SME/Tier-2 ở Việt Nam không thể mua bộ teleop hay Apple Vision Pro cho từng tổ sản xuất, nhưng **100% nhà máy và điểm dịch vụ đã có sẵn Camera IP / điện thoại**.
2. **Khoảng trống Chủ quyền & Pháp lý (Sovereign Compliance Gap):** Video công nhân thao tác quy trình độc quyền là tài sản tối mật và chịu điều chỉnh của **Nghị định 13/2023/NĐ-CP** — không thể thuê nền tảng nước ngoài (như Memories.ai hay Scale AI) xử lý. **VNPT AI + VNPT Cloud** là mảnh ghép hoàn hảo để làm nền tảng **Sovereign Physical AI Data** đầu tiên của Việt Nam!
3. **Khoảng trống Tri thức ngầm bản địa (Vietnamese Tacit Knowledge Gap):** Với các thao tác phức tạp (ấn nhẹ cho khớp, kéo căng vừa tay, căn góc luồn dây), hình ảnh 2D thuần túy không nói lên hết *ý định và độ nhạy lực*. Việc kết hợp **lời hướng dẫn tiếng Việt của thợ lành nghề (VNPT SmartVoice)** với **VLM đa phương thức (`V Swift`)** để gắn thẻ ngữ nghĩa & ràng buộc tuân thủ (compliance) vào quỹ đạo 3D là **điểm sáng tạo độc nhất** mà đối thủ quốc tế không tối ưu cho người lao động Việt Nam.
