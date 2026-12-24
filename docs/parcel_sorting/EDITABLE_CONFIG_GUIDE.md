# Bạn sửa được gì mà không đụng lõi

Có ba nơi để sửa: tệp `.env`, tệp [config.py](../../src/parcel_sorting/config.py), và trang web. Sửa xong thì khởi động lại server.

Nếu một giá trị trong `config.py` không dùng được, server báo lỗi tiếng Việt nêu tên mục cần sửa. Chế độ Parcel Sorting tạm tắt, trạm cũ vẫn chạy.

## 1. `.env`: bộ não và khoá

| Biến | Ý nghĩa | Để trống thì sao |
| --- | --- | --- |
| `PARCEL_LLM_PROVIDER` | `auto`, `gemini`, `local`, `vnpt` hoặc `rule` | `auto`: thử Gemini, rồi LLM cục bộ, rồi VNPT, cuối cùng là bộ luật offline |
| `GEMINI_API_KEY` | Khoá Google AI Studio, dạng `AQ.` hay `AIza` đều được | Bỏ qua Gemini |
| `GEMINI_MODEL` | Tên model | `gemini-3.5-flash-lite` |
| `LOCAL_LLM_BASE_URL` | Địa chỉ Ollama, LM Studio, vLLM. Ví dụ `http://localhost:11434/v1` | Bỏ qua LLM cục bộ |
| `LOCAL_LLM_MODEL` | Tên model cục bộ | `qwen2.5:7b-instruct` |
| `VNPT_*` | Khoá VNPT như bản v10. Cần `VNPT_DEMO_MODE=false` để gọi thật | VNPT ở chế độ demo, SmartVoice tắt |

Đừng gửi `.env` cho ai và đừng commit. Tệp này đã nằm trong `.gitignore`.

`gemini-2.5-flash` đã ngừng phục vụ: gọi thật ngày 25/12/2026 trả về lỗi 404. Hãy dùng `gemini-3.5-flash-lite`.

## 2. `config.py`: hàng, khay, cảnh, giới hạn

| Mục | Muốn đổi gì | Lưu ý |
| --- | --- | --- |
| `PARCELS` | Tên, nhãn, màu, kích thước, khối lượng, lực chịu được, vị trí ban đầu | Bề rộng kẹp từ 20 đến 72 mm. Hàng quá nặng so với sức chịu lực sẽ bị báo lỗi |
| `BINS` | Tên, màu, vị trí, chiều cao thành, cách gọi khác trong tiếng Việt (`aliases_vi`) | Giữ `id`, vì nút bấm và benchmark dùng nó |
| `CAMERAS`, `DEFAULT_CAMERA` | Vị trí, điểm nhìn, góc mở | |
| `LOOK` | Màu bàn, độ sáng đèn, vùng cảnh báo người | |
| `DEMO_OBSTACLE_XY` | Chỗ nút "Thêm vật cản" đặt cọc | |
| `VIEW` | Độ phân giải, chất lượng ảnh, tốc độ phát | `playback_speed` 1.0 là thời gian thực, đang để 1.6 |
| `GRIP_FORCE_N`, `SPEED_MPS` | Ba mức lực kẹp và tốc độ mà LLM được chọn | Vẫn bị `LIMITS` chặn trần |
| `VAULT` | Số lượt thử, ngưỡng đạt, seed kiểm chứng | Seed phải rời với seed benchmark |
| `LLM` | Thời gian chờ, thời gian nghỉ sau lỗi, mức suy nghĩ của Gemini | |

Đổi kích thước, khối lượng, khay, giới hạn, lực kẹp hoặc tốc độ thì mọi kinh nghiệm đã lưu trong Vault chuyển sang `DEPRECATED` và không gọi lại được. Đó là chủ ý: kinh nghiệm cũ không còn đúng với vật lý mới. Số liệu benchmark cũng cần chạy lại.

## 3. Trang web và tài liệu

- Chữ, bố cục, màu: [parcel.html](../../src/studio_ui/parcel.html).
- Câu lệnh mẫu và hành vi nút bấm: [parcel.js](../../src/studio_ui/parcel.js), hằng `EXAMPLES` ở đầu tệp.
- Kịch bản thuyết trình: [V_MIMIC_DEMO_GUIDE.md](../../V_MIMIC_DEMO_GUIDE.md) và [HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md](../../HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md).

## 4. Sửa được, nhưng làm yếu lớp an toàn

`LIMITS` trong `config.py`. Nới tốc độ, lực kẹp, độ cao thả, vùng làm việc hay `robot_collision_limit_n` thì phải chạy lại test và benchmark trước khi tin kết quả.

`impact_n_per_kg_mps` là số đo từ mô hình, không phải tuỳ chọn. Chỉ đổi khi bạn đo lại.

## 5. Không nên sửa

- Số liệu đã đóng băng: `outputs/v10_benchmarks/`, `outputs/v10_1_benchmarks/`, `outputs/experience_vault/`, `outputs/v10_vault/`.
- `outputs/parcel_benchmarks/`: chạy lại benchmark thay vì sửa tay. Lệnh `--check` phát hiện tệp bị sửa.
- `bundle_digest` và tệp trong `outputs/parcel_vault/`: sửa tay là mục đó bị từ chối với mã 409.
- Lõi E-Stop, `SafeExecutionBoundary` trong `executor.py` và `physics_gate.py`.
- Trạm cũ: `src/vmimic_v10/`, `src/studio_ui/v10_station.js`.
