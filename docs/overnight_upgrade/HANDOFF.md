# Session Handoff — V-Mimic v10.0 Complete

- **Branch**: `feat/v10-physical-ai-upgrade` (base `main` at `af30650`; **NOT pushed externally**).
- **Environment**: `.\.venv\Scripts\python.exe` (CPython 3.10.22, MuJoCo 3.3.7, robosuite 1.5.2, PyTorch 2.14.1+cpu, FastAPI 0.162.5, pytest 9.2.0).
- **Completed Work**: M0 through M8 finished cleanly across atomic local commits.
- **Verified Results**:
  - Full pytest suite (`.\.venv\Scripts\python.exe -m pytest tests\ -v`): **33 passed, 0 failed** (`105.09s`).
  - Formal supervisory verifier: **`verified=True`** (`115` states, `348` transitions, P1–P6 all `true`, UPPAAL exported to `docs/overnight_upgrade/formal_supervisor_uppaal.xml` and `.q`).
  - Full disjoint-seed benchmark (`outputs/v10_benchmarks/benchmark_results.json`, `benchmark_summary.csv`):
    - Exp 1: `raw_motion_replay=7.5%`, `act_mini_standalone=5.0%` *(honest negative)*, `object_centric_no_recovery=87.5%`, `object_centric_with_recovery=90.0%`, `scripted_no_demo=97.5%`, `vmimic_v10_full_privileged=100.0%`, **`vmimic_v10_full_rgb_camera=95.0%` (`1.46 mm` err)**.
    - Exp 2: `valid_demo=95.0%` vs `missing/shuffled/corrupted/unrelated=0.0%`.
    - Exp 3: `no_recovery=2.0%`, `shuffled_memory=32.0%`, `no_memory=40.0%`, `with_memory=42.0%`.
    - Exp 4: `no_language_blind_left=0.0%`, `ambiguous_no_clarify=0.0%`, `vnpt_nlu_active_clarification=72.5%` (10% asks).
    - Exp 5: `70/70` adversarial safety checks + formal verification PASS.
    - Exp 6: `24/30 (80.0%)` zero-shot transfer `vnpt_arm_7dof -> compact_arm_6dof`.
- **Known Limitations & Remaining Risks**:
  1. `act_mini_standalone` fails (`2/40`) from only 8 demos; ACT-mini works cleanly as a guided residual stabilizer (`40/40`), not standalone BC yet.
  2. Disturbed recovery (`42.0%`) is far above `no_recovery` (`2.0%`), but below the 70% stretch target, and `with_memory` vs `no_memory` (`+2 pp`) is not yet statistically significant at `n=50`.
  3. No live VNPT API credentials and no physical robot hardware; perception uses calibrated synthetic HSV+depth segmentation in MuJoCo.
  4. Untracked `MUJOCO_LOG.TXT` and runtime `outputs/experience_vault/`, `outputs/v10_vault/` remain unstaged intentionally.
- **Exact Commands to Launch & Reproduce**:
  - Run all tests: `.\.venv\Scripts\python.exe -m pytest tests\ -v`
  - Run formal verifier: `.\.venv\Scripts\python.exe -m src.vmimic_v10.formal_verifier --export-uppaal docs/overnight_upgrade`
  - Run benchmarks: `.\.venv\Scripts\python.exe -m src.vmimic_v10.benchmark_suite --n-main 40 --n-demo-ab 40 --n-dist-per-mode 10 --n-clar 40 --n-cross 30 --act-epochs 24`
  - Launch Web Studio: `.\.venv\Scripts\python.exe -m uvicorn src.studio_server:app --host 127.0.0.1 --port 8000` (open `http://127.0.0.1:8000`, tab **"Trạm VNPT (v10 Autonomous)"**).
- **Exact Next Steps (if continuing)**:
  1. Plug authorized `VNPT_API_KEY` + `VNPT_API_BASE_URL` into `.env` (`VNPT_DEMO_MODE=false`) to benchmark live `SmartVoice`/`V Swift`.
  2. Collect 50–150 randomized demos on GPU/Colab and compare standalone ACT vs Diffusion Policy.
  3. Improve Failure Memory contrast (test on harsher low-friction/heavy-obstacle train regimes) and refine `OBSTACLE_DETECTED`/`OBJECT_DROPPED` recovery toward 70%+.
