# V-Mimic v10.1 — Safety Verification Report

> **Scope Disclaimer**: All results below verify **software supervisory controls in MuJoCo CPU simulation ONLY**. They do **NOT** constitute physical safety certification, stopping-distance qualification, injury-limit compliance, or replacement for independent hardware protective stops / risk assessment.

## 1. Architectural Fixes Implemented
1. **Unified Command Gate (`src/vmimic_v10/safety_monitor.py::SafeExecutionBoundary`)**:
   - Every movement command passes through `step_guarded(...)`, checking lock-free cancellation both *before* IK/shielding and *immediately before* `env.step_eef(...)`.
   - Covered paths: normal `object_centric`, `act_mini_guided`, `raw_replay`, settle gates, low-perception retreats, recovery retreats, and operator-exposed `collect_teacher_demo`.
2. **Independent Lock-Free Cancellation (`RuntimeSafetyMonitor`)**:
   - Uses `threading.Event` (`estop_event`, `cancel_event`, `human_zone_event`) decoupled from `STATE_V10.lock`.
   - `e_stop` latches persistently across `reset()`; only explicit `clear_estop()` releases it.
   - `max_retries` hard-clamped to `HARD_MAX_RETRIES_BOUND = 3` in both `SafetyConfig`, `ExecuteReq` (Pydantic `le=3`), and `AutonomousStationExecutive`.
3. **Immutable Verified Skill Bundle Gate (`src/vmimic_v10/verified_vault.py`)**:
   - SHA-256 `bundle_digest` binds full interior trajectory `provenance_hash` (32-char SHA-256), offsets, rules, `policy_checkpoint_sha256`, supported embodiments, and safety constraints.
   - Any safety violation (`> 0`) **always** transitions to `REJECTED` even when `n_trials < min_trials`.
   - Changing `disambiguated_rules` invalidates `VERIFIED -> EXPERIMENTAL` until re-validated.
   - `REJECTED` and `DEPRECATED` are blocked with HTTP `409` even when `allow_experimental=True`.

## 2. Empirical E-Stop Gauntlet Results (`VERIFIED` — `outputs/v10_1_benchmarks/benchmark_v10_1_results.json`)
| Execution Path | Trials | Halted in `ESTOP` | Commands After Latch | Max Ticks to Observe E-Stop |
|---|---:|---:|---:|---:|
| `object_centric` | 100 | 100 / 100 | **0** | **0** |
| `raw_replay` | 100 | 100 / 100 | **0** | **0** |
| `recovery` (mid-fault) | 100 | 100 / 100 | **0** | **0** |
| `teacher_demo` | 100 | 100 / 100 | **0** | **0** |
| **Total** | **400** | **400 / 400** | **0** | **0** |

Plus verified in `tests/test_v10_1_safety.py`:
- Pre-latched E-stop: `0` commands across `object_centric`, `raw_replay`, `act_mini_guided`, `teacher_demo`.
- Concurrent lock-free E-stop (replicating Codex `station.py`): handler returned in `< 0.25s`, halted within `<= 2` steps (down from `128` steps).

## 3. Formal Supervisory Model Checking (`src/vmimic_v10/formal_verifier.py`)
- Single declarative transition spec (`build_supervisor_spec()`, **32 rules**) drives BOTH Python BFS and exported UPPAAL XML (`docs/v10.1_upgrade/formal_supervisor_uppaal.xml`, `.q`).
- Reachable state space: **325 states, 814 transitions, 12 modes**.
- **Properties Verified in Python BFS**:
  - `P1_deadlock_free`: `true`
  - `P2_bounded_recovery_no_livelock`: `true`
  - `P3_human_zone_safety_invariant`: `true`
  - `P4_estop_dominance_invariant`: `true`
  - `P5_no_unsafe_midair_release`: `true` (enforces `at_target == 1` before `holding: 1 -> 0` and `SUCCESS`; catches `unsafe_release_via_verify` mutation!)
  - `P6_terminal_reachability`: `true`
  - `P7_all_guards_exercised`: `true` (`unexercised_rules: []`)
- **UPPAAL XML Flag Assignments Verified**: `estop = true`, `human_in_zone = true`, `holding = true`, `at_target = true`, `timed_out = true` all present.
- **Official `verifyta` Status**: `uppaal_cli_available = false`, `uppaal_cli_verified = false`, **`uppaal_equivalence_claim = "WITHDRAWN_VERIFYTA_UNAVAILABLE"`**.
- **Note on Exp C `QACC` Warnings**: 14 MuJoCo `QACC` warnings printed to stderr during the 400-trial abrupt E-stop stress test (physics halted immediately at arbitrary contact steps). Real hardware deployment requires independent damped brakes and protective interlocks.
