# Architectural Decision Records (ADR)

## ADR-001: Preserve v9.0 Compatibility Surface Alongside v10 Engine
- **Context**: `tests/test_pipeline.py` enforces 21 regression assertions including `len(ws.WORKSTATION_MAPS) == 5`, `GET /health` `"version": "9.0"`, and `?v=9.0` in `index.html`.
- **Decision**: Implement v10 capabilities in dedicated package `src/vmimic_v10/`, mount routes under `/api/v10/`, add a 4th UI tab powered by `v10_station.js?v=10.0`, and fix core defects in `01`/`13` backward-compatibly.
- **Trade-off**: Slight coexistence of legacy v9 demos and v10 VNPT station, but zero regressions and clear before-vs-after comparison for judges.

## ADR-002: Select VNPT Internet Equipment Preparation Station as Hero MVP
- **Context**: Official VNPT AI Hackathon 2026 Problem 05 targets service centers, retail stores, and transaction points. Existing v9.0 maps (`ball_sorting`, `control_panel`, `pour_lab`) feel generic/industrial.
- **Decision**: Build a dedicated MuJoCo station packing Fiber Internet customer kits (`vnpt_modem`, `power_adapter`, `cable_pack`, `sim_kit`) into configurable trays (`tray_red`, `tray_blue`) with distractor items, dynamic obstacles, and a restricted human handover zone.
- **Trade-off**: Directly mirrors VNPT telecom retail operations while testing rigid-body manipulation, fragile force limits (modem 22N), tray ambiguity, and safety.

## ADR-003: Object-Centric ACT-mini (CVAE + Transformer) Over ResNet Vision ACT / Diffusion
- **Context**: Host is CPU-only (i7-1255U, no CUDA). Training ResNet-18 vision ACT or Diffusion Policy on CPU takes hours per run.
- **Decision**: Train a genuine miniature ACT (CVAE encoder + 2-layer Transformer Encoder-Decoder + learned chunk queries + temporal ensembling, ~140K params) over a 26-D translation/yaw-invariant object-centric observation vector sourced from either our real overhead RGB-D camera detector or privileged simulator state (explicitly labeled!).
- **Trade-off**: Achieves fast (<30s) CPU training, reproducible ablation across seeds, and genuine closed-loop neural chunk prediction, while transparently benchmarking the RGB-D perception gap vs privileged state.

## ADR-004: Zero-LLM Runtime Safety + Exhaustive Discrete Model Checking
- **Context**: LLMs can hallucinate or time out; high-frequency control and safety must remain deterministic and independently verified.
- **Decision**: Keep `RuntimeSafetyMonitor` purely deterministic with independent authority over E-stop, human zone pause, workspace bounds, force ceilings, and mid-air release prevention. Verify the discrete supervisory automaton exhaustively with BFS/CTL in Python (`formal_verifier.py`) and export matching UPPAAL `.xml`/`.q` models.
- **Limitation (explicit)**: Verification proves properties of the abstract discrete supervisor, NOT physical safety across unmodeled real-world dynamics.

## ADR-005: Strict API Mode Transparency & Quarantine Gate
- **Context**: Audit Findings C & F showed silent VNPT fallback and failed rollouts exported as `physics_gate_verified: True`.
- **Decision**: Tag every VNPT call with `LIVE_VNPT`, `LOCAL_HEURISTIC`, or `MOCK_CONTRACT` and record latency/status/schema validation. Block any rollout with `passed=False` from verified `lerobot_v21` exports and verified Experience Vault; store failures in separate quarantine storage for learning-from-failure.
