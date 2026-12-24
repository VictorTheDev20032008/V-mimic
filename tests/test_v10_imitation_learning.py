"""Unit tests for V-Mimic v10.0 Object-Centric Skill Extraction & PyTorch ACT-mini."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from src.vmimic_v10.neural_policy import (
    ObjectCentricACTPolicy,
    TemporalEnsembler,
    demos_to_chunk_dataset,
    load_act_policy,
    train_act_policy,
)
from src.vmimic_v10.object_centric_skill import (
    collect_teacher_demo,
    corrupt_demonstration,
    extract_object_centric_skill,
    plan_reanchored_waypoints,
)
from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv


def test_skill_extraction_depends_strictly_on_demo() -> None:
    # 1. Missing demo -> invalid skill (NO secret oracle fallback!)
    empty_skill = extract_object_centric_skill([])
    assert empty_skill.valid is False
    assert empty_skill.failure_reason == "missing_or_empty_demonstration"
    assert plan_reanchored_waypoints(empty_skill, np.zeros(3), 0.0, np.array([0.2, 0.1, 0.0])) == []

    # 2. Valid demo -> valid object-centric skill
    env = VNPTStationEnv(SceneConfig(seed=1001, randomize=False, headless=True))
    try:
        demo = collect_teacher_demo(env, "vnpt_modem", "tray_red", demo_id="valid_0", instruction_vi="Đặt modem vào khay đỏ")
        assert demo.success is True
    finally:
        env.close()

    valid_skill = extract_object_centric_skill([demo], instruction_vi="Đặt modem vào khay đỏ")
    assert valid_skill.valid is True
    assert valid_skill.primary_object_id == "vnpt_modem"
    assert valid_skill.primary_tray_id == "tray_red"
    assert valid_skill.n_demos_used == 1
    assert len(valid_skill.pick_rel_curve) == 8
    assert len(valid_skill.place_rel_curve) == 8

    # 3. Corrupted demo yields measurably corrupted local grasp offset!
    bad_demo = corrupt_demonstration(demo, mode="corrupted", seed=77)
    bad_skill = extract_object_centric_skill([bad_demo])
    if bad_skill.valid:
        diff_g = np.linalg.norm(
            np.asarray(bad_skill.grasp_offset_local_xyz) - np.asarray(valid_skill.grasp_offset_local_xyz)
        )
        assert diff_g > 0.04, f"Corrupted demo should shift grasp offset, got diff={diff_g}"


def test_act_mini_cvae_transformer_trains_cpu_and_saves(tmp_path: Path) -> None:
    demos = []
    for s in (1001, 1002, 1003):
        env = VNPTStationEnv(SceneConfig(seed=s, randomize=True, headless=True))
        try:
            d = collect_teacher_demo(env, "vnpt_modem", "tray_red", demo_id=f"d_{s}")
            if d.success:
                demos.append(d)
        finally:
            env.close()
    assert len(demos) >= 2

    obs_arr, act_chunks = demos_to_chunk_dataset(demos, "vnpt_modem", "tray_red")
    assert obs_arr.shape[1] == 26
    assert act_chunks.shape[1:] == (8, 5)

    ckpt = tmp_path / "act_mini.pt"
    model, report = train_act_policy(obs_arr, act_chunks, epochs=12, batch_size=32, lr=3e-3, seed=42, save_path=ckpt)
    assert isinstance(model, ObjectCentricACTPolicy)
    assert ckpt.exists()
    assert report.params_count > 50_000
    assert report.train_time_sec < 60.0
    assert report.loss_curve[-1]["val_loss"] <= report.loss_curve[0]["val_loss"] * 1.1

    loaded = load_act_policy(ckpt)
    chunk = loaded.predict_chunk(obs_arr[0])
    assert chunk.shape == (8, 5)

    ens = TemporalEnsembler()
    a0 = ens.step(chunk)
    a1 = ens.step(chunk)
    assert a0.shape == (5,) and a1.shape == (5,)
