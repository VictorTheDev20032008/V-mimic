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

* Each item is taught once, from the table to the red tray. The robot then moves it from red to blue and back in layouts it has never seen: **112/115 correct placements** with a 7-DOF arm and **109/113** with a 6-DOF arm. When it must see through a simulated camera, the result is **109/115**.
* All **24/24** contradictory, vague or missing-tray cases made the robot stop before moving.
* **400/400** randomly timed emergency stops let no motion command through afterwards.

**Round 2** lets staff create equipment kits by speaking and pointing: "The Family kit is this, this and this, put them here". Studio already accepts speech plus pointing for one item at a time: staff point at an item, then at a tray, and say "Put this one over here"; the robot repeats what it understood and moves only after approval. So far this was tried only with a rendered 3D hand and scripted sentences. Creating kits is not built yet and is described in section 6.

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

Teaching by demonstration and commanding robots in natural language are both established research areas. Combining speech with pointing also has prior art, from "Put-That-There" (MIT, 1980) to GIRAF (CoRL 2023). We do not claim to be first. Our difference is how the pieces are combined for a Vietnamese service counter:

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
| Vietnamese speech | VNPT SmartVoice speech-to-text | Connector written and tested against a mock server; not yet run with a live key. For now the station microphone uses the browser's speech recognition (Chrome sends audio to Google), or staff type the command |
| Rule understanding | VNPT LLM from the organizer's catalog returns fixed-schema JSON; a local Vietnamese rule parser is the offline fallback | Local fallback runs; VNPT LLM not yet run live |
| Image privacy | VNPT SmartVision or a local face-blur module | Local module runs; SmartVision not yet run live |
| Pointing | MediaPipe finds the index fingertip in the webcam picture, on the Studio machine; hold still to select an item or a tray | Runs for one item at a time; measured only with a rendered 3D hand |
| Vision | Segments items and trays from colour plus depth, converts to metres | Runs on a simulated camera, mean error 1.42 mm |
| Motion learning | Object-centred skill, path recomputed for each new layout | Runs; this is the main path |
| Imitation network | ACT-mini, 190,373 parameters, trained on CPU | Runs; no measured gain over the main path yet |
| Clarification | Keeps several rule hypotheses and asks when evidence is weak | Runs |
| Recovery | Behaviour tree: re-grasp, re-locate, avoid, stop | Runs |

Every response is labelled as coming from the live VNPT API, the local fallback or a mock server, so users and judges always know the source.

Demonstrations at this station are currently generated by a program in simulation. The Studio can also record a human hand through a webcam to drive a five-finger robot hand, but that part is not connected to the station yet; at the station the webcam only reads pointing.

---

## 5. MEASURED RESULTS

### 5.1. Taught one way, run both ways

Each item was taught once in a fixed layout, then run table → red → blue → red in 10 unseen random layouts. A leg runs only if the previous one succeeded, so totals are below 120. An independent evaluator checks that the item has left the gripper and rests in the correct tray. A hard contact is a momentary force above 38 N.

[FIGURE:two_way_results.png|Figure 3. Correct placements for each direction, four items combined.]

| Setup | Correct placement | 95% confidence interval | Correct with no hard contact |
| :--- | :--- | :--- | :--- |
| 7-DOF arm, ground-truth poses | 112/115 | 92.6–99.1% | 89/115 |
| 6-DOF arm, ground-truth poses | 109/113 | 91.3–98.6% | 82/113 |
| 7-DOF arm, simulated camera | 109/115 | 89.1–97.6% | 85/115 |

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
* With the camera, the 12V power adapter is the weakest item: 25/29.
* ACT-mini and the failure memory show no measurable gain over running without them.
* When disturbed mid-task (item moved, tray pushed, path blocked), the robot still finished 44/50 runs with known positions and 42/50 with the camera; it stopped itself in all the others. Before the dropping faults were fixed the figure was 31/50. Only 23/50 and 16/50 runs finished with no hard contact.
* Pointing was measured only with a rendered 3D hand, on 20 new layouts: 92/120 gestures hit the right item or tray, the hand could not be read in 28, and none selected the wrong one. Trays did worse than items (22/40 against 70/80). Not measured with people yet.
* No physical robot, no real camera at the station and no real users have been tested.

---

## 6. ROUND 2 MVP: CREATE A KIT BY SPEAKING AND POINTING

**Scenario.** The counter has a new three-item kit. A staff member points at each item, then at the box, and says "The Family kit is this, this and this, put them here". The robot highlights what it understood, waits for approval, and packs all three. From then on, "Prepare the Family kit" is enough. If the customer cancels, "Do it in reverse" sends every item back to its place.

Each way of giving orders does what it is good at: the **demonstration** teaches *how*, **pointing** says *which item and where*, and **speech** says *what to do* and names the kit.

| Step | Approach | Exists or to build |
| :--- | :--- | :--- |
| Detect pointing | Webcam looks down at a printed A3 mat showing items and trays; hold a fingertip still to select | In Studio; needs a trial with people |
| Match words to gesture | Align "this" and "here" with the place being pointed at, by time | In Studio for one item per command; several items per sentence to build |
| Name and remember the kit | Store the kit name, its items and the destination | To build |
| Confirm | Highlight items and box on screen; ask if two items are close | In Studio for one item; to extend to a whole kit |
| Pack several items and return them | Run the skills taught separately for each item | Tried in simulation, see below |

**What we tried first.** The hard physical part is placing several items in one box without stacking them. We built a separate simulation prototype that packs the modem, cable pack and 12V adapter into a 22 × 14 cm box, then returns all three. The order is scripted, not connected to speech or pointing, and the prototype is not part of Studio yet.

| Prototype, 25 new layouts per setup | Known positions | Simulated camera |
| :--- | :--- | :--- |
| Full three-item kit packed | 24/25 (80.5–99.3%) | 24/25 (80.5–99.3%) |
| All three items returned within 2 cm of their place | 24/24 (86.2–100.0%) | 18/24 (55.1–88.0%) |

95% confidence intervals in brackets. The box position is known in both setups. In the first camera measurement only 7/24 kits came back complete, because the end of the box was outside the area the camera looks at and the arm went down before it had arrived; the table was measured on other layouts after both fixes. Remaining failures are mostly the 12V adapter slipping out of the jaws on the way back, and fingers touching an item that sits too close.

**Acceptance criteria:** 5 people, each creating 2 three-item kits; the right item or place in at least 90% of pointing gestures; no motion before the kit is confirmed; under 3 seconds from end of speech to the confirmation prompt.

**Plan, 29 December to 2 January 2027**

| Date | Work |
| :--- | :--- |
| 29 Dec | Connect VNPT SmartVoice and VNPT LLM with organizer keys; print the mat, try pointing with a real webcam and real people |
| 30 Dec | Several items in one sentence; bring kit packing and return into Studio |
| 31 Dec | Kit naming, confirmation screen; trial with 5 people and record results |
| 1 Jan | Fix, re-measure, record the video |
| 2 Jan | Package and submit |

If pointing is not accurate enough, staff can still create a kit with speech plus on-screen item buttons.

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

**Personal data.** The system is designed for the Law on Personal Data Protection No. 91/2025/QH15 and Decree 356/2025/ND-CP. Faces are blurred on arrival, only hand points and rules are kept, and raw audio need not be stored. The station microphone currently goes through the browser's speech service, so it is for internal trials only; VNPT SmartVoice will replace it at the counter. A site trial needs staff consent and an impact assessment first. This proposal uses no customer images.

| Risk | Response |
| :--- | :--- |
| Simulation differs from reality | Trial on a small physical arm after the contest; keep force and speed limits; never quote simulated figures as real ones |
| Speech or pointing misread | The robot repeats every one-time command and waits for approval; typing is always available |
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

The prototype, benchmarks and 122 automated tests are in the team repository. The table in section 5.1 can be reproduced with one command.
