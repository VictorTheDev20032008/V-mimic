# Task Queue

- [x] Inspect complete repository structure, Git status/history, hardware specs, and official VNPT Hackathon 2026 requirements
- [x] Complete Phase A source-level audit of `01`, `02`, `03`, `04`, `05`, `08`, `09`, `10`, `11`, `12`, `13`, `14`, `15`, `colab_train_act.ipynb`, `studio_server.py`, `studio_ui/`, `test_pipeline.py`
- [x] Complete Phase B research matrix and architecture selection
- [~] M0: Branch `feat/v10-physical-ai-upgrade`, Python 3.10 `.venv` via `uv`, baseline `pytest`, baseline defect repro
- [ ] M1: Fix `01_privacy_and_vnpt_adapter.py` & `13_skill_factory_engine.py`, verify 21/21 regression tests, commit
- [ ] M2: Build `vnpt_station_env.py` (dual embodiments + disturbances) & `perception.py` (overhead RGB-D camera detector) + unit tests, commit
- [ ] M3: Build `object_centric_skill.py` & `neural_policy.py` (PyTorch ACT-mini CVAE-Transformer) + unit tests, commit
- [ ] M4: Build `safety_monitor.py`, `formal_verifier.py` (+ UPPAAL `.xml`/`.q`), `failure_memory.py`, `recovery_bt.py`, `verified_vault.py` + unit tests, commit
- [ ] M5: Build `active_clarifier.py` (Bayesian/Conformal Vietnamese disambiguation) + VNPT contract tests (`httpx.MockTransport`), commit
- [ ] M6: Build `studio_v10_router.py` + `src/studio_ui/v10_station.js` + tab 4 integration + API tests, commit
- [ ] M7: Build `benchmark_suite.py`, run 6 controlled experiments (disjoint seeds), perform Adversarial Review Cycle 1 -> fixes -> Cycle 2 -> final pytest, commit
- [ ] M8: Complete all docs under `docs/overnight_upgrade/` including `FINAL_REPORT.md` (Vietnamese exec summary + English technical report) & `COMPETITION_PROPOSAL_V10.md`, final commit
