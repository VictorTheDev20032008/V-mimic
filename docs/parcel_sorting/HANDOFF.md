# Bàn giao Parcel Sorting

> [!NOTE]
> **Cập nhật đồng bộ 25/12/2026:** Tài liệu bên dưới là snapshot viết lúc `03:55` trên nhánh riêng trước khi hợp nhất vào `V-mimic-main`. Ở trạng thái hợp nhất hiện tại: (1) `tests/test_v10*.py` đã tăng từ `27` lên **`101` bài** (tổng `122` bài `v10.1/v9.0` + `145` bài `Parcel Sorting` = **`267` bài**); (2) `proposal_round1/` **không còn đóng băng ở v9.0** mà đã viết lại theo câu chuyện 3 lớp (`v10.1` + `Parcel Sorting` + Kho Tọa độ Vàng); (3) **`VNPTBrain` chưa có mock test riêng** trong `test_parcel_pipeline.py` (chỉ SmartVoice `/transcribe` được mock). Xem [team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md](../../team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md).

Viết lúc 03:55 ngày 25/12/2026, nhánh `feat/parcel-sorting-pipeline`, tách từ `main` tại `621e090`. Mọi điều dưới đây đúng ở thời điểm đó. Hãy kiểm lại trạng thái trước khi làm tiếp.

**Trạm chạy được từ giọng nói tới Vault.** Mã nằm trên nhánh `feat/parcel-sorting-pipeline` ở GitHub, chưa merge vào `main`.

## Kiểm tra buổi sáng, 3 phút

1. Mở `.env`, đổi `GEMINI_MODEL` thành `gemini-3.5-flash-lite`. Giá trị hiện tại trả lỗi 404, trạm sẽ chạy bằng bộ luật offline thay cho Gemini.
2. Mở trạm:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 8000
   ```

   Vào <http://127.0.0.1:8000/static/parcel.html>. Sau câu lệnh đầu tiên, huy hiệu góc phải phải ghi Gemini.
3. Bấm micro, nói "đưa K3 qua khay B trước, rồi chuyển sang khay A". Chờ hai dòng PASS ở bảng Physics Gate.
4. Ra lệnh "đưa K4 vào khay C", bấm **E-STOP** khi tay đang nhấc, rồi **Gỡ E-Stop**. Robot phải đứng yên và vẫn giữ kiện.
5. Mở <http://127.0.0.1:8000>, bấm qua bốn tab cũ.

Kịch bản thuyết trình đầy đủ: [V_MIMIC_DEMO_GUIDE.md](../../V_MIMIC_DEMO_GUIDE.md).

## Bạn sửa được gì

Bộ não trong `.env`. Kiện, khay, camera, ánh sáng, giới hạn trong `src/parcel_sorting/config.py`. Xem [EDITABLE_CONFIG_GUIDE.md](EDITABLE_CONFIG_GUIDE.md).

## Kết quả theo tầng

| Tầng | Đã làm | Mức kiểm chứng |
| --- | --- | --- |
| 1. Giọng nói | Web Speech `vi-VN`, VNPT SmartVoice, gõ chữ | Sự kiện giọng nói giả lập trong Edge. Chưa thử người nói thật |
| 2. Chữ | Câu dừng khẩn đi thẳng tới E-Stop | Test, và thử trên trang thật |
| 3. Bộ não | Gemini, LLM cục bộ, VNPT, luật offline, phát lại từ Vault | Gemini gọi thật. LLM cục bộ và VNPT chỉ giả lập |
| 4. Physics Envelope | Từ chối hoặc siết lệnh trước khi robot cử động | Test, benchmark |
| 5. Panda, E-Stop | Panda từ robosuite, kẹp bằng ma sát | Test, benchmark |
| 6. Physics Gate | Chấm từng chặng từ trạng thái vật lý | Test, benchmark |
| 7. Experience Vault | Chỉ nhớ phiên sạch, chỉ gọi lại mục đã kiểm chứng | Test |

Ảnh cảnh: [toàn cảnh](previews/three_quarter.png), [từ trên](previews/overhead.png), [ngang bàn](previews/side_check.png).

## Số đo

| Kiểm tra | Kết quả |
| --- | --- |
| `tests/test_parcel_pipeline.py` | 145/145 đạt |
| `tests/test_v10*.py` | 27/27 đạt |
| `tests/test_pipeline.py` (v9.0) | 20/21 đạt. Test còn lại trượt cả trên `main` nguyên bản, xem [BLOCKERS.md](BLOCKERS.md) |
| Benchmark, seed held-out | 420/420 lượt đúng kỳ vọng, 0 nguy hiểm (seed 9101–9130, 14 kịch bản). Vòng đầu trên dải cũ: 389/390 |
| Benchmark, seed validation | 112/112 (seed 2001–2008) |
| Gemini thật | 8 request trong 4 lần thử. Lần cuối, `gemini-3.5-flash-lite`: 5/5 HTTP 200, 1,1–3,9 giây mỗi lượt, cả hai câu lệnh hoàn thành sạch |

Bảng từng kịch bản, khoảng tin cậy và kết quả âm: [V_MIMIC_PARCEL_BENCHMARK.md](../../V_MIMIC_PARCEL_BENCHMARK.md).

Gemini được đo trước khi sửa các lỗi ở mục dưới. Ngân sách 8 request đã hết nên tôi không đo lại.

## Code review

Hai agent đọc độc lập toàn bộ thay đổi so với `main`. Mọi phát hiện hợp lệ đã sửa, mỗi lỗi có một test trượt trước khi sửa.

**Standards.** Kho không có tài liệu quy ước mã, nên không có vi phạm cứng. Có 8 điểm có thể gây lỗi. Nặng nhất: bấm rồi gỡ E-Stop trong lúc LLM đang nghĩ thì robot chạy tiếp. Giữ nguyên hai điểm vì đề bài yêu cầu: `/command` có cả `dry_run` lẫn `execute`, và hàm xuất LeRobot nằm trong `parcel_vault.py`.

**Spec.** 15 phát hiện, 4 nghiêm trọng:

- Gỡ E-Stop xong robot tự chạy tiếp lệnh cũ.
- Lệnh đầu tiên sau E-Stop làm rơi kiện đang giữ.
- `move_eef` được phép đâm vào kiện, thành khay hoặc vật cản.
- Câu lệnh mới làm được một nửa vẫn được tính là sạch.

Cách xử lý từng lỗi nằm ở D12–D18 trong [DECISIONS.md](DECISIONS.md).

**Sau review.** Benchmark held-out lần đầu trượt 1/390 lượt, và phép thử ngẫu nhiên của tôi tìm thêm ba lỗi: tay kẹt giữa đường, cổ tay hết hành trình, kiện quệt thành khay khi hạ. Đã sửa (D19–D22), rồi đổi sang dải seed chưa từng dùng và chạy lại từ đầu. Phần sửa này chưa có người hay agent khác đọc lại.

## Tệp đã đổi

- **Mới:** `src/parcel_sorting/`, `src/studio_ui/parcel.html`, `src/studio_ui/parcel.js`, `tests/test_parcel_pipeline.py`, `docs/parcel_sorting/`, `outputs/parcel_benchmarks/`, ba tệp `V_MIMIC_*.md`.
- **Mã cũ, thêm vào chứ không sửa dòng nào:** `src/studio_server.py` 10 dòng để gắn API, `src/studio_ui/index.html` một link.
- **Tài liệu và cấu hình, chỉ phần Parcel Sorting:** `README.md`, `CHANGELOG.md`, `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md`, `DEPLOY_FREE_CLOUD.md`, `web_showcase/DEPLOY_GUIDE.md`, `team_docs/`, `src/export_team_and_advisor_docs.py`, `.env.example`, `.gitignore`.
- **Giữ nguyên `proposal_round1/`:** đó là hồ sơ nộp vòng 1, đang đóng băng ở v9.0, và việc có đồng bộ hay không là quyết định của đội. Hạn nộp là 26/12/2026.
- **Không đổi `src/requirements.txt`:** đã đủ gói.

## Cần biết trước khi dùng

- **Vault cũ có đồ của test.** Test v10 và v9.0 ghi vào `outputs/v10_vault/` và `outputs/experience_vault/`. Hai thư mục này chưa tồn tại trước phiên làm việc, nên không có dữ liệu nào của bạn bị đè. Tôi không xoá vì đề bài cấm xoá ở đó. Mục "Pytest Ball Sort Bimanual" sẽ hiện trong kho của Studio cũ, kèm độ lệch webcam học từ test. Muốn sạch thì xoá cả hai thư mục; git bỏ qua chúng.
- **`.venv`** do tôi tạo trong dự án, dùng chung gói với Python 3.12 của máy. Không cài gì vào Python toàn cục.
- **pytest cần `--basetemp`.** Thư mục tạm mặc định báo lỗi quyền truy cập trên máy này.
- Bấm Ctrl+C mà server chưa tắt vì trang còn mở thì bấm lần nữa.

Các giới hạn của hệ thống: [V_MIMIC_STUDIO_REPORT.md](../../V_MIMIC_STUDIO_REPORT.md#giới-hạn). Việc đang bị chặn: [BLOCKERS.md](BLOCKERS.md). An toàn ở đây là an toàn phần mềm trong MuJoCo, không phải chứng nhận phần cứng.

## Lệnh

```powershell
# Kiểm thử Parcel Sorting, khoảng 8 phút. Vài dòng "WARNING" của MuJoCo là do một test cố ý làm hỏng vật lý
.\.venv\Scripts\python.exe -m pytest tests\test_parcel_pipeline.py -q --basetemp=.venv\pytest-tmp

# Benchmark đầy đủ, ghi đè outputs\parcel_benchmarks\
.\.venv\Scripts\python.exe -m src.parcel_sorting.benchmark --workers 4

# Chỉ đối chiếu kết quả đã ghi
.\.venv\Scripts\python.exe -m src.parcel_sorting.benchmark --check
```

Lấy mã về máy khác:

```powershell
git fetch origin
git checkout feat/parcel-sorting-pipeline
```

`.env` không nằm trong kho. Mỗi máy tự tạo từ `.env.example`.

Merge vào `main` là quyết định của đội. Vercel tự đăng lại trang showcase sau mỗi lần `main` đổi.

## Skill gợi ý cho phiên sau

- `diagnosing-bugs`: khi thử micro thật hoặc Gemini thật mà gặp lỗi.
- `code-review`: trước khi merge, nếu có sửa thêm.
- `handoff`: khi bàn giao tiếp.
