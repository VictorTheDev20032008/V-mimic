# V-Mimic v10.1 — Honest Negative Results & Open Limitations

This document preserves **failed hypotheses, negative ablations, and unverified areas** verbatim instead of hiding or tuning them away.

## 1. Rigid-Body Transient Contact Impulse Spikes (`VERIFIED`)
- **Update 25/12/2026**: with the carry-speed cap, clean runs rose to 89/115 (7-DOF, ground-truth poses). Peaks above 38 N remain in 22/40 picks from the table, against 4/75 moves between trays. The finding below describes the earlier run.
- **Finding**: While 3-substep smoothed wrist F/T stayed around `p50 = 19.7–20.3 N`, un-averaged substep `peak_transient_force_n` exceeded the `38.0 N` hard threshold in **38–39 / 40** trials of Exp A (`p50 = 65.7–68.1 N`, `p95 = 130.5–494.6 N`, `max = 1386.6 N`). Consequently, strict `clean_completion` dropped to **`2.5%–5.0%`** (vs `92.5%–100.0%` `ordinary_success`).
- **Interpretation**: MuJoCo stiff parallel-jaw contact (`solref=0.008`, `solimp=0.95 0.99`) generates single-substep numerical impact spikes when pads snap closed onto a rigid box or corner. A real cobot demo or future v10.2 sim needs softer pad compliance + velocity-ramped grip closure before claiming transient peak compliance.

## 2. No Demonstrated Imitation-Learning Advantage Over Configured Planner (`VERIFIED`)
- **Finding**: Under matched observations and safety shields (Exp A, `n=40`), `priv_demo_derived` (`97.5%` ordinary, `5.0%` clean) and `priv_demo_plus_act` (`100.0%` ordinary, `2.5%` clean) showed **no statistically significant gain** over `priv_manual_config` (`97.5%` ordinary, `5.0%` clean; McNemar `p = 1.0`).
- **Interpretation**: On a single fixed pick-and-place goal, a configured deterministic planner is simpler, faster (`1.17 s` vs `2.91 s` with ACT-mini), and equally capable. The realistic product value lies in **safe rule disambiguation, abstention, and auditability**, not claiming ACT beats a planner.

## 3. No Demonstrated Failure-Memory Retrieval Advantage (`VERIFIED`)
- **Finding**: In Exp D (`n=50`, `200/200` verified injections), `recovery_with_memory` (`62.0%` ordinary, `6.0%` clean, `13` collisions) was **identical** to `recovery_no_memory` (`62.0%` ordinary, `6.0%` clean, `13` collisions; McNemar `p = 1.0`). `recovery_shuffled_memory` dropped to `52.0%` ordinary (`34` collisions), confirming wrong memory hurts, while valid memory matched the deterministic prior.
- **Decision**: Retain deterministic safe recovery as the default; treat Failure Memory retrieval as experimental until paired gain >= `5 pp` with lower 95% CI > 0 is demonstrated on richer multi-context faults.

## 4. `QACC` Instability Warnings During Abrupt E-Stop Stress (`VERIFIED`)
- **Finding**: `0` QACC warnings occurred across all `480` tracked rows of Exp A and Exp D. However, **14 `WARNING: Nan, Inf or huge value in QACC`** lines appeared on stderr during the `400`-trial Exp C abrupt E-stop gauntlet (where `MuJoCoWarningTracker` was not attached per trial).
- **Note**: Real physical stops require damped hardware brakes and independent safety relays; simulator E-stop immediately halts `step_eef` calls.

## 5. External & Human-Study Items (`UNVERIFIED`)
- **Live VNPT AI endpoints**: Unverified (`VNPT_API_KEY`, `VNPT_API_BASE_URL` unset). Only offline `LOCAL_HEURISTIC` and `httpx.MockTransport` contract tests were executed (`v10.1`); in `Parcel Sorting`, `VNPTBrain` has **0 mock tests** yet (only SmartVoice `/transcribe` is mocked).
- **Human operator efficiency (`5 participants x 8 rule changes`) / Round 2 kit trial (`5 × 2 kits`)**: Not run. **Zero labor-savings claim** is made.
- **Official UPPAAL `verifyta`**: Binary not found on PATH; equivalence claim explicitly withdrawn *(also note 25/12/2026 audit: two exported CTL queries conflict with the `env_estop_raise` self-loop and must be updated before running `verifyta`)*.
- **Disturbed runs update (25/12/2026)**: After the carry-speed cap and slow-lift retreat fix (`disturbed_results.json`), recovery rose from `31/50` (`62.0%`) to **`44/50` (GT, clean `23/50`)** and **`42/50` (camera, clean `16/50`)**. Failure memory still shows no proven gain over deterministic recovery (`p = 1.0`).
- **Talk & Point + Parcel Sorting caveats (25/12/2026)**: Pointing was measured only on a 3D-rendered Shadow Hand (`28/120` single gestures unread, `84/160` pairs unread, `0` misread; untested on real hands/webcams/speech). Parcel Sorting uses simulated poses (no camera yet), live Gemini (`gemini-3.5-flash-lite`) was tested on only 2 commands (`5/5` HTTP 200 prior to review fixes), and Docker lacks font packages for `textures.py`.
- **Camera lighting / lookalike robustness (B2)**: Known v10.0 audit weakness (brightness drop `*0.72` / recolored white distractor) not yet re-engineered; deferred outside Option A scope.
- **Physical robot validation (C1)**: Not performed. Simulation only.
