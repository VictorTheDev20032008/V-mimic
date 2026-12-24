"""Unit tests for V-Mimic v10.0 Safety Monitor, Formal Verifier, Failure Memory, BT Recovery & Verified Vault."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from src.vmimic_v10.failure_memory import FailureMemoryStore
from src.vmimic_v10.formal_verifier import export_uppaal_artifacts, verify_supervisory_controller
from src.vmimic_v10.object_centric_skill import collect_teacher_demo, extract_object_centric_skill
from src.vmimic_v10.recovery_bt import AutonomousStationExecutive
from src.vmimic_v10.safety_monitor import RuntimeSafetyMonitor
from src.vmimic_v10.verified_vault import VerifiedSkillVault
from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv


def test_formal_verifier_exhaustive_and_uppaal_export(tmp_path: Path) -> None:
    report = verify_supervisory_controller()
    assert report["verified"] is True, f"Counterexamples: {report['counterexamples']}"
    assert report["counterexamples"] == []
    assert all(report["properties"].values())
    assert report["total_reachable_states"] > 20

    arts = export_uppaal_artifacts(tmp_path)
    xml_p = Path(arts["xml_path"])
    q_p = Path(arts["queries_path"])
    assert xml_p.exists() and "<nta>" in xml_p.read_text(encoding="utf-8")
    assert q_p.exists() and "A[] not deadlock" in q_p.read_text(encoding="utf-8")


def test_runtime_safety_monitor_independent_checks() -> None:
    mon = RuntimeSafetyMonitor()
    cur = np.array([0.10, 0.0, 0.16])

    # 1. Workspace clamping
    safe_p, _, _, st = mon.check_and_shield(1, cur, 0.0, np.array([0.99, 0.99, -0.50]), 0.0, -1.0)
    assert st == "WARNING_CLAMPED"
    assert safe_p[0] <= mon.cfg.ws_max_xyz[0] and safe_p[2] >= mon.cfg.ws_min_xyz[2]

    # 2. Mid-air release blocked
    _, _, sg, st = mon.check_and_shield(2, np.array([0.05, 0.0, 0.18]), 0.0, np.array([0.05, 0.0, 0.18]), 0.0, -1.0, object_grasped=True, target_tray_xy=(0.21, 0.16))
    assert st == "INTERVENTION_RELEASE_BLOCKED" and sg > 0.0

    # 3. Hard contact force limit
    sp, _, _, st = mon.check_and_shield(3, cur, 0.0, cur, 0.0, 0.8, object_grasped=True, object_is_fragile=True, contact_force_n=60.0)
    assert st == "INTERVENTION_FORCE_LIMIT" and sp[2] > cur[2]

    # 4. Human restricted zone pause
    sp, _, _, st = mon.check_and_shield(4, cur, 0.0, np.array([0.25, 0.0, 0.16]), 0.0, 0.8, object_grasped=True, human_hand_in_zone=True)
    assert st == "SAFE_PAUSE_HUMAN" and sp[0] == cur[0]

    # 5. Timeout & retry bound
    _, _, _, st = mon.check_and_shield(500, cur, 0.0, cur, 0.0, -1.0)
    assert st == "SAFE_STOP_TIMEOUT"
    _, _, _, st = mon.check_and_shield(5, cur, 0.0, cur, 0.0, -1.0, retries_used=5)
    assert st == "SAFE_STOP_RETRIES"

    # 6. Latched E-stop dominates
    mon.trigger_estop("test estop")
    _, _, _, st = mon.check_and_shield(6, cur, 0.0, np.array([0.12, 0.0, 0.10]), 0.0, -1.0, object_grasped=True)
    assert st == "ESTOP_ACTIVE"
    mon.clear_estop()
    assert mon.e_stop_latched is False


def test_failure_memory_retrieval_and_verified_vault(tmp_path: Path) -> None:
    mem = FailureMemoryStore(tmp_path / "fm.json")
    for _ in range(4):
        mem.record("s1", "vnpt_modem", "OBJECT_DROPPED", {"friction_scale": 0.72, "low_friction": True}, {}, "rescan_firm_slow_transport", {"grip_force_scale": 1.28}, True)
        mem.record("s1", "vnpt_modem", "OBJECT_DROPPED", {"friction_scale": 0.72, "low_friction": True}, {}, "naive_retry_place", {"grip_force_scale": 1.0}, False)

    got = mem.retrieve_recovery_strategy("OBJECT_DROPPED", "vnpt_modem", {"friction_scale": 0.75, "low_friction": True}, memory_mode="retrieved")
    assert got["recovery_action"] == "rescan_firm_slow_transport"
    shuf = mem.retrieve_recovery_strategy("OBJECT_DROPPED", "vnpt_modem", {"friction_scale": 0.75, "low_friction": True}, memory_mode="shuffled")
    assert shuf["source"].startswith("shuffled_wrong_category:")

    vault = VerifiedSkillVault(tmp_path / "vault")
    vault.register_skill("sk_good", "Good", "v1", {"demo": "d1"}, ["vnpt_arm_7dof"], [], [], [], {}, {})
    e_ok = vault.evaluate_and_transition("sk_good", "v1", n_trials=10, n_passed=9, safety_violations=0)
    assert e_ok["state"] == "VERIFIED"

    vault.register_skill("sk_bad", "Bad", "v1", {"demo": "d2"}, ["vnpt_arm_7dof"], [], [], [], {}, {})
    e_bad = vault.evaluate_and_transition("sk_bad", "v1", n_trials=10, n_passed=3, safety_violations=1, failure_cases=[{"err": "slip"}])
    assert e_bad["state"] == "REJECTED"
    assert len(vault.list_quarantined_files()) == 1


def test_bt_autonomous_recovery_on_object_moved_and_dropped(tmp_path: Path) -> None:
    env_d = VNPTStationEnv(SceneConfig(seed=1001, randomize=False, headless=True))
    try:
        demo = collect_teacher_demo(env_d, "vnpt_modem", "tray_red", demo_id="d0")
        skill = extract_object_centric_skill([demo])
    finally:
        env_d.close()

    # Disturbance 1: object moved right before grasp
    env = VNPTStationEnv(SceneConfig(seed=3001, randomize=False, headless=True))
    try:
        mem = FailureMemoryStore(tmp_path / "fm_bt.json")
        exec_bt = AutonomousStationExecutive(env, failure_memory=mem)
        fired = {"done": False}

        def _disturb(step_i: int, e: VNPTStationEnv):
            if step_i == 12 and not fired["done"]:
                fired["done"] = True
                return e.disturb_move_object("vnpt_modem", dx=0.04, dy=-0.04, dyaw=0.0)
            return None

        tr = exec_bt.execute_skill(skill, strategy="object_centric", observation_mode="PRIVILEGED_SIM", enable_recovery=True, mid_step_disturbance=_disturb)
        assert tr.passed is True, f"Recovery failed: {tr.to_dict()}"
        assert "OBJECT_MOVED" in tr.failures_detected
        assert tr.retries_used >= 1
    finally:
        env.close()
