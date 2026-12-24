# V-MIMIC: TEACH A ROBOT ONCE, RE-TASK IT BY TALKING
# Round 1 Idea Proposal, VNPT AI Hackathon 2026

> **Track:** 1, The Dreamer | **Problem:** 05, Physical AI for transaction points, retail stores and service spaces
> **Team:** [ĐIỀN TÊN ĐỘI] | **Leader:** [Họ tên - SĐT - Email]
> **Showcase and video:** [ĐIỀN LINK GITHUB PAGES / NETLIFY]

---

## 1. SUMMARY

Staff at VNPT service points assemble modems, 12V adapters, cable packs and SIM kits into sets for customers. The sorting rule keeps changing with the service plan, the promotion and the counter layout. Pre-programmed robots cannot follow these small changes, because each one needs an engineer.

**V-Mimic lets staff teach the robot once, then change its job in Vietnamese, without writing code.** When an instruction is ambiguous or contradicts what was taught, the robot stops and asks instead of guessing.

The Round 1 prototype runs entirely in MuJoCo physics simulation:

* Each item is taught once, from the table to the red tray. The robot then moves it from red to blue and back in layouts it has never seen: **112/115 correct placements** with a 7-DOF arm and **109/113** with a 6-DOF arm. When it must see through a simulated camera, the result is **108/114**.
* All **24/24** contradictory, vague or missing-tray cases made the robot stop before moving.
* **400/400** randomly timed emergency stops let no motion command through afterwards.

**Round 2** adds the most natural way to give an order: speaking while pointing, such as "move from here to there" or "do it in reverse". This part is not built yet and is described in section 6.

---

## 2. PROBLEM AND USERS

### 2.1. The problem

Kit preparation is repetitive but not fixed. The items stay the same while the rule changes: the red tray holds home plans today, the two trays swap next week, a new SIM type arrives next month. Today's three options all struggle at this point.

| Option | When the rule changes |
| :--- | :--- |
| Manual work | Every shift must be briefed again; mix-ups happen at busy hours. |
| Hard-coded robot | An engineer must edit and re-test the program. |
| Replaying a recorded motion | Fails once an item shifts. In our simulation it succeeded in only 3/40 runs (7.5%). |

### 2.2. Users

| User | Job to be done | How V-Mimic helps |
| :--- | :--- | :--- |
| Counter and warehouse staff | Change how kits are sorted during the shift | Speak Vietnamese; the robot repeats the rule and waits for confirmation |
| Branch manager | Know what the robot did and why it stopped | A log per run: rule, result, reason for stopping |
| VNPT technician or integrator | Roll out one skill to many sites | A vault of verified skills; altered or failed ones cannot run |

### 2.3. What we do not know yet

We have not interviewed VNPT staff. How often rules change, how long a kit takes and how often mistakes happen are still assumptions. The survey is ready and is the first task with our Round 2 mentor.

---

## 3. SOLUTION AND WHAT IS NEW

### 3.1. How staff use it

1. **Teach once.** The robot learns the motion relative to the item and the tray, not as fixed coordinates.
2. **Say the rule.** For example: "From now on modems always go in the blue tray" or "Take it from the red tray and put it in the blue one".
3. **Confirm.** The robot repeats what it understood. If the words contradict the demonstration, it asks which one to follow.
4. **The robot works and checks itself.** It re-grasps after a slip; if unsure, it stops and says why.

### 3.2. Compared with existing approaches

Teaching by demonstration and commanding robots in natural language are both established research areas. Combining speech with pointing also has prior art, such as GIRAF (CoRL 2023). We do not claim to be first. Our difference is how the pieces are combined for a Vietnamese service counter:

| Criterion | Hard-coded robot | Teleoperation data collection | Language model commanding directly | V-Mimic |
| :--- | :--- | :--- | :--- | :--- |
| Re-task without an engineer | No | New data needed | Yes | Yes |
| Remembers the rule for next time | Yes, in code | No | Depends | Yes, versioned |
| Asks when instructions conflict | No | No | Not guaranteed | Yes, always |
| Language model touches the motors | No | No | Possibly | No |

**Core idea: the language model may only propose a rule.** The verified skill and the safety gate decide whether the robot moves.

[FIGURE:station_strip.png|Figure 1. Simulation captures. The robot was taught only the red tray; moving to the blue tray needed no new teaching.]

---

## 4. AI METHOD

[FIGURE:station_architecture.png|Figure 2. From speech to motion. Every command passes the same safety gate.]

| Block | Approach | Status |
| :--- | :--- | :--- |
| Vietnamese speech | VNPT SmartVoice speech-to-text | Connector written and tested against a mock server; not yet run with a live key. Commands at the station are typed in Vietnamese for now |
| Rule understanding | VNPT LLM from the organizer's catalog returns fixed-schema JSON; a local Vietnamese rule parser is the offline fallback | Local fallback runs; VNPT LLM not yet run live |
| Image privacy | VNPT SmartVision or a local face-blur module | Local module runs; SmartVision not yet run live |
| Vision | Segments items and trays from colour plus depth, converts to metres | Runs on a simulated camera, mean error 1.42 mm |
| Motion learning | Object-centred skill, path recomputed for each new layout | Runs; this is the main path |
| Imitation network | ACT-mini, 190,373 parameters, trained on CPU | Runs; no measured gain over the main path yet |
| Clarification | Keeps several rule hypotheses and asks when evidence is weak | Runs |
| Recovery | Behaviour tree: re-grasp, re-locate, avoid, stop | Runs |

Every response is labelled as coming from the live VNPT API, the local fallback or a mock server, so users and judges always know the source.

Demonstrations at this station are currently generated by a program in simulation. The Studio can also record a human hand through a webcam to drive a five-finger robot hand, but that part is not connected to the station yet.

---

## 5. MEASURED RESULTS

### 5.1. Taught one way, run both ways

Each item was taught once in a fixed layout, then run table → red → blue → red in 10 unseen random layouts. A leg runs only if the previous one succeeded, so totals are below 120. An independent evaluator checks that the item has left the gripper and rests in the correct tray. A hard contact is a momentary force above 38 N.

[FIGURE:two_way_results.png|Figure 3. Correct placements for each direction, four items combined.]

| Setup | Correct placement | 95% confidence interval | Correct with no hard contact |
| :--- | :--- | :--- | :--- |
| 7-DOF arm, ground-truth poses | 112/115 | 92.6–99.1% | 89/115 |
| 6-DOF arm, ground-truth poses | 109/113 | 91.3–98.6% | 82/113 |
| 7-DOF arm, simulated camera | 108/114 | 89.0–97.6% | 85/114 |

### 5.2. Defects we found and fixed

Our earlier benchmarks ran one direction only and missed three defects. We found them by trying the reverse direction:

* **Dropped items:** only 4/10 modem moves from red to blue succeeded, because the robot carried items too fast over long distances. With carry speed limited to 0.35 m/s, we measured 11/11.
* **Arm blocking the camera:** on the second leg the arm was still above the tray, so the camera misplaced the item by about 1 cm. The robot now moves its arm out of view before looking.
* **Wrong rotation for the cable pack:** the pack is almost square, and the old method was off by 26° on average. The new one is off by 0.2°.

Before the two camera fixes, the camera setup reached only 68/82. The figure in the table was measured again on new layouts that were not used to find the defects.

### 5.3. Safety and rule understanding

* Emergency stop: 400/400 trials with no command after the stop.
* 40/40 clear layouts gave the right target tray; 24/24 difficult cases stopped to ask.
* Seven safety properties of the supervisor hold over all 325 states of its model. This is not a safety certification for a physical robot.

### 5.4. What does not work well yet

* Hard contacts remain, mostly when picking from the table: 22/40 runs with the 7-DOF arm, against 4/75 when moving between trays.
* With the camera, the 12V power adapter is the weakest item: 24/28.
* ACT-mini and the failure memory show no measurable gain over running without them.
* When disturbed mid-task (item moved, tray pushed, path blocked), the robot finished 62% of runs; the rest were mostly safe stops. This was measured before the speed fix.
* No physical robot, no real camera at the station and no real users have been tested.

---

## 6. ROUND 2 MVP: SPEAK WHILE POINTING

**Scenario.** The robot was taught to move items from box A to box B. At the end of the day, staff need the reverse. They point at box B, then box A, and say "Take from here, put it there", or simply "Do it in reverse".

| Step | Approach | Exists or to build |
| :--- | :--- | :--- |
| Detect pointing | 21 hand points from a webcam; extend the index finger to the table plane | Hand tracking exists; calibration and intersection to build |
| Match words to gesture | Align "here" and "there" with pointing time | To build |
| Choose the target | Score each tray; ask if two are close | Extends the existing clarifier |
| Confirm | Highlight source and target on screen, wait for approval | To build |
| Execute | Reuse the taught skill with the new target | Works today, see section 5.1 |

**Acceptance criteria:** 5 people, 10 commands each; source and target both right in at least 90% of commands; no wrong-direction motion without confirmation; under 3 seconds from end of speech to the confirmation prompt.

**Plan, 29 December to 2 January 2027**

| Date | Work |
| :--- | :--- |
| 29 Dec | Connect VNPT SmartVoice and VNPT LLM with organizer keys; calibrate webcam to table |
| 30 Dec | Pointing detection, fusion with speech, "do it in reverse" command |
| 31 Dec | Confirmation screen; trial with 5 people and record results |
| 1 Jan | Fix, re-measure, record the video |
| 2 Jan | Package and submit |

If pointing is not accurate enough, the submission still works with speech plus on-screen tray buttons.

---

## 7. ECONOMICS AND BUSINESS MODEL

We have no internal VNPT figures, so we give a formula and one worked example to be checked.

**Break-even kits per day = monthly station cost / (time saved per kit × hourly labour cost × working days)**

| Illustrative assumption | Value |
| :--- | :--- |
| Station: small arm, camera, computer | VND 150 million over 36 months |
| Software and maintenance | VND 3 million per month |
| Manual time per kit | 3 minutes, robot covers 70% |
| Labour | VND 60,000 per hour, 26 days per month |
| **Result** | **Break-even near 131 kits per day** |

The example suggests starting at a **warehouse or hub that prepares kits for many counters**, not at each small counter. The pilot will replace these assumptions with measurements.

**Business model.** A subscription per station covers software, the skill vault and updates. VNPT can bundle SmartVoice, its LLM and cloud hosting; integrators supply hardware. Expansion order: telecom equipment warehouses, then retail stores, then small packing stations in manufacturing.

---

## 8. DATA, LAW AND RISK

**Personal data.** The system is designed for the Law on Personal Data Protection No. 91/2025/QH15 and Decree 356/2025/ND-CP. Faces are blurred on arrival, only hand points and rules are kept, and raw audio need not be stored. A site trial needs staff consent and an impact assessment first. This proposal uses no customer images.

| Risk | Response |
| :--- | :--- |
| Simulation differs from reality | Trial on a small physical arm after the contest; keep force and speed limits; never quote simulated figures as real ones |
| Speech or pointing misread | Confirmation required at low confidence; on-screen buttons always available |
| VNPT API slow or down | Switch to the local parser and show the fallback state |
| Hand enters the work area | Stop at once; the emergency stop does not depend on the interface |
| Software licences | Publish the list below; replace GPL libraries before any sale |

**Open source used.** MuJoCo, MediaPipe, OpenCV and the Shadow Hand model (Apache 2.0); PyTorch (BSD); FastAPI and Pydantic (MIT); qpsolvers and pynput (LGPLv3); quadprog (GPLv2 or later). Code that predates the contest is kept separate in the Git history.

---

## 9. TEAM

| Role | Member | Responsibility |
| :--- | :--- | :--- |
| Product, team lead | [Điền họ tên - MSSV] | Survey, economics, pitch |
| Language AI and VNPT API | [Điền họ tên - MSSV] | SmartVoice, LLM, clarification |
| Robotics and simulation | [Điền họ tên - MSSV] | Skills, recovery, safety, measurement |
| Vision and interface | [Điền họ tên - MSSV] | Pointing, Studio, video |

The prototype, benchmarks and 74 automated tests are in the team repository. The table in section 5.1 can be reproduced with one command.
