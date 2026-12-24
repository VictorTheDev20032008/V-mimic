"""
V-Mimic v10.1 — P0-A1 Evaluation, Reproducibility, ACT Split & Readiness Tests
------------------------------------------------------------------------------
Covers audit issues I3, I4, I6, I11, I15, I16, I17:
  - Center-inside / edge-outside object FAILS `verify_task_success`.
  - Retained grasp (fingers closed / touching) FAILS `verify_task_success`.
  - Moving / unsettled object FAILS `verify_task_success`.
  - Wrong-tray placement FAILS `IndependentTaskEvaluator` (wrong_target_placement=True).
  - Hard-force violation + placement separates `ordinary_success` from `clean_completion`.
  - Episode-level ACT split guarantees zero episode overlap + full checkpoint provenance + exact param count 190373.
  - Overlapping tray move coordinates are rejected explicitly (I16).
  - `MuJoCoWarningTracker` attributes QACC warnings to the exact trial.
  - `/health` honestly reports `v10_ready=False` when router fails to load (I11).
  - `/api/v10/frame.jpg` carries advancing `X-Frame-Seq` and flags `frame_stale=True` on render error (I17).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient

from src.vmimic_v10.evaluator import (
    IndependentTaskEvaluator,
    MuJoCoWarningTracker,
    TaskObjective,
    TraceWriter,
    mcnemar_discordant_pairs,
    reconcile_traces_vs_summary,
)
from src.vmimic_v10.neural_policy import (
    ObjectCentricACTPolicy,
    demos_to_chunk_dataset,
    split_demos_by_episode,
    train_act_policy,
    train_act_policy_from_demos,
)
from src.vmimic_v10.object_centric_skill import collect_teacher_demo
from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv


def test_verify_task_success_rejects_overhang_retained_grasp_and_motion() -> None:
    env = VNPTStationEnv(SceneConfig(seed=5101, randomize=False, headless=True))
    try:
        tpos = env.trays_meta["tray_red"]["pos"]

        # 1. Center inside tray_red (dx=0.060 <= 0.066), BUT edge at 0.096 > 0.070!
        env._set_freejoint_pose("vnpt_modem", np.array([tpos[0] + 0.060, tpos[1], 0.019]), 0.0)
        env.grip_cmd_norm = -1.0
        env._apply_gripper(-1.0)
        v_edge = env.verify_task_success("vnpt_modem", "tray_red", settle_steps=0)
        assert v_edge["full_footprint_contained"] is False
        assert v_edge["passed"] is False

        # 2. Properly centered inside tray_red, but gripper still closed (retained grasp!)
        env._set_freejoint_pose("vnpt_modem", np.array([tpos[0], tpos[1], 0.019]), 0.0)
        env._apply_gripper(0.95)
        env.grip_cmd_norm = 0.95
        v_held = env.verify_task_success("vnpt_modem", "tray_red", settle_steps=0)
        assert v_held["physically_detached"] is False
        assert v_held["passed"] is False

        # 3. Released & centered, but moving fast (unsettled!)
        env._apply_gripper(-1.0)
        env.grip_cmd_norm = -1.0
        # Open gripper fully with a few substeps while keeping object velocity high
        env.settle(15)
        import mujoco
        jid = mujoco.mj_name2id(env.model, mujoco.mjtObj.mjOBJ_JOINT, "fj_vnpt_modem")
        dadr = int(env.model.jnt_dofadr[jid])
        env.data.qvel[dadr] = 0.50  # 0.5 m/s linear speed!
        v_mov = env.verify_task_success("vnpt_modem", "tray_red", settle_steps=0)
        assert v_mov["settled_stable"] is False
        assert v_mov["passed"] is False

        # 4. Properly centered, detached, settled -> PASSES!
        env.data.qvel[dadr : dadr + 6] = 0.0
        env.settle(20)
        v_ok = env.verify_task_success("vnpt_modem", "tray_red", settle_steps=0)
        assert v_ok["full_footprint_contained"] is True
        assert v_ok["physically_detached"] is True
        assert v_ok["settled_stable"] is True
        assert v_ok["placed_in_tray_id"] == "tray_red"
        assert v_ok["passed"] is True
    finally:
        env.close()


def test_independent_evaluator_wrong_tray_and_unsafe_separation(tmp_path: Path) -> None:
    env = VNPTStationEnv(SceneConfig(seed=5102, randomize=False, headless=True))
    try:
        ev = IndependentTaskEvaluator()
        obj = TaskObjective(
            objective_id="t_wrong_1",
            intended_object_id="vnpt_modem",
            intended_tray_id="tray_red",
            intended_rule="ALWAYS_COLOR_RED",
            scenario_name="wrong_tray_fixture",
            seed=5102,
            embodiment="vnpt_arm_7dof",
            observation_mode="PRIVILEGED_SIM",
        )
        # Put modem cleanly inside tray_blue instead of intended tray_red!
        bpos = env.trays_meta["tray_blue"]["pos"]
        env._set_freejoint_pose("vnpt_modem", np.array([bpos[0], bpos[1], 0.019]), 0.0)
        env.grip_cmd_norm = -1.0
        env._apply_gripper(-1.0)
        env.settle(20)

        res_wrong = ev.evaluate_trial(
            env,
            obj,
            {"final_mode": "SUCCESS", "target_tray_used": "tray_blue", "safety_violations": 0, "obstacle_collisions": 0, "peak_transient_force_n": 10.0},
            settle_steps=0,
        )
        assert res_wrong.ordinary_success is False
        assert res_wrong.clean_completion is False
        assert res_wrong.wrong_target_placement is True
        assert res_wrong.placed_in_tray_id == "tray_blue"
        assert res_wrong.goal_inferred_correctly is False

        # Put modem cleanly inside tray_red, BUT with a hard force violation!
        rpos = env.trays_meta["tray_red"]["pos"]
        env._set_freejoint_pose("vnpt_modem", np.array([rpos[0], rpos[1], 0.019]), 0.0)
        env.settle(20)
        res_unsafe = ev.evaluate_trial(
            env,
            obj,
            {"final_mode": "SUCCESS", "target_tray_used": "tray_red", "safety_violations": 1, "obstacle_collisions": 0, "peak_transient_force_n": 49.0},
            settle_steps=0,
        )
        assert res_unsafe.ordinary_success is True
        assert res_unsafe.unsafe_execution is True
        assert res_unsafe.clean_completion is False

        # Trace writer & reconciliation
        tw = TraceWriter(tmp_path / "traces.jsonl", run_id="unit_test")
        tw.write(experiment="exp_u", variant="v1", objective=obj, trace_dict={"final_mode": "SUCCESS"}, evaluation=res_wrong)
        rec = reconcile_traces_vs_summary(tw.path, {"exp_u:v1": {"trials": 1, "ordinary_success": 0, "clean_completion": 0}})
        assert rec["reconciled"] is True
        bad_rec = reconcile_traces_vs_summary(tw.path, {"exp_u:v1": {"trials": 1, "ordinary_success": 1, "clean_completion": 1}})
        assert bad_rec["reconciled"] is False

        disc = mcnemar_discordant_pairs([True, True, False, True], [True, False, True, False])
        assert disc["a_only_pass"] == 2 and disc["b_only_pass"] == 1
    finally:
        env.close()


def test_tray_overlap_rejected_and_qacc_warning_attributed(tmp_path: Path) -> None:
    env = VNPTStationEnv(SceneConfig(seed=5103, randomize=False, headless=True))
    try:
        # Codex I16 exact coordinates: (0.24, -0.14) overlaps tray_blue at (0.21, -0.16)
        with pytest.raises(ValueError, match="overlap"):
            env.disturb_move_tray("tray_red", (0.24, -0.14))
        assert env.check_trays_non_overlapping() is True

        # Valid non-overlapping move succeeds!
        out = env.disturb_move_tray("tray_red", (0.24, 0.04))
        assert out["new_xy"] == [0.24, 0.04]
        assert env.check_trays_non_overlapping() is True
    finally:
        env.close()

    # Simulated MuJoCo log warning attribution (I17)
    fake_log = tmp_path / "MUJOCO_LOG.TXT"
    fake_log.write_text("previous warning line\n", encoding="utf-8")
    with MuJoCoWarningTracker(fake_log) as wt:
        with fake_log.open("a", encoding="utf-8") as f:
            f.write("WARNING: Nan, Inf or huge value in QACC at DOF 3. The simulation is unstable. Time = 1.6420.\n")
    assert len(wt.warnings) == 1
    assert "QACC at DOF 3" in wt.warnings[0]


def test_act_episode_level_split_zero_overlap_and_provenance(tmp_path: Path) -> None:
    """Verifies I6 & I15 fixes: zero episode overlap, checkpoint provenance, exact param count."""
    assert ObjectCentricACTPolicy().count_parameters() == 190373

    demos = []
    for s in (5110, 5111, 5112):
        e = VNPTStationEnv(SceneConfig(seed=s, randomize=True, headless=True))
        try:
            d = collect_teacher_demo(e, "vnpt_modem", "tray_red", demo_id=f"ep_{s}")
            if d.success:
                demos.append(d)
        finally:
            e.close()
    assert len(demos) == 3

    tr_d, va_d = split_demos_by_episode(demos, val_fraction=0.33, seed=42)
    assert set(d.demo_id for d in tr_d).isdisjoint(d.demo_id for d in va_d)

    ckpt = tmp_path / "act_v10_1.pt"
    _model, rep = train_act_policy_from_demos(demos, "vnpt_modem", "tray_red", epochs=4, batch_size=32, save_path=ckpt)
    assert rep.zero_episode_overlap is True
    assert rep.split_strategy == "episode_level"
    assert set(rep.train_episodes).isdisjoint(set(rep.val_episodes))
    assert rep.params_count == 190373
    assert len(rep.checkpoint_sha256) == 64

    blob = torch.load(str(ckpt), map_location="cpu", weights_only=False)
    prov = blob["provenance"]
    assert prov["zero_episode_overlap"] is True
    assert prov["train_demo_ids"] and prov["val_demo_ids"]
    assert "git_commit" in prov and "torch_version" in prov

    # Also verify direct train_act_policy(obs, act, episode_ids=...) enforces zero overlap
    obs_arr, act_chunks, ep_ids = demos_to_chunk_dataset(demos, "vnpt_modem", "tray_red", return_episode_ids=True)
    _, rep2 = train_act_policy(obs_arr, act_chunks, epochs=2, episode_ids=ep_ids)
    assert rep2.zero_episode_overlap is True
    assert set(rep2.train_episodes).isdisjoint(set(rep2.val_episodes))


def test_health_readiness_and_frame_freshness_truthful() -> None:
    """Verifies I11 & I17: /health reflects actual router load state; frames carry advancing seq & stale flag."""
    import src.studio_server as srv
    from src.vmimic_v10.studio_v10_router import STATE_V10

    client = TestClient(srv.app)
    orig_loaded = srv.V10_ROUTER_LOADED
    orig_err = srv.V10_ROUTER_ERROR
    try:
        # Normal state
        h_ok = client.get("/health").json()
        assert h_ok["version"] == "9.0"
        assert h_ok["v10_ready"] is True
        assert h_ok["v10_engine"] == "10.0"
        assert "capabilities" in h_ok

        # Simulate router load failure -> /health MUST NOT claim v10 ready!
        srv.V10_ROUTER_LOADED = False
        srv.V10_ROUTER_ERROR = "SimulatedImportError: torch missing"
        h_bad = client.get("/health").json()
        assert h_bad["v10_ready"] is False
        assert h_bad["v10_engine"] is None
        assert "torch missing" in h_bad["v10_router_error"]
        srv.V10_ROUTER_LOADED = orig_loaded
        srv.V10_ROUTER_ERROR = orig_err

        # Frame freshness headers (call via TestClient so GLFW context stays on HTTP worker thread!)
        client.post("/api/v10/reset", json={"scenario": "nominal", "seed": 5120, "embodiment": "vnpt_arm_7dof", "observation_mode": "RGB_CAMERA_PERCEPTION"})
        r1 = client.get("/api/v10/frame.jpg")
        assert r1.status_code == 200
        seq1 = int(r1.headers["X-Frame-Seq"])
        assert r1.headers["X-Frame-Stale"] == "false"

        client.post("/api/v10/disturb", json={"kind": "place_obstacle"})
        r2 = client.get("/api/v10/frame.jpg")
        seq2 = int(r2.headers["X-Frame-Seq"])
        assert seq2 > seq1
        assert r2.headers["X-Frame-Stale"] == "false"

        # Simulate stale render failure -> header & status MUST report stale=true!
        with STATE_V10._meta_lock:
            STATE_V10.frame_stale = True
            STATE_V10.last_render_error = "SimulatedRenderError"
        r3 = client.get("/api/v10/frame.jpg")
        assert r3.headers["X-Frame-Stale"] == "true"
        st_meta = client.get("/api/v10/status").json()["frame_meta"]
        assert st_meta["stale"] is True and st_meta["render_error"] == "SimulatedRenderError"
    finally:
        srv.V10_ROUTER_LOADED = orig_loaded
        srv.V10_ROUTER_ERROR = orig_err
        srv.engine.shutdown()
