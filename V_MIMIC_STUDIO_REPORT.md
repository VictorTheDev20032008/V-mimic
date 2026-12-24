# V-Mimic Studio: báo cáo kỹ thuật Parcel Sorting

Dành cho kỹ sư và giám khảo muốn biết chế độ này được xây thế nào và vì sao tin được. Số đo nằm ở [V_MIMIC_PARCEL_BENCHMARK.md](V_MIMIC_PARCEL_BENCHMARK.md), cách chạy ở [V_MIMIC_DEMO_GUIDE.md](V_MIMIC_DEMO_GUIDE.md).

## Ba lớp kết quả trong kho này

Kho có ba hệ thống khác nhau. Số liệu của chúng không so sánh trực tiếp với nhau được.

| Lớp | Robot | Bộ não | Số liệu ở |
| --- | --- | --- | --- |
| **Parcel Sorting** (tài liệu này) | Franka Panda | LLM gọi công cụ từng bước | `outputs/parcel_benchmarks/` |
| Trạm thiết bị VNPT v10/v10.1 | Tay 6 và 7 bậc tự do | Quy tắc học từ mẫu, không có LLM trong vòng điều khiển | [docs/v10.1_upgrade/FINAL_REPORT.md](docs/v10.1_upgrade/FINAL_REPORT.md) |
| Hand Mimic (v9.0 trở về trước) | Shadow Hand, DexArm | Bắt chước chuyển động tay người | [CHANGELOG.md](CHANGELOG.md) |

## Ý chính

LLM được toàn quyền chọn làm gì, với kiện nào, theo thứ tự nào. Nó không được quyết định điều gì là an toàn, và không được tự nhận là đã xong.

```mermaid
flowchart LR
  V["1 Giọng nói"] --> T["2 Chữ"]
  T -->|"dừng khẩn"| S(("E-Stop"))
  T --> L["3 Bộ não"]
  L -->|"gọi công cụ"| E["4 Physics Envelope"]
  E -->|"từ chối, kèm lý do"| L
  E -->|"lệnh đã chứng nhận"| P["5 Panda + SafeExecutionBoundary"]
  S --> P
  P --> G["6 Physics Gate"]
  G -->|"kết quả đo thật"| L
  G -->|"phiên sạch"| M["7 Experience Vault"]
```

## Bảy tầng

### 1–2. Giọng nói và chữ

Trình duyệt nghe tiếng Việt bằng Web Speech `vi-VN`, có kết quả tạm. Khi trình duyệt không hỗ trợ và VNPT ở chế độ live, trang ghi âm rồi gửi sang VNPT SmartVoice. Nếu SmartVoice không thật sự nghe được, API trả lỗi. Nó không bao giờ bịa ra một câu.

Câu dừng khẩn được nhận bằng luật ngay ở kết quả tạm, cả ở trình duyệt lẫn máy chủ. Câu bắt đầu bằng "dừng", "ngừng", "stop", hoặc chứa "dừng khẩn", "dừng ngay", "e-stop" sẽ chốt E-Stop mà không hỏi LLM.

### 3. Bộ não

Mỗi lượt, bộ não nhận trạng thái cảnh cùng kết quả đo của các bước trước, rồi gọi đúng một công cụ: `pick_and_place`, `move_eef`, `ask_user`, `done` hoặc `abort`. Tối đa 12 lượt.

- **Gemini** qua REST gốc `generateContent`, function calling, khoá trong header `x-goog-api-key`.
- **LLM cục bộ** qua `/chat/completions` (Ollama, LM Studio, vLLM), một object JSON mỗi lượt.
- **VNPT V Swift** qua adapter có sẵn, chỉ khi adapter ở chế độ live.
- **Bộ luật offline** đọc câu tiếng Việt, tất định, dùng khi không có LLM nào.
- **Phát lại từ Vault** khi câu lệnh trùng một mục đã kiểm chứng.

Lời gọi sai định dạng, có NaN hoặc trường lạ bị trả lại cho LLM kèm lỗi. Hai lần liên tiếp thì chuyển bộ não kế tiếp. Mỗi quyết định có một `ProviderAudit`: ai trả lời, mã HTTP, độ trễ, có phải dự phòng không và vì sao.

### 4. Physics Envelope

Kiểm tra trước khi robot nhúc nhích. Từ chối kèm lý do khi:

- kiện hoặc khay không tồn tại, khay đã bị cất đi;
- có kiện khác đè lên, kiện bị lật, vật bên cạnh che chỗ kẹp;
- khay hết chỗ, đường bay bị chắn, hoặc tay không đi hết được đường bay (giải IK dọc cả đường, không chỉ tại đích);
- cẳng tay sẽ tới gần vật cản hơn 20 mm;
- `move_eef` sẽ làm bàn kẹp, ngón hoặc kiện đang giữ chạm vào thứ khác, hoặc nhả kiện lên thứ không phải mặt bàn hay đáy khay.

Siết giá trị và báo lại cho LLM khi yêu cầu quá mức:

| Giới hạn | Giá trị |
| --- | --- |
| Vùng làm việc | x 0.24–0.66 m, y ±0.50 m, z 0.01–0.52 m, bán kính 0.72 m từ đế |
| Tốc độ, gia tốc đầu kẹp | 0.65 m/s, 3.5 m/s² |
| Lực kẹp | thấp nhất trong 20 N và 75% sức chịu của kiện |
| Độ cao thả | theo từng kiện: K4 3.5 mm, K1 7 mm, K3 12 mm, K6 21 mm, K2 và K5 60 mm |

Không có luật nghiệp vụ nào ở đây. Đưa ly thủy tinh vào khay loại là hợp lệ.

### 5. Panda và E-Stop

Model Panda lấy từ robosuite, điều khiển mô-men ở nhịp 10 ms, mỗi nhịp 5 bước vật lý 2 ms. Kiện là vật tự do, kẹp bằng ma sát, mô hình không có liên kết ảo nào.

Mọi lệnh chuyển động đi qua `SafeExecutionBoundary.command`. Nó kiểm tra E-Stop và người trong vùng trước mỗi nhịp, rồi kiểm tra E-Stop lần nữa ngay trước khi phát lệnh. Hai cờ này là `threading.Event`, không chờ khoá nào, nên có hiệu lực cả khi LLM đang nghĩ.

E-Stop hủy hẳn câu lệnh đang chạy. Gỡ E-Stop xong robot vẫn đứng yên và giữ nguyên lực kẹp, chờ người ra lệnh mới.

Lúc tay hạ xuống kẹp, kiện lệch quá 4 mm hoặc có va chạm là tay rút lên và ngắm lại. Đang mang kiện mà khay hoặc vật cản đổi chỗ, robot hãm lại, chứng nhận lại đường bay và chỗ đặt rồi mới đi tiếp. Ngay trước khi hạ, robot đo lại kiện nằm lệch bao nhiêu trong tay và chỉnh để tâm kiện rơi đúng chỗ.

### 6. Physics Gate

Chấm sau mỗi chặng, chỉ từ trạng thái MuJoCo: đã nhả chưa, có nằm trong đích không, đã yên chưa, có nghiêng không, lực đỉnh lên từng kiện, lực robot va vật khác, có kiện nào rơi hay bị xô không, MuJoCo có cảnh báo không.

Sáu chỉ số của một phiên được giữ riêng: hoàn thành thường, hoàn thành sạch, nguy hiểm, sai đích, không làm và nói rõ, vật lý không hợp lệ.

Kiện tuột tay thì Gate chờ nó nằm yên (tối đa 1 giây mô phỏng) rồi mới chấm.

LLM nói "xong" mà vật lý không khớp thì lời khai bị trả lại một lần kèm lý do. Khai sai lần nữa thì phiên kết thúc ở trạng thái `claim_rejected`.

### 7. Experience Vault

Phiên sạch vào kho ở trạng thái `EXPERIMENTAL`. Bấm **Kiểm chứng** thì chuỗi hành động được phát lại trên 6 bàn xáo trộn. Đạt từ 80% và không có vi phạm an toàn nào thì thành `VERIFIED`. Một vi phạm an toàn là `REJECTED`. Phiên trượt vào quarantine và không bao giờ được gọi lại.

`bundle_digest` (SHA-256) bao câu lệnh, chuỗi hành động và cấu hình vật lý. Sửa tay một mục thì API trả 409. Đổi cấu hình vật lý thì lần khởi động sau, kinh nghiệm cũ chuyển sang `DEPRECATED`.

Các phiên sạch xuất được thành dữ liệu huấn luyện LeRobotDataset v2.1:

```powershell
.\.venv\Scripts\python.exe -m src.parcel_sorting.parcel_vault outputs\parcel_vault\lerobot
```

## Bản đồ trạm

| | |
| --- | --- |
| Giữa bàn | Vùng gắp 35 × 44 cm, sáu kiện xếp hai hàng |
| Bên trái robot | KHAY A (đáy lót mềm) và KHAY B |
| Bên phải robot | KHAY C (thành dày) và KHAY LOẠI (viền sọc cảnh báo) |
| Phía người xem | Băng chuyền trang trí, nút dừng khẩn, vùng cảnh báo người |
| Cột đèn | Xanh: sẵn sàng. Vàng: đang chạy. Đỏ: E-Stop hoặc có người |

Ảnh dựng từ phiên chạy thật: [toàn cảnh](docs/parcel_sorting/previews/three_quarter.png), [từ trên](docs/parcel_sorting/previews/overhead.png), [ngang bàn](docs/parcel_sorting/previews/side_check.png).

Sáu kiện, bốn khay, camera và ánh sáng đều sửa được trong `config.py`. Xem [EDITABLE_CONFIG_GUIDE.md](docs/parcel_sorting/EDITABLE_CONFIG_GUIDE.md).

## Mã nguồn

| Tệp trong `src/parcel_sorting/` | Việc của nó |
| --- | --- |
| `config.py` | Mọi tham số chỉnh được, kiểm tra hợp lệ |
| `schemas.py` | Hợp đồng dữ liệu giữa các tầng |
| `controller_tools.py` | Năm công cụ của LLM, lời nhắc hệ thống |
| `llm_client.py` | Gemini, LLM cục bộ, VNPT, bộ luật offline, chuỗi dự phòng |
| `agent_loop.py` | Vòng lặp quyết định, nhận câu dừng khẩn |
| `physics_envelope.py` | Tầng 4 và cờ an toàn |
| `panda_env.py`, `textures.py` | Cảnh MuJoCo, vẽ hình, nhãn tiếng Việt |
| `geometry.py` | Phép tính hình học dùng chung |
| `executor.py` | Chuyển động, `SafeExecutionBoundary` |
| `physics_gate.py` | Chấm chặng, chấm phiên |
| `parcel_vault.py` | Kho kinh nghiệm, xuất LeRobot v2.1 |
| `benchmark.py` | Kịch bản đo, đối chiếu dữ liệu |
| `live_smoke.py` | Gọi Gemini thật với ngân sách cứng |
| `router.py` | API và trạm đang chạy |

Giao diện: `src/studio_ui/parcel.html`, `parcel.js`. Kiểm thử: `tests/test_parcel_pipeline.py`.

## API

Tất cả nằm dưới `/api/parcel`.

| Đường dẫn | Việc |
| --- | --- |
| `GET /state?since=N` | Trạng thái, độ mới của hình, nhà cung cấp LLM, sự kiện mới hơn N |
| `GET /catalog` | Danh sách kiện, khay, camera từ `config.py` |
| `POST /command` | Ra lệnh. `dry_run` để xem trước, `wait` để chờ kết quả |
| `POST /clarify` | Trả lời câu hỏi của robot |
| `POST /disturb` | E-Stop, gỡ E-Stop, người, vật cản, dời kiện, đổi khay, cất khay |
| `POST /reset` | Đặt lại bàn theo `seed` và `scenario` |
| `POST /camera`, `GET /stream`, `GET /frame.jpg` | Hình trực tiếp |
| `POST /transcribe` | Âm thanh sang chữ bằng VNPT SmartVoice |
| `GET /vault`, `POST /vault/validate_and_promote`, `DELETE /vault/{vault_id}` | Kho kinh nghiệm. Mỗi lúc chỉ kiểm chứng một mục |
| `GET /benchmarks` | Kết quả benchmark đã ghi |

409: robot đang bận, E-Stop đang chốt, trang cũ, hoặc mục Vault không dùng được. 422: dữ liệu sai hoặc câu nói chưa kết thúc. 503: thiếu model Panda.

Trạm cũ không đổi. `studio_server.py` thêm 10 dòng, `index.html` thêm một link, `/health` thêm trường `parcel_ready`.

## Giới hạn

- An toàn ở đây là an toàn của phần mềm trong mô phỏng, không phải chứng nhận cho robot công nghiệp.
- LLM và bộ thực thi đọc vị trí kiện từ mô phỏng, không phải từ camera. Trạm v10.1 có nhận dạng RGB-D nhưng chưa nối sang đây.
- Lực va chạm phụ thuộc thông số tiếp xúc của mô hình, chưa hiệu chỉnh với vật thật.
- Với `move_eef` ra sát rìa tầm với, thỉnh thoảng lệnh được cho phép mà tay vẫn kẹt giữa đường. Robot dừng an toàn và báo `IK_LOST`. Số đo ở D19 trong [DECISIONS.md](docs/parcel_sorting/DECISIONS.md).
- Khay không bị đẩy trôi khi robot chạm vào.
- Các nút tạo sự cố từ chối đổi chỗ một khay hay đặt vật cản ngay dưới tay robot. Người thật thì không bị ai từ chối.
- Một server dùng tới khoảng 1,35 GB RAM (đo trên Windows, một lượt diễn thử), nên không vừa gói cloud 512 MB.
- Một trạm phục vụ một câu lệnh tại một thời điểm. Trang không có đăng nhập.
- Chưa đo độ chính xác nhận giọng nói. LLM cục bộ và VNPT live chưa chạy với máy chủ thật.
