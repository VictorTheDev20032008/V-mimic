# V-Mimic v10.1 — Đề xuất Kỹ thuật (VNPT AI Hackathon 2026 · The Dreamer · Problem 05)

> **Bản cũ (24/12/2026).** Hồ sơ dự thi hiện hành là [proposal_v_mimic_full.md](../../proposal_round1/proposal_v_mimic_full.md). Số đo mới nằm ở đầu [BENCHMARK_RESULTS.md](./BENCHMARK_RESULTS.md).

## 1. Tóm tắt điều hành
**V-Mimic v10.1** là nguyên mẫu mô phỏng Physical AI cho bài toán **sắp xếp & chuẩn bị bộ thiết bị Internet tại điểm giao dịch VNPT** (modem Wi-Fi, nguồn 12V, hộp cáp, SIM) dưới các **quy tắc phân loại thay đổi**.

Phiên bản v10.1 được nâng cấp trực tiếp từ kết quả kiểm toán độc lập Codex (`V-Mimic-audit.zip`, 17 phát hiện `I1`–`I17`). Thay vì phóng đại tỷ lệ thành công, v10.1 tập trung vào độ tin cậy kỹ thuật:
- **Dừng khẩn cấp (E-stop) độc lập không bị khóa (lock-free)**: `400/400` thử nghiệm ngẫu nhiên trên 4 đường điều khiển đạt `0` lệnh sau latch và phản hồi trong `0` tick mô phỏng.
- **Cổng kiểm định bundle kỹ năng bất biến**: chặn HTTP `409` mọi kỹ năng `REJECTED`, `DEPRECATED`, `EXPERIMENTAL` hoặc bị sửa quy tắc/checkpoint chưa kiểm định lại.
- **Không tự ý đổi khay đích (zero silent substitution)**: `40/40` bố cục đối nghịch rõ ràng đạt `100%` suy luận mục tiêu đúng; `24/24` tình huống xung đột/mơ hồ/thiếu khay/JSON lỗi/phiên cũ đều **dừng an toàn trước khi chuyển động**.
- **Đánh giá độc lập & trung thực**: tách bạch `ordinary_success`, `clean_completion`, `unsafe_execution`, `wrong_target_placement`, `abstention`, và `invalid_physics_trial`, đối soát `480/480` dòng JSONL (`0` sai lệch).

## 2. Kiến trúc hệ thống & phạm vi an toàn
1. **Lớp Ngôn ngữ tiếng Việt (`VNPTAIAdapter`)**: ghi nhãn rõ `LIVE_VNPT` | `LOCAL_HEURISTIC` | `MOCK_CONTRACT` theo **từng request** (kèm `fallback_triggered`, `schema_valid`). Không bao giờ điều khiển động cơ tần số cao bằng LLM.
2. **Lớp Dạy mục tiêu & Giải quyết mơ hồ (`goal_teaching.py`, `active_clarifier.py`)**: hỗ trợ 3 chế độ so sánh công bằng (`manual_config`, `demo_derived`, `demo_plus_vi_confirm`), phát hiện xung đột mẫu-vs-ngôn ngữ, câu phủ định/mâu thuẫn, thiếu khay đích, phiên cũ.
3. **Lớp Thực thi & An toàn thống nhất (`SafeExecutionBoundary`, `RuntimeSafetyMonitor`, `recovery_bt.py`)**: mọi lệnh (`object_centric`, `act_mini_guided`, `raw_replay`, retreat, settle, teacher demo) đi qua một cổng kiểm soát duy nhất.
4. **Học bắt chước nhẹ (`ObjectCentricACTPolicy`, 190,373 tham số CPU)**: chia train/val theo **nguyên episode** (`6` train / `2` val, `0%` rò rỉ), lưu SHA-256 & provenance trong `.pt` (`weights_only=True`).
5. **Kiểm chứng hình thức (Formal Verification)**: đặc tả chung 32 quy tắc sinh đồng thời bộ kiểm tra Python BFS (`325` trạng thái, `814` chuyển tiếp, **P1–P7 đạt**) và tệp UPPAAL XML. *Lưu ý*: chưa chạy `verifyta` chính thức do chưa cài trên máy; không tuyên bố chứng nhận an toàn vật lý.

## 3. Kết quả kiểm chứng hiện tại & giới hạn trung thực
- **Đặt đúng khay (ordinary_success, `n=40` seed mới `5100..5139`)**: `manual_config = 97.5%`, `demo_derived = 97.5%`, `demo_plus_act = 100.0%` (privileged) và `92.5%–95.0%` (camera RGB-D, sai số định vị `1.42 mm`).
- **Kết quả âm cần công bố thẳng thắn**:
  - `clean_completion` giảm còn `2.5%–5.0%` do cảm biến mới không làm mượt (`peak_transient_force_n`) bắt được xung va chạm tiếp xúc cứng tức thời (`p50 = 65.7–68.1 N > 38 N`).
  - **Chưa chứng minh** ACT hay Failure Memory vượt trội bộ lập kế hoạch cấu hình tay trên một mục tiêu cố định (`McNemar p = 1.0`).
  - **Chưa thử nghiệm** API VNPT live (chưa có khóa tenant BTC), **chưa chạy** nghiên cứu thao tác người dùng (`5 người x 8 đổi quy tắc`) nên **không tuyên bố** tiết kiệm chi phí nhân công.

## 4. Kiểm kê giấy phép, quyền sở hữu & bảo mật (`I12`)
- **Chưa có file `LICENSE` ở thư mục gốc** — cần chủ sở hữu dự án xác nhận điều khoản trước khi công bố/phân phối lại.
- Tài sản & thư viện chính quan sát trong môi trường kiểm thử:
  - `assets/shadow_hand/LICENSE`: **Apache-2.0**
  - `mujoco 3.3.7`, `mediapipe 0.10.21`, `opencv-python`, `torch 2.14.1+cpu`: **Apache-2.0** (torch kèm BSD/BSL thành phần)
  - `fastapi`, `pydantic`, `pytest`: **MIT**
  - **Cần rà soát pháp lý nếu đóng gói thương mại**: `quadprog 0.1.13` (**GPLv2+**), `qpsolvers 4.14.0` (**LGPLv3**), `pynput 1.8.2` (**LGPLv3**).
- Quyền sở hữu mã nền v9.0 vs đóng góp cuộc thi v10/v10.1 được tách bạch rõ theo lịch sử Git (`8eb66bfc` vs `feat/v10.1-audit-driven-upgrade`). Cần xác nhận quy chế với BTC trước khi nộp.
- Không lưu/lộ khóa API, không sử dụng hình ảnh khách hàng thật trong demo.
