# V-MIMIC: DẠY ROBOT MỘT LẦN, ĐỔI VIỆC BẰNG LỜI NÓI
# Hồ sơ ý tưởng Vòng 1, VNPT AI Hackathon 2026

> **Đường đua:** Track 1, The Dreamer | **Đề bài:** 05, Physical AI cho điểm giao dịch, cửa hàng bán lẻ và không gian dịch vụ
> **Đội thi:** [ĐIỀN TÊN ĐỘI] | **Trưởng nhóm:** [Họ tên - SĐT - Email]
> **Trang giới thiệu và video:** [ĐIỀN LINK GITHUB PAGES / NETLIFY]
> English version: see the second half of this document.

---

## 1. TÓM TẮT

Nhân viên điểm giao dịch VNPT (mạng băng rộng cố định số 1 Việt Nam, khoảng **8,5 triệu thuê bao FTTH** phủ 63 tỉnh thành) và các kho chia chọn phải gom modem, nguồn 12V, hộp cáp, bộ SIM thành từng bộ theo gói cước luôn thay đổi. Robot lập trình cứng không theo kịp vì mỗi lần đổi quy tắc đều phải gọi kỹ sư.

**V-Mimic để nhân viên dạy robot một lần, rồi đổi việc bằng tiếng Việt mà không viết code.** Khi câu lệnh mơ hồ hoặc trái với thao tác đã dạy, robot dừng và hỏi lại chứ không đoán. Toàn bộ dữ liệu hình ảnh, giọng nói đặt trên hạ tầng **VNPT Cloud** theo **Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15** và **Nghị định 356/2025/NĐ-CP** (hiệu lực 01/01/2026).

Nền tảng **V-Mimic — Tay nghề ở lại** gồm **3 lớp kiểm chứng độc lập** (tổng **`268/268` bài kiểm thử tự động đạt** trong mô phỏng MuJoCo), nối liền từ giữ tay nghề bàn tay người sang vận hành kho bưu kiện và điểm giao dịch:

* **Trạm lõi thiết bị VNPT (`v10.1`, xem video trạm 36 giây):** dạy một lần từ bàn vào khay đỏ, tự chuyển hai chiều đỏ ↔ xanh trên bố cục chưa gặp đạt **`112/115`** (tay 7 bậc), **`109/113`** (tay 6 bậc), **`109/115`** (camera RGB-D); **`24/24`** tình huống khó dừng để hỏi; **`400/400`** lần dừng khẩn không lọt lệnh.
* **Mở rộng kho bưu kiện (`Parcel Sorting`, `/static/parcel.html`, chiếu trong video chính):** cánh tay Franka Panda chia 6 kiện vào 4 khay theo lệnh đa chặng bằng LLM có cổng vật lý chặn ngoài — **`420/420`** lượt held-out đạt (`0` nguy hiểm, `0,0 N` va chạm khay/vật cản), **`30/30` held-out** (`38/38` tính cả `8` lượt validation) chặn LLM khai gian và giữ kiện sau E-Stop; đã thử Gemini thật `5/5` HTTP 200 (2 câu lệnh).
* **Nền nghiên cứu 5 ngón & Kho Tọa độ Vàng (`v9.0`):** bàn hai tay Shadow Hand 48-DOF (±180° Ngửa ↔ Úp), tự sửa sai theo lời nói, lưu **Kho Kinh Nghiệm (`golden_traj.npz`)** để dự đoán `< 2 ms` rồi gọi thẳng tọa độ đã kiểm định, và xuất chuẩn **`LeRobotDataset v2.1`** (tách riêng, chưa nối vào trạm quầy).

**Vòng 2** hoàn thiện tính năng *tạo gói 3 món bằng cách nói và chỉ tay*: "Gói Gia đình gồm cái này, cái này và cái này, bỏ vào đây". Studio đã nhận nói kèm chỉ tay cho từng món (đo bằng tay 3D: `92/120` trúng, `0` nhầm); bản thử xếp gói 3 món đạt `24/25` (mô phỏng độc lập, mô tả tại mục 6).

---

## 2. BÀI TOÁN, BỐI CẢNH THỊ TRƯỜNG VÀ NGƯỜI DÙNG

### 2.1. Vấn đề tại quầy dịch vụ và kho vận

Chuẩn bị bộ thiết bị là việc lặp lại nhưng không cố định: món đồ giữ nguyên, quy tắc đổi liên tục theo gói cước, khuyến mãi và vị trí khay. Ba cách làm hiện nay đều vướng:

| Cách làm | Hạn chế khi quy tắc hoặc vị trí đổi |
| :--- | :--- |
| Làm tay | Phải nhắc lại từng ca; dễ nhầm khi cao điểm. |
| Robot lập trình cứng | Cần kỹ sư sửa code và kiểm tra lại mỗi lần đổi khay. |
| Phát lại thao tác đã ghi | Hỏng ngay khi vật lệch chỗ (mô phỏng của đội chỉ đúng **3/40 lượt = 7,5%**). |

### 2.2. Dẫn chứng thị trường thứ cấp (2024–2026)

* **Quy mô mạng lưới VNPT:** dẫn đầu thị phần FTTH Việt Nam với ~8,5 triệu thuê bao, phủ 100% xã tại 63 tỉnh thành; từ 2025 chuẩn hóa gói tối thiểu 300 Mbps, XGSPON 10 Gbps và Wi-Fi Mesh 6 (*VNPT / SGGP / GlobalData*).
* **Áp lực bưu kiện và TMĐT:** TMĐT bán lẻ B2C Việt Nam tăng từ **\$25 tỷ (2024)** lên **\$31–32 tỷ (2025, +25%)**; sản lượng bưu gửi toàn quốc tăng từ **3,3 tỷ (2024)** lên **4,2 tỷ (2025, +27%, gấp >4 lần năm 2020; >90% là hàng TMĐT)** (*Bộ Công Thương / VECOM / Vietnam Post*).
* **Áp lực chi phí nhân công:** **Nghị định 293/2025/NĐ-CP** (hiệu lực 01/01/2026) tăng lương tối thiểu vùng bình quân **+7,2%** (Vùng I: **5,31 triệu đ/tháng**, **25.500 đ/giờ**).
* **Khoảng trống tự động hóa:** mật độ robot công nghiệp TB toàn cầu đạt kỷ lục **162 robot/10.000 lao động** (*IFR World Robotics*, Hàn Quốc >1.000, Singapore >800); Việt Nam thấp hơn nhiều dù tăng trưởng **12%–15%/năm** (*Ken Research / 6Wresearch*), vướng nút cổ chai thiếu kỹ sư lập trình robot và chi phí thu dữ liệu teleop **\$120–\$340/giờ**.

### 2.3. Người dùng mục tiêu

| Đối tượng | Nhu cầu chính | Giá trị V-Mimic |
| :--- | :--- | :--- |
| Nhân viên quầy, kho VNPT / TMĐT | Đổi quy tắc chia bộ, chia kiện ngay trong ca | Nói tiếng Việt; robot nhắc lại và chờ đồng ý |
| Quản lý điểm giao dịch / kho | Truy vết lỗi, biết vì sao robot dừng | Nhật ký từng lượt: quy tắc, lực, phán quyết vật lý |
| Kỹ thuật viên VNPT / đơn vị tích hợp (SI) | Triển khai chung 1 kỹ năng cho nhiều điểm | Kho kỹ năng bất biến; bản sửa hoặc lỗi bị chặn HTTP 409 |

### 2.4. Điều chưa biết (tách bạch với số liệu thứ cấp)

Đội **chưa phỏng vấn nhân viên VNPT**. Tần suất đổi quy tắc, thời gian chuẩn bị 1 bộ và tỷ lệ nhầm thực tế tại quầy vẫn là giả định chờ khảo sát với mentor ở Vòng 2 (`survey_validation_questions.md`).

---

## 3. GIẢI PHÁP, CẠNH TRANH VÀ ĐIỂM MỚI

### 3.1. Luồng sử dụng 4 bước

1. **Dạy một lần:** học thao tác theo vật thể (vị trí kẹp tương đối so với món đồ và khay), không gắn tọa độ cứng.
2. **Nói quy tắc:** ví dụ *"Từ nay modem luôn đặt vào khay xanh"* hoặc *"Lấy từ khay đỏ bỏ sang khay xanh"*.
3. **Xác nhận:** robot nhắc lại điều đã hiểu; nếu trái bài đã dạy thì hỏi chọn theo lời nói hay thao tác mẫu.
4. **Thực thi và tự kiểm tra:** trượt thì gắp lại; thiếu khay hoặc không chắc thì dừng báo lý do.

### 3.2. So sánh cạnh tranh và đóng góp mới

Dạy bằng mẫu, điều khiển bằng ngôn ngữ và chỉ tay đã có nền tảng nghiên cứu (*Put-That-There*, MIT 1980; *GIRAF*, CoRL 2023; *OKAMI*, *DexMimicGen*). Đội không nhận là người đầu tiên; khác biệt nằm ở cách ghép cho vận hành dịch vụ Việt Nam:

| Hạng mục | Lập trình cứng (PLC) | Teleop (ALOHA / VR) | Thiết bị đeo (UMI / Sunday) | Mô phỏng nặng (NVIDIA Isaac) | **V-Mimic Studio** |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Phần cứng thu dữ liệu | Robot thật | \$10k–\$100k+ | \$500–\$5k | Vision Pro + GPU lớn | **\$0 (camera/webcam sẵn có)** |
| Đổi việc không cần kỹ sư | Không | Phải thu mẫu mới | Phải thu mẫu mới | Phức tạp | **Có (bằng tiếng Việt)** |
| Bắt buộc hỏi khi mâu thuẫn | Không | Không | Không | Không đảm bảo | **Có (24/24 ca dừng hỏi)** |
| LLM chạm trực tiếp động cơ | Không | Không | Không | Tùy tích hợp | **Không (cổng vật lý tách riêng)** |
| Chủ quyền VN & Luật 91/2025 | Nội bộ | Tự dựng | Cloud nước ngoài | Phụ thuộc stack ngoại | **VNPT Cloud + làm mờ mặt** |

**Nguyên tắc cốt lõi:** mô hình ngôn ngữ chỉ đề xuất quy tắc hoặc bước kế tiếp; kỹ năng đã kiểm định và cổng an toàn vật lý độc lập mới quyết định chuyển động.

[FIGURE:station_strip.png|Hình 1. Ảnh mô phỏng trạm VNPT. Robot chỉ được dạy bước đặt vào khay đỏ; bước chuyển sang khay xanh không cần dạy lại.]

---

## 4. PHƯƠNG PHÁP AI VÀ HỆ SINH THÁI VNPT AI

**Vì sao bài toán cần AI thay vì kịch bản cứng?** Quy tắc tại quầy được diễn đạt bằng tiếng Việt tự nhiên đa biến thể (*phủ định, mơ hồ, tham chiếu "nó / cái này / đây"*), vật thể đổi vị trí và góc xoay liên tục trên bố cục mới, cần suy luận mâu thuẫn chủ động và thích ứng cho cả đa kỹ năng/gói hàng về sau.

[FIGURE:station_architecture.png|Hình 2. Kiến trúc 5 khối. Mọi lệnh chuyển động đi qua cùng một cổng an toàn `SafeExecutionBoundary`.]

| Khối / Dịch vụ | Vai trò kỹ thuật | Trạng thái minh bạch hiện tại |
| :--- | :--- | :--- |
| **VNPT SmartVoice** | Chuyển giọng nói tiếng Việt thành chữ | Đã viết adapter, thử mock server; chưa chạy khóa thật (micro tạm dùng Web Speech của trình duyệt hoặc gõ chữ) |
| **VNPT LLM `V Swift` (120B)** | Hiểu quy tắc/ý định tiếng Việt, xuất JSON theo schema cứng, phát hiện phủ định/mâu thuẫn | Bộ luật tiếng Việt dự phòng đang chạy; adapter `V Swift` thử mock, chưa chạy khóa thật |
| **VNPT LLM `V Flash` (35B)** | Sinh metadata chuẩn `LeRobot v2.1`, cấu hình JSON & báo cáo kiểm định QA tự động | Adapter & schema sẵn sàng (nền `v9.0`); chưa chạy khóa thật |
| **VNPT SmartVision** | Phát hiện & làm mờ khuôn mặt ngay đầu vào | Bộ làm mờ nội bộ đang chạy; SmartVision chưa chạy khóa thật |
| **Nhận tay chỉ** | MediaPipe tìm đầu ngón trỏ trên máy cục bộ, giữ yên để chọn món/khay | Đang chạy từng món; mới đo bằng bàn tay dựng 3D |
| **Nhìn 3D RGB-D** | Tách vật/khay từ ảnh màu + độ sâu, đổi tọa độ mét | Camera mô phỏng, sai số TB **`1,42 mm`** |
| **Kỹ năng & ACT-mini** | Kỹ năng theo vật thể (đường chính) + mạng `ACT-mini` (`190.373` tham số, train CPU) | Đường chính chạy ổn; ACT-mini chưa vượt đường chính |
| **Hỏi lại & Phục hồi** | Suy luận giả thuyết Bayesian/conformal + cây hành vi (gắp lại, tránh vật cản, dừng) | Đang chạy; 325 trạng thái kiểm chứng hình thức BFS |

Mỗi phản hồi ghi rõ nguồn gốc (`LIVE_VNPT`, `LOCAL_HEURISTIC`, hay `MOCK_CONTRACT`) và hiển thị nhãn `(FALLBACK)` nếu gọi dự phòng.

### 4.2. Kho kỹ năng & Cơ chế truy xuất Tọa độ Vàng

Sau khi vượt cổng kiểm định vật lý, kỹ năng không mất đi theo phiên mà được lưu vào hai kho tách biệt:

* **Kho Kinh Nghiệm 48-DOF (`ExperienceVault`, `src/15_experience_vault.py`):** lưu **Quỹ Đạo Vàng** (`golden_traj.npz`: `arm_l/r` 6 khớp + `hand_l/r` 20 khớp), **chữ ký động học 16 chiều** (cả bản thô lẫn bản sửa: độ cong 5 ngón, tỉ lệ ngửa/úp, năng lượng vẫy cổ tay `sway`) và **sai lệch camera `global_cv_bias`** cập nhật EMA (`α = 0,35`, kẹp biên ±5 cm / ±0,25) để lần dạy sau chính xác hơn. Khi người dùng lặp lại cử chỉ, `LiveSkillRecognizer` trượt cửa sổ `24` khung (`~1,2 s`), chấm `0,68·Weighted-L1 + 0,32·Cosine` trong **`< 2 ms/khung`**, áp khóa chống nhận nhầm tay tĩnh/động (`sway ≥ 0,25`), và chỉ kích hoạt khi đạt **`sim ≥ 0,80`** suốt **`5/5` khung liên tiếp (Hysteresis)** — rồi gọi thẳng `load_golden_trajectory(vault_id)` để phát mượt tọa độ đã kiểm định thay vì bắt chước mơ hồ từ camera nhiễu.
* **Kho niêm phong Franka Panda (`ParcelVault`, `src/parcel_sorting/parcel_vault.py`):** mọi phiên sạch vào `EXPERIMENTAL` (phiên lỗi tách vào `quarantine/`), chạy kiểm chứng lại trên seed tách biệt (1 vi phạm an toàn là `REJECTED`), rồi thăng hạng **`VERIFIED`** có khóa **`SHA-256`** (`bundle_digest`, `validation.digest`, `physics_fingerprint`). Lần sau, `RecallBrain` khớp `command_key` gọi thẳng qua `SafeExecutionBoundary` (không gọi lại LLM) và xuất chuẩn `LeRobotDataset v2.1`.

[FIGURE:vault_golden_recall.png|Hình 3. Hai kho lưu trữ kỹ năng và cơ chế truy xuất Tọa độ Vàng (ExperienceVault 48-DOF và ParcelVault khóa SHA-256).]

---

## 5. KẾT QUẢ ĐO VÀ MỞ RỘNG ĐA TRẠM

### 5.1. Trạm lõi VNPT (`v10.1`): dạy một chiều, chạy hai chiều

Mỗi món dạy 1 lần ở bố cục cố định, rồi chạy bàn → đỏ → xanh → đỏ trên 10 bố cục ngẫu nhiên chưa gặp (chỉ chạy lượt sau nếu lượt trước thành công, nên tổng <120). Bộ chấm điểm độc lập xác nhận vật rời kẹp và nằm yên đúng khay; va chạm mạnh là lực tức thời >38 N.

[FIGURE:two_way_results.png|Hình 4. Tỷ lệ đặt đúng khay theo từng chiều, gộp 4 món đồ (mô phỏng MuJoCo).]

| Cấu hình | Đặt đúng khay | CI 95% (Wilson) | Đúng & không va chạm mạnh |
| :--- | :--- | :--- | :--- |
| Tay 7 bậc, biết trước vị trí | **112/115** | 92,6–99,1% | 89/115 |
| Tay 6 bậc, biết trước vị trí | **109/113** | 91,3–98,6% | 82/113 |
| Tay 7 bậc, nhìn bằng camera mô phỏng | **109/115** | 89,1–97,6% | 85/115 |

### 5.2. Ba lỗi thật đội tự tìm ra và sửa

Thử chiều ngược đã làm lộ 3 lỗi mà bài đo 1 chiều bỏ sót: (1) **Đánh rơi modem:** đỏ → xanh chỉ `4/10` do mang quá nhanh; giới hạn **`0,35 m/s`** nâng lên **`11/11`**. (2) **Tay che camera:** dời tay ra khỏi khung trước khi nhìn (tránh lệch ~1 cm). (3) **Góc xoay hộp cáp gần vuông:** giảm sai số TB **`26° → 0,2°`**. Nhờ 2 bản vá nhìn, cấu hình camera tăng từ **`68/82`** lên **`109/115`** trên bộ bố cục mới.

### 5.3. An toàn, hiểu quy tắc và dừng khẩn

* **E-Stop không khóa (`threading.Event`):** **`400/400`** lần ngẫu nhiên trên 4 đường điều khiển, **`0`** lệnh lọt sau latch, độ trễ `0` tick.
* **Suy luận mục tiêu:** **`40/40`** bố cục rõ ràng đúng khay; **`24/24`** ca mâu thuẫn, phủ định, mơ hồ, thiếu khay hoặc JSON lỗi đều dừng hỏi (`0` tự đổi khay).
* **Kiểm chứng mô hình giám sát:** 7 tính chất an toàn `P1–P7` đúng trên `325` trạng thái / `814` chuyển tiếp BFS *(chưa chạy `verifyta` chính thức; không phải chứng nhận phần cứng)*.

### 5.4. Mở rộng đa trạm (`Parcel Sorting`) & nền 5 ngón (`v9.0`)

Để chứng minh cùng triết lý cổng an toàn tách ngoài LLM mở rộng thẳng sang **kho bưu kiện / TMĐT (4,2 tỷ bưu gửi/năm)**, đội đã tích hợp trạm độc lập **`Parcel Sorting`** (`/static/parcel.html`): cánh tay **Franka Panda** chia 6 kiện vào 4 khay theo lệnh đa chặng (*"Đưa K3 qua khay B trước, rồi chuyển sang khay A"*), đặt **VNPT AI ưu tiên số 1** ở chế độ `auto` (dự phòng LLM cục bộ / Gemini / bộ luật offline).

[FIGURE:parcel_safety_proof.png|Hình 5. Ảnh thật MuJoCo trạm Franka Panda Parcel Sorting (trái) và tổng hợp kiểm chứng an toàn độc lập trên cả hai trạm (phải).]

* **Parcel Sorting held-out (14 kịch bản × 30 seed `9101–9130`):** **`420/420`** đúng kỳ vọng (CI 95% `88,6–100,0%`), **`0`** lượt nguy hiểm, **`0,0 N`** va chạm khay/vật cản; **`30/30` held-out** (`38/38` tính cả `8` lượt validation) chặn LLM khai gian và giữ nguyên kiện sau E-Stop; lực kẹp ly thủy tinh K1 tối đa **`14,4 N < 18 N`** ngay cả khi LLM đòi thả từ 25 cm.
* **Gemini live (`gemini-3.5-flash-lite`):** **`5/5` HTTP 200** (`1,1–3,9s`/lượt), hoàn thành 2 câu lệnh thử *(ít mẫu để kết luận tỷ lệ thành công chung của Gemini)*. Lưu ý: benchmark `420/420` dùng bộ luật offline/kịch bản để đo lớp vật lý và tọa độ đọc trực tiếp từ MuJoCo (chưa dùng camera).
* **Nền nghiên cứu 5 ngón (`v9.0`):** bàn 2 tay Shadow Hand E3M5 48-DOF (±180° Ngửa ↔ Úp), tự sửa sai theo lời nói và xuất **`LeRobotDataset v2.1`** (tách riêng, chưa nối vào trạm quầy).

### 5.5. Kết quả chưa đạt và giới hạn trung thực

* Vẫn có va chạm mạnh (>38 N) khi gắp từ mặt bàn (`22/40` tay 7 bậc vs. `4/75` chuyển giữa hai khay); món yếu nhất của camera là bộ nguồn 12V (`25/29`).
* `ACT-mini` (`190.373` tham số) và bộ nhớ lỗi chưa vượt bộ lập kế hoạch định sẵn trên 1 mục tiêu cố định (`McNemar p = 1,0`).
* Khi bị quấy giữa chừng (dời vật, đẩy khay, chặn đường), robot hoàn thành **`44/50`** (biết vị trí) và **`42/50`** (camera) — tăng từ `31/50`, còn lại tự dừng an toàn; bản sạch không va chạm mạnh đạt `23/50` và `16/50`.
* Chỉ tay mới đo bằng bàn tay dựng 3D (20 bố cục mới): **`92/120`** trúng (`70/80` món, `22/40` khay), `28` không đọc được tay, **`0`** chọn nhầm.
* Chưa thử trên robot thật, chưa có khóa API VNPT live và chưa thử nghiệm với người dùng thật.

---

## 6. MVP VÒNG 2: TẠO GÓI THIẾT BỊ BẰNG CÁCH NÓI VÀ CHỈ TAY

**Tình huống:** nhân viên chỉ lần lượt 3 món rồi chỉ vào hộp và nói: *"Gói Gia đình gồm cái này, cái này và cái này, bỏ vào đây"*. Robot tô sáng, chờ đồng ý rồi xếp đủ 3 món. Từ lần sau chỉ cần gọi tên gói; nói *"Làm ngược lại"* để trả từng món về chỗ cũ.

| Bước | Cách làm | Trạng thái |
| :--- | :--- | :--- |
| Nhận tay chỉ | Webcam nhìn tấm lót A3 in sẵn; giữ ngón trỏ để chọn | Có trong Studio; chờ thử người thật |
| Khớp lời + cử chỉ | Ghép *"cái này" / "đây"* với điểm chỉ theo thời gian | Có cho 1 món; mở rộng nhiều món |
| Lưu tên gói & xác nhận | Lưu danh sách món, tô sáng hộp, hỏi khi 2 món sát nhau | Cần làm |
| Xếp nhiều món & trả về | Chạy lần lượt kỹ năng từng món | Đã thử CLI riêng (xem dưới) |

**Bản thử trước (25 bố cục mới, chưa nối Studio/lời nói):** xếp hộp 22 × 14 cm đủ 3 món đạt **`24/25`** (cả biết vị trí lẫn camera, CI `80,5–99,3%`); trả đủ 3 món lệch ≤2 cm đạt **`24/24`** (biết vị trí) và **`18/24`** (camera, sửa từ `7/24` sau khi mở rộng vùng nhìn và chờ tay hạ xong).

**Tiêu chí nghiệm thu Vòng 2:** `5` người × `2` gói 3 món; đúng ≥90% lần chỉ; `0` chuyển động trước khi xác nhận; <3 giây từ dứt lời đến màn xác nhận. **Lộ trình 29/12–02/01/2027:** `29/12` cắm khóa VNPT AI + thử webcam người thật; `30/12` nhận nhiều món + đưa gói vào Studio; `31/12` đặt tên, màn xác nhận & thử 5 người; `01/01` sửa lỗi, đo lại, quay video; `02/01` đóng gói nộp sớm. *(Dự phòng: chọn món bằng nút màn hình nếu tay chỉ chưa ổn định.)*

---

## 7. THỊ TRƯỜNG (TAM–SAM–SOM), KINH TẾ VÀ MÔ HÌNH KINH DOANH

### 7.1. Quy mô thị trường (ước tính tham khảo)

| Tầng | Phạm vi | Quy mô ước tính | Nguồn |
| :--- | :--- | :--- | :--- |
| **TAM** *(Toàn cầu, 2026)* | Cobot (**\$2,3–4,0 tỷ**, CAGR 19–23%) · Dữ liệu huấn luyện AI (**\$3,2–3,9 tỷ**, ~22,6%) · Physical AI (**\$6,4 tỷ** phần mềm – **\$42 tỷ** hệ thống, CAGR 27,5–32,8%) | Hàng tỷ USD, tăng trưởng >20%/năm | *Grand View, MarketsandMarkets, Fortune BI, Acumen* |
| **SAM** *(VN & ASEAN)* | Phần mềm dữ liệu, mô phỏng & tự động hóa kho/dịch vụ tinh xảo (riêng robot công nghiệp VN ~**\$112M**, CAGR 12–15%) | **~\$85–120 triệu/năm** | *Ken Research, 6Wresearch* & ước tính ngành |
| **SOM** *(24–36 tháng, VN)* | 20–40 trạm kho gom thiết bị VNPT, kho chia chọn bưu kiện & SI Robotics tiên phong | **Gói thuê bao ~3–15 triệu đ/trạm/tháng** | Giả định chờ pilot Vòng 2 |

[FIGURE:market_and_scale.png|Hình 6. Dẫn chứng thị trường Việt Nam 2025–2026 (trái) và phân tầng TAM – SAM – SOM ước tính tham khảo (phải).]

### 7.2. Công thức hòa vốn trạm mẫu (giả định minh họa)

**Số bộ hòa vốn/ngày = chi phí trạm/tháng ÷ (thời gian tiết kiệm/bộ × chi phí lao động/giờ × ngày làm việc)**

| Giả định minh họa (chưa phải số VNPT) | Giá trị |
| :--- | :--- |
| Phần cứng trạm (cobot nhỏ, camera, PC) | 150 triệu đồng, khấu hao 36 tháng |
| Phí phần mềm & bảo trì | 3 triệu đồng/tháng |
| Thời gian làm tay / tỷ lệ robot gánh | 3 phút/bộ · 70% |
| Chi phí lao động / số ngày công | 60.000 đ/giờ · 26 ngày/tháng |
| **Điểm hòa vốn ước tính** | **~131 bộ/ngày** |

Kết quả chỉ rõ nên bắt đầu tại **kho/trung tâm gom thiết bị cho nhiều quầy**, không phải từng quầy lẻ. **Mô hình doanh thu:** (1) Thuê bao SaaS theo trạm trên VNPT Cloud; (2) Đóng gói On-Premise Docker cho kho/FDI bảo mật; (3) Bán kèm `SmartVoice`, `V Swift`, `V Flash`, `SmartVision` qua kênh VNPT & SI. Thứ tự mở rộng: **Kho thiết bị viễn thông VNPT → Trung tâm bưu kiện/TMĐT (4,2 tỷ bưu gửi) → Trạm đóng gói SME**.

---

## 8. DỮ LIỆU, PHÁP LÝ VÀ QUẢN TRỊ RỦI RO

**Chủ quyền dữ liệu & tuân thủ pháp lý:** thiết kế theo **Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15** và **Nghị định 356/2025/NĐ-CP** (cùng có hiệu lực **01/01/2026**). Video/giọng nói nhân viên xử lý trên **VNPT Cloud** nội địa, không gửi ra máy chủ ngoại; khuôn mặt làm mờ ngay đầu vào, chỉ lưu điểm khớp và quy tắc. Micro trình duyệt hiện chỉ dùng thử nội bộ và sẽ thay bằng `VNPT SmartVoice` khi triển khai.

| Rủi ro | Cơ chế kiểm soát |
| :--- | :--- |
| Khác biệt mô phỏng – thực tế | Giới hạn lực/tốc độ; thử trên cobot nhỏ sau cuộc thi; không suy số mô phỏng thành số thực |
| Nghe/chỉ sai hoặc LLM bịa lệnh | Nhắc lại + chờ xác nhận; `Physics Envelope` chặn ngoài LLM; luôn cho phép gõ chữ |
| API VNPT chậm hoặc gián đoạn | Tự chuyển bộ luật nội bộ và hiện rõ nhãn `FALLBACK` |
| Tay người vào vùng làm việc | Dừng ngay lập tức; `E-Stop` không khóa, độc lập giao diện |
| Bản quyền nguồn mở | Công khai đầy đủ; thay thế thư viện GPL trước khi thương mại hóa |

**Nguồn mở sử dụng:** MuJoCo, MediaPipe, OpenCV, Shadow Hand (Apache 2.0); PyTorch (BSD); FastAPI, Pydantic (MIT); qpsolvers, pynput (LGPLv3); `quadprog` (GPLv2+, cần thay trước khi bán). Mã nền trước cuộc thi tách rõ trong lịch sử Git.

---

## 9. ĐỘI NGŨ

| Vai trò | Thành viên | Phụ trách |
| :--- | :--- | :--- |
| Sản phẩm, trưởng nhóm | [Điền họ tên - MSSV] | Khảo sát, thị trường, mô hình kinh tế, thuyết trình |
| AI ngôn ngữ và VNPT API | [Điền họ tên - MSSV] | SmartVoice, V Swift, V Flash, bộ hỏi lại |
| Robot và mô phỏng | [Điền họ tên - MSSV] | Kỹ năng, phục hồi, an toàn, Parcel Sorting, đo lường |
| Thị giác và giao diện | [Điền họ tên - MSSV] | Tay chỉ, Studio, Showcase, video |

Nguyên mẫu, bộ đo và **`268` bài kiểm thử tự động** (`122` v10.1/v9.0 + `146` Parcel Sorting) nằm trong kho mã của đội. Bảng kết quả mục 5.1 và 5.4 tái lập được bằng một lệnh.

[QR:qr_showcase_bw.png|Quét mã QR mở V-Mimic Showcase Portal: video thuyết minh, số liệu kiểm chứng và mã nguồn.]
