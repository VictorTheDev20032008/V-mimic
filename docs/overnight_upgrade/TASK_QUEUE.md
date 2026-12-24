# Task Queue

- [x] Inspect complete repository structure, Git status/history, hardware specs, and official VNPT Hackathon 2026 requirements
- [x] Complete Phase A source-level audit of `01`, `02`, `03`, `04`, `05`, `08`, `09`, `10`, `11`, `12`, `13`, `14`, `15`, `colab_train_act.ipynb`, `studio_server.py`, `studio_ui/`, `test_pipeline.py`
- [x] Complete Phase B research matrix and architecture selection
- [x] M0 (`b4f0822`): Branch `feat/v10-physical-ai-upgrade`, Python 3.10 `.venv` via `uv`, baseline `pytest` (21/21 PASS), Finding B zero-diff reproduction
- [x] M1 (`5f348f6`): Fix `01_privacy_and_vnpt_adapter.py`, `studio_server.py:2072`, & `13_skill_factory_engine.py`, verify 0-pass quarantine & 21/21 regression tests
- [x] M2 (`bc263f3`): Build & verify `vnpt_station_env.py` (dual embodiments + disturbances) & `perception.py` (overhead RGB-D camera detector, 1.46 mm mean error)
- [x] M3 (`76c2afb`): Build & verify `object_centric_skill.py` & `neural_policy.py` (PyTorch ACT-mini CVAE-Transformer, 190K params)
- [x] M4 (`9529e12`): Build & verify `safety_monitor.py`, `formal_verifier.py` (+ UPPAAL `.xml`/`.q`, 115 states, P1–P6 verified), `failure_memory.py`, `recovery_bt.py`, `verified_vault.py`
- [x] M5 (`ae51b06`): Build & verify `active_clarifier.py` (Bayesian/Conformal Vietnamese disambiguation) + VNPT contract tests (`httpx.MockTransport`)
- [x] M6 (`6e88ec3`): Build & wire `studio_v10_router.py` + `src/studio_ui/v10_station.js` + 4th tab `view-v10` + API tests (22/22 PASS)
- [x] M7: Full disjoint-seed benchmarks (`721.03s`, `80.53 MB` RAM), Adversarial Review Cycles 1 & 2, full **33/33 pytest PASS** (`105.09s`), committed
- [x] M8: Finalize all docs under `docs/overnight_upgrade/` including `FINAL_REPORT.md` & `COMPETITION_PROPOSAL_V10.md`, final local commit
