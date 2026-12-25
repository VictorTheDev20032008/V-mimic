# Việc đang bị chặn

> [!NOTE]
> **Cập nhật đồng bộ 25/12/2026:** Hai điểm đính chính so với ghi chú gốc bên dưới: (1) `VNPTBrain` (`llm_client.py`) **chưa có mock test riêng** trong `tests/test_parcel_pipeline.py` (mới chỉ mock `SmartVoice /transcribe`); (2) Pydantic v2 đánh giá annotation PEP 604 (`X | None`) lúc runtime nên yêu cầu **Python 3.10+**, không phải 3.9. Ngoài ra Docker thiếu `fonts-dejavu-core` sẽ làm `textures.py` ném lỗi HTTP 500 trên Linux sạch (xem `team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md`).

Ghi ngày 25/12/2026. Không mục nào ngăn trạm chạy: khi Gemini lỗi, bộ luật offline thay thế và màn hình ghi rõ điều đó.

## Cần bạn làm

| Việc | Vì sao | Cách gỡ |
| --- | --- | --- |
| Đổi `GEMINI_MODEL` trong `.env` | `.env` đang ghi `gemini-2.5-flash`. Google trả lỗi 404 cho model này khi gọi thật ngày 25/12/2026 | Sửa thành `GEMINI_MODEL=gemini-3.5-flash-lite`, rồi khởi động lại server. Tôi không tự sửa `.env` |
| Thử micro bằng giọng thật | Mới kiểm bằng sự kiện giọng nói giả lập trong Edge | Mở trang, bấm micro, nói một câu |
| Khoá VNPT live | Chưa có khoá. SmartVoice và V Swift mới kiểm bằng phản hồi giả lập | Điền `VNPT_*`, đặt `VNPT_DEMO_MODE=false`, thử một lệnh |

## Chưa kiểm chứng được trên máy này

| Phần | Tình trạng |
| --- | --- |
| Gemini với bản mã cuối | Đã dùng hết 8 request được phép, trước khi sửa các lỗi do code review tìm ra. Phần gọi Gemini sau đó chỉ kiểm bằng phản hồi giả lập |
| LLM cục bộ | Máy không có Ollama hay LM Studio đang chạy |
| Python 3.10, Docker, Render, Colab | Mã chỉ dùng cú pháp có từ Python 3.9, nhưng mới chạy thật trên Python 3.12, Windows |

## Lỗi có sẵn, không do nhánh này

`tests/test_pipeline.py::test_v60_studio_workstation_api_record_and_library` trượt trên máy này: Skill Factory chạy 10 lượt mà không lượt nào đạt. Test trượt giống hệt trên bản sao `main` tại `621e090`, hai lần trên hai. Nhánh này không sửa mã mà test đó dùng, và tôi không sửa test.
