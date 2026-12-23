# Phase B — Research Log & Architecture Selection Matrix

## Candidate Technologies Evaluated (CPU-Only i7-1255U · 15.7 GB RAM · Zero-Hardware)

| Method / Repo | License | Hardware Needed | Overlap w/ V-Mimic | Expected Benefit | Decision & Rationale |
|---|---|---|---|---|---|
| **MimicGen** (CoRL 2023, NVlabs) | NVIDIA Source (non-commercial research) | CPU MuJoCo | High (existing `03_synthetic_multiplier.py` is partial) | High: object-frame & tray-frame subtask re-anchoring multiplies 1–3 demos into 100+ | **ADAPT PRINCIPLE** (clean-room Python implementation, no non-commercial code copied) |
| **DexMimicGen** (ICRA 2025) | NVIDIA Source / CC-BY-4.0 datasets | GPU Isaac Lab / CPU MuJoCo | Medium (bimanual shadow) | High for bimanual, high cost on CPU | **DEFER** full bimanual Isaac Lab; retain single-arm + dual-embodiment object-centric principle |
| **DemoGen** (RSS 2025) | Research | Point cloud + GPU | Low-Medium | Good for visual editing, heavy deps | **SKIP** for MVP; RGB-D + object-frame re-anchoring achieves core goal cleanly on CPU |
| **ACT** (Zhao et al., RSS 2023) | MIT / Apache-2.0 | GPU for ResNet-18 vision backbone; **CPU OK for low-dim object-centric state!** | Fixes Finding D (`ActionChunkingMLP`) | High: CVAE + Transformer encoder-decoder + temporal ensembling reduces compounding error | **IMPLEMENT (ACT-mini)**: ~140K params on 26-D object-centric state -> trains in <30s on CPU! |
| **Diffusion Policy** (Chi et al., RSS 2023) | MIT | GPU recommended (iterative DDIM denoising) | Medium | Multimodal trajectories, slow CPU inference | **DEFER** to P2/GPU (ACT-mini gives faster, deterministic CPU closed-loop control) |
| **LeRobot v2.1** (Hugging Face) | Apache-2.0 | CPU for Parquet export, GPU for `lerobot-train` | Already integrated (`04`, `13`) | Industry standard dataset interoperability | **KEEP** export format; fix `physics_gate_verified` leak |
| **RoboMimic** (Mandlekar et al., CoRL 2021) | MIT | GPU/CPU | Medium | BC/BC-RNN baseline | **REFERENCE** conventions; ACT-mini supersedes BC-MLP |
| **AnyTeleop / DexPilot** | MIT / Apache-2.0 | CPU | Already in `10`/`12` | Vision-based dexterous teleop | **KEEP** existing modules intact for backward compatibility |
| **DAgger / Active Learning / KnowNo** (Ren et al., CoRL 2023) | Apache-2.0 / Research | CPU | None in v9.0 | Principled uncertainty alignment & minimal Vietnamese clarification questions | **IMPLEMENT**: Bayesian posterior + conformal prediction set over goal hypotheses (`active_clarifier.py`) |
| **Behavior Trees** (`py_trees` pattern) | MIT | CPU | None in v9.0 | Modular, reactive closed-loop recovery (Observe->Plan->Execute->Verify->Diagnose->Recover->Learn) | **IMPLEMENT** lightweight zero-dep BT engine (`recovery_bt.py`) |
| **Runtime Assurance & UPPAAL** | UPPAAL (free academic) | CPU | None in v9.0 | Mathematical guarantee of deadlock freedom, bounded recovery, human zone pause, E-stop dominance | **IMPLEMENT** exact exhaustive BFS/CTL Python model checker + export valid UPPAAL `.xml`/`.q` |
| **MuJoCo Menagerie / Shadow Hand E3M5** | Apache-2.0 | CPU | Already in `assets/shadow_hand` | Verified physics assets | **PRESERVE** existing MuJoCo foundation |
| **VNPT AI (`V Swift`, `V Flash`, `SmartVoice`, `SmartVision`)** | Proprietary VNPT API | Cloud API | Already adapted (`01`) | Vietnamese NLU, STT, clarification, failure explanation, NĐ 13 privacy | **UPGRADE** adapter with strict `LIVE`/`LOCAL`/`MOCK` transparency + audit log + mocked contract tests |

## Key Architecture Insight
Replacing privileged-only waypoints with **two-layer separation**:
1. **High-level Semantic & Supervisory Layer**: Vietnamese instructions + VNPT AI (NLU/clarification/explanation, strictly audited) + Bayesian/Conformal active clarifier + Verified Behavior Tree supervisor + Failure Memory.
2. **Low-level Deterministic Control & Safety Layer**: Real overhead RGB-D camera detector (with explicit `PRIVILEGED_SIM` comparison toggle) -> Object-Centric Skill (`ObjectCentricACTPolicy` + frame-reanchored trajectories derived strictly from human demo) -> 6-DOF DLS IK -> Independent `RuntimeSafetyMonitor` (zero LLM dependency).

This keeps the robot fast, safe, auditable, CPU-reproducible, and genuinely dependent on the human demonstration.
