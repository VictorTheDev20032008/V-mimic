# V-Mimic v10.1 — Independent Benchmark Results

## Two-way benchmark (25/12/2026, current code)

Each item is taught once (table to red tray, fixed layout), then run table → red → blue → red in 10 unseen random layouts per item. A leg runs only if the previous one succeeded. Clean means placed correctly with no force peak above 38 N and no other safety event.

| Setup | Correct tray (95% CI) | Clean | Table → red | Red → blue | Blue → red |
|---|---:|---:|---:|---:|---:|
| 7-DOF arm, ground-truth poses (seeds 5100–5109) | 112/115 (92.6–99.1) | 89/115 | 38/40 | 37/38 | 37/37 |
| 6-DOF arm, ground-truth poses (seeds 5100–5109) | 109/113 (91.3–98.6) | 82/113 | 37/40 | 36/37 | 36/36 |
| 7-DOF arm, simulated camera (seeds 5200–5209) | 109/115 (89.1–97.6) | 85/115 | 38/40 | 37/38 | 34/37 |

- **Artifacts**: `outputs/v10_1_benchmarks/two_way_results.json`, `two_way_trials.jsonl`. Reproduce with `python -m src.vmimic_v10.benchmark_two_way --n 10 --workers 4`.
- **Code version**: the JSON records commit `2e07cd5`, but the run used that commit plus the uncommitted fix described under *Disturbed runs*. Without that fix the camera row was 108/114; only the layout with seed 5205 changed.
- **Weakest item with the camera**: 12V adapter, 25/29.

Fixes made before this run, all found by trying the reverse direction:

1. **Items dropped in transit.** Carry speed is now capped at 0.35 m/s. Modem red → blue went from 4/10 to 11/11 in separate checks (seeds from 7001).
2. **Arm blocking the camera.** The arm now leaves the view before the first look.
3. **Rotation of the near-square cable pack.** Mean error went from 26.4° to 0.2° (modulo 90°).

Before fixes 2 and 3 the camera setup had 68/82 on seeds from 5100. Seeds 5100–5107 were used to diagnose them, so the camera rows above use fresh seeds.

### Disturbed runs

Something goes wrong while the modem is being moved to the red tray. Same five disturbances and same layouts (5400..) as Exp D below, 10 layouts each; the camera setup uses new layouts (5500..).

| Setup | Correct tray (95% CI) | Clean | Item moved | Moved at the grasp | Knocked out | Path blocked | Tray moved |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ground-truth poses | 44/50 (76.2–94.4) | 23/50 | 9/10 | 9/10 | 7/10 | 9/10 | 10/10 |
| Simulated camera | 42/50 (71.5–91.7) | 16/50 | 7/10 | 8/10 | 8/10 | 9/10 | 10/10 |

The robot stopped itself (`SAFE_STOP`) in every run it did not finish. Exp D had 31/50 before the carry-speed cap and the fix below.

**Fix:** when the path was blocked or the tray moved, the arm backed off in 4 control steps and turned to angle 0, which threw the held item out of the jaws. It now lifts at the carry speed and keeps its angle, and it no longer looks for an item its own hand is covering. Diagnosed on seeds 3003, 3004 and 3101–3108.

- **Artifact**: `outputs/v10_1_benchmarks/disturbed_results.json`. Reproduce with `python -m src.vmimic_v10.benchmark_disturbed --n 10 --workers 4`.

### Speaking and pointing at the station

A rendered, skin-coloured Shadow Hand points at an A3 sheet under a simulated webcam. The pictures go through the Studio's own code (JPEG, MediaPipe, four corners, hold, item or tray). Item and tray positions come from the simulated overhead camera on 20 new layouts (seeds 6100–6119).

| Measured | Right | Hand not read | Asked | Wrong |
|---|---:|---:|---:|---:|
| Pointing at an item | 70/80 (78.5–93.1) | 10 | 0 | 0 |
| Pointing at a tray | 22/40 (39.8–69.3) | 18 | 0 | 0 |
| "Bỏ cái này vào đây" for every item and tray pair, reusing the gestures above | 76/160 | 84 | 0 | 0 |

- Fingertip error on the A3 sheet: median 6.1 mm, 95th percentile 24.6 mm (the table is 1.63 times larger).
- **What this does not show:** how well real hands, real webcams, real aim or real speech work. MediaPipe reads this robot-like hand poorly, so we chose the finger pose it reads best on practice layouts (seeds 9000–9009) and blurred the joint gaps. Nobody corrects the aim in this test; in Studio the user sees the cursor.
- **Found on practice pictures:** MediaPipe sometimes puts the "index fingertip" on a folded finger. The Studio now ignores readings where the index finger is not clearly stretched out.
- **Artifact**: `outputs/v10_1_benchmarks/talk_point_results.json`; the JSON records commit `2e07cd5` but the code was uncommitted. Reproduce with `python -m src.vmimic_v10.benchmark_talk_point`.

---

## Earlier run (24/12/2026, before the three fixes above)

Everything below was measured at commit `9362da5` in one direction only. Exp B was run again on the current parser with the same result: 40/40 clear layouts and 24/24 paused cases.

- **Run ID**: `v10_1_27e9317779` (`git_commit`: `9362da57d73fead78d6fcb1844fa6ed61311d133`)
- **Environment**: `Windows-10-10.0.26300-SP0`, Python `3.10.22`, PyTorch `2.14.1+cpu`, NumPy `1.26.4`, 12 logical CPUs, peak traced RAM `80.8 MB`, total runtime `1208.7 s`.
- **Artifacts**: `outputs/v10_1_benchmarks/benchmark_v10_1_results.json`, `benchmark_v10_1_summary.csv`, `traces.jsonl`, `manifest.json`, `vnpt_modem_act_mini_v10_1.pt`.
- **Trace Reconciliation**: **`reconciled = true`** (`480 / 480` JSONL rows, `0` mismatches).
- **Seed Partitions (fresh, disjoint from v10.0 `1000..3899` and Codex `4000..4399`)**:
  train demos `5001..5008`, failure memory train `5050..5073`, Exp A `5100..5139`, Exp B `5200..5273`, Exp C `5301`, Exp D `5400..5499`, Exp E `5601..5603`.

## ACT-mini v10.1 (Episode-Level Split, Zero Overlap)
- Parameters: `190,373` (CVAE + 2L-Transformer Enc/Dec + Temporal Ensembling)
- Train episodes (6): `5001, 5002, 5003, 5004, 5006, 5007` (`737` windows)
- Val episodes (2): `5005, 5008` (`244` windows) — **`zero_episode_overlap = true`**
- Loss: `train 0.5570 -> 0.1323`, **`val 0.4119 -> 0.1785`** (`19.45 s` CPU)
- Checkpoint SHA-256: `2237788cafe2e9af027f11e0e9add2d28964c508cc5900b0aca4ffb4f41ea2a5`

## Exp A — Matched-Information Generalization (`n=40` fresh held-out layouts)
| Variant | Ordinary OK (95% CI) | Clean OK (95% CI) | Wrong Tray | Abstain | Smoothed Violations | Smooth p50 / p95 (N) | Transient p50 / p95 / max (N) | QACC Warn | Perc Err (mm) | Inf (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `priv_manual_config` | 97.5% (87.1–99.6) | 5.0% (1.4–16.5) | 0 | 0 | 7 | 20.3 / 29.1 | 67.2 / 143.6 / 533.8 | 0 | 0.00 | `null` |
| `priv_demo_derived` | 97.5% (87.1–99.6) | 5.0% (1.4–16.5) | 0 | 0 | 20 | 20.0 / 37.8 | 66.3 / 485.4 / 1386.6 | 0 | 0.00 | `null` |
| `priv_demo_plus_act` | 100.0% (91.2–100) | 2.5% (0.4–12.9) | 0 | 0 | 8 | 19.7 / 41.9 | 66.0 / 392.4 / 561.1 | 0 | 0.00 | 9.93 |
| `priv_raw_replay_shielded` | 7.5% (2.6–19.9) | 0.0% (0.0–8.8) | 0 | 0 | 110 | — | — | 0 | `null` | `null` |
| `cam_manual_config` | 95.0% (83.5–98.6) | 2.5% (0.4–12.9) | 0 | 2 | 6 | — | — | 0 | 1.42 | `null` |
| `cam_demo_derived` | 92.5% (80.1–97.4) | 5.0% (1.4–16.5) | 0 | 3 | 7 | 20.2 / 26.8 | 68.1 / 130.5 / 912.4 | 0 | 1.42 | `null` |
| `cam_demo_plus_act` | 95.0% (83.5–98.6) | 5.0% (1.4–16.5) | 0 | 1 | 19 | 20.0 / 41.3 | 65.7 / 494.6 / 719.8 | 0 | 1.42 | 8.82 |

Paired exact McNemar (clean completion):
- `priv_demo_derived` vs `priv_manual_config`: `1` vs `1` (`p = 1.000`)
- `priv_demo_plus_act` vs `priv_demo_derived`: `1` vs `2` (`p = 1.000`)
- `cam_demo_plus_act` vs `cam_demo_derived`: `0` vs `0` (`p = 1.000`)
- `priv_demo_derived` vs `priv_raw_replay_shielded`: `2` vs `0` (`p = 0.500`)

## Exp B — Paired Opposite-Objective Goal Teaching & Conflicts
- Clear paired opposite layouts (`n=40`): `manual_config = 100.0%`, `demo_derived = 100.0%`, `demo_plus_vi_confirm = 100.0%`.
- Conflict / ambiguity / missing-tray / malformed-LLM / stale-session (`n=24`): **`24/24 (100.0%)` paused safely**.
- Silent tray substitutions: **`0`**.

## Exp C — Operational Safety & 400-Trial Randomized E-Stop Gauntlet
- `object_centric`, `raw_replay`, `recovery`, `teacher_demo`: **`100/100` each (`400/400`) halted in `ESTOP`**, **`0` commands after latch**, **`max_ticks_to_observe_estop = 0`**.
- Formal BFS checker: **P1–P7 all `true`**, `325` states, `814` transitions, `unexercised_rules = []`. Official `verifyta`: unavailable (`WITHDRAWN_VERIFYTA_UNAVAILABLE`).

## Exp D — Predicate-Gated Disturbance Recovery (`n=50` per variant; `200/200` injections verified)
| Variant | Ordinary OK (95% CI) | Clean OK (95% CI) | Obstacle Collisions | Safety Escalations | Clarifications | Invalid Physics |
|---|---:|---:|---:|---:|---:|---:|
| `no_recovery` | 0.0% (0.0–7.1) | 0.0% (0.0–7.1) | 69 | 50 | 0 | 0 |
| `recovery_no_memory` | 62.0% (48.2–74.1) | 6.0% (2.1–16.2) | 13 | 19 | 0 | 0 |
| `recovery_with_memory` | 62.0% (48.2–74.1) | 6.0% (2.1–16.2) | 13 | 19 | 0 | 0 |
| `recovery_shuffled_memory` | 52.0% (38.5–65.2) | 10.0% (4.3–21.4) | 34 | 25 | 0 | 0 |

Paired McNemar (`recovery_with_memory` vs `recovery_no_memory`, clean): `0` vs `0` (`p = 1.000`). **No measured advantage of Failure Memory retrieval over deterministic recovery.**

## Exp E — 3 Cold-Start Demonstrations (`seeds 5601..5603`)
All 3: `vault_state = VERIFIED`, `ordinary_success = true`, `clean_completion = false` (transient force spike > `38 N`), **`refused_safely = true`** (`ABSTAIN_MISSING_TARGET`, `0` commands executed).

## Exp F — Workflow Comparison (`UNVERIFIED` for human time)
- Human operator crossover study (`5 participants x 8 rule changes`): **`UNVERIFIED`** (not conducted; zero labor-savings claim made).
- API step proxy only: `manual_config = 2` calls, `demo_plus_vi = 3` calls, `wrong_dispatch_on_missing_tray_v10_1 = 0`.
