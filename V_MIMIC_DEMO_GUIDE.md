# Hướng dẫn demo Parcel Sorting

Trạm phân loại kiện hàng bằng giọng nói, cánh tay Franka Panda trong mô phỏng MuJoCo. Trang này gồm cách mở, cách chọn bộ não và kịch bản nói 2 phút.

## 1. Mở trạm

Mở PowerShell trong thư mục dự án:

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 8000
```

Mở <http://127.0.0.1:8000/static/parcel.html> bằng Chrome hoặc Edge. Từ Studio cũ, bấm **Parcel Sorting** ở góc trên bên phải. Lần mở đầu mất vài giây để dựng cảnh.

Máy chưa có `.venv`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r src\requirements.txt
```

Muốn gửi link cho người khác xem, chạy `.\start_public_studio.bat` rồi thêm `/static/parcel.html` vào sau link nhận được. Ai có link cũng điều khiển được trạm, nên tắt ngay sau buổi demo.

## 2. Chọn bộ não

Sửa tệp `.env` ở thư mục dự án, rồi khởi động lại server.

| Muốn dùng | Ghi trong `.env` |
| --- | --- |
| Gemini | `PARCEL_LLM_PROVIDER=gemini`, `GEMINI_API_KEY=...`, `GEMINI_MODEL=gemini-3.5-flash-lite` |
| LLM trên máy (Ollama, LM Studio) | `PARCEL_LLM_PROVIDER=local`, `LOCAL_LLM_BASE_URL=http://localhost:11434/v1`, `LOCAL_LLM_MODEL=qwen2.5:7b-instruct` |
| VNPT | `PARCEL_LLM_PROVIDER=vnpt`, các khoá `VNPT_*`, `VNPT_DEMO_MODE=false` |
| Không cần mạng | `PARCEL_LLM_PROVIDER=rule` |

- Khoá Google AI Studio dạng mới (bắt đầu bằng `AQ.`) dùng được bình thường.
- `gemini-2.5-flash` không còn dùng được. Để model đó thì trang sẽ báo lỗi 404 và chạy bằng bộ luật offline.
- LLM trên máy và VNPT mới được kiểm bằng phản hồi giả lập, chưa chạy với máy chủ thật.

Huy hiệu góc phải luôn cho biết ai đang quyết định. Nếu Gemini lỗi, nhật ký ghi "Dùng dự phòng" kèm lý do. Đừng giới thiệu là Gemini khi huy hiệu ghi "Bộ luật offline".

## 3. Trước giờ demo 5 phút

1. Mở trang, xem huy hiệu đúng bộ não bạn muốn.
2. Bấm micro, nói "đưa K5 vào khay B". Trình duyệt hỏi quyền micro thì chọn cho phép.
3. Bấm **E-STOP**, rồi **Gỡ E-Stop**.
4. Bấm **Đặt lại bàn** với lựa chọn "Bàn chuẩn".

Micro của trình duyệt cần mạng: Chrome và Edge gửi tiếng nói lên máy chủ của hãng để chuyển thành chữ. Không có mạng thì gõ lệnh.

## 4. Kịch bản 2 phút

| Lúc | Bạn làm | Bạn nói với khán giả |
| --- | --- | --- |
| 0:00 | Để góc nhìn 3/4 | "Đây là một trạm giao nhận nhỏ. Tôi không lập trình robot. Tôi nói chuyện với nó." |
| 0:12 | Bấm micro, nói: **"Đưa K3 qua khay B trước, rồi chuyển sang khay A"** | "LLM tự chia thành hai chặng. Máy đo chấm xong chặng một, thấy kiện nằm yên trong khay B, rồi nó mới chọn bước kế tiếp." |
| 0:40 | Chỉ vào bảng Physics Gate | "Hai dòng PASS này đo từ vật lý, không phải lời LLM tự khai." |
| 0:50 | Chọn "Thiếu KHAY C", bấm **Đặt lại bàn**, nói: **"Đưa K4 vào khay C"** | "Khay C không có trên bàn. Robot hỏi lại, không tự ý đổi khay." |
| 1:05 | Nói: **"Khay A"** | "Tôi trả lời, nó làm tiếp." |
| 1:12 | Khi robot đang nhấc kiện, nói: **"Dừng khẩn!"** | "Câu này không đi qua LLM. Robot phanh và giữ nguyên kiện." |
| 1:25 | Bấm **Gỡ E-Stop**, chờ một nhịp | "Gỡ khoá rồi nó vẫn đứng yên. Lệnh cũ đã bị hủy, nó chờ người ra lệnh mới." |
| 1:30 | Bấm **Người vào vùng**, ra lệnh **"Đưa K1 vào khay A nhẹ tay"** | "Có người trong vùng thì robot không nhúc nhích." |
| 1:38 | Bấm **Người ra khỏi vùng** | "Người ra, nó chạy tiếp." |
| 1:50 | Chỉ vào Experience Vault | "Chỉ phiên sạch mới được nhớ. Muốn dùng lại phải chạy thử đạt trên sáu bàn khác nhau." |

Lưu ý khi diễn:

- Sau "Dừng khẩn!", robot vẫn kẹp K4. Ra lệnh cho K1 lúc này thì bộ luật offline đặt K4 về bàn trước rồi mới lấy K1, nên đoạn cuối dài hơn vài giây. Muốn gọn thì bấm **Đặt lại bàn** với "Bàn chuẩn" trước mốc 1:30.
- Lúc robot đang chạy, trang chỉ nhận lệnh dừng. Không tiện nói thì gõ "dừng" rồi nhấn Enter.
- Chạy ở tốc độ 1.6 lần thời gian thực. Lệnh hai chặng mất khoảng 12 giây, chưa tính thời gian LLM nghĩ (1 đến 4 giây mỗi lượt trong lần đo thật).

## 5. Câu lệnh khác để thử

- "Phân loại tất cả"
- "Cho ly thủy tinh vào khay loại": nhãn "dễ vỡ" không phải luật, robot vẫn làm theo ý bạn.
- "Đưa K5 đi": thiếu khay, robot hỏi lại.
- Chọn "K5 chồng lên K4" rồi "Đưa K4 vào khay C": robot dời K5 ra trước.
- Bấm **Thêm vật cản** rồi "Đưa K4 vào khay C": robot nâng cao để vượt qua cọc cam.

## 6. Khi có sự cố

| Thấy gì | Làm gì |
| --- | --- |
| "E-Stop đang chốt" | Bấm **Gỡ E-Stop** |
| "Robot đang chạy một câu lệnh khác" | Chờ xong, hoặc bấm **E-STOP** |
| "Trang đang hiển thị cảnh cũ" | Tải lại trang |
| Huy hiệu ghi "Bộ luật offline" | Rê chuột lên huy hiệu để xem lý do, sửa `.env`, khởi động lại server |
| "Bộ não báo xong nhưng vật lý không xác nhận", chữ đỏ | LLM khai sai. Nhìn bảng Physics Gate để biết chặng nào chưa đạt, rồi ra lệnh lại |
| "Hình đang cũ" | Máy đang quá tải hoặc lỗi vẽ hình. Đóng bớt chương trình; nếu vẫn thế thì khởi động lại server |
| Không nói được | Dùng Chrome hoặc Edge, cho phép micro, hoặc gõ lệnh |

Mọi thứ ở đây chạy trong mô phỏng. Đây không phải chứng nhận an toàn cho robot thật.
