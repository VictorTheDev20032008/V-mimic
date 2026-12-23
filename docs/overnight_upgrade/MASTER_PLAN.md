# V-Mimic v10.0 — Master Upgrade Plan (Completed)
**Mission**: Transform V-Mimic from a motion-retargeting & synthetic trajectory generator (v9.0) into **V-Mimic — Teach Once, Adapt Anywhere**, a trustworthy Physical AI platform for VNPT AI Hackathon 2026 (*Track 1: The Dreamer · Problem 05: Physical AI*).

**Branch**: `feat/v10-physical-ai-upgrade` (base `main` at `af30650`)
**Hardware**: Intel Core i7-1255U (10C/12T), 15.7 GB RAM, Intel Iris Xe Graphics (CPU-only, no CUDA GPU), ~53 GB free on `D:`.

## Official Competition Alignment (`VERIFIED`)
- Theme: *"Sovereign Intelligence, NOW — Từ người dùng AI đến người kiến tạo AI"*
- Track 1 (*The Dreamer*), Problem 05 (*Physical AI*): *"Xây dựng giải pháp Physical AI ứng dụng Robot AI, Camera AI nhằm tự động hóa quy trình phục vụ / tối ưu hiệu quả vận hành / nâng cao năng suất lao động và trải nghiệm khách hàng tại các điểm giao dịch, cửa hàng bán lẻ và không gian dịch vụ."*
- Selected Hero MVP: **VNPT Internet Equipment Preparation Station** — autonomous preparation & packing of customer Fiber Internet kits (`vnpt_modem`, `power_adapter`, `cable_pack`, `sim_kit`) with distractors, swappable/color-coded trays, obstacle disturbance, and restricted human handover zone.

## Priority Roadmap
| Priority | Milestone | Status |
|---|---|---|
| P0 | M0 (`b4f0822`): Branching, Python 3.10 `.venv`, baseline pytest (21/21), Finding B repro & audit docs | **Done** |
| P0 | M1 (`5f348f6`): Fix `01_privacy_and_vnpt_adapter.py` mode transparency & `13_skill_factory_engine.py` quarantine leak | **Done** |
| P0 | M2 (`bc263f3`): `src/vmimic_v10/` VNPT Station MuJoCo env (dual embodiment) + RGB-D camera perception | **Done** |
| P0 | M3 (`76c2afb`): Object-centric skill extraction + CPU-trainable PyTorch ACT-mini CVAE-Transformer policy | **Done** |
| P0/P1 | M4 (`9529e12`): Closed-loop BT failure recovery + Runtime Safety Monitor + Formal Verifier (UPPAAL export) + Failure Memory + Verified Skill Vault | **Done** |
| P1 | M5 (`ae51b06`): Bayesian/Conformal active hypothesis clarification + VNPT AI contract tests | **Done** |
| P0 | M6 (`6e88ec3`): Interactive VNPT Service Center Web Studio demonstrator (`/api/v10/*`, tab 4) | **Done** |
| P0 | M7: Controlled scientific benchmark suite (disjoint seeds, 40–50 held-out trials/exp) + Cycle 1–2 Adversarial Review + 33/33 pytest | **Done** |
| P0 | M8: Complete deliverables, Vietnamese executive summary, English technical docs, clean local commits | **Done** |

## Non-Negotiable Compatibility Constraints (`VERIFIED`)
- All 21 existing tests in `tests/test_pipeline.py` preserved and passing (**21/21 PASS**).
- `len(ws.WORKSTATION_MAPS) == 5`, `GET /health` `"version": "9.0"` (+ `"v10_engine": "10.0"`), and `?v=9.0` preserved in `index.html`.
- Zero banned strings in `src/studio_ui/*`.
- No external pushes, no paid APIs, no exposed credentials, no fabricated metrics.
