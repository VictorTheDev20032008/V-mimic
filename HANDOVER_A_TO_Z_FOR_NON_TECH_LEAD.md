# CẨM NANG BÀN GIAO DỰ ÁN TỪ A ĐẾN Z DÀNH CHO NON-TECH LEAD

> **Dự án:** **V-Mimic Studio** - *Nền Tảng Mô Phỏng Physical AI Có Chủ Quyền & Trạm Chuẩn Bị Thiết Bị Internet VNPT*
> **Cuộc thi:** **VNPT AI Hackathon 2026 - "Sovereign Intelligence, NOW!"**
> **Đường đua & Đề bài:** Track 1 (*The Dreamer*) - Đề bài số 05: **Physical AI** (Robot AI, Camera AI, Tối ưu vận hành & Nâng cao năng suất lao động)
> **Phiên bản tài liệu:** `v10.1` + `Parcel Sorting` (Cập nhật đồng bộ ngày **26/12/2026** — trạng thái hợp nhất `main`: trạm lõi VNPT `v10.1`, Nói & Chỉ tay, `Parcel Sorting` ưu tiên **VNPT AI #1** ở chế độ `auto`, nền 5 ngón `v9.0`, hồ sơ Vòng 1 `proposal_round1/` và 12 Slide VNPT Deep-Blue mới)
> **Bằng chứng kiểm thử:** **`268/268 pytest` theo hồ sơ hợp nhất** (**`122`** bài `v10.1/v9.0` qua 11 tệp + **`146`** bài `Parcel Sorting` trong `tests/test_parcel_pipeline.py`, gồm test ưu tiên VNPT AI #1; lưu ý trung thực: trên máy chạy Python 3.12 Windows của nhánh Parcel Sorting, bài cũ `test_v60_studio_workstation_api_record_and_library` từng trượt `2/2` trong khi đạt `21/21` trên Python 3.10.22 — xem `docs/parcel_sorting/BLOCKERS.md`). Đối soát `480/480` dòng JSONL (`v10_1_27e9317779`), `343` dòng `two_way_trials.jsonl`, `532/532` lượt `parcel_benchmarks` (`--check`: khớp 1-1).
> **Bổ sung kiểm toán 25/12/2026:** Toàn bộ danh mục xung đột code (`P0/P1/P2/P3`) và bảng chấm điểm theo thang **VNPT AI Hackathon 2026** nằm tại [06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md](./team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md).
> **Mục tiêu tài liệu:** Giúp Trưởng nhóm không cần nền tảng lập trình hay Robotics vẫn nắm chắc sản phẩm đang làm gì, số liệu nào **đã kiểm chứng (`VERIFIED`)**, số liệu nào **âm hoặc chưa kiểm chứng (`UNVERIFIED`)**, bản đồ từng thư mục/tệp tin, và cách điều phối đội nộp bài an toàn trước hạn **26/12/2026**.

---

## PHẦN 1: HIỂU TRỌN VẸN DỰ ÁN TRONG 2 PHÚT (NGÔN NGỮ ĐỜI THƯỜNG)

### 1.1. Dự án giải quyết bài toán gì?

Tại các điểm giao dịch viễn thông VNPT, cửa hàng bán lẻ và kho chia chọn, nhân viên phải lặp đi lặp lại việc gom và phân loại bộ thiết bị Internet gồm **modem Wi-Fi (`vnpt_modem`), cục nguồn 12V (`power_adapter`), hộp cáp (`cable_pack`), và bộ SIM (`sim_kit`)** theo quy tắc phân loại thường xuyên thay đổi (*ví dụ: "đặt modem vào khay đỏ bên trái", rồi hôm sau đảo vị trí khay hoặc đổi màu quy định*).

Hai cách làm cũ đều gặp rào cản:

1. **Lập trình cứng bằng tọa độ:** Chỉ cần hộp hàng lệch vị trí hoặc đổi màu khay, robot đặt sai ngay và phải gọi kỹ sư sửa lại mã.
2. **Dạy robot bằng điều khiển từ xa (Teleoperation):** Đòi mua robot thật đắt tiền, dừng dây chuyền và có nguy cơ dữ liệu video rời khỏi Việt Nam.

**V-Mimic Studio (`v10.1`)** xây dựng một **nguyên mẫu mô phỏng Physical AI chạy 100% trên CPU** (không cần phần cứng robot thật, không bắt buộc API Key để chạy demo offline) bám sát trực tiếp Đề bài 05:

1. **Nghe quy tắc bằng tiếng Việt và minh bạch nguồn AI:** Nhãn `LIVE_VNPT` (gọi thật), `LOCAL_HEURISTIC` (quy tắc cục bộ) hoặc `MOCK_CONTRACT` (kiểm thử hợp đồng) hiển thị rõ theo **từng request**.
2. **Hiểu mục tiêu từ làm mẫu + lời nói, dừng an toàn khi có nghi ngờ:** Khi người dùng đảo khay, nói câu mâu thuẫn, hoặc khay đích biến mất khỏi camera, robot **dừng an toàn trước khi di chuyển (`0` lệnh)** thay vì tự đoán hay lén đặt sang khay khác.
3. **An toàn giám sát phần mềm không bị khóa:** Nút **Dừng khẩn cấp (E-stop)** hoạt động ngoài khóa thực thi, ngắt chuyển động ngay trong `0` tick mô phỏng trên mọi đường chạy (`object_centric`, `raw_replay`, `recovery`, `teacher_demo`).
4. **Đóng gói dữ liệu sạch & kiểm chứng nghiêm ngặt:** Mọi kỹ năng trước khi chạy phải vượt cổng kiểm định bất biến (mã băm SHA-256), chặn HTTP `409` nếu bị sửa quy tắc hoặc từng lỗi an toàn.

### 1.2. Vì sao bước nâng cấp `v10.1` quan trọng với Giám khảo?

Nhiều bài thi hackathon chỉ trình bày phần trăm đẹp nhất. Sau đợt kiểm toán độc lập của Codex (`V-Mimic-audit.zip`, 17 lỗi `I1-I17`), đội đã chọn con đường **kỹ thuật trung thực tuyệt đối**: giữ nguyên số liệu cũ đóng băng để đối chiếu, sửa tận gốc các lỗi an toàn/rò rỉ dữ liệu/đánh giá sai, và **công bố thẳng cả kết quả âm** (như xung lực tiếp xúc tức thời MuJoCo hay việc ACT chưa vượt planner cố định trên một mục tiêu đơn giản).

**Tóm tắt 1 câu khi đi thuyết trình:**
**V-Mimic Studio v10.1 là nguyên mẫu mô phỏng Physical AI có chủ quyền cho trạm chuẩn bị thiết bị Internet VNPT - ưu tiên độ tin cậy có thể kiểm chứng (E-stop không khóa, không tự đổi khay đích, kiểm định bất biến, minh bạch nguồn VNPT AI và báo cáo trung thực mọi giới hạn).**

### 1.3. Chế độ mới: Parcel Sorting (25/12/2026)

Trang này là một trạm giao nhận nhỏ trong mô phỏng: sáu kiện hàng, bốn khay, một cánh tay Franka Panda. Người dùng nói tiếng Việt, ví dụ "đưa K3 qua khay B trước, rồi chuyển sang khay A".

Điểm khác với trạm `v10.1`: ở đây **LLM (Gemini) trực tiếp quyết định từng bước**, không theo luật phân loại viết sẵn. Có ba điều LLM không làm được:

1. **Không vượt được giới hạn vật lý.** Đòi ném ly thủy tinh thật mạnh thì hệ thống tự giảm lực kẹp và độ cao thả.
2. **Không tự gỡ được nút dừng khẩn cấp.** Gỡ xong, robot vẫn đứng yên chờ người ra lệnh mới.
3. **Không tự nhận là đã xong.** Phép đo trong mô phỏng quyết định. LLM khai sai thì phiên bị ghi là khai sai.

Trạm vẫn chạy khi mất mạng, bằng một bộ luật đơn giản, và màn hình luôn ghi rõ ai đang quyết định.

- Cách mở và lời thoại 2 phút: [V_MIMIC_DEMO_GUIDE.md](./V_MIMIC_DEMO_GUIDE.md)
- Số đo thật và kết quả âm: [V_MIMIC_PARCEL_BENCHMARK.md](./V_MIMIC_PARCEL_BENCHMARK.md)
- Tự đổi tên hàng, màu, khay, camera: [EDITABLE_CONFIG_GUIDE.md](./docs/parcel_sorting/EDITABLE_CONFIG_GUIDE.md)

---

## PHẦN 2: BÀI TOÁN THỊ TRƯỜNG, ĐỐI THỦ & MÔ HÌNH KINH DOANH

### 2.1. Bối cảnh vĩ mô tại Việt Nam (đồng bộ theo nguồn thứ cấp 2024-2026 trong hồ sơ Vòng 1)

1. **Quy mô mạng lưới VNPT & áp lực bưu kiện TMĐT:** VNPT dẫn đầu thị phần FTTH Việt Nam với khoảng **8,5 triệu thuê bao**, phủ 100% xã tại 63 tỉnh thành (*VNPT / SGGP / GlobalData*). Song song đó, TMĐT bán lẻ B2C Việt Nam tăng từ **25 tỷ USD (2024)** lên **31-32 tỷ USD (2025, +25%)**; sản lượng bưu gửi toàn quốc tăng từ **3,3 tỷ (2024)** lên **4,2 tỷ (2025, +27%, >90% là hàng TMĐT)** (*Bộ Công Thương / VECOM / Vietnam Post*).
2. **Áp lực chi phí nhân công & khoảng trống mật độ robot:** **Nghị định 293/2025/NĐ-CP** (hiệu lực 01/01/2026) tăng lương tối thiểu vùng bình quân **+7,2%** (Vùng I: **5,31 triệu đ/tháng**, **25.500 đ/giờ**). Mật độ robot công nghiệp trung bình toàn cầu đạt kỷ lục **162 robot/10.000 lao động** (*IFR World Robotics*; Hàn Quốc **>1.000**, Singapore **>800**), trong khi Việt Nam thấp hơn nhiều dù tăng trưởng **12%-15%/năm** (*Ken Research / 6Wresearch*), vướng nút cổ chai thiếu kỹ sư tích hợp và chi phí thu dữ liệu teleop **120-340 USD/giờ**.
3. **Yêu cầu chủ quyền dữ liệu (Luật số 91/2025/QH15, Nghị định 356/2025/NĐ-CP):** Hình ảnh nhân viên và quy trình tại điểm giao dịch/kho phải được ẩn danh khuôn mặt và ưu tiên lưu trữ nội địa trên hạ tầng **VNPT Cloud** (hiệu lực 01/01/2026, thay thế Nghị định 13/2023/NĐ-CP).

### 2.2. Hai miền ứng dụng cùng một lõi công nghệ

| Miền ứng dụng | Đối tượng mục tiêu | Bài toán cụ thể | Giá trị định hướng |
| :--- | :--- | :--- | :--- |
| **Miền 1: Điểm giao dịch VNPT & kho chia chọn (Flagship `v10.1` + `Parcel Sorting`)** | Quầy thiết bị Internet VNPT, kho gom thiết bị, trung tâm bưu kiện TMĐT | Chuẩn bị bộ `vnpt_modem`, nguồn 12V, hộp cáp, SIM (`v10.1`) và phân loại 6 kiện `K1-K6` đa chặng (`Parcel Sorting`) khi quy tắc thay đổi thường xuyên. | Đổi quy tắc bằng tiếng Việt có xác nhận, dừng an toàn khi thiếu khay/xung đột, minh bạch nguồn AI. |
| **Miền 2: Sản xuất tinh xảo (Nền tảng `v9.0`)** | Nhà máy SME, phụ trợ Tier-1/Tier-2, công ty tích hợp robot (SI) | Thu thập dữ liệu thao tác đa hình thái (`Shadow 48/24-DOF`, `DexArm-22`, `Panda/UR5e`) kèm Kho Tọa độ Vàng (`golden_traj.npz`), xuất chuẩn `LeRobotDataset v2.1`. | Giảm phụ thuộc vào phần cứng teleoperation khi khởi tạo dữ liệu mô phỏng ban đầu. |

### 2.3. TAM-SAM-SOM, hòa vốn minh họa và cảnh báo trung thực về ROI

1. **TAM (toàn cầu, 2026 — ước tính tham khảo):** Cobot (**2,3-4,0 tỷ USD**, CAGR 19-23%), Dữ liệu huấn luyện AI (**3,2-3,9 tỷ USD**, ~22,6%), Physical AI (**6,4 tỷ USD** phần mềm đến **42 tỷ USD** toàn hệ thống, CAGR 27,5-32,8%) (*Grand View, MarketsandMarkets, Fortune BI, Acumen*).
2. **SAM (Việt Nam & ASEAN):** Ước tính **85-120 triệu USD/năm** (phần mềm dữ liệu, mô phỏng và tự động hóa kho/dịch vụ tinh xảo; riêng robot công nghiệp Việt Nam ~**112 triệu USD**, CAGR 12-15% theo *Ken Research, 6Wresearch*).
3. **SOM (24-36 tháng đầu tại Việt Nam):** Mục tiêu **20-40 trạm kho gom thiết bị VNPT, kho chia chọn bưu kiện & SI Robotics tiên phong** với gói thuê bao giả định **3-15 triệu đồng/trạm/tháng** (SaaS VNPT Cloud / On-Premise Docker / bán kèm hệ sinh thái VNPT AI).
4. **Điểm hòa vốn minh họa (`UNVERIFIED` — chưa phải số VNPT):** Với giả định trạm phần cứng 150 triệu đồng (khấu hao 36 tháng), phí phần mềm/bảo trì 3 triệu đ/tháng, làm tay 3 phút/bộ (robot gánh 70%), chi phí lao động 60.000 đ/giờ, 26 ngày công/tháng, điểm hòa vốn ước tính khoảng **~131 bộ/ngày** — gợi ý triển khai trước tại **kho gom thiết bị**, không phải quầy lẻ.
5. **Cảnh báo trung thực về tiết kiệm chi phí/nhân công (`UNVERIFIED`):** Mọi ước tính hòa vốn/ROI hoặc so sánh chi phí teleop `120-340 USD/giờ` chỉ là **giả định định hướng lập kế hoạch**, **CHƯA được kiểm chứng bằng phỏng vấn/pilot thực tế** (`survey_validation_questions.md` và nghiên cứu người dùng chưa thực hiện). Trưởng nhóm **không tuyên bố tiết kiệm nhân công đã kiểm chứng** trước Giám khảo.

### 2.4. So sánh định hướng với các hướng tiếp cận phổ biến

| Tiêu chí | Teleop truyền thống (ALOHA / VR) | Thiết bị đeo / cầm tay (UMI) | Mô phỏng nặng (Isaac / GR00T) | V-Mimic Studio (`v10.1`) |
| :--- | :--- | :--- | :--- | :--- |
| **Phần cứng demo ban đầu** | 10.000-100.000+ USD | 500-5.000 USD | Kính VR + GPU server | **Chạy mô phỏng CPU 0 USD phần cứng** |
| **Chặn lệnh khi thiếu khay / xung đột** | Phụ thuộc lập trình viên | Không có mặc định | Cần tự thiết kế supervisor | **Có (`ABSTAIN_MISSING_TARGET` / `ABSTAIN_CONFLICT`, `0` lệnh)** |
| **An toàn E-stop & kiểm định bundle** | Theo phần cứng riêng | Không có | Tùy dự án | **Cổng thống nhất, E-stop lock-free, HTTP `409` (mô phỏng)** |
| **Minh bạch chế độ API nội địa** | Không | Cloud ngoại | Hạ tầng ngoại | **Gắn nhãn per-call `LIVE`/`LOCAL`/`MOCK` (VNPT live chưa thử)** |

---

## PHẦN 3: KIẾN TRÚC 2 TẦNG `v10.1` & KHẮC PHỤC KIỂM TOÁN `I1-I17`

### 3.1. Kiến trúc 2 tầng tách bạch hoàn toàn điều khiển và LLM

| Tầng hệ thống | Mô-đun chính (`src/vmimic_v10/` và `src/`) | Nhiệm vụ bằng ngôn ngữ dễ hiểu | Ranh giới an toàn |
| :--- | :--- | :--- | :--- |
| **Tầng 1: Ngữ nghĩa & Giám sát (Semantic & Supervisory Layer)** | `01_privacy_and_vnpt_adapter.py`, `goal_teaching.py`, `active_clarifier.py`, `verified_vault.py`, `failure_memory.py`, `formal_verifier.py` | Phân giải câu tiếng Việt thành quy tắc biểu tượng (`ALWAYS_COLOR_RED`...), phát hiện mẫu-vs-ngôn ngữ mâu thuẫn, quản lý vòng đời kỹ năng (`EXPERIMENTAL`/`VERIFIED`/`REJECTED`/`DEPRECATED`) và kiểm chứng máy trạng thái giám sát 32 quy tắc. | LLM **không bao giờ** gửi lệnh trực tiếp tới khớp động cơ tần số cao. |
| **Tầng 2: Điều khiển theo vật thể & Khiên an toàn 0-LLM (Control & Safety Layer)** | `vnpt_station_env.py`, `perception.py`, `object_centric_skill.py`, `neural_policy.py`, `recovery_bt.py`, `safety_monitor.py`, `evaluator.py` | Nhận diện vật/khay từ camera RGB-D (`1,42 mm`), trích xuất kỹ năng theo hệ tọa độ vật thể (băm SHA-256 toàn bộ quỹ đạo), chạy `ACT-mini` (`190.373` tham số CPU), phục hồi bằng Behavior Tree và chấm điểm độc lập. | **Mọi** lệnh chuyển động đều bắt buộc đi qua `SafeExecutionBoundary` với E-stop không khóa. |

### 3.2. Cách `v10.0` và `v10.1` giải quyết các lỗ hổng cũ (tóm tắt cho Lead)

1. **Từ `v9.0` lên `v10.0` (`docs/overnight_upgrade/`):** Khắc phục 3 lỗi nghiêm trọng được xác minh trực tiếp trong mã nguồn cũ: (a) `14_voice_intent_repair.py` bỏ qua demo ở kịch bản `pick_and_place`; (b) `01_privacy_and_vnpt_adapter.py` fallback cục bộ âm thầm dưới nhãn live; (c) `13_skill_factory_engine.py` xuất cả rollout lỗi khi 0-pass.
2. **Từ `v10.0` lên `v10.1` (`docs/v10.1_upgrade/ISSUE_RESOLUTION_MATRIX.md`, 17 phát hiện `I1-I17`):**
   - **Đã khắc phục & kiểm thử (`VERIFIED` trong mô phỏng):** `I1` (raw_replay phớt lờ E-stop), `I2` (E-stop kẹt sau `STATE_V10.lock`), `I3` (benchmark thiên vị), `I4` (scorer bỏ sót tràn mép khay/lực tức thời), `I5` (kỹ năng `REJECTED` vẫn chạy & báo sai `act_mini_guided`), `I6` (ACT rò rỉ 100% validation windows), `I7` (thiếu khay đỏ tự đặt sang khay xanh), `I8` (tiêm lỗi trước khi gắp), `I9` (chỉ kiểm tra 1 câu trả lời cố định), `I11` (`torch` thiếu trong requirements & `/health` cứng), `I13` (băm SHA-256 bỏ qua bước giữa), `I14` (test quá lỏng), `I15` (sai số lượng tham số docstring `190.373`), `I16` (khay di chuyển đè lên khay xanh), `I17` (cảnh báo `QACC` vô danh & phục vụ ảnh cũ khi render lỗi).
   - **Hoàn thiện một phần (`PARTIAL`):** `I10` (đặc tả chung 32 quy tắc chạy Python BFS P1-P7 đạt và xuất UPPAAL XML đủ cờ trạng thái, nhưng **chưa có công cụ `verifyta` chính thức** nên rút tuyên bố tương đương).
   - **Đã lập hồ sơ chờ rà soát bên ngoài (`DOCUMENTED`):** `I12` (kiểm kê giấy phép GPLv2+/LGPLv3, chưa có file `LICENSE` gốc và tách bạch đóng góp Git `v9.0` vs `v10/v10.1`).

---

## PHẦN 4: KẾT QUẢ THỰC NGHIỆM `v10.1` & GIỚI HẠN TRUNG THỰC

### 4.0. Kết quả mới nhất (25/12/2026): dạy một chiều, chạy cả hai chiều, bị quấy & gói 3 món

Đây là bộ số dùng trong hồ sơ dự thi (`outputs/v10_1_benchmarks/{two_way,disturbed,talk_point,kit_prototype}_results.json` và `outputs/parcel_benchmarks/results.json`). Mỗi món được dạy một lần từ bàn vào khay đỏ, rồi chạy bàn → đỏ → xanh → đỏ ở 10 bố cục mới.

| Cấu hình (`two_way_results.json`) | Đặt đúng khay | Khoảng tin cậy 95% | Đúng và không va chạm mạnh (≤38 N) |
| :--- | :--- | :--- | :--- |
| Tay 7 bậc, biết trước vị trí (`5100-5109`) | **112/115** | 92,6–99,1% | **89/115** (77,4%) |
| Tay 6 bậc, biết trước vị trí (`5100-5109`) | **109/113** | 91,3–98,6% | **82/113** (72,6%) |
| Tay 7 bậc, nhìn bằng camera mô phỏng (`5200-5209`) | **109/115** | 89,1–97,6% | **85/115** (73,9%) |

| Thử nghiệm bổ sung ngày 25/12/2026 | Kết quả (`VERIFIED` mô phỏng) | Ghi chú trung thực |
| :--- | :--- | :--- |
| **Bị quấy giữa chừng (`disturbed_results.json`, 5 chế độ × 10)** | Biết vị trí: **44/50** (CI 76,2–94,4%, sạch **23/50**); Camera: **42/50** (CI 71,5–91,7%, sạch **16/50**) | Tăng từ `31/50` (`62%`) ngày 24/12 sau bản vá tốc độ mang & rút tay an toàn; mọi lượt dừng đều là `SAFE_STOP`. |
| **Nói & chỉ tay tại trạm (`talk_point_results.json`, tay dựng 3D)** | **92/120** trúng (**70/80** món, **22/40** khay), **28** không đọc được tay, **0** chọn nhầm; câu đôi `"Bỏ cái này vào đây"` **76/160** (84 không đọc được, 0 nhầm) | Sai số đầu ngón trên tờ A3 trung vị `6,1 mm` (p95 `24,6 mm`). Chưa thử với bàn tay, webcam và giọng nói thật. |
| **Bản thử CLI gói 3 món (`kit_prototype_results.json`, 25 bố cục)** | Đóng đủ 3 món vào hộp 22×14 cm: **24/25** (GT & camera, sạch 22/25 GT, 23/25 cam); trả ≤2 cm: **24/24** (GT), **18/24** (camera, tăng từ 7/24) | Chưa nối vào giao diện Studio; là phần nền cho MVP Vòng 2. |
| **Parcel Sorting (`outputs/parcel_benchmarks/results.json`)** | Held-out **420/420** (14 kịch bản × 30 seed `9101-9130`, CI 88,6–100,0%, `0` nguy hiểm, `0,0 N` va chạm khay/vật cản); validation **112/112**; chặn LLM khai gian & giữ kiện sau E-Stop **30/30** held-out (**38/38** tổng); ly K1 **≤14,4 N** (<18 N) | Đo lớp vật lý bằng bộ luật offline/kịch bản trên tọa độ MuJoCo (chưa dùng camera). Gemini thật (`gemini-3.5-flash-lite`): **5/5 HTTP 200** (`1,09-3,88s`), 2 câu lệnh thử (đo trước các bản vá code review). |

Trước khi đo, đội đã sửa ba lỗi: đánh rơi đồ do mang quá nhanh (`4/10 -> 11/11` khi giới hạn `0,35 m/s`), tay robot che camera (~1 cm), và nhìn sai góc xoay hộp cáp (`26,4° -> 0,2°`, nâng camera từ `68/82 -> 109/115`). Studio cũng đã biết hỏi lại khi câu lệnh trái bài đã dạy.

### 4.1. Lần đo trước đó (24/12/2026, một chiều, trước khi sửa ba lỗi trên)

*Mã lần chạy:* `run_id = v10_1_27e9317779` (`git_commit = 9362da57d73fead78d6fcb1844fa6ed61311d133`), `1208,7s` trên CPU, RAM đỉnh `80,8 MB`, **đối soát `480/480` dòng `traces.jsonl` (`0` sai lệch)**. Bộ seed mới tách biệt hoàn toàn với `v10.0` (`1000..3899`) và Codex (`4000..4399`).

| Hạng mục / Thí nghiệm | Kết quả chính (`VERIFIED`) | Chi tiết kỹ thuật & ý nghĩa |
| :--- | :--- | :--- |
| **Toàn bộ kiểm thử `pytest`** | **`268/268` theo hồ sơ hợp nhất** (`122` `v10.1/v9.0` + `146` `Parcel Sorting`) | `122` bài gồm `48` test từ 24/12 + `28` test lỗi sửa 25/12 + `46` test nói & chỉ tay; `146` bài Parcel gồm test ưu tiên VNPT AI #1 (26/12). Lưu ý: `test_v60` từng trượt trên Python 3.12 Windows (`docs/parcel_sorting/BLOCKERS.md`). |
| **ACT-mini (`190.373` tham số)** | `val_loss`: **`0,4119 -> 0,1785`** (`19,45s` CPU) | Tách nguyên episode: `6` train (`737` windows) / `2` val (`244` windows), **`zero_episode_overlap = true`**, SHA-256 checkpoint lưu trong `.pt` (`weights_only=True`). |
| **Exp A: Tổng quát hóa (`n=40`, `5100..5139`)** | Privileged `ordinary_success`: **`97,5%` (manual), `97,5%` (demo), `100,0%` (demo+ACT)**; Camera RGB-D (`1,42 mm`): **`92,5%-95,0%`**; `raw_replay_shielded`: **`7,5%`**. | Ở lần đo 24/12 chưa giới hạn tốc độ mang, `clean_completion` là **`2,5%-5,0%`**; sau bản vá `0,35 m/s` (mục 4.0), sạch hai chiều đạt **`72,6%-77,4%`**. McNemar `p = 1,000`. |
| **Exp B: Mục tiêu đối nghịch & xung đột** | Rõ ràng: **`40/40 (100,0%)`**; Xung đột/mơ hồ/thiếu khay/JSON lỗi/phiên cũ: **`24/24 (100,0%)` dừng an toàn** | **`0`** lần tự ý đổi khay đích (khắc phục triệt để `I7`, `I9`). |
| **Exp C: An toàn E-stop (`400` lượt)** | **`400/400`** dừng tại `ESTOP` (`100/100` trên cả 4 đường) | **`0` lệnh sau latch**, **`max_ticks_to_observe_estop = 0`**. (Chỉ kiểm chứng phần mềm trong mô phỏng). |
| **Formal BFS Checker (`formal_verifier.py`)** | **`P1-P7` đều `true`** | `32` quy tắc chung, `325` trạng thái, `814` chuyển tiếp, `12` chế độ, `unexercised_rules = []` (xem lưu ý CTL ở mục 4.2 & tệp `06`). |
| **Exp D: Phục hồi nhiễu (`n=50`, 24/12)** | `no_recovery`: **`0,0%`** (`69` va chạm); `no_memory` & `with_memory`: **`62,0%` (`31/50`) ordinary / `6,0%` clean** (`13` va chạm); `shuffled`: **`52,0%`** | Bản vá ngày 25/12 nâng lên **`44/50` GT / `42/50` camera** (mục 4.0). **Failure Memory chưa hơn phục hồi xác định** (`McNemar p = 1,000`). |
| **Exp E: 3 cold-start (`5601..5603`)** | **`3/3 VERIFIED`**, `ordinary_success = true`, `clean_completion = false`, **`refused_safely = true`** | Thiếu `tray_red` lập tức dừng (`ABSTAIN_MISSING_TARGET`, `0` lệnh). |
| **Nền tảng đa hình thái `v9.0` (lịch sử)** | `Bimanual 48-DOF` `22/30`, `Shadow-24` `18/20`, `DexArm-22` `20/20`, `PickPlaceCan` `5/5` | Giữ nguyên trong `tests/test_pipeline.py` để tham chiếu; không nhầm với kết quả Trạm VNPT `v10.1`. |

### 4.2. Bảng kết quả âm & hạng mục chưa kiểm chứng (`NEGATIVE_RESULTS.md`)

| Vấn đề / Hạng mục | Trạng thái | Tác động & hướng xử lý trung thực |
| :--- | :--- | :--- |
| **Xung lực va chạm tức thời (`peak_transient_force_n`)** | `VERIFIED` (cải thiện một phần) | Trước bản vá `0,35 m/s` (24/12), `clean_completion` chỉ đạt `2,5%-5,0%` (`p50 = 65,7-68,1 N`). Sau bản vá tốc độ mang (25/12), **sạch hai chiều đạt `89/115 (77,4%)`** (7-DOF GT), **`82/113 (72,6%)`** (6-DOF GT), **`85/115 (73,9%)`** (camera); tuy nhiên xung `>38 N` vẫn còn ở **`22/40` lượt gắp từ mặt bàn** (so với chỉ `4/75` lượt chuyển giữa hai khay) và nguồn 12V yếu nhất dưới camera (`25/29`). |
| **ACT & Failure Memory chưa vượt trội baseline cố định** | `VERIFIED` (kết quả âm) | Cả Exp A (`demo_plus_act` vs `manual_config`) lẫn Exp D (`with_memory` vs `no_memory`) đều có **`McNemar p = 1,000`**. Giá trị hiện tại là **làm rõ quy tắc an toàn, dừng khi nghi ngờ và khả năng kiểm toán**. |
| **`14` cảnh báo `QACC` trong Exp C & lưu ý UPPAAL CTL** | `VERIFIED` (kết quả âm) | Xảy ra trên stderr khi ngắt đột ngột 400 thử nghiệm E-stop (Exp A/D ghi nhận `0` cảnh báo). Kiểm toán 25/12 cũng phát hiện 2 truy vấn CTL xuất ra UPPAAL (`EXECUTE`/`RECOVER and estop`) mâu thuẫn với self-loop `env_estop_raise` — cần sửa trước khi chạy `verifyta`. |
| **API VNPT AI live & `VNPTBrain` của Parcel Sorting** | `UNVERIFIED` | Chưa cấu hình `VNPT_API_BASE_URL`, `VNPT_API_KEY`, `VNPT_TOKEN_ID`, `VNPT_TOKEN_KEY`, `VNPT_SMARTVOICE_URL`, `VNPT_SMARTVOICE_TTS_URL`. Trạm `v10.1` mới kiểm thử `LOCAL_HEURISTIC` và `httpx.MockTransport`; ở Parcel Sorting, **`VNPTBrain` chưa có bài mock test riêng** (chỉ SmartVoice `/transcribe` có mock test). |
| **Giới hạn Parcel Sorting (25/12)** | `VERIFIED` / `UNVERIFIED` | Chưa có camera nhận dạng (đọc tọa độ mô phỏng), Gemini thật (`gemini-3.5-flash-lite`) mới thử 2 câu lệnh (`5/5` HTTP 200 trước các bản vá review; `gemini-2.5-flash` trả 404), Docker thiếu gói font cho `textures.py`, `~1,35 GB RAM` không vừa Render Free 512 MB. |
| **Nghiên cứu thao tác người dùng (`Exp F` / 5 người × 2 gói)** | `UNVERIFIED` | Chưa thực hiện. Chỉ đo bước gọi API giả lập (`manual=2`, `demo+vi=3`). **Không tuyên bố tiết kiệm nhân công.** |
| **UPPAAL `verifyta`, Build Docker sạch, B2, Robot thật (C1)** | `UNVERIFIED` / `PROPOSED` | Chưa cài `verifyta` (`WITHDRAWN_VERIFYTA_UNAVAILABLE`), chưa build Docker sạch, chưa xử lý ánh sáng/vật nhiễu (B2), chưa thử robot vật lý (C1). |

---

## PHẦN 5: BẢN ĐỒ TOÀN BỘ THƯ MỤC, TỆP TIN & KIỂM KÊ GIẤY PHÉP (`I12`)

### 5.1. Thư mục gốc (`<thư mục gốc dự án>`)

| Tên tệp | Vai trò | Ghi chú |
| :--- | :--- | :--- |
| `HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md` | Cẩm nang bàn giao A-Z (`v10.1`) | Nguồn Markdown sinh ra `team_docs/05_Cam_Nang_Ban_Giao_Du_An_A_Den_Z_Cho_Lead.docx`. |
| `README.md`, `CHANGELOG.md` | Trang bìa kho code & nhật ký phiên bản | `README.md` và `CHANGELOG.md` đã gộp cả `v10.1` lẫn mục **Parcel Sorting** (25/12/2026). |
| `V_MIMIC_DEMO_GUIDE.md`, `V_MIMIC_STUDIO_REPORT.md`, `V_MIMIC_PARCEL_BENCHMARK.md` | Ba tài liệu của Parcel Sorting | Cách demo, cách hoạt động, số đo. Hồ sơ kỹ thuật và bàn giao nằm ở `docs/parcel_sorting/`. |
| `01`..`06_*.md` | Tài liệu nghiên cứu nền | Thể lệ, benchmark quốc tế, thị trường TAM-SAM-SOM, kiến trúc gốc, lộ trình & mã nguồn mở. |
| `Dockerfile`, `render.yaml`, `vercel.json` | Đóng gói triển khai | `Dockerfile` đã cập nhật cài `src/requirements-v10-cpu.txt` (chưa build Docker sạch cục bộ). |
| `start_public_studio.bat`, `launch_public_studio.ps1`, `deploy_colab_live_studio.ipynb`, `DEPLOY_FREE_CLOUD.md` | Tiện ích mở rộng & Cloud 0 USD | Dùng cho trình diễn live Studio qua Cloudflare Tunnel / Colab / Render. |
| `.env.example`, `.gitignore` | Cấu hình biến môi trường & lọc Git | Không lưu khóa thật; `.gitignore` đã bỏ qua log runtime MuJoCo và vault sinh tự động. |

### 5.2. `docs/v10.1_upgrade/` (16 tệp - Nguồn sự thật `v10.1`) & `docs/overnight_upgrade/` (13 tệp - `v10.0`)

| Thư mục / Tệp chính | Nội dung |
| :--- | :--- |
| `docs/v10.1_upgrade/FINAL_REPORT.md` & `HANDOFF.md` | Báo cáo tổng kết song ngữ, lệnh khởi chạy, kế hoạch rollback (`git checkout feat/v10-physical-ai-upgrade`). |
| `docs/v10.1_upgrade/BENCHMARK_RESULTS.md` & `BASELINE_COMPARISON.md` | Số liệu `v10_1_27e9317779` và so sánh trung thực với `v10.0` đóng băng. |
| `docs/v10.1_upgrade/ISSUE_RESOLUTION_MATRIX.md` & `AUDIT_RESPONSE.md` | Phản hồi tái hiện và trạng thái xử lý đủ 17 phát hiện kiểm toán `I1-I17`. |
| `docs/v10.1_upgrade/SAFETY_VERIFICATION.md` & `NEGATIVE_RESULTS.md` | Báo cáo E-stop `400/400`, BFS `P1-P7`, và công bố đầy đủ kết quả âm. |
| `docs/v10.1_upgrade/COMPETITION_PROPOSAL_VI.md` & `COMPETITION_PROPOSAL_EN.md` | Đề xuất kỹ thuật song ngữ `v10.1` kèm kiểm kê giấy phép `I12`. |
| `docs/v10.1_upgrade/DEMO_GUIDE.md` & `VNPT_INTEGRATION_STATUS.md` | Kịch bản trình diễn 5 phút cho Giám khảo và trạng thái tích hợp VNPT AI. |
| `docs/v10.1_upgrade/MASTER_PLAN.md`, `PROGRESS.md`, `formal_supervisor_uppaal.xml`, `formal_supervisor_uppaal.q` | Kế hoạch, tiến độ và tệp mô hình hình thức UPPAAL xuất từ cùng đặc tả 32 quy tắc. |
| `docs/overnight_upgrade/` (13 tệp) | Lưu trữ đầy đủ hồ sơ kiểm toán nền `v9.0` và kết quả nâng cấp `v10.0`. |

### 5.3. `team_docs/`, `proposal_round1/` & `web_showcase/` (đều theo `v10.1`)

| Thư mục / Tệp | Trạng thái & cách sử dụng |
| :--- | :--- |
| `team_docs/01_Thu_Moi_GVHD_VNPT_AI_2026.docx` | **`v10.1` (thuần trắng đen, 1 trang A4)** - Lead điền tên GVHD/đội và gửi mời. |
| `team_docs/02_Tong_Quan_Du_An_Cho_Thanh_Vien.docx` | **`v10.1` (thuần trắng đen)** - Tài liệu thống nhất nhận thức cho cả nhóm. |
| `team_docs/03_Phan_Cong_Cong_Viec_Va_Lich_Trinh_Team.docx` | **`v10.1` (thuần trắng đen)** - Phân công 4 vai trò, lịch trình và lệnh PowerShell cổng `7860`. |
| `team_docs/04_Nhat_Ky_Cap_Nhat_Du_An.docx` | **`25/12/2026` (thuần trắng đen)** - Nhật ký phiên bản `v0.1` -> `v10.1` (25/12) + `Parcel Sorting` và checklist trước nộp. |
| `team_docs/05_Cam_Nang_Ban_Giao_Du_An_A_Den_Z_Cho_Lead.docx` | **`25/12/2026` (thuần trắng đen)** - Bản Word của chính Cẩm nang A-Z này. |
| `team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md` | **Mới 25/12/2026** - Đối chiếu toàn bộ docs vs code/outputs, danh sách xung đột code P0-P3 và bảng chấm điểm theo thang VNPT AI (Vòng 1 & Vòng 2). |
| `team_docs/zalo_update_message.txt` | **`25/12/2026`** - Tin nhắn hợp nhất copy-paste thẳng vào nhóm Zalo đội. |
| `proposal_round1/` | Hồ sơ dự thi **Vòng 1 đã đồng bộ 25/12/2026** (không còn đóng băng `v9.0`): `Proposal_V-Mimic_Studio_VNPT_AI_2026.docx` (song ngữ), `Slide_V-Mimic_Studio_VNPT_AI_2026.pptx` (12 slide), **`V-Mimic_Round1_Pitch_Demo.mp4`** (~3m08s, video chính Full HD), `V-Mimic_Station_Demo.mp4` (36s có thuyết minh), `V-Mimic_Full_Demo.mp4` (5m26s dự phòng), `slide_outline_and_script.md`, `survey_validation_questions.md`, `CHECKLIST_NOP_BAI_VONG_1.md`. Chạy `src/finalize_submission.py` để điền chỗ trống và tạo `qr_showcase_bw.png`. Video cũ `V-Mimic_PoC_Highlight.mp4` thuộc `v9.0`, không nộp làm video chính. |
| `web_showcase/` | Trang giới thiệu Vòng 1 hợp nhất (`index.html`, nền sáng độc lập không nạp `data.js`); trang cũ `v9.0` giữ ở `research_v9.html`. Dùng được với Vercel/Netlify Drop/GitHub Pages. |

### 5.4. `src/` (mã nguồn), `tests/` (12 tệp, 268 bài) & `outputs/`

| Nhóm thư mục / mô-đun | Chức năng chính |
| :--- | :--- |
| `src/01`..`15_*.py` | Pipeline nền `v9.0` (Privacy/VNPT Adapter `01` đã nâng cấp per-call audit, Skill Factory `13` có quarantine gate, Shadow Hand `10-12`, Voice Repair `14`, Experience Vault `15`). |
| `src/vmimic_v10/` (22 mô-đun + `__init__.py` = 23 tệp) | Trọn bộ lõi `v10.1`: `vnpt_station_env.py`, `perception.py`, `object_centric_skill.py`, `neural_policy.py`, `safety_monitor.py`, `recovery_bt.py`, `formal_verifier.py`, `goal_teaching.py`, `active_clarifier.py`, `verified_vault.py`, `failure_memory.py`, `evaluator.py`, `studio_v10_router.py`, `benchmark_suite.py`, `benchmark_v10_1.py`. Thêm ngày 25/12: `pointing.py` (nhận tay chỉ), `station_commands.py` và `station_command_routes.py` (hiểu và chạy lệnh nói, chỉ tay), cùng các tệp đo `benchmark_two_way.py`, `benchmark_disturbed.py`, `benchmark_kit_prototype.py`, `benchmark_talk_point.py`. |
| `src/parcel_sorting/` (15 mô-đun + `__init__.py` = 16 tệp) | Toàn bộ chế độ Parcel Sorting (25/12/2026; 26/12 đặt **VNPT AI ưu tiên #1** ở chế độ `auto`). Tham số tự chỉnh được gom trong `config.py`. Giao diện: `src/studio_ui/parcel.html`, `parcel.js`. |
| `src/studio_server.py` & `src/studio_ui/` | FastAPI 4 tab (`Lab 5 Ngón (R&D)`, `Thư viện Simulation`, `Báo cáo & Benchmarks`, **`Trạm VNPT (Lõi v10.1)`**) + link **`Điều phối Đa kiện · Khiên Vật Lý`** (`/static/parcel.html`); `/health` trả thật `v10_ready`, `v10_engine_version: "10.1.0"` và `parcel_ready`. |
| `src/export_team_and_advisor_docs.py` & `src/export_proposal_docx.py` | Công cụ xuất Word thuần trắng đen (tách riêng: chạy `export_team_and_advisor_docs.py` xuất đúng `team_docs/01..05` mà **không** chạm `proposal_round1/`). |
| `src/requirements-v10-cpu.txt` | Danh sách phụ thuộc đầy đủ chạy `v10.1` + `Parcel Sorting` trên CPU (gồm `-r requirements.txt` và PyTorch CPU; **không** chỉ cài riêng `src/requirements.txt` vì thiếu `torch` sẽ làm tắt toàn bộ `/api/v10/*`). |
| `tests/` (12 tệp = 268 bài pytest) | `11` tệp `v10.1/v9.0` (**`122` bài**: `test_pipeline.py` [21], `test_v10_*.py` [12], 3 tệp kiểm toán `test_v10_1_*` [15], `test_v10_1_station_fixes.py` [28], `test_v10_1_talk_and_point.py` [46]) + `tests/test_parcel_pipeline.py` (**`146` bài**, gồm test ưu tiên VNPT AI #1). Lưu ý: trên máy Python 3.12 Windows có 1 bài cũ `test_v60` trượt (`docs/parcel_sorting/BLOCKERS.md`). |
| `outputs/parcel_benchmarks/` | Dữ liệu kiểm chứng Parcel Sorting (`532` lượt, held-out `420/420`, khớp SHA-256 `manifest.json`, kèm `live_gemini_smoke.json` và `round1_results.json`). |
| `outputs/v10_1_benchmarks/` | Dữ liệu kiểm chứng `v10.1`: bản 24/12 (`benchmark_v10_1_results.json`, `traces.jsonl` 480 dòng, `vnpt_modem_act_mini_v10_1.pt`) và bộ 25/12 (`two_way_results.json`, `two_way_trials.jsonl`, `disturbed_results.json`, `kit_prototype_results.json`, `talk_point_results.json`). |
| `outputs/v10_benchmarks/` | **Thư mục đóng băng `v10.0`** - tuyệt đối giữ nguyên để đối chiếu. |

### 5.5. Kiểm kê giấy phép & quyền sở hữu trí tuệ (`I12` - Cần rà soát trước khi công bố/thương mại)

| Thành phần | Giấy phép quan sát | Hành động cần thiết |
| :--- | :--- | :--- |
| Thư mục gốc kho mã | **Chưa có file `LICENSE`** | Chủ sở hữu dự án quyết định giấy phép trước khi phân phối lại. |
| `assets/shadow_hand/LICENSE` | Apache-2.0 | Ghi công theo điều khoản Apache-2.0. |
| `mujoco 3.3.7`, `mediapipe 0.10.21`, `opencv-python`, `torch 2.14.1+cpu` | Apache-2.0 (torch kèm BSD/BSL thành phần) | Tuân thủ thông báo bản quyền khi đóng gói. |
| `robosuite 1.5.2` (model Franka Panda cho Parcel Sorting) | MIT | Kèm thông báo bản quyền khi đóng gói. |
| `fastapi`, `pydantic`, `pytest` | MIT | Phù hợp cho cả nghiên cứu lẫn thương mại. |
| `quadprog 0.1.13` (trong `.venv`) | **GPLv2+** | **Rà soát pháp lý bắt buộc** trước khi đóng gói thương mại / phân phối nhị phân. |
| `qpsolvers 4.14.0`, `pynput 1.8.2` (trong `.venv`) | **LGPLv3** | **Rà soát pháp lý bắt buộc** nếu liên kết tĩnh hoặc phân phối lại. |
| Nguồn đóng góp Git | Tách bạch `8eb66bfc` (`v10.0`) vs `feat/v10.1-audit-driven-upgrade` | Xác nhận điều lệ dự thi với BTC về mã nền `v9.0` và phần làm mới trong cuộc thi. |

---

## PHẦN 6: TỪ ĐIỂN THUẬT NGỮ A-Z (`v10.1`)

| Thuật ngữ | Nghĩa dễ hiểu bằng ngôn ngữ đời thường |
| :--- | :--- |
| **1. Physical AI** | Trí tuệ nhân tạo hiểu quy luật vật lý (trọng lực, ma sát, va chạm) để điều khiển robot thao tác với vật thể thực hoặc mô phỏng. |
| **2. Mode Transparency (`LIVE_VNPT` / `LOCAL_HEURISTIC` / `MOCK_CONTRACT`)** | Nhãn bắt buộc cho mỗi lệnh gọi AI tiếng Việt để phân biệt rõ đang dùng API thật, quy tắc cục bộ hay dữ liệu giả lập kiểm thử. |
| **3. `fallback_triggered` & `schema_valid`** | Hai cờ kiểm toán cho biết lệnh gọi API có bị rơi về chế độ dự phòng không và cấu trúc JSON trả về có hợp lệ không. |
| **4. Object-Centric Skill** | Cách lưu kỹ năng theo vị trí tương đối với vật thể và khay đích thay vì tọa độ cố định, kèm mã băm SHA-256 toàn bộ quỹ đạo. |
| **5. `SafeExecutionBoundary`** | Cổng điều khiển duy nhất bắt buộc mọi chuyển động (kể cả replay lại hay rút tay về) phải đi qua lớp kiểm tra an toàn. |
| **6. Lock-Free E-Stop** | Chốt dừng khẩn cấp dùng tín hiệu `threading.Event` tách khỏi khóa thực thi, nên bấm dừng vẫn ăn ngay lập tức kể cả khi robot đang bận. |
| **7. Zero Silent Substitution (`ABSTAIN_*`)** | Quy tắc dừng an toàn (`0` lệnh) khi thiếu khay đích hoặc câu lệnh mâu thuẫn, tuyệt đối không lén đặt sang khay khác. |
| **8. Verified Skill Vault & HTTP `409`** | Kho kỹ năng kiểm tra mã băm SHA-256 bất biến; từ chối chạy bằng lỗi HTTP `409` nếu kỹ năng bị sửa quy tắc, sai checkpoint hoặc chưa đạt chuẩn. |
| **9. `ordinary_success` vs. `clean_completion`** | *Ordinary*: đặt đúng khay đích. *Clean*: đặt đúng khay VÀ không vượt bất kỳ giới hạn an toàn hay xung lực va chạm tức thời `38 N` nào. |
| **10. `peak_transient_force_n`** | Giá trị lực va chạm đỉnh không làm mượt ở từng bước mô phỏng con, giúp phơi bày xung va chạm cứng mà trung bình trượt có thể che giấu. |
| **11. Episode-Level Split (`zero_episode_overlap`)** | Cách chia tập học và tập kiểm tra theo nguyên từng lần làm mẫu (episode) để không bị rò rỉ dữ liệu trùng lặp. |
| **12. Formal Verification (BFS & UPPAAL)** | Phương pháp kiểm tra toán học vét cạn mọi trạng thái giám sát có thể xảy ra (325 trạng thái, P1-P7); bản XML UPPAAL đã xuất nhưng chưa chạy `verifyta`. |
| **13. `McNemar p-value`** | Kiểm định thống kê cặp để biết hai phương pháp trên cùng bộ đề có thực sự khác biệt không (`p = 1,000` nghĩa là chưa thấy khác biệt). |
| **14. `QACC` Warning** | Cảnh báo mất ổn định gia tốc khớp số học của MuJoCo khi mô phỏng bị va chạm hoặc dừng quá gắt. |
| **15. `X-Frame-Seq` & `X-Frame-Stale`** | Thông tin đính kèm ảnh camera Studio giúp giao diện biết ảnh đang mới hay đã bị cũ khi luồng render gặp lỗi. |
| **16. `VERIFIED` / `INFERRED` / `UNVERIFIED` / `PROPOSED`** | 4 nhãn kỷ luật bằng chứng: đã đo trực tiếp / suy luận hợp lý / chưa thử nghiệm ngoài thực tế / đề xuất tương lai. |
| **17. LeRobotDataset v2.1** | Chuẩn định dạng dữ liệu robot mở của Hugging Face (`Parquet + MP4 + JSON`). |
| **18. Cross-Embodiment** | Khả năng dùng cùng một quy tắc/kỹ năng cho nhiều kiểu cánh tay robot khác nhau. |

---

## PHẦN 7: SỔ TAY ĐIỀU HÀNH, DEMO 5 PHÚT & 8 CÂU HỎI PHẢN BIỆN

### 7.1. Quy tắc làm việc với 3 vai trò kỹ thuật

1. **Kỹ sư AI & VNPT API:** Giữ trung thực nhãn `LOCAL_HEURISTIC` khi chưa có khóa BTC; ngay khi nhận khóa ngày 29/12 thì cấu hình `.env` (`VNPT_API_BASE_URL`, `VNPT_API_KEY`, `VNPT_TOKEN_ID`, `VNPT_TOKEN_KEY`, `VNPT_SMARTVOICE_URL`, `VNPT_SMARTVOICE_TTS_URL` — không commit) và đo thực tế độ trễ/độ chính xác, bổ sung mock test cho `VNPTBrain`.
2. **Kỹ sư Mô phỏng & Robotics:** Giữ cho cả **`268` bài `pytest`** (`122` `v10.1/v9.0` + `146` `Parcel Sorting`) đều đạt, kiểm tra lỗi `test_v60` trên Python 3.12, xử lý các xung đột code P0/P1 trong `team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md`, giảm xung va chạm gắp mặt bàn (`22/40 > 38 N`) và cài UPPAAL `verifyta`.
3. **Phụ trách UI/UX & Hồ sơ:** Thuần thục kịch bản demo bên dưới; chạy `src/finalize_submission.py` để điền tên đội/MSSV/website + tạo mã QR trước hạn nộp 26/12; kiểm tra không còn `[ĐIỀN` hay `[Họ tên`.

### 7.2. Kịch bản trình diễn 5 phút cho Ban Giám khảo (`docs/v10.1_upgrade/DEMO_GUIDE.md` & `V_MIMIC_DEMO_GUIDE.md`)

1. Khởi chạy máy chủ thống nhất bằng lệnh `.\.venv\Scripts\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 8000` (lưu ý `Dockerfile` mặc định cổng `7860`), mở trình duyệt vào tab **`Trạm VNPT (Lõi v10.1)`** (kiểm tra `/health` trả `v10_ready: true`, `v10_engine_version: "10.1.0"`, `parcel_ready: true`).
2. **Reset với seed công khai** (`scenario = nominal`, `seed = 3001`, `obs = RGB_CAMERA_PERCEPTION`): chỉ rõ ảnh camera RGB-D và bộ đếm `#seq`.
3. **Dạy quy tắc phân loại** (`vnpt_modem` -> `tray_red`, `"Đặt modem Wi-Fi VNPT vào khay đỏ bên trái nhẹ tay"`): chỉ rõ badge **`VNPT AI · LOCAL`** (không giả mạo live) và trạng thái `VERIFIED` sau kiểm định.
4. **Đổi việc bằng lời nói & chỉ tay / đảo khay:** Gõ hoặc nói *"Từ nay luôn đặt vào khay xanh"* (hoặc thử chỉ tay trên tấm lót A3 nếu có webcam) -> hệ thống hỏi lại và chặn chạy cho tới khi xác nhận.
5. **Dừng an toàn khi xung đột/thiếu khay:** Thử `"khay đỏ hoặc khay xanh"` hoặc làm mất khay đỏ -> robot dừng an toàn (`0` lệnh), tuyệt đối không đặt sang khay xanh.
6. **Dừng khẩn cấp E-stop:** Bấm **Emergency Stop** giữa lúc đang chạy -> dừng ngay lập tức; muốn chạy tiếp phải bấm **Clear E-Stop** rõ ràng.
7. **Mở rộng kho bưu kiện (`http://127.0.0.1:8000/static/parcel.html`):** Nói/gõ *"Đưa K3 qua khay B trước, rồi chuyển sang khay A"* để cho thấy Physics Gate chấm từng chặng và E-Stop độc lập LLM. Nhắc rõ cả hai đều là kiểm chứng phần mềm trong mô phỏng.

### 7.3. 8 câu hỏi phản biện hóc búa nhất & cách trả lời thuyết phục

1. **Giám khảo hỏi:** *"Tại sao xung lực va chạm tức thời (`> 38 N`) vẫn còn và trước đây `clean_completion` rất thấp?"*
   **Cách trả lời:** Vì ở `v10.1` chúng em cố ý tháo bỏ phép làm mượt 3 bước của `v10.0` và bật đo lực đỉnh từng bước con `peak_transient_force_n`. Ở lần đo 24/12 trước khi giới hạn tốc độ mang, `clean_completion` chỉ đạt `2,5%-5,0%` (`p50 = 65,7-68,1 N`). Sau khi giới hạn tốc độ mang `0,35 m/s` (25/12), **tỷ lệ sạch hai chiều đã tăng lên `89/115 (77,4%)`** (7-DOF GT), `82/113 (72,6%)` (6-DOF GT) và `85/115 (73,9%)` (camera) — song chúng em vẫn công bố thẳng rằng xung `> 38 N` còn ở **`22/40` lượt gắp từ mặt bàn** (chỉ `4/75` lượt chuyển giữa hai khay) để làm tiếp xúc mềm hơn ở Vòng 2.
2. **Giám khảo hỏi:** *"ACT-mini và Failure Memory có thực sự tốt hơn bộ lập kế hoạch viết tay không?"*
   **Cách trả lời:** Trả lời thẳng: **chưa**. Trên một mục tiêu cố định có quan sát ngang nhau (`n=40` và `n=50`), kiểm định McNemar đều cho `p = 1,000`. Giá trị kỹ thuật thực sự đã kiểm chứng của `v10.1` nằm ở cơ chế làm rõ quy tắc đối nghịch (`40/40`), dừng an toàn khi xung đột/thiếu khay (`24/24`, `0` tự đổi khay), cổng kiểm định bất biến HTTP `409` và E-stop không khóa (`400/400`).
3. **Giám khảo hỏi:** *"Nhóm có đang giả lập API VNPT AI không?"*
   **Cách trả lời:** Chúng em **không giả vờ live**. Môi trường hiện chưa có khóa tenant BTC nên giao diện và JSON gắn nhãn rõ `LOCAL_HEURISTIC` theo từng request (kèm cờ `fallback_triggered`), và hợp đồng HTTP được kiểm thử tách biệt qua `httpx.MockTransport` (`MOCK_CONTRACT`). Riêng Parcel Sorting có thử gọi thật `gemini-3.5-flash-lite` (`5/5` HTTP 200, 2 câu lệnh) và ghi rõ huy hiệu.
4. **Giám khảo hỏi:** *"Kiểm chứng an toàn `400/400` và BFS `P1-P7` có nghĩa là robot thật đã an toàn tuyệt đối?"*
   **Cách trả lời:** **Không**. Đây chỉ là kiểm chứng điều khiển giám sát bằng phần mềm trong mô phỏng CPU; công cụ UPPAAL `verifyta` chính thức chưa cài trên máy (và kiểm toán 25/12 ghi nhận 2 câu truy vấn CTL cần đồng bộ lại với `env_estop_raise`), Exp C ghi nhận `14` cảnh báo `QACC`. Khi ra phần cứng thật bắt buộc phải có cảm biến mô-men, rèm sáng, phanh hãm và rơ-le an toàn độc lập.
5. **Giám khảo hỏi:** *"Tại sao chưa khẳng định giúp doanh nghiệp tiết kiệm bao nhiêu giờ công?"*
   **Cách trả lời:** Vì nghiên cứu thao tác người dùng (và khảo sát nhân viên VNPT theo `survey_validation_questions.md`) vẫn đang ở trạng thái `UNVERIFIED`. Đội chỉ báo cáo bước gọi API giả lập (`manual=2`, `demo+vi=3`) và ghi rõ điểm hòa vốn `~131 bộ/ngày` chỉ là giả định minh họa.
6. **Giám khảo hỏi:** *"Mã nguồn có vấn đề gì về bản quyền thư viện mở hay phần code làm trước cuộc thi?"*
   **Cách trả lời:** Đội đã lập bảng kiểm kê minh bạch (`I12`): hiện chưa có file `LICENSE` ở thư mục gốc; `shadow_hand` là Apache-2.0; `.venv` có chứa `quadprog` (GPLv2+), `qpsolvers`/`pynput` (LGPLv3) cần thay/rà soát pháp lý trước khi thương mại hóa; và lịch sử Git tách bạch nền `v9.0` với đóng góp `v10/v10.1/Parcel Sorting`.
7. **Giám khảo hỏi:** *"Tại sao trong kho mã vẫn còn số liệu `v9.0` và `Parcel Sorting`?"*
   **Cách trả lời:** `v10.1` (quầy thiết bị VNPT) là trục dự thi chính; `Parcel Sorting` chứng minh cùng cổng an toàn ngoài LLM mở rộng thẳng sang kho bưu kiện (`4,2 tỷ bưu gửi/năm`); `v9.0` là nghiên cứu nền bàn tay 5 ngón & Kho Tọa độ Vàng. Cả ba bộ số đều đo và báo cáo tách bạch.
8. **Giám khảo hỏi:** *"Bước tiếp theo ngay sau Vòng 1 là gì?"*
   **Cách trả lời:** 5 ưu tiên theo đúng thứ tự: (1) cắm API Key VNPT AI thật ngày 29/12 (`VNPT_API_BASE_URL`, `SmartVoice`, `V Swift`, `V Flash`, `SmartVision`) và bổ sung mock test cho `VNPTBrain`; (2) hoàn thiện MVP Vòng 2 **tạo gói 3 món bằng nói và chỉ tay** trong Studio + thử nghiệm 5 người × 2 gói (`≥90%`, `<3s`); (3) sửa các xung đột code P0/P1 đã lập biên bản (`fonts` Docker, `v10_station.js` double-bind, `styles.css`, `/api/files/` traversal/500, `parcel.js` tooltip, UPPAAL CTL, `VNPTAIAdapter` live kwargs); (4) làm mềm ngàm kẹp cho `22/40` lượt gắp mặt bàn & build Docker sạch; (5) thay `quadprog` (GPLv2+) trước khi thương mại hóa.

### 7.4. Ba câu hỏi dễ gặp về Parcel Sorting

1. **Giám khảo hỏi:** *"Để LLM điều khiển robot thì có nguy hiểm không?"*
   **Cách trả lời:** LLM chỉ được đề nghị. Mỗi bước phải qua lớp kiểm tra vật lý trước khi robot nhúc nhích, và nút dừng khẩn không đi qua LLM. Đây là an toàn phần mềm trong mô phỏng, chưa phải chứng nhận cho robot thật.
2. **Giám khảo hỏi:** *"Đây là Gemini thật hay kịch bản dựng sẵn?"*
   **Cách trả lời:** Huy hiệu góc phải ghi tên bộ não đang quyết định, nhật ký ghi từng lần gọi. Benchmark chạy bằng bộ luật offline để lặp lại được. Gemini thật mới chạy thử vài lệnh, xem mục Gemini trong tài liệu benchmark.
3. **Giám khảo hỏi:** *"Robot nhìn thấy hàng bằng camera à?"*
   **Cách trả lời:** Chưa. Ở chế độ này robot đọc vị trí hàng từ mô phỏng. Phần nhận dạng bằng camera RGB-D nằm ở trạm `v10.1` và chưa nối sang.

---

*Chúc Trưởng nhóm và toàn đội V-Mimic Studio giữ vững kỷ luật trung thực kỹ thuật, hoàn tất hồ sơ sạch đẹp trước hạn 26/12/2026 và tự tin chinh phục Hội đồng Giám khảo!*
