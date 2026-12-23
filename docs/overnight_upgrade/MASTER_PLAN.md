# V-Mimic v10.0 — Master Upgrade Plan
**Mission**: Transform V-Mimic from a motion-retargeting & synthetic trajectory generator (v9.0) into **V-Mimic — Teach Once, Adapt Anywhere**, a trustworthy Physical AI platform for VNPT AI Hackathon 2026 (*Track 1: The Dreamer · Problem 05: Physical AI*).

**Branch**: `feat/v10-physical-ai-upgrade` (base `main` at `af30650`)
**Hardware**: Intel Core i7-1255U (10C/12T), 15.7 GB RAM, Intel Iris Xe Graphics (CPU-only, no CUDA GPU), ~53 GB free on `D:`.

## Official Competition Alignment (VERIFIED)
- Theme: *"Sovereign Intelligence, NOW — Từ người dùng AI đến người kiến tạo AI"*
- Track 1 (*The Dreamer*), Problem 05 (*Physical AI*): *"Xây dựng giải pháp Physical AI ứng dụng Robot AI, Camera AI nhằm tự động hóa quy trình phục vụ / tối ưu hiệu quả vận hành / nâng cao năng suất lao động và trải nghiệm khách hàng tại các điểm giao dịch, cửa hàng bán lẻ và không gian dịch vụ."*
- Selected Hero MVP: **VNPT Internet Equipment Preparation Station** — autonomous preparation & packing of customer Fiber Internet kits (`vnpt_modem`, `power_adapter`, `cable_pack`, `sim_kit`) with distractors, swappable/color-coded trays, obstacle disturbance, and restricted human handover zone.

## Priority Roadmap
| Priority | Milestone | Status |
|---|---|---|
| P0 | M0: Branching, Python 3.10 `.venv`, baseline pytest & audit docs | In progress |
| P0 | M1: Fix `01_privacy_and_vnpt_adapter.py` mode transparency & `13_skill_factory_engine.py` quarantine leak | Pending |
| P0 | M2: `src/vmimic_v10/` VNPT Station MuJoCo env (dual embodiment) + RGB-D camera perception | Pending |
| P0 | M3: Object-centric skill extraction + CPU-trainable PyTorch ACT-mini CVAE-Transformer policy | Pending |
| P0/P1 | M4: Closed-loop BT failure recovery + Runtime Safety Monitor + Formal Verifier (UPPAAL export) + Failure Memory + Verified Skill Vault | Pending |
| P1 | M5: Bayesian/Conformal active hypothesis clarification + VNPT AI contract tests | Pending |
| P0 | M6: Interactive VNPT Service Center Web Studio demonstrator (`/api/v10/*`, tab 4) | Pending |
| P0 | M7: Controlled scientific benchmark suite (disjoint seeds, 40–60 held-out trials/exp) + 2 Adversarial Review cycles | Pending |
| P0 | M8: Complete deliverables, Vietnamese executive summary, English technical docs, clean commits | Pending |

## Non-Negotiable Compatibility Constraints
- Preserve all 21 existing tests in `tests/test_pipeline.py` (never weaken or delete).
- Keep `len(ws.WORKSTATION_MAPS) == 5`, `GET /health` `"version": "9.0"` (+ `"v10_engine": "10.0"`), and `?v=9.0` in `index.html`.
- Keep banned strings absent from `src/studio_ui/*`.
- Never push externally, use paid APIs, expose credentials, or fabricate metrics.
