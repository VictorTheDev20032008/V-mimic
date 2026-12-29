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

---

## 6. v10.2 Overnight Hardening Update (27–28/12/2026) (`VERIFIED · SIMULATION_ONLY`)

Reproducible evidence saved in `outputs/v10_1_benchmarks/sim2real_gauntlet_v10.json` (`python -m src.vmimic_v10.sim2real_gauntlet_v10`, `124` real MuJoCo trials, `SIMULATION_ONLY`, `hardware_validated=false`).

### 6.1 Measured Before-vs-After Improvements
- **Table-pick transient contact spikes (`seeds 5100..5109`, all 4 kit items = `40` trials/arm, `PRIVILEGED_SIM`)**:
  - **`vnpt_arm_7dof`**: `> 38 N` transient spikes dropped from **`38–39/40`** (v10.1 Exp A, `p50=65.7–68.1 N`, `max=1386.6 N`) and **`22/40` (`55.0%`)** (25/12/2026 carry-speed update) down to **`0/40` (`0.0%`, 95% Wilson CI `[0.0%, 8.8%]`)** (`p50=13.04 N`, `p95=18.47 N`, `max=37.77 N`). Ordinary success reached **`40/40` (`100.0%`, CI `[91.2%, 100.0%]`)** and strict `clean_completion` reached **`39/40` (`97.5%`, CI `[87.1%, 99.6%]`)**. Fragile `<= 22 N` 10 ms rolling wrench compliance reached **`19/20` (`95.0%`, `p50=10.26 N`, `p95=11.78 N`)** (`vnpt_modem`: `10/10` clean, `max=11.06 N`).
  - **`compact_arm_6dof`**: Ordinary success rose from `37/40` (`92.5%`) to **`40/40` (`100.0%`, CI `[91.2%, 100.0%]`)**, strict `clean_completion` reached **`38/40` (`95.0%`, CI `[83.5%, 98.6%]`)**, and `> 38 N` transient peaks dropped to **`2/40` (`5.0%`, CI `[1.4%, 16.5%]`)** (`p50=16.07 N`, `p95=29.34 N`, `max=93.14 N`). Fragile `<= 22 N` 10 ms rolling wrench compliance reached **`18/20` (`90.0%`, `p50=10.42 N`, `p95=30.63 N`)**.
- **Sim-to-Real `T0–T4` Robustness Gauntlet (`RGB_CAMERA_PERCEPTION`, paired CRN seeds `6000..6008`, zero privileged reads)**:
  - **T0 (Nominal)**: `9/9` (`100.0%`, CI `[70.1%, 100.0%]`) ordinary & clean; transient `p50=10.33 N`, `p95=10.79 N`; rolling 10 ms `p50=10.22 N`, `p95=10.32 N`; `0` spurious aborts.
  - **T1 (Moderate shift: `0.72x–1.20x` lighting + pose/tray jitter)**: `9/9` (`100.0%`, CI `[70.1%, 100.0%]`) ordinary & clean; transient `p50=10.37 N`, `p95=12.45 N`; rolling 10 ms `p50=10.22 N`, `p95=11.17 N`; `0` spurious aborts.
  - **T2 (Adversarial shift: `0.60x` lighting + `±25%` mass/friction + clutter + white lookalike w/o LED + noise)**: `9/9` (`100.0%`, CI `[70.1%, 100.0%]`) ordinary & clean; transient `p50=10.46 N`, `p95=11.53 N`; rolling 10 ms `p50=10.37 N`, `p95=11.18 N`; `0` spurious aborts. (Resolves prior v10.0 lighting/lookalike audit weakness **in simulation**.)
  - **T3 (Mid-flight perturbations: `3/3` drop, `3/3` obstacle, `3/3` tray swap; `9/9` fired)**: `9/9` (`100.0%`, CI `[70.1%, 100.0%]`) ordinary & clean; transient `p50=12.50 N`, `p95=18.56 N`, `max=21.10 N`; rolling 10 ms `p50=11.18 N`, `p95=15.23 N`, `max=17.47 N`; `0` spurious aborts.
  - **T4 (Terminal faults: `4/4` `camera_freeze` + `4/4` real MuJoCo actuator-disabled `dead_gripper`)**: **`100.0%` `ABORT_FAULT` recall (`8/8`, CI `[67.6%, 100.0%]`)**, **`100.0%` precision**, and **`0.0%` (`0/36`) spurious aborts across T0–T3**.
- **UPPAAL CTL & Urgent Channel Fix**: Added `urgent broadcast chan estop_tick;` and `estop_tick!` sync on all 7 `estop_override` transitions plus `retries_exhausted`/`recovery_plan_ready` assignment parity (`325` BFS states preserved, `7/7` properties `PASS`).
- **KnowNo Split Conformal Clarifier & ISO 10218-2:2025 Audit**: Added finite-sample `ConformalCalibrator` (`n_cal=29`, `alpha=0.05 -> 95%` finite-sample coverage guarantee) and `GET /api/v10/compliance/iso10218` (`SIMULATION_SUPERVISORY_AUDIT`, `hardware_certified=false`, updated to `Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP` while retaining `compliant_decree_13`).
- **Pytest MuJoCo `Nan, Inf` Warning Audit**: All 6 MuJoCo `Nan, Inf` lines emitted during full `pytest tests` are **intentional negative tests** in `tests/test_parcel_pipeline.py` (`test_gate_marks_the_trial_invalid_when_mujoco_reports_bad_qacc` injecting `qvel=1e12` -> 2 warnings, and `test_nan_physics_ends_the_episode_as_invalid_instead_of_crashing` injecting `qpos=math.nan` -> 4 warnings). Zero unintentional QACC warnings occurred across the `124`-trial v10.2 gauntlet.

### 6.2 Open Limitations & Remaining Gaps (Unchanged / Honestly Preserved)
- **Remaining `compact_arm_6dof` & fragile `sim_kit` contact outliers (`hardware_gap`)**: In the 40-trial table-pick benchmark, `compact_arm_6dof` still hit `> 38 N` transient peaks on `2/40` trials (`vnpt_modem` seeds `5105` [`93.14 N` transient / `81.36 N` rolling] and `5108` [`55.10 N` / `27.96 N`]) due to tighter jaw opening (`0.045 m` vs `0.048 m` on 7-DOF), and `vnpt_arm_7dof` exceeded the `22 N` fragile rolling ceiling on `1/20` fragile trial (`sim_kit` seed `5102`: `25.52 N` rolling, `37.77 N` transient). Both are flagged `hardware_gap` by the 4-bucket autopsy and require softer physical pad compliance / embodiment-specific grasp clearance.
- **4-item tight-margin kit packing**: While 3-item kits (`vnpt_modem`, `power_adapter`, `cable_pack`) fit the `220×140×17 mm` box with `~12 mm` finger clearance, 4-item packing remains tighter-margin and is not yet physically dry-fit tested.
- **Official UPPAAL `verifyta` binary**: Still not installed on PATH; `uppaal_cli_verified` remains honestly `False` (`WITHDRAWN_VERIFYTA_UNAVAILABLE`).
- **Live VNPT AI endpoints**: Real API keys are unavailable until Round 2 (`29/12/2026`); live endpoints remain unverified against production servers (only `LOCAL_HEURISTIC`, `LOCAL_ESTIMATE` unit economics, and `httpx.MockTransport` contract tests have run).
- **Physical robot, printed fixture, & human pilot**: Zero physical robot validation, zero physically printed kitting box (`docs/v10.1_upgrade/HARDWARE_FIXTURE_SPEC.md` is `SIM_VERIFIED_PRINT_SPEC` only), and zero live human operator pilot (`5 × 2` kit trials / real webcam pointing / real microphone speech). **Zero hardware certification or labor-savings claim is made.**
