# Thuật ngữ, bất biến và quyết định

## Thuật ngữ

| Từ | Nghĩa trong chế độ này |
| --- | --- |
| Kiện | Vật rigid-body tự do, mã `K1`..`K6` |
| Khay | Hộp rỗng có đáy và bốn thành va chạm thật, mã `bin_A`, `bin_B`, `bin_C`, `bin_reject` |
| Vùng gắp | Tấm thảm giữa bàn, mã `pickup_zone`. Cũng là chỗ đặt tạm |
| Bộ não | Thứ chọn hành động kế tiếp: Gemini, LLM cục bộ, VNPT, bộ luật offline, bản phát lại từ Vault, hoặc kịch bản cố định |
| Lượt | Một lần bộ não trả lời. Tối đa 12 lượt một câu lệnh |
| Chặng | Một lần gắp và đặt. `X → B → A` có hai chặng |
| Phiên | Từ lúc nhận câu lệnh tới lúc có kết luận, gồm cả các câu hỏi lại |
| Lệnh được chứng nhận | Hành động đã qua Physics Envelope. Bộ thực thi chỉ nhận loại này |
| Physics Gate | Phán quyết từ trạng thái MuJoCo sau mỗi chặng |
| Hoàn thành thường | Bộ não nói xong và mọi kiện đã khai báo nằm đúng đích |
| Hoàn thành sạch | Như trên, và mọi chặng đều PASS, không vi phạm an toàn |
| Khai sai | Bộ não nói xong nhưng vật lý không xác nhận, kể cả sau khi được nhắc. Mã `claim_rejected` |
| Từ chối làm | Phiên kết thúc bằng câu hỏi hoặc lời từ chối khi robot chưa hề cử động. Mã `abstention` |
| Nguy hiểm | Lực lên kiện vượt sức chịu, robot va vật khác quá 45 N, có kiện rơi xuống sàn, hoặc có lệnh phát sau E-Stop |

## Bất biến

1. Bộ não không bao giờ phát lệnh chuyển động trực tiếp. Đường duy nhất là `PhysicsEnvelope.check` → `PandaExecutor.execute` → `SafeExecutionBoundary.command`.
2. Sau khi E-Stop được bấm, không lệnh chuyển động nào được phát cho tới khi con người ra lệnh mới. Gỡ E-Stop không làm robot chạy tiếp lệnh cũ.
3. Đích không tồn tại thì bị từ chối, không bao giờ được thay bằng đích khác.
4. Phán quyết của Physics Gate về một chặng không dùng bất kỳ dữ liệu nào từ bộ não.
5. Mỗi quyết định có một `ProviderAudit` ghi đúng ai đã trả lời. Dự phòng luôn ghi lý do.
6. Chỉ mục `VERIFIED` và còn nguyên vẹn mới được phát lại, và khi phát lại vẫn đi qua Envelope cùng Gate.
7. Khoá bí mật không xuất hiện trong log, audit, tệp kết quả hay `repr`.

## Quyết định

**D1. Panda lấy thẳng từ robosuite, không dùng môi trường robosuite.** Ghép MJCF bằng `mujoco.MjSpec` để có bàn, khay, kiện riêng. Thiếu gói thì API trả 503, không thay bằng tay giả.

**D2. Điều khiển mô-men, kẹp bằng ma sát.** Không weld, không teleport kiện. Test khẳng định `model.neq == 0`.

**D3. Khay, vật cản và người là vật thể mocap.** Khay là mocap nên đổi chỗ, cất đi được giữa chừng, nhưng không bị robot đẩy trôi. Đây là một đơn giản hoá.

**D4. LLM đọc trạng thái mô phỏng, không đọc ảnh.** Nhanh và lặp lại được, nhưng không chứng minh gì về khả năng nhận dạng bằng camera.

**D5. Trần độ cao thả theo từng kiện.** Ban đầu mọi kiện dùng chung trần 60 mm. Benchmark đối kháng cho thấy K1 chịu 28.6 N khi giới hạn là 18 N. Đo lại bằng cách thả sáu kiện từ sáu độ cao: lực đỉnh ≈ 202 × khối lượng × vận tốc chạm trên đáy cứng. Trần giờ tính từ công thức đó với hệ số an toàn 0.75: K4 3.5 mm, K1 7 mm, K3 12 mm.

**D6. Rút tay khi kiện bị xô lúc đang hạ.** Trước đó ngón đè lên kiện vừa bị xô, lực tới 526% giới hạn. Giờ mỗi tick lúc hạ đều so vị trí kiện với kế hoạch và kiểm tra chạm. Lệch quá 4 mm, xoay quá 4° hoặc có chạm là rút lên ngắm lại.

**D7. Câu mơ hồ không được nhớ như câu đủ nghĩa.** "Đưa K5 đi" rồi trả lời "khay B" được lưu thành "Đưa K5 đi · khay B". Nếu lưu nguyên câu gốc, lần sau robot sẽ tự đưa K5 vào khay B mà không hỏi.

**D8. Chọn `rule` không phải là dự phòng.** `PARCEL_LLM_PROVIDER=rule` là người dùng chủ động, nên audit ghi `fallback_triggered=false`. Thiếu khoá hoặc LLM lỗi thì ghi `true` kèm lý do.

**D9. Gemini nghĩ ở mức `low`.** Lượt gọi thật tới `gemini-flash-latest` ở mức mặc định đã quá 45 giây không trả lời. Năm lượt tới `gemini-3.5-flash-lite` ở mức `low` mất từ 1.1 tới 3.9 giây. Hai lần đo khác nhau cả model lẫn mức nghĩ, nên không tách được phần nào làm nhanh hơn.

**D10. Model mặc định là `gemini-3.5-flash-lite`.** Trang của Google ghi `gemini-2.5-flash` ngừng từ 01/12/2026 và nêu bản này là bản thay thế ([trang deprecations](https://ai.google.dev/gemini-api/docs/deprecations)). Hệ thống không tự đổi model bạn đã ghi trong `.env`: nó báo lỗi 404 và dùng dự phòng.

**D11. Làm trên nhánh riêng.** Mã mới nằm trên `feat/parcel-sorting-pipeline`. Merge vào `main` là quyết định của đội, vì `main` đổi là trang showcase tự đăng lại. Xem [HANDOFF.md](HANDOFF.md).

**D12. E-Stop hủy hẳn câu lệnh đang chạy.** Bản đầu chỉ xem E-Stop có đang chốt không, nên bấm rồi gỡ trong lúc bộ não đang nghĩ là robot tự chạy tiếp. Giờ mỗi lần bấm tăng một bộ đếm, và phiên nào bắt đầu ở số đếm cũ thì kết thúc.

**D13. Bộ thực thi nối tiếp lực kẹp đang có.** Bản đầu luôn bắt đầu với gripper mở, nên lệnh đầu tiên sau E-Stop làm rơi kiện đang giữ. K1 chịu 47–49 N khi giới hạn là 18 N.

**D14. `move_eef` được chứng nhận theo cả hình dạng tay.** Envelope xét thân bàn kẹp, hai ngón (cả đoạn mở và khép), kiện đang giữ, hành lang bay và khoảng cách từ cẳng tay tới vật cản. Bản đầu chỉ xét một điểm ở giữa, nên có lệnh được phép mà đè 254 N lên K1.

**D15. Không nhả kiện lên kiện khác hoặc lên vật cản bằng `move_eef`.** Muốn xếp chồng thì dùng `pick_and_place`, vì công cụ này kiểm tra mặt đỡ.

**D16. Bàn đổi giữa đường thì lập lại kế hoạch.** Đang mang kiện mà khay hoặc vật cản đổi chỗ, robot hãm lại, chứng nhận lại chỗ đặt và độ cao rồi đi tiếp. Thao tác đổi chỗ một vật ngay dưới tay robot thì bị từ chối.

**D17. Gate chờ kiện nằm yên rồi mới chấm.** Kiện tuột tay được chấm sau khi đã chạm bàn, tối đa 1 giây mô phỏng. Nhờ vậy lực rơi tính cho đúng bước đã làm rơi.

**D18. Mục tiêu bị từ chối vẫn là mục tiêu.** "K1 vào A và K4 vào C" mà khay C vắng thì xong K1 chưa phải là xong. Mục tiêu đó chỉ được bỏ khi người dùng trả lời một câu hỏi sau đó.

**D19. Envelope diễn tập đúng đường bay.** Bản đầu chỉ giải IK một lần tại đích, xuất phát từ tư thế hiện tại. Cách đó sai cả hai chiều: cho phép đường mà tay kẹt giữa chừng, và từ chối đường đi được. Giờ mỗi lệnh được giải IK dọc theo từng chặng trước khi chạy, mất khoảng 40 ms. Lệch quá 0.5 mm ở bất kỳ đâu là từ chối. Ngưỡng 4 mm ban đầu để lọt những điểm ở rìa tầm với, nơi tay duỗi gần thẳng rồi kẹt.

Buổi diễn tập thô hơn chuyển động thật nên vẫn sót: thử động học 6.000 đường bay, cố ý dồn ra rìa vùng làm việc, có 4 đường được cho qua rồi kẹt. Khi đó robot dừng an toàn với mã `IK_LOST`.

**D20. Sát chân đế thì bay ở 30 cm.** Trong bán kính 32 cm quanh đế, tay không gập vào nổi ở độ cao bay thường.

**D21. Bàn kẹp quay nửa vòng là cùng một cách kẹp.** Khi góc được yêu cầu vượt hành trình khớp cổ tay, Envelope chọn góc đối diện thay vì báo ngoài tầm với.

**D22. Ngắm theo tâm kiện, đo lại ngay trước khi hạ.** Kiện có thể trượt 2–3 mm trong tay lúc cổ tay xoay. Trước đó tay ngắm theo điểm kẹp, nên kiện quệt thành khay.

**D23. Đổi dải seed held-out sang 9101–9130.** Dải cũ 9001–9030 đã làm lộ một lỗi và dẫn tới sửa mã, nên không còn là dải chưa từng thấy. Kết quả vòng đó vẫn được giữ lại, xem [V_MIMIC_PARCEL_BENCHMARK.md](../../V_MIMIC_PARCEL_BENCHMARK.md#vòng-held-out-đầu-tiên).
