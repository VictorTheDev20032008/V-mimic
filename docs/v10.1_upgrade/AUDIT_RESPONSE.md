# V-Mimic v10.1 — Independent Audit Response

**Base commit inspected**: `8eb66bfc1d124b2a1c28c18ea63d91399d5c8480` (`feat/v10-physical-ai-upgrade`)
**Target branch**: `feat/v10.1-audit-driven-upgrade`

Every major Codex audit finding was independently reproduced directly against `8eb66bfc` before modifying code.

| Issue | Severity | Codex Claim | Independent Reproduction on `8eb66bfc` | Status |
|---|---|---|---|---|
| **I1** | CRITICAL | Raw replay ignores latched E-stop | `VERIFIED`: Pre-latched `RuntimeSafetyMonitor` passed to `execute_skill(..., strategy='raw_replay')` ran `total_steps=116, final_mode='SUCCESS', passed=True, estop_latched=True`. | Reproduced — fix in Step 1 |
| **I2** | CRITICAL | Concurrent E-stop blocks behind `STATE_V10.lock` | `VERIFIED`: Second thread calling `/api/v10/disturb(kind='e_stop')` at step 1 blocked `0.406s` (in headless fast run without rendering) until all `128` steps completed with `final_mode='SUCCESS'`. | Reproduced — fix in Step 1 |
| **I3** | HIGH | Unfair benchmark comparisons (`scripted_no_demo` vs learned) | `VERIFIED` (source inspection of `benchmark_suite.py`): `scripted_no_demo` uses different inputs and hardcoded 0 telemetry; matched controls needed on identical seeds/observations. | Reproduced — fix in Step 2 & 4 |
| **I4** | HIGH | `verify_task_success` ignores footprint edges, real detachment, velocity, force | `VERIFIED`: Placing `vnpt_modem` (`hx=0.036m`) at `dx=0.060m` inside `tray_red` (`inner_half=0.070m`, edge at `0.096m` — 26mm outside wall) with `grip_cmd_norm=-1.0` returned `passed=True`. Also `step_eef` averages last 3 finger/table force samples (`vnpt_station_env.py:654-666`). | Reproduced — fix in Step 2 |
| **I5** | HIGH | Rejected skills execute; missing ACT still reported as `act_mini_guided` | `VERIFIED`: With vault state `REJECTED` and `STATE_V10.act_policy=None`, `v10_execute(strategy='act_mini_guided')` executed `128` steps, returned `final_mode='SUCCESS'`, and reported `strategy='act_mini_guided'`. | Reproduced — fix in Step 1 |
| **I6** | HIGH | ACT random window split causes 100% validation episode leakage; missing provenance | `VERIFIED`: On 3 demo episodes (`n_total=345, n_val=51`), random permutation split placed windows from episodes `[0, 1, 2]` into BOTH train and val (`100%` episode overlap). Checkpoint lacked commit/demo/split metadata. | Reproduced — fix in Step 2 |
| **I7** | HIGH | Missing `tray_red` silently substitutes `tray_blue` and scores against `tray_blue` | `VERIFIED`: Dropping `tray_red` from `obs['trays']` caused `execute_skill` to run with `target_tray_used='tray_blue'`, `passed=True`, `verdict_tray='tray_blue'`. | Reproduced — fix in Step 3 |
| **I8** | HIGH | Exp 3 fault timing fires before grasp/lift; `human_interventions` conflates `SAFE_STOP` | `VERIFIED` (source inspection of `benchmark_suite.py:456-467`): `step_i==16` and `step_i==44` fire unconditionally without checking `is_object_grasped`. | Reproduced — fix in Step 4 |
| **I9** | HIGH | Exp 4 only tests fixed `"Luôn đặt vào khay màu đỏ"` answer | `VERIFIED` (source inspection of `benchmark_suite.py:553` & `active_clarifier.py`): no conflict/adversarial/contradictory language tests; fixed cutoffs lack conformal coverage guarantee. | Reproduced — fix in Step 3 & 4 |
| **I10** | HIGH | UPPAAL XML lacks transitions setting `estop`/`human_in_zone`/`holding` true; unexercised guards | `VERIFIED`: Exported XML has `has_estop_true=False`, `has_human_true=False`. `verifyta` not installed on PATH (official verification `UNVERIFIED`). | Reproduced — fix in Step 1 |
| **I11** | HIGH | `torch` missing from `src/requirements.txt`; `/health` unconditionally claims `v10_engine: "10.0"` | `VERIFIED` (source inspection of `src/requirements.txt`, `Dockerfile`, `src/studio_server.py:2000-2004,2112`). | Reproduced — fix in Step 2 |
| **I12** | HIGH | License / IP & Round-1 claim alignment | `VERIFIED` (source inspection): no root `LICENSE` file; `assets/shadow_hand/LICENSE` is Apache-2.0; `.venv` contains `quadprog` (GPLv2+), `qpsolvers`/`pynput` (LGPLv3). Legal review required before redistribution. | Documented — update in Step 6 |
| **I13** | MEDIUM | `provenance_hash` misses interior steps; truncated demo passes as `valid=True` | `VERIFIED`: Mutating `steps[len//2].eef_pos` to `[0.99, -0.99, 0.99]` yielded identical hash `a36aa4ffe98f0a7b`; truncating to 75 steps yielded `valid=True`. | Reproduced — fix in Step 1 |
| **I14** | MEDIUM | Permissive v10 tests accept `REJECTED` and lack negative tests | `VERIFIED` (source inspection of `tests/test_v10_studio_api.py:46,55`). | Reproduced — fix in Step 1–3 |
| **I15** | LOW | ACT docstring says `~140K` params vs actual `190,373` | `VERIFIED`: `ObjectCentricACTPolicy().count_parameters() == 190373`. | Reproduced — fix in Step 2 |
| **I16** | HIGH | Exp 3 `target_moved` overlaps `tray_blue` | `VERIFIED`: `tray_blue` at `(0.21, -0.16)`, moved `tray_red` at `(0.24, -0.14)` (`dx=30.0mm, dy=20.0mm` vs tray outer width `152.0mm`). | Reproduced — fix in Step 2 & 4 |
| **I17** | MEDIUM | Unattributed MuJoCo `QACC` warnings; silent render error serves stale JPEG | `VERIFIED` (source inspection of `studio_v10_router.py:123-150` and `benchmark-warnings.txt`). | Reproduced — fix in Step 2 |

## Note on Codex Findings
All 17 findings checked out on source inspection and/or direct reproduction — **no Codex conclusion was refuted**. One nuance: in our headless fast reproduction of `I2` (no GLFW rendering per step), the E-stop wait was `0.406s` (vs `3.09s` with rendering in Codex's run), confirming the exact same lock-blocking root cause (`STATE_V10.lock` held across all 128 steps).
