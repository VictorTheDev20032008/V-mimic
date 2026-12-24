# Architectural Decision Records (ADR)

## ADR-001: Preserve v9.0 Compatibility Surface Alongside v10 Engine
- **Context**: `tests/test_pipeline.py` enforces 21 regression assertions including `len(ws.WORKSTATION_MAPS) == 5`, `GET /health` `"version": "9.0"`, and `?v=9.0` in `index.html`.
- **Decision**: Implement v10 capabilities in dedicated package `src/vmimic_v10/`, mount routes under `/api/v10/`, add a 4th UI tab powered by `v10_station.js?v=10.0`, and fix core defects in `01`/`13` backward-compatibly.
- **Trade-off**: Slight coexistence of legacy v9 demos and v10 VNPT station, but zero regressions and clear before-vs-after comparison for judges.

## ADR-002: Select VNPT Internet Equipment Preparation Station as Hero MVP
- **Context**: Official VNPT AI Hackathon 2026 Problem 05 targets service centers, retail stores, and transaction points. Existing v9.0 maps (`ball_sorting`, `control_panel`, `pour_lab`) feel generic/industrial.
- **Decision**: Build a dedicated MuJoCo station packing Fiber Internet customer kits (`vnpt_modem`, `power_adapter`, `cable_pack`, `sim_kit`) into configurable trays (`tray_red`, `tray_blue`) with distractor items, dynamic obstacles, and a restricted human handover zone.
- **Trade-off**: Directly mirrors VNPT telecom retail operations while testing rigid-body manipulation, fragile force limits (modem 22 N), tray ambiguity, and safety.

## ADR-003: Object-Centric ACT-mini (CVAE + Transformer) Over ResNet Vision ACT / Diffusion
- **Context**: Host is CPU-only (i7-1255U, no CUDA). Training ResNet-18 vision ACT or Diffusion Policy on CPU takes hours per run.
- **Decision**: Train a genuine miniature ACT (CVAE encoder + 2-layer Transformer Encoder-Decoder + learned chunk queries + temporal ensembling, `190,373` params) over a 26-D translation/yaw-invariant object-centric observation vector sourced from either our real overhead RGB-D camera detector or privileged simulator state (explicitly labeled!).
- **Evidence**: Trains in `16.45s` on CPU (val loss `0.42438 -> 0.18864`). Standalone BC from 8 demos achieves only `2/40 (5.0%)` (honest negative result), while ACT-mini-guided object-centric execution achieves `40/40 (100.0%)` privileged and `38/40 (95.0%)` with real RGB-D camera perception at `6.55 ms` latency.

## ADR-004: Zero-LLM Runtime Safety + Exhaustive Discrete Model Checking
- **Context**: LLMs can hallucinate or time out; high-frequency control and safety must remain deterministic and independently verified.
- **Decision**: Keep `RuntimeSafetyMonitor` purely deterministic with independent authority over E-stop, human zone pause, workspace bounds, force ceilings, and mid-air release prevention. Verify the discrete supervisory automaton exhaustively with BFS/CTL in Python (`formal_verifier.py`) and export matching UPPAAL `.xml`/`.q` models.
- **Verification Catch**: Exhaustive model checking caught a real transition bug (`VERIFY (holding=1) -> SUCCESS`) and verified the fixed model (`115` states, `348` transitions, P1–P6 all `true`, zero counterexamples).
- **Limitation (explicit)**: Verification proves properties of the abstract discrete supervisor, NOT physical safety across unmodeled real-world dynamics.

## ADR-005: Strict API Mode Transparency & Quarantine Gate
- **Context**: Audit Findings C & F showed silent VNPT fallback and failed rollouts exported as `physics_gate_verified: True`.
- **Decision**: Tag every VNPT call with `LIVE_VNPT`, `LOCAL_HEURISTIC`, or `MOCK_CONTRACT` and record latency/status/schema validation. Block any rollout with `passed=False` from verified `lerobot_v21` exports and verified Experience Vault; store failures in separate quarantine storage (`quarantine_failures.json`).

## ADR-006: MuJoCo Elliptic `condim=6` Contact & Rate-Limited Servo Gripper (Cycle 1)
- **Context**: Initial pyramidal contact (`condim=4`, `noslip=0`) suffered gravity slip during lift/transport (`1/10` teacher demos); adding `noslip` produced `197 N` impulse spikes.
- **Decision**: Controlled 6-config × 10-seed physics sweep selected `condim="6"`, `cone="elliptic"`, `impratio="20"`, `noslip_iterations="0"`, `<equality><joint>` rack-and-pinion coupling, `armature="0.02"`, `forcerange=±14N`, plus rate-limited servo close/open (`max_dgrip=0.30/step`).
- **Outcome**: Teacher demo reliability rose from `1/10` to `10/10`, and normal grasp contact forces settled at `15–20 N` with zero `QACC NaN` during smoke tests.

## ADR-007: Clear-View Side Retreat & Velocity-Matched Approach Steps (Cycle 1)
- **Context**: Cycle 1 smoke test caught `170 N` diagonal modem slam when `APPROACH` from `q_home` exceeded `SafetyConfig.max_step_delta_m=0.032` and left the gripper 8 cm short laterally; vertical retreat kept the arm occluding `overhead_cam`.
- **Decision**: Park `q_home` inside workspace bounds (`[-0.11, -0.22, 0.26]`) out of camera center view; increase `APPROACH` to `24` steps and `TRANSPORT` to `26` steps with settle-gates; retreat empty-handed to side vantage `[-0.10, -0.22, 0.25]`; skip overhead self-occlusion checks when the gripper directly shields the object/tray; smooth soft-force damping from `0.35x` to `0.72x`.
- **Outcome**: `object_centric_no_recovery` jumped `0/4 -> 4/4` (full `35/40 = 87.5%`), `vmimic_v10_full_rgb_camera` jumped `0/4 -> 4/4` (full `38/40 = 95.0%`), `exp6` jumped `0/4 -> 2/4 -> 3/4` (full `24/30 = 80.0%`).

## ADR-008: Honest Claim Scope for Failure Memory & Experience Retrieval (Cycle 2)
- **Context**: Full Exp 3 showed `recovery_with_memory` (`21/50 = 42.0%`) vs `recovery_no_memory` (`20/50 = 40.0%`) vs `recovery_shuffled_memory` (`16/50 = 32.0%`) vs `no_recovery` (`1/50 = 2.0%`).
- **Decision**: Describe the Failure Memory accurately as **experience-based recovery retrieval** (not weight-level continual learning). Clearly report that autonomous BT recovery yields a decisive **+40 pp** gain, while memory retrieval currently yields a directional **+2 pp** over `no_memory` and **+10 pp** over `shuffled_memory` (not yet statistically significant at `n=50`).
