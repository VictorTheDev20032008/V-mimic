# V-Mimic v10.1 — Final Report (Bilingual)

> [!NOTE]
> **Cập nhật đồng bộ 25/12/2026:** Tài liệu bên dưới là bản lưu kiểm toán ngày **24/12/2026** (`48/48` pytest, đo một chiều). Trạng thái mới nhất ngày **25/12/2026**: `v10.1` đã bổ sung giới hạn tốc độ mang `0,35 m/s` (**`112/115`** 7-DOF GT, sạch **`89/115 = 77,4%`**; bị quấy **`44/50`** GT / **`42/50`** camera), Nói & Chỉ tay (**`92/120`**, `0` nhầm), gói 3 món CLI (**`24/25`**) → **`122`** bài test `v10.1/v9.0`; cộng **`Parcel Sorting`** (**`420/420`** held-out, **`145`** bài test) → **`267`** bài pytest hợp nhất. `proposal_round1/` **đã viết lại** theo 3 lớp (không còn giữ nguyên v9.0). Xem số mới tại [BENCHMARK_RESULTS.md](./BENCHMARK_RESULTS.md) và kiểm toán tổng hợp tại [06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md](../../team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md).

## Tóm tắt điều hành (Tiếng Việt)

Nhánh **`feat/v10.1-audit-driven-upgrade`** (tách từ commit đã kiểm toán `8eb66bfc1d124b2a1c28c18ea63d91399d5c8480`) đã hoàn tất đợt nâng cấp dựa trên bằng chứng từ kiểm toán độc lập Codex (`V-Mimic-audit.zip`, 17 phát hiện `I1`–`I17`).

**Các kết quả đã kiểm chứng (`VERIFIED`)**:
- **Toàn bộ bộ kiểm thử `pytest`**: **`48 / 48` PASS** (`257.57s`, gồm đầy đủ `33/33` test cũ v9.0/v10.0 không chỉnh sửa và `15/15` test âm/an toàn/đánh giá/dạy mục tiêu mới của v10.1).
- **An toàn vận hành mô phỏng (`I1`, `I2`, `I5`, `I13`)**:
  - `SafeExecutionBoundary` gom toàn bộ đường điều khiển (thường, `raw_replay`, retreat, settle, teacher demo) qua một cổng duy nhất.
  - E-stop không bị khóa (`threading.Event`) dừng ngay lập tức: **`400/400`** lần thử ngẫu nhiên trên 4 đường điều khiển đạt **`0` lệnh sau latch**, độ trễ tối đa **`0` tick**.
  - Kỹ năng `REJECTED`/`DEPRECATED`/`EXPERIMENTAL`/bị sửa quy tắc hoặc sai SHA-256 checkpoint bị chặn HTTP **`409`**.
  - Không còn báo sai `act_mini_guided` khi thiếu model ACT.
- **Suy luận mục tiêu & không tự đổi khay đích (`I7`, `I9`)**: **`40/40 (100%)`** bố cục đối nghịch rõ ràng suy luận đúng; **`24/24 (100%)`** ca xung đột/mơ hồ/thiếu khay/JSON lỗi/phiên cũ dừng an toàn; **`0`** lần tự ý đổi khay đích; `3/3` cold-start demos từ chối an toàn khi thiếu `tray_red`.
- **Đánh giá độc lập & tái lập (`I3`, `I4`, `I6`, `I11`, `I15`, `I16`, `I17`)**:
  - Đối soát JSONL: **`reconciled = true` (`480/480` dòng, `0` sai lệch)**.
  - ACT-mini (`190,373` tham số) tách train/val theo **nguyên episode** (`6` train / `2` val, **`zero_episode_overlap = true`**, `val_loss: 0.4119 -> 0.1785`).
  - `/health` phản ánh đúng trạng thái router thực tế và khung hình có `X-Frame-Seq` / `X-Frame-Stale`.
  - Hai thư mục đóng băng (`outputs/v10_benchmarks/`, `proposal_round1/`) **giữ nguyên hoàn toàn**.

**Kết quả âm & hạng mục còn mở (trung thực tuyệt đối)**:
- Cảm biến lực tức thời mới (`peak_transient_force_n`) bắt được xung va chạm tiếp xúc cứng MuJoCo (`p50 = 65.7–68.1 N > 38 N`), kéo `clean_completion` xuống **`2.5%–5.0%`** (dù `ordinary_success` đạt **`92.5%–100.0%`**).
- Chưa chứng minh ACT hay Failure Memory vượt trội bộ lập kế hoạch cấu hình tay trên một mục tiêu cố định (`McNemar p = 1.0`).
- **Chưa kiểm chứng**: API VNPT live (chưa có khóa), nghiên cứu thao tác người dùng (`5 người x 8 đổi quy tắc`), công cụ `verifyta` chính thức của UPPAAL, build Docker sạch, và phần cứng robot thật. **Không tuyên bố tiết kiệm nhân công hay chứng nhận an toàn vật lý.**

---

## Technical Summary & Status Breakdown (English)

### 1. Classification of Work
- **Fully implemented and independently tested (`VERIFIED`)**:
  - `I1` Unified `SafeExecutionBoundary` + pre-latch & mid-step E-stop on all paths (`400/400` halted, `0` post-latch commands, `max_ticks=0`).
  - `I2` Lock-free E-stop / cancel / human zone signals decoupled from `STATE_V10.lock`.
  - `I3` Matched-information Exp A controls + McNemar exact paired tests + `null` for unmeasured telemetry.
  - `I4` Strict `verify_task_success` (4-corner rotated footprint, physical detachment, settled velocity, `placed_in_tray_id`, un-averaged `peak_transient_force_n`).
  - `I5` Immutable Verified Skill Bundle eligibility gate (HTTP `409`), stale ACT clearing, truthful strategy reporting.
  - `I6` Episode-level ACT splitting (`zero_episode_overlap=true`), SHA-256 checkpoint provenance, `weights_only=True` safe loading.
  - `I7` Zero silent tray substitutions (`ABSTAIN_MISSING_TARGET` / `ABSTAIN_CONFLICT`, `0` commands).
  - `I8` Predicate-gated Exp D disturbance injection (`200/200` verified) and separated escalation/clarification counters.
  - `I9` Conflict/negation/vague/missing-tray/malformed-LLM/stale-session detection (`24/24` paused, `40/40` paired goals accurate).
  - `I11` `src/requirements-v10-cpu.txt`, `Dockerfile` CPU wheel update, truthful `/health` readiness (`V10_ROUTER_LOADED`, `V10_CAPABILITIES`).
  - `I13` Full interior step SHA-256 `provenance_hash` and rejection of truncated demos lacking release near a tray.
  - `I14` 15 new strict negative tests across `test_v10_1_safety.py`, `test_v10_1_evaluation.py`, `test_v10_1_goal_teaching.py`.
  - `I15` Exact `190,373` ACT-mini parameter count corrected in docstring and tests.
  - `I16` Tray overlap rejection (`>= 0.172 m` min axis separation) in `disturb_move_tray` and Exp D.
  - `I17` Per-trial `MuJoCoWarningTracker` (`0` warnings in Exp A/D traces), dedicated GL render thread executor, `X-Frame-Seq` & `X-Frame-Stale`.
- **Partially implemented**:
  - `I10` Shared 32-rule spec drives both Python BFS (`325` states, `814` transitions, P1–P7 true, `unexercised_rules=[]`) and UPPAAL XML (`estop=true`, `human_in_zone=true`, `holding=true`, `at_target=true`, `timed_out=true` all present), **but** official `verifyta` is absent on PATH (`uppaal_cli_verified=False`, equivalence claim withdrawn).
- **Documented (external review required)**:
  - `I12` License & IP inventory documented in `COMPETITION_PROPOSAL_{VI,EN}.md`: no root `LICENSE` file; `assets/shadow_hand/LICENSE` is Apache-2.0; `.venv` includes `quadprog` (GPLv2+), `qpsolvers`/`pynput` (LGPLv3). Team ownership/eligibility confirmation with BTC remains open.
- **Blocked / Open (`UNVERIFIED` or `PROPOSED`)**:
  - Live VNPT AI tenant calls (no `VNPT_API_KEY` / `VNPT_API_BASE_URL`).
  - Clean Docker image rebuild (not executed locally).
  - Human crossover efficiency study (`5 participants x 8 rule changes`).
  - Compliant gripper contact tuning to reduce MuJoCo rigid-body transient impulse spikes (`peak_transient_force_n`).
  - Camera lighting/lookalike robustness (`B2`), unseen multi-skill composition (`B4`), and physical robot safety/shadow rollout (`C1`).

### 2. Exact Verification Evidence
- Full pytest suite: `48 passed, 8 warnings in 257.57s (0:04:17)`
- Benchmark suite: `outputs/v10_1_benchmarks/benchmark_v10_1_results.json` (`run_id=v10_1_27e9317779`, `480/480` JSONL trace rows reconciled, `0` mismatches).
- Frozen directories untouched: `git diff --name-only 8eb66bfc..HEAD -- outputs/v10_benchmarks proposal_round1` returned empty.
- Note on Exp C stderr warnings: 14 MuJoCo `QACC` warnings were emitted during the 400-trial abrupt E-stop stress gauntlet (disclosed in `NEGATIVE_RESULTS.md` and `SAFETY_VERIFICATION.md`).

### 3. Exact Launch & Verification Commands
```powershell
.\.venv\Scripts\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 7860
.\.venv\Scripts\python.exe -m pytest tests\ -v --tb=short
.\.venv\Scripts\python.exe -m src.vmimic_v10.formal_verifier --export-uppaal docs/v10.1_upgrade
.\.venv\Scripts\python.exe -m src.vmimic_v10.benchmark_v10_1 --n-gen 40 --n-dist-per-mode 10 --n-estop-per-path 100
```
