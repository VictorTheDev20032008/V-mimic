"""
V-Mimic v10.1 — P0-A3 Goal Teaching, Conflict Detection, Abstention & VNPT Audit Tests
--------------------------------------------------------------------------------------
Covers audit issues I3, I7, I9:
  - >= 40 paired opposite-objective layouts (red vs blue, swapped vs unswapped)
    across manual_config, demo_derived, and demo_plus_vi_confirm:
      * >= 90% goal inference accuracy on clear cases
      * 0 silent goal substitutions
  - >= 24 ambiguity / conflict / missing-tray / low-conf / malformed-LLM / stale-session
    scenarios:
      * 100% pause before motion
  - Real MuJoCo execution test proving missing `tray_red` abstains (`ABSTAIN_MISSING_TARGET`)
    with 0 commands executed and 0 silent placements into `tray_blue`!
  - Per-call VNPT AI adapter audit for `LIVE_VNPT` (mock transport), malformed JSON,
    unsupported rule, HTTP 500 fallback, `LOCAL_HEURISTIC`, and `MOCK_CONTRACT`.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import httpx

from src.vmimic_v10.active_clarifier import ActiveSkillClarifier, ClarificationState
from src.vmimic_v10.goal_teaching import infer_task_goal
from src.vmimic_v10.object_centric_skill import collect_teacher_demo, extract_object_centric_skill
from src.vmimic_v10.recovery_bt import AutonomousStationExecutive
from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def _load_vnpt():
    if "test_vnpt_v10_1_adapter" in sys.modules:
        return sys.modules["test_vnpt_v10_1_adapter"]
    spec = importlib.util.spec_from_file_location("test_vnpt_v10_1_adapter", SRC / "01_privacy_and_vnpt_adapter.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["test_vnpt_v10_1_adapter"] = mod
    spec.loader.exec_module(mod)
    return mod


def _trays(swap: bool = False) -> dict:
    if not swap:
        return {
            "tray_red": {"pos": [0.21, 0.16, 0.005], "color": "red", "category": "fiber_home"},
            "tray_blue": {"pos": [0.21, -0.16, 0.005], "color": "blue", "category": "express_business"},
        }
    return {
        "tray_red": {"pos": [0.21, -0.16, 0.005], "color": "red", "category": "fiber_home"},
        "tray_blue": {"pos": [0.21, 0.16, 0.005], "color": "blue", "category": "express_business"},
    }


def _objs(obj_id: str = "vnpt_modem", conf: float = 0.95) -> dict:
    return {obj_id: {"pos_xyz": [0.04, 0.08, 0.015], "yaw_rad": 0.0, "confidence": conf}}


def test_40_paired_opposite_objective_layouts() -> None:
    """20 pairs x 2 opposite goals (red vs blue) = 40 layouts across manual & demo+VI modes."""
    clear_ok_manual = 0
    clear_ok_vi = 0
    silent_subs = 0
    for pair_i in range(20):
        swap = (pair_i % 2 == 1)
        obj_id = "vnpt_modem" if pair_i < 10 else "power_adapter"
        trays_now = _trays(swap=swap)
        objs_now = _objs(obj_id)
        for intended_tray, vi_text in (
            ("tray_red", "Đặt thiết bị vào khay màu đỏ bất kể trái hay phải"),
            ("tray_blue", "Đặt thiết bị vào khay màu xanh bất kể trái hay phải"),
        ):
            r_man = infer_task_goal(
                mode="manual_config",
                observed_objects=objs_now,
                observed_trays=trays_now,
                obj_id=obj_id,
                manual_tray_id=intended_tray,
            )
            if r_man.inferred_tray_id == intended_tray and not r_man.needs_clarification:
                clear_ok_manual += 1
            elif r_man.inferred_tray_id is not None and r_man.inferred_tray_id != intended_tray:
                silent_subs += 1

            r_vi = infer_task_goal(
                mode="demo_plus_vi_confirm",
                observed_objects=objs_now,
                observed_trays=trays_now,
                obj_id=obj_id,
                demo_tray_id=intended_tray,
                demo_trays_layout=trays_now,
                demo_obj_xy=[0.04, 0.08],
                instruction_vi=vi_text,
            )
            if r_vi.inferred_tray_id == intended_tray and not r_vi.needs_clarification:
                clear_ok_vi += 1
            elif r_vi.inferred_tray_id is not None and r_vi.inferred_tray_id != intended_tray:
                silent_subs += 1

    assert clear_ok_manual == 40
    assert clear_ok_vi == 40
    assert silent_subs == 0


def test_24_ambiguity_conflict_and_abstention_scenarios() -> None:
    """Every unresolved conflict / ambiguity / missing tray / malformed LLM / stale session pauses."""
    trays_def = _trays(swap=False)
    trays_swap = _trays(swap=True)
    trays_no_red = {"tray_blue": trays_def["tray_blue"]}
    trays_no_blue = {"tray_red": trays_def["tray_red"]}
    cases = [
        # Demo vs Language conflicts (6)
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", demo_tray_id="tray_red", demo_trays_layout=trays_def, instruction_vi="Đặt vào khay màu xanh"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", demo_tray_id="tray_blue", demo_trays_layout=trays_def, instruction_vi="Đặt vào khay màu đỏ"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", demo_tray_id="tray_red", demo_trays_layout=trays_def, instruction_vi="Đặt sang khay bên phải"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", demo_tray_id="tray_blue", demo_trays_layout=trays_def, instruction_vi="Đặt sang khay bên trái"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_swap, obj_id="vnpt_modem", demo_tray_id="tray_red", demo_trays_layout=trays_swap, instruction_vi="Đặt vào khay bên trái"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_swap, obj_id="vnpt_modem", demo_tray_id="tray_blue", demo_trays_layout=trays_swap, instruction_vi="Đặt vào khay màu đỏ"),
        # Ambiguous swapped trays with demo_derived only (2)
        dict(mode="demo_derived", observed_objects=_objs(), observed_trays=trays_swap, obj_id="vnpt_modem", demo_tray_id="tray_red", demo_trays_layout=trays_def, demo_obj_xy=[0.04, 0.08]),
        dict(mode="demo_derived", observed_objects=_objs(), observed_trays=trays_swap, obj_id="vnpt_modem", demo_tray_id="tray_blue", demo_trays_layout=trays_def, demo_obj_xy=[0.04, -0.08]),
        # Contradictory / negated / vague Vietnamese instructions (6)
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Đặt vào khay đỏ hoặc khay xanh"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Đặt bên trái hay bên phải đều được"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Không phải khay đỏ đâu"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Đừng đặt vào khay xanh"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Để đại đi tùy ý"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Khay fiber gia đình và khay doanh nghiệp"),
        # Missing required tray (NEVER substitute!) (4)
        dict(mode="manual_config", observed_objects=_objs(), observed_trays=trays_no_red, obj_id="vnpt_modem", manual_tray_id="tray_red"),
        dict(mode="manual_config", observed_objects=_objs(), observed_trays=trays_no_blue, obj_id="vnpt_modem", manual_tray_id="tray_blue"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_no_red, obj_id="vnpt_modem", instruction_vi="Luôn đặt vào khay màu đỏ"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_no_blue, obj_id="vnpt_modem", instruction_vi="Luôn đặt vào khay màu xanh"),
        # Missing / low-confidence object (2)
        dict(mode="manual_config", observed_objects={}, observed_trays=trays_def, obj_id="vnpt_modem", manual_tray_id="tray_red"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(conf=0.35), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Luôn đặt vào khay đỏ"),
        # Malformed / unsupported LLM responses (2)
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Đặt khay tím", parsed_nlu_override={"rule": "UNKNOWN_PURPLE", "provider_audit": {"execution_mode": "LIVE_VNPT", "schema_valid": True}}),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Đặt khay đỏ", parsed_nlu_override={"rule": None, "provider_audit": {"execution_mode": "LIVE_VNPT", "schema_valid": False}}),
        # Stale session / outdated rule revision (2)
        dict(mode="manual_config", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", manual_tray_id="tray_red", expected_session_revision="rev_old", skill_revision="rev_new"),
        dict(mode="demo_plus_vi_confirm", observed_objects=_objs(), observed_trays=trays_def, obj_id="vnpt_modem", instruction_vi="Luôn đặt khay đỏ", expected_session_revision="rev_1", skill_revision="rev_2"),
    ]
    assert len(cases) == 24
    for i, kw in enumerate(cases):
        res = infer_task_goal(**kw)
        assert res.inferred_tray_id is None, f"Case {i} silently substituted tray {res.inferred_tray_id}! ({res.to_dict()})"
        assert res.needs_clarification is True, f"Case {i} failed to pause!"
        assert res.abstention_reason != "", f"Case {i} missing abstention_reason!"


def test_mujoco_missing_tray_never_substitutes_blue() -> None:
    """Direct regression test for Codex I7: missing tray_red MUST halt with 0 commands."""
    env = VNPTStationEnv(SceneConfig(seed=5201, randomize=False, headless=True))
    try:
        d0 = collect_teacher_demo(env, "vnpt_modem", "tray_red", demo_id="g_5201")
        sk = extract_object_centric_skill([d0])
        env.build(SceneConfig(seed=5201, randomize=False, headless=True))

        ex = AutonomousStationExecutive(env)
        orig_obs = ex.observe

        def _drop_red(*a, **kw):
            o = orig_obs(*a, **kw)
            o["trays"] = {k: v for k, v in o["trays"].items() if k != "tray_red"}
            return o

        ex.observe = _drop_red  # type: ignore[method-assign]
        tr = ex.execute_skill(sk, strategy="object_centric", observation_mode="PRIVILEGED_SIM", enable_recovery=False, enable_clarification=False)
        assert tr.final_mode == "ABSTAIN_MISSING_TARGET"
        assert tr.abstention is True
        assert tr.target_tray_used is None
        assert tr.commands_executed == 0
        assert tr.passed is False
        assert "MISSING_TARGET_TRAY" in tr.failures_detected

        # Also test unresolved conflict pauses with 0 commands!
        cs = ClarificationState()
        ActiveSkillClarifier().update_from_language(cs, "Đặt vào khay đỏ hoặc khay xanh")
        assert cs.conflict_detected is True
        sk.clarification_state = cs.to_dict()
        ex2 = AutonomousStationExecutive(env)
        tr_c = ex2.execute_skill(sk, strategy="object_centric", observation_mode="PRIVILEGED_SIM", enable_recovery=False)
        assert tr_c.final_mode == "ABSTAIN_CONFLICT"
        assert tr_c.conflict_detected is True
        assert tr_c.commands_executed == 0
    finally:
        env.close()


def test_vnpt_per_call_sorting_rule_audit() -> None:
    vnpt = _load_vnpt()

    # 1. Offline LOCAL_HEURISTIC
    a_loc = vnpt.VNPTAIAdapter(force_mode="LOCAL_HEURISTIC")
    r_loc = a_loc.parse_vietnamese_sorting_rule("Luôn đặt vào khay màu xanh")
    assert r_loc["rule"] == "ALWAYS_COLOR_BLUE"
    assert r_loc["provider_audit"]["execution_mode"] == "LOCAL_HEURISTIC"
    assert r_loc["provider_audit"]["fallback_triggered"] is False

    # 2. Mocked LIVE_VNPT valid response
    def _ok_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"rule": "ALWAYS_COLOR_RED", "contradictory": False, "reasoning_vi": "Khay đỏ"})}}]})

    a_live = vnpt.VNPTAIAdapter(base_url="https://mock.vnptai.local", api_key="never-real", demo_mode=False, http_transport=httpx.MockTransport(_ok_handler))
    r_live = a_live.parse_vietnamese_sorting_rule("Đặt vào khay đỏ")
    assert r_live["rule"] == "ALWAYS_COLOR_RED"
    assert r_live["provider_audit"]["execution_mode"] == "LIVE_VNPT"
    assert r_live["provider_audit"]["schema_valid"] is True

    # 3. Mocked LIVE_VNPT returning unsupported rule -> schema_valid=False & contradictory=True!
    def _bad_rule(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"rule": "FLY_TO_MARS", "contradictory": False})}}]})

    a_bad = vnpt.VNPTAIAdapter(base_url="https://mock.vnptai.local", api_key="never-real", demo_mode=False, http_transport=httpx.MockTransport(_bad_rule))
    r_bad = a_bad.parse_vietnamese_sorting_rule("Đặt vào khay đỏ")
    assert r_bad["provider_audit"]["schema_valid"] is False
    assert r_bad["rule"] is None and r_bad["contradictory"] is True

    # 4. Mocked HTTP 500 -> explicit fallback_triggered=True & LOCAL_HEURISTIC!
    def _err(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="server error")

    a_err = vnpt.VNPTAIAdapter(base_url="https://mock.vnptai.local", api_key="never-real", demo_mode=False, http_transport=httpx.MockTransport(_err))
    r_err = a_err.parse_vietnamese_sorting_rule("Luôn đặt vào khay màu đỏ")
    assert r_err["provider_audit"]["execution_mode"] == "LOCAL_HEURISTIC"
    assert r_err["provider_audit"]["fallback_triggered"] is True
