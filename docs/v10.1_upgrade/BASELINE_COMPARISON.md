# V-Mimic v10.1 — Baseline Comparison (Frozen v10.0 vs v10.1)

> **Important**: Frozen `outputs/v10_benchmarks/benchmark_results.json` was NEVER modified. v10.1 introduces stricter physical checks (`full_footprint_contained`, `physically_detached`, `settled_stable`, un-averaged `peak_transient_force_n`) and matched-information baselines on **fresh held-out seeds `5100..5139`** (disjoint from v10.0 `3000..3899` and Codex audit `4000..4399`).

## 1. Why Headline Percentages Changed Honestly
| Metric | Frozen v10.0 (`3000..3039`, legacy scorer) | v10.1 (`5100..5139`, strict scorer) | Explanation |
|---|---|---|---|
| Privileged full system (`demo + ACT`) | `40/40 (100.0%)` | **`40/40 (100.0%)` ordinary** / **`1/40 (2.5%)` clean** | Un-averaged `peak_transient_force_n` (`p50=66.0 N`, `max=561.1 N`) caught rigid-box contact impulse spikes hidden by v10.0's 3-substep F/T averaging (`smooth_p50=19.7 N`). |
| RGB-D Camera full system (`demo + ACT`) | `38/40 (95.0%)` | **`38/40 (95.0%)` ordinary** / **`2/40 (5.0%)` clean** | Consistent `95.0%` physical placement (`1.416 mm` mean XY error), honest transient-force flag. |
| Raw Motion Replay | `3/40 (7.5%)` (unshielded) | **`3/40 (7.5%)` ordinary** / **`0/40 (0.0%)` clean** | Now routed through `SafeExecutionBoundary` (stops immediately on E-stop; `110` force violations logged). |
| Configured Deterministic Planner (`manual_config`) | `39/40 (97.5%)` (unmatched, hardcoded 0s) | **`39/40 (97.5%)` ordinary** / **`2/40 (5.0%)` clean** (matched!) | Fair comparison confirms NO proven imitation-learning advantage over a configured planner on a fixed known goal (`McNemar p = 1.0`). |
| Missing `tray_red` safety | Silently placed in `tray_blue` (`passed=True`) | **`ABSTAIN_MISSING_TARGET` (`0` cmds, `0` silent subs)** | Fixed `I7`. |
| Raw replay under pre-latched E-stop | Executed `116` steps -> `SUCCESS` | **`0` steps -> `ESTOP`** (`100/100` trials, `max_ticks=0`) | Fixed `I1`. |
| Concurrent E-stop during `/execute` | Blocked behind lock until step `128` (`0.41-3.09s`) | **Lock-free immediate halt (`<= 2` steps, `< 0.25s`)** | Fixed `I2`. |
| Rejected vault skill execution | Executed `128` steps | **HTTP `409 Conflict`, `0` steps** | Fixed `I5`. |
| ACT-mini val split overlap | `100%` episode overlap (`137/137` val windows) | **`0%` overlap** (`6` train eps / `2` val eps) | Fixed `I6`. |

## 2. Core Takeaway
`INFERRED`: v10.1 does **not** claim higher headline placement percentages than v10.0. Its concrete engineering gain is **trustworthiness**: enforced emergency stop, blocked unverified skills, zero silent goal substitutions, leak-free validation, matched controls, and honest disclosure of transient force spikes and negative ablation results.
