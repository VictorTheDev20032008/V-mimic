# V-Mimic v10.1 — Handoff Document

> [!NOTE]
> **Cập nhật đồng bộ 25/12/2026:** Bản dưới là snapshot bàn giao ngày **24/12/2026** (`48` tests, `clean_completion 2,5–5,0%`, `proposal_round1/` chưa sửa). Tính tới **25/12/2026**, mã `v10.1` (122 tests) và `Parcel Sorting` (145 tests) đã hợp nhất (`267` tests), `clean` hai chiều đã tăng lên **`89/115 (77,4%)`** (vẫn còn `22/40` lượt gắp bàn >38 N), và `proposal_round1/` đã viết lại sang câu chuyện 3 lớp. Xem [team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md](../../team_docs/06_Bao_Cao_Kiem_Toan_Va_Cham_Diem_VNPT_AI.md) và [HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md](../../HANDOVER_A_TO_Z_FOR_NON_TECH_LEAD.md).

- **Branch**: `feat/v10.1-audit-driven-upgrade`
- **Base Commit (Frozen v10.0)**: `8eb66bfc1d124b2a1c28c18ea63d91399d5c8480`
- **Checkpoint Commits**:
  - `9585818`: `chore(v10.1): initialize branch, docs, and verified audit baseline reproductions`
  - `d7e9946`: `feat(v10.1): P0-A2 unified safety boundary, lock-free estop, immutable skill bundles, and aligned formal verifier`
  - `3ae83c3`: `feat(v10.1): P0-A1 independent evaluator, strict release/containment checks, episode-level ACT split, and truthful readiness`
  - `9362da5`: `feat(v10.1): P0-A3 goal teaching modes, conflict/abstention engine, zero silent tray substitution, and per-call VNPT audit`
  - `6b5f829`: `feat(v10.1): add independent v10.1 benchmark suite and verified experimental outputs`
- **Untracked User Runtime Files Preserved**: `MUJOCO_LOG.TXT`, `outputs/experience_vault/`, `outputs/v10_vault/`.
- **Frozen Directories Preserved Untouched**: `outputs/v10_benchmarks/`, `proposal_round1/`.

## Exact Launch, Test & Benchmark Commands
```powershell
# Launch Studio server
.\.venv\Scripts\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 7860

# Run full pytest suite (33 legacy + 15 new v10.1 tests)
.\.venv\Scripts\python.exe -m pytest tests\ -v --tb=short

# Run formal verifier & export UPPAAL artifacts
.\.venv\Scripts\python.exe -m src.vmimic_v10.formal_verifier --export-uppaal docs/v10.1_upgrade

# Re-run independent v10.1 benchmark suite
.\.venv\Scripts\python.exe -m src.vmimic_v10.benchmark_v10_1 --n-gen 40 --n-dist-per-mode 10 --n-estop-per-path 100
```

## Rollback Plan
```powershell
# Return cleanly to frozen v10.0 baseline without deleting v10.1 branch
git checkout feat/v10-physical-ai-upgrade
```

## Open Items & Prioritized Next Steps
1. **Physics contact compliance (`v10.2`)**: Soften parallel-jaw pad `solref`/`solimp` and ramp gripper closure velocity so un-averaged `peak_transient_force_n` stays below `38 N` (lifting `clean_completion` from `2.5–5.0%`).
2. **Official UPPAAL `verifyta`**: Install UPPAAL locally and run `verifyta docs/v10.1_upgrade/formal_supervisor_uppaal.xml docs/v10.1_upgrade/formal_supervisor_uppaal.q`.
3. **Authorized Live VNPT AI Tenant**: Configure `.env` with BTC credentials and verify live SmartVoice/LLM multipart & chat schemas.
4. **Human Operator Study**: Execute preregistered `5 participants x 8 rule changes` crossover study before claiming any time/labor savings.
5. **B2 Perception Robustness**: Add lighting normalization & shape/color distractor rejection for camera mode.
6. **Clean Container Build & License Review**: Test `docker build` with `src/requirements-v10-cpu.txt` and review `quadprog` (GPLv2+), `qpsolvers`/`pynput` (LGPLv3), and root `LICENSE`.
7. **External Actions**: NO push, merge, deployment, paid API calls, or physical hardware operation were executed.
