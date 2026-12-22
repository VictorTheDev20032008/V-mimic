# 📘 01. Toàn Tập Cuộc Thi VNPT AI Hackathon 2026 (Track 1: The Dreamer · Physical AI)

> Tổng hợp đầy đủ thể lệ, lịch trình, cơ cấu giải thưởng, bộ tiêu chí chấm điểm 100 điểm (Vòng 1 & Vòng 2), danh mục công nghệ VNPT AI và bài học từ các đội Quán quân mùa trước.
>
> *Nguồn chính thức cần đối chiếu trực tiếp khi nộp bài:* `https://vnptai.io/sovereign-intelligence-now` và `https://hackathon.vnptai.io`

---

## 1. Tổng Quan Cuộc Thi

* **Tên cuộc thi:** **VNPT AI Hackathon 2026**
* **Chủ đề chính thức:** ***"Sovereign Intelligence, NOW! — Từ người dùng AI đến người kiến tạo AI"***
* **Đơn vị tổ chức:** **VNPT AI** (thuộc Tập đoàn Bưu chính Viễn thông Việt Nam — VNPT).
* **Thông điệp chiến lược:** Thúc đẩy **Trí tuệ nhân tạo có chủ quyền (Sovereign AI)** — làm chủ công nghệ lõi, hạ tầng tính toán, dữ liệu và nhân lực AI tại Việt Nam, triển khai ngay vào bài toán thực tiễn của doanh nghiệp và quốc gia một cách an toàn, bảo mật.
* **Cấu trúc 2 Đường đua (Tracks):**
  1. **Track 1 — The Dreamer (Đường đua của đội mình):** Không gian sáng tạo mở, biến ý tưởng AI thành sản phẩm khả dụng tối thiểu (**MVP**) giải quyết bài toán thực tiễn dựa trên hệ sinh thái API/mô-đun VNPT AI, kết hợp mở rộng công nghệ mã nguồn mở / bên thứ ba.
  2. **Track 2 — The Builder:** Dành cho kỹ sư chuyên sâu tối ưu mô hình lõi (LLM tiếng Việt, Agentic harness đóng gói Docker `.ZIP` chạy trên tập test Private với giới hạn thời gian chạy).

---

## 2. Lịch Trình Chính Thức & Quy Định Đội Thi

### 2.1. Lịch trình các mốc (Timeline)

| Ngày | Giai đoạn | Chi tiết |
| :--- | :--- | :--- |
| **17/12/2026** | Unitour & Khởi động | Chuỗi tọa đàm *"Sovereign Intelligence, NOW"* (PTIT HCM, NEU...). |
| **22/12/2026** | **Khai mạc & Mở cổng Vòng 1** | Chính thức mở đăng ký và nhận bài Vòng 1 (*Heat It Up*). |
| **26/12/2026** | **Đóng cổng đăng ký & Nộp bài Vòng 1** | Hạn chót nộp Proposal (`.docx` / `slide`) và Video giới thiệu (khuyến khích). |
| **27/12/2026** | Chấm bài Vòng 1 | Hội đồng chuyên môn (VNPT AI, tập đoàn lớn, giảng viên PTIT/Bách Khoa...) chấm điểm. |
| **29/12/2026** | **Công bố Top 20** | Top 20 đội mỗi track bước vào Vòng 2 (*Hack It Up*) và được cấp API Key / hạ tầng VNPT AI. |
| **02/01/2027** | **Đóng cổng nộp bài Vòng 2** | Hạn chót nộp MVP hoàn chỉnh, mã nguồn, tài liệu kỹ thuật & demo. |
| **04/01/2027** | **Công bố Top 05 Chung kết** | Chọn 5 đội xuất sắc nhất bước vào Đêm Chung kết. |
| **07/01/2027** | **Vòng Chung kết & Trao giải** | Thuyết trình (~10 phút) + Hỏi đáp phản biện (~5 phút) + Live Demo. |

### 2.2. Quy định về đội thi & luật chơi quan trọng

* **Quy mô đội:** Tối đa **5 thành viên** (thường 2–5 người); bắt buộc chỉ định **01 Trưởng nhóm** đại diện liên hệ chính thức.
* **Cơ cấu khuyến khích:** Đội hình đa kỹ năng (Công nghệ AI/Engineering + UI/UX + Product/Kinh doanh).
* **Khóa danh sách:** **Không được thay đổi thành viên** sau khi BTC đã xác nhận đăng ký.
* **Sử dụng công nghệ:**
  * Phải khai thác thế mạnh hệ sinh thái **VNPT AI** (thông qua API key / gateway của BTC cung cấp ở Vòng 2).
  * **Được phép kết hợp và mở rộng với các công nghệ AI bên ngoài** (mã nguồn mở như PyTorch, MuJoCo, LeRobot, MediaPipe, WiLoR...) để tối ưu giải pháp — điều này được ghi nhận trực tiếp trong tiêu chí 4.2 (Vòng 1) và 1.1 (Vòng 2).
* **Quy định tuân thủ & pháp lý:**
  * Tuân thủ pháp luật Việt Nam, bản quyền phần mềm/dữ liệu.
  * **Tuân thủ Nghị định 13/2023/NĐ-CP về Bảo vệ dữ liệu cá nhân:** Bắt buộc ẩn danh, bảo mật dữ liệu người dùng/hình ảnh khuôn mặt khi xử lý dữ liệu thực tế.
* **Quy chế xếp hạng cần đặc biệt lưu ý:**
  * Theo thông tin thể lệ công bố trên `vnptai.io`, kết quả đánh giá kỹ thuật/sản phẩm tại **Vòng 2** đóng vai trò quyết định đến thứ hạng chung cuộc (và trường hợp đồng điểm, **đội nộp phiên bản cuối sớm hơn được xếp hạng cao hơn**). *Lưu ý: Đội cần kiểm tra lại chính xác trang thể lệ chi tiết của Track 1 trên cổng `hackathon.vnptai.io` khi mở cổng xem Chung kết có cộng trọng số riêng cho Track 1 hay không — nhưng trong mọi trường hợp, **chất lượng MVP Vòng 2 và việc nộp sớm, sạch lỗi** là tối quan trọng!*

---

## 3. Cơ Cấu Giải Thưởng (Tổng Giá Trị 1,5 Tỷ VNĐ)

Tổng quỹ giải thưởng **1,5 tỷ VNĐ** được chia đều cho 2 bảng đấu (**Track 1: The Dreamer** và **Track 2: The Builder**). Riêng tại **Track 1 — The Dreamer**:

| Hạng giải | Tiền mặt | Voucher VNPT AI | Voucher VNPT Cloud | Tổng giá trị |
| :--- | :---: | :---: | :---: | :---: |
| 🥇 **Giải Nhất** | **150.000.000 VNĐ** | 150.000.000 VNĐ | 60.000.000 VNĐ | **360.000.000 VNĐ** |
| 🥈 **Giải Nhì** | **100.000.000 VNĐ** | 100.000.000 VNĐ | 40.000.000 VNĐ | **240.000.000 VNĐ** |
| 🥉 **Giải Ba** | **50.000.000 VNĐ** | 50.000.000 VNĐ | 30.000.000 VNĐ | **130.000.000 VNĐ** |

*Ngoài ra còn có các giải phụ/chuyên đề, hỗ trợ truyền thông và cơ hội ươm tạo/thương mại hóa trong hệ sinh thái VNPT AI.*

---

## 4. Các Đề Bài Track 1 & Phân Tích Đề Bài 05 (Physical AI)

Track 1 có 6 lĩnh vực đề bài trọng tâm:
1. **BFSI** (Tài chính – Ngân hàng – Bảo hiểm)
2. **Y tế** (Khám chữa bệnh, bệnh viện thông minh)
3. **Giáo dục** (Cá nhân hóa học tập, quản lý nhà trường)
4. **Hành chính công / Cơ quan nhà nước** (Xử lý hồ sơ, quản trị điều hành)
5. **Physical AI (Đề bài mục tiêu của đội):**
   > *"Xây dựng giải pháp **Physical AI** ứng dụng **Robot AI, Camera AI** nhằm tự động hóa quy trình phục vụ / tối ưu hiệu quả vận hành / nâng cao năng suất lao động và trải nghiệm khách hàng tại các điểm giao dịch, cửa hàng bán lẻ và không gian dịch vụ."*
6. **Quản lý đấu thầu** (Hỗ trợ doanh nghiệp tăng tỷ lệ thắng thầu)

### ⚠️ CẢNH BÁO CHIẾN LƯỢC CỰC KỲ QUAN TRỌNG VỀ ĐỀ BÀI 05

Hãy so sánh kỹ:
* **Đề bài 05 của VNPT AI** nhắc đến: *Robot AI, Camera AI, tối ưu hiệu quả vận hành, nâng cao năng suất lao động, điểm giao dịch / bán lẻ / không gian dịch vụ*.
* **Ý tưởng gốc của đội:** *Biến chuyển động người thành dữ liệu huấn luyện AI để tự động hóa quy trình sản xuất phức tạp lặp đi lặp lại (không dùng phần cứng).*

**Rủi ro nếu giữ nguyên cách trình bày thuần "nhà máy công nghiệp":** BGK có thể trừ điểm ở **Tiêu chí 1.1 (Mức độ phù hợp với đề bài — 5đ)** và đặt câu hỏi: *"Đề bài hướng tới vận hành dịch vụ/bán lẻ/hệ sinh thái VNPT, tại sao đội lại chỉ nói về dây chuyền sản xuất?"*

**Cách hóa giải để đạt ĐIỂM TUYỆT ĐỐI (Chiến lược "Một Lõi Công Nghệ — Hai Miền Ứng Dụng"):**
1. **Lõi giải pháp chung (100% đúng ý tưởng của đội):** Nền tảng chuyển đổi video từ **Camera AI** quay thao tác khéo léo của con người thành **dữ liệu huấn luyện chuẩn hóa & chính sách điều khiển (Policy) cho Robot AI** mà không cần phần cứng đắt đỏ.
2. **Đóng khung giá trị trúng đích Đề bài 05:**
   * Nhấn mạnh **"tối ưu hiệu quả vận hành & nâng cao năng suất lao động"** cho các tác vụ thao tác vật lý lặp lại có độ khéo léo cao (**High-Dexterity Repetitive Operations**).
   * **Ứng dụng 1 (Mũi nhọn giá trị kinh tế lớn nhất — Production/Manufacturing):** Lắp ráp linh kiện tinh xảo, đi dây/cắm jack (wire harness/connector), phân loại & đóng gói (packaging/kitting) trong nhà máy tại Việt Nam.
   * **Ứng dụng 2 (Cầu nối trực tiếp hệ sinh thái VNPT — Service/Retail Back-of-House & Logistics):** Tự động hóa thao tác đóng gói/chia chọn hàng hóa tại kho bán lẻ (micro-fulfillment), xử lý kitting/tài liệu/bưu kiện tại trung tâm dịch vụ và hạ tầng VNPT Post/bán lẻ/ngân hàng Phygital — nơi doanh nghiệp đã có sẵn hàng trăm nghìn **Camera AI (VNPT SmartVision)**!
3. **Thông điệp chốt hạ BGK:** *"Thay vì chỉ làm 1 con robot cho 1 cửa hàng, chúng em xây dựng **nhà máy dữ liệu Physical AI có chủ quyền** biến chính hạ tầng Camera AI sẵn có của doanh nghiệp Việt thành nguồn dữ liệu dạy Robot AI cho cả sản xuất tinh xảo lẫn vận hành bán lẻ – dịch vụ."*

---

## 5. Bộ Tiêu Chí Chấm Điểm Chi Tiết (100 Điểm Mỗi Vòng)

### 5.1. Vòng 1 — Heat It Up (Chấm Proposal `.docx` / `Slide` + Video khuyến khích)

| Nhóm tiêu chí | Trọng số | Tiểu mục chính thức | Điểm | Cách đội mình ăn trọn điểm |
| :--- | :---: | :--- | :---: | :--- |
| **1. Tính phù hợp** | **20đ** | 1.1. Mức độ phù hợp với đề bài | 5đ | Gắn chặt từ khóa Đề bài 05 (*Physical AI, Robot AI, Camera AI, năng suất lao động, tối ưu vận hành*) + cầu nối sản xuất & dịch vụ/bán lẻ. |
| | | 1.2. Xác định đối tượng mục tiêu | 5đ | Chỉ rõ 2 nhóm khách hàng B2B: (1) Nhà máy sản xuất linh kiện/điện tử/đóng gói/dệt may & SI Robotics tại VN; (2) Trung tâm vận hành kho bán lẻ/logistics. Kèm persona kỹ sư vận hành & công nhân mẫu. |
| | | 1.3. Phân tích & xác thực vấn đề | 10đ | Chứng minh "nút cổ chai dữ liệu" (Teleop tốn ~\$120–\$340/giờ + phần cứng đắt + lập trình cứng thất bại với vật thể biến dạng/lệch vị trí) bằng số liệu thực tế VN (mật độ robot chỉ 23–58/10k công nhân). |
| **2. Giá trị đề xuất & Tiềm năng ứng dụng** | **15đ** | 2.1. Giá trị đề xuất (Value Prop) | 5đ | Giảm >90% chi phí thu thập dữ liệu robot, rút ngắn thời gian dạy quy trình mới từ nhiều tuần xuống vài giờ, **0 chi phí phần cứng thu thập**. |
| | | 2.2. Tiềm năng ứng dụng thực tiễn (TAM–SAM–SOM) | 5đ | Trình bày bảng **TAM–SAM–SOM** có dẫn nguồn uy tín (MarketsandMarkets, Emergen, Ken Research — lấy ở File 03). |
| | | 2.3. Tác động dự kiến | 5đ | KPI định lượng: chi phí/episode dữ liệu, tốc độ nhân bản (1 video → 100–500 quỹ đạo), năng suất dây chuyền, ROI ước tính < 6 tháng cho SME/FDI. |
| **3. Tính đổi mới sáng tạo** | **15đ** | 3.1. Phân tích bối cảnh cạnh tranh | 5đ | Bảng so sánh sắc bén với: Teleop truyền thống (ALOHA/VR), Thiết bị cầm tay (UMI/Sunday Robotics), Nền tảng nước ngoài (NVIDIA GR00T-Mimic, Memories.ai) — chỉ rõ khoảng trống về giá & chủ quyền dữ liệu. |
| | | 3.2. Tính khác biệt & Lợi thế cạnh tranh | 5đ | **3 điểm đột phá:** (1) Zero-Hardware thuần RGB + Physics-Verified Synthesis; (2) **Think-Aloud Vietnamese Capture** (VNPT SmartVoice + V Swift gắn tri thức ngầm); (3) Sovereign Privacy-by-Design (VNPT SmartVision). |
| | | 3.3. Mô hình tạo giá trị (Business Model) | 5đ | B2B SaaS / Data-as-a-Service (trả phí theo gói giờ dữ liệu chuẩn hóa + license phần mềm on-premise/VNPT Cloud) + hợp tác kênh SI Robotics. |
| **4. Tính phù hợp của phương pháp AI** *(Trọng số cao nhất!)* | **25đ** | 4.1. Cơ sở ứng dụng AI | 5đ | Giải thích tại sao lập trình kịch bản (rule-based/PLC) thất bại với thao tác khéo léo, biến thiên môi trường → bắt buộc cần Imitation Learning / VLA & Vision-to-Action. |
| | | 4.2. Phương pháp & công nghệ AI | **15đ** | Phân tích kiến trúc lai tối ưu: **VNPT AI** (`V Swift`, `V Flash`, `SmartVision`, `SmartVoice`) + **Open-source Physical AI** (`WiLoR/MediaPipe` + `Mink/dex-retargeting` + `MuJoCo` + `LeRobot/ACT`). Nêu rõ ưu, nhược điểm & lý do chọn từng thành phần. |
| | | 4.3. Phương pháp đánh giá chất lượng & hiệu quả | 5đ | Bộ chỉ số định lượng 3 lớp: (1) Độ chính xác tái tạo 3D (MPJPE/IK error mm); (2) Chất lượng dữ liệu tổng hợp (**Physical Validity Rate %**, tỉ lệ không va chạm/trượt); (3) Hiệu năng Policy (**Task Success Rate %** trên 50–100 thử nghiệm ngẫu nhiên hóa). |
| **5. Thiết kế & Kiến trúc giải pháp** | **15đ** | 5.1. Thiết kế chức năng & luồng nghiệp vụ | 5đ | User Journey rõ ràng cho 2 vai trò: *Công nhân lành nghề* (quay video + nói tiếng Việt) & *Kỹ sư AI/Vận hành* (duyệt dữ liệu, mô phỏng, xuất dataset, train/eval). |
| | | 5.2. Kiến trúc giải pháp | 5đ | Sơ đồ kiến trúc 5 tầng end-to-end rõ ràng luồng dữ liệu, API Gateway VNPT, GPU Simulation Engine, Storage chuẩn LeRobot. |
| | | 5.3. Xác định phạm vi MVP (cho Round 2) | 5đ | Cam kết phạm vi MVP sắc nét, hoàn toàn làm được trong 4 ngày Vòng 2: Web Studio + 1–2 Hero Task trong MuJoCo + tích hợp thực 4 API VNPT AI + train/eval policy `ACT` thật. |
| **6. Tính khả thi & Quản trị rủi ro** | **10đ** | 6.1. Tính khả thi về dữ liệu | 5đ | Không phụ thuộc dữ liệu mật bên ngoài: tự quay demo RGB bằng điện thoại + sử dụng tài sản 3D/MJCF mã nguồn mở (MuJoCo Menagerie, SO-101/Franka/UR5e) + dữ liệu tổng hợp vật lý. |
| | | 6.2. Quản trị rủi ro & tuân thủ | 5đ | Ma trận 5 rủi ro lớn nhất: (1) Lộ dữ liệu cá nhân công nhân → **VNPT SmartVision auto-blur (NĐ 13/2023)**; (2) Quỹ đạo vật lý ảo/gãy → **Physics Verification Gate**; (3) Hallucination từ VLM → **Schema validation + Human-in-the-loop**; (4) Sim-to-Real gap → **Domain Randomization**; (5) An toàn lực kẹp robot → **Force/Torque limits**. |
| **TỔNG ĐIỂM VÒNG 1** | **100đ** | | **100đ** | |

---

### 5.2. Vòng 2 — Hack It Up (Chấm MVP hoạt động thực tế — QUYẾT ĐỊNH THỨ HẠNG)

| Nhóm tiêu chí | Trọng số | Tiểu mục chính thức | Điểm | Tiêu chuẩn đạt điểm tối đa cho MVP |
| :--- | :---: | :--- | :---: | :--- |
| **1. Năng lực & Hiệu quả ứng dụng AI** | **25đ** | 1.1. Phương pháp tích hợp & khai thác công nghệ AI | 10đ | Gọi thực tế API VNPT AI (`V Swift`, `V Flash`, `SmartVision`, `SmartVoice`) qua Gateway BTC + kết hợp mượt mà pipeline Robotics (`WiLoR/MediaPipe`, `MuJoCo`, `LeRobot`). |
| | | 1.2. Chất lượng & hiệu quả ứng dụng AI | 10đ | Chứng minh bằng kết quả định lượng: Policy học từ dữ liệu sinh ra thực sự hoàn thành tác vụ trong MuJoCo (Success Rate > 70–85% trên các vị trí vật thể mới). |
| | | 1.3. Kiểm soát giới hạn & rủi ro AI | 5đ | Có màn hình **Physics Quality Gate** (tự động loại quỹ đạo trượt/va chạm + hiển thị lý do loại), cơ chế **Human-in-the-loop** cho phép kỹ sư duyệt/sửa nhãn subtask, và **Auto-Blur Privacy**. |
| **2. Mức độ hoàn thiện MVP** *(Trọng số cao nhất!)* | **30đ** | 2.1. Mức độ hoàn thiện chức năng cốt lõi | 10đ | Đủ 5 chức năng: Upload Video → Privacy & Voice/VLM Segmentation → 3D Retarget & Sim Multiplication → Train/Eval Policy Replay → Export `LeRobot` Dataset & Report. |
| | | 2.2. Khả năng vận hành xuyên suốt (End-to-End) | 10đ | Bấm 1 luồng từ đầu vào (video MP4 + audio) đến đầu ra (dataset + video robot tự thực hiện nhiệm vụ) không crash, không nối ghép giả tạo. |
| | | 2.3. Thiết kế giao diện & tương tác (UI) | 5đ | Giao diện Web Studio chuyên nghiệp, trực quan (tông công nghiệp hiện đại/dark-clean), bố cục 3 cột: Input Video / 3D Sim Viewport / AI Inspector & Metrics. |
| | | 2.4. Hiệu quả trải nghiệm người dùng (UX) | 5đ | Có sẵn 3 video mẫu 1-click để BGK test ngay + cho phép upload video mới; hiển thị thanh tiến trình, trạng thái lỗi rõ ràng, thời gian phản hồi nhanh. |
| **3. Khả năng triển khai & Mở rộng** | **20đ** | Kiến trúc hệ thống, độ sẵn sàng triển khai (On-prem/VNPT Cloud), khả năng mở rộng đa robot & đa tác vụ | 20đ | Đóng gói Docker sạch sẽ; hỗ trợ chuyển đổi cấu hình robot (ví dụ **SO-101** giá rẻ ↔ **Franka Panda / UR5e** công nghiệp) trên cùng 1 video người (**Cross-Embodiment**!) — điểm cộng cực lớn! |
| **4. Chiến lược tiếp cận thị trường** | **25đ** | Khách hàng mục tiêu, đề xuất giá trị, mô hình kinh doanh, lộ trình thương mại hóa (GTM) | 25đ | Kế hoạch Pilot 3 tháng với nhà máy/SI tại KCN Bắc Ninh / Bình Dương; Unit Economics rõ ràng (chi phí compute VNPT Cloud/1.000 trajectories vs giá bán gói SaaS); lộ trình mở rộng sang bán lẻ/dịch vụ VNPT. |
| **TỔNG ĐIỂM VÒNG 2** | **100đ** | | **100đ** | |

---

## 6. Hệ Sinh Thái Công Nghệ & API VNPT AI (Cần Nắm Vững)

Các thành phần cốt lõi trong hệ sinh thái VNPT AI (tập trung chủ quyền tại trung tâm dữ liệu Việt Nam, tích hợp qua REST API / gRPC / Docker):

| Dịch vụ / Mô hình VNPT AI | Thông số & Năng lực nổi bật | Vai trò chiến lược trong dự án của đội |
| :--- | :--- | :--- |
| **VNPT LLM — `V Swift`** | **~120B tham số**, context **64K tokens**, hỗ trợ **đa phương thức (văn bản, hình ảnh, video)**, suy luận & **Tool Calling**. | **Bộ não ngữ nghĩa (Semantic Brain):** Phân tích khung hình video thao tác → tách giai đoạn kỹ năng (subtasks), sinh nhãn ngôn ngữ song ngữ cho VLA, phân tích nguyên nhân lỗi mô phỏng (*Agentic QA*). |
| **VNPT LLM — `V Flash`** | **~35B tham số**, context **128K tokens**, tốc độ siêu nhanh, tối ưu **lập trình / sinh mã & dữ liệu cấu trúc**. | **Bộ máy sinh cấu hình & metadata:** Chuyển SOP tiếng Việt thành thông số ràng buộc MuJoCo / file `tasks.jsonl`, `info.json` chuẩn LeRobot; sinh báo cáo thẩm định dữ liệu tốc độ cao. |
| **VNPT LLM — `V Pro`** *(nếu được cấp)* | **~400B tham số**, suy luận phức tạp cao nhất. | Dùng cho phân tích quy trình công nghiệp phức tạp nhiều bước (nếu có trong danh mục API cuộc thi). |
| **VNPT SmartVision (Camera AI)** | 40+ mô hình Computer Vision, độ chính xác tới 99,99%, tối ưu GPU NVIDIA, hỗ trợ Edge/Camera sẵn có (nhận diện khuôn mặt, hành vi, phát hiện vùng cấm, trích xuất tài liệu). | **Lớp Camera AI & Ẩn danh tuân thủ NĐ 13:** Tự động phát hiện & làm mờ khuôn mặt/thẻ nhân viên trước khi lưu video; phát hiện vùng thao tác (workstation ROI) và giám sát an toàn lao động. |
| **VNPT SmartVoice (Speech AI)** | STT (streaming/file), TTS 3 miền Bắc–Trung–Nam, xác thực giọng nói, nhận diện cảm xúc. | **Think-Aloud Skill Annotation:** Chuyển lời thuyết minh tiếng Việt của công nhân lành nghề khi thao tác mẫu thành văn bản gắn mốc thời gian (timestamped tacit knowledge) để huấn luyện Robot AI. |
| **VNPT SmartBot / Agent Tools** | Nền tảng tạo Agent, MCP, Skills, quản lý Workspace & Prompt Playground. | Giao diện trợ lý điều phối cho kỹ sư vận hành hỏi đáp về chất lượng bộ dữ liệu bằng tiếng Việt tự nhiên. |
| **VNPT Cloud** | Hạ tầng Cloud & GPU trong nước, đạt chuẩn an toàn dữ liệu quốc gia. | Hạ tầng triển khai nền tảng **Sovereign Physical AI Data Factory** (tận dụng trực tiếp voucher 30–60 triệu nếu đạt giải). |

> [!NOTE]
> Ngay khi mở cổng Vòng 1 & Vòng 2 trên `hackathon.vnptai.io`, cần kiểm tra chính xác **tên model ID** được cấp (ví dụ mùa 2025 có `vnptai_hackathon_small`, `vnptai_hackathon_large`; mùa 2026 có dòng `V Flash` / `V Swift` và các endpoint SmartVision/SmartVoice). Thiết kế mã nguồn theo mô hình **Adapter Pattern** để cắm key vào là chạy ngay trong 5 phút!

---

## 7. Giải Mã Các Đội Quán Quân Mùa Trước (VNPT AI Hackathon 2025)

Phân tích Top 3 **Track 1 — The Dreamer** mùa 2025 (*"Age of AInicorns"*, ~400 đội tham gia):

| Giải | Đội thi | Sản phẩm | Lý do thắng thuyết phục BGK |
| :--- | :--- | :--- | :--- |
| 🥇 **Giải Nhất** | **Quarter Zip** (SV năm nhất KHDL & AI — ĐH KTQD NEU) | **Pine AI** — AI Agent giao tiếp giọng nói tự nhiên cho Contact Center, tự động chăm sóc & bán hàng cá nhân hóa. | 1) Chọn nỗi đau doanh nghiệp cực rõ (Contact Center); 2) Khai thác rất sâu hệ sinh thái VNPT (Voice + LLM Agent); 3) Demo trực quan, trải nghiệm mượt như sản phẩm thật; 4) Tư duy kinh doanh sắc bén. |
| 🥈 **Giải Nhì** | **Gordon RAM-CPU** | **Empathos** — Trợ lý AI hội thoại cho ngành viễn thông xử lý sự cố ngay lần gọi đầu tiên (FCR). | Gắn chặt bài toán cốt lõi của chính VNPT (viễn thông), chỉ số đo lường nghiệp vụ rõ ràng (First Contact Resolution). |
| 🥉 **Giải Ba** | **SAVINAI** | Nền tảng họp thông minh tối ưu quản lý & hiệu suất làm việc. | Hoàn thiện MVP tốt, UX rõ ràng, dễ hình dung khả năng thương mại hóa. |

### 💡 4 Bài Học Vàng Rút Ra Cho Đội Mình

1. **BGK VNPT AI KHÔNG chấm kiểu bài báo học thuật thuần túy — họ chấm theo tư duy "Sản phẩm sẵn sàng thương mại hóa (Shippable Product) + Chủ quyền công nghệ":** Đội Quarter Zip là sinh viên năm nhất vẫn thắng Giải Nhất vì họ giải quyết bài toán kinh doanh rõ ràng với bản Demo "đẹp – mượt – có số liệu".
2. **Mỗi thành phần VNPT AI phải đóng vai trò hữu ích thực sự trong luồng nghiệp vụ**, không chắp vá.
3. **Đừng sợ ý tưởng deep-tech (Physical AI) khó thuyết phục BGK kinh doanh:** Hãy dịch mọi thuật ngữ Robotics (*IK, Retargeting, Domain Randomization, ACT Policy*) sang **ngôn ngữ ROI doanh nghiệp** (*giảm 95% chi phí thu dữ liệu, triển khai không cần dừng dây chuyền, bảo vệ bí mật công nghệ nhà máy tại Việt Nam*).
4. **Sức mạnh thị giác (Visual Impact) là vũ khí tối thượng của Physical AI:** Trong khi phần lớn đối thủ ở Track Dreamer sẽ làm Chatbot/Agent văn bản (BFSI, Y tế, Giáo dục, Hành chính công), một hệ thống **hiển thị trực tiếp bàn tay 3D biến thành cánh tay robot ảo tự học và thao tác tinh xảo trong trình duyệt** sẽ tạo ấn tượng thị giác vượt trội hoàn toàn trước Hội đồng Giám khảo!
