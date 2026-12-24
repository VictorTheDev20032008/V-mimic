# V-Mimic v10.1 — VNPT AI Integration Status

**Audit Status**: `VERIFIED` for offline adapter contract and mocked HTTP transport tests; `UNVERIFIED` for live VNPT organizer tenant endpoints (no authorized credentials configured in this environment).

## 1. Environment Configuration Check (Non-Secret)
Checked on local workstation (values never printed):
- `VNPT_API_KEY`: `<unset>`
- `VNPT_BASE_URL`: `<unset>`
- `VNPT_SMARTVOICE_URL`: `<unset>`
- `VNPT_DEMO_MODE`: `<unset>`

No unauthorized external API calls were made, and no paid endpoints were invoked.

## 2. Mode & Per-Call Provenance Architecture
Every request invoking Vietnamese language understanding (`src/01_privacy_and_vnpt_adapter.py::VNPTAIAdapter.parse_vietnamese_sorting_rule`) returns an explicit per-call `provider_audit` dictionary:
- `execution_mode`: strictly one of `LIVE_VNPT` | `LOCAL_HEURISTIC` | `MOCK_CONTRACT`
- `provider`: exact backend tag (e.g. `VNPT LLM v-swift [LOCAL]`, `VNPT v-swift [LIVE]`)
- `http_status`: integer status code for HTTP calls, `null` when offline
- `latency_ms`: actual measured call latency
- `fallback_triggered`: `true` if a live call failed or returned invalid JSON and fell back to local parsing
- `schema_valid`: `true` only when the returned JSON strictly conforms to `{rule: HYPOTHESES | null, contradictory: bool}`

The Studio UI (`src/studio_ui/v10_station.js`) renders the **actual per-call** `last_vnpt_call.execution_mode` badge and appends `(FALLBACK)` whenever `fallback_triggered === true`.

## 3. Verification Performed
| Contract Test | File | Mode Tested | Result |
|---|---|---|---|
| Offline local keyword/contradiction parser | `tests/test_v10_1_goal_teaching.py` | `LOCAL_HEURISTIC` | `VERIFIED` (PASS) |
| Valid Vietnamese rule JSON via mock transport | `tests/test_v10_1_goal_teaching.py` | `LIVE_VNPT` (mock transport only) | `VERIFIED` (PASS) |
| Unsupported rule (`FLY_TO_MARS`) rejected | `tests/test_v10_1_goal_teaching.py` | `LIVE_VNPT` (mock transport only) | `VERIFIED` (`schema_valid=False`, pauses) |
| HTTP 500 upstream failure fallback | `tests/test_v10_1_goal_teaching.py` | `LOCAL_HEURISTIC` (`fallback_triggered=True`) | `VERIFIED` (PASS) |
| Legacy STT/V-Swift contract tests | `tests/test_v10_active_learning_and_vnpt.py` | `LOCAL_HEURISTIC` + mock transport | `VERIFIED` (PASS) |
| Live VNPT SmartVoice / GenAI endpoint | External tenant | `LIVE_VNPT` (real network) | `UNVERIFIED` (no credentials/tenant schema) |

## 4. Safety Boundary Between LLM and Motion Control
`VNPTAIAdapter` outputs are **never** used for high-frequency joint or Cartesian control. They only propose a symbolic sorting rule (`ALWAYS_COLOR_RED`, `ALWAYS_COLOR_BLUE`, etc.) which is cross-checked against:
1. Observed demonstrations (`detect_demo_language_conflict`).
2. Active camera detections (zero silent tray substitution if required tray is absent).
3. Independent deterministic `RuntimeSafetyMonitor` and `SafeExecutionBoundary`.

## 5. Remaining Requirements for Live Deployment
1. Authorized organizer VNPT tenant URL, model identifiers, and API key (configured via `.env`, never committed).
2. Live multipart audio verification for SmartVoice STT/TTS response schema.
3. End-to-end latency, timeout, and cost-per-accepted-kit measurement on the live tenant.
