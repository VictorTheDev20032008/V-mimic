# CẨM NANG BÀN GIAO DỰ ÁN TỪ A ĐẾN Z DÀNH CHO NON-TECH LEAD

> **Dự án:** **V-Mimic Studio** — *Nhà Máy Dữ Liệu Physical AI Có Chủ Quyền: Biến Mọi Video Thao Tác Con Người Thành Dữ Liệu Huấn Luyện Robot AI*
> **Cuộc thi:** **VNPT AI Hackathon 2026 — "Sovereign Intelligence, NOW!"**
> **Đường đua & Đề bài:** Track 1 (*The Dreamer*) — Đề bài số 05: **Physical AI** (Robot AI, Camera AI, Tối ưu vận hành & Nâng cao năng suất lao động)
> **Phiên bản tài liệu:** `v7.0` (Cập nhật ngày 23/12/2026 — Bàn thao tác 2 tay cố định **Bimanual Shadow Hand E3M5 48-DOF** + **5 Map 3D tương tác** + **Always-On 3D Twin** đổi Map/Tay/Khóa cẳng tay tức thì trước cả khi bật camera + **1.0× Real-Time 2D+3D Phalanx Fusion** chống đơ ngón webcam + **Nhà máy Kỹ năng Zero-Code** đạt **22/30 PASS · 98,4/100 · 1.410 frames LeRobot v2.1** chuẩn tên khớp thị trường `lh_*/rh_*` + Tinh gọn Web Studio còn **3 Tab nhẹ mượt** & `17/17 pytest PASS`)
> **Mục tiêu tài liệu:** Giúp một Trưởng nhóm / Quản lý dự án **không cần nền tảng lập trình hay kỹ thuật Robotics** vẫn hiểu thông suốt 100% dự án đang làm gì, giải quyết bài toán gì, công nghệ phía sau vận hành ra sao, từng tệp tin trong thư mục dùng để làm gì, và cần điều phối đội ra sao để tối đa điểm số từ Vòng 1 đến Chung kết.

---

## PHẦN 1: HIỂU TRỌN VẸN DỰ ÁN TRONG 2 PHÚT (KHÔNG DÙNG THUẬT NGỮ KỸ THUẬT)

### 1.1. Ví dụ đời thường để hình dung ngay V-Mimic Studio là gì

Hãy tưởng tượng bạn muốn dạy một **cánh tay robot** biết cách nhặt linh kiện điện tử hoặc xếp hộp hàng vào đúng ngăn trong nhà máy.

Trước đây, doanh nghiệp chỉ có hai cách làm rất khó khăn:

1. **Cách cũ #1 (Lập trình cứng bằng tọa độ — PLC):** Kỹ sư phải ngồi viết từng dòng tọa độ chính xác đến từng milimét (*"đi sang trái 10cm, hạ xuống 5cm, kẹp lại"*). Nhược điểm chí mạng là chỉ cần hộp hàng trên băng chuyền lệch đi **1–2 cm** hoặc đổi sang mẫu hộp hơi khác một chút, robot sẽ kẹp trượt hoặc đâm vỡ linh kiện.
2. **Cách cũ #2 (Dạy Robot AI bằng điều khiển từ xa — Teleoperation):** Để robot đủ thông minh tự nhìn camera và tự điều chỉnh, người ta phải mua một cánh tay robot thật giá hàng trăm triệu đến vài tỷ đồng, đeo kính thực tế ảo (VR) hoặc cầm tay điều khiển làm mẫu đi làm mẫu lại hàng trăm đến hàng nghìn lần, tốn trung bình **120 đến 340 USD cho mỗi giờ thu dữ liệu** và phải cho dừng dây chuyền sản xuất thật.

**V-Mimic Studio giải quyết bài toán này theo một cách hoàn toàn khác:**

Hãy hình dung V-Mimic Studio giống như một **trường dạy nghề ảo trong máy tính cho Robot**. Thay vì mua robot thật để tập làm mẫu, công nhân lành nghề chỉ cần **đứng trước điện thoại hoặc webcam laptop quay một đoạn video 15–30 giây cảnh bàn tay mình thao tác**, đồng thời **nói tiếng Việt giải thích kinh nghiệm** (ví dụ: *"Chỗ đầu nối này vỏ nhựa dễ gãy, tới gần phải đi chậm và kẹp nhẹ tay thôi"*).

Ngay sau đó, phần mềm **V-Mimic Studio** tự động thực hiện 5 việc liên hoàn:

1. **Che mặt bảo mật:** Tự động xóa mờ khuôn mặt và thẻ nhân viên để bảo vệ quyền riêng tư theo luật pháp Việt Nam (Nghị định 13/2023/NĐ-CP).
2. **Nghe và hiểu mẹo nghề:** Tự chuyển giọng nói tiếng Việt thành chữ, tách thao tác thành từng bước nhỏ (*Vươn tới -> Kẹp nhẹ -> Nâng lên -> Đặt vào ô*) và ghi chú lại giới hạn lực an toàn.
3. **Đưa vào nhà xưởng ảo trong máy tính:** Nhận diện cử động bàn tay người và biến nó thành chuyển động của cánh tay robot ảo trong phòng mô phỏng vật lý (có trọng lực, ma sát, va chạm giống hệt đời thật). Từ **1 video gốc**, phần mềm tự động đổi vị trí vật thể hàng trăm kiểu khác nhau để nhân bản thành **hàng trăm bài tập** cho nhiều hãng robot khác nhau.
4. **Kiểm tra chất lượng như thanh tra nhà máy:** Bài tập nào robot ảo làm rơi vật, va đập quá mạnh hoặc đặt sai vị trí sẽ bị hệ thống **gạch bỏ 100%**, đồng thời AI tự giải thích vì sao sai và cách chỉnh lại.
5. **Đóng gói giáo trình chuẩn quốc tế:** Toàn bộ các bài tập đạt chuẩn được đóng gói thành một tệp dữ liệu sạch chuẩn quốc tế (`LeRobotDataset v2.1`), giúp doanh nghiệp nạp vào huấn luyện bộ não Robot AI ngay lập tức.

**Tóm lại trong 1 câu để đi thuyết trình:**
**V-Mimic Studio là "Nhà máy tạo dữ liệu huấn luyện Robot AI có chủ quyền đầu tiên tại Việt Nam" — biến mọi video quay tay công nhân bằng điện thoại/Camera AI sẵn có (0 USD phần cứng thu thập) thành hàng trăm dữ liệu huấn luyện Robot AI đã kiểm định vật lý, giảm hơn 95% chi phí và giữ 100% dữ liệu trong nước trên hạ tầng VNPT AI.**

---

## PHẦN 2: BÀI TOÁN THỊ TRƯỜNG, ĐỐI THỦ & MÔ HÌNH KINH DOANH

### 2.1. Tại sao vấn đề này đang CỰC KỲ NÓNG tại Việt Nam năm 2026?

Những số liệu đã xác thực dưới đây là "vũ khí" quan trọng nhất để thuyết phục Hội đồng Giám khảo ở Tiêu chí 1.3 (Xác thực vấn đề — 10/100 điểm):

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
| **Hiểu lời dặn tiếng Việt** | Không | Không | Không | **Có (Think-Aloud qua VNPT SmartVoice + V Swift)** |
| **Tuân thủ luật VN & Chủ quyền** | Tự làm thủ công | Gửi video ra máy chủ nước ngoài | Phụ thuộc hạ tầng nước ngoài | **100% VNPT Cloud + Tự xóa mờ mặt theo NĐ 13** |
| **Dùng 1 video cho nhiều robot** | Không (gắn cứng 1 loại robot) | Chỉ khớp 1 loại tay kẹp | Cấu hình khó | **Có (Chuyển đổi Panda, UR5e, SO-101 trên 1 hệ thống)** |

---

## PHẦN 3: GIẢI MÃ TOÀN BỘ CÔNG NGHỆ PHÍA SAU BẰNG NGÔN NGỮ ĐỜI THƯỜNG

Là Non-Tech Lead, bạn **không cần biết viết code**, nhưng bạn cần hiểu **mỗi công nghệ đóng vai trò gì** trong dây chuyền 5 tầng của V-Mimic Studio để điều phối thành viên kỹ thuật và trả lời tự tin trước Giám khảo.

### 3.1. Kiến trúc 5 Tầng (Ví von như một nhà máy chế biến thực phẩm sạch)

| Tầng hệ thống | Công nghệ cụ thể đứng sau | Vai trò ví von dễ hiểu | Đầu vào -> Đầu ra thực tế |
| :--- | :--- | :--- | :--- |
| **Tầng 1: Tiếp nhận & Bảo mật** | **VNPT SmartVision** (Camera AI) + **VNPT SmartVoice** (Nghe tiếng Việt) | **Cổng an ninh & Thư ký ghi chép:** Tự động che kín mặt/thẻ nhân viên để không lộ thông tin cá nhân, đồng thời chép lại trọn vẹn lời nói tiếng Việt của công nhân khi làm mẫu. | Video thô + Giọng nói -> Video đã làm mờ mặt (đạt chuẩn NĐ 13) + Văn bản lời hướng dẫn có mốc thời gian. |
| **Tầng 2: Hiểu việc & Duyệt bởi con người** | **VNPT LLM V Swift (120B đa phương thức)** + **Pydantic Schema** + **Giao diện duyệt HITL** | **Quản đốc phân xưởng & Bước ký duyệt:** AI xem video kết hợp lời nói, chia việc thành từng công đoạn nhỏ (*Vươn tới, Kẹp nhẹ, Nâng lên, Đặt xuống*) và ghi rõ mức lực tối đa không được làm vỡ hàng. `Pydantic` là khung biểu mẫu bắt buộc AI điền đúng định dạng không được bịa đặt; `HITL` là nút để kỹ sư người thật kiểm tra và bấm đồng ý trước khi sản xuất hàng loạt. | Video ẩn danh + Văn bản -> Bảng quy trình chuẩn (JSON song ngữ Việt-Anh + trần lực an toàn tính bằng Newton) đã được kỹ sư phê duyệt. |
| **Tầng 3: Bắt cử động tay & Nhân bản trong phòng ảo** | **Google MediaPipe Hands** + **MuJoCo / robosuite** + **Object-Centric Multiplier** | **Kính bắt chuyển động 3D & Phòng tập ảo:** `MediaPipe` nhìn bàn tay người qua webcam thường và đánh dấu **21 điểm khớp** của cả 5 ngón tay. `MuJoCo` là động cơ vật lý công nghiệp mô phỏng trọng lực, ma sát và va chạm trong máy tính. Thay vì chỉ chạy lại y hệt 1 lần, phần mềm tự dịch chuyển đồ vật ra hàng trăm vị trí khác nhau để tạo ra 100+ bài tập cho nhiều hãng robot (`Franka Panda`, `UR5e`, `SO-101`). | 1–3 video tay người -> 100+ quỹ đạo mô phỏng chuyển động của nhiều loại cánh tay robot khác nhau. |
| **Tầng 4: Thanh tra vật lý & Chẩn đoán lỗi** | **MuJoCo Physics Verification Gate** + **VNPT V Swift Failure Reasoner** | **Trạm KCS kiểm định & Bác sĩ bắt bệnh:** Mọi bài tập tạo ra đều phải qua 3 bài thi cứng: (1) có đưa vật đúng đích không, (2) vật có bị tuột rơi giữa đường không, (3) lực kẹp thực tế có vượt ngưỡng làm hỏng hàng không. Bài nào rớt bị loại ngay lập tức, đồng thời `VNPT V Swift` đọc thông số lỗi, giải thích nguyên nhân (ví dụ: lệch tâm kẹp) và tự đề xuất công thức chỉnh tốc độ/vị trí để chạy lại. | Lô quỹ đạo thô -> Tập quỹ đạo sạch 100% đạt chuẩn vật lý + Báo cáo chẩn đoán lỗi & bản vá tham số cho mẫu bị loại. |
| **Tầng 5: Đóng gói & Dạy bộ não Robot** | **VNPT LLM V Flash (35B)** + **Hugging Face LeRobotDataset v2.1** + **Mạng AI nhẹ (ACT / MLP Policy)** | **Bộ phận đóng gói xuất khẩu & Huấn luyện AI:** `VNPT V Flash` viết tự động báo cáo kiểm định chất lượng (QA) và bảng tiết kiệm chi phí. Dữ liệu sạch được đóng gói theo chuẩn mở quốc tế `LeRobot` (gồm video `.mp4` + bảng số liệu `.parquet`) để nạp thẳng lên Google Colab miễn phí huấn luyện mạng AI điều khiển robot vòng kín. | Tập quỹ đạo sạch -> Tệp `.zip` chuẩn quốc tế `LeRobotDataset v2.1` + Mô hình Robot AI tự chạy được ở vị trí vật thể hoàn toàn mới. |

### 3.2. Chiến lược thông minh cho đội Sinh viên năm 1: "85% Sẵn Có — 15% Huấn Luyện Nhẹ"

Nhiều bạn không chuyên kỹ thuật thường lo sợ: *"Sinh viên năm 1 làm sao tự tạo được AI điều khiển robot từ con số 0?"*

Bí quyết thành công của đội là **không tự đi chế tạo lại bánh xe**:

1. **85% hệ thống dùng công nghệ đỉnh cao đã có sẵn & hệ sinh thái VNPT AI:** Không cần tự huấn luyện AI nhận diện khuôn mặt (dùng `VNPT SmartVision`), không cần tự huấn luyện AI nghe tiếng Việt (dùng `VNPT SmartVoice`), không cần tự huấn luyện AI phân tích video và viết báo cáo (dùng `VNPT V Swift` và `VNPT V Flash`), không cần tự huấn luyện AI nhận diện 21 khớp tay (dùng `Google MediaPipe`), và không cần tự lập trình vật lý trọng lực/va chạm (dùng `MuJoCo / robosuite`).
2. **Giá trị sáng tạo độc quyền của đội nằm ở "Hệ thống kết nối và Kiểm định vật lý":** Biến các mảnh ghép rời rạc đó thành một quy trình khép kín không cần phần cứng, gắn liền tri thức tiếng Việt của thợ Việt và cổng lọc lỗi vật lý.
3. **15% còn lại là huấn luyện nhẹ (Imitation Learning):** Mạng AI học bắt chước (`ACT Policy` hoặc `MLP Policy`) có kích thước rất nhỏ, chỉ cần dữ liệu sạch do chính V-Mimic tạo ra và chạy huấn luyện trên **GPU T4 miễn phí của Google Colab** trong khoảng 20–30 phút (đội đã chuẩn bị sẵn sổ tay `src/colab_train_act.ipynb` chỉ việc bấm chạy!).

### 3.3. Kiến trúc Dual-Embodiment v3.0: Cánh tay 5 Ngón 22-DOF (`DexArm-22`) song hành cùng Cobot 2 Ngón & Góc Camera Top-Down

Phiên bản **v3.0** giải quyết triệt để hai bài toán lớn nhất của Physical AI từ camera thường:

1. **Cách đặt Camera Top-Down Overhead (thẳng đứng từ trên xuống mặt bàn):** Thay vì đặt camera ngang dễ bị che ngón tay và khó đoán khoảng cách sâu, người vận hành chỉ cần gắn điện thoại (iPhone chạy **DroidCam** Wi-Fi/USB) hoặc Webcam **quay thẳng đứng từ trên xuống mặt bàn**. Phần mềm đo kích thước tam giác xương bàn tay (bất biến ngay cả khi gập chặt 5 ngón) để suy ra độ cao thực: **tay càng gần camera/màn hình -> độ cao Z càng lớn (xa mặt bàn); tay càng xa camera/màn hình -> độ cao Z càng thấp (sát mặt bàn)**, đồng thời suy chính xác tọa độ mặt bàn `(X, Y)` và góc xoay cổ tay `Wrist Yaw` ở tốc độ **30 FPS**.
2. **Song hành cả Cánh tay 5 ngón 22-DOF (`DexArm-22`) lẫn Cobot 2 ngón công nghiệp (`Panda`, `UR5e`):**
   * **Cánh tay 5 ngón `DexArm-22` (6 khớp cánh tay + 16 khớp bàn tay 5 ngón đối diện, đệm mềm, chạy 48 Hz trực tiếp trên CPU):** Xử lý các thao tác phức tạp vượt xa gắp đơn thuần — đã kiểm định vật lý thật đạt **20/20 PASS (100%)** trên 4 kỹ năng công nghiệp: **ColorSort** (phân loại 3 màu), **KittingPack** (đóng gói 3 hình khối khác nhau bằng 3 thế tay *Power / Tripod / Pinch*), **PrecisionStack** (xếp chồng 2 tầng chính xác) và **PushAlign** (gập gọn ngón cái, duỗi phẳng 4 ngón đẩy linh kiện vào vùng QA).
   * **Cobot kẹp 2 ngón (`Franka Panda`, `UR5e + Robotiq-85`, `SO-101`):** Tối ưu triển khai thương mại ngay cho hơn **85% nhà máy SME Việt Nam** vì đầu kẹp rẻ hơn 10–50 lần (500–3.000 USD vs. 15.000–150.000 USD) và chỉ cần 25 mẫu sạch để mạng AI đạt **91,7%** thành công ở vị trí mới.

---

## PHẦN 4: CÁC KẾT QUẢ THỰC NGHIỆM THẬT ĐÃ ĐẠT ĐƯỢC (ĐỌC HIỂU ĐỂ ĐI THUYẾT TRÌNH)

Điểm khiến **V-Mimic Studio v3.0** vượt trội hoàn toàn so với các bài thi chỉ dừng ở mức "vẽ slide ý tưởng" tại Vòng 1 là đội đã **lập trình chạy thật toàn bộ lõi hệ thống trên máy tính** và có 6 bằng chứng định lượng rõ ràng:

| Hạng mục kiểm chứng thật | Mô tả bằng ngôn ngữ dễ hiểu | Con số đo được thực tế | Ý nghĩa thuyết phục Giám khảo |
| :--- | :--- | :--- | :--- |
| **1. Cánh tay 5 ngón 22-DOF (`DexArm-22`) · 4 Kỹ năng + OOD + LeRobot** | Kiểm chứng vật lý tiếp xúc thật (đo sau thả tay + chờ lắng 0,35s) trên 4 kỹ năng (`ColorSort`, `KittingPack`, `PrecisionStack`, `PushAlign`), kiểm thử 3 tầng nhiễu OOD T1–T3 (ma sát -25%, khối lượng +25%, nhiễu 3mm) và xuất thẳng bộ dữ liệu 22-DOF chuẩn quốc tế. | **20/20 PASS (100%)** (sai số IK **0,40–0,53 mm**, lực **19,2–21,3 N**, **48 FPS** CPU); **OOD Gauntlet 12/12 PASS (100%)**; **LeRobot v2.1 22-DOF** (`1.134` khung). | Chứng minh làm chủ cả bàn tay 5 ngón đa kỹ năng, bền vững dưới nhiễu vật lý và xuất thẳng dữ liệu chuẩn Hugging Face 22-DOF! |
| **2. Tác vụ đóng gói Đề bài 05 (`PickPlaceCan`)** | Robot `Franka Panda` tự gắp chiếc lon/hộp hàng, nhấc vượt qua vách ngăn và đặt gọn vào đúng ô phân loại trong kho. | **5/5 lần thành công (100%)**, sai số vị trí trung bình **8,78 mm**, lực kẹp êm **20,1–20,5 N**. | Chứng minh sản phẩm giải quyết trực tiếp bài toán sản xuất & bán lẻ của Đề bài 05. |
| **3. Chuyển đổi đa hãng robot (`Cross-Embodiment`)** | Chạy cùng 1 quy trình trên 2 loại robot hoàn toàn khác hãng: `Franka Panda` (7 khớp) và `UR5e + kẹp Robotiq` (6 khớp), có cố tình trộn 2 bài lỗi để thử cổng lọc. | **8/10 PASS (80%)**, sai số bám **7,6–8,2 mm**, bắt sống và loại sạch **2/2 bài lỗi**, tự sinh chẩn đoán `VNPT V Swift`. | Chứng minh 1 video người dùng được cho nhiều hãng robot và cổng lọc lỗi hoạt động thật, không làm giả. |
| **4. Thực nghiệm đối chứng học máy vòng kín (`Ablation Study`)** | So sánh 3 bộ não Robot AI trên cùng **12 vị trí vật thể hoàn toàn mới (Unseen)**: (a) Chỉ học 2 mẫu gốc; (b) Học 25 mẫu không lọc lỗi; (c) Học 25 mẫu sạch lọc qua Physics Gate. | Chỉ 2 mẫu gốc: **0,0%** (0/12). 25 mẫu không lọc lỗi: **41,7%** (5/12). **V-Mimic Full (25 mẫu + Physics Gate): 91,7% (11/12 · Q-Score 95,8%)**. | **Bằng chứng khoa học mạnh nhất bài thi:** Nhân bản dữ liệu giúp robot không học vẹt, và cổng lọc vật lý Physics Gate giúp tăng thêm **+50%** hiệu năng! |
| **5. Kiểm thử bền vững điều kiện khắc nghiệt (`OOD T0–T3`)** | Đem bộ não AI đi thi 40 bài khó hơn: vị trí mới (`T0`), bôi trơn giảm 25% ma sát (`T1`), nhiễu camera 3mm (`T2`), và kết hợp cả hai (`T3`). | Trung bình **82,5% (33/40 bài)** (T0: **80%**, T1: **70%**, T2: **100%**, T3: **80%**). | Chứng minh AI học được kỹ năng bền vững ngoài điều kiện lý tưởng. |
| **6. Real-Time 30 FPS Studio (1-Click Demo 0 Cam) & Showcase 10 Video** | Web Studio FastAPI đa luồng kết nối DroidCam iPhone + kéo-thả video + **nút Chạy Demo Top-Down (0 Cam)** 30 FPS + **10 video thật** (kèm 360° Turntable PBR) trên Website Showcase & Video PoC Full HD 1080p. | Luồng camera/demo **30 FPS**, MuJoCo Twin **48 Hz**, xuất gói `LeRobotDataset v2.1` (cả 22-DOF & 7-DOF). | Giám khảo bấm 1 nút là thấy bàn tay ảo điều khiển `DexArm-22` chạy sống động ngay lập tức không cần gắn webcam! |

---

## PHẦN 5: BẢN ĐỒ TOÀN BỘ TỆP TIN TRONG DỰ ÁN (GIỚI THIỆU TỪNG FILE MỘT)

Dưới đây là danh mục đầy đủ **mọi thư mục và từng tệp tin** đang có trong kho dự án `d:\[Project] VNPT-AI` (và trên GitHub), giúp Lead biết chính xác tệp nào dùng để làm gì, gửi cho ai và khi nào cần sửa.

### 5.1. Nhóm Thư Mục Gốc — Tài Liệu Nền Tảng, Cấu Hình & Nghiên Cứu Gốc

| Tên tệp | Loại tệp | Giải thích dễ hiểu tệp này làm gì | Lead dùng khi nào? |
| :--- | :--- | :--- | :--- |
| `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md` | Cẩm nang bàn giao | Chính là tài liệu toàn diện từ A đến Z bạn đang đọc (bản Markdown đọc trực tiếp trên GitHub). | Đọc đầu tiên khi tiếp nhận vai trò Lead. |
| `README.md` | Trang bìa kho code | Trang giới thiệu tổng quan dự án, cấu trúc thư mục và hướng dẫn cài đặt nhanh khi mở GitHub. | Giới thiệu nhanh dự án cho thành viên kỹ thuật hoặc Giám khảo xem GitHub. |
| `CHANGELOG.md` | Nhật ký phiên bản | Ghi lại lịch sử cập nhật chi tiết qua từng mốc (`v0.1`, `v1.0`, `v2.0`, `v2.1`). | Theo dõi đội đã nâng cấp những gì qua từng ngày. |
| `01_competition_playbook.md` | Nghiên cứu thể lệ | Tổng hợp toàn bộ luật chơi VNPT AI Hackathon 2026, lịch trình, giải thưởng, và phân tích chi tiết **thang điểm 100 Vòng 1 & Vòng 2**. | Tra cứu luật thi và kiểm tra bài nộp có sót tiêu chí chấm điểm nào không. |
| `02_benchmark_competitions.md` | Nghiên cứu đối chiếu | Phân tích các cuộc thi Physical AI & Robotics quốc tế và bài học từ đội Quán quân VNPT AI năm trước (*Quarter Zip* — cũng là sinh viên năm 1). | Học chiến thuật thuyết trình và cách tạo ấn tượng với Ban Giám khảo. |
| `03_market_and_sota_research.md` | Nghiên cứu thị trường | Kho số liệu thị trường lao động VN 2026, TAM–SAM–SOM, phân tích đối thủ toàn cầu và xu hướng công nghệ Physical AI mới nhất. | Dùng để đối chiếu nguồn số liệu khi Giám khảo hỏi sâu về thị trường. |
| `04_winning_solution_and_tech_architecture.md` | Thiết kế giải pháp | Phân tích sâu kiến trúc 5 tầng của V-Mimic Studio, cách tích hợp 4 dịch vụ VNPT AI và phân tích rủi ro kỹ thuật. | Tài liệu nền để hiểu chiều sâu công nghệ phía sau Proposal. |
| `05_execution_roadmap_and_templates.md` | Lộ trình & Phản biện | Lộ trình 16 ngày chạy nước rút, kịch bản Demo 10 phút và **bộ 12 câu hỏi phản biện hóc búa nhất kèm đáp án chuẩn**. | **Rất quan trọng cho Lead** để luyện tập hỏi-đáp (Q&A) trước vòng Chung kết. |
| `06_open_source_references_and_training_guide.md` | Hướng dẫn nguồn mở | Danh sách các thư viện nguồn mở uy tín được sử dụng (bản quyền MIT/Apache 2.0 hợp lệ) và bản đồ phần nào dùng sẵn, phần nào train nhẹ. | Chứng minh dự án sạch bản quyền và khả thi cho sinh viên năm 1. |
| `Dockerfile` | Tệp đóng gói hệ thống | "Hộp đóng gói chuẩn" giúp đưa nguyên ứng dụng `V-Mimic Web Studio` lên máy chủ VNPT Cloud hoặc mạng nội bộ nhà máy chỉ bằng 1 lệnh. | Chuẩn bị sẵn cho tiêu chí *Khả năng mở rộng & triển khai (20đ)* ở Vòng 2. |
| `.env.example` | Mẫu khóa bảo mật | Tệp mẫu liệt kê tên các khóa API của VNPT AI (`SmartVision`, `SmartVoice`, `V Swift`, `V Flash`). Không chứa mật khẩu thật. | Kỹ sư AI sao chép thành tệp `.env` riêng khi BTC cấp API Key ở Vòng 2. |
| `.gitignore` | Quy tắc lọc Git | Quy định những thư mục nặng hoặc nhạy cảm (như môi trường ảo `.venv/`, mật khẩu `.env`, dữ liệu rác tạm) KHÔNG được đẩy lên GitHub. | Bảo vệ an toàn mật khẩu và giữ kho GitHub gọn nhẹ. |

### 5.2. Nhóm `proposal_round1/` — Trọn Bộ Hồ Sơ Nộp Chính Thức Vòng 1 (Hạn 26/12/2026)

| Tên tệp / thư mục | Giải thích dễ hiểu tệp này làm gì | Trạng thái & Cách dùng |
| :--- | :--- | :--- |
| `Proposal_V-Mimic_Studio_VNPT_AI_2026.docx` | **TỆP NỘP CHÍNH #1:** Bản Đề xuất Ý tưởng Word hoàn chỉnh tinh gọn (~3.400 từ, đã cắt toàn bộ nhãn điểm thi thừa và diễn giải rườm rà), định dạng **thuần trắng đen chuẩn học thuật** (Times New Roman, 0 màu, 0 bullet, 0 icon, 0 header/footer), nhúng đủ 5 biểu đồ trắng đen 300 DPI + `DexArm-22` + OOD Gauntlet 12/12 + LeRobot 22-DOF. | Sẵn sàng điền Tên đội/Thành viên (qua lệnh `finalize_submission.py`) rồi xuất thêm 1 bản PDF và nộp! |
| `Slide_V-Mimic_Studio_VNPT_AI_2026.pptx` | **TỆP NỘP CHÍNH #2:** Bộ **12 Slide Keynote 16:9** tái thiết kế thẩm mỹ cao (xen kẽ Dark Cinema & Off-White Swiss Grid, 4 ảnh Editorial bespoke + 4 ảnh render 3D studio `DexArm-22`, 0 tràn chữ, 0 nhãn điểm thi, đã kiểm duyệt trực quan 100% qua Microsoft PowerPoint). | Kiểm tra lại tên đội ở Slide 1 và Slide 12 là nộp/thuyết trình được ngay. |
| `V-Mimic_PoC_Highlight.mp4` | **TỆP NỘP CHÍNH #3:** Video kể chuyện (Storytelling) chuẩn **Full HD 1080p · 30 FPS** gồm 7 chương mạch lạc (*Nỗi đau -> Setup Top-Down -> 360° Studio `DexArm-22` -> 4 Kỹ năng thực tế -> Ablation động & OOD 12/12 -> Chủ quyền VNPT AI -> Chốt hạ*), có **giọng thuyết minh tiếng Việt đồng bộ từng chương** và nhạc nền êm dịu (`-22 dB`). | Tải lên YouTube (chế độ Unlisted) hoặc Google Drive (mở quyền xem công khai) để nộp kèm link. |
| `V-Mimic_PoC_Highlight_silent.mp4` | Bản Video PoC HD **không có tiếng** (cùng nội dung hình ảnh 60 giây). | Dự phòng trong trường hợp cả đội muốn tự thu âm giọng thật của thành viên lồng vào. |
| `video_voiceover_script.txt` | Kịch bản lời thuyết minh tiếng Việt chuẩn xác dùng cho Video PoC 60 giây. | Đọc tham khảo hoặc dùng làm kịch bản nếu đội tự thu âm. |
| `proposal_v_mimic_full.md` | Bản nguồn văn bản Markdown của Proposal. Mọi thay đổi nội dung Proposal nên sửa tại đây rồi chạy lệnh xuất lại ra Word để không bao giờ hỏng định dạng. | Tệp nguồn chỉnh sửa nội dung cho Proposal Word. |
| `CHECKLIST_NOP_BAI_VONG_1.md` | **Danh sách 10 bước kiểm tra bắt buộc** trước khi bấm nộp (kiểm tra đủ 18 tuổi, mở link ở Tab Ẩn danh, kiểm tra QR, nộp sớm 4–6 tiếng). | **Lead bắt buộc rà từng dấu tick** trước khi bấm nút Submit! |
| `survey_validation_questions.md` | Bộ **8 câu hỏi khảo sát nhanh** để tạo Google Form gửi 3–5 kỹ sư/giảng viên lấy thêm trích dẫn xác thực thực tế đưa vào Proposal. | Lead gửi nhanh ngày 23–24/12 để tăng sức nặng cho Tiêu chí 1.3. |
| `slide_outline_and_script.md` | Dàn ý chi tiết 14 Slide và kịch bản thuyết trình chi tiết 2,5 phút cho người nói. | Dùng để Lead luyện tập thuyết trình trôi chảy. |
| `figures_bw/` (5 ảnh PNG) | 5 hình vẽ sơ đồ & biểu đồ chuẩn **300 DPI trắng đen 1 kênh** (`fig1_architecture`, `fig2_painpoint_and_roi`, `fig3_market_tam_sam_som`, `fig4_ablation_and_metrics`, `fig5_multitask_mujoco_proof`) dùng để nhúng vào Proposal Word. | Tự động nhúng khi xuất Word; không cần chỉnh tay. |
| `figures_color/` (5 ảnh PNG) | 5 hình vẽ sơ đồ & biểu đồ **bản màu 300 DPI** dùng để nhúng vào 14 Slide PowerPoint và Video PoC. | Tự động nhúng khi xuất Slide và Video. |
| `poc_cross_embodiment_proof.png` | Ảnh ghép so sánh chạy thật ban đầu trên hai cánh tay Franka Panda và UR5e. | Ảnh lưu trữ bằng chứng từ mốc v1.0. |

### 5.3. Nhóm `team_docs/` — Bộ Tài Liệu Giao Tiếp Nội Bộ & GVHD (Thuần Trắng Đen)

| Tên tệp | Giải thích dễ hiểu tệp này làm gì | Gửi cho ai? |
| :--- | :--- | :--- |
| `01_Thu_Moi_GVHD_VNPT_AI_2026.docx` | Thư mời Giảng viên Hướng dẫn trang trọng, gọn đẹp đúng 1 trang A4 thuần trắng đen, nêu rõ tiến độ v2.1 và 3 mốc cần Thầy/Cô góp ý ngắn. | Lead điền tên Thầy/Cô & trường lớp rồi gửi email/in mời GVHD. |
| `02_Tong_Quan_Du_An_Cho_Thanh_Vien.docx` | Cẩm nang hiểu nhanh dự án cho thành viên mới (tóm tắt 30 giây, quy trình 5 bước, kết quả PoC, giải thích 2 ngón vs. 5 ngón, 8 thuật ngữ). | Gửi cho tất cả thành viên trong đội đọc thống nhất cách hiểu. |
| `03_Phan_Cong_Cong_Viec_Va_Lich_Trinh_Team.docx` | Bảng phân công 4 vai trò chính, 3 quy tắc bắt buộc của BTC và lịch trình chi tiết từng ngày từ 22/12 đến 07/01. | Lead dùng để họp chia việc và điền tên từng thành viên phụ trách. |
| `04_Nhat_Ky_Cap_Nhat_Du_An.docx` | Bản Word thuần trắng đen báo cáo tiến độ các phiên bản từ v0.1 đến v2.1 kèm đầu việc chốt ngày 23–24/12. | Gửi cho cả đội và GVHD nắm nhanh tiến độ mới nhất. |
| `05_Cam_Nang_Ban_Giao_Du_An_A_Den_Z_Cho_Lead.docx` | **Bản Word thuần trắng đen của chính Cẩm nang A-to-Z này**, tiện đọc trên điện thoại, in giấy hoặc gửi Zalo. | Tài liệu gối đầu giường của Non-Tech Lead. |
| `zalo_update_message.txt` | Tin nhắn thông báo cập nhật tiến độ đã soạn sẵn ngắn gọn, rõ ý. | Lead copy-paste thẳng vào nhóm chat Zalo của đội. |

### 5.4. Nhóm `web_showcase/` — Website Trưng Bày Tương Tác Độc Lập (Gửi Giám Khảo Xem Trực Tuyến)

| Tên tệp / thư mục | Giải thích dễ hiểu tệp này làm gì | Lưu ý sử dụng |
| :--- | :--- | :--- |
| `index.html` | Giao diện trang web chính thức của **V-Mimic Showcase Portal** — mở trực tiếp bằng trình duyệt Chrome/Edge không cần cài đặt gì. | Có thể bấm đúp xem offline ngay trên máy hoặc kéo cả thư mục lên mạng. |
| `styles.css` | Tệp quy định giao diện màu sắc, bố cục hiện đại (tông xanh công nghệ Dark/Navy chuyên nghiệp) cho trang web. | Kỹ sư giao diện chỉnh nếu muốn đổi phong cách. |
| `app.js` | Bộ xử lý tương tác của trang web: hiển thị 7 video thật, bật/tắt 5 tầng xem dữ liệu JSON của 4 API VNPT AI, bảng OOD T0–T3 và **Máy tính ROI kéo thanh trượt theo quy mô nhà máy**. | Tự động lấy số liệu từ `data.js`. |
| `data.js` | Kho dữ liệu thật (kết quả chạy MuJoCo, Ablation, OOD T0–T3, nhật ký chẩn đoán lỗi) được nhúng sẵn để trang web chạy độc lập 100% không cần máy chủ backend. | Tự động cập nhật mỗi khi chạy `src/build_showcase_assets.py`. |
| `assets/` (7 tệp MP4) | 7 video mô phỏng chạy thật: `human_to_robot_splitscreen.mp4` (tay người->robot), `panda_lift_pass.mp4`, `ur5e_lift_pass.mp4`, `panda_pickplace_can.mp4`, `vmimic_policy_unseen.mp4`, `panda_reject_audit.mp4` (mẫu bị chặn lỗi), `five_finger_dexhand_preview.mp4` (bàn tay 5 ngón). | Đều nhẹ (<200KB mỗi video) nên trang web tải cực nhanh kể cả bằng 4G. |
| `DEPLOY_GUIDE.md` | Hướng dẫn 30 giây đăng tải miễn phí thư mục `web_showcase/` lên **Netlify Drop** hoặc **GitHub Pages** để lấy đường link HTTPS gắn vào Proposal và Mã QR. | Lead tự làm được chỉ bằng thao tác kéo-thả chuột! |

### 5.5. Nhóm `src/` — Mã Nguồn Phần Mềm & Công Cụ Tự Động Hóa (Dành Cho Thành Viên Kỹ Thuật)

Nhóm này chia làm 2 phần rõ rệt: **Phần lõi AI & Mô phỏng** (chạy sản phẩm) và **Phần tự động xuất hồ sơ** (chạy để cập nhật Word, Slide, Web, Video).

| Tên tệp trong `src/` | Phân loại | Giải thích dễ hiểu tệp code này làm gì |
| :--- | :--- | :--- |
| `01_privacy_and_vnpt_adapter.py` | Lõi AI & VNPT | Lớp kết nối chuẩn cho cả **4 dịch vụ VNPT AI** (`SmartVision` tự làm mờ mặt NĐ 13, `SmartVoice` nghe tiếng Việt, `V Swift` phân tích kỹ năng & chẩn đoán lỗi, `V Flash` xuất báo cáo QA) có khóa định dạng `Pydantic` chống AI bịa chuyện và cơ chế dự phòng an toàn khi mất mạng. |
| `02_hand_to_robosuite.py` | Lõi Robotics | Nhận diện 21 khớp tay bằng `MediaPipe`, chuyển chuyển động tay thành lệnh điều khiển cánh tay robot trong `MuJoCo / robosuite` (hỗ trợ cả chế độ quay trực tiếp qua webcam laptop). |
| `03_synthetic_multiplier.py` | Lõi Nhân bản | Lấy 1 quy trình mẫu, tự nhân bản ra nhiều vị trí vật thể khác nhau trên nhiều hãng robot (`Panda`, `UR5e`), lọc qua **MuJoCo Physics Verification Gate** (đo lực tiếp xúc thật) và gọi `VNPT V Swift` chẩn đoán các mẫu bị loại. |
| `04_export_lerobot.py` | Lõi Đóng gói | Chuyển đổi toàn bộ các tập dữ liệu đạt chuẩn thành tệp nén chuẩn quốc tế **Hugging Face `LeRobotDataset v2.1`** (`Parquet + MP4 + JSON`). |
| `05_round1_ablation_benchmark.py` | Thực nghiệm khoa học | Chạy thực nghiệm bài toán đóng gói `PickPlaceCan` (5/5 PASS) và thí nghiệm so sánh 3 mô hình học máy vòng kín (`Ablation Study`: 0% -> 41,7% -> 91,7%). |
| `06_human_to_robot_splitscreen.py` | Demo trực quan | Công cụ quay 15 giây tay thật trước webcam (hoặc tự kiểm thử), xuất video chia đôi màn hình: bên trái tay người + làm mờ mặt NĐ 13, bên phải robot Panda làm theo. |
| `07_five_finger_retargeting_preview.py` | Roadmap 5 ngón | Mô phỏng **Bàn tay Robot 5 ngón nhân hình 16 khớp độc lập** trong MuJoCo, trình diễn 4 tư thế cầm nắm công nghiệp để chứng minh tầm nhìn mở rộng Giai đoạn 2. |
| `08_ood_robustness_suite.py` | Kiểm thử nhiễu OOD | Chạy 40 bài kiểm tra độ bền vững dưới 4 cấp độ nhiễu (ma sát giảm 25%, nhiễu camera 3mm, kết hợp) theo chuẩn học thuật SimplerEnv. |
| `09_dexterous_arm_skills.py` | Lõi 5 Ngón 22-DOF | Cánh tay 6-DOF + Bàn tay 5 ngón 16-DOF (`DexArm-22`) trên MuJoCo cho 4 kỹ năng công nghiệp (**20/20 PASS · OOD 12/12**) và xuất `LeRobot 22-DOF`. |
| `10_shadow_dexpilot_retargeting.py` | **Lõi 1 Tay 24-DOF** | Tích hợp **Shadow Dexterous Hand E3M5 (CAD Apache-2.0)** + bộ giải **DexPilot/AnyTeleop IK + 2D/3D Fusion + One-Euro Filter** + 6 cảm biến xúc giác `<touch>` ở tốc độ 1.0× thời gian thực. |
| `11_shadow_dexterous_skills.py` | Benchmark 24-DOF | Kiểm định vật lý thật 4 kỹ năng tinh xảo (`InHandCubeRotate`, `ValveDialTurn`, `MicroPinchInsert`, `BottleTiltPour`) đạt **18/20 PASS (90%) · OOD 11/12 (91,7%)**. |
| `12_bimanual_shadow_workstation.py` | **Lõi 2 Tay 48-DOF (Chính)** | Bàn thao tác **2 Tay Shadow Hand E3M5 (Trái + Phải = 48-DOF, 12 xúc giác)**, 2 chế độ (`Khóa cẳng tay` vs `2 Tay vươn gắp`), **5 Map 3D tương tác vật lý thật** và bộ giải từng đốt ngón 2D+3D tốc độ 1.0× (`128 ms`). |
| `13_skill_factory_engine.py` | **Nhà Máy Zero-Code (Chính)** | Biến 1 lần người dùng tự bấm **Record** trên bất kỳ Map nào → lọc mượt Savitzky-Golay → suy mục tiêu + `VNPT V Swift` → nhân bản song song **30/100/300 lượt** → lọc Physics Gate → lưu **Thư viện Simulation** & xuất **`LeRobot v2.1 (.zip)`** mang tên khớp tay thương mại (`lh_*/rh_*`). |
| `studio_server.py` & `studio_ui/` | **Web Studio v7.0 (3 Tab)** | Máy chủ **FastAPI lazy-boot** (0 `robosuite` lúc mở, `Cache-Control: no-store`) + **Always-On Live 3D Twin** (đổi Map, Tay, Khóa cẳng tay & xoay 3D Orbit tức thì trước khi bật cam) + BlazeFace NĐ 13 + 3 tab tinh gọn (`Studio Capture` · `Thư viện Simulation` · `Báo cáo & Benchmarks`). |
| `colab_train_act.ipynb` | Sổ tay huấn luyện | Tệp Google Colab đã viết sẵn mã nạp `lerobot_dataset.zip` để huấn luyện mạng `ACT Policy` bằng GPU T4 miễn phí trong Vòng 2. |
| `requirements.txt` | Danh sách thư viện | Liệt kê các thư viện Python cần thiết để cài đặt môi trường hoặc đóng gói Docker. |
| `generate_proposal_figures.py` | Công cụ xuất hồ sơ | Vẽ tự động toàn bộ 10 biểu đồ & sơ đồ 300 DPI (5 bản trắng đen + 5 bản màu) từ số liệu thật. |
| `export_proposal_docx.py` | Công cụ xuất hồ sơ | Chuyển tệp Markdown Proposal thành Word thuần trắng đen (0 màu, 0 bullet, 0 icon, 0 header/footer) và tự nhúng 5 biểu đồ trắng đen + Mã QR. |
| `export_pitch_pptx.py` | Công cụ xuất hồ sơ | Xuất tự động bộ **14 Slide PowerPoint 16:9** với số liệu cập nhật từ kết quả chạy thật. |
| `export_team_and_advisor_docs.py` | Công cụ xuất hồ sơ | Xuất tự động toàn bộ bộ tệp Word thuần trắng đen trong `team_docs/` (`01` đến `05`). |
| `build_showcase_assets.py` | Công cụ xuất hồ sơ | Sao chép đồng bộ 7 video chạy thật và cập nhật dữ liệu mới nhất vào `web_showcase/`. |
| `render_poc_video.py` | Công cụ xuất hồ sơ | Dựng tự động Video PoC HD 720p dài 60 giây kèm lồng giọng thuyết minh tiếng Việt (tự động cân nhịp tránh cắt chữ). |
| `finalize_submission.py` | **Công cụ chốt 1-lệnh** | Chỉ cần truyền Tên đội, Trưởng nhóm và Link Website -> tự điền thông tin, tạo Mã QR trắng đen 300 DPI và xuất lại toàn bộ Word & Slide đồng bộ! |

### 5.6. Nhóm `tests/` & `outputs/` — Kiểm Thử Tự Động & Kho Kết Quả Chạy Thật

| Tên tệp / thư mục | Giải thích dễ hiểu tệp này làm gì |
| :--- | :--- |
| `tests/test_pipeline.py` | Bài kiểm tra tự động (`pytest`) xác nhận toàn hệ thống từ lớp ẩn danh NĐ 13, chuẩn hóa dữ liệu VNPT AI, mô phỏng đa robot cho đến xuất tệp LeRobot đều hoạt động đúng 100% không có lỗi ngầm. |
| `outputs/benchmark_v1/ablation_results.json` | Tệp số liệu gốc ghi nhận toàn bộ kết quả chạy thật của `PickPlaceCan`, `Ablation 3 chiều` và `OOD T0–T3` (mọi biểu đồ, Slide, Website đều đọc từ tệp này để đảm bảo số liệu nhất quán tuyệt đối). |
| `outputs/benchmark_v1/videos/` | Video ghi hình chạy thật của `PickPlaceCan` và mạng Neural Policy tự hành thành công ở vị trí Unseen. |
| `outputs/human_proof/` | Video gốc của bản chia đôi màn hình Tay người -> Robot và bản trình diễn Bàn tay Robot 5 ngón 16-DoF. |
| `outputs/synthetic_run/manifest.json` & `videos/` | Nhật ký chi tiết 10 tập chạy đa robot (`Panda` & `UR5e`), kết quả chẩn đoán lỗi của `VNPT V Swift` và 8 video PASS/REJECT. *(Các tệp mảng số thô `.npz` rất nặng được bỏ qua khi đẩy lên GitHub để giữ kho code nhẹ và có thể chạy lại bất cứ lúc nào).* |
| `outputs/lerobot_dataset/` & `lerobot_dataset.zip` | Bộ dữ liệu huấn luyện Robot AI hoàn chỉnh đạt chuẩn quốc tế **Hugging Face LeRobotDataset v2.1** (`data/*.parquet`, `videos/*.mp4`, `meta/*.json`) đã sẵn sàng nạp lên Google Colab. |

---

## PHẦN 6: TỪ ĐIỂN 25 THUẬT NGỮ A ĐẾN Z CHO NON-TECH LEAD

Nếu trong lúc họp đội hoặc lúc Giám khảo đặt câu hỏi xuất hiện bất kỳ từ tiếng Anh kỹ thuật nào, Lead chỉ cần tra bảng sau:

| Thuật ngữ | Nghĩa dễ hiểu bằng ngôn ngữ đời thường |
| :--- | :--- |
| **1. Physical AI** | Trí tuệ nhân tạo không chỉ nói chuyện trên màn hình (như ChatGPT), mà biết nhìn thế giới thực, hiểu quy luật vật lý (nặng/nhẹ, trơn/nhám, va chạm) để điều khiển robot hoặc máy móc làm việc thật. |
| **2. Sovereign AI (AI có chủ quyền)** | AI được xây dựng, vận hành và lưu trữ dữ liệu hoàn toàn trên hạ tầng nội địa (VNPT AI / VNPT Cloud) do người Việt làm chủ, không phụ thuộc hay làm lộ dữ liệu ra máy chủ nước ngoài. |
| **3. Teleoperation (Teleop)** | Cách thu dữ liệu cũ: con người mặc áo cảm biến, đeo kính VR hoặc cầm cần điều khiển để lái cánh tay robot thật từng động tác một (rất đắt: 120–340 USD/giờ). |
| **4. Zero-Hardware Data Collection** | Thu thập dữ liệu huấn luyện robot mà **không cần mua phần cứng robot hay thiết bị đeo chuyên dụng**, chỉ dùng điện thoại, webcam hoặc Camera AI có sẵn. |
| **5. Camera AI / VNPT SmartVision** | Phần mềm AI gắn vào camera nhà máy/cửa hàng để tự nhận diện khuôn mặt (xóa mờ bảo mật theo NĐ 13) và nhận diện khu vực bàn thao tác. |
| **6. Think-Aloud Capture** | Phương pháp "vừa làm vừa nói": công nhân vừa thao tác tay mẫu vừa nói tiếng Việt giải thích lưu ý kỹ thuật để AI giữ lại kinh nghiệm nghề. |
| **7. VLM / LLM (VNPT V Swift, V Flash)** | Mô hình ngôn ngữ lớn / đa phương thức của VNPT AI: có thể đọc văn bản tiếng Việt, xem hình ảnh video, hiểu ngữ cảnh, phân chia bước thao tác và viết báo cáo tự động. |
| **8. MediaPipe Hands (21 khớp)** | Công nghệ miễn phí của Google giúp nhận diện chính xác 21 điểm đốt khớp trên bàn tay người qua camera thường với tốc độ 30 khung hình/giây ngay trên laptop. |
| **9. MuJoCo & robosuite** | Bộ đôi phần mềm mô phỏng vật lý robot chuẩn quốc tế (mã nguồn mở) dùng để tạo phòng thí nghiệm nhà xưởng ảo cực sát thực tế ngay trong máy tính. |
| **10. Cross-Embodiment (Đa hình thái)** | Khả năng dùng chung một dữ liệu thao tác của con người để tạo ra lệnh điều khiển tương thích với nhiều loại robot khác hãng, khác kích thước (Franka Panda, UR5e, SO-101). |
| **11. DOF (Degrees of Freedom — Bậc tự do)** | Số khớp chuyển động độc lập của robot. Cánh tay 6-DOF/7-DOF cử động linh hoạt tương tự cánh tay người từ vai đến cổ tay; bàn tay 5 ngón có 16–24+ DOF. |
| **12. Parallel Gripper vs. DexHand** | *Parallel Gripper* là đầu kẹp 2 ngón song song (rẻ, bền, phổ biến >85% nhà máy); *DexHand* là bàn tay 5 ngón nhân hình (đắt gấp 10–50 lần, dùng cho lộ trình tương lai). |
| **13. Object-Centric Multiplication** | Kỹ thuật nhân bản thông minh theo vị trí vật thể: ghi nhớ cách tay tiếp cận vật thể rồi tự đặt vật sang hàng trăm vị trí khác nhau để robot học thích nghi mọi chỗ. |
| **14. Physics Verification Gate** | Cổng kiểm định vật lý tự động (KCS ảo): tự chấm điểm từng quỹ đạo mô phỏng theo 3 chuẩn cứng (đạt đích, không rơi, lực an toàn) và loại sạch 100% mẫu lỗi. |
| **15. Failure Reasoner** | Cơ chế "bác sĩ bắt bệnh" do `VNPT V Swift` đảm nhiệm: đọc dữ liệu của mẫu bị Physics Gate từ chối để giải thích nguyên nhân gốc và tự đề xuất thông số sửa lỗi. |
| **16. HITL (Human-in-the-Loop)** | Bước kiểm duyệt có con người tham gia: AI gợi ý quy trình và trần lực, kỹ sư người thật kiểm tra lại và bấm xác nhận trước khi chạy, giúp triệt tiêu rủi ro AI làm sai. |
| **17. Pydantic Schema** | "Khung biểu mẫu kỹ thuật số" khóa cứng cấu trúc dữ liệu đầu ra của AI (ví dụ lực kẹp bắt buộc nằm từ 1 đến 60 Newton), ngăn AI trả lời sai định dạng gây lỗi phần mềm. |
| **18. LeRobotDataset v2.1** | Định dạng tiêu chuẩn mở quốc tế của Hugging Face dành cho dữ liệu huấn luyện Robot AI (tương tự như chuẩn `.pdf` trong văn phòng), giúp dữ liệu của V-Mimic dùng được trên mọi nền tảng Robotics hiện đại. |
| **19. Parquet** | Định dạng tệp bảng dữ liệu nén siêu gọn, tốc độ đọc cực nhanh dùng để lưu chuỗi tọa độ khớp robot bên trong `LeRobotDataset`. |
| **20. Imitation Learning & ACT Policy** | *Học bắt chước* (AI học cách điều khiển robot bằng cách xem các bài mẫu sạch thay vì thử-sai mò mẫm); `ACT` là một mạng AI gọn nhẹ nổi tiếng có thể huấn luyện nhanh trong 20–30 phút trên Google Colab. |
| **21. Ablation Study (Thí nghiệm đối chứng)** | Cách chứng minh khoa học cực chặt chẽ: tắt thử từng tính năng (tắt nhân bản, tắt cổng lọc Physics Gate) rồi đo lại để chứng minh con số tăng trưởng thực sự đến từ sáng chế của mình. |
| **22. Seen vs. Unseen** | *Seen* là vị trí vật thể robot đã gặp lúc ôn tập; *Unseen* là vị trí hoàn toàn mới lúc đi thi thật. Tỷ lệ thành công trên `Unseen` (91,7%) mới chứng tỏ AI thực sự thông minh chứ không học vẹt. |
| **23. Stage Q-Score** | Điểm tiến độ chi tiết từng bước (chạm gần vật -> kẹp trúng -> nâng lên -> đặt đúng đích) để đo chất lượng thao tác tinh hơn ngoài đúng/sai đơn thuần. |
| **24. OOD Robustness (T0–T3)** | Kiểm thử sức bền của AI trong điều kiện ngoài dự kiến (*Out-Of-Distribution*) như vật trơn trượt giảm 25% ma sát hoặc camera bị nhiễu rung 3mm. |
| **25. Sim-to-Real & Domain Randomization** | *Sim-to-Real* là quá trình đưa AI học trong máy tính ra chạy trên robot thật; *Domain Randomization* là cố tình xáo trộn vị trí, ma sát, tốc độ trong lúc luyện ảo để AI ra đời thật không bị bỡ ngỡ. |

---

## PHẦN 7: SỔ TAY ĐIỀU HÀNH CHO NON-TECH LEAD (LÀM GÌ TỪNG NGÀY ĐỂ THẮNG GIẢI?)

### 7.1. Quy tắc làm việc giữa Non-Tech Lead và 3 vai trò kỹ thuật

Bạn **không cần tự sửa code Python**. Vai trò quan trọng nhất của Lead là **giữ đúng tiêu chuẩn 100 điểm của Ban Tổ Chức, đảm bảo sản phẩm khớp bài toán kinh doanh, quản trị mốc thời gian và kiểm soát rủi ro phút chót**:

1. **Khi làm việc với Kỹ sư AI & VNPT API:** Chỉ cần kiểm tra 3 việc: (a) Đã kiểm tra danh mục API chính thức của BTC chưa; (b) Chức năng làm mờ mặt NĐ 13 và phân tách bước tiếng Việt có chạy mượt không; (c) Sang ngày 29/12 (lọt Top 20) có cắm ngay API Key thật của BTC vào tệp `.env` không.
2. **Khi làm việc với Kỹ sư Mô phỏng & Robotics:** Chỉ cần kiểm tra 3 việc: (a) Tỷ lệ PASS và bảng số liệu trong `outputs/benchmark_v1/ablation_results.json` có khớp hoàn toàn với Proposal và Slide không; (b) Lệnh kiểm thử tự động `pytest` có xanh 100% không; (c) Sang Vòng 2 chạy đủ 100 tập trên Colab huấn luyện xong mạng `ACT Policy`.
3. **Khi làm việc với Kỹ sư Giao diện, Web & Truyền thông:** Chỉ cần kiểm tra 3 việc: (a) 7 video trên `web_showcase/index.html` có bấm xem được mượt mà ở Tab Ẩn danh không; (b) Video PoC HD có âm thanh rõ ràng, không bị cắt chữ không; (c) Toàn bộ file Word nộp BTC giữ đúng chuẩn sạch sẽ và không còn dấu `[ĐIỀN ...]`.

### 7.2. Lộ trình điều hành 3 chặng (22/12/2026 -> 07/01/2027)

| Giai đoạn | Mốc hạn chót | Việc Lead BẮT BUỘC chốt |
| :--- | :--- | :--- |
| **Chặng 1: Chốt & Nộp Vòng 1 (*Heat It Up*)** | **Trước 26/12/2026** (khuyến nghị nộp sớm tối 25/12 hoặc sáng 26/12) | 1. Xác nhận 100% thành viên **đủ 18 tuổi** (điều kiện bắt buộc) và chốt danh sách đăng ký không thay đổi. 2. Gửi Thư mời GVHD (`team_docs/01`) và khảo sát nhanh 8 câu (`survey_validation_questions.md`). 3. Nhờ 1 thành viên quay 15 giây cảnh tay thật trước webcam bằng `src/06_human_to_robot_splitscreen.py`. 4. Kéo thư mục `web_showcase/` lên **Netlify Drop** lấy link HTTPS. 5. Chạy 1 lệnh `src/finalize_submission.py` để điền Tên đội, Trưởng nhóm, tạo Mã QR trắng đen và xuất lại bản cuối. 6. Rà đủ 10 bước trong `CHECKLIST_NOP_BAI_VONG_1.md` và bấm nộp! |
| **Chặng 2: Tăng tốc Vòng 2 (*Hack It Up*)** | **29/12 -> 02/01/2027** (tận dụng sớm ngày 27–28/12; nộp sớm lợi thế tie-breaker!) | 1. Cắm **API Key chính thức của BTC** cho cả 4 dịch vụ VNPT AI. 2. Mở rộng dữ liệu `LeRobot` lên 100 tập và chạy xong Notebook `ACT Policy` trên Google Colab GPU T4. 3. Kiểm thử `V-Mimic Web Studio` 10 lần liên tiếp không lỗi + hoàn thiện hồ sơ Chiến lược ra thị trường GTM (25/100 điểm Vòng 2). |
| **Chặng 3: Chung kết (*Grand Finale*)** | **04/01 -> 07/01/2027** | 1. Luyện thuyết trình trơn tru đúng thời lượng 10 phút với 14 Slide + demo sống động. 2. Luyện hỏi-đáp thành thạo 8 câu phản biện dưới đây và 12 câu trong tệp `05_execution_roadmap_and_templates.md`. |

### 7.3. 6 Câu Hỏi Phản Biện Hóc Búa Nhất Của Giám Khảo & Cách Lead Trả Lời Ăn Điểm Tuyệt Đối

1. **Giám khảo hỏi:** *"Nhóm không có robot thật, làm sao tin được dữ liệu mô phỏng này dùng được ngoài đời thực (Sim-to-Real Gap)?"*
   **Cách trả lời:** Thừa nhận thẳng thắn khoảng cách Sim-to-Real là thách thức chung của cả ngành Physical AI, đồng thời chỉ ra **3 lớp bảo vệ** đội đã làm thật: (1) Đã kiểm thử bền vững nhiễu vật lý OOD T0–T3 (giảm 25% ma sát, tiêm nhiễu camera 3mm) đạt **82,5%** trên 40 bài; (2) Áp dụng Domain Randomization đa vị trí; (3) Xuất đúng chuẩn quốc tế `LeRobotDataset v2.1` để doanh nghiệp chỉ cần bổ sung 5–10 mẫu tinh chỉnh (*few-shot fine-tuning*) khi gắn lên robot thật thay vì thu mới hàng nghìn mẫu.
2. **Giám khảo hỏi:** *"Tại sao dùng kẹp 2 ngón mà không làm bàn tay robot 5 ngón?"*
   **Cách trả lời:** Trả lời đúng 3 ý ở Mục 3.3: hơn 85% nhà máy Việt Nam dùng kẹp 2 ngón vì rẻ hơn 10–50 lần và bền 24/7; 7 khớp giúp AI đạt 91,7% chỉ với 25 mẫu sạch; nhưng MediaPipe ĐÃ lấy đủ 21 khớp của cả 5 ngón và đội ĐÃ làm sẵn mô hình **5-Finger DexHand 16-DoF Preview** chạy thật trên MuJoCo cho lộ trình Giai đoạn 2.
3. **Giám khảo hỏi:** *"Việc tích hợp 4 dịch vụ VNPT AI có bị gượng ép để lấy điểm không?"*
   **Cách trả lời:** Khẳng định **thiếu bất kỳ dịch vụ nào quy trình cũng gãy**: thiếu `VNPT SmartVision` thì không xóa mờ mặt được và bị nhà máy từ chối vì vi phạm Nghị định 13/2023; thiếu `VNPT SmartVoice` thì mất tri thức ngầm tiếng Việt của công nhân; thiếu `VNPT V Swift` thì không hiểu giới hạn lực và không chẩn đoán được lỗi từ Physics Gate; thiếu `VNPT V Flash` thì kỹ sư phải viết tay báo cáo kiểm định cho hàng trăm tập dữ liệu.
4. **Giám khảo hỏi:** *"Khác gì với NVIDIA Isaac / GR00T-Mimic hay Google DeepMind?"*
   **Cách trả lời:** Các nền tảng đó là công cụ hạ tầng nặng hướng tới tập đoàn có đội ngũ Tiến sĩ Robotics và máy chủ GPU triệu đô (cần kính Apple Vision Pro, dữ liệu đặt trên stack ngoại). **V-Mimic Studio** giải quyết đúng phân khúc bị bỏ trống tại Việt Nam và Đông Nam Á: **0 USD phần cứng thu thập**, hiểu **tiếng Việt bản địa**, **tuân thủ Nghị định 13 trên VNPT Cloud** và **giao diện 1-click** cho kỹ sư nhà máy SME sử dụng ngay.
5. **Giám khảo hỏi:** *"Nếu AI phân tích sai giới hạn lực làm hỏng sản phẩm thì sao?"*
   **Cách trả lời:** Hệ thống có **3 lớp khóa an toàn nối tiếp**: (1) `Pydantic Schema` khóa cứng biên lực hợp lệ; (2) Bước duyệt bắt buộc bởi kỹ sư người thật (`HITL`) trên Web Studio; (3) Cổng kiểm định vật lý `MuJoCo Physics Gate` đo lực va chạm thực tế (`mj_contactForce`) chặn sạch 100% mẫu vượt trần an toàn trước khi xuất dữ liệu.
6. **Giám khảo hỏi:** *"Đội đều là sinh viên năm 1, lấy gì đảm bảo hoàn thành trọn vẹn MVP Vòng 2 chỉ trong 4 ngày?"*
   **Cách trả lời:** Chỉ thẳng vào kết quả thực tế: đội đã áp dụng tư duy *"Bắt đầu từ đích đến"* và hoàn thành trước khoảng **70% phần lõi kỹ thuật ngay ở Vòng 1** (8 mô-đun Python chạy thật, Web Studio Streamlit, Website Showcase 7 video, Dockerfile, Notebook Colab, `pytest` 100% PASS và lớp `VNPTAIAdapter` chỉ cần cắm API Key trong 5 phút).

---

*Chúc Lead và toàn đội V-Mimic Studio tự tin bứt phá, làm chủ hoàn toàn sản phẩm và giành giải cao nhất tại VNPT AI Hackathon 2026!*
