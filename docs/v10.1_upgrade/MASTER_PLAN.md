# V-Mimic v10.1 — Master Plan (Audit-Driven Engineering Upgrade)

- **Branch**: `feat/v10.1-audit-driven-upgrade`
- **Base Commit (Frozen v10.0)**: `8eb66bfc1d124b2a1c28c18ea63d91399d5c8480` (`feat/v10-physical-ai-upgrade`)
- **Primary Input**: Independent Codex audit (`V-Mimic-audit.zip`, 17 issues `I1`–`I17`)
- **Selected Scope**: **Option A** (Goal teaching, controlled planner, operational safety, honest evaluation & abstention) + targeted **B1** fixes (`I8` predicate-gated fault injection & `I16` non-overlapping tray geometry).
- **Hardware / Compute**: Windows 10, CPU-only (`i7-1255U`, 15.7 GB RAM), `.venv` Python 3.10.22, MuJoCo 3.3.7, PyTorch 2.14.1+cpu. `verifyta` is NOT installed on PATH.

## Preservation & Hard Constraints
1. Preserve all 33 existing regression tests (`tests/test_pipeline.py` 21 + `tests/test_v10_*.py` 12) untouched and passing.
2. Preserve frozen `outputs/v10_benchmarks/` and `proposal_round1/` untouched. Store v10.1 benchmark artifacts in `outputs/v10_1_benchmarks/` and docs in `docs/v10.1_upgrade/`.
3. Preserve untracked runtime files (`MUJOCO_LOG.TXT`, `outputs/experience_vault/`, `outputs/v10_vault/`).
4. Never push, merge, call paid APIs, fabricate live API responses, claim physical safety certification, or claim unmeasured labor savings.

## Milestones
- **Step 0**: Branch creation, baseline 33-test verification, independent defect reproduction (`I1`, `I2`, `I4`, `I5`, `I6`, `I7`, `I10`, `I13`, `I15`, `I16`).
- **Step 1 (P0-A2 — Safety)**: Unified `SafeExecutionBoundary`, lock-free `threading.Event` cancellation/E-stop, immutable Verified Skill Bundle eligibility gate, truthful strategy reporting, interior provenance hashing & release requirement (`I13`), shared-spec formal verifier & UPPAAL export (`I10`), 400+ randomized E-stop timing tests + negative tests.
- **Step 2 (P0-A1 — Evaluation & Reproducibility)**: Upgraded `verify_task_success` (rotated footprint containment, physical detachment, settled stability, un-averaged transient peak force, other-tray detection), non-overlapping tray check (`I16`), independent `TaskObjective` + `IndependentTaskEvaluator`, `MuJoCoWarningTracker`, append-only JSONL traces with reconciliation, episode-level ACT split + checkpoint provenance (`I6`, `I15`), honest `/health` readiness & frame freshness (`I11`, `I17`).
- **Step 3 (P0-A3 — Goal Teaching & VNPT Transparency)**: 3 comparable modes (`manual_config`, `demo_derived`, `demo_plus_vi_confirm`), zero silent tray substitution (`I7`), conflict/ambiguity/missing-tray/malformed-LLM/stale-session pause & abstention, per-call VNPT AI provenance (`LIVE_VNPT` | `LOCAL_HEURISTIC` | `MOCK_CONTRACT`).
- **Step 4 (B1 fixes & v10.1 Independent Benchmark Suite)**: Fresh held-out seeds `5000..5999` (`outputs/v10_1_benchmarks/`), Exp A–F covering matched controls, ≥40 paired opposite-objective layouts, ≥24 conflict/ambiguity cases, 400+ randomized E-stop trials, predicate-gated disturbance recovery (`I8`, `I16`), 3 cold-start Studio demos, and simulated workflow step comparison (explicitly marking human time study `UNVERIFIED`).
- **Step 5 & 6 (Adversarial Self-Review & P1-A4 Bilingual Deliverables)**: Full regression suite, audit verification, and all 14 required docs under `docs/v10.1_upgrade/`.
