# V-MIMIC: DẠY ROBOT MỘT LẦN, ĐỔI VIỆC BẰNG LỜI NÓI
# Hồ sơ ý tưởng Vòng 1, VNPT AI Hackathon 2026

> **Đường đua:** Track 1, The Dreamer | **Đề bài:** 05, Physical AI cho điểm giao dịch, cửa hàng bán lẻ và không gian dịch vụ
> **Đội thi:** [ĐIỀN TÊN ĐỘI] | **Trưởng nhóm:** [Họ tên - SĐT - Email]
> **Trang giới thiệu và video:** [ĐIỀN LINK GITHUB PAGES / NETLIFY]
> English version: see the second half of this document.

---

## 1. TÓM TẮT

Nhân viên điểm giao dịch phải gom modem, nguồn 12V, hộp cáp và bộ SIM thành từng bộ cho khách. Cách chia khay lại đổi theo gói cước, khuyến mãi và cách bố trí quầy. Robot lập trình sẵn không theo kịp những thay đổi nhỏ này, vì mỗi lần đổi đều phải gọi kỹ sư.

**V-Mimic để nhân viên dạy robot một lần, rồi đổi việc bằng tiếng Việt, không viết code.** Khi câu nói mơ hồ hoặc trái với thao tác đã dạy, robot dừng và hỏi lại chứ không đoán.

Nguyên mẫu Vòng 1 chạy hoàn toàn trong mô phỏng vật lý MuJoCo:

* Mỗi món đồ chỉ được dạy một lần, từ bàn vào khay đỏ. Robot sau đó tự chuyển món đồ từ khay đỏ sang khay xanh rồi ngược lại, ở các vị trí chưa từng gặp: **112/115 lượt đặt đúng khay** với cánh tay 7 bậc tự do và **109/113 lượt** với cánh tay 6 bậc. Khi phải tự nhìn bằng camera mô phỏng, kết quả là **108/114 lượt**.
* Cả **24/24** tình huống mâu thuẫn, mơ hồ hoặc thiếu khay đều khiến robot dừng trước khi chuyển động.
* **400/400** lần dừng khẩn cấp ngẫu nhiên không để lọt lệnh chuyển động nào sau khi dừng.

**Vòng 2** bổ sung cách ra lệnh tự nhiên nhất: vừa nói vừa chỉ tay, ví dụ "lấy từ đây chuyển sang đây" hoặc "làm ngược lại". Phần này chưa được xây dựng và được mô tả ở mục 6.

---

## 2. BÀI TOÁN VÀ NGƯỜI DÙNG

### 2.1. Vấn đề

Chuẩn bị bộ thiết bị là việc lặp lại nhưng không cố định. Món đồ giữ nguyên, còn quy tắc thì đổi: hôm nay khay đỏ dành cho gói gia đình, tuần sau đổi hai khay, tháng sau thêm một loại SIM. Ba cách làm hiện nay đều vướng ở điểm này.

| Cách làm | Khi quy tắc thay đổi |
| :--- | :--- |
| Làm tay | Phải nhắc lại cho từng ca; dễ nhầm món khi đông khách. |
| Robot lập trình cứng | Cần kỹ sư sửa chương trình và kiểm tra lại. |
| Phát lại thao tác đã ghi | Hỏng khi món đồ lệch chỗ. Trong mô phỏng của đội, cách này chỉ đúng 3/40 lượt (7,5%). |

### 2.2. Người dùng

| Đối tượng | Việc cần làm | V-Mimic giúp gì |
| :--- | :--- | :--- |
| Nhân viên quầy, nhân viên kho | Đổi cách chia bộ thiết bị ngay trong ca | Nói tiếng Việt; robot nhắc lại quy tắc và chờ xác nhận |
| Quản lý điểm giao dịch | Biết robot đã làm gì, vì sao dừng | Nhật ký từng lượt: quy tắc, kết quả, lý do dừng |
| Kỹ thuật viên VNPT hoặc đơn vị tích hợp | Triển khai cùng kỹ năng ở nhiều điểm | Kho kỹ năng đã kiểm định; bản bị sửa hoặc chưa đạt không chạy được |

### 2.3. Điều chưa biết

Đội chưa phỏng vấn nhân viên VNPT. Tần suất đổi quy tắc, thời gian chuẩn bị một bộ và tỷ lệ nhầm vẫn là giả định. Bộ câu hỏi khảo sát đã soạn xong và là việc đầu tiên khi làm cùng mentor ở Vòng 2.

---

## 3. GIẢI PHÁP VÀ ĐIỂM MỚI

### 3.1. Nhân viên dùng như thế nào

1. **Dạy một lần.** Robot học thao tác theo vật thể, tức là vị trí tay kẹp so với món đồ và khay, không ghi nhớ tọa độ cố định.
2. **Nói quy tắc.** Ví dụ: "Từ nay modem luôn đặt vào khay xanh" hoặc "Lấy từ khay đỏ bỏ sang khay xanh".
3. **Xác nhận.** Robot nhắc lại điều đã hiểu. Nếu câu nói trái với thao tác đã dạy, robot hỏi chọn cách nào.
4. **Robot làm và tự kiểm tra.** Trượt thì gắp lại; không chắc thì dừng và báo lý do.

### 3.2. So với các hướng đã có

Dạy robot bằng thao tác mẫu và ra lệnh bằng ngôn ngữ đều đã được nghiên cứu. Kết hợp lời nói với tay chỉ cũng đã có, ví dụ GIRAF (CoRL 2023). Đội không nhận mình là người đầu tiên. Điểm khác nằm ở cách ghép lại cho quầy dịch vụ Việt Nam:

| Tiêu chí | Lập trình cứng | Điều khiển từ xa để thu dữ liệu | Mô hình ngôn ngữ ra lệnh trực tiếp | V-Mimic |
| :--- | :--- | :--- | :--- | :--- |
| Đổi việc không cần kỹ sư | Không | Phải thu mẫu mới | Có | Có |
| Nhớ quy tắc cho các lần sau | Có, trong code | Không | Tùy hệ thống | Có, kèm phiên bản |
| Hỏi lại khi mâu thuẫn | Không | Không | Không đảm bảo | Có, bắt buộc |
| Mô hình ngôn ngữ chạm vào động cơ | Không | Không | Có thể | Không |

**Ý chính: mô hình ngôn ngữ chỉ được đề xuất quy tắc.** Kỹ năng đã kiểm định và cổng an toàn mới quyết định robot có chuyển động hay không.

[FIGURE:station_strip.png|Hình 1. Ảnh chụp từ mô phỏng. Robot chỉ được dạy bước đặt vào khay đỏ; bước chuyển sang khay xanh không cần dạy lại.]

---

## 4. PHƯƠNG PHÁP AI

[FIGURE:station_architecture.png|Hình 2. Luồng xử lý từ lời nói đến chuyển động. Mọi lệnh đều đi qua cùng một cổng an toàn.]

| Khối | Cách làm | Trạng thái |
| :--- | :--- | :--- |
| Nghe tiếng Việt | VNPT SmartVoice chuyển giọng nói thành chữ | Đã viết kết nối, thử với máy chủ giả lập; chưa chạy bằng khóa API thật. Ở trạm hiện gõ câu lệnh tiếng Việt |
| Hiểu quy tắc | VNPT LLM trong danh mục BTC trả về JSON theo khuôn cố định; có bộ luật tiếng Việt dự phòng khi mất mạng | Bộ luật dự phòng đang chạy; VNPT LLM chưa chạy thật |
| Bảo vệ hình ảnh | VNPT SmartVision hoặc bộ làm mờ khuôn mặt nội bộ | Bộ nội bộ đang chạy; SmartVision chưa chạy thật |
| Nhìn | Tách vật và khay từ ảnh màu kèm độ sâu, đổi ra tọa độ mét | Chạy trên camera mô phỏng, sai số trung bình 1,42 mm |
| Học thao tác | Kỹ năng theo vật thể, tính lại đường đi theo vị trí mới | Đang chạy, là đường chính |
| Mạng học bắt chước | ACT-mini, 190.373 tham số, huấn luyện trên CPU | Đang chạy; chưa cho thấy tốt hơn đường chính |
| Hỏi lại | Giữ nhiều giả thuyết về quy tắc và hỏi khi chưa đủ căn cứ | Đang chạy |
| Phục hồi | Cây hành vi: gắp lại, tìm lại vật, tránh vật cản, dừng | Đang chạy |

Mỗi phản hồi đều ghi rõ do VNPT API thật, bộ dự phòng hay máy chủ giả lập tạo ra, nên người dùng và giám khảo luôn biết kết quả đến từ đâu.

Các thao tác mẫu ở trạm hiện do chương trình tạo ra trong mô phỏng. Studio cũng có phần quay tay người qua webcam để điều khiển bàn tay robot 5 ngón, nhưng phần này chưa nối vào trạm.

---

## 5. KẾT QUẢ ĐO

### 5.1. Dạy một chiều, chạy cả hai chiều

Mỗi món đồ được dạy một lần ở một bố cục cố định, rồi chạy bàn → đỏ → xanh → đỏ ở 10 bố cục ngẫu nhiên chưa gặp. Lượt sau chỉ chạy khi lượt trước thành công, nên tổng số lượt nhỏ hơn 120. Một bộ chấm điểm độc lập xác nhận món đồ đã rời tay kẹp và nằm yên đúng khay. Va chạm mạnh là khi lực tức thời vượt 38 N.

[FIGURE:two_way_results.png|Hình 3. Tỷ lệ đặt đúng khay theo từng chiều, gộp 4 món đồ.]

| Cấu hình | Đặt đúng khay | Khoảng tin cậy 95% | Đặt đúng và không có va chạm mạnh |
| :--- | :--- | :--- | :--- |
| Tay 7 bậc, biết trước vị trí | 112/115 | 92,6–99,1% | 89/115 |
| Tay 6 bậc, biết trước vị trí | 109/113 | 91,3–98,6% | 82/113 |
| Tay 7 bậc, nhìn bằng camera mô phỏng | 108/114 | 89,0–97,6% | 85/114 |

### 5.2. Lỗi đội đã tìm ra và sửa

Các bài đo trước đó chỉ chạy một chiều nên đã bỏ sót ba lỗi. Đội tìm ra chúng khi thử chiều ngược lại:

* **Đánh rơi đồ:** chỉ 4/10 lượt chuyển modem từ khay đỏ sang khay xanh thành công, vì robot mang đồ quá nhanh trên quãng đường dài. Sau khi giới hạn tốc độ mang ở 0,35 m/s, đội đo lại được 11/11 lượt.
* **Tay robot che camera:** ở lượt thứ hai, cánh tay còn đứng trên khay nên camera nhìn sai vị trí món đồ khoảng 1 cm. Giờ robot dời tay ra khỏi khung hình trước khi nhìn.
* **Nhìn sai góc xoay của hộp cáp:** hộp gần vuông nên cách tính cũ lệch trung bình 26°. Cách tính mới lệch 0,2°.

Trước khi sửa hai lỗi camera, cấu hình camera chỉ đạt 68/82 lượt. Con số trong bảng được đo lại trên các bố cục mới, không dùng để tìm lỗi.

### 5.3. An toàn và hiểu quy tắc

* Dừng khẩn cấp: 400/400 lần thử, không có lệnh nào lọt sau khi dừng.
* 40/40 bố cục rõ ràng cho ra đúng khay đích; 24/24 tình huống khó đều dừng để hỏi.
* Bảy tính chất an toàn của bộ điều khiển được kiểm tra trên toàn bộ 325 trạng thái của mô hình. Đây không phải chứng nhận an toàn cho robot thật.

### 5.4. Kết quả chưa đạt

* Vẫn còn va chạm mạnh, nhiều nhất khi gắp từ mặt bàn: 22/40 lượt của tay 7 bậc, so với 4/75 lượt khi chuyển giữa hai khay.
* Khi dùng camera, bộ nguồn 12V là món yếu nhất: 24/28 lượt.
* ACT-mini và bộ nhớ lỗi chưa tạo khác biệt đo được so với cách không dùng chúng.
* Khi bị quấy rối giữa chừng (dời vật, đẩy khay, chặn đường), robot hoàn thành 62% số lượt; phần còn lại chủ yếu là dừng an toàn. Số này đo trước khi sửa tốc độ.
* Chưa thử trên robot thật, chưa có camera thật ở trạm và chưa có người dùng thật.

---

## 6. MVP VÒNG 2: VỪA NÓI VỪA CHỈ TAY

**Tình huống.** Robot đã được dạy chuyển đồ từ hộp A sang hộp B. Cuối ngày, nhân viên cần chuyển ngược lại. Họ chỉ vào hộp B rồi hộp A và nói: "Lấy từ đây chuyển sang đây", hoặc nói ngắn gọn: "Làm ngược lại".

| Bước | Cách làm | Có sẵn hay cần làm |
| :--- | :--- | :--- |
| Nhận tay chỉ | 21 điểm trên bàn tay từ webcam, kéo dài hướng ngón trỏ tới mặt bàn | Có nhận bàn tay; cần làm phần hiệu chỉnh và giao điểm |
| Khớp lời với cử chỉ | Ghép "đây", "kia" với điểm chỉ theo thời gian nói | Cần làm |
| Chọn đích | Tính độ tin cho từng khay; hai khay gần nhau thì hỏi lại | Mở rộng bộ hỏi lại đang có |
| Xác nhận | Tô sáng nguồn và đích trên màn hình, chờ đồng ý | Cần làm |
| Thực hiện | Dùng lại kỹ năng đã dạy với đích mới | Đã chạy, xem mục 5.1 |

**Tiêu chí hoàn thành:** 5 người, mỗi người 10 lệnh; đúng cả nguồn và đích ít nhất 90% số lệnh; không lần nào robot chuyển động sai hướng mà chưa được xác nhận; từ lúc nói xong đến lúc hiện xác nhận dưới 3 giây.

**Kế hoạch 29/12 đến 02/01/2027**

| Ngày | Việc |
| :--- | :--- |
| 29/12 | Nối VNPT SmartVoice và VNPT LLM bằng khóa BTC; hiệu chỉnh webcam với mặt bàn |
| 30/12 | Nhận tay chỉ, ghép với lời nói, thêm lệnh "làm ngược lại" |
| 31/12 | Màn hình xác nhận; thử với 5 người và ghi số liệu |
| 01/01 | Sửa lỗi, đo lại, quay video |
| 02/01 | Đóng gói và nộp |

Nếu tay chỉ chưa đủ chính xác, bản nộp vẫn dùng được bằng lời nói và nút chọn khay trên màn hình.

---

## 7. GIÁ TRỊ KINH TẾ VÀ MÔ HÌNH KINH DOANH

Đội không có số liệu nội bộ của VNPT nên chỉ đưa công thức và một ví dụ để kiểm chứng.

**Số bộ hòa vốn mỗi ngày = chi phí trạm mỗi tháng / (thời gian tiết kiệm mỗi bộ × chi phí lao động mỗi giờ × số ngày làm việc)**

| Giả định minh họa | Giá trị |
| :--- | :--- |
| Trạm gồm tay robot nhỏ, camera, máy tính | 150 triệu đồng, khấu hao 36 tháng |
| Phí phần mềm và bảo trì | 3 triệu đồng/tháng |
| Thời gian làm tay một bộ | 3 phút, robot đảm nhận 70% |
| Chi phí lao động | 60.000 đồng/giờ, 26 ngày/tháng |
| **Kết quả** | **Hòa vốn ở khoảng 131 bộ/ngày** |

Ví dụ này cho thấy nơi nên bắt đầu là **kho hoặc trung tâm gom bộ thiết bị cho nhiều quầy**, không phải từng quầy nhỏ. Vòng thử nghiệm sẽ thay giả định bằng số đo thật.

**Mô hình kinh doanh.** Thu phí thuê bao theo trạm, gồm phần mềm, kho kỹ năng và cập nhật. VNPT có thể bán kèm SmartVoice, LLM và hạ tầng đám mây; đơn vị tích hợp lo phần cứng. Thứ tự mở rộng: kho thiết bị viễn thông, sau đó cửa hàng bán lẻ, rồi các trạm đóng gói nhỏ trong sản xuất.

---

## 8. DỮ LIỆU, PHÁP LÝ VÀ RỦI RO

**Dữ liệu cá nhân.** Hệ thống được thiết kế theo Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 và Nghị định 356/2025/NĐ-CP. Khuôn mặt được làm mờ ngay khi nhận ảnh, chỉ giữ điểm khớp tay và quy tắc, giọng nói gốc không cần lưu. Trước khi thử tại điểm giao dịch cần có đồng ý của nhân viên và đánh giá tác động. Hồ sơ này không dùng hình ảnh khách hàng.

| Rủi ro | Cách xử lý |
| :--- | :--- |
| Mô phỏng khác thực tế | Thử trên tay robot nhỏ sau cuộc thi; giữ giới hạn lực và tốc độ; không suy số mô phỏng ra số thực tế |
| Nhận sai lời nói hoặc tay chỉ | Bắt buộc xác nhận khi độ tin thấp; luôn có nút chọn trên màn hình |
| API VNPT chậm hoặc lỗi | Chuyển sang bộ luật nội bộ và hiện rõ trạng thái dự phòng |
| Tay người vào vùng làm việc | Dừng ngay; dừng khẩn cấp không phụ thuộc phần mềm giao diện |
| Giấy phép phần mềm | Công khai danh sách dưới đây; thay thư viện GPL trước khi bán |

**Nguồn mở đã dùng.** MuJoCo, MediaPipe, OpenCV và mô hình bàn tay Shadow Hand (Apache 2.0); PyTorch (BSD); FastAPI và Pydantic (MIT); qpsolvers và pynput (LGPLv3); quadprog (GPLv2 trở lên). Phần mã nền có trước cuộc thi được tách riêng trong lịch sử Git.

---

## 9. ĐỘI NGŨ

| Vai trò | Thành viên | Phụ trách |
| :--- | :--- | :--- |
| Sản phẩm, trưởng nhóm | [Điền họ tên - MSSV] | Khảo sát, mô hình kinh tế, thuyết trình |
| AI ngôn ngữ và VNPT API | [Điền họ tên - MSSV] | SmartVoice, LLM, bộ hỏi lại |
| Robot và mô phỏng | [Điền họ tên - MSSV] | Kỹ năng, phục hồi, an toàn, đo lường |
| Thị giác và giao diện | [Điền họ tên - MSSV] | Tay chỉ, Studio, video |

Nguyên mẫu, bộ đo và 74 bài kiểm thử tự động nằm trong kho mã của đội. Bảng kết quả ở mục 5.1 chạy lại được bằng một lệnh.
