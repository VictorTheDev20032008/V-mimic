# Experiments Log

## Baseline (v9.0, commit `af30650`) — Verified Test & Artifact Record
- **Baseline regression test suite (`tests/test_pipeline.py`)**: **21 passed, 0 failed, 5 warnings in 131.38s (0:02:11)** on Python 3.10.22 / MuJoCo 3.3.7 / robosuite 1.5.2 / torch 2.14.1+cpu.
- **Finding B direct zero-demo diagnostic (`src/14_voice_intent_repair.py`, `ball_sorting_miss`)**:
  - `max_abs_diff(repaired_broken_demo, repaired_all_zeros_demo)`: `arm_l=0.0`, `hand_l=0.0`, `arm_r=0.0`, `hand_r=0.0`.
  - Reported `style_preservation_pct`: `95.2` (broken demo) vs `76.0` (all-zeros demo).
- **Existing recorded JSON artifacts in `outputs/`** (read directly, NOT fabricated):
- `outputs/benchmark_v1/ablation_results.json`:
  - `pickplace_can`: 5/5 (100.0%, tiny n=5)
  - `cross_embodiment_lift`: 8/10 (80.0%, tiny n=10)
  - `ablation_closed_loop` (12 unseen trials, MLP 128x128): raw 2 demos = 0/12 (0.0%), 25 unfiltered = 5/12 (41.7%), 25 physics-gated = 11/12 (91.7%)
  - `ood_robustness_t0_t3` (10 trials/tier): T0=80%, T1=70%, T2=100%, T3=80%
  - `dexarm_22dof_multiskill`: 20/20 (5/skill, handcrafted controller)
  - `dexarm_22dof_ood_gauntlet`: 12/12 (4/tier, handcrafted controller)
  - `shadow_24dof_dexterous_skills`: 18/20 (5/skill, handcrafted controller)
  - `shadow_24dof_ood_gauntlet`: 11/12 (4/tier, handcrafted controller)
- `outputs/benchmark_v1/v90_repair_and_recall_ablation.json`:
  - `say_hi_broken_cv`: raw 0/12 (0.0%) -> repaired 20/20 (100.0%, template-dominated 86%/14%, scored on commanded arrays)
  - `ball_sorting_miss`: raw 0/12 (0.0%) -> repaired 13/20 (65.0%, hardcoded 7-phase trajectory replacing demo)

## Pending v10.0 Controlled Experiments (Disjoint Seeds: Train 1000–1099, Val 2000–2049, Test 3000–3099)
- Exp 1: Main Generalization Comparison (60 unseen held-out trials per variant)
- Exp 2: Demonstration Contribution Ablation (50 unseen held-out trials per variant)
- Exp 3: Disturbance Recovery & Failure Memory Ablation (60 disturbance trials per variant)
- Exp 4: Active Hypothesis Clarification & Vietnamese NLU (50 ambiguous/swapped-tray trials per variant)
- Exp 5: Adversarial Runtime Safety & Formal Verification Suite (50 safety trials)
- Exp 6: Cross-Embodiment Zero-Shot Transfer (`vnpt_arm_7dof` -> `compact_arm_6dof`, 40 unseen trials)
