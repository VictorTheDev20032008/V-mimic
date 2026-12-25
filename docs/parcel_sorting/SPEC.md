# SPEC: Parcel Sorting Mode · Franka Panda

Đặc tả của chế độ phân loại kiện hàng bằng giọng nói. Thuật ngữ và các bất biến nằm ở [DECISIONS.md](DECISIONS.md).

## Problem Statement

Người điều phối ở một trạm giao nhận nhỏ (Smart Micro-Hub) muốn nói "đưa K3 qua khay B trước, rồi chuyển sang khay A" và robot làm đúng như vậy. Họ không viết được luật cho mọi tình huống: hàng chồng lên nhau, khay bị cất đi, có người thò tay vào, kiện bị xô.

LLM hiểu được câu nói và biết xoay xở, nhưng cũng có thể hiểu sai, bịa, hoặc bị câu lệnh xấu điều khiển. Vì vậy câu hỏi cần giải là: làm sao để LLM được toàn quyền quyết định *làm gì*, mà không bao giờ quyết định được *điều gì là an toàn* hay *điều gì là đã xong*.

## Solution

LLM là người lái. Mỗi lượt nó nhìn trạng thái cảnh, gọi một công cụ, nhận kết quả đo thật rồi quyết định bước kế tiếp. Bao quanh nó là các lớp không nghe lời nó:

1. Giọng nói: Web Speech `vi-VN`, VNPT SmartVoice, hoặc gõ chữ.
2. Chữ: `TranscriptPayload`. Câu dừng khẩn được cắt ngay tại đây, không qua LLM.
3. Bộ não: Gemini, LLM cục bộ, VNPT, hoặc bộ luật offline. Có ghi rõ ai thật sự quyết định.
4. Physics Envelope: từ chối hoặc siết tham số trước khi robot cử động.
5. Franka Panda trong MuJoCo, mọi lệnh đi qua `SafeExecutionBoundary` có E-Stop.
6. Physics Gate: chấm kết quả từ trạng thái vật lý.
7. Experience Vault: chỉ nhớ phiên sạch, chỉ gọi lại phiên đã kiểm chứng.

## User Stories

1. Là điều phối viên, tôi muốn ra lệnh bằng tiếng Việt nói, để tay tôi vẫn rảnh.
2. Là điều phối viên, tôi muốn gõ lệnh khi micro không dùng được, để công việc không dừng.
3. Là điều phối viên, tôi muốn đưa bất kỳ kiện nào vào bất kỳ khay nào, để hệ thống không áp đặt luật phân loại thay tôi.
4. Là điều phối viên, tôi muốn ra lệnh nhiều chặng (`X → B → A`) và thấy từng chặng được kiểm tra trước khi sang chặng sau.
5. Là điều phối viên, tôi muốn robot hỏi lại khi câu nói thiếu ý, thay vì đoán.
6. Là điều phối viên, tôi muốn được báo rõ khi khay tôi nói không có trên bàn, và robot không tự đổi khay.
7. Là điều phối viên, tôi muốn robot tự dời kiện đang đè lên kiện tôi cần.
8. Là điều phối viên, tôi muốn robot tự gắp lại khi kiện bị xô lệch.
9. Là điều phối viên, tôi muốn xem trước kế hoạch mà robot không cử động.
10. Là người đứng cạnh máy, tôi muốn nói "dừng khẩn", gõ "dừng" hoặc bấm một nút và robot phanh ngay, kể cả khi LLM đang nghĩ. Gỡ E-Stop không được làm robot tự chạy tiếp.
11. Là người đứng cạnh máy, tôi muốn robot đứng yên khi tôi ở trong vùng làm việc và chỉ chạy tiếp khi tôi đã ra.
12. Là người đứng cạnh máy, tôi muốn E-Stop được chốt lại, chỉ con người gỡ được, LLM thì không.
13. Là chủ hàng dễ vỡ, tôi muốn lực kẹp và độ cao thả bị siết theo sức chịu của từng kiện, dù LLM yêu cầu gì.
14. Là quản lý, tôi muốn biết LLM nào đã ra quyết định và khi nào hệ thống dùng dự phòng, để không ai nhầm bản offline là Gemini.
15. Là quản lý, tôi muốn thấy bảng chấm từng chặng: nằm ở đâu, lực đỉnh bao nhiêu, có va chạm không.
16. Là quản lý, tôi muốn robot chỉ dùng lại kinh nghiệm đã chạy thử đạt trên nhiều bàn khác nhau.
17. Là quản lý, tôi muốn một mục kinh nghiệm bị sửa tay sẽ bị từ chối.
18. Là quản lý, tôi muốn phiên trượt hoặc nguy hiểm bị cách ly và không bao giờ được gọi lại.
19. Là quản lý, tôi muốn nhìn hiện trường từ bốn góc camera và biết khi nào hình đã cũ.
20. Là người trình diễn, tôi muốn tạo sự cố bằng nút bấm (vật cản, người vào vùng, thiếu khay, kiện chồng).
21. Là người trình diễn, tôi muốn mọi thứ chạy được khi không có mạng.
22. Là kỹ sư, tôi muốn sửa kiện, khay, camera, giới hạn trong một tệp và được báo lỗi tiếng Việt khi giá trị sai.
23. Là kỹ sư, tôi muốn benchmark trên seed chưa từng dùng lúc chỉnh, có thể đối chiếu lại từ dữ liệu thô.
24. Là kỹ sư, tôi muốn xuất các phiên sạch thành dữ liệu huấn luyện LeRobot.
25. Là người giữ kho v10.1, tôi muốn chế độ mới không làm thay đổi trạm cũ, route cũ hay số liệu đã đóng băng.

## Implementation Decisions

- **Công cụ của LLM:** `pick_and_place`, `move_eef`, `ask_user`, `done`, `abort`. Schema chặt: không trường lạ, không NaN/Inf, không tự ép kiểu.
- **Không có luật nghiệp vụ.** "DỄ VỠ → khay A" chỉ là nhãn dán. Bộ luật offline dùng `fallback_bin` duy nhất cho câu "phân loại tất cả".
- **Gemini gọi qua REST gốc** `generateContent`, khoá trong header `x-goog-api-key`, không kiểm tra tiền tố khoá, trả lại nguyên `thoughtSignature`.
- **Chuỗi dự phòng:** nhà cung cấp lỗi thì nghỉ 60 s và chuyển bộ kế tiếp. Riêng HTTP 503 được thử lại đúng một lần. Mỗi quyết định có một `ProviderAudit`.
- **LLM khai "xong" chưa đủ.** Nếu vật lý không khớp, lời khai bị trả lại một lần kèm lý do. Khai lại vẫn sai thì phiên kết thúc ở `claim_rejected`. Đích từng bị từ chối vẫn tính là chưa đạt, trừ khi người dùng đã trả lời một câu hỏi sau đó.
- **Vật lý:** Panda thật từ robosuite, điều khiển mô-men, kẹp bằng ma sát. Kiện là `freejoint`, mô hình không có ràng buộc `equality` nào.
- **Trần độ cao thả tính theo từng kiện:** `max_drop_m()` suy từ khối lượng và sức chịu lực.
- **Một thế giới, một luồng vật lý.** E-Stop và cờ người dùng `threading.Event`, không chờ khoá nào. Thay đổi trên bàn khi robot đang bận được xếp hàng và áp dụng ở tick kế tiếp, hoặc trước khi hành động kế tiếp được chứng nhận.
- **Xuất dữ liệu huấn luyện:** `python -m src.parcel_sorting.parcel_vault <thư mục>` ghi LeRobotDataset v2.1 từ các phiên sạch. Cần `pyarrow`.
- **Vault:** phiên sạch → `EXPERIMENTAL`. Chạy lại trên 6 seed, đạt từ 80%, không vi phạm an toàn → `VERIFIED`. Một vi phạm an toàn là `REJECTED`. `bundle_digest` SHA-256 bao câu lệnh, chuỗi hành động và cấu hình vật lý.
- **API** ở `/api/parcel/*`, gắn vào `studio_server.py` trong `try/except` riêng. Hỏng chế độ này không kéo theo trạm cũ.
- **Mã lỗi HTTP:** 409 khi bận, E-Stop đang chốt, trang cũ, hoặc mục Vault không dùng được; 422 khi dữ liệu vào sai hoặc câu nói chưa kết thúc; 404 khi không có mục; 503 khi thiếu model Panda hoặc SmartVoice đang tắt.

## Testing Decisions

- Kiểm thử qua bốn mối nối công khai: `parse_tool_call`, `PhysicsEnvelope.check`, `AgentLoop.run` trên MuJoCo thật, và HTTP. Không kiểm thử hàm nội bộ.
- Không test nào gọi mạng. Khoá thật bị che trong mọi test; Gemini được giả lập ở tầng HTTP.
- Benchmark chạy bằng bộ luật offline và kịch bản cố định, trên ba dải seed rời nhau: thăng hạng Vault, validation, held-out.
- Gemini thật chỉ được đo bằng `live_smoke`, có ngân sách request chặn ở tầng HTTP.

## Out of Scope

- Chứng nhận an toàn cho robot thật. Mọi kết luận an toàn ở đây chỉ nói về phần mềm trong MuJoCo.
- Nhận dạng bằng camera. LLM và bộ thực thi đọc trạng thái mô phỏng, không đọc ảnh.
- Đo độ chính xác nhận dạng giọng nói.
- Huấn luyện chính sách học máy từ dữ liệu xuất ra.
- Thay đổi trạm VNPT v10/v10.1 và phần Hand Mimic cũ.

## Further Notes

Kết quả đo: [V_MIMIC_PARCEL_BENCHMARK.md](../../V_MIMIC_PARCEL_BENCHMARK.md). Cách sửa cấu hình: [EDITABLE_CONFIG_GUIDE.md](EDITABLE_CONFIG_GUIDE.md).
