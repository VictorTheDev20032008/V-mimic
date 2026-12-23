# VNPT AI Hackathon 2026 — Competition Proposal Outline (V-Mimic v10.0)

## Track & Problem Alignment
- **Event**: VNPT AI Hackathon 2026 — *"Sovereign Intelligence, NOW — Từ người dùng AI đến người kiến tạo AI"*
- **Track 1**: *The Dreamer* · **Problem 05**: *Physical AI* (service spaces, retail stores, and transaction centers)
- **Product**: **V-Mimic — Teach Once, Adapt Anywhere**
- **Flagship MVP**: **VNPT Internet Equipment Preparation Station** — non-technical Vietnamese staff demonstrate packing customer Fiber kits (`vnpt_modem`, `power_adapter`, `cable_pack`, `sim_kit`) into target trays with natural Vietnamese instructions.

## 1. Problem Statement
Transaction centers and retail stores process high-volume repetitive equipment kitting (modems, adapters, cables, SIM kits). Traditional robot automation requires robotics engineers, breaks whenever tray layouts or object poses shift, silently replays wrong trajectories on failure, and relies on foreign cloud stacks that conflict with Vietnam's Decree 13/2023/NĐ-CP data-sovereignty requirements.

## 2. Core Innovation: Two-Layer Sovereign Physical AI
1. **High-Level Semantic, Uncertainty & Supervisory Layer**:
   - **VNPT AI Adapter** (`SmartVoice`, `V Swift`, `V Flash`, `SmartVision` contracts) with transparent `LIVE_VNPT` / `LOCAL_HEURISTIC` / `MOCK_CONTRACT` execution auditing and Decree 13 privacy masking contract.
   - **Bayesian/Conformal Active Hypothesis Clarifier**: detects ambiguous demonstrations (e.g., red tray vs left tray vs nearest tray vs category) and asks targeted Vietnamese clarification questions *only when layouts diverge* (10% intervention rate across 40 swapped-tray trials).
   - **Verified Behavior Tree Supervisor**: `Observe -> Clarify -> Plan -> Execute -> Verify -> Diagnose -> Recover -> Learn`, formally verified for P1–P6 invariants (115 states, 348 transitions, zero counterexamples, UPPAAL export).
   - **Verified Skill Vault & Failure Quarantine**: separates `EXPERIMENTAL` / `VERIFIED` / `REJECTED` / `DEPRECATED` skills; blocks failed rollouts from verified LeRobot exports and production vaults.
2. **Low-Level Object-Centric Control & Zero-LLM Safety Layer**:
   - **Calibrated Overhead RGB-D Perception**: metric 3D detection (`1.46 mm` mean XY error in simulation) cleanly separated from simulator ground truth (`PRIVILEGED_SIM` toggle for judges).
   - **Object-Centric Skill Extraction**: extracts grasp/place offsets, yaw alignments, clearances, contact events, and force ceilings *strictly from demonstrations* (zero hardcoded pick-and-place fallback).
   - **PyTorch ACT-mini** (`190,373` params, CVAE + 2L Transformer Encoder-Decoder + Temporal Ensembling): CPU-trainable in `16.45s`, `6.55 ms` inference.
   - **Independent Deterministic Runtime Safety Monitor**: workspace clamping, velocity limit, fragile-object force ceiling (modem 22 N), mid-air release block, restricted human handover zone pause, retry/timeout bounds, and latched E-stop (70/70 adversarial checks).

## 3. Verified Quantitative Proof (Disjoint Seeds, CPU-Only)
| Claim | Measured Result (v10.0) | Baseline / Ablation Comparison |
|---|---|---|
| Unseen layout generalization (real RGB-D camera) | **38/40 (95.0%)**, `1.46 mm` err | Raw replay: **3/40 (7.5%)** |
| Unseen layout generalization (privileged oracle) | **40/40 (100.0%)** | Scripted ceiling: **39/40 (97.5%)** |
| Causal dependence on human demonstration | Valid: **38/40 (95.0%)** | Missing/Shuffled/Corrupted/Unrelated: **0/40 (0.0%)** |
| Autonomous disturbance recovery | **21/50 (42.0%)** (+40 pp) | No recovery: **1/50 (2.0%)**; Shuffled memory: **16/50 (32.0%)** |
| Active Vietnamese clarification (swapped trays) | **29/40 (72.5%)**, 10% asks | Blind left / no clarify: **0/40 (0.0%)** |
| Cross-embodiment zero-shot (`7-DOF -> 6-DOF`) | **24/30 (80.0%)** | 1 human intervention, 0 collisions |
| Adversarial safety & formal verification | **70/70** checks, **6/6** CTL props | Zero counterexamples (discrete model) |

## 4. Live 5-Minute Judge Demo Flow
1. Open Studio tab **"Trạm VNPT (v10 Autonomous)"**; point out honest `VNPT AI · LOCAL`, `Formal Verifier: PASS`, and `RGB-D Camera` badges.
2. Click **Dạy & Kiểm định Skill** (object-centric extraction + CPU ACT-mini training + validation gate -> `VERIFIED`).
3. Switch scenario to **Randomized** and **Swapped Trays** -> watch robot ask one Vietnamese clarification question (*"khay màu đỏ hay bên trái?"*).
4. Answer *"Luôn đặt vào khay màu đỏ"* -> execute closed-loop in **Overhead RGB-D Camera** mode.
5. Inject mid-execution disturbances (**Dịch vật thể**, **Làm rơi vật**, **Đặt vật cản**, **Tay người vào vùng**, **E-STOP**) -> show live detection, recovery, safety pause, and post-release verification.
6. Toggle **Load Benchmark JSON** & Vault quarantine count to prove full reproducibility.

## 5. Honest Roadmap (Post-Hackathon Pilot)
- **Phase 1 (Live VNPT Gateway)**: Connect authorized `VNPT_API_KEY` for live `SmartVoice` + `V Swift` + `SmartVision` benchmarks.
- **Phase 2 (Vision & Sim-to-Real)**: Replace synthetic HSV+depth detector with domain-randomized RGB-D segmentation (SAM2/YOLO + depth) and collect 50–150 real demos to evaluate standalone ACT/Diffusion policies on GPU.
- **Phase 3 (Hardware Pilot)**: Deploy on a collaborative 6/7-DOF counter arm at 1 VNPT transaction center with hardware force/torque sensor, physical light-curtain E-stop, and human-in-the-loop QA sign-off.
