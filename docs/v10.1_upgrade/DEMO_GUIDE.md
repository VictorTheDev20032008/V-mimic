# V-Mimic v10.1 — Judge Demo Guide (Bilingual VI / EN)

> [!NOTE]
> **Cập nhật đồng bộ 25/12/2026:** Khuyến nghị chạy local thống nhất cổng **`8000`** (cả `Trạm VNPT (v10.1)` tại `/` lẫn `Parcel Sorting` tại `/static/parcel.html`; `Dockerfile` mặc định **`7860`**). Tên tab thực tế trên UI là **`Trạm VNPT (v10.1)`** (`src/studio_ui/index.html:22`) và `/health` trả thêm trường `parcel_ready`. Xem kịch bản `Parcel Sorting` tại [V_MIMIC_DEMO_GUIDE.md](../../V_MIMIC_DEMO_GUIDE.md).

> **Scope Notice / Lưu ý phạm vi**: This demonstrator runs in **MuJoCo CPU simulation** only (no physical robot hardware, no live VNPT API credentials required). Offline Vietnamese NLU is explicitly labeled `LOCAL_HEURISTIC`.

## 1. Launch Commands / Lệnh khởi động

```powershell
# 1. Verify environment & branch
git branch --show-current
# Expected: feat/v10.1-audit-driven-upgrade

# 2. Launch V-Mimic Web Studio (local HTTP server)
.\.venv\Scripts\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 7860

# 3. Open in browser:
#    http://127.0.0.1:7860
#    Navigate to tab: "Trạm VNPT (v10.1)"
```

Health & readiness check:
```powershell
Invoke-RestMethod http://127.0.0.1:7860/health | ConvertTo-Json
# Expect: "version": "9.0", "v10_ready": true, "v10_engine_version": "10.1.0"
```

## 2. Reproducible Verification & Benchmark Commands

```powershell
# Run full test suite (33 legacy + all v10.1 negative/safety/evaluation/goal tests)
.\.venv\Scripts\python.exe -m pytest tests\ -v --tb=short

# Run formal supervisory model checker & export shared-spec UPPAAL XML
.\.venv\Scripts\python.exe -m src.vmimic_v10.formal_verifier --export-uppaal docs/v10.1_upgrade

# Run independent v10.1 benchmark suite (saves to outputs/v10_1_benchmarks/)
.\.venv\Scripts\python.exe -m src.vmimic_v10.benchmark_v10_1 --n-gen 40 --n-dist-per-mode 10 --n-estop-per-path 100
```

## 3. Recommended 5-Minute Judge Walkthrough (VI / EN)

1. **Reset with disclosed seed** (`scenario = nominal`, `seed = 3001`, `obs = RGB_CAMERA_PERCEPTION`):
   - *VI*: Reset trạm thiết bị Internet VNPT với seed công khai `3001`, chế độ camera RGB-D thực (không dùng oracle).
   - *EN*: Show side-by-side 3/4 simulation view and overhead RGB-D perception overlay with advancing `#seq` frame counter.
2. **Teach an equipment sorting rule** (`vnpt_modem` -> `tray_red`, `"Đặt modem Wi-Fi VNPT vào khay đỏ bên trái nhẹ tay"`):
   - *VI*: Robot thực hiện demo, trích xuất Object-Centric Skill (băm SHA-256 toàn bộ quỹ đạo), huấn luyện ACT-mini (episode-level split, không rò rỉ validation), kiểm định 5 trial trước khi cấp trạng thái `VERIFIED`.
   - *EN*: Point out `VNPT AI · LOCAL` badge (never pretending to be live) and `vault_state = VERIFIED`.
3. **Swap trays & ask Vietnamese clarification** (`Disturb -> Swap Trays`, then answer `"Luôn đặt vào khay màu đỏ"`):
   - *VI*: Khi đảo khay đỏ/xanh, hệ thống phát hiện đa nghĩa (màu vs phía trái vs gần nhất) và hỏi xác nhận bằng tiếng Việt. Đổi quy tắc sẽ làm mất hiệu lực `VERIFIED -> EXPERIMENTAL` cho tới khi kiểm định lại.
   - *EN*: Show explicit rule binding and re-verification gate.
   - *Đổi việc bằng câu lệnh / Re-task by command*: Reset, gõ `"Từ nay luôn đặt vào khay xanh"`, bấm **Gửi quy tắc**. Robot hỏi theo bài đã dạy hay theo lời nói; trong lúc chờ, nút chạy bị chặn. Bấm **Theo lời nói**, robot kiểm định lại rồi mới chạy sang khay xanh. / Type the new rule; the robot asks which to follow, stays blocked until answered, re-validates, then runs to the blue tray.
4. **Demonstrate missing-target safe refusal & conflict pause**:
   - *VI*: Khi câu lệnh mâu thuẫn (`"khay đỏ hoặc khay xanh"`) hoặc khay mục tiêu bị che khuất/mất khỏi camera, robot **dừng an toàn** (`ABSTAIN_CONFLICT` / `ABSTAIN_MISSING_TARGET`), **0 lệnh chuyển động**, tuyệt đối không tự đổi sang khay xanh.
   - *EN*: Contrast with v10.0 defect `I7` where missing `tray_red` silently placed into `tray_blue`.
5. **Demonstrate lock-free Emergency Stop**:
   - *VI*: Nhấn **Emergency Stop** khi robot đang chạy — chốt dừng kích hoạt ngay ngoài execution lock (`<= 1` tick, `0` lệnh sau latch). Muốn chạy tiếp phải bấm **Clear E-Stop** rõ ràng.
   - *EN*: Explain that this verifies software supervision in simulation only — not physical hardware safety certification.

## 4. Rollback Instructions
- To revert strictly to frozen v10.0 baseline:
  ```powershell
  git checkout feat/v10-physical-ai-upgrade
  ```
- Frozen v10.0 benchmark outputs remain untouched under `outputs/v10_benchmarks/`.
- v10.1 outputs are isolated under `outputs/v10_1_benchmarks/` and `docs/v10.1_upgrade/`.
