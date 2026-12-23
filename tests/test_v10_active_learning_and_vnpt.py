"""Unit tests for V-Mimic v10.0 Active Hypothesis Clarification & VNPT AI Adapter Contracts."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import httpx

from src.vmimic_v10.active_clarifier import ActiveSkillClarifier, ClarificationState

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def _load_vnpt():
    if "test_vnpt_v10_contract" in sys.modules:
        return sys.modules["test_vnpt_v10_contract"]
    spec = importlib.util.spec_from_file_location("test_vnpt_v10_contract", SRC / "01_privacy_and_vnpt_adapter.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["test_vnpt_v10_contract"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_active_clarifier_disambiguates_swapped_trays() -> None:
    clar = ActiveSkillClarifier()
    st = ClarificationState()
    trays_default = {
        "tray_red": {"pos": [0.21, 0.16, 0.005], "color": "red", "category": "fiber_home"},
        "tray_blue": {"pos": [0.21, -0.16, 0.005], "color": "blue", "category": "express_business"},
    }
    trays_swapped = {
        "tray_red": {"pos": [0.21, -0.16, 0.005], "color": "red", "category": "fiber_home"},
        "tray_blue": {"pos": [0.21, 0.16, 0.005], "color": "blue", "category": "express_business"},
    }

    # Demo places modem into red tray on the left -> consistent with COLOR_RED, SIDE_LEFT, NEAREST, FIBER_HOME!
    clar.update_from_demonstration(st, [0.04, 0.08], "tray_red", trays_default)

    # On SAME layout: all consistent hypotheses agree on tray_red -> NO unnecessary question!
    amb_same = clar.evaluate_ambiguity(st, [0.04, 0.08], trays_default)
    assert amb_same["needs_clarification"] is False
    assert amb_same["recommended_tray"] == "tray_red"

    # On SWAPPED layout: hypotheses disagree -> ASKS targeted Vietnamese clarification!
    amb_swap = clar.evaluate_ambiguity(st, [0.04, 0.08], trays_swapped)
    assert amb_swap["needs_clarification"] is True
    assert len(amb_swap["prediction_set"]) == 2
    assert "khay" in amb_swap["question_vi"].lower()

    # Employee clarifies "luôn đặt vào khay màu đỏ" -> resolved!
    clar.update_from_language(st, "Luôn đặt vào khay màu đỏ bất kể trái hay phải")
    amb_after = clar.evaluate_ambiguity(st, [0.04, 0.08], trays_swapped)
    assert amb_after["needs_clarification"] is False
    assert amb_after["recommended_tray"] == "tray_red"
    assert amb_after["resolved_hypothesis"] == "ALWAYS_COLOR_RED"


def test_vnpt_adapter_mode_transparency_and_mock_transport_contract() -> None:
    vnpt = _load_vnpt()

    # 1. Offline local mode MUST explicitly report LOCAL_HEURISTIC (never masquerade as LIVE!)
    a_local = vnpt.VNPTAIAdapter(force_mode="LOCAL_HEURISTIC")
    rt = a_local.get_runtime_status()
    assert rt["execution_mode"] == "LOCAL_HEURISTIC"
    tx = a_local.transcribe_think_aloud("PickPlaceCan")
    assert tx.execution_mode == "LOCAL_HEURISTIC"
    assert "LOCAL" in tx.provider

    # 2. Mocked live HTTP 200 contract test (zero unauthorized external calls!)
    seen_headers = {}

    def _ok_handler(req: httpx.Request) -> httpx.Response:
        seen_headers.update(dict(req.headers))
        payload = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "intent_category": "pick_and_place",
                                "canonical_emote": "custom",
                                "target_object_id": "vnpt_modem",
                                "target_zone_id": "tray_red",
                                "preferred_hand": "auto",
                                "force_limit_n": 18.0,
                                "speed_scale": 0.9,
                                "lift_clearance_m": 0.08,
                                "voice_triggers": ["modem"],
                                "reasoning_vi": "Đặt modem vào khay đỏ",
                            }
                        )
                    }
                }
            ]
        }
        return httpx.Response(200, json=payload)

    a_live = vnpt.VNPTAIAdapter(
        base_url="https://mock.vnptai.local",
        api_key="test-key-never-real",
        demo_mode=False,
        http_transport=httpx.MockTransport(_ok_handler),
    )
    intent = a_live.ground_voice_intent_v_swift("Đặt modem vào khay đỏ", {"map_id": "vnpt", "bodies": {"vnpt_modem": {}}, "zones": {"tray_red": {}}})
    assert intent.execution_mode == "LIVE_VNPT"
    assert intent.target_object_id == "vnpt_modem"
    assert "authorization" in {k.lower() for k in seen_headers}
    assert a_live.call_audit_log[-1]["http_status"] == 200
    assert a_live.call_audit_log[-1]["schema_valid"] is True

    # 3. Mocked HTTP 500 fallback MUST be explicitly tagged as fallback_triggered=True & LOCAL_HEURISTIC!
    def _err_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="upstream error")

    a_fb = vnpt.VNPTAIAdapter(
        base_url="https://mock.vnptai.local",
        api_key="test-key-never-real",
        demo_mode=False,
        http_transport=httpx.MockTransport(_err_handler),
    )
    intent_fb = a_fb.ground_voice_intent_v_swift("Đặt modem vào khay đỏ", {"map_id": "vnpt", "bodies": {"vnpt_modem": {}}, "zones": {"tray_red": {}}})
    assert intent_fb.execution_mode == "LOCAL_HEURISTIC"
    assert a_fb.call_audit_log[-1]["fallback_triggered"] is True
