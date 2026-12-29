"""
V-Mimic v10.2 — P0 Hardening & Anti-Cheat Regression Suite
----------------------------------------------------------
Verifies all Phase 2A P0 upgrades with real MuJoCo execution & strict negative tests:
  1. Anti-cheat boundary: `get_object_pose`, `get_privileged_state`, `get_obstacle_pose`,
     and `verify_task_success` raising `AssertionError("PRIVILEGED_LEAK")` during
     `RGB_CAMERA_PERCEPTION` execute (both single-item AND Kit E2E).
  2. Runtime T4 fault hooks: `camera_freeze` and `dead_gripper` -> `ABORT_FAULT` with
     explicit `fault` field, and 0 spurious aborts on nominal camera runs.
  3. Kit E2E: `/kit/propose` -> `/kit/run (pack)` -> `/kit/propose (return)` -> `/kit/run (return)`
     in BOTH `PRIVILEGED_SIM` and `RGB_CAMERA_PERCEPTION`, voice `/command` kit flow
     (`proposed_kit` -> `"đồng ý"` -> `approved_kit` + `"bỏ đi ạ"` cancel), 4 kit parser
     bug fixes (no silent `tray_red` fallback, `gói|combo|bộ`, preposition-guarded tray
     regex, item-only hold filtering).
  4. Perception robustness: 0.55x..1.35x illumination sweep + white lookalike rejection.
  5. Fail-closed VerifiedSkillVault digest + observation_mode_mismatch telemetry/opt-in
     + `FORCE_LIMIT` recovery candidates.
  6. UPPAAL urgent broadcast channel sync + `retries_exhausted`/`recovery_plan_ready`
     assignment parity + 325 reachable states preserved.
  7. VNPT adapter `/v1` URL normalization (chat/STT/TTS), token usage parsing,
     `upstream_schema_valid` vs `fallback_schema_valid`, `estimate_unit_economics()`.
  8. Vietnamese command cancellation (`"bỏ đi ạ"`, `"bỏ lệnh đi"`), word-boundary English
     keywords, `"dù trái hay phải"`, router `/demonstrate` `confirm_q` & mid-demo E-stop,
     `/point/mat` cold start, `/stream` headers, and unified `"studio_vault"` key.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.vmimic_v10.active_clarifier import ActiveSkillClarifier
from src.vmimic_v10.evaluator import IndependentTaskEvaluator, TaskObjective
from src.vmimic_v10.failure_memory import RECOVERY_CANDIDATES, FailureMemoryStore
from src.vmimic_v10.formal_verifier import (
    export_uppaal_artifacts,
    verify_supervisory_controller,
)
from src.vmimic_v10.goal_teaching import infer_task_goal
from src.vmimic_v10.kit_studio import KitRegistry, parse_kit_command
from src.vmimic_v10.object_centric_skill import collect_teacher_demo, extract_object_centric_skill
from src.vmimic_v10.perception import CameraObjectDetector
from src.vmimic_v10.pointing import Hold
from src.vmimic_v10.recovery_bt import AutonomousStationExecutive
from src.vmimic_v10.station_commands import Scene, understand
from src.vmimic_v10.verified_vault import VerifiedSkillVault
from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def _load_vnpt():
    if "test_vnpt_p0_hardening" in sys.modules:
        return sys.modules["test_vnpt_p0_hardening"]
    spec = importlib.util.spec_from_file_location("test_vnpt_p0_hardening", SRC / "01_privacy_and_vnpt_adapter.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["test_vnpt_p0_hardening"] = mod
    spec.loader.exec_module(mod)
    return mod


def _make_modem_skill():
    env = VNPTStationEnv(SceneConfig(seed=1001, randomize=False, headless=True))
    try:
        demo = collect_teacher_demo(env, "vnpt_modem", "tray_red", demo_id="p0_modem_1001")
        skill = extract_object_centric_skill([demo], skill_id="p0_modem_skill", skill_name="Modem P0")
        assert skill.valid
        return skill
    finally:
        env.close()


# ---------------------------------------------------------------------------
# 1. Anti-Cheat Boundary & Runtime T4 Fault Hooks
# ---------------------------------------------------------------------------


def test_camera_mode_execute_has_zero_privileged_leaks() -> None:
    """Monkeypatches privileged env reads to raise AssertionError('PRIVILEGED_LEAK') during camera execute."""
    skill = _make_modem_skill()
    env = VNPTStationEnv(SceneConfig(seed=3001, randomize=False, headless=False))
    try:
        orig_get_obj = env.get_object_pose
        orig_get_priv = env.get_privileged_state
        orig_get_obs = env.get_obstacle_pose
        orig_verify = env.verify_task_success

        def _leak(*_a: Any, **_kw: Any) -> Any:
            raise AssertionError("PRIVILEGED_LEAK")

        env.get_object_pose = _leak  # type: ignore[method-assign]
        env.get_privileged_state = _leak  # type: ignore[method-assign]
        env.get_obstacle_pose = _leak  # type: ignore[method-assign]
        env.verify_task_success = _leak  # type: ignore[method-assign]

        ex = AutonomousStationExecutive(env)
        trace = ex.execute_skill(
            skill,
            strategy="object_centric",
            observation_mode="RGB_CAMERA_PERCEPTION",
            target_tray_override="tray_red",
            enable_recovery=True,
            record_to_memory=False,
        )
        assert trace.passed is True, f"Camera-only execute failed: {trace.to_dict()}"
        assert trace.final_mode == "SUCCESS"
        assert trace.fault == ""
        assert trace.perception_err_mm is None
        assert trace.final_verdict.get("verification_source") == "RGB_CAMERA_PERCEPTION"

        # Restore ground truth ONLY for IndependentTaskEvaluator external grading!
        env.get_object_pose = orig_get_obj  # type: ignore[method-assign]
        env.get_privileged_state = orig_get_priv  # type: ignore[method-assign]
        env.get_obstacle_pose = orig_get_obs  # type: ignore[method-assign]
        env.verify_task_success = orig_verify  # type: ignore[method-assign]

        ev = IndependentTaskEvaluator().evaluate_trial(
            env,
            TaskObjective(
                objective_id="p0_anticheat_1",
                intended_object_id="vnpt_modem",
                intended_tray_id="tray_red",
                intended_rule="ALWAYS_COLOR_RED",
                scenario_name="anti_cheat",
                seed=3001,
                embodiment="vnpt_arm_7dof",
                observation_mode="RGB_CAMERA_PERCEPTION",
            ),
            trace.to_dict(),
            settle_steps=10,
        )
        assert ev.ordinary_success is True
        assert ev.clean_completion is True
    finally:
        env.close()


def test_t4_runtime_camera_freeze_and_dead_gripper_abort_fault() -> None:
    """Injected T4 camera_freeze and dead_gripper must halt with final_mode='ABORT_FAULT'."""
    skill = _make_modem_skill()

    # 1. Camera freeze: render returns one stale frame continuously while arm moves > 10 mm
    env_cf = VNPTStationEnv(SceneConfig(seed=3001, randomize=False, headless=False))
    try:
        frozen_rgb, frozen_depth = env_cf.render_rgb_depth("overhead_cam")
        env_cf.render_rgb_depth = lambda camera="overhead_cam": (frozen_rgb.copy(), frozen_depth.copy())  # type: ignore[method-assign]
        tr_cf = AutonomousStationExecutive(env_cf).execute_skill(
            skill,
            strategy="object_centric",
            observation_mode="RGB_CAMERA_PERCEPTION",
            target_tray_override="tray_red",
            enable_recovery=True,
            record_to_memory=False,
        )
        assert tr_cf.passed is False
        assert tr_cf.final_mode == "ABORT_FAULT"
        assert tr_cf.fault == "camera_freeze"
        assert "CAMERA_FREEZE" in tr_cf.failures_detected
    finally:
        env_cf.close()

    # 2. Dead gripper: zero actuator force + jaws stay pinned wide open during GRASP close
    env_dg = VNPTStationEnv(SceneConfig(seed=3001, randomize=False, headless=True))
    try:
        orig_step = env_dg.step_eef
        open_width = env_dg.get_gripper_width()

        def _dead_grip_step(target_xyz, target_yaw, grip_cmd, **kw):
            # Force gripper open regardless of close command (simulates blown gripper servo)
            info = orig_step(target_xyz, target_yaw, -1.0, **kw)
            info["gripper_width_m"] = open_width
            info["forces"]["left_pad_object_n"] = 0.0
            info["forces"]["right_pad_object_n"] = 0.0
            info["forces"]["step_max_left_pad_n"] = 0.0
            info["forces"]["step_max_right_pad_n"] = 0.0
            info["forces"]["finger_object_n"] = 0.0
            return info

        env_dg.step_eef = _dead_grip_step  # type: ignore[method-assign]
        tr_dg = AutonomousStationExecutive(env_dg).execute_skill(
            skill,
            strategy="object_centric",
            observation_mode="PRIVILEGED_SIM",
            target_tray_override="tray_red",
            enable_recovery=True,
            record_to_memory=False,
        )
        assert tr_dg.passed is False
        assert tr_dg.final_mode == "ABORT_FAULT"
        assert tr_dg.fault == "dead_gripper"
        assert "DEAD_GRIPPER" in tr_dg.failures_detected
    finally:
        env_dg.close()


# ---------------------------------------------------------------------------
# 2. Kit Parser Fixes & Kit E2E (Both Observation Modes + Voice /command)
# ---------------------------------------------------------------------------


def test_kit_parser_fixes_no_silent_fallback_prefixes_regex_and_item_holds(tmp_path: Path) -> None:
    scene = Scene(
        objects={
            "vnpt_modem": {"pos_xyz": [0.04, 0.08, 0.02], "dims_xyz": [0.072, 0.050, 0.028]},
            "power_adapter": {"pos_xyz": [0.03, -0.09, 0.02], "dims_xyz": [0.052, 0.040, 0.032]},
            "cable_pack": {"pos_xyz": [-0.03, 0.00, 0.02], "dims_xyz": [0.048, 0.048, 0.028]},
            "sim_kit": {"pos_xyz": [0.10, -0.01, 0.01], "dims_xyz": [0.056, 0.040, 0.022]},
        },
        trays={
            "tray_red": {"pos": [0.24, 0.16, 0.005], "color": "red"},
            "tray_blue": {"pos": [0.24, -0.16, 0.005], "color": "blue"},
        },
        holds=[
            Hold(start=1.0, end=1.6, xy=(0.04, 0.08)),
            Hold(start=2.0, end=2.6, xy=(0.03, -0.09)),
            Hold(start=3.0, end=3.6, xy=(-0.03, 0.00)),
            Hold(start=4.0, end=4.6, xy=(0.24, 0.16)),  # trailing tray hold!
        ],
        now=5.0,
    )
    reg = KitRegistry(tmp_path / "kits.json")

    # 1. Item-only holds filtered BEFORE slicing (typed command, word_ages_s=None, with trailing tray hold)
    p_typed = parse_kit_command(
        "Gói Gia đình gồm cái này, cái này và cái này, bỏ vào đây",
        scene,
        reg,
        word_ages_s=None,
    )
    assert p_typed["status"] == "proposed_kit"
    assert p_typed["items"] == ["vnpt_modem", "power_adapter", "cable_pack"]
    assert p_typed["tray_id"] == "tray_red"

    # 2. combo / bộ prefixes preserved cleanly
    p_combo = parse_kit_command("Combo Văn phòng gồm modem và nguồn bỏ vào khay xanh", scene, reg)
    assert p_combo["status"] == "proposed_kit"
    assert p_combo["kit_name"] == "Combo Văn phòng"
    assert p_combo["tray_id"] == "tray_blue"

    p_bo = parse_kit_command("Bộ Doanh nghiệp gồm modem, cáp và sim vào khay đỏ", scene, reg)
    assert p_bo["status"] == "proposed_kit"
    assert p_bo["kit_name"] == "Bộ Doanh nghiệp"
    assert p_bo["items"] == ["vnpt_modem", "cable_pack", "sim_kit"]

    # 3. Preposition-guarded _TRAY_HINT_RE + NO silent tray_red fallback!
    # "cái đó", "cái kia" MUST NOT match tray; with no tray mentioned -> asks instead of silently picking tray_red!
    p_no_tray = parse_kit_command("Gói Gia đình gồm cái này, cái đó và cái kia", scene, reg, word_ages_s=None)
    assert p_no_tray["status"] == "ask"
    assert p_no_tray["tray_id"] is None

    # 4. Missing requested tray MUST block with tray_id=None (ZERO silent substitution to tray_blue!)
    scene_no_red = Scene(objects=scene.objects, trays={"tray_blue": scene.trays["tray_blue"]}, holds=[], now=5.0)
    p_missing_red = parse_kit_command("Gói Gia đình gồm modem và nguồn bỏ vào khay đỏ", scene_no_red, reg)
    assert p_missing_red["status"] == "blocked"
    assert p_missing_red["tray_id"] is None


@pytest.mark.parametrize("obs_mode", ["PRIVILEGED_SIM", "RGB_CAMERA_PERCEPTION"])
def test_kit_e2e_pack_and_return_both_observation_modes(tmp_path: Path, obs_mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Full /kit/propose -> /kit/run (pack) -> /kit/propose (return) -> /kit/run (return) E2E."""
    from src.vmimic_v10.studio_v10_router import STATE_V10, create_v10_router

    orig_vault = STATE_V10.vault
    orig_reg = STATE_V10.commands.kit_registry
    orig_lib = STATE_V10.library
    try:
        STATE_V10.vault = VerifiedSkillVault(tmp_path / f"vault_{obs_mode}")
        STATE_V10.commands.kit_registry = KitRegistry(tmp_path / f"kits_{obs_mode}.json")
        STATE_V10.library = {}
        app = FastAPI()
        app.include_router(create_v10_router())
        client = TestClient(app)

        client.post("/api/v10/disturb", json={"kind": "clear_estop"})
        r_rst = client.post(
            "/api/v10/reset",
            json={"scenario": "nominal", "seed": 3001, "embodiment": "vnpt_arm_7dof", "observation_mode": obs_mode, "kit_box_mode": True},
        )
        assert r_rst.status_code == 200
        assert STATE_V10.env is not None and STATE_V10.env.cfg.kit_box_mode is True

        # 1. Propose 3-item kit (0 motion)
        prop_pack = client.post(
            "/api/v10/kit/propose",
            json={
                "text_vi": "Gói Gia đình gồm modem, nguồn và cáp bỏ vào khay đỏ",
                "kit_name": "Gói Gia đình",
                "items": ["vnpt_modem", "power_adapter", "cable_pack"],
                "tray_id": "tray_red",
                "action": "pack",
            },
        )
        assert prop_pack.status_code == 200
        pj = prop_pack.json()
        assert pj["status"] == "proposed_kit" and pj["motion_executed"] is False and pj["proposal_id"]

        # In RGB_CAMERA_PERCEPTION, guard against privileged leaks during /kit/run!
        orig_methods = None
        if obs_mode == "RGB_CAMERA_PERCEPTION":
            assert STATE_V10.env is not None
            orig_methods = (
                STATE_V10.env.get_object_pose,
                STATE_V10.env.get_privileged_state,
                STATE_V10.env.get_obstacle_pose,
                STATE_V10.env.verify_task_success,
            )

            def _leak(*_a: Any, **_kw: Any) -> Any:
                raise AssertionError("PRIVILEGED_LEAK")

            STATE_V10.env.get_object_pose = _leak  # type: ignore[method-assign]
            STATE_V10.env.get_privileged_state = _leak  # type: ignore[method-assign]
            STATE_V10.env.get_obstacle_pose = _leak  # type: ignore[method-assign]
            STATE_V10.env.verify_task_success = _leak  # type: ignore[method-assign]

        # 2. Run pack
        run_pack = client.post(
            "/api/v10/kit/run",
            json={"proposal_id": pj["proposal_id"], "observation_mode": obs_mode},
        )
        assert run_pack.status_code == 200, run_pack.text
        rp = run_pack.json()
        assert rp["kit_box_mode"] is True
        assert rp["all_passed"] is True, f"Pack failed in {obs_mode}: {rp}"
        assert rp["completed_count"] == 3
        assert all(it["vault_state"] == "VERIFIED" for it in rp["items"])

        # Ground-truth real tray_red wall verification after pack
        if orig_methods is not None:
            assert STATE_V10.env is not None
            (
                STATE_V10.env.get_object_pose,
                STATE_V10.env.get_privileged_state,
                STATE_V10.env.get_obstacle_pose,
                STATE_V10.env.verify_task_success,
            ) = orig_methods
        assert STATE_V10.env is not None
        for oid in ("vnpt_modem", "power_adapter", "cable_pack"):
            v_real = STATE_V10.env.verify_task_success(oid, "tray_red", settle_steps=10)
            assert v_real["passed"] is True, f"{oid} failed real tray_red box wall verify: {v_real}"

        # 3. Propose LIFO return
        prop_ret = client.post("/api/v10/kit/propose", json={"text_vi": "Làm ngược lại", "action": "return"})
        assert prop_ret.status_code == 200
        prj = prop_ret.json()
        assert prj["status"] == "proposed_kit" and prj["action"] == "return" and prj["proposal_id"]

        # Re-arm anti-cheat monkeypatch during camera return!
        if obs_mode == "RGB_CAMERA_PERCEPTION":
            def _leak2(*_a: Any, **_kw: Any) -> Any:
                raise AssertionError("PRIVILEGED_LEAK")

            STATE_V10.env.get_object_pose = _leak2  # type: ignore[method-assign]
            STATE_V10.env.get_privileged_state = _leak2  # type: ignore[method-assign]
            STATE_V10.env.get_obstacle_pose = _leak2  # type: ignore[method-assign]
            STATE_V10.env.verify_task_success = _leak2  # type: ignore[method-assign]

        # 4. Run return
        run_ret = client.post(
            "/api/v10/kit/run",
            json={"proposal_id": prj["proposal_id"], "observation_mode": obs_mode},
        )
        assert run_ret.status_code == 200, run_ret.text
        rr = run_ret.json()
        assert rr["all_passed"] is True, f"Return failed in {obs_mode}: {rr}"
        assert rr["completed_count"] == 3
        assert rr["requested_items"] == ["cable_pack", "power_adapter", "vnpt_modem"]
    finally:
        if STATE_V10.env is not None:
            STATE_V10.env.close()
            STATE_V10.env = None
        STATE_V10.vault = orig_vault
        STATE_V10.commands.kit_registry = orig_reg
        STATE_V10.library = orig_lib


def test_voice_command_kit_flow_approve_and_cancel(tmp_path: Path) -> None:
    """Spoken /api/v10/command supports kit propose -> 'đồng ý' -> approved_kit and 'bỏ đi ạ' cancel."""
    from src.vmimic_v10.studio_v10_router import STATE_V10, create_v10_router

    orig_reg = STATE_V10.commands.kit_registry
    try:
        STATE_V10.commands.kit_registry = KitRegistry(tmp_path / "kits_voice.json")
        app = FastAPI()
        app.include_router(create_v10_router())
        client = TestClient(app)
        client.post("/api/v10/disturb", json={"kind": "clear_estop"})
        client.post("/api/v10/reset", json={"seed": 3001})

        # 1. Propose kit via /command -> cancel with "bỏ đi ạ"
        r1 = client.post(
            "/api/v10/command",
            json={"text_vi": "Gói Gia đình gồm modem, nguồn và cáp bỏ vào khay đỏ"},
        ).json()
        assert r1["status"] == "proposed_kit" and r1["proposal_id"]

        r_no = client.post("/api/v10/command", json={"text_vi": "bỏ đi ạ"}).json()
        assert r_no["status"] == "no"
        r_yes_after_cancel = client.post("/api/v10/command", json={"text_vi": "đồng ý"}).json()
        assert r_yes_after_cancel["status"] == "ask"

        # 2. Propose again -> confirm with "đồng ý" -> approved_kit
        r2 = client.post(
            "/api/v10/command",
            json={"text_vi": "Combo Văn phòng gồm modem và nguồn vào khay xanh"},
        ).json()
        assert r2["status"] == "proposed_kit" and r2["kit_name"] == "Combo Văn phòng"

        r_ok = client.post("/api/v10/command", json={"text_vi": "đồng ý"}).json()
        assert r_ok["status"] == "approved_kit"
        assert r_ok["proposal_id"] == r2["proposal_id"]
        assert r_ok["tray_id"] == "tray_blue"
    finally:
        STATE_V10.commands.kit_registry = orig_reg


# ---------------------------------------------------------------------------
# 3. Perception 0.55x-1.35x Lighting & White Lookalike Rejection
# ---------------------------------------------------------------------------


def test_perception_illumination_sweep_and_white_lookalike_rejection() -> None:
    env = VNPTStationEnv(SceneConfig(seed=3001, randomize=False, headless=False))
    det = CameraObjectDetector()
    try:
        orig_render = env.render_rgb_depth
        for scale in (0.55, 0.75, 1.0, 1.25, 1.35):
            def _scaled(camera: str = "overhead_cam", s: float = scale):
                rgb, depth = orig_render(camera=camera)
                return np.clip(rgb.astype(np.float32) * s, 0, 255).astype(np.uint8), depth

            env.render_rgb_depth = _scaled  # type: ignore[method-assign]
            res = det.detect_scene(env)
            gt = env.get_privileged_state()
            err = det.evaluate_localization_error(res, gt)
            for oid in ("vnpt_modem", "power_adapter", "cable_pack", "sim_kit"):
                assert oid in res["objects"], f"Missing {oid} at {scale}x lighting"
                assert err["per_object_xy_err_mm"][oid] < 10.0, f"{oid} err too high at {scale}x: {err}"
            assert "tray_red" in res["trays"] and "tray_blue" in res["trays"]

        # Inject a white rectangular lookalike WITHOUT a green LED strip
        def _with_lookalike(camera: str = "overhead_cam"):
            rgb, depth = orig_render(camera=camera)
            rgb = rgb.copy()
            depth = depth.copy()
            rgb[145:175, 45:80] = (248, 250, 252)
            depth[145:175, 45:80] = depth[145:175, 45:80] - 0.025
            return rgb, depth

        env.render_rgb_depth = _with_lookalike  # type: ignore[method-assign]
        res_la = det.detect_scene(env)
        gt = env.get_privileged_state()
        err_la = det.evaluate_localization_error(res_la, gt)
        assert res_la["distractor_rejected_count"] >= 1
        assert "vnpt_modem" in res_la["objects"]
        assert err_la["per_object_xy_err_mm"]["vnpt_modem"] < 10.0
    finally:
        env.close()


# ---------------------------------------------------------------------------
# 4. Fail-Closed Vault Digest, Observation Mode Mismatch & FORCE_LIMIT Memory
# ---------------------------------------------------------------------------


def test_vault_fail_closed_digest_obs_mode_telemetry_and_force_limit_memory(tmp_path: Path) -> None:
    vault = VerifiedSkillVault(tmp_path / "vault")
    vault.register_skill(
        skill_id="sk_p0",
        skill_name="P0 Skill",
        version="v10.1",
        provenance={"hash": "h1"},
        supported_embodiments=["vnpt_arm_7dof"],
        preconditions=[],
        postconditions=[],
        environment_assumptions=[],
        safety_constraints={"max_retries": 3},
        skill_artifact={"provenance_hash": "h1", "primary_object_id": "vnpt_modem"},
        disambiguated_rules={"resolved_hypothesis": "ALWAYS_COLOR_RED"},
    )
    ev = vault.evaluate_and_transition(
        "sk_p0", "v10.1", n_trials=5, n_passed=5, safety_violations=0, observation_mode="PRIVILEGED_SIM"
    )
    assert ev["state"] == "VERIFIED"

    # Default check (require_matching_observation_mode=False): eligible=True AND reports observation_mode_mismatch=True!
    g_cam = vault.check_execution_eligibility(
        "sk_p0", "v10.1", embodiment="vnpt_arm_7dof", observation_mode="RGB_CAMERA_PERCEPTION"
    )
    assert g_cam["eligible"] is True
    assert g_cam["observation_mode_mismatch"] is True
    assert g_cam["validated_observation_mode"] == "PRIVILEGED_SIM"

    # Opt-in strict check blocks mismatch
    g_strict = vault.check_execution_eligibility(
        "sk_p0",
        "v10.1",
        embodiment="vnpt_arm_7dof",
        observation_mode="RGB_CAMERA_PERCEPTION",
        require_matching_observation_mode=True,
    )
    assert g_strict["eligible"] is False
    assert "observation_mode_mismatch" in g_strict["reason"]

    # Fail-closed when verified_bundle_digest is emptied/corrupted in registry JSON even if state=="VERIFIED"!
    reg = json.loads(vault.registry_file.read_text(encoding="utf-8"))
    reg["skills"][0]["verified_bundle_digest"] = ""
    vault.registry_file.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    g_corrupt = vault.check_execution_eligibility("sk_p0", "v10.1", embodiment="vnpt_arm_7dof")
    assert g_corrupt["eligible"] is False
    assert g_corrupt["channel"] == "BLOCKED"
    assert "verified_bundle_digest" in g_corrupt["reason"]

    # Failure memory has FORCE_LIMIT recovery candidates
    assert "FORCE_LIMIT" in RECOVERY_CANDIDATES
    mem = FailureMemoryStore(tmp_path / "fm.json")
    rec = mem.retrieve_recovery_strategy("FORCE_LIMIT", "vnpt_modem", {"fragile": True}, retry_idx=0, memory_mode="none")
    assert rec["recovery_action"] == "retract_gentle_retry"
    assert rec["param_adjustments"]["grip_force_scale"] <= 0.95


# ---------------------------------------------------------------------------
# 5. UPPAAL Urgent Sync & Assignment Parity
# ---------------------------------------------------------------------------


def test_uppaal_urgent_sync_assignment_parity_and_325_states(tmp_path: Path) -> None:
    rep = verify_supervisory_controller()
    assert rep["verified"] is True
    assert rep["total_reachable_states"] == 325
    assert rep["unexercised_rules"] == []

    arts = export_uppaal_artifacts(tmp_path)
    xml_txt = Path(arts["xml_path"]).read_text(encoding="utf-8")
    q_txt = Path(arts["queries_path"]).read_text(encoding="utf-8")

    # Must parse as valid XML and declare urgent broadcast channel
    root = ET.fromstring(xml_txt)
    decl = root.findtext("declaration") or ""
    assert "urgent broadcast chan estop_tick;" in decl
    assert "(Supervisor.EXECUTE and estop) --> Supervisor.ESTOP" in q_txt

    transitions = root.findall("./template/transition")
    estop_overrides = [
        t for t in transitions
        if any(lbl.attrib.get("kind") == "comments" and lbl.text == "estop_override" for lbl in t.findall("label"))
    ]
    assert len(estop_overrides) == 7
    for t in estop_overrides:
        syncs = [lbl.text for lbl in t.findall("label") if lbl.attrib.get("kind") == "synchronisation"]
        assert syncs == ["estop_tick!"]

    rec_ready = [
        t for t in transitions
        if any(lbl.attrib.get("kind") == "comments" and lbl.text == "recovery_plan_ready" for lbl in t.findall("label"))
    ]
    assert len(rec_ready) == 1
    assigns_rr = [lbl.text for lbl in rec_ready[0].findall("label") if lbl.attrib.get("kind") == "assignment"]
    assert assigns_rr == ["at_target = false"]

    ret_exh = [
        t for t in transitions
        if any(lbl.attrib.get("kind") == "comments" and lbl.text == "retries_exhausted" for lbl in t.findall("label"))
    ]
    assert len(ret_exh) == 1
    assigns_re = [lbl.text for lbl in ret_exh[0].findall("label") if lbl.attrib.get("kind") == "assignment"]
    assert assigns_re == ["human_in_zone = false, timed_out = false"]


# ---------------------------------------------------------------------------
# 6. VNPT Adapter /v1 URL Normalization, Usage Tokens, Schema Split & Unit Economics
# ---------------------------------------------------------------------------


def test_vnpt_adapter_url_normalization_usage_schema_and_unit_economics() -> None:
    vnpt = _load_vnpt()
    seen_urls: list[str] = []

    def _handler(req: httpx.Request) -> httpx.Response:
        seen_urls.append(str(req.url))
        if req.url.path.endswith("/chat/completions"):
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": json.dumps({"rule": "ALWAYS_COLOR_RED", "contradictory": False, "reasoning_vi": "Khay đỏ"})}}],
                    "usage": {"prompt_tokens": 210, "completion_tokens": 42, "total_tokens": 252},
                },
            )
        if req.url.path.endswith("/audio/transcriptions"):
            return httpx.Response(200, json={"text": "Đặt modem vào khay đỏ"})
        if req.url.path.endswith("/audio/speech"):
            return httpx.Response(200, content=b"FAKE_MP3_BYTES")
        return httpx.Response(404)

    # Base URL WITH /v1 MUST NOT produce /v1/v1/...
    a_with_v1 = vnpt.VNPTAIAdapter(
        base_url="https://api.vnpt.local/v1/",
        api_key="real-test-token",
        demo_mode=False,
        http_transport=httpx.MockTransport(_handler),
    )
    assert a_with_v1.estimate_unit_economics()["source"] == "LOCAL_ESTIMATE"

    r_chat = a_with_v1.parse_vietnamese_sorting_rule("Đặt vào khay đỏ")
    assert r_chat["rule"] == "ALWAYS_COLOR_RED"
    assert r_chat["provider_audit"]["upstream_schema_valid"] is True
    assert r_chat["provider_audit"]["fallback_schema_valid"] is None
    assert r_chat["provider_audit"]["prompt_tokens"] == 210
    assert r_chat["provider_audit"]["completion_tokens"] == 42
    assert r_chat["provider_audit"]["total_tokens"] == 252

    a_with_v1.transcribe_audio_bytes_smartvoice(b"RIFF....WAVE")
    a_with_v1.synthesize_speech_smartvoice("Xin chào")

    assert seen_urls == [
        "https://api.vnpt.local/v1/chat/completions",
        "https://api.vnpt.local/v1/audio/transcriptions",
        "https://api.vnpt.local/v1/audio/speech",
    ]
    econ = a_with_v1.estimate_unit_economics()
    assert econ["source"] == "LIVE_MEASURED"
    assert econ["measured_live_calls"] == 1
    assert econ["mean_total_tokens"] == 252.0

    # Base URL WITHOUT /v1 produces the exact same normalized endpoints
    a_no_v1 = vnpt.VNPTAIAdapter(
        base_url="https://api.vnpt.local",
        api_key="real-test-token",
        demo_mode=False,
        http_transport=httpx.MockTransport(_handler),
    )
    assert a_no_v1._api_url("/chat/completions") == "https://api.vnpt.local/v1/chat/completions"
    assert a_no_v1._api_url("/audio/transcriptions") == "https://api.vnpt.local/v1/audio/transcriptions"
    assert a_no_v1._api_url("/audio/speech") == "https://api.vnpt.local/v1/audio/speech"

    # HTTP 500 fallback distinguishes upstream_schema_valid=False vs fallback_schema_valid=True
    a_err = vnpt.VNPTAIAdapter(
        base_url="https://api.vnpt.local/v1",
        api_key="real-test-token",
        demo_mode=False,
        http_transport=httpx.MockTransport(lambda _r: httpx.Response(500, text="boom")),
    )
    r_fb = a_err.parse_vietnamese_sorting_rule("Luôn đặt vào khay màu đỏ")
    assert r_fb["provider_audit"]["fallback_triggered"] is True
    assert r_fb["provider_audit"]["upstream_schema_valid"] is False
    assert r_fb["provider_audit"]["fallback_schema_valid"] is True

    # goal_teaching accepts valid local fallback after HTTP 500 while still rejecting live bad schema
    trays = {
        "tray_red": {"pos": [0.21, 0.16, 0.005], "color": "red", "category": "fiber_home"},
        "tray_blue": {"pos": [0.21, -0.16, 0.005], "color": "blue", "category": "express_business"},
    }
    objs = {"vnpt_modem": {"pos_xyz": [0.04, 0.08, 0.02], "yaw_rad": 0.0, "confidence": 0.95}}
    g_fb = infer_task_goal(
        mode="demo_plus_vi_confirm",
        observed_objects=objs,
        observed_trays=trays,
        obj_id="vnpt_modem",
        instruction_vi="Luôn đặt vào khay màu đỏ",
        vnpt_adapter=a_err,
    )
    assert g_fb.inferred_tray_id == "tray_red"
    assert g_fb.provider_audit["upstream_schema_valid"] is False
    assert g_fb.provider_audit["fallback_schema_valid"] is True


# ---------------------------------------------------------------------------
# 7. Cancellation, English Word Boundaries, Router & Unified Vault Key
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("phrase", ["bỏ đi ạ", "bỏ lệnh đi", "bỏ lệnh này đi ạ", "bỏ cái lệnh này đi ạ", "hủy bỏ ạ", "bỏ qua nhé"])
def test_vietnamese_polite_cancellation_phrases(phrase: str) -> None:
    sc = Scene(objects={}, trays={}, taught=frozenset(), now=10.0)
    assert understand(phrase, sc).status == "no", f"Expected 'no' for {phrase!r}"


def test_active_clarifier_word_boundaries_and_du_phrase() -> None:
    clar = ActiveSkillClarifier()
    # English substrings inside unrelated words must NOT falsely trigger color/side/category rules!
    for text in ("ordered parcel", "bluetooth module", "bright light", "homepage info", "leftover box"):
        rule, contra, _ = clar.detect_language_rule_and_contradiction(text)
        assert rule is None and contra is False, f"False match for {text!r}: {(rule, contra)}"
    # Concession clauses ("dù ...", "bất kể ...") must allow natural phrasing without false contradiction
    for text, expected in (
        ("Luôn đặt vào khay màu đỏ dù trái hay phải", "ALWAYS_COLOR_RED"),
        ("Luôn đặt vào khay màu đỏ dù bên trái hay bên phải", "ALWAYS_COLOR_RED"),
        ("Luôn đặt vào khay màu đỏ bất kể bên trái hay bên phải", "ALWAYS_COLOR_RED"),
        ("Luôn đặt vào khay bên trái bất kể màu đỏ hay màu xanh", "ALWAYS_SIDE_LEFT"),
    ):
        rule_c, contra_c, _ = clar.detect_language_rule_and_contradiction(text)
        assert rule_c == expected and contra_c is False, f"Failed concession clause {text!r}: {(rule_c, contra_c)}"
    # Genuine contradictions without concession MUST still flag contradictory=True
    for bad in ("Đặt bên trái hay bên phải đều được", "Đặt vào khay đỏ hoặc khay xanh"):
        _, contra_b, _ = clar.detect_language_rule_and_contradiction(bad)
        assert contra_b is True, f"Expected contradiction for {bad!r}"


def test_router_demonstrate_confirm_q_mid_estop_point_mat_stream_and_unified_vault(tmp_path: Path) -> None:
    from src.vmimic_v10.studio_v10_router import STATE_V10, create_v10_router

    orig_vault = STATE_V10.vault
    orig_scene = STATE_V10.last_scene
    orig_pending = STATE_V10.pending_question
    orig_skill = STATE_V10.current_skill
    orig_lib = STATE_V10.library
    try:
        STATE_V10.vault = VerifiedSkillVault(tmp_path / "router_vault")
        STATE_V10.library = {}
        router = create_v10_router()
        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)

        # 1. /point/mat auto-initializes env when last_scene is empty
        STATE_V10.last_scene = {"objects": {}, "trays": {}}
        if STATE_V10.env is not None:
            STATE_V10.env.close()
            STATE_V10.env = None
        mat_resp = client.get("/api/v10/point/mat")
        assert mat_resp.status_code == 200
        assert mat_resp.text.count("<circle") >= 6

        # 2. /demonstrate returns confirm_q directly when instruction conflicts with demo
        client.post("/api/v10/disturb", json={"kind": "clear_estop"})
        r_conf = client.post(
            "/api/v10/demonstrate",
            json={"obj_id": "vnpt_modem", "tray_id": "tray_red", "instruction_vi": "Đặt modem vào khay xanh", "train_act_mini": False},
        )
        assert r_conf.status_code == 200
        cj = r_conf.json()
        assert cj["clarification"]["confirm_rule"] == "ALWAYS_COLOR_BLUE"
        assert cj["aborted_by_safety"] is False

        # 3. /demonstrate skips 5-trial validation on mid-demo E-stop
        import src.vmimic_v10.studio_v10_router as router_mod

        orig_collect = router_mod.collect_teacher_demo
        orig_val = router_mod._validate_skill_headless
        val_called = {"n": 0}

        def _estop_during_demo(env, obj_id, tray_id, **kw):
            if kw.get("safety_monitor") is not None:
                kw["safety_monitor"].trigger_estop("mid-demo test estop")
            return orig_collect(env, obj_id, tray_id, **kw)

        def _spy_val(*a, **kw):
            val_called["n"] += 1
            return orig_val(*a, **kw)

        router_mod.collect_teacher_demo = _estop_during_demo  # type: ignore[assignment]
        router_mod._validate_skill_headless = _spy_val  # type: ignore[assignment]
        try:
            client.post("/api/v10/disturb", json={"kind": "clear_estop"})
            r_ab = client.post(
                "/api/v10/demonstrate",
                json={"obj_id": "vnpt_modem", "tray_id": "tray_red", "instruction_vi": "Đặt modem vào khay đỏ", "train_act_mini": False},
            )
            assert r_ab.status_code == 200
            abj = r_ab.json()
            assert abj["aborted_by_safety"] is True
            assert val_called["n"] == 0
            assert abj["vault_state"] == "EXPERIMENTAL"
        finally:
            router_mod.collect_teacher_demo = orig_collect  # type: ignore[assignment]
            router_mod._validate_skill_headless = orig_val  # type: ignore[assignment]
            client.post("/api/v10/disturb", json={"kind": "clear_estop"})

        # 4. /api/v10/stream sets X-Accel-Buffering: no and Cache-Control: no-store
        stream_ep = next(r.endpoint for r in router.routes if getattr(r, "path", "") == "/api/v10/stream")
        s_resp = stream_ep()
        assert s_resp.headers.get("X-Accel-Buffering") == "no"
        assert s_resp.headers.get("Cache-Control") == "no-store"

        # 5. 13_skill_factory_engine.py uses unified "studio_vault" module key
        sf_src = (SRC / "13_skill_factory_engine.py").read_text(encoding="utf-8")
        assert '_load("15_experience_vault.py", "studio_vault")' in sf_src
        assert '"sf_vault"' not in sf_src
    finally:
        if STATE_V10.env is not None:
            STATE_V10.env.close()
            STATE_V10.env = None
        STATE_V10.vault = orig_vault
        STATE_V10.last_scene = orig_scene
        STATE_V10.pending_question = orig_pending
        STATE_V10.current_skill = orig_skill
        STATE_V10.library = orig_lib


# ---------------------------------------------------------------------------
# 8. Review-Round Regression Guards (4-Item Kit, Real Dead Gripper, Concurrency, Edge Cases)
# ---------------------------------------------------------------------------


def test_kit_parser_single_item_non_hijack_and_box_nay_pointer(tmp_path: Path) -> None:
    from src.vmimic_v10.kit_studio import _is_kit_sentence

    reg = KitRegistry(tmp_path / "kits_edge.json")
    sc = Scene(
        objects={
            "vnpt_modem": {"pos_xyz": [0.04, 0.08, 0.02], "dims_xyz": [0.072, 0.050, 0.028]},
            "power_adapter": {"pos_xyz": [0.03, -0.09, 0.02], "dims_xyz": [0.052, 0.040, 0.032]},
        },
        trays={"tray_red": {"pos": [0.24, 0.16, 0.005], "color": "red"}},
        holds=[
            Hold(start=1.0, end=1.6, xy=(0.04, 0.08)),
            Hold(start=2.0, end=2.6, xy=(0.03, -0.09)),
            Hold(start=3.0, end=3.6, xy=(0.24, 0.16)),
        ],
        now=5.0,
    )
    # Single-item commands with "bộ nguồn"/"gói sim" must NOT be hijacked as kits
    assert _is_kit_sentence("Lấy bộ nguồn bỏ vào khay đỏ", reg) is False
    assert _is_kit_sentence("Lấy gói sim bỏ vào khay đỏ", reg) is False
    # "vào hộp này" / "vào khay này" resolve to tray hold and are NOT miscounted as item pointers
    for phrase in (
        "Gói Gia đình gồm cái này, cái này bỏ vào hộp này",
        "Gói Gia đình gồm cái này, cái này bỏ vào khay này",
    ):
        res = parse_kit_command(phrase, sc, reg)
        assert res["status"] == "proposed_kit"
        assert res["tray_id"] == "tray_red"
        assert res["items"] == ["vnpt_modem", "power_adapter"]


def test_perception_frame_frozen_on_third_identical_frame_and_axis_aligned_trays() -> None:
    env = VNPTStationEnv(SceneConfig(seed=3001, randomize=False, headless=False, kit_box_mode=True))
    det = CameraObjectDetector()
    try:
        r1 = det.detect_scene(env)
        r2 = det.detect_scene(env)
        r3 = det.detect_scene(env)
        assert r1["camera_health"]["frame_frozen"] is False
        assert r2["camera_health"]["frame_frozen"] is False
        assert r3["camera_health"]["frame_frozen"] is True
        assert r3["camera_health"]["frame_frozen_count"] == 3
        # World-axis-aligned tray half_xy matches 22x14 cm kit box and 14x14 cm blue tray closely
        red_hx, red_hy = r1["trays"]["tray_red"]["half_xy"]
        blue_hx, blue_hy = r1["trays"]["tray_blue"]["half_xy"]
        assert 0.100 <= red_hx <= 0.120 and 0.068 <= red_hy <= 0.078
        assert 0.068 <= blue_hx <= 0.078 and 0.068 <= blue_hy <= 0.078
    finally:
        env.close()


def test_real_mujoco_disabled_gripper_triggers_dead_gripper_abort_fault() -> None:
    """Disables real MuJoCo gripper actuator gains (no step_eef mock) and verifies ABORT_FAULT."""
    skill = _make_modem_skill()
    env = VNPTStationEnv(SceneConfig(seed=3001, randomize=False, headless=False))
    try:
        env.model.actuator_gainprm[env.grip_l_aid, 0] = 0.0
        env.model.actuator_gainprm[env.grip_r_aid, 0] = 0.0
        env.model.actuator_biasprm[env.grip_l_aid, :] = 0.0
        env.model.actuator_biasprm[env.grip_r_aid, :] = 0.0
        tr = AutonomousStationExecutive(env).execute_skill(
            skill,
            strategy="object_centric",
            observation_mode="RGB_CAMERA_PERCEPTION",
            target_tray_override="tray_red",
            enable_recovery=True,
            record_to_memory=False,
        )
        assert tr.passed is False
        assert tr.final_mode == "ABORT_FAULT"
        assert tr.fault == "dead_gripper"
        assert "DEAD_GRIPPER" in tr.failures_detected
    finally:
        env.close()


def test_four_item_kit_pack_and_return_camera_mode_and_partial_fault_safety(tmp_path: Path) -> None:
    """4-item rotated kit pack + LIFO return in RGB_CAMERA_PERCEPTION (0 privileged leaks) + partial abort hygiene."""
    from src.vmimic_v10.studio_v10_router import STATE_V10, create_v10_router

    orig_vault = STATE_V10.vault
    orig_reg = STATE_V10.commands.kit_registry
    orig_lib = STATE_V10.library
    try:
        STATE_V10.vault = VerifiedSkillVault(tmp_path / "vault_4item")
        STATE_V10.commands.kit_registry = KitRegistry(tmp_path / "kits_4item.json")
        STATE_V10.library = {}
        app = FastAPI()
        app.include_router(create_v10_router())
        client = TestClient(app)
        client.post("/api/v10/disturb", json={"kind": "clear_estop"})
        client.post(
            "/api/v10/reset",
            json={"scenario": "nominal", "seed": 3001, "observation_mode": "RGB_CAMERA_PERCEPTION", "kit_box_mode": True},
        )
        assert STATE_V10.env is not None

        p4 = client.post(
            "/api/v10/kit/propose",
            json={
                "kit_name": "Gói Full 4 món",
                "items": ["vnpt_modem", "power_adapter", "cable_pack", "sim_kit"],
                "tray_id": "tray_red",
                "action": "pack",
            },
        ).json()
        assert p4["status"] == "proposed_kit" and p4["proposal_id"]

        orig_methods = (
            STATE_V10.env.get_object_pose,
            STATE_V10.env.get_privileged_state,
            STATE_V10.env.get_obstacle_pose,
            STATE_V10.env.verify_task_success,
        )

        def _leak(*_a: Any, **_kw: Any) -> Any:
            raise AssertionError("PRIVILEGED_LEAK")

        STATE_V10.env.get_object_pose = _leak  # type: ignore[method-assign]
        STATE_V10.env.get_privileged_state = _leak  # type: ignore[method-assign]
        STATE_V10.env.get_obstacle_pose = _leak  # type: ignore[method-assign]
        STATE_V10.env.verify_task_success = _leak  # type: ignore[method-assign]

        seen_running = {"flag": False}
        orig_refresh = STATE_V10.refresh_frame

        def _spy_refresh() -> bytes:
            if STATE_V10.running_job:
                seen_running["flag"] = True
            return orig_refresh()

        STATE_V10.refresh_frame = _spy_refresh  # type: ignore[method-assign]
        try:
            r4 = client.post(
                "/api/v10/kit/run",
                json={"proposal_id": p4["proposal_id"], "observation_mode": "RGB_CAMERA_PERCEPTION"},
            ).json()
        finally:
            STATE_V10.refresh_frame = orig_refresh  # type: ignore[method-assign]

        assert seen_running["flag"] is True
        assert STATE_V10.running_job is False
        assert r4["all_passed"] is True, f"4-item pack failed: {r4}"
        assert r4["completed_count"] == 4

        (
            STATE_V10.env.get_object_pose,
            STATE_V10.env.get_privileged_state,
            STATE_V10.env.get_obstacle_pose,
            STATE_V10.env.verify_task_success,
        ) = orig_methods
        for oid in ("vnpt_modem", "power_adapter", "cable_pack", "sim_kit"):
            v = STATE_V10.env.verify_task_success(oid, "tray_red", settle_steps=10)
            assert v["passed"] is True, f"4-item GT tray_red failed for {oid}: {v}"

        p4r = client.post("/api/v10/kit/propose", json={"text_vi": "Làm ngược lại", "action": "return"}).json()
        assert p4r["status"] == "proposed_kit" and p4r["action"] == "return"

        STATE_V10.env.get_object_pose = _leak  # type: ignore[method-assign]
        STATE_V10.env.get_privileged_state = _leak  # type: ignore[method-assign]
        STATE_V10.env.get_obstacle_pose = _leak  # type: ignore[method-assign]
        STATE_V10.env.verify_task_success = _leak  # type: ignore[method-assign]
        r4r = client.post(
            "/api/v10/kit/run",
            json={"proposal_id": p4r["proposal_id"], "observation_mode": "RGB_CAMERA_PERCEPTION"},
        ).json()
        assert r4r["all_passed"] is True, f"4-item return failed: {r4r}"
        assert r4r["completed_count"] == 4
        assert r4r["requested_items"] == ["sim_kit", "cable_pack", "power_adapter", "vnpt_modem"]

        # Mid-kit camera_freeze abort must NOT record unpacked items in last_kit_run
        (
            STATE_V10.env.get_object_pose,
            STATE_V10.env.get_privileged_state,
            STATE_V10.env.get_obstacle_pose,
            STATE_V10.env.verify_task_success,
        ) = orig_methods
        client.post(
            "/api/v10/reset",
            json={"scenario": "nominal", "seed": 3001, "observation_mode": "RGB_CAMERA_PERCEPTION", "kit_box_mode": True},
        )
        pm = client.post(
            "/api/v10/kit/propose",
            json={"kit_name": "Gói Abort", "items": ["vnpt_modem", "power_adapter"], "tray_id": "tray_red", "action": "pack"},
        ).json()
        frozen_rgb, frozen_depth = STATE_V10.env.render_rgb_depth("overhead_cam")
        STATE_V10.env.render_rgb_depth = lambda camera="overhead_cam": (frozen_rgb.copy(), frozen_depth.copy())  # type: ignore[method-assign]
        rm = client.post(
            "/api/v10/kit/run",
            json={"proposal_id": pm["proposal_id"], "observation_mode": "RGB_CAMERA_PERCEPTION"},
        ).json()
        assert rm["final_mode"] == "ABORT_FAULT"
        assert rm["completed_count"] == 0
        assert STATE_V10.commands.last_kit_run is None
    finally:
        if STATE_V10.env is not None:
            STATE_V10.env.close()
            STATE_V10.env = None
        STATE_V10.vault = orig_vault
        STATE_V10.commands.kit_registry = orig_reg
        STATE_V10.library = orig_lib


def test_vnpt_total_tokens_only_economics_and_vault_thread_safety(tmp_path: Path) -> None:
    import threading

    vnpt = _load_vnpt()
    a_tot = vnpt.VNPTAIAdapter(
        base_url="https://api.vnpt.local/v1",
        api_key="real-test-token",
        demo_mode=False,
        http_transport=httpx.MockTransport(
            lambda _r: httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": json.dumps({"rule": "FLY_TO_MARS", "contradictory": False})}}],
                    "usage": {"total_tokens": 400},
                },
            )
        ),
    )
    r_bad = a_tot.parse_vietnamese_sorting_rule("Đặt vào khay đỏ")
    assert r_bad["provider_audit"]["schema_valid"] is False
    assert a_tot.call_audit_log[-1]["schema_valid"] is False
    econ = a_tot.estimate_unit_economics()
    assert econ["source"] == "LIVE_MEASURED"
    assert econ["cost_per_call_usd"] > 0.0

    # Concurrent multi-thread writes on VerifiedSkillVault & FailureMemoryStore
    vault = VerifiedSkillVault(tmp_path / "mt_vault")
    mem = FailureMemoryStore(tmp_path / "mt_mem.json")
    errs: list[Exception] = []

    def _w_vault(tid: int) -> None:
        try:
            for k in range(5):
                sid = f"mt_sk_{tid}_{k}"
                vault.register_skill(
                    sid, sid, "v10.1", {"hash": f"h{tid}_{k}"}, ["vnpt_arm_7dof"],
                    [], [], [], {}, {"primary_object_id": "vnpt_modem"},
                )
                vault.evaluate_and_transition(sid, "v10.1", 5, 5, 0)
        except Exception as exc:
            errs.append(exc)

    def _w_mem(tid: int) -> None:
        try:
            for k in range(8):
                mem.record(
                    f"mt_sk_{tid}", "vnpt_modem", "FORCE_LIMIT", {"fragile": True},
                    {"k": k}, "retract_gentle_retry", {"grip_force_scale": 0.9}, True,
                )
        except Exception as exc:
            errs.append(exc)

    threads = [threading.Thread(target=_w_vault, args=(i,)) for i in range(4)] + [
        threading.Thread(target=_w_mem, args=(i,)) for i in range(4)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errs == []
    assert len(vault.list_skills("VERIFIED")) == 20
    assert len(mem.experiences) == 32


def test_kit_registry_vietnamese_diacritic_insensitive_dedup_and_recall(tmp_path: Path) -> None:
    """KitRegistry matches Vietnamese names regardless of diacritics and deduplicates legacy accented keys."""
    p = tmp_path / "kits_diacritic.json"
    reg = KitRegistry(p)
    reg.save_kit("Gói Gia đình", ["vnpt_modem", "power_adapter", "cable_pack"], tray_id="tray_red")

    # Accent-folded recall (e.g. ASR drops tone marks)
    hit = reg.get_kit("goi gia dinh")
    assert hit is not None
    assert hit.kit_name == "Gói Gia đình"
    assert hit.items == ["vnpt_modem", "power_adapter", "cable_pack"]

    # Re-saving unaccented variant deduplicates cleanly instead of creating 2 records
    reg.save_kit("Goi Gia dinh", ["vnpt_modem", "power_adapter"], tray_id="tray_blue")
    assert len(reg.list_kits()) == 1
    assert reg.get_kit("Gói Gia đình") is not None
    assert reg.get_kit("Gói Gia đình").tray_id == "tray_blue"

    # Legacy file with pre-existing accented key still resolves, deduplicates, and deletes cleanly
    legacy_path = tmp_path / "kits_legacy.json"
    legacy_path.write_text(
        json.dumps(
            {
                "gói gia đình": {
                    "kit_name": "Gói Gia đình",
                    "items": ["vnpt_modem", "cable_pack"],
                    "tray_id": "tray_red",
                    "created_utc": "2026-12-27T00:00:00+00:00",
                    "source": "legacy",
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    leg = KitRegistry(legacy_path)
    assert leg.get_kit("Goi Gia dinh") is not None
    leg.save_kit("Gói Gia đình", ["vnpt_modem", "power_adapter", "cable_pack"], tray_id="tray_red")
    assert len(leg.list_kits()) == 1
    assert leg.delete_kit("goi gia dinh") is True
    assert leg.list_kits() == []
