# CẨM NANG BÀN GIAO DỰ ÁN TỪ A ĐẾN Z DÀNH CHO NON-TECH LEAD

> **Dự án:** **V-Mimic Studio** — *Nhà Máy Dữ Liệu Physical AI Có Chủ Quyền: Biến Mọi Video Thao Tác Con Người Thành Dữ Liệu Huấn Luyện Robot AI*
> **Cuộc thi:** **VNPT AI Hackathon 2026 — "Sovereign Intelligence, NOW!"**
> **Đường đua & Đề bài:** Track 1 (*The Dreamer*) — Đề bài số 05: **Physical AI** (Robot AI, Camera AI, Tối ưu vận hành & Nâng cao năng suất lao động)
> **Phiên bản tài liệu:** `v9.0` (Cập nhật ngày 24/12/2026 — Kiến trúc **2 Vòng Lặp Tự Sửa Sai & Tự Học *Talk · Show · Heal · Remember · Recall*** dẫn đường bằng lời nói tiếng Việt + **Kho Kinh Nghiệm `Experience Vault` & Live Recall `< 2 ms`** + Bàn thao tác 2 tay cố định **Bimanual Shadow Hand E3M5 48-DOF** xoay đủ **±180° Tay Ngửa↔Úp** trên **5 Map 3D tương tác** + Giao diện **Obsidian Minimalist** + **4 Video Đồ họa 3D** + **Video Thuyết minh Full HD 1080p 8 Hồi (`95,3s`)** & **`21/21 pytest PASS`**)
> **Mục tiêu tài liệu:** Giúp một Trưởng nhóm / Quản lý dự án **không cần nền tảng lập trình hay kỹ thuật Robotics** vẫn hiểu thông suốt 100% dự án đang làm gì, giải quyết bài toán gì, công nghệ phía sau vận hành ra sao, từng tệp tin trong thư mục dùng để làm gì, và cần điều phối đội ra sao để tối đa điểm số từ Vòng 1 đến Chung kết.

---

## PHẦN 1: HIỂU TRỌN VẸN DỰ ÁN TRONG 2 PHÚT (KHÔNG DÙNG THUẬT NGỮ KỸ THUẬT)

### 1.1. Ví dụ đời thường để hình dung ngay V-Mimic Studio là gì

Hãy tưởng tượng bạn muốn dạy một **cánh tay robot** biết cách nhặt linh kiện điện tử hoặc xếp hộp hàng vào đúng ngăn trong nhà máy.

Trước đây, doanh nghiệp chỉ có hai cách làm rất khó khăn:

1. **Cách cũ #1 (Lập trình cứng bằng tọa độ — PLC):** Kỹ sư phải ngồi viết từng dòng tọa độ chính xác đến từng milimét (*"đi sang trái 10cm, hạ xuống 5cm, kẹp lại"*). Nhược điểm chí mạng là chỉ cần hộp hàng trên băng chuyền lệch đi **1–2 cm** hoặc đổi sang mẫu hộp hơi khác một chút, robot sẽ kẹp trượt hoặc đâm vỡ linh kiện.
2. **Cách cũ #2 (Dạy Robot AI bằng điều khiển từ xa — Teleoperation):** Để robot đủ thông minh tự nhìn camera và tự điều chỉnh, người ta phải mua một cánh tay robot thật giá hàng trăm triệu đến vài tỷ đồng, đeo kính thực tế ảo (VR) hoặc cầm tay điều khiển làm mẫu đi làm mẫu lại hàng trăm đến hàng nghìn lần, tốn trung bình **120 đến 340 USD cho mỗi giờ thu dữ liệu** và phải cho dừng dây chuyền sản xuất thật.

**V-Mimic Studio giải quyết bài toán này theo một cách hoàn toàn khác:**

Hãy hình dung V-Mimic Studio giống như một **trường dạy nghề ảo biết tự rút kinh nghiệm trong máy tính cho Robot**. Thay vì mua robot thật để tập làm mẫu, công nhân lành nghề chỉ cần **đứng trước điện thoại hoặc webcam laptop quay một đoạn video 15–30 giây cảnh bàn tay mình thao tác**, đồng thời **nói tiếng Việt giải thích kinh nghiệm** (ví dụ: *"Chỗ đầu nối này vỏ nhựa dễ gãy, tới gần phải đi chậm và kẹp nhẹ tay thôi"*).

Ngay sau đó, phần mềm **V-Mimic Studio** tự động thực hiện 5 việc liên hoàn:

1. **Che mặt bảo mật:** Tự động xóa mờ khuôn mặt và thẻ nhân viên để bảo vệ quyền riêng tư theo luật pháp Việt Nam (Nghị định 13/2023/NĐ-CP).
2. **Nghe và hiểu mẹo nghề:** Tự chuyển giọng nói tiếng Việt thành chữ, tách thao tác thành từng bước nhỏ (*Vươn tới -> Kẹp nhẹ -> Nâng lên -> Đặt vào ô*) và ghi chú lại giới hạn lực an toàn.
3. **Đưa vào nhà xưởng ảo trong máy tính:** Nhận diện cử động bàn tay người (đủ cả xoay úp/ngửa **±180°** và từng đốt ngón tay) và biến nó thành chuyển động của cánh tay robot ảo trong phòng mô phỏng vật lý (có trọng lực, ma sát, va chạm giống hệt đời thật). Từ **1 video gốc**, phần mềm tự động đổi vị trí vật thể hàng trăm kiểu khác nhau để nhân bản thành **hàng trăm bài tập** cho nhiều hãng robot khác nhau.
4. **Kiểm tra chất lượng như thanh tra nhà máy:** Bài tập nào robot ảo làm rơi vật, va đập quá mạnh hoặc đặt sai vị trí sẽ bị hệ thống **gạch bỏ 100%**, đồng thời AI tự giải thích vì sao sai và cách chỉnh lại.
5. **Đóng gói giáo trình chuẩn quốc tế:** Toàn bộ các bài tập đạt chuẩn được đóng gói thành một tệp dữ liệu sạch chuẩn quốc tế (`LeRobotDataset v2.1`), giúp doanh nghiệp nạp vào huấn luyện bộ não Robot AI ngay lập tức.

**Điểm đột phá lớn nhất ở phiên bản `v9.0` — 2 Vòng Lặp Tự Sửa Sai & Tự Học (*Talk · Show · Heal · Remember · Recall*):**

Camera thường (webcam laptop / điện thoại) luôn có lúc bị nhìn lệch chiều sâu hoặc nhầm góc ngón tay. Thay vì bắt người dùng quay lại hàng chục lần, **`v9.0`** hoạt động giống như một người học nghề thông minh qua 2 ví dụ đời thường:

* **Ví dụ 1 — Cử chỉ giao tiếp ("Vẫy tay chào Say Hi"):** Bạn vừa vẫy tay chào vừa nói *"Vẫy tay chào Say Hi bằng tay phải"*, nhưng webcam bị chói sáng nhìn sai khiến bàn tay robot ảo **cụp ngón sai 57° và lật cổ tay 54°**. Nhờ **Vòng lặp 1**, AI đối chiếu lời nói *"Say Hi"* với hình ảnh sai, tự sửa thẳng bàn tay lại (**sai số giảm từ 57° xuống 8°**, giữ nguyên **87,1%** phong cách vẫy riêng của bạn, đạt **20/20 PASS · 94,3/100**), rồi lưu **Quỹ Đạo Vàng** vào **Kho Kinh Nghiệm (`Experience Vault`)**. Sang **Vòng lặp 2**, lần sau bạn chỉ cần giơ tay vẫy chào lại trước camera, hệ thống **tự nhận diện đúng "Say Hi" trong dưới 2 mili-giây** (độ tin cậy **94,0%**, **0** nhận nhầm khi xòe tay đứng yên hay nắm đấm) và bật ngay điệu chào mượt mà chuẩn xác!
* **Ví dụ 2 — Thao tác công nghiệp ("Gắp bóng đỏ bỏ vào rổ đỏ"):** Bạn vừa đưa tay gắp vừa nói *"Gắp quả bóng đỏ bỏ vào hộp đỏ bên trái, nhớ thả nhẹ tay"*, nhưng webcam một ống kính bị lệch độ sâu **5,5 cm ngang và 4,5 cm cao**, khiến bản ghi thô kẹp hụt hoàn toàn (**0/12 PASS**, lệch đích **12,3 cm**). AI tự động suy ra mục tiêu từ câu nói tiếng Việt, sửa quỹ đạo thành động tác **chặn ngón cái trước → kẹp 5 ngón → nhấc cao 11,5 cm vượt thành rổ 4,6 cm → thả đúng tâm rổ đỏ (cách tâm 1,1 cm)**, nhân bản dưới điều kiện nhiễu khắc nghiệt đạt **13/20 PASS (65,0% DR · 86,1/100)**, đồng thời tự ghi nhớ độ lệch cố hữu của webcam (`global_cv_bias`) để các lần quay sau chính xác dần lên!

**Tóm lại trong 1 câu để đi thuyết trình:**
**V-Mimic Studio là "Nhà máy tạo dữ liệu huấn luyện Robot AI có chủ quyền đầu tiên tại Việt Nam" — biến mọi video quay tay kèm lời nói tiếng Việt trên điện thoại/Camera AI sẵn có (0 USD phần cứng) thành dữ liệu huấn luyện Robot AI tự sửa sai, tự học ghi nhớ và đã kiểm định vật lý, giảm hơn 95% chi phí và giữ 100% dữ liệu trong nước trên hạ tầng VNPT AI.**

---

## PHẦN 2: BÀI TOÁN THỊ TRƯỜNG, ĐỐI THỦ & MÔ HÌNH KINH DOANH

### 2.1. Tại sao vấn đề này đang CỰC KỲ NÓNG tại Việt Nam năm 2026?

Những số liệu đã xác thực dưới đây là "vũ khí" quan trọng nhất để thuyết phục Hội đồng Giám khảo ở phần Xác thực vấn đề:

1. **Khủng hoảng thiếu lao động tại các khu công nghiệp (KCN):** Riêng thủ phủ công nghiệp Bắc Ninh đối mặt nhu cầu tuyển dụng vượt **330.000 lao động** (87% là lao động lắp ráp phổ thông), nhưng nguồn đào tạo nghề chỉ đáp ứng chưa tới 1/3. Nhiều nhà máy phải tung **thưởng nhận việc từ 3 đến 8 triệu VNĐ/người**, dẫn đến tình trạng công nhân *"nhảy xưởng ăn thưởng"* (*bonus gaming*). Ngành may mặc cũng chịu tỷ lệ nghỉ việc khoảng **20%/năm**.
2. **Áp lực tăng chi phí lương:** Theo **Nghị định 293/2025/NĐ-CP**, lương tối thiểu vùng tại Việt Nam chính thức tăng **+7,2% từ ngày 01/01/2026** (dự kiến tiếp tục tăng năm 2027), khiến các công đoạn lắp ghép/đóng gói thủ công ngày càng đắt đỏ.
3. **Khoảng trống tự động hóa khổng lồ (IFR World Robotics 2025/2026):** Mật độ robot công nghiệp trung bình toàn cầu đạt **152 robot trên 10.000 công nhân** (Hàn Quốc đạt **1.066**, Singapore **873**, Trung Quốc **193**, Malaysia **101**, Thái Lan **84**). Việt Nam mới chỉ đạt mức trung bình **23–58 robot/10.000 công nhân**, trong khi thị trường robot tại Việt Nam đã đạt quy mô **112 triệu USD** và tăng trưởng nhanh hàng đầu ASEAN (12,8%–15,8%/năm).
4. **Rào cản chủ quyền dữ liệu (Chạm đúng chủ đề *"Sovereign Intelligence, NOW!"*):** Video quay trong dây chuyền sản xuất chứa **bí mật công nghệ của nhà máy** và **hình ảnh cá nhân của công nhân** (chịu sự điều chỉnh của **Nghị định 13/2023/NĐ-CP**). Doanh nghiệp Việt Nam và nhà máy FDI tuyệt đối không thể gửi video dây chuyền lên nền tảng nước ngoài. Chạy trọn gói trên hạ tầng **VNPT AI và VNPT Cloud** giải quyết triệt để rào cản này.

### 2.2. Chiến lược "Một Lõi Công Nghệ — Hai Miền Ứng Dụng"

Đề bài 05 (*Physical AI*) của VNPT AI yêu cầu ứng dụng Robot AI và Camera AI để tự động hóa quy trình, tối ưu vận hành và nâng cao năng suất lao động. Dự án không bó hẹp trong một nhà máy mà mở rộng trên hai miền ứng dụng dùng chung đúng một công nghệ lõi:

| Miền ứng dụng | Khách hàng mục tiêu | Bài toán cụ thể | Giá trị mang lại |
| :--- | :--- | :--- | :--- |
| **Miền 1: Sản xuất tinh xảo (High-Mix Manufacturing)** | Các nhà máy điện tử, lắp ráp linh kiện, phụ trợ ô tô Tier-1/Tier-2 và các công ty tích hợp hệ thống robot (SI) tại Bắc Ninh, Hải Phòng, Bình Dương, Đồng Nai. | Đổi mẫu sản phẩm liên tục theo đơn hàng; robot lập trình cứng bó tay; thuê chuyên gia nước ngoài cài đặt mất 3–4 tuần. | Rút ngắn thời gian dạy kỹ năng mới cho robot từ **4 tuần xuống dưới 1 ngày** mà không cần dừng dây chuyền thật. |
| **Miền 2: Bán lẻ, Kho vận & Dịch vụ (Hệ sinh thái VNPT)** | Các chuỗi bán lẻ, kho chia chọn thương mại điện tử (*micro-fulfillment*), trung tâm bưu chính đã lắp đặt Camera AI (`VNPT SmartVision`). | Công việc gắp hàng, phân loại, đóng gói chia ngăn theo đơn lặp đi lặp lại; nhân sự kho biến động lớn. | Tận dụng ngay hệ thống Camera AI sẵn có để ghi thao tác nhân viên lành nghề và sinh dữ liệu huấn luyện trạm đóng gói tự động. |

### 2.3. Quy mô thị trường (TAM — SAM — SOM) và Mô hình kiếm tiền

1. **TAM (Tổng thị trường toàn cầu):** Thị trường Dữ liệu huấn luyện Robot (*Robot Training Data*) đạt **1,31 tỷ USD năm 2026**, dự báo tăng tốc lên **trên 9,0 tỷ USD** vào giữa thập niên 2030 (tốc độ tăng trưởng kép CAGR **24,5%/năm**). Thị trường Phần mềm AI cho Robotics đạt khoảng **25 tỷ USD năm 2026**.
2. **SAM (Thị trường khả dụng Việt Nam & Đông Nam Á):** Phân khúc phần mềm dữ liệu, mô phỏng và tích hợp tự động hóa tinh xảo ước đạt **85–120 triệu USD/năm**.
3. **SOM (Mục tiêu doanh thu thực tế 24–36 tháng đầu tại Việt Nam):** Phục vụ **30–50 khách hàng B2B tiên phong** (các công ty SI Robotics, nhà máy phụ trợ Tier-2 và đối tác kho vận trong hệ sinh thái VNPT) với gói thuê bao trung bình **3.500–6.000 USD/tháng**, tương đương **1,5–3,0 triệu USD doanh thu định kỳ hằng năm (khoảng 38–75 tỷ VNĐ/năm)**.
4. **3 nguồn doanh thu chính:**
   * **Gói thuê bao phần mềm B2B (SaaS) trên VNPT Cloud:** Gói *Starter* (1.500 USD/tháng cho 2.000 quỹ đạo kiểm định) và gói *Pro Factory* (4.500 USD/tháng, đa robot và huấn luyện Policy).
   * **Gói cài đặt nội bộ bảo mật tuyệt đối (Sovereign On-Premise License):** Đóng gói bằng Docker cài thẳng trong mạng nội bộ nhà máy FDI/tập đoàn lớn (30.000–60.000 USD/năm).
   * **Kênh đối tác chiến lược VNPT & SI:** Bán kèm hệ thống Camera AI `VNPT SmartVision`, hạ tầng GPU `VNPT Cloud` và chia sẻ doanh thu với các đơn vị cung cấp robot công nghiệp.
5. **Hiệu quả hoàn vốn (ROI) cho một nhà máy mẫu (3 trạm thao tác):** Chi phí gói V-Mimic năm đầu khoảng 48.000 USD, so với khoảng 130.000 USD/năm theo phương pháp thu thập dữ liệu cũ cộng chi phí biến động nhân sự -> giúp doanh nghiệp **tiết kiệm khoảng 82.000 USD (hơn 2,1 tỷ VNĐ/năm)** và **hòa vốn sau 4–5 tháng**.

### 2.4. So sánh với các đối thủ trên thế giới (Tại sao V-Mimic khác biệt?)

| Tiêu chí so sánh | Teleop truyền thống (ALOHA / VR) | Thiết bị đeo / cầm tay (UMI / Sunday) | Mô phỏng nặng (NVIDIA Isaac / GR00T) | **V-Mimic Studio (Của đội mình)** |
| :--- | :--- | :--- | :--- | :--- |
| **Chi phí phần cứng thu dữ liệu** | 10.000–100.000+ USD | 500–5.000 USD (phải mua kẹp/găng chuyên dụng) | Kính Apple Vision Pro + máy chủ GPU đắt tiền | **0 USD (dùng điện thoại, webcam, Camera AI có sẵn)** |
| **Kiểm định vật lý tự động** | Không có (dễ lẫn dữ liệu hỏng) | Không có | Có nhưng rất phức tạp, đòi chuyên gia Robotics | **Có (1 nút bấm kiểm định bằng MuJoCo Physics Gate)** |
| **Hiểu lời nói tiếng Việt & Tự sửa sai** | Không | Không | Không | **Có (`VNPT SmartVoice` + `V Swift` Repair + Experience Vault Recall)** |
| **Tuân thủ luật VN & Chủ quyền** | Tự làm thủ công | Gửi video ra máy chủ nước ngoài | Phụ thuộc hạ tầng nước ngoài | **100% VNPT Cloud + Tự xóa mờ mặt theo NĐ 13** |
| **Dùng 1 video cho nhiều robot** | Không (gắn cứng 1 loại robot) | Chỉ khớp 1 loại tay kẹp | Cấu hình khó | **Có (`Shadow 48/24-DOF`, `DexArm-22`, `Panda`, `UR5e`)** |

---

## PHẦN 3: GIẢI MÃ TOÀN BỘ CÔNG NGHỆ PHÍA SAU BẰNG NGÔN NGỮ ĐỜI THƯỜNG

Là Non-Tech Lead, bạn **không cần biết viết code**, nhưng bạn cần hiểu **mỗi công nghệ đóng vai trò gì** trong dây chuyền 5 tầng của V-Mimic Studio để điều phối thành viên kỹ thuật và trả lời tự tin trước Giám khảo.

### 3.1. Kiến trúc 5 Tầng (Ví von như một nhà máy chế biến thực phẩm sạch)

| Tầng hệ thống | Công nghệ cụ thể đứng sau | Vai trò ví von dễ hiểu | Đầu vào -> Đầu ra thực tế |
| :--- | :--- | :--- | :--- |
| **Tầng 1: Tiếp nhận & Bảo mật** | **VNPT SmartVision** (Camera AI) + **VNPT SmartVoice** / `Web Speech vi-VN` | **Cổng an ninh & Thư ký ghi chép:** Tự động che kín mặt/thẻ nhân viên để không lộ thông tin cá nhân, đồng thời nghe trực tiếp lời nói tiếng Việt của công nhân khi làm mẫu. | Video thô + Giọng nói -> Video đã làm mờ mặt (đạt chuẩn NĐ 13) + Văn bản lời hướng dẫn tiếng Việt. |
| **Tầng 2: Hiểu ý định & Sửa sai dẫn đường** | **VNPT LLM V Swift (120B)** + **`VoiceIntentSpec`** + **`14_voice_intent_repair.py`** + **Pydantic / HITL** | **Quản đốc phân xưởng & Bác sĩ sửa thao tác:** AI hiểu bạn muốn làm gì từ lời nói (*Say Hi*, *Gắp bóng đỏ*, *Xoay van*, *Rót cốc*), chạy thử bản gốc trong phòng ảo để phát hiện camera nhìn lệch ở đâu rồi tự sửa lại quỹ đạo mà vẫn giữ phong cách tay người. | Video ẩn danh + Lời nói -> Mục đích chuẩn hóa (JSON) + Bản đối chiếu Trước/Sau AI sửa + Quỹ đạo đã chữa lành. |
| **Tầng 3: Bắt cử động tay ±180° & Nhân bản** | **MediaPipe 2D+3D Phalanx Fusion** + **Shadow Hand E3M5 48-DOF** + **Piecewise MimicGen** | **Kính bắt chuyển động 3D & Phòng tập ảo:** Nhận diện cả 2 tay, xoay úp↔ngửa **±180°** và từng đốt ngón ở tốc độ 1.0× thời gian thực. Từ **1 lần quay**, phần mềm nhân bản thành **30–300 lượt mô phỏng** đổi vị trí/ma sát/khối lượng cho nhiều dòng robot (`Shadow 48/24-DOF`, `DexArm-22`, `Panda`, `UR5e`). | 1 video tay người -> 30–300 quỹ đạo mô phỏng đa hình thái có độ nhiễu thực tế. |
| **Tầng 4: Thanh tra vật lý & Kho Kinh Nghiệm** | **MuJoCo Physics Gate** + **5-Axis AI Critic (`V Flash`)** + **Experience Vault (`15_experience_vault.py`)** | **Trạm KCS & Sổ tay kinh nghiệm:** Loại bỏ 100% mẫu làm rơi vật/quá lực, chấm điểm 5 trục để chọn lượt tốt nhất (Best-of-N), lưu **Quỹ Đạo Vàng** + chữ ký động học 16 chiều + độ lệch webcam (`EMA`) để lần sau tự nhớ và chạy thẳng (`< 2 ms/frame`). | Lô quỹ đạo thô -> Tập sạch 100% đạt chuẩn + **Quỹ Đạo Vàng** trong Kho Kinh Nghiệm + Recall tức thì. |
| **Tầng 5: Đóng gói & Dạy bộ não Robot** | **VNPT LLM V Flash (35B)** + **Hugging Face LeRobotDataset v2.1** + **ACT / MLP Policy** | **Bộ phận đóng gói xuất khẩu & Huấn luyện AI:** Tự động viết báo cáo QA và xuất gói dữ liệu chuẩn quốc tế `LeRobot` (gồm video `.mp4`, bảng `.parquet`, tên khớp thật `lh_*/rh_*` và `meta/voice_intent.json`) sẵn sàng nạp lên Google Colab huấn luyện mạng AI điều khiển robot. | Tập quỹ đạo sạch -> Tệp `.zip` chuẩn quốc tế `LeRobotDataset v2.1` + Mô hình Robot AI tự hành trên bố cục mới. |

### 3.2. Chiến lược thông minh cho đội Sinh viên năm 1: "85% Sẵn Có — 15% Huấn Luyện Nhẹ"

Nhiều bạn không chuyên kỹ thuật thường lo sợ: *"Sinh viên năm 1 làm sao tự tạo được AI điều khiển robot từ con số 0?"*

Bí quyết thành công của đội là **không tự đi chế tạo lại bánh xe**:

1. **85% hệ thống dùng công nghệ đỉnh cao đã có sẵn & hệ sinh thái VNPT AI:** Không cần tự huấn luyện AI nhận diện khuôn mặt (`VNPT SmartVision`), không cần tự huấn luyện AI nghe tiếng Việt (`VNPT SmartVoice`), không cần tự huấn luyện LLM hiểu ý định và chấm điểm (`VNPT V Swift` & `V Flash`), không cần tự huấn luyện AI nhận diện 21 khớp tay (`Google MediaPipe`), và không cần tự lập trình vật lý trọng lực/va chạm (`MuJoCo / robosuite`).
2. **Giá trị sáng tạo độc quyền của đội nằm ở "Hệ thống kết nối, Sửa sai bằng lời nói, Kho Kinh Nghiệm & Kiểm định vật lý":** Biến các mảnh ghép rời rạc đó thành một nhà máy dữ liệu tự học khép kín không cần phần cứng.
3. **15% còn lại là huấn luyện nhẹ (Imitation Learning):** Mạng AI học bắt chước (`ACT Policy` hoặc `MLP Policy`) có kích thước rất nhỏ, chỉ cần dữ liệu sạch do chính V-Mimic tạo ra và chạy huấn luyện trên **GPU T4 miễn phí của Google Colab** trong khoảng 20–30 phút (đội đã chuẩn bị sẵn sổ tay `src/colab_train_act.ipynb` chỉ việc bấm chạy!).

### 3.3. Kiến trúc Multi-Embodiment & 2 Vòng Lặp Tự Sửa Sai – Tự Học (`v7.0`–`v9.0`)

Các phiên bản từ **`v7.0` đến `v9.0`** giải quyết triệt để mọi nút thắt lớn nhất của Physical AI từ camera thường:

1. **Bàn thao tác 2 tay cố định `Bimanual Shadow Hand E3M5` (48-DOF · 12 cảm biến xúc giác · 5 Map 3D):** Dùng trực tiếp bản vẽ CAD STL thật (Apache-2.0 từ Google DeepMind) với 2 chế độ (`Khóa cẳng tay` trên ray trượt titan mượt và `2 Tay vươn gắp`), hỗ trợ **xoay đủ ±180° Tay Ngửa (`0°`) ↔ Nghiêng (`90°`) ↔ Tay Úp (`180°`)** trên cả góc nhìn **Front Cam** lẫn **Top-Down Cam**, kèm hợp nhất **2D+3D Phalanx Fusion 1.0× thời gian thực** (128 ms nắm hết biên độ 5 ngón).
2. **Vòng lặp 1 — Tự sửa sai dẫn đường bằng lời nói (`src/14_voice_intent_repair.py`):** Thu giọng nói tiếng Việt trực tiếp lúc quay → `VNPT V Swift` ground mục tiêu thật (`VoiceIntentSpec`) → chạy lại bản gốc trong MuJoCo để chẩn đoán lỗi CV/độ sâu webcam → tự sửa sai bảo toàn phong cách (kể cả chiến lược **Thumb-Backstop-First 5-Finger Pick-Lift-Drop** nhấc bóng `11,5 cm` vượt thành rổ `4,6 cm`) → nhân bản song song với **piecewise MimicGen** (`w=1.0` tới `t=0.60`, giảm mượt về `0.0` tại `t=0.82`) → **`VNPT V Flash` AI Critic 5 trục** chấm chọn Best-of-N và xuất video đối chiếu **`before_raw.mp4` vs. `best_rollout.mp4`**.
3. **Vòng lặp 2 — Kho Kinh Nghiệm Tự Học & Live Recall (`src/15_experience_vault.py`):** Tự động lưu **Quỹ Đạo Vàng 48-DOF**, chữ ký CV 16 chiều (bản thô + bản sửa) và học dần độ lệch cố hữu của webcam (`global_cv_bias`, EMA `α=0,35`). Lần sau người dùng lặp lại động tác đã học, **`LiveSkillRecognizer`** (`< 2 ms/frame`, cửa sổ trượt 24 khung, chống rung Hysteresis 5 khung, cổng lọc biên độ chống nhận nhầm) tự bật badge **`RECALL ĐÃ HỌC`** và chạy mượt Quỹ Đạo Vàng.
4. **Hỗ trợ đồng bộ cả `ShadowHand-24`, `DexArm-22` lẫn Cobot 2 ngón (`Panda`, `UR5e`, `SO-101`):** Cùng một đầu vào camera xuất được sang tay nhân hình cao cấp (để giải thao tác khéo léo trong lòng bàn tay) lẫn Cobot 2 ngón công nghiệp (tối ưu chi phí cho hơn 85% nhà máy SME Việt Nam).

---

## PHẦN 4: CÁC KẾT QUẢ THỰC NGHIỆM THẬT ĐÃ ĐẠT ĐƯỢC (ĐỌC HIỂU ĐỂ ĐI THUYẾT TRÌNH)

Điểm khiến **V-Mimic Studio v9.0** vượt trội hoàn toàn so với các bài thi chỉ dừng ở mức "vẽ slide ý tưởng" tại Vòng 1 là đội đã **lập trình chạy thật toàn bộ lõi hệ thống trên máy tính** (`21/21 pytest PASS`) và có **8 bằng chứng định lượng rõ ràng**:

| Hạng mục kiểm chứng thật | Mô tả bằng ngôn ngữ dễ hiểu | Con số đo được thực tế | Ý nghĩa thuyết phục Giám khảo |
| :--- | :--- | :--- | :--- |
| **1. `v9.0` Voice-Guided AI Repair & Live Recall (`Say Hi` + `Ball Sorting`)** | Thử 2 tình huống webcam lỗi nặng: (A) *"Say Hi"* bị CV cụp ngón 57° & lật cổ tay 54°; (B) *"Gắp bóng đỏ bỏ rổ đỏ"* lệch độ sâu 5,5 cm ngang & 4,5 cm cao. | **Say Hi:** Thô **`0/12 (0%)`** → AI sửa **`20/20 (100% · 94,3đ)`**, sai số **`57°→8°`**, bảo toàn phong cách **`87,1%`**, Recall **`94,0%` (`0` FP)**.<br/>**Gắp bóng đỏ:** Thô **`0/12 (0% · 12,3 cm)`** → AI sửa **`13/20 (65,0% DR · 86,1đ)`**, cách tâm rổ **`1,1 cm`**, bảo toàn **`95,2%`**, EMA học `2` mẫu. | **Vũ khí công nghệ khác biệt nhất:** Biến video lỗi của webcam rẻ tiền thành dữ liệu chuẩn & tự thông minh hơn sau mỗi lần dạy! |
| **2. `Bimanual Shadow 48-DOF` — Zero-Code Skill Factory** | Tự bấm quay bài Sắp xếp bóng 2 tay (48 bậc tự do, 12 xúc giác) rồi nhân bản song song 30 lượt có xáo trộn vị trí/ma sát trên MuJoCo. | **`22/30 PASS (73,3%)`** · Điểm **`98,4/100`** · **`1.410 frames LeRobot v2.1`** mang tên khớp thị trường `lh_*/rh_*`. | Tự dạy kỹ năng mới 0 cần viết code, xuất thẳng định dạng thương mại `Shadow E3M5`, `Inspire`, `LEAP Hand`. |
| **3. `ShadowHand-24` — 4 Kỹ năng Tinh xảo & OOD** | Kiểm định 4 kỹ năng trong lòng bàn tay: Lật khối 6 màu (`124,6°`), Vặn van 3 chấu (`107,2°`), Kẹp chốt 18mm (`12,8mm`), Rót cốc (`3/3` bi) + nhiễu OOD. | **`18/20 PASS (90,0%)`** · **OOD `11/12 PASS (91,7%)`** · `LeRobot v2.1` (`26-DOF + 6 xúc giác`). | Chứng minh bàn tay 5 ngón thật làm được thao tác phức tạp vượt xa việc đóng-mở đơn giản. |
| **4. `DexArm-22` (5 Ngón) — 4 Kỹ năng Công nghiệp** | Cánh tay 6-DOF + Bàn tay 5 ngón 16-DOF chạy 4 kỹ năng (`ColorSort`, `KittingPack`, `PrecisionStack`, `PushAlign`) + OOD T1–T3. | **`20/20 PASS (100%)`** (sai số IK **`0,40–0,53 mm`**, **48 FPS** CPU) · **OOD `12/12 PASS (100%)`** · `1.134 frames`. | Bền vững tuyệt đối dưới nhiễu vật lý và xuất thẳng dữ liệu 22-DOF chuẩn Hugging Face. |
| **5. Tác vụ đóng gói Đề bài 05 (`PickPlaceCan`)** | Robot `Franka Panda` tự gắp chiếc lon/hộp hàng, nhấc vượt qua vách ngăn và đặt gọn vào đúng ô phân loại trong kho. | **`5/5 PASS (100%)`**, sai số trung bình **`8,78 mm`**, lực kẹp êm **`20,1–20,5 N`**. | Chứng minh giải quyết trực tiếp bài toán hậu cần, bán lẻ và đóng gói của Đề bài 05. |
| **6. Chuyển đổi đa hãng robot (`Cross-Embodiment`)** | Chạy cùng 1 quy trình trên 2 loại robot khác hãng (`Franka Panda` & `UR5e + Robotiq`), cố tình trộn 2 bài lỗi để thử cổng lọc. | **`8/10 PASS (80%)`**, sai số **`7,6–8,2 mm`**, chặn sạch **`2/2 bài lỗi`**, tự sinh chẩn đoán `VNPT V Swift`. | Chứng minh 1 video người dùng được cho nhiều hãng robot và cổng lọc lỗi hoạt động thật. |
| **7. Thực nghiệm đối chứng học máy vòng kín (`Ablation`)** | So sánh 3 bộ não Robot AI trên **12 vị trí hoàn toàn mới (Unseen)**: 2 mẫu gốc vs. 25 mẫu chưa lọc vs. 25 mẫu lọc qua Physics Gate. | 2 mẫu gốc: **`0,0%`** → 25 mẫu chưa lọc: **`41,7%`** → **V-Mimic Full: `91,7% (11/12 · Q-Score 95,8%)`**. | **Bằng chứng khoa học lõi:** Cổng lọc vật lý Physics Gate giúp tăng thêm **`+50,0%`** hiệu năng học! |
| **8. Kiểm thử bền vững điều kiện khắc nghiệt (`OOD T0–T3`)** | Thi 40 bài khó: vị trí mới (`T0`), giảm 25% ma sát (`T1`), nhiễu camera 3mm (`T2`), và kết hợp (`T3`). | Trung bình **`82,5% (33/40)`** (T0: **80%**, T1: **70%**, T2: **100%**, T3: **80%**). | Chứng minh mạng AI học được kỹ năng bền vững ngoài điều kiện lý tưởng. |

---

## PHẦN 5: BẢN ĐỒ TOÀN BỘ TỆP TIN TRONG DỰ ÁN (GIỚI THIỆU TỪNG FILE MỘT)

Dưới đây là danh mục đầy đủ **mọi thư mục và từng tệp tin** đang có trong kho dự án `d:\[Project] VNPT-AI` (và trên GitHub), giúp Lead biết chính xác tệp nào dùng để làm gì, gửi cho ai và khi nào cần sửa.

### 5.1. Nhóm Thư Mục Gốc — Tài Liệu Nền Tảng, Triển Khai Cloud & Nghiên Cứu Gốc

| Tên tệp | Loại tệp | Giải thích dễ hiểu tệp này làm gì | Lead dùng khi nào? |
| :--- | :--- | :--- | :--- |
| `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md` | Cẩm nang bàn giao | Chính là tài liệu toàn diện từ A đến Z bạn đang đọc (bản Markdown `v9.0` trên GitHub). | Đọc đầu tiên khi tiếp nhận vai trò Lead. |
| `README.md` | Trang bìa kho code | Trang giới thiệu tổng quan dự án `v9.0`, quy trình 4 bước và lệnh mở nhanh. | Giới thiệu nhanh dự án cho thành viên kỹ thuật hoặc Giám khảo xem GitHub. |
| `CHANGELOG.md` | Nhật ký phiên bản | Ghi lại lịch sử cập nhật chi tiết từ **`v0.1` đến `v9.0`**. | Theo dõi đội đã nâng cấp những gì qua từng ngày. |
| `DEPLOY_FREE_CLOUD.md` | Hướng dẫn Cloud 0 USD | Hướng dẫn 3 cách đưa Live Studio 3D `v9.0` (kèm mic tiếng Việt) lên mạng **0 USD không cần thẻ** (Cloudflare Tunnel · Colab · Render). | Mở link cho BGK/bạn bè dùng thử trực tiếp từ xa. |
| `start_public_studio.bat` & `launch_public_studio.ps1` | Script 1-Click HTTPS | Bấm đúp để tự tải `cloudflared`, bật FastAPI 48-DOF và copy link `https://xxxx.trycloudflare.com` (30 FPS) vào Clipboard. | Dùng khi thuyết trình trực tiếp cần link HTTPS thật nhanh. |
| `deploy_colab_live_studio.ipynb` | Colab Live Studio | Mở nguyên bản V-Mimic Studio trên Google Colab miễn phí (12,7 GB RAM · 2 vCPU). | Dùng khi không muốn chạy server trên laptop cá nhân. |
| `render.yaml` & `vercel.json` | Cấu hình Cloud | `render.yaml` chạy Live Studio `VMIMIC_CLOUD_LITE=1` 24/7 trên Render Free; `vercel.json` tự xuất bản `web_showcase/` lên Vercel. | Tự động hóa triển khai website và backend miễn phí. |
| `01_competition_playbook.md` | Nghiên cứu thể lệ | Luật chơi VNPT AI Hackathon 2026, lịch trình, giải thưởng và thang điểm 100 Vòng 1 & Vòng 2. | Tra cứu luật thi và kiểm tra sót tiêu chí. |
| `02_benchmark_competitions.md` | Nghiên cứu đối chiếu | Phân tích các cuộc thi Physical AI quốc tế và bài học từ đội Quán quân năm trước (*Quarter Zip*). | Học chiến thuật thuyết trình & tạo ấn tượng với BGK. |
| `03_market_and_sota_research.md` | Nghiên cứu thị trường | Kho số liệu thị trường lao động VN 2026, TAM–SAM–SOM, đối thủ toàn cầu và xu hướng Physical AI. | Đối chiếu nguồn số liệu khi BGK hỏi sâu. |
| `04_winning_solution_and_tech_architecture.md` | Thiết kế giải pháp | Phân tích sâu kiến trúc 5 tầng, tích hợp 4 dịch vụ VNPT AI và quản trị rủi ro kỹ thuật. | Hiểu chiều sâu công nghệ phía sau Proposal. |
| `05_execution_roadmap_and_templates.md` | Lộ trình & Phản biện | Lộ trình 16 ngày chạy nước rút, kịch bản Demo 10 phút và **12 câu hỏi phản biện gắt nhất**. | Luyện tập hỏi-đáp (Q&A) trước Chung kết. |
| `06_open_source_references_and_training_guide.md` | Hướng dẫn nguồn mở | Danh sách thư viện nguồn mở sạch bản quyền (MIT/Apache 2.0) và hướng dẫn train nhẹ. | Chứng minh dự án sạch bản quyền & khả thi. |
| `Dockerfile` | Tệp đóng gói hệ thống | Đóng gói `V-Mimic Web Studio` (kèm `assets/` Shadow Hand CAD, `libosmesa6-dev`, cổng `7860`/`8000`) chạy trên VNPT Cloud hoặc On-Premise. | Tiêu chí triển khai & mở rộng Vòng 2. |
| `.env.example` & `.gitignore` | Bảo mật & Lọc Git | Mẫu tên biến API VNPT AI (không chứa mật khẩu thật) và quy tắc lọc tệp nặng/nhạy cảm khỏi GitHub. | Cắm API Key thật ở Vòng 2 an toàn. |

### 5.2. Nhóm `proposal_round1/` — Trọn Bộ Hồ Sơ Nộp Chính Thức Vòng 1 (Hạn 26/12/2026)

| Tên tệp / thư mục | Giải thích dễ hiểu tệp này làm gì | Trạng thái & Cách dùng |
| :--- | :--- | :--- |
| `Proposal_V-Mimic_Studio_VNPT_AI_2026.docx` | **TỆP NỘP CHÍNH #1:** Bản Đề xuất Ý tưởng Word hoàn chỉnh **`v9.0`** (~4.050 từ, 0 nhãn điểm thi), định dạng **thuần trắng đen chuẩn học thuật** (Times New Roman, 0 màu, 0 bullet, 0 icon, 0 header/footer), nhúng đủ **7 hình trắng đen 300 DPI** (gồm 4 bản vẽ CAD/Cơ chế thật & biểu đồ). | Chạy `finalize_submission.py` điền tên đội, xuất thêm `.pdf` và nộp! |
| `Slide_V-Mimic_Studio_VNPT_AI_2026.pptx` | **TỆP NỘP CHÍNH #2:** Bộ **12 Slide Keynote 16:9 (`v9.0`)** thẩm mỹ cao (xen kẽ Dark Cinema & Off-White Swiss Grid, 4 plate CAD/Cơ chế + số liệu `v9.0` Voice Repair & Experience Vault Live Recall, 0 tràn chữ, 0 nhãn điểm thi). | Kiểm tra tên đội ở Slide 1 & Slide 12 là trình chiếu ngay. |
| `V-Mimic_PoC_Highlight.mp4` | **TỆP NỘP CHÍNH #3:** Video kể chuyện **Full HD 1080p · 30 FPS · 95,3 giây · 8 Hồi**, kết hợp đồ họa động + Animation 3D MuJoCo CAD thật + giọng thuyết minh Việt tự nhiên **`vi-VN-NamMinhNeural`** & nhạc nền (`-22 dB`). | Tải lên YouTube (Unlisted) hoặc Google Drive mở quyền xem công khai. |
| `V-Mimic_PoC_Highlight_silent.mp4` & `video_voiceover_script.txt` | Bản video không tiếng và kịch bản lời thuyết minh tiếng Việt chuẩn 8 hồi. | Dự phòng nếu đội muốn tự thu âm giọng thật. |
| `proposal_v_mimic_full.md` | Tệp Markdown nguồn của Proposal Word (sửa ở đây rồi xuất lại Word để không hỏng định dạng). | Nguồn nội dung duy nhất cho Proposal. |
| `CHECKLIST_NOP_BAI_VONG_1.md` | Danh sách kiểm tra bắt buộc trước khi bấm nộp Vòng 1 (đủ 18 tuổi, link ẩn danh, QR, `21/21 pytest PASS`). | **Lead rà từng dấu tick** trước khi Submit! |
| `survey_validation_questions.md` | Bộ 8 câu hỏi khảo sát nhanh gửi kỹ sư/giảng viên lấy thêm trích dẫn thực tế. | Bổ sung trích dẫn xác thực nếu cần. |
| `slide_outline_and_script.md` | Dàn ý chi tiết **12 Slide Keynote**, kịch bản **8 hồi Video 1080p** & kịch bản **Live Demo `v9.0` (*Talk·Show·Heal·Recall*)**. | Lead dùng để tập thuyết trình mượt mà. |
| `figures_bw/` (9 ảnh) & `figures_color/` (5 ảnh) | Kho ảnh trắng đen 300 DPI nhúng Word (5 biểu đồ + 4 plate CAD/Cơ chế) và biểu đồ màu 300 DPI nhúng Slide. | Tự động nhúng khi chạy script xuất hồ sơ. |
| `visual_plates/` (4 ảnh `1920×1080`) | 4 bản vẽ CAD cơ khí thật & cơ chế hoạt động (`plate_01..04.png`). | Dùng trong Slide Keynote, Proposal & Showcase. |
| `motion_graphics/` (4 video MP4) | 4 video đồ họa chuyển động 3D lặp mượt (`motion_01..04.mp4`, tổng 2,68 MB). | Nhúng trực tiếp lên Website Showcase & Pitch Video. |

### 5.3. Nhóm `team_docs/` — Bộ Tài Liệu Giao Tiếp Nội Bộ & GVHD (Thuần Trắng Đen)

| Tên tệp | Giải thích dễ hiểu tệp này làm gì | Gửi cho ai? |
| :--- | :--- | :--- |
| `01_Thu_Moi_GVHD_VNPT_AI_2026.docx` | Thư mời Giảng viên Hướng dẫn trang trọng, gọn đúng **1 trang A4 thuần trắng đen** (`v9.0`), nêu rõ kết quả đo thật & 3 mốc góp ý ngắn. | Lead điền tên Thầy/Cô rồi gửi mời GVHD. |
| `02_Tong_Quan_Du_An_Cho_Thanh_Vien.docx` | Cẩm nang hiểu nhanh dự án **`v9.0`** cho thành viên (tóm tắt 30s, quy trình + 2 vòng lặp tự sửa sai, kết quả đo thật, 10 thuật ngữ). | Gửi tất cả thành viên đọc thống nhất cách hiểu. |
| `03_Phan_Cong_Cong_Viec_Va_Lich_Trinh_Team.docx` | Phân công 4 vai trò chính, 3 quy tắc bắt buộc của BTC, lịch trình 22/12–07/01 & lệnh chạy `v9.0`. | Lead dùng để họp chia việc. |
| `04_Nhat_Ky_Cap_Nhat_Du_An.docx` | Bản Word thuần trắng đen báo cáo tiến độ từ **`v0.1` đến `v9.0`** kèm đầu việc chốt nộp Vòng 1. | Gửi cho cả đội và GVHD nắm tiến độ mới nhất. |
| `05_Cam_Nang_Ban_Giao_Du_An_A_Den_Z_Cho_Lead.docx` | **Bản Word thuần trắng đen của chính Cẩm nang A-to-Z `v9.0` này**. | Tài liệu gối đầu giường của Non-Tech Lead. |
| `zalo_update_message.txt` | Tin nhắn thông báo cập nhật tiến độ `v9.0` đã soạn sẵn ngắn gọn, rõ ý. | Lead copy-paste thẳng vào nhóm Zalo của đội. |

### 5.4. Nhóm `web_showcase/` — Website Trưng Bày Obsidian Minimalist (Triển Khai Vercel / Netlify)

| Tên tệp / thư mục | Giải thích dễ hiểu tệp này làm gì | Lưu ý sử dụng |
| :--- | :--- | :--- |
| `index.html`, `styles.css`, `app.js`, `data.js` | Trang **V-Mimic Showcase Portal** phong cách **Obsidian Minimalist (`#030305`)** gồm: Official Pitch Reel 720p, **4 Video Đồ họa 3D lặp mượt**, Lightbox phóng to, **15+ video MuJoCo thật**, bảng **Ablation `v9.0` Voice Repair & Experience Vault Live Recall**, bảng OOD và **Máy tính ROI tương tác**. | Tự deploy lên **Vercel** qua `vercel.json` hoặc mở trực tiếp `index.html` offline. |
| `studio_config.js` | Cấu hình đường link Live Studio 3D backend (`window.VMIMIC_STUDIO_URL`) gắn vào nút CTA trên trang Showcase. | Dán link Render / Cloudflare Tunnel khi muốn mở trực tiếp từ trang Vercel. |
| `assets/` (`videos/`, `motion/`, `plates/`) | Chứa trọn bộ video PoC 720p, 4 video đồ họa 3D (`motion_01..04.mp4`), 4 ảnh bản vẽ CAD tĩnh và 15+ video mô phỏng rollout thật. | Tải nhanh mượt trên cả điện thoại 4G. |
| `DEPLOY_GUIDE.md` | Hướng dẫn triển khai trang Showcase tĩnh lên **Vercel**, **Netlify Drop** hoặc **GitHub Pages**. | Gắn link HTTPS vào Proposal và Slide 12. |

### 5.5. Nhóm `src/` — Mã Nguồn Phần Mềm & Công Cụ Tự Động Hóa (`01`..`15`)

| Tên tệp trong `src/` | Phân loại | Giải thích dễ hiểu tệp code này làm gì |
| :--- | :--- | :--- |
| `01_privacy_and_vnpt_adapter.py` | Lõi AI & VNPT | Lớp kết nối chuẩn cho cả **4 dịch vụ VNPT AI** (`SmartVision` NĐ 13, `SmartVoice STT`, `V Swift` tách bước + **ground mục tiêu `VoiceIntentSpec`** + chẩn đoán lỗi, `V Flash` **5-Axis AI Critic** + báo cáo QA) khóa cứng JSON bằng `Pydantic Schema`. |
| `02_hand_to_robosuite.py` | Lõi Robotics | Nhận diện 21 khớp tay bằng `MediaPipe`, điều khiển cánh tay robot trong `MuJoCo / robosuite`. |
| `03_synthetic_multiplier.py` | Lõi Nhân bản | Nhân bản quỹ đạo đa robot (`Panda`, `UR5e`), lọc qua **Physics Verification Gate** & chẩn đoán mẫu lỗi `V Swift`. |
| `04_export_lerobot.py` | Lõi Đóng gói | Xuất bộ dữ liệu chuẩn quốc tế **Hugging Face `LeRobotDataset v2.1`** (`Parquet + MP4 + JSON`). |
| `05_round1_ablation_benchmark.py` | Thực nghiệm | Chạy benchmark `PickPlaceCan` (5/5 PASS) và thí nghiệm Ablation vòng kín 3 chiều (`0% → 41,7% → 91,7%`). |
| `06_human_to_robot_splitscreen.py` | Demo trực quan | Quay tay thật trước webcam hoặc DroidCam iPhone, xuất video chia đôi màn hình kèm làm mờ mặt NĐ 13. |
| `07_five_finger_retargeting_preview.py` | Preview 5 ngón | Mô phỏng bàn tay 5 ngón 16-DOF trình diễn các thế cầm nắm cơ bản. |
| `08_ood_robustness_suite.py` | Kiểm thử OOD | Chạy 40 bài kiểm tra độ bền vững dưới 4 cấp nhiễu T0–T3 theo chuẩn SimplerEnv. |
| `09_dexterous_arm_skills.py` | Lõi `DexArm-22` | Cánh tay 6-DOF + Bàn tay 5 ngón 16-DOF (20/20 PASS · OOD 12/12 · LeRobot 22-DOF). |
| `10_shadow_dexpilot_retargeting.py` | Lõi `Shadow-24` | Tích hợp **Shadow Hand E3M5 CAD Apache-2.0**, DexPilot/AnyTeleop IK, One-Euro Filter & 6 vùng xúc giác. |
| `11_shadow_dexterous_skills.py` | Benchmark 24-DOF | Kiểm định 4 kỹ năng tinh xảo (`18/20 PASS · OOD 11/12`). |
| `12_bimanual_shadow_workstation.py` | **Lõi 2 Tay 48-DOF** | Bàn thao tác **2 Tay Shadow Hand E3M5 (48-DOF, 12 xúc giác)**, 5 Map 3D, **±180° Tay Ngửa↔Úp**, Ray trượt `Khóa cẳng tay` / `2 Tay vươn gắp` & 2D+3D Phalanx Fusion 1.0×. |
| `13_skill_factory_engine.py` | **Nhà Máy Zero-Code** | Kết nối trọn luồng **`v9.0`**: lọc mượt → gọi `14_voice_intent_repair.py` → nhân bản song song **piecewise MimicGen** → chọn Best-of-N (`5-Axis Critic`) → lưu **`15_experience_vault.py`** → xuất `LeRobot v2.1` kèm `before_raw.mp4` & `meta/voice_intent.json`. |
| `14_voice_intent_repair.py` | **AI Tự Sửa Sai (`v9.0`)** | Danh mục ngữ nghĩa 3D theo từng Map, chạy lại bản gốc chẩn đoán lỗi, **AI sửa sai bảo toàn phong cách** (*Say Hi* emote + **Thumb-Backstop-First 5-Finger Pick-Lift-Drop** vượt thành rổ 4,6 cm) & chấm điểm 5 trục. |
| `15_experience_vault.py` | **Kho Kinh Nghiệm (`v9.0`)** | Lưu trữ bền vững **Quỹ Đạo Vàng 48-DOF**, chữ ký CV 16 chiều, hiệu chỉnh độ lệch webcam **EMA `global_cv_bias`** & **`LiveSkillRecognizer` (`< 2 ms/frame`, hysteresis 5 khung, 0 FP)**. |
| `studio_server.py` & `studio_ui/` | **Web Studio v9.0** | FastAPI lazy-boot (`/health v9.0`), Browser Webcam WebSocket `/ws/camera`, **Mic tiếng Việt `vi-VN`**, 4 chip câu mẫu, badge **`RECALL ĐÃ HỌC`**, bảng **Kho Kinh Nghiệm** & nút xem **Sau Sửa / Trước Sửa** theo phong cách Obsidian Minimalist. |
| `run_v90_ablation_and_qa.py` | Ablation `v9.0` | Chạy thật kiểm chứng `v9.0` trên MuJoCo xuất JSON & ảnh đối chiếu Trước/Sau. |
| `generate_engineering_plates.py` & `generate_motion_graphics.py` | Đồ họa CAD & 3D | Xuất 4 bản vẽ tĩnh `1920×1080` (`plate_01..04.png`) và 4 video đồ họa 3D lặp mượt (`motion_01..04.mp4`). |
| `generate_proposal_figures.py` | Biểu đồ 300 DPI | Vẽ tự động bộ biểu đồ trắng đen & màu từ số liệu thật. |
| `export_proposal_docx.py` & `export_team_and_advisor_docs.py` | Xuất Word Trắng Đen | Tự động chuyển Markdown thành `.docx` **thuần trắng đen** (0 màu, 0 bullet, 0 icon, 0 header/footer). |
| `export_pitch_pptx.py` | Xuất 12 Slide | Xuất tự động bộ **12 Slide Keynote `v9.0`** từ số liệu JSON thật (`ablation_results.json` + `v90_repair_and_recall_ablation.json`). |
| `render_poc_video.py` | Dựng Video 1080p | Dựng Video PoC **Full HD 1080p · 95,3s · 8 Hồi** kèm giọng Việt Neural TTS `vi-VN-NamMinhNeural` & nhạc nền. |
| `build_showcase_assets.py` & `finalize_submission.py` | Đồng bộ & Chốt 1-Lệnh | Cập nhật asset Showcase và điền Tên đội/QR rồi xuất đồng bộ toàn bộ Word & Slide chỉ bằng 1 lệnh! |
| `colab_train_act.ipynb` & `requirements.txt` | Colab & Thư viện | Sổ tay train `ACT Policy` miễn phí trên Colab T4 và danh sách thư viện Python. |

### 5.6. Nhóm `tests/` & `outputs/` — Kiểm Thử Tự Động & Kho Kết Quả Chạy Thật

| Tên tệp / thư mục | Giải thích dễ hiểu tệp này làm gì |
| :--- | :--- |
| `tests/test_pipeline.py` | **21 bài kiểm thử tự động (`21/21 pytest PASS`)** rà soát từ bảo mật NĐ 13, `DexArm-22`, `Shadow-24`, `Bimanual 48-DOF`, xoay ±180°, Browser WebSocket `/ws/camera`, **độ súc tích Proposal & 0 nhãn điểm thi**, cho tới **Voice Repair + Experience Vault + Live Recall `< 2 ms`**. |
| `outputs/benchmark_v1/v90_repair_and_recall_ablation.json` | Số liệu thực nghiệm gốc **`v9.0`** cho 2 kịch bản (*Say Hi* `0%→100%` & *Gắp bóng đỏ* `0%→65% DR`) và Recall `94,0%`. |
| `outputs/benchmark_v1/ablation_results.json` | Số liệu thực nghiệm gốc của `PickPlaceCan`, `Shadow-24`, `DexArm-22`, Ablation `0%→91,7%` và OOD T0–T3 `82,5%`. |
| `outputs/simulation_library/` | Kho lưu các thẻ kỹ năng đã qua AI sửa sai & nhân bản (video Trước/Sau + gói `LeRobot v2.1 .zip`). |
| `outputs/experience_vault/` | Kho Kinh Nghiệm bền vững chứa Quỹ Đạo Vàng 48-DOF, chữ ký CV 16 chiều & sai lệch webcam `global_cv_bias`. |
| `outputs/human_proof/` & `outputs/synthetic_run/` | Video gốc kiểm chứng tay người -> robot và nhật ký chạy đa robot `Panda` / `UR5e`. |

---

## PHẦN 6: TỪ ĐIỂN 28 THUẬT NGỮ A ĐẾN Z CHO NON-TECH LEAD

Nếu trong lúc họp đội hoặc lúc Giám khảo đặt câu hỏi xuất hiện bất kỳ từ tiếng Anh kỹ thuật nào, Lead chỉ cần tra bảng sau:

| Thuật ngữ | Nghĩa dễ hiểu bằng ngôn ngữ đời thường |
| :--- | :--- |
| **1. Physical AI** | Trí tuệ nhân tạo biết nhìn thế giới thực, hiểu quy luật vật lý (nặng/nhẹ, trơn/nhám, va chạm) để điều khiển robot làm việc thật. |
| **2. Sovereign AI (AI có chủ quyền)** | AI được xây dựng, vận hành và lưu trữ dữ liệu hoàn toàn trên hạ tầng nội địa (VNPT AI / VNPT Cloud) do người Việt làm chủ. |
| **3. Teleoperation (Teleop)** | Cách thu dữ liệu cũ: con người đeo kính VR hoặc cầm cần điều khiển để lái robot thật từng động tác một (120–340 USD/giờ). |
| **4. Zero-Hardware Data Collection** | Thu thập dữ liệu huấn luyện robot không cần mua phần cứng robot, chỉ dùng điện thoại, webcam hoặc Camera AI sẵn có. |
| **5. Camera AI / VNPT SmartVision** | Phần mềm AI gắn vào camera nhà máy/cửa hàng để tự nhận diện khuôn mặt (xóa mờ bảo mật theo NĐ 13) và vùng bàn thao tác. |
| **6. Think-Aloud Capture** | Phương pháp "vừa làm vừa nói": công nhân vừa thao tác tay mẫu vừa nói tiếng Việt giải thích lưu ý kỹ thuật & mục đích. |
| **7. VLM / LLM (VNPT V Swift, V Flash)** | Mô hình ngôn ngữ lớn / đa phương thức của VNPT AI giúp hiểu ngữ cảnh, dẫn đường sửa sai và viết báo cáo QA tự động. |
| **8. MediaPipe Hands (21 khớp)** | Công nghệ của Google nhận diện 21 điểm đốt khớp trên bàn tay người qua camera thường ở tốc độ 30 khung hình/giây. |
| **9. MuJoCo & robosuite** | Bộ đôi mô phỏng vật lý robot chuẩn quốc tế (mã nguồn mở) dùng để tạo nhà xưởng ảo sát thực tế ngay trên máy tính. |
| **10. Cross-Embodiment (Đa hình thái)** | Dùng chung một video thao tác người để tạo dữ liệu huấn luyện cho nhiều loại robot (`Shadow 48/24-DOF`, `DexArm-22`, `Panda`, `UR5e`). |
| **11. DOF (Bậc tự do)** | Số khớp chuyển động độc lập của robot. Bàn tay Shadow đôi có 48 DOF; cánh tay công nghiệp 6–7 DOF. |
| **12. Parallel Gripper vs. DexHand** | *Parallel Gripper* là đầu kẹp 2 ngón song song (rẻ, bền, >85% nhà máy); *DexHand* là bàn tay 5 ngón nhân hình khéo léo. |
| **13. Object-Centric Multiplication** | Kỹ thuật nhân bản thông minh theo vị trí vật thể để robot học thích nghi mọi chỗ thay vì học vẹt 1 vị trí. |
| **14. Physics Verification Gate** | Cổng kiểm định vật lý tự động (KCS ảo): chấm từng quỹ đạo theo 3 chuẩn cứng (đạt đích, không rơi, lực an toàn) và loại sạch mẫu lỗi. |
| **15. Failure Reasoner** | Cơ chế "bác sĩ bắt bệnh" do `VNPT V Swift` đảm nhiệm: giải thích nguyên nhân gốc mẫu lỗi và đề xuất cách sửa. |
| **16. HITL (Human-in-the-Loop)** | Bước kiểm duyệt có con người tham gia trước khi xuất dữ liệu cuối cùng, giúp triệt tiêu rủi ro AI làm sai. |
| **17. Pydantic Schema** | "Khung biểu mẫu kỹ thuật số" khóa cứng cấu trúc dữ liệu đầu ra của AI (ví dụ biên lực 1–60 N), ngăn AI bịa đặt sai định dạng. |
| **18. LeRobotDataset v2.1** | Định dạng tiêu chuẩn mở quốc tế của Hugging Face dành cho dữ liệu huấn luyện Robot AI (`Parquet + MP4 + JSON`). |
| **19. Parquet** | Định dạng bảng dữ liệu nén siêu gọn, tốc độ đọc cực nhanh lưu chuỗi tọa độ khớp robot trong `LeRobotDataset`. |
| **20. Imitation Learning & ACT Policy** | *Học bắt chước* từ bài mẫu sạch; `ACT` là mạng AI gọn nhẹ huấn luyện nhanh 20–30 phút trên Google Colab T4. |
| **21. Ablation Study (Thí nghiệm đối chứng)** | Tắt thử từng tính năng rồi đo lại để chứng minh con số tăng trưởng thực sự đến từ sáng chế của mình. |
| **22. Seen vs. Unseen** | *Seen* là vị trí vật lúc ôn tập; *Unseen* là vị trí hoàn toàn mới lúc đi thi (đạt **91,7%** mới chứng tỏ AI thật sự tổng quát hóa). |
| **23. Stage Q-Score** | Điểm tiến độ chi tiết từng giai đoạn (tiếp cận -> kẹp -> nâng -> đặt đúng đích). |
| **24. OOD Robustness (T0–T3)** | Kiểm thử sức bền của AI trong điều kiện ngoài dự kiến như giảm 25% ma sát hoặc nhiễu camera 3 mm. |
| **25. Sim-to-Real & Domain Randomization** | Đưa AI học trong máy tính ra chạy robot thật; xáo trộn vị trí/ma sát/khối lượng khi luyện ảo để bền vững ngoài đời thực. |
| **26. Voice-Guided Trajectory Repair (`v9.0`)** | Cơ chế nghe lời nói tiếng Việt để hiểu mục đích thật rồi dùng AI tự sửa lại quỹ đạo bị camera nhìn sai mà vẫn giữ phong cách tay người. |
| **27. Experience Vault & Live Recall (`< 2 ms`)** | Kho Kinh Nghiệm lưu các Quỹ Đạo Vàng đã học + chữ ký 16 chiều + độ lệch webcam; lần sau gặp lại cử chỉ quen sẽ tự nhận diện và chạy chuẩn ngay. |
| **28. 5-Axis AI Critic & Piecewise MimicGen** | Hệ chấm điểm 5 trục chọn lượt tốt nhất (Best-of-N) kết hợp nhân bản theo từng đoạn thời gian (`w=1.0→0.0`) giữ mượt chuyển động khi kẹp/thả. |

---

## PHẦN 7: SỔ TAY ĐIỀU HÀNH CHO NON-TECH LEAD (LÀM GÌ TỪNG NGÀY ĐỂ THẮNG GIẢI?)

### 7.1. Quy tắc làm việc giữa Non-Tech Lead và 3 vai trò kỹ thuật

Bạn **không cần tự sửa code Python**. Vai trò quan trọng nhất của Lead là **giữ đúng tiêu chuẩn chất lượng, đảm bảo sản phẩm khớp bài toán kinh doanh, quản trị mốc thời gian và kiểm soát rủi ro phút chót**:

1. **Khi làm việc với Kỹ sư AI & VNPT API:** Kiểm tra 3 việc: (a) Đã kiểm tra danh mục API chính thức của BTC chưa; (b) Chức năng làm mờ mặt NĐ 13, nghe mic `vi-VN` & sửa sai bằng `V Swift` có chạy mượt không; (c) Sang ngày 29/12 (lọt Top 20) có cắm ngay API Key thật của BTC vào tệp `.env` không.
2. **Khi làm việc với Kỹ sư Mô phỏng & Robotics:** Kiểm tra 3 việc: (a) Số liệu trên Proposal/Slide/Web có khớp đúng `ablation_results.json` & `v90_repair_and_recall_ablation.json` không; (b) Lệnh `pytest tests\` có xanh đủ **`21/21 PASS`** không; (c) Sang Vòng 2 mở rộng đủ 100 episodes và huấn luyện xong `ACT Policy`.
3. **Khi làm việc với Kỹ sư Giao diện, Web & Truyền thông:** Kiểm tra 3 việc: (a) Website Showcase (`15+ video`, **4 video đồ họa 3D**, **Video PoC 1080p** & bảng `v9.0` Ablation) có mở mượt ở Tab Ẩn danh không; (b) Âm thanh `V-Mimic_PoC_Highlight.mp4` (`95,3s` 8 hồi) có rõ ràng không; (c) Toàn bộ file Word giữ chuẩn thuần trắng đen và không còn dấu `[ĐIỀN ...]`.

### 7.2. Lộ trình điều hành 3 chặng (22/12/2026 -> 07/01/2027)

| Giai đoạn | Mốc hạn chót | Việc Lead BẮT BUỘC chốt |
| :--- | :--- | :--- |
| **Chặng 1: Chốt & Nộp Vòng 1 (*Heat It Up*)** | **Trước 26/12/2026** (khuyến nghị nộp sớm tối 25/12 hoặc sáng 26/12) | 1. Xác nhận 100% thành viên **đủ 18 tuổi** và chốt danh sách đăng ký không thay đổi. 2. Gửi Thư mời GVHD (`team_docs/01`). 3. Xác nhận link **Vercel Showcase** (hoặc Netlify Drop) mở mượt ở Tab Ẩn danh. 4. Chạy 1 lệnh `src/finalize_submission.py` để điền Tên đội, Trưởng nhóm, tạo Mã QR trắng đen và xuất lại bản cuối. 5. Rà đủ 10 bước trong `CHECKLIST_NOP_BAI_VONG_1.md` và bấm nộp! |
| **Chặng 2: Tăng tốc Vòng 2 (*Hack It Up*)** | **29/12 -> 02/01/2027** (nộp sớm nắm lợi thế tie-breaker!) | 1. Cắm **API Key chính thức của BTC** cho cả 4 dịch vụ VNPT AI. 2. Mở rộng dữ liệu `LeRobot v2.1` lên 100 episodes và chạy xong Notebook `ACT Policy` trên Google Colab GPU T4. 3. Kiểm thử `V-Mimic Live Studio v9.0` (kèm demo nói + sửa sai + Recall live) 10 lần liên tiếp 0 lỗi & hoàn thiện hồ sơ GTM. |
| **Chặng 3: Chung kết (*Grand Finale*)** | **04/01 -> 07/01/2027** | 1. Luyện thuyết trình đúng 10 phút với **12 Slide Keynote `v9.0`** + demo sống *Talk · Show · Heal · Recall*. 2. Luyện hỏi-đáp thành thạo 6 câu dưới đây và 12 câu trong `05_execution_roadmap_and_templates.md`. |

### 7.3. 6 Câu Hỏi Phản Biện Hóc Búa Nhất Của Giám Khảo & Cách Lead Trả Lời Ăn Điểm Tuyệt Đối

1. **Giám khảo hỏi:** *"Nhóm không có robot thật, làm sao tin được dữ liệu mô phỏng này dùng được ngoài đời thực (Sim-to-Real Gap)?"*
   **Cách trả lời:** Chỉ rõ **3 lớp bảo vệ** đã kiểm chứng thật: (1) Kiểm thử bền vững nhiễu vật lý OOD T0–T3 đạt **82,5% (33/40)** và `Shadow-24` OOD đạt **91,7% (11/12)**; (2) Nhân bản Domain Randomization khắc nghiệt (`±2,6 cm XY`, `±20%` ma sát, `±15%` khối lượng) trên **Shadow Hand CAD thật Apache-2.0**; (3) Xuất đúng chuẩn **`LeRobotDataset v2.1`** mang tên khớp thị trường (`lh_*/rh_*`) để doanh nghiệp chỉ cần tinh chỉnh 5–10 mẫu thật thay vì thu mới hàng nghìn mẫu.
2. **Giám khảo hỏi:** *"Webcam laptop hay nhìn lệch ngón/độ sâu — làm sao đảm bảo dữ liệu xuất ra không bị bẩn?"*
   **Cách trả lời:** Đó chính là lý do đội xây **kiến trúc `v9.0` *Talk · Show · Heal · Remember · Recall***: người dùng chỉ cần nói tiếng Việt mục đích thật → `VNPT V Swift` dẫn đường AI tự sửa sai trong MuJoCo (`Say Hi` sai số ngón **57°→8°**, `0%→100%`; `Gắp bóng đỏ` lệch `5,5 cm` → **cách tâm rổ `1,1 cm`, `0%→65% DR`**) → lưu Quỹ Đạo Vàng vào **Kho Kinh Nghiệm** và học bù độ lệch webcam (`EMA`) để lần sau tự nhận diện chuẩn xác **`< 2 ms`**.
3. **Giám khảo hỏi:** *"Làm cả bàn tay 5 ngón lẫn tay kẹp 2 ngón có bị dàn trải không?"*
   **Cách trả lời:** Cả hai dùng **chung 1 lõi phần mềm & 1 đầu vào camera 21 khớp tay**: `Bimanual Shadow Hand E3M5 48-DOF` / `DexArm-22` giải quyết các tác vụ đòi hỏi khéo léo cao (xoay khối, vặn van, kẹp 5 ngón), trong khi **Cobot 2 ngón (`Panda`/`UR5e`/`SO-101`)** tối ưu chi phí triển khai ngay cho hơn **85% nhà máy SME Việt Nam**.
4. **Giám khảo hỏi:** *"Việc tích hợp 4 dịch vụ VNPT AI có bị gượng ép để lấy điểm không?"*
   **Cách trả lời:** Thiếu bất kỳ dịch vụ nào quy trình cũng gãy: thiếu `VNPT SmartVision` thì vi phạm Nghị định 13/2023; thiếu `VNPT SmartVoice` thì mất lời nói tiếng Việt dẫn đường sửa sai; thiếu `VNPT V Swift` thì không hiểu mục đích thật và không sửa/chẩn đoán được quỹ đạo lỗi; thiếu `VNPT V Flash` thì mất bộ chấm điểm 5 trục Best-of-N và báo cáo QA tự động.
5. **Giám khảo hỏi:** *"Khác gì với NVIDIA Isaac / GR00T-Mimic hay Google DeepMind?"*
   **Cách trả lời:** Các nền tảng đó đòi kính VR/Apple Vision Pro, GPU đắt tiền và đặt dữ liệu trên cloud nước ngoài. **V-Mimic Studio** giải quyết đúng khoảng trống tại Việt Nam & Đông Nam Á: **0 USD phần cứng thu thập**, **tự sửa sai bằng tiếng Việt**, **tự học qua Experience Vault**, và **100% chủ quyền trên VNPT Cloud theo Nghị định 13**.
6. **Giám khảo hỏi:** *"Đội đều là sinh viên năm 1, lấy gì đảm bảo hoàn thành trọn vẹn MVP Vòng 2 chỉ trong 4 ngày?"*
   **Cách trả lời:** Chỉ thẳng vào kết quả thực tế: đội đã hoàn thiện trước khoảng **~98% phần lõi kỹ thuật ngay ở Vòng 1** (**15 mô-đun Python**, FastAPI Live Studio **`v9.0`** có mic tiếng Việt & Experience Vault, Website Showcase Obsidian 15+ video & 4 video đồ họa 3D, Video PoC 1080p 8 hồi, `Dockerfile` + Colab + Render Blueprint, và **`21/21 pytest PASS`**).

---

*Chúc Lead và toàn đội V-Mimic Studio tự tin bứt phá, làm chủ hoàn toàn sản phẩm và giành giải cao nhất tại VNPT AI Hackathon 2026!*
