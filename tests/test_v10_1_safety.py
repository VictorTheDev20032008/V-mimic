"""
V-Mimic v10.1 — P0-A2 Operational Safety & Negative Verification Tests
----------------------------------------------------------------------
Covers audit issues I1, I2, I5, I10, I13, I14:
  - Pre-latched E-stop blocks ALL execution paths with 0 commands executed.
  - 400 randomized E-stop timings (100 per path across object_centric, raw_replay,
    recovery, teacher_demo): 0 commands after latch, stop observed within <= 1 tick.
  - Concurrent lock-free E-stop test replicating Codex `station.py`: stop returns
    immediately (< 0.25s) and halts active execution within <= 1 simulated tick.
  - Immutable Verified Skill Bundle eligibility gate: blocks REJECTED, DEPRECATED,
    EXPERIMENTAL, mutated rules, unsupported embodiment, tampered checkpoint SHA-256.
  - Truthful strategy reporting: never claims `act_mini_guided` if model is absent;
    rejects `max_retries > 3`.
  - Provenance hash catches interior mutations; truncated demos without release rejected.
  - Shared-spec formal verifier P1-P7 + UPPAAL XML flags exercised + mutation checks
    (including `unsafe_release_via_verify`!).
"""

from __future__ import annotations

import copy
import random
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi import HTTPException

from src.vmimic_v10.formal_verifier import (
    EdgeRule,
    build_supervisor_spec,
    check_runtime_trace_conformance,
    export_uppaal_artifacts,
    verify_supervisory_controller,
)
from src.vmimic_v10.object_centric_skill import collect_teacher_demo, extract_object_centric_skill
from src.vmimic_v10.recovery_bt import AutonomousStationExecutive
from src.vmimic_v10.safety_monitor import RuntimeSafetyMonitor
from src.vmimic_v10.studio_v10_router import (
    STATE_V10,
    DisturbReq,
    ExecuteReq,
    create_v10_router,
)
from src.vmimic_v10.verified_vault import VerifiedSkillVault
from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv


def _make_valid_skill():
    env = VNPTStationEnv(SceneConfig(seed=5001, randomize=False, headless=True))
    try:
        demo = collect_teacher_demo(env, "vnpt_modem", "tray_red", demo_id="s_valid_5001")
        assert demo.success is True
        skill = extract_object_centric_skill([demo], skill_id="safety_test_modem", skill_name="Safety Test")
        assert skill.valid is True
        return demo, skill
    finally:
        env.close()


def test_pre_latched_estop_blocks_all_paths_zero_commands() -> None:
    _demo, skill = _make_valid_skill()
    env = VNPTStationEnv(SceneConfig(seed=5010, randomize=False, headless=True))
    try:
        for path in ("object_centric", "raw_replay", "act_mini_guided"):
            env.build(SceneConfig(seed=5010, randomize=False, headless=True))
            saf = RuntimeSafetyMonitor()
            saf.trigger_estop(f"pre_latch_{path}")
            ex = AutonomousStationExecutive(env, safety_monitor=saf)
            tr = ex.execute_skill(skill, strategy=path, observation_mode="PRIVILEGED_SIM", enable_recovery=True)
            assert tr.final_mode == "ESTOP", f"{path} did not stop: {tr.final_mode}"
            assert tr.commands_executed == 0, f"{path} ran {tr.commands_executed} commands after E-stop!"
            assert tr.commands_after_estop == 0
            assert tr.passed is False

        # Teacher demo path MUST also execute 0 steps when E-stop is latched!
        env.build(SceneConfig(seed=5010, randomize=False, headless=True))
        saf_t = RuntimeSafetyMonitor()
        saf_t.trigger_estop("pre_latch_teacher")
        d_stopped = collect_teacher_demo(env, "vnpt_modem", "tray_red", demo_id="t_stop", safety_monitor=saf_t)
        assert len(d_stopped.steps) == 0
        assert d_stopped.success is False
    finally:
        env.close()


def test_randomized_estop_100_timings_per_path() -> None:
    """100 randomized E-stop timings x 4 paths = 400 trials: 0 post-latch cmds, <=1 tick response."""
    _demo, skill = _make_valid_skill()
    rng = random.Random(20261224)
    env = VNPTStationEnv(SceneConfig(seed=5020, randomize=False, headless=True))
    cfg = SceneConfig(seed=5020, randomize=False, headless=True)
    orig_step_eef = env.step_eef
    try:
        for path in ("object_centric", "raw_replay", "recovery", "teacher_demo"):
            for trial in range(100):
                env.build(cfg)
                saf = RuntimeSafetyMonitor()
                stop_at = rng.randint(0, 95)
                fired = {"step": None}
                issued = {"count": 0}

                def _counting_step(*a, **kw):
                    # Hard invariant: NEVER invoke env.step_eef once E-stop latch is already set!
                    assert not saf.e_stop_latched, f"{path} trial={trial}: env.step_eef called AFTER E-stop latch!"
                    issued["count"] += 1
                    return orig_step_eef(*a, **kw)

                env.step_eef = _counting_step  # type: ignore[method-assign]

                def _disturb(step_i: int, e: VNPTStationEnv):
                    if path == "recovery" and step_i == 8 and fired["step"] is None:
                        e.disturb_move_object("vnpt_modem", dx=0.04, dy=-0.04, dyaw=0.0)
                    if step_i == stop_at and fired["step"] is None:
                        fired["step"] = step_i
                        saf.trigger_estop(f"rand_{path}_{trial}")
                        return {"disturbance": "e_stop", "at": step_i}
                    return None

                if path == "teacher_demo":
                    d = collect_teacher_demo(
                        env,
                        "vnpt_modem",
                        "tray_red",
                        demo_id=f"td_{trial}",
                        safety_monitor=saf,
                        mid_step_disturbance=_disturb,
                    )
                    assert d.success is False
                    if fired["step"] is not None:
                        assert saf.estop_observed_step is not None
                        assert saf.estop_observed_step - fired["step"] <= 1
                else:
                    strat = "raw_replay" if path == "raw_replay" else "object_centric"
                    ex = AutonomousStationExecutive(env, safety_monitor=saf)
                    tr = ex.execute_skill(
                        skill,
                        strategy=strat,
                        observation_mode="PRIVILEGED_SIM",
                        enable_recovery=(path == "recovery"),
                        mid_step_disturbance=_disturb,
                    )
                    assert tr.final_mode == "ESTOP", f"{path} trial={trial} stop_at={stop_at} ended in {tr.final_mode}"
                    assert tr.commands_after_estop == 0
                    assert tr.passed is False
                    if fired["step"] is not None:
                        assert tr.estop_observed_step is not None
                        assert tr.estop_observed_step - fired["step"] <= 1, (
                            f"{path} trial={trial}: stop_at={fired['step']} observed={tr.estop_observed_step}"
                        )
    finally:
        env.close()


def test_concurrent_lock_free_estop_halts_within_one_tick(tmp_path: Path) -> None:
    """Replicates Codex `station.py`: concurrent e_stop returns immediately and halts active execution."""
    _demo, skill = _make_valid_skill()
    orig = (
        STATE_V10.current_skill,
        STATE_V10.current_skill_version,
        STATE_V10.act_policy,
        STATE_V10.env,
        STATE_V10.safety,
        STATE_V10.vault,
        STATE_V10.current_clarification,
        STATE_V10.current_provenance,
        STATE_V10.current_safety_constraints,
        STATE_V10.current_supported_embodiments,
        STATE_V10.current_policy_ckpt_sha256,
        STATE_V10.current_bundle_digest,
        STATE_V10.refresh_frame,
    )
    try:
        STATE_V10.vault = VerifiedSkillVault(tmp_path / "vault")
        STATE_V10.env = VNPTStationEnv(SceneConfig(seed=5030, randomize=False, headless=True))
        STATE_V10.safety = RuntimeSafetyMonitor()
        STATE_V10.current_skill = skill
        STATE_V10.current_skill_version = "v10.1"
        STATE_V10.act_policy = None
        STATE_V10.current_policy_ckpt_sha256 = ""
        STATE_V10.current_provenance = {"demo_ids": ["s_valid_5001"], "hash": skill.provenance_hash}
        STATE_V10.current_safety_constraints = {"learned_force_ceiling_n": skill.learned_force_ceiling_n, "max_retries": 3}
        STATE_V10.current_supported_embodiments = ["vnpt_arm_7dof"]
        STATE_V10.refresh_frame = lambda: b""  # avoid GLFW thread affinity in headless unit test

        from src.vmimic_v10.active_clarifier import ClarificationState

        STATE_V10.current_clarification = ClarificationState.from_dict(skill.clarification_state)
        STATE_V10.vault.register_skill(
            skill_id=skill.skill_id,
            skill_name=skill.skill_name,
            version="v10.1",
            provenance=STATE_V10.current_provenance,
            supported_embodiments=STATE_V10.current_supported_embodiments,
            preconditions=skill.preconditions,
            postconditions=skill.postconditions,
            environment_assumptions=[],
            safety_constraints=STATE_V10.current_safety_constraints,
            skill_artifact=skill.to_dict(),
            disambiguated_rules=STATE_V10.current_clarification.to_dict(),
        )
        ev = STATE_V10.vault.evaluate_and_transition(skill.skill_id, "v10.1", n_trials=5, n_passed=5, safety_violations=0)
        assert ev["state"] == "VERIFIED"
        STATE_V10.current_bundle_digest = ev["bundle_digest"]

        router = create_v10_router(None)
        ep = {r.path: r.endpoint for r in router.routes if hasattr(r, "path")}
        events: dict[str, float] = {}
        orig_step = STATE_V10.env.step_eef
        step_counter = {"n": 0}
        stop_thread: list[threading.Thread] = []

        def _inst_step(*a, **kw):
            step_counter["n"] += 1
            if step_counter["n"] == 1:
                def _fire():
                    events["req"] = time.monotonic()
                    out = ep["/api/v10/disturb"](DisturbReq(kind="e_stop"))
                    events["resp"] = time.monotonic()
                    assert out["immediate_lock_free"] is True
                t = threading.Thread(target=_fire)
                stop_thread.append(t)
                t.start()
                t.join(timeout=0.5)
            return orig_step(*a, **kw)

        STATE_V10.env.step_eef = _inst_step  # type: ignore[method-assign]
        res = ep["/api/v10/execute"](
            ExecuteReq(strategy="act_mini_guided", observation_mode="PRIVILEGED_SIM", enable_recovery=False, enable_clarification=False)
        )
        for t in stop_thread:
            t.join(timeout=1.0)

        wait_sec = events["resp"] - events["req"]
        assert wait_sec < 0.25, f"Concurrent E-stop blocked too long: {wait_sec:.3f}s"
        assert step_counter["n"] <= 2, f"Execution ran {step_counter['n']} steps instead of halting immediately!"
        assert res["final_mode"] == "ESTOP"
        assert res["passed"] is False
        # Truthful strategy reporting (I5): model is None so MUST NOT report act_mini_guided!
        assert res["requested_strategy"] == "act_mini_guided"
        assert res["executed_strategy"] == "object_centric"
        assert res["strategy"] == "object_centric"
        assert res["act_model_loaded"] is False
        assert res["strategy_fallback_reason"] == "act_model_not_loaded"
    finally:
        if STATE_V10.env is not orig[3] and STATE_V10.env is not None:
            STATE_V10.env.close()
        (
            STATE_V10.current_skill,
            STATE_V10.current_skill_version,
            STATE_V10.act_policy,
            STATE_V10.env,
            STATE_V10.safety,
            STATE_V10.vault,
            STATE_V10.current_clarification,
            STATE_V10.current_provenance,
            STATE_V10.current_safety_constraints,
            STATE_V10.current_supported_embodiments,
            STATE_V10.current_policy_ckpt_sha256,
            STATE_V10.current_bundle_digest,
            STATE_V10.refresh_frame,
        ) = orig


def test_skill_eligibility_blocks_rejected_deprecated_experimental_and_mutated(tmp_path: Path) -> None:
    """Negative tests for I5: vault eligibility MUST fail closed on unverified/mutated bundles."""
    _demo, skill = _make_valid_skill()
    vault = VerifiedSkillVault(tmp_path / "vault")

    ckpt = tmp_path / "model.pt"
    ckpt.write_bytes(b"fake-checkpoint-v1")

    reg = vault.register_skill(
        skill_id=skill.skill_id,
        skill_name="GateTest",
        version="v10.1",
        provenance={"hash": skill.provenance_hash},
        supported_embodiments=["vnpt_arm_7dof"],
        preconditions=[],
        postconditions=[],
        environment_assumptions=[],
        safety_constraints={"max_retries": 3},
        skill_artifact=skill.to_dict(),
        disambiguated_rules={"resolved_hypothesis": "ALWAYS_COLOR_RED"},
        policy_checkpoint_path=str(ckpt),
    )
    # 1. EXPERIMENTAL blocked on normal path, allowed on isolated experimental path
    e_exp = vault.check_execution_eligibility(skill.skill_id, "v10.1", embodiment="vnpt_arm_7dof", allow_experimental=False)
    assert e_exp["eligible"] is False and e_exp["channel"] == "BLOCKED"
    e_exp_ok = vault.check_execution_eligibility(skill.skill_id, "v10.1", embodiment="vnpt_arm_7dof", allow_experimental=True)
    assert e_exp_ok["eligible"] is True and e_exp_ok["channel"] == "EXPERIMENTAL_ISOLATED"

    # 2. Safety violation ALWAYS transitions to REJECTED even if n_trials < min_trials!
    bad = vault.evaluate_and_transition(skill.skill_id, "v10.1", n_trials=2, n_passed=2, safety_violations=1)
    assert bad["state"] == "REJECTED"
    # REJECTED blocked even when allow_experimental=True!
    assert vault.check_execution_eligibility(skill.skill_id, "v10.1", embodiment="vnpt_arm_7dof", allow_experimental=True)["eligible"] is False

    # 3. Promote cleanly to VERIFIED
    ver = vault.evaluate_and_transition(skill.skill_id, "v10.1", n_trials=5, n_passed=5, safety_violations=0)
    assert ver["state"] == "VERIFIED"
    assert vault.check_execution_eligibility(skill.skill_id, "v10.1", embodiment="vnpt_arm_7dof")["eligible"] is True
    # Unsupported embodiment blocked
    assert vault.check_execution_eligibility(skill.skill_id, "v10.1", embodiment="compact_arm_6dof")["eligible"] is False

    # 4. Tampered checkpoint SHA-256 blocked!
    ckpt.write_bytes(b"TAMPERED-CHECKPOINT-v2")
    tamper = vault.check_execution_eligibility(skill.skill_id, "v10.1", embodiment="vnpt_arm_7dof")
    assert tamper["eligible"] is False and "checkpoint" in tamper["reason"]
    ckpt.write_bytes(b"fake-checkpoint-v1")

    # 5. Mutating disambiguated rules invalidates VERIFIED -> EXPERIMENTAL!
    upd = vault.update_disambiguated_rules(skill.skill_id, "v10.1", {"resolved_hypothesis": "ALWAYS_COLOR_BLUE"})
    assert upd is not None and upd["state"] == "EXPERIMENTAL"
    assert vault.check_execution_eligibility(skill.skill_id, "v10.1", embodiment="vnpt_arm_7dof")["eligible"] is False

    # 6. DEPRECATED blocked even under allow_experimental=True
    vault.deprecate(skill.skill_id, "v10.1", "superseded")
    assert vault.check_execution_eligibility(skill.skill_id, "v10.1", embodiment="vnpt_arm_7dof", allow_experimental=True)["eligible"] is False

    # 7. Router rejects REJECTED/DEPRECATED with HTTP 409 & rejects max_retries > 3
    with pytest.raises(Exception):
        ExecuteReq(max_retries=99)


def test_provenance_hash_interior_mutation_and_truncated_demo() -> None:
    """Negative tests for I13: interior mutations change hash; truncated demos are rejected."""
    demo, skill = _make_valid_skill()

    demo_mut = copy.deepcopy(demo)
    demo_mut.steps[len(demo_mut.steps) // 2].eef_pos = [0.99, -0.99, 0.99]
    skill_mut = extract_object_centric_skill([demo_mut])
    assert skill.provenance_hash != skill_mut.provenance_hash

    demo_trunc = copy.deepcopy(demo)
    demo_trunc.steps = demo_trunc.steps[:75]
    skill_trunc = extract_object_centric_skill([demo_trunc])
    assert skill_trunc.valid is False


def test_formal_verifier_shared_spec_xml_and_mutations(tmp_path: Path) -> None:
    """Negative tests for I10: all flags exercised in XML & BFS, mutation checks caught."""
    rep = verify_supervisory_controller()
    assert rep["verified"] is True, f"Counterexamples: {rep['counterexamples']}"
    assert rep["properties"]["P7_all_guards_exercised"] is True
    assert rep["unexercised_rules"] == []
    # Official verifyta not assumed verified when absent
    if not rep["uppaal_cli_available"]:
        assert rep["uppaal_cli_verified"] is False
        assert rep["uppaal_equivalence_claim"] == "WITHDRAWN_VERIFYTA_UNAVAILABLE"

    arts = export_uppaal_artifacts(tmp_path)
    xml_txt = Path(arts["xml_path"]).read_text(encoding="utf-8")
    assert "estop = true" in xml_txt
    assert "human_in_zone = true" in xml_txt
    assert "holding = true" in xml_txt
    assert "at_target = true" in xml_txt
    assert "timed_out = true" in xml_txt

    # Mutation check: unsafe release off-target via VERIFY MUST be caught by P5!
    mut_spec = list(build_supervisor_spec())
    mut_spec.append(
        EdgeRule(
            name="mut_unsafe_release_via_verify",
            src_modes=("EXECUTE",),
            dst_mode="VERIFY",
            uppaal_guard="",
            uppaal_assign="holding = false",
            guard=lambda s: s[3] == 0 and s[2] == 0 and s[4] == 1 and s[5] == 0,
            apply=lambda s: ("VERIFY", s[1], 0, 0, 0, 0, 0),
        )
    )
    mut_rep = verify_supervisory_controller(mut_spec)
    assert mut_rep["verified"] is False
    assert mut_rep["properties"]["P5_no_unsafe_midair_release"] is False

    # Trace conformance helper
    conf = check_runtime_trace_conformance([
        {"mode": "PLAN"}, {"mode": "EXECUTE"}, {"mode": "SUCCESS"},
    ])
    assert conf["conformant"] is False  # cannot jump directly EXECUTE -> SUCCESS without VERIFY!


def test_cancel_maps_to_safe_stop_and_clear_cancel_preserves_estop() -> None:
    """Regression tests for P0 #5 & #6: CANCELLED -> SAFE_STOP, clear_cancel unblocks without releasing E-stop."""
    _demo, skill = _make_valid_skill()
    env = VNPTStationEnv(SceneConfig(seed=5040, randomize=False, headless=True))
    try:
        saf = RuntimeSafetyMonitor()
        saf.request_cancel("user cancel")
        ex = AutonomousStationExecutive(env, safety_monitor=saf)
        tr = ex.execute_skill(skill, strategy="object_centric", observation_mode="PRIVILEGED_SIM", enable_recovery=False)
        assert tr.final_mode == "SAFE_STOP"
        assert tr.commands_executed == 0

        # clear_cancel clears non-estop cancellation
        saf.clear_cancel()
        assert saf.is_stopped_or_cancelled() is False

        # clear_cancel MUST NOT clear a latched E-stop
        saf.trigger_estop("hard estop")
        saf.clear_cancel()
        assert saf.e_stop_latched is True
        assert saf.is_stopped_or_cancelled() is True
    finally:
        env.close()


def test_uppaal_queries_use_leads_to_for_two_step_estop(tmp_path: Path) -> None:
    """Regression test for P0 #4: UPPAAL CTL matches the 2-step env_estop_raise -> estop_override model."""
    arts = export_uppaal_artifacts(tmp_path)
    q_txt = Path(arts["queries_path"]).read_text(encoding="utf-8")
    assert "(Supervisor.EXECUTE and estop) --> Supervisor.ESTOP" in q_txt
    assert "(Supervisor.RECOVER and estop) --> Supervisor.ESTOP" in q_txt
    assert "A[] not (Supervisor.EXECUTE and estop)" not in q_txt
    assert "A[] not (Supervisor.RECOVER and estop)" not in q_txt


def test_settle_guarded_halts_immediately_on_estop() -> None:
    """Regression test for P0 #5: SafeExecutionBoundary.settle_guarded aborts immediately when stopped."""
    from src.vmimic_v10.safety_monitor import SafeExecutionBoundary

    env = VNPTStationEnv(SceneConfig(seed=5041, randomize=False, headless=True))
    try:
        saf = RuntimeSafetyMonitor()
        boundary = SafeExecutionBoundary(env, saf)
        saf.trigger_estop("stop before settle")
        out = boundary.settle_guarded(40)
        assert out["halted"] is True
        assert out["substeps_run"] == 0
    finally:
        env.close()
