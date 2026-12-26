# V-MIMIC: TEACH A ROBOT ONCE, RE-TASK IT BY TALKING
# Round 1 Idea Proposal, VNPT AI Hackathon 2026

> **Track:** 1, The Dreamer | **Problem:** 05, Physical AI for transaction points, retail stores and service spaces
> **Team:** [ĐIỀN TÊN ĐỘI] | **Leader:** [Họ tên - SĐT - Email]
> **Showcase and video:** [ĐIỀN LINK GITHUB PAGES / NETLIFY]

---

## 1. SUMMARY

Staff at VNPT service points (Vietnam's #1 fixed broadband provider, **~8.5M FTTH subscribers** across 63 provinces) and distribution hubs assemble modems, 12V adapters, cable packs and SIM kits under constantly changing plan rules. Hard-coded robots cannot keep up because every change requires an engineer.

**V-Mimic lets staff teach a robot once, then re-task it in Vietnamese without code.** When instructions are vague or conflict with what was taught, the robot pauses and asks instead of guessing. All video and speech processing runs domestically on **VNPT Cloud**, designed for **Vietnam's Law on Personal Data Protection No. 91/2025/QH15** and **Decree 356/2025/ND-CP** (effective 01/01/2026).

The platform unifies **three independently verified simulation modules** (**`268/268` automated tests passing** in MuJoCo):

* **Core VNPT Station (`v10.1`):** taught once from table to red tray, transfers both ways (red ↔ blue) on unseen layouts: **`112/115`** (7-DOF), **`109/113`** (6-DOF), **`109/115`** (RGB-D camera); **`24/24`** ambiguous/conflict cases paused; **`400/400`** lock-free emergency stops let zero commands through.
* **Parcel Sorting Extension (`/static/parcel.html`, featured in the main film):** Franka Panda sorting 6 parcels across 4 trays from multi-stage Vietnamese commands via an LLM guarded by an external physics layer — **`420/420`** held-out trials (`0` unsafe, `0.0 N` tray/obstacle collision), **`30/30` held-out** (`38/38` incl. `8` validation runs) hijacked-LLM false claims rejected and zero-drop E-Stop; live Gemini smoke test `5/5` HTTP 200 (2 commands).
* **5-Finger Research Foundation (`v9.0`):** bimanual 48-DOF Shadow Hand (`±180°` palm flip), voice-guided repair and **`LeRobotDataset v2.1`** export (separate research track, not yet connected to the counter station).

**Round 2** completes *kit creation by speaking and pointing*: "The Family kit is this, this and this, put them here." Studio already supports single-item speech + pointing (3D-rendered hand: `92/120` hit, `0` misread), and a standalone CLI kit prototype packs 3 items at `24/25` (section 6).

---

## 2. PROBLEM, MARKET CONTEXT AND USERS

### 2.1. The operational problem

Items stay the same while sorting rules keep changing by plan, promotion and counter layout:

| Option | When the rule or layout changes |
| :--- | :--- |
| Manual work | Every shift must be briefed again; mix-ups happen at peak hours. |
| Hard-coded robot | An engineer must edit and re-test code for every tray swap. |
| Motion replay | Fails once an item shifts (our simulation: only **3/40 = 7.5%**). |

### 2.2. Verified secondary market context (2024–2026)

* **VNPT scale:** #1 FTTH market share in Vietnam with ~8.5M subscribers and 100% commune coverage across 63 provinces; >=300 Mbps standard plans, XGSPON 10 Gbps and Wi-Fi Mesh 6 rolled out from 2025 (*VNPT / SGGP / GlobalData*).
* **Parcel & e-commerce surge:** Vietnam B2C e-commerce grew **\$25B (2024) → \$31–32B (2025, +25%)**; national parcel volume climbed **3.3B (2024) → 4.2B (2025, +27%, >4× vs. 2020; >90% e-commerce)** (*MOIT / VECOM / Vietnam Post*).
* **Rising labor cost:** **Decree 293/2025/ND-CP** (effective 01/01/2026) lifts regional minimum wages by **+7.2%** (Region I: **VND 5.31M/month**, **VND 25,500/hour**).
* **Automation gap:** global robot density hit a record **162 robots / 10,000 workers** (*IFR World Robotics*; Korea >1,000, Singapore >800); Vietnam trails sharply despite **12%–15% CAGR** (*Ken Research / 6Wresearch*), bottlenecked by robotics engineering shortages and **\$120–\$340/hour** teleoperation costs.

### 2.3. Target users

| User | Job to be done | V-Mimic value |
| :--- | :--- | :--- |
| Counter & hub staff | Update sorting rules during the shift | Speak Vietnamese; robot repeats and waits for approval |
| Branch / hub manager | Audit actions and stops | Per-run log: rule, force, physical verdict |
| VNPT technician / SI | Deploy one skill across sites | Immutable verified vault; altered/failed skills blocked (HTTP 409) |

### 2.4. What we do not know yet

We have **not interviewed VNPT counter staff**. Rule-change frequency, kit time and error rate remain assumptions to validate with our Round 2 mentor (`survey_validation_questions.md`).

---

## 3. SOLUTION, COMPETITION AND DIFFERENTIATION

### 3.1. Four-step workflow

1. **Teach once:** learn motion relative to item and tray, not fixed coordinates.
2. **Say the rule:** e.g., *"Always put modems in the blue tray"* or *"Move from red to blue"*.
3. **Confirm:** robot echoes its understanding; contradictions trigger an explicit choice.
4. **Execute and self-check:** re-grasp on slip; stop and explain when unsure.

### 3.2. Competitive comparison

Speech, pointing and demonstration have established prior art (*Put-That-There*, MIT 1980; *GIRAF*, CoRL 2023; *OKAMI*, *DexMimicGen*). We do not claim to be first; our contribution is combining them safely for Vietnamese service operations:

| Criterion | Hard-coded PLC | Teleop (ALOHA / VR) | Wearable (UMI / Sunday) | Heavy Sim (NVIDIA Isaac) | **V-Mimic Studio** |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Capture hardware | Real robot | \$10k–\$100k+ | \$500–\$5k | Vision Pro + GPU server | **\$0 (standard camera/webcam)** |
| Re-task without engineer | No | New demos needed | New demos needed | Complex | **Yes (Vietnamese speech)** |
| Mandatory ask on conflict | No | No | No | Not guaranteed | **Yes (24/24 paused)** |
| LLM touches motors directly | No | No | No | Optional | **No (external physics gate)** |
| Sovereign VN & Law 91/2025 | Local | Custom | Foreign cloud | Foreign stack | **VNPT Cloud + face blur** |

**Core principle:** the language model only proposes a rule or next step; verified skills and an independent physics safety gate authorize motion.

[FIGURE:station_strip.png|Figure 1. Simulation frames from the VNPT station. Taught only the red tray; moving to blue required no new teaching.]

---

## 4. AI METHOD AND VNPT AI ECOSYSTEM

**Why AI rather than hard-coded scripts?** Vietnamese instructions vary naturally (*negation, ambiguity, "this / it / here"*), items shift and rotate on unseen layouts, and conflict detection plus multi-skill / `LeRobot v2.1` expansion cannot be handled by rigid rules.

[FIGURE:station_architecture.png|Figure 2. Five-block pipeline. Every motion command passes through one `SafeExecutionBoundary`.]

| Block / Service | Role | Current honest status |
| :--- | :--- | :--- |
| **VNPT SmartVoice** | Vietnamese speech-to-text | Adapter written & mock-tested; no live key yet (browser Web Speech / typing stands in) |
| **VNPT LLM `V Swift` (120B)** | Parses Vietnamese rules/intents into strict JSON, flags conflicts/negations | Local Vietnamese fallback runs; adapter mock-tested, not yet live |
| **VNPT LLM `V Flash` (35B)** | Generates `LeRobot v2.1` metadata, JSON configs & QA reports | Adapter ready (`v9.0` foundation); not yet live |
| **VNPT SmartVision** | Face/ID blurring at ingress | Local blur runs; SmartVision not yet live |
| **Pointing** | MediaPipe fingertip tracking on local host, hold still to select | Runs single-item; measured on 3D-rendered hand only |
| **RGB-D vision** | Segments items & trays in metres | Simulated camera, mean error **`1.42 mm`** |
| **Skill & ACT-mini** | Object-centric skill (primary) + CPU `ACT-mini` (`190,373` params) | Primary runs; ACT-mini shows no gain yet |
| **Clarifier & recovery** | Bayesian/conformal hypothesis tracking + BT recovery | Running; 325-state BFS verified |

Every response tags its true backend (`LIVE_VNPT`, `LOCAL_HEURISTIC`, or `MOCK_CONTRACT`) and shows `(FALLBACK)` whenever degraded.

### 4.2. Skill Vault and Golden Trajectory Retrieval

Verified skills persist across sessions inside two separated vaults:

* **48-DOF `ExperienceVault` (`src/15_experience_vault.py`):** stores the **Golden Trajectory** (`golden_traj.npz`: `arm_l/r` 6-DOF + `hand_l/r` 20-DOF), **16-dimensional motion signatures** (raw and repaired: 5-finger curls, palm up/down ratios, wrist-sway energy `sway`), and **global CV bias (`global_cv_bias`)** updated via EMA (`α = 0.35`, clamped ±5 cm / ±0.25) so later demonstrations start better calibrated. At runtime, `LiveSkillRecognizer` slides a `24`-frame window (`~1.2 s`), scores `0.68·Weighted-L1 + 0.32·Cosine` in **`< 2 ms/frame`**, applies a static-vs-wave lock (`sway ≥ 0.25`), and triggers only at **`sim ≥ 0.80`** for **`5/5` consecutive frames (hysteresis)** — calling `load_golden_trajectory(vault_id)` to replay the smooth verified trajectory instead of noisy frame-by-frame imitation.
* **Franka Panda `ParcelVault` (`src/parcel_sorting/parcel_vault.py`):** clean runs enter `EXPERIMENTAL` (failures go to `quarantine/`), pass multi-seed replay (one safety violation = `REJECTED`), and promote to **`VERIFIED`** locked by **`SHA-256`** (`bundle_digest`, `validation.digest`, `physics_fingerprint`). `RecallBrain` matches `command_key` through `SafeExecutionBoundary` (skipping redundant LLM calls) and exports `LeRobotDataset v2.1`.

[FIGURE:vault_golden_recall.png|Figure 3. Two-tier skill vaults and golden trajectory retrieval (48-DOF ExperienceVault and SHA-256 ParcelVault).]

---

## 5. MEASURED RESULTS AND MULTI-STATION EXTENSION

### 5.1. Core VNPT Station (`v10.1`): taught one way, run both ways

Each item is taught once in a fixed layout, then executed table → red → blue → red across 10 unseen layouts (subsequent legs run only after prior success, so totals <120). Hard contact = momentary force >38 N.

[FIGURE:two_way_results.png|Figure 4. Correct placements by direction, four items combined (MuJoCo simulation).]

| Setup | Correct placement | 95% CI (Wilson) | No hard contact |
| :--- | :--- | :--- | :--- |
| 7-DOF arm, ground-truth poses | **112/115** | 92.6–99.1% | 89/115 |
| 6-DOF arm, ground-truth poses | **109/113** | 91.3–98.6% | 82/113 |
| 7-DOF arm, simulated RGB-D camera | **109/115** | 89.1–97.6% | 85/115 |

### 5.2. Three real defects caught and fixed

Testing the reverse leg caught three defects missed earlier: (1) **Dropped modems:** red → blue was `4/10`; capping carry speed at **`0.35 m/s`** raised it to **`11/11`**. (2) **Arm occluding camera:** arm now clears the view before capture (~1 cm shift eliminated). (3) **Square cable-pack yaw:** error dropped **`26° → 0.2°`**. Camera runs rose from **`68/82`** to **`109/115`** on fresh layouts.

### 5.3. Safety and rule disambiguation

* **Lock-free E-Stop (`threading.Event`):** **`400/400`** randomized trials across 4 paths, **`0`** post-latch commands, `0` tick lag.
* **Goal grounding:** **`40/40`** clear layouts correct; **`24/24`** contradictory, vague, missing-tray or malformed-JSON cases paused (`0` silent substitutions).
* **Formal supervisor check:** 7 safety properties `P1–P7` hold over `325` BFS states / `814` transitions *(UPPAAL `verifyta` not installed; not hardware certification)*.

### 5.4. Scalability extension (`Parcel Sorting`) & `v9.0` foundation

To demonstrate the same external safety-gate pattern scaling to **e-commerce / postal hubs (4.2B parcels/year)**, we integrated an independent **`Parcel Sorting`** station (`/static/parcel.html`): a **Franka Panda** arm sorting 6 parcels into 4 trays from multi-stage Vietnamese commands prioritizing **VNPT AI #1** in `auto` mode (with local LLM / Gemini / offline rule fallback).

[FIGURE:parcel_safety_proof.png|Figure 5. Real MuJoCo capture of Franka Panda Parcel Sorting (left) and independent safety checks across both stations (right).]

* **Held-out benchmark (14 scenarios × 30 seeds `9101–9130`):** **`420/420`** as expected (95% CI `88.6–100.0%`), **`0`** unsafe, **`0.0 N`** tray/obstacle collision; **`30/30` held-out** (`38/38` incl. `8` validation runs) hijacked-LLM false claims rejected and zero-drop post-E-Stop recovery; fragile K1 peak **`14.4 N < 18 N`** even when the LLM asks to drop from 25 cm.
* **Live Gemini (`gemini-3.5-flash-lite`):** **`5/5` HTTP 200** (`1.1–3.9s`/call), completing 2 test commands *(sample too small for Gemini accuracy claim)*. Benchmark `420/420` uses offline/scripted brains with MuJoCo ground-truth poses (no camera perception yet).
* **`v9.0` research foundation:** bimanual 48-DOF Shadow Hand (`±180°` flip), voice-guided repair and **`LeRobotDataset v2.1`** export (kept separate, not wired into the counter station).

### 5.5. Honest limitations and negative results

* Hard contacts (>38 N) persist mainly on table picks (`22/40` 7-DOF vs. `4/75` tray-to-tray); 12V adapter is weakest under camera (`25/29`).
* `ACT-mini` (`190,373` params) and failure memory show no gain over the deterministic planner on one fixed goal (`McNemar p = 1.0`).
* Mid-task disturbances finish **`44/50`** (GT) and **`42/50`** (camera) — up from `31/50`, rest safely stopped; clean runs are `23/50` and `16/50`.
* Pointing was tested only with a 3D-rendered hand (20 unseen layouts): **`92/120`** hit (`70/80` items, `22/40` trays), `28` unread, **`0`** misread.
* No physical robot, live VNPT API keys, or real-human user trials have been executed yet.

---

## 6. ROUND 2 MVP: CREATE KITS BY SPEAKING AND POINTING

**Scenario:** staff point at 3 items then the box, saying *"The Family kit is this, this and this, put them here."* Robot highlights, waits for confirmation, packs all three; *"Do it in reverse"* returns them.

| Step | Approach | Status |
| :--- | :--- | :--- |
| Pointing detection | Overhead webcam on printed A3 mat; hold fingertip still | In Studio; pending human trial |
| Word–gesture fusion | Time-align *"this"/"here"* with pointed object | Single-item built; multi-item next |
| Kit naming & confirmation | Save kit, highlight box, ask when items are close | To build |
| Multi-item pack & return | Chain taught skills per item | CLI prototype tested below |

**Pre-built CLI prototype (25 unseen layouts, not yet in Studio):** packing 3 items into a 22 × 14 cm box reached **`24/25`** (GT & camera, CI `80.5–99.3%`); returning all three within 2 cm reached **`24/24`** (GT) and **`18/24`** (camera, up from `7/24` after camera fixes).

**Round 2 acceptance:** `5` users × `2` 3-item kits; >=90% pointing accuracy; `0` pre-confirm motions; <3s end-of-speech to confirmation. **Plan (29 Dec–2 Jan 2027):** `29 Dec` live VNPT keys + real webcam trial; `30 Dec` multi-item parsing + Studio integration; `31 Dec` kit naming & 5-user trial; `1 Jan` fix & video; `2 Jan` package & submit early. *(Fallback: on-screen buttons if pointing lags.)*

---

## 7. MARKET (TAM–SAM–SOM), ECONOMICS AND BUSINESS MODEL

### 7.1. Market sizing (secondary reference estimates)

| Tier | Scope | Estimated size | Source |
| :--- | :--- | :--- | :--- |
| **TAM** *(Global, 2026)* | Cobots (**\$2.3–4.0B**, CAGR 19–23%) · AI Training Data (**\$3.2–3.9B**, ~22.6%) · Physical AI (**\$6.4B** software – **\$42B** full stack, CAGR 27.5–32.8%) | Multi-billion USD, >20% CAGR | *Grand View, MarketsandMarkets, Fortune BI, Acumen* |
| **SAM** *(VN & ASEAN)* | Automation software, data & warehouse/service integration (VN industrial robots ~**\$112M**, CAGR 12–15%) | **~\$85–120M / year** | *Ken Research, 6Wresearch* & sector estimate |
| **SOM** *(24–36 mo, VN)* | 20–40 VNPT equipment hubs, parcel hubs & SI Robotics pilots | **~VND 3–15M / station / mo** | Assumption pending Round 2 pilot |

[FIGURE:market_and_scale.png|Figure 6. Verified Vietnam market drivers 2025–2026 (left) and reference TAM – SAM – SOM sizing (right).]

### 7.2. Illustrative hub break-even (not VNPT internal data)

**Break-even kits/day = monthly station cost ÷ (time saved/kit × hourly labor cost × working days)**

| Illustrative assumption | Value |
| :--- | :--- |
| Station hardware (small cobot, camera, PC) | VND 150M, 36-month depreciation |
| Software & maintenance | VND 3M / month |
| Manual time / robot share | 3 min/kit · 70% |
| Labor rate / working days | VND 60,000/hr · 26 days/mo |
| **Estimated break-even** | **~131 kits / day** |

This points to **central hubs serving multiple counters**, not single small counters. **Revenue model:** (1) Per-station SaaS on VNPT Cloud; (2) Sovereign On-Premise Docker for secure hubs/FDI; (3) Bundled `SmartVoice`, `V Swift`, `V Flash`, `SmartVision` via VNPT & SI channels. Expansion order: **VNPT telecom hubs → Parcel/e-commerce hubs (4.2B parcels/yr) → SME packing stations**.

---

## 8. DATA, LAW AND RISK

**Sovereign data compliance:** designed for **Law No. 91/2025/QH15** and **Decree 356/2025/ND-CP** (both effective **01/01/2026**). Video/audio remain on domestic **VNPT Cloud**; faces are blurred at ingress, storing only hand points and rules. Browser speech API is for internal trials only and will be replaced by `VNPT SmartVoice`.

| Risk | Mitigation |
| :--- | :--- |
| Sim-to-real gap | Force/speed caps; post-contest small-cobot pilot; no simulated figures quoted as real |
| Misheard speech / LLM error | Echo + confirm; external `Physics Envelope`; keyboard fallback always enabled |
| VNPT API outage/latency | Automatic local fallback parser with visible `FALLBACK` tag |
| Human enters workspace | Immediate halt; lock-free `E-Stop` independent of UI |
| Open-source licenses | Full disclosure below; replace GPL dependency before commercial sale |

**Open source:** MuJoCo, MediaPipe, OpenCV, Shadow Hand (Apache 2.0); PyTorch (BSD); FastAPI, Pydantic (MIT); qpsolvers, pynput (LGPLv3); `quadprog` (GPLv2+, replace before sale). Pre-contest baseline code is separated in Git history.

---

## 9. TEAM

| Role | Member | Responsibility |
| :--- | :--- | :--- |
| Product, team lead | [Điền họ tên - MSSV] | Survey, market, economics, pitch |
| Language AI & VNPT API | [Điền họ tên - MSSV] | SmartVoice, V Swift, V Flash, clarification |
| Robotics & simulation | [Điền họ tên - MSSV] | Skills, recovery, safety, Parcel Sorting, benchmarks |
| Vision & interface | [Điền họ tên - MSSV] | Pointing, Studio, Showcase, video |

The prototype, benchmarks and **`268` automated tests** (`122` v10.1/v9.0 + `146` Parcel Sorting) reside in the team repository. Tables in sections 5.1 and 5.4 are reproducible with one command.

[QR:qr_showcase_bw.png|Scan to open V-Mimic Showcase Portal: narrated video, verified benchmarks and source links.]
