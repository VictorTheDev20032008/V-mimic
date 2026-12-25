# V-Mimic v10.1 — Technical Proposal (VNPT AI Hackathon 2026 · The Dreamer · Problem 05)

> **Older version (24/12/2026).** The current submission is [proposal_v_mimic_full_en.md](../../proposal_round1/proposal_v_mimic_full_en.md). New measurements are at the top of [BENCHMARK_RESULTS.md](./BENCHMARK_RESULTS.md).

## 1. Executive Summary
**V-Mimic v10.1** is a **simulation-based Physical AI prototype** for **preparing and sorting Internet equipment kits at VNPT service centers** (Wi-Fi modem, 12V power adapter, cable pack, SIM kit) under **changing sorting rules**.

Built directly from an independent Codex audit (`V-Mimic-audit.zip`, 17 issues `I1`–`I17`), v10.1 prioritizes operational reliability, fair evaluation, and scientific honesty over inflated headline metrics:
- **Lock-free Emergency Stop**: `400/400` randomized E-stop timings across 4 execution paths achieved `0` post-latch motion commands and `0` ticks observed delay; concurrent stop requests bypass `STATE_V10.lock`.
- **Immutable Skill Bundle Gate**: HTTP `409` blocks `REJECTED`, `DEPRECATED`, `EXPERIMENTAL`, unsupported-embodiment, tampered-checkpoint, or mutated-rule bundles from normal execution.
- **Zero Silent Goal Substitutions**: `40/40` clear paired opposite-objective layouts achieved `100%` goal accuracy; `24/24` conflict/ambiguity/missing-tray/malformed-LLM/stale-session cases paused safely before motion.
- **Independent Keyed Evaluation**: Separates `ordinary_success`, `clean_completion`, `unsafe_execution`, `wrong_target_placement`, `abstention`, and `invalid_physics_trial`, reconciling **`480/480`** JSONL trace rows with zero mismatches.

## 2. Architecture & Safety Boundary
1. **Vietnamese Language Adapter (`VNPTAIAdapter`)**: Explicit per-call `provider_audit` (`LIVE_VNPT` | `LOCAL_HEURISTIC` | `MOCK_CONTRACT`, `fallback_triggered`, `schema_valid`). Never controls motors directly.
2. **Goal Teaching & Conflict Engine (`goal_teaching.py`, `active_clarifier.py`)**: Three matched modes (`manual_config`, `demo_derived`, `demo_plus_vi_confirm`) with demo-vs-language conflict checks, negation/contradiction guards, and missing-target abstention.
3. **Unified Supervisory Boundary (`SafeExecutionBoundary`, `RuntimeSafetyMonitor`, `recovery_bt.py`)**: Single command gate wrapping normal execution, `act_mini_guided`, `raw_replay`, settle gates, retreats, recovery, and operator-exposed teacher demos.
4. **Lightweight Imitation Policy (`ObjectCentricACTPolicy`, 190,373 CPU params)**: Episode-level train/val split (`6` train / `2` val eps, `zero_episode_overlap = true`), SHA-256 provenance inside `.pt`, loaded securely with `weights_only=True`.
5. **Formal Supervisory Checker (`formal_verifier.py`)**: Shared 32-rule declarative spec generating both Python BFS (`325` states, `814` transitions, **P1–P7 true**) and UPPAAL XML. Official `verifyta` is unavailable on PATH (`uppaal_equivalence_claim = WITHDRAWN_VERIFYTA_UNAVAILABLE`). Not a physical safety certification.

## 3. Verified Results & Honest Negative Findings
- **Fresh Held-Out Generalization (`n=40`, seeds `5100..5139`)**: `ordinary_success` `97.5%` (`manual_config`), `97.5%` (`demo_derived`), `100.0%` (`demo_plus_act`) in privileged mode; `92.5%–95.0%` in RGB-D camera mode (`1.42 mm` mean XY error).
- **Honest Caveats**:
  - `clean_completion` dropped to `2.5%–5.0%` once un-averaged substep `peak_transient_force_n` caught rigid-box contact spikes (`p50 = 65.7–68.1 N > 38 N` vs smoothed `p50 = 19.7–20.3 N`).
  - **No demonstrated advantage** of ACT-mini or Failure Memory retrieval over the configured deterministic baseline on a single fixed goal (`McNemar p = 1.0`).
  - **Live VNPT endpoints** (`VNPT_API_KEY` unset), **human operator time study** (`5 participants x 8 rule changes`), **Docker clean rebuild**, **camera lighting robustness (B2)**, and **real hardware validation (C1)** remain **`UNVERIFIED`**.

## 4. Licensing, Ownership & Security Inventory (`I12`)
- **No root `LICENSE` file exists** — project owner must establish licensing before redistribution.
- Observed key licenses in environment:
  - `assets/shadow_hand/LICENSE`: **Apache-2.0**
  - `mujoco 3.3.7`, `mediapipe 0.10.21`, `opencv-python`, `torch 2.14.1+cpu`: **Apache-2.0** (with BSD/BSL components in torch)
  - `fastapi`, `pydantic`, `pytest`: **MIT**
  - **Legal review required if distributing binaries**: `quadprog 0.1.13` (**GPLv2+**), `qpsolvers 4.14.0` (**LGPLv3**), `pynput 1.8.2` (**LGPLv3**).
- Pre-existing v9.0 baseline vs v10.0/v10.1 competition work are clearly separated by Git history (`8eb66bfc` vs `feat/v10.1-audit-driven-upgrade`). Confirm eligibility and IP clauses with VNPT hackathon organizers.
- No secrets committed; no real customer media used.
