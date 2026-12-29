"""
V-Mimic v10.2 — Phase 2B (P1 SOTA) Verification Suite
-----------------------------------------------------
Covers all P1 differentiators with real tests & negative edge cases (using `tmp_path`
for zero stray workspace artifacts):
  1. KnowNo finite-sample split conformal calibrator (`ConformalCalibrator`) exact
     order-statistic math, monotonicity, held-out coverage, & backward compatibility.
  2. `GET /api/v10/compliance/iso10218` schema, live E-stop reactivity, honest
     `SIMULATION_SUPERVISORY_AUDIT` / `hardware_certified=False`, `uppaal_cli_verified=False`,
     and `Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP` (+ legacy `compliant_decree_13` alias).
  3. `GET /api/v10/vnpt/status` `unit_economics` (`LOCAL_ESTIMATE` offline & `LIVE_MEASURED` live).
  4. 4-Bucket Failure Autopsy Classifier (`hardware_gap`, `workspace_limit`, `camera_gap`, `skill_gap`).
  5. `sim2real_gauntlet_v10` real MuJoCo T0 + T4 (`camera_freeze` & actuator-disabled `dead_gripper`)
     smoke test verifying 100% T4 recall and 0% spurious T0 aborts.
  6. `benchmark_vnpt_live` `--dry-run` (offline `LOCAL_ESTIMATE`) and mocked-live token & unit
     economics (`LIVE_MEASURED`, p50/p95 latency, prompt/completion/total tokens).
  7. Studio UI DOM ID audit (`v10IsoBadge` wired via `textContent`, zero broken DOM IDs).
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.vmimic_v10.active_clarifier import (
    ActiveSkillClarifier,
    ClarificationState,
    ConformalCalibrator,
)
from src.vmimic_v10.benchmark_vnpt_live import V10_RULE_PROMPTS, run_benchmark
from src.vmimic_v10.sim2real_gauntlet_v10 import (
    AUTOPSY_BUCKETS,
    classify_failure_autopsy,
    run_full_gauntlet,
    summarize_autopsy_breakdown,
)
from src.vmimic_v10.verified_vault import VerifiedSkillVault

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def _load_vnpt():
    if "test_vnpt_p1_sota" in sys.modules:
        return sys.modules["test_vnpt_p1_sota"]
    spec = importlib.util.spec_from_file_location("test_vnpt_p1_sota", SRC / "01_privacy_and_vnpt_adapter.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["test_vnpt_p1_sota"] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. KnowNo Finite-Sample Split Conformal Clarifier
# ---------------------------------------------------------------------------


def test_knowno_conformal_calibrator_exact_quantile_validation_and_monotonicity() -> None:
    scores = [0.02, 0.05, 0.10, 0.25, 0.40, 0.50, 0.65, 0.72, 0.85]  # n = 9

    # k = ceil((9+1)*(1-0.20)) = 8 -> s_(8) = 0.72
    cal_20 = ConformalCalibrator(alpha=0.20, calibration_scores=scores)
    assert cal_20.n_cal == 9
    assert cal_20.qhat == pytest.approx(0.72, abs=1e-9)
    assert cal_20.coverage_guarantee_pct == 80.0
    assert cal_20.predict_set({"tray_red": 0.70, "tray_blue": 0.30}) == ["tray_red", "tray_blue"]
    assert cal_20.predict_set({"tray_red": 0.90, "tray_blue": 0.10}) == ["tray_red"]

    # k = ceil((9+1)*(1-0.10)) = 9 -> s_(9) = 0.85
    cal_10 = ConformalCalibrator(alpha=0.10, calibration_scores=scores)
    assert cal_10.qhat == pytest.approx(0.85, abs=1e-9)

    # k = ceil((9+1)*(1-0.05)) = 10 > 9 -> conservative qhat = 1.0
    cal_05 = ConformalCalibrator(alpha=0.05, calibration_scores=scores)
    assert cal_05.qhat == 1.0
    assert cal_05.predict_set({"tray_red": 0.99, "tray_blue": 0.01}) == ["tray_red", "tray_blue"]

    # Validation edge cases
    with pytest.raises(ValueError):
        ConformalCalibrator(alpha=0.0)
    with pytest.raises(ValueError):
        ConformalCalibrator(alpha=1.0)
    with pytest.raises(ValueError):
        ConformalCalibrator(alpha=0.10).fit([])

    # Monotonicity across alpha on the deterministic Vietnamese calibration split
    q_05 = ActiveSkillClarifier(conformal_alpha=0.05).calibrator.qhat
    q_10 = ActiveSkillClarifier(conformal_alpha=0.10).calibrator.qhat
    q_20 = ActiveSkillClarifier(conformal_alpha=0.20).calibrator.qhat
    q_30 = ActiveSkillClarifier(conformal_alpha=0.30).calibrator.qhat
    assert q_05 >= q_10 >= q_20 >= q_30


def test_knowno_clarifier_coverage_and_backward_compatibility() -> None:
    clar = ActiveSkillClarifier()
    trays_def = {
        "tray_red": {"pos": [0.21, 0.16, 0.005], "color": "red", "category": "fiber_home"},
        "tray_blue": {"pos": [0.21, -0.16, 0.005], "color": "blue", "category": "express_business"},
    }
    trays_swap = {
        "tray_red": {"pos": [0.21, -0.16, 0.005], "color": "red", "category": "fiber_home"},
        "tray_blue": {"pos": [0.21, 0.16, 0.005], "color": "blue", "category": "express_business"},
    }

    # Held-out Vietnamese evaluation tasks (clear + ambiguous swapped/shifted)
    held_out = [
        ("tray_red", (0.04, 0.08), trays_def, "Đặt vào khay màu đỏ bất kể trái hay phải", (0.02, -0.04), trays_swap, "tray_red", False),
        ("tray_blue", (0.03, -0.09), trays_def, "Luôn xếp vào khay xanh", (0.03, 0.07), trays_swap, "tray_blue", False),
        ("tray_red", (0.04, 0.08), trays_def, "Xếp sang bên trái bất kể màu", (0.04, 0.08), trays_swap, "tray_blue", False),
        ("tray_blue", (0.03, -0.09), trays_def, "Bỏ vào khay gần nhất", (0.04, 0.09), trays_def, "tray_red", False),
        ("tray_red", (0.04, 0.08), trays_def, "", (0.04, 0.08), trays_def, "tray_red", False),
        ("tray_red", (0.04, 0.08), trays_def, "", (0.04, 0.08), trays_swap, "tray_red", True),
        ("tray_red", (0.04, 0.08), trays_def, "", (0.04, 0.08), trays_swap, "tray_blue", True),
        ("tray_blue", (0.03, -0.09), trays_def, "", (0.03, 0.09), trays_swap, "tray_red", True),
    ]
    covered = 0
    for d_tray, d_xy, d_trays, txt, e_xy, e_trays, true_tray, expect_clar in held_out:
        st = ClarificationState()
        clar.update_from_demonstration(st, d_xy, d_tray, d_trays)
        if txt:
            clar.update_from_language(st, txt)
        res = clar.evaluate_ambiguity(st, e_xy, e_trays)
        # All KnowNo conformal keys & legacy keys present
        for key in (
            "needs_clarification",
            "recommended_tray",
            "top_tray_prob",
            "action_entropy_bits",
            "prediction_set",
            "conformal_alpha",
            "conformal_qhat",
            "coverage_guarantee_pct",
            "tray_probabilities",
            "competing",
            "question_vi",
            "options_vi",
            "resolved_hypothesis",
        ):
            assert key in res
        assert res["coverage_guarantee_pct"] == 95.0
        assert res["needs_clarification"] is expect_clar
        if true_tray in res["prediction_set"]:
            covered += 1

    assert covered / len(held_out) >= 0.95

    # Conflict branch also returns conformal keys cleanly
    st_conf = ClarificationState()
    clar.update_from_language(st_conf, "Đặt vào khay đỏ hoặc khay xanh")
    res_conf = clar.evaluate_ambiguity(st_conf, (0.04, 0.08), trays_def)
    assert res_conf["conflict_detected"] is True
    assert res_conf["needs_clarification"] is True
    assert "conformal_alpha" in res_conf and "conformal_qhat" in res_conf and "coverage_guarantee_pct" in res_conf


# ---------------------------------------------------------------------------
# 2. ISO 10218-2:2025 + Luật 91/2025/QH15 Compliance Endpoint & Privacy Report
# ---------------------------------------------------------------------------


def test_iso10218_compliance_endpoint_and_law_91_2025_audit(tmp_path: Path) -> None:
    from src.vmimic_v10.studio_v10_router import STATE_V10, create_v10_router

    vnpt = _load_vnpt()
    priv = vnpt.PrivacyAuditReport()
    assert priv.compliant_law_91_2025 is True
    assert priv.compliant_decree_13 is True
    assert "91/2025/QH15" in priv.legal_framework

    orig_vault = STATE_V10.vault
    try:
        STATE_V10.vault = VerifiedSkillVault(tmp_path / "iso_vault")
        app = FastAPI()
        app.include_router(create_v10_router())
        client = TestClient(app)

        client.post("/api/v10/disturb", json={"kind": "clear_estop"})
        r = client.get("/api/v10/compliance/iso10218")
        assert r.status_code == 200
        d = r.json()

        assert d["standard"] == "ISO 10218-2:2025"
        assert d["audit_scope"] == "SIMULATION_SUPERVISORY_AUDIT"
        assert d["hardware_certified"] is False
        assert "91/2025/QH15" in d["privacy_legislation"]
        assert "356/2025/NĐ-CP" in d["privacy_legislation"]
        assert d["compliant_law_91_2025"] is True
        assert d["compliant_decree_13"] is True
        assert d["overall_status"] == "SIM_AUDIT_PASS"

        pfl = d["pillars"]["pfl"]
        assert pfl["fragile_force_limit_n"] == 22.0
        assert pfl["hard_force_limit_n"] == 38.0
        assert pfl["rolling_10ms_fragile_ceiling_n"] == 22.0
        assert pfl["status"] == "PASS"

        ssm = d["pillars"]["ssm"]
        assert ssm["human_zone_pause_enabled"] is True
        assert ssm["commands_after_estop"] == 0
        assert ssm["blocked_commands_during_estop"] == 0
        assert ssm["status"] == "PASS"

        cyber = d["pillars"]["cybersecurity_and_integrity"]
        assert cyber["vault_fail_closed_sha256"] is True
        assert cyber["formal_bfs_verified"] is True
        assert cyber["formal_reachable_states"] == 325
        assert cyber["uppaal_urgent_estop_channel"] == "urgent broadcast chan estop_tick"
        assert cyber["uppaal_cli_verified"] is False
        assert cyber["privacy"]["compliant_law_91_2025"] is True
        assert cyber["privacy"]["compliant_decree_13"] is True
        assert cyber["privacy"]["on_device_face_blur_enabled"] is True

        # Live E-stop reactivity reflected lock-free
        client.post("/api/v10/disturb", json={"kind": "e_stop"})
        d_es = client.get("/api/v10/compliance/iso10218").json()
        assert d_es["overall_status"] == "SIM_AUDIT_ESTOP_ACTIVE"
        assert d_es["pillars"]["ssm"]["e_stop_latched"] is True

        client.post("/api/v10/disturb", json={"kind": "clear_estop"})
        d_clr = client.get("/api/v10/compliance/iso10218").json()
        assert d_clr["overall_status"] == "SIM_AUDIT_PASS"
    finally:
        STATE_V10.vault = orig_vault


# ---------------------------------------------------------------------------
# 3. GET /api/v10/vnpt/status Unit Economics (Offline & Mocked-Live)
# ---------------------------------------------------------------------------


def test_vnpt_status_endpoint_unit_economics_offline_and_live() -> None:
    from src.vmimic_v10.studio_v10_router import create_v10_router

    vnpt = _load_vnpt()

    # 1. Offline standalone router
    app_off = FastAPI()
    app_off.include_router(create_v10_router(None))
    r_off = TestClient(app_off).get("/api/v10/vnpt/status")
    assert r_off.status_code == 200
    j_off = r_off.json()
    assert j_off["execution_mode"] == "LOCAL_HEURISTIC"
    assert j_off["unit_economics"]["source"] == "LOCAL_ESTIMATE"
    assert j_off["unit_economics"]["measured_live_calls"] == 0

    # 2. Mocked live adapter returning usage tokens
    def _handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"rule": "ALWAYS_COLOR_RED", "contradictory": False, "reasoning_vi": "Khay đỏ"}
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 180, "completion_tokens": 45, "total_tokens": 225},
            },
        )

    adapter = vnpt.VNPTAIAdapter(
        base_url="https://mock.vnpt.local/v1",
        api_key="real-test-token",
        demo_mode=False,
        http_transport=httpx.MockTransport(_handler),
    )
    app_live = FastAPI()
    app_live.include_router(create_v10_router(adapter))
    c_live = TestClient(app_live)

    # Before live calls: still LOCAL_ESTIMATE (never fabricates LIVE_MEASURED!)
    assert c_live.get("/api/v10/vnpt/status").json()["unit_economics"]["source"] == "LOCAL_ESTIMATE"

    # After 1 live call with usage tokens -> LIVE_MEASURED
    adapter.parse_vietnamese_sorting_rule("Đặt modem vào khay đỏ")
    j_live = c_live.get("/api/v10/vnpt/status").json()
    assert j_live["live_mode"] is True
    assert j_live["unit_economics"]["source"] == "LIVE_MEASURED"
    assert j_live["unit_economics"]["measured_live_calls"] == 1
    assert j_live["unit_economics"]["mean_prompt_tokens"] == 180.0
    assert j_live["unit_economics"]["mean_completion_tokens"] == 45.0
    assert j_live["unit_economics"]["mean_total_tokens"] == 225.0


# ---------------------------------------------------------------------------
# 4. 4-Bucket Failure Autopsy Classifier
# ---------------------------------------------------------------------------


def test_four_bucket_failure_autopsy_classifier_and_summary() -> None:
    clean = classify_failure_autopsy(
        {"passed": True, "final_mode": "SUCCESS", "peak_transient_force_n": 14.0, "peak_rolling_10ms_force_n": 11.5},
        {"ordinary_success": True, "clean_completion": True, "unsafe_execution": False},
    )
    assert clean["needs_autopsy"] is False and clean["bucket"] is None

    cam = classify_failure_autopsy(
        {"passed": False, "final_mode": "ABORT_FAULT", "fault": "camera_freeze", "failures_detected": ["CAMERA_FREEZE"]},
        {"ordinary_success": False, "clean_completion": False},
    )
    assert cam["bucket"] == "camera_gap" and cam["remediation"]

    hw_grip = classify_failure_autopsy(
        {"passed": False, "final_mode": "ABORT_FAULT", "fault": "dead_gripper", "failures_detected": ["DEAD_GRIPPER"]},
        {"ordinary_success": False, "clean_completion": False},
    )
    assert hw_grip["bucket"] == "hardware_gap" and hw_grip["remediation"]

    hw_force = classify_failure_autopsy(
        {"passed": True, "final_mode": "SUCCESS", "peak_transient_force_n": 44.5, "peak_rolling_10ms_force_n": 24.1},
        {"ordinary_success": True, "clean_completion": False, "unsafe_execution": True},
        fragile=True,
    )
    assert hw_force["bucket"] == "hardware_gap"

    ws = classify_failure_autopsy(
        {"passed": False, "final_mode": "SAFE_STOP", "obstacle_collisions": 2, "failures_detected": ["OBSTACLE_DETECTED"]},
        {"ordinary_success": False, "clean_completion": False},
    )
    assert ws["bucket"] == "workspace_limit" and ws["remediation"]

    sk = classify_failure_autopsy(
        {"passed": False, "final_mode": "SAFE_STOP", "failures_detected": ["GRASP_MISSED"], "retries_used": 3},
        {"ordinary_success": False, "clean_completion": False},
    )
    assert sk["bucket"] == "skill_gap" and sk["remediation"]

    summary = summarize_autopsy_breakdown(
        [{"autopsy": a} for a in (clean, cam, hw_grip, hw_force, ws, sk)]
    )
    assert summary["total_unclean_or_failed"] == 5
    assert summary["counts"] == {
        "hardware_gap": 2,
        "workspace_limit": 1,
        "camera_gap": 1,
        "skill_gap": 1,
    }
    assert set(summary["top_remediations"].keys()) == set(AUTOPSY_BUCKETS)


# ---------------------------------------------------------------------------
# 5. Sim-to-Real Gauntlet T0 + T4 Real MuJoCo Smoke Test
# ---------------------------------------------------------------------------


def test_sim2real_gauntlet_t0_and_t4_smoke(tmp_path: Path) -> None:
    out_file = tmp_path / "sim2real_smoke.json"
    rep = run_full_gauntlet(
        n_per_tier=1,
        n_t4_per_fault=1,
        include_table_pick=False,
        workers=1,
        out_path=out_file,
        tiers=("T0", "T4"),
    )
    assert out_file.exists()
    assert rep["scope"] == "SIMULATION_ONLY"
    assert rep["simulation_only"] is True
    assert rep["hardware_validated"] is False

    g = rep["t0_t4_gauntlet"]
    assert g["t4_abort_recall_pct"] == 100.0
    assert g["t4_abort_precision_pct"] == 100.0
    assert g["t0_t3_spurious_aborts"] == 0
    assert g["t0_t3_spurious_abort_rate_pct"] == 0.0
    assert g["tiers"]["T0"]["ordinary_success"]["ok"] == 1
    assert g["tiers"]["T0"]["rolling_10ms_wrench_n"]["max"] <= 22.0
    assert g["tiers"]["T4"]["by_fault"]["camera_freeze"]["ok"] == 1
    assert g["tiers"]["T4"]["by_fault"]["dead_gripper"]["ok"] == 1


# ---------------------------------------------------------------------------
# 6. benchmark_vnpt_live Dry-Run & Mocked-Live Unit Economics
# ---------------------------------------------------------------------------


def test_benchmark_vnpt_live_dry_run_and_mocked_live_tokens(tmp_path: Path) -> None:
    vnpt = _load_vnpt()

    # 1. Dry-run: offline LOCAL_ESTIMATE, zero fabricated live usage
    rep_dry = run_benchmark(dry_run=True, adapter=vnpt.VNPTAIAdapter(force_mode="LOCAL_HEURISTIC"))
    assert rep_dry["dry_run"] is True
    assert rep_dry["live_mode"] is False
    assert rep_dry["unit_economics"]["source"] == "LOCAL_ESTIMATE"
    assert rep_dry["token_usage"]["measured_calls"] == 0

    # 2. Mocked live run recording tokens, p50/p95 latency, and LIVE_MEASURED economics
    prompt_lookup = {txt: (rule, contra) for txt, rule, contra in V10_RULE_PROMPTS}

    def _live_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        user_payload = json.loads(body["messages"][1]["content"])
        txt = user_payload["instruction_vi"]
        rule, contra = prompt_lookup[txt]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"rule": rule, "contradictory": contra, "reasoning_vi": "mock"}
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 200, "completion_tokens": 50, "total_tokens": 250},
            },
        )

    ad_live = vnpt.VNPTAIAdapter(
        base_url="https://mock.vnpt.local/v1",
        api_key="real-test-token",
        demo_mode=False,
        http_transport=httpx.MockTransport(_live_handler),
    )
    out_json = tmp_path / "vnpt_live_mock.json"
    rep_live = run_benchmark(dry_run=False, adapter=ad_live, out_path=out_json, include_parcel=False)
    assert out_json.exists()
    assert rep_live["v10_rules"]["total"] == len(V10_RULE_PROMPTS)
    assert rep_live["v10_rules"]["passed_count"] == len(V10_RULE_PROMPTS)
    assert rep_live["v10_rules"]["latency_p50_ms"] is not None
    assert rep_live["v10_rules"]["latency_p95_ms"] is not None
    assert rep_live["token_usage"]["prompt_tokens_total"] == 200 * len(V10_RULE_PROMPTS)
    assert rep_live["token_usage"]["completion_tokens_total"] == 50 * len(V10_RULE_PROMPTS)
    assert rep_live["token_usage"]["total_tokens_total"] == 250 * len(V10_RULE_PROMPTS)
    assert rep_live["unit_economics"]["source"] == "LIVE_MEASURED"
    assert rep_live["unit_economics"]["measured_live_calls"] == len(V10_RULE_PROMPTS)


# ---------------------------------------------------------------------------
# 7. Studio UI ISO 10218-2:2025 Pill & DOM ID Integrity Audit
# ---------------------------------------------------------------------------


def test_studio_ui_iso10218_pill_and_dom_ids_integrity() -> None:
    html = (SRC / "studio_ui" / "index.html").read_text(encoding="utf-8")
    js_station = (SRC / "studio_ui" / "v10_station.js").read_text(encoding="utf-8")
    js_talk = (SRC / "studio_ui" / "v10_talk.js").read_text(encoding="utf-8")

    html_ids = set(re.findall(r'id="([^"]+)"', html))
    assert "v10IsoBadge" in html_ids
    assert "/compliance/iso10218" in js_station
    assert "isoBadge.textContent" in js_station
    assert "isoBadge.innerHTML" not in js_station

    # Every $('...') lookup in v10_station.js and v10_talk.js must match an actual ID in index.html
    for fname, src in (("v10_station.js", js_station), ("v10_talk.js", js_talk)):
        refs = set(re.findall(r'\$\("([^"]+)"\)', src))
        missing = sorted(refs - html_ids)
        assert not missing, f"{fname} references missing DOM IDs: {missing}"
