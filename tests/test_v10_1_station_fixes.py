"""Regression tests for the carry-speed, camera-view, GL-thread, recording-race and source/destination fixes."""

from __future__ import annotations

import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from src.vmimic_v10.active_clarifier import ActiveSkillClarifier
from src.vmimic_v10.object_centric_skill import (
    CARRY_PEAK_SPEED_MPS,
    CONTROL_TICK_S,
    collect_teacher_demo,
    extract_object_centric_skill,
    segment_steps,
)
from src.vmimic_v10.perception import CameraObjectDetector
from src.vmimic_v10.recovery_bt import AutonomousStationExecutive
from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv


@pytest.mark.parametrize("dist", [0.05, 0.2, 0.45])
@pytest.mark.parametrize("scale", [0.5, 1.0])
def test_carry_segments_never_exceed_peak_speed(dist: float, scale: float) -> None:
    n = segment_steps("TRANSPORT", 26, np.zeros(3), np.array([dist, 0.0, 0.0]), scale)
    peak = 0.5 * math.pi * dist / (n * CONTROL_TICK_S)
    assert peak <= CARRY_PEAK_SPEED_MPS + 1e-9
    assert n >= 26


def test_empty_hand_segments_keep_their_step_count() -> None:
    assert segment_steps("APPROACH", 24, np.zeros(3), np.array([0.5, 0.0, 0.0])) == 24


def _modem_skill():
    env = VNPTStationEnv(SceneConfig(seed=1001, randomize=False, headless=True))
    try:
        return extract_object_centric_skill([collect_teacher_demo(env, "vnpt_modem", "tray_red")])
    finally:
        env.close()


@pytest.mark.parametrize("obj_id", ["vnpt_modem", "power_adapter", "cable_pack"])
def test_skill_taught_once_moves_item_there_and_back(obj_id: str) -> None:
    """Table -> red -> blue -> red. Before the speed cap most red -> blue carries dropped the item."""
    env = VNPTStationEnv(SceneConfig(seed=1001, randomize=False, headless=True))
    try:
        skill = extract_object_centric_skill([collect_teacher_demo(env, obj_id, "tray_red")])
    finally:
        env.close()
    assert skill.valid

    for seed in (7001, 7002, 7003):
        env = VNPTStationEnv(SceneConfig(seed=seed, randomize=True, headless=True))
        try:
            for tray in ("tray_red", "tray_blue", "tray_red"):
                tr = AutonomousStationExecutive(env).execute_skill(
                    skill,
                    observation_mode="PRIVILEGED_SIM",
                    target_tray_override=tray,
                    record_to_memory=False,
                )
                assert tr.passed, f"{obj_id} seed={seed} -> {tray}: {tr.failures_detected}"
        finally:
            env.close()


def _camera_error(env: VNPTStationEnv, obj_id: str) -> tuple[float, float]:
    """(centre error in mm, rotation error in degrees modulo 90)."""
    det = CameraObjectDetector().detect_scene(env)["objects"][obj_id]
    pos, yaw = env.get_object_pose(obj_id)
    err_mm = 1000.0 * float(np.linalg.norm(np.asarray(det["pos_xyz"][:2]) - pos[:2]))
    return err_mm, abs((math.degrees(det["yaw_rad"] - float(yaw)) + 45.0) % 90.0 - 45.0)


def test_square_item_rotation_follows_its_edges() -> None:
    """The cable pack is square: PCA has no major axis there and was off by 26 degrees on average."""
    for seed in (7101, 7102, 7103):
        env = VNPTStationEnv(SceneConfig(seed=seed, randomize=True, headless=False))
        try:
            assert _camera_error(env, "cable_pack")[1] < 3.0
        finally:
            env.close()


def _arm_parked_over_tray() -> VNPTStationEnv:
    env = VNPTStationEnv(SceneConfig(seed=7001, randomize=True, headless=False))
    red = env.get_privileged_state()["trays"]["tray_red"]["pos"]
    env._set_freejoint_pose("vnpt_modem", np.array([red[0], red[1], 0.03]), 0.0)
    for _ in range(80):
        env.step_eef(np.array([red[0], red[1], 0.16]), 0.0, -1.0)
    return env


def test_arm_leaves_camera_view_before_first_look(monkeypatch: pytest.MonkeyPatch) -> None:
    """After a placement the arm hides part of the item; the first look must happen with a clear view."""
    env = _arm_parked_over_tray()
    seen: list[float] = []
    real = AutonomousStationExecutive.observe

    def _spy(self, *a, **k):
        if not seen:
            seen.append(_camera_error(self.env, "vnpt_modem")[0])
            self.safety.trigger_estop()  # the first look is all this test needs
        return real(self, *a, **k)

    monkeypatch.setattr(AutonomousStationExecutive, "observe", _spy)
    try:
        AutonomousStationExecutive(env).execute_skill(
            _modem_skill(), observation_mode="RGB_CAMERA_PERCEPTION", target_tray_override="tray_blue", record_to_memory=False
        )
    finally:
        env.close()
    assert seen[0] < 5.0


@pytest.mark.parametrize("kind", ["swap_trays", "obstacle"])
def test_held_item_survives_a_change_on_the_table(kind: str) -> None:
    """Backing off used to jerk the item out of the jaws, and the camera then lost it under the hand."""
    skill = _modem_skill()
    env = VNPTStationEnv(SceneConfig(seed=3003, randomize=True, headless=False))
    fired: list[int] = []

    def disturb(step: int, e: VNPTStationEnv):
        if fired or step < 70:
            return None
        fired.append(step)
        assert e.is_object_grasped("vnpt_modem")
        return e.disturb_swap_trays() if kind == "swap_trays" else e.disturb_place_obstacle((0.12, 0.11, 0.072))

    try:
        tr = AutonomousStationExecutive(env).execute_skill(
            skill,
            observation_mode="RGB_CAMERA_PERCEPTION",
            target_tray_override="tray_red",
            mid_step_disturbance=disturb,
            record_to_memory=False,
        )
    finally:
        env.close()
    assert tr.passed
    assert tr.failures_detected == ["TARGET_MOVED" if kind == "swap_trays" else "OBSTACLE_DETECTED"]


def test_unresolved_rule_asks_without_moving_the_arm() -> None:
    env = _arm_parked_over_tray()
    skill = _modem_skill()
    skill.clarification_state = {**skill.clarification_state, "conflict_detected": True, "conflict_reason": "test"}
    before = env.get_eef_pos().copy()
    try:
        tr = AutonomousStationExecutive(env).execute_skill(
            skill, observation_mode="RGB_CAMERA_PERCEPTION", record_to_memory=False
        )
        assert tr.final_mode == "ABSTAIN_CONFLICT"
        assert tr.commands_executed == 0
        assert float(np.linalg.norm(env.get_eef_pos() - before)) < 1e-6
    finally:
        env.close()


def test_renderer_lives_on_one_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    import mujoco

    calls: list[tuple[str, int]] = []

    class _FakeRenderer:
        def __init__(self, model, height, width):
            calls.append(("create", threading.get_ident()))
            self._shape = (height, width, 3)

        def disable_depth_rendering(self): ...
        def enable_depth_rendering(self): ...
        def update_scene(self, data, camera): ...

        def render(self):
            calls.append(("render", threading.get_ident()))
            return np.zeros(self._shape, dtype=np.uint8)

        def close(self):
            calls.append(("close", threading.get_ident()))

    monkeypatch.setattr(mujoco, "Renderer", _FakeRenderer)
    with ThreadPoolExecutor(max_workers=1) as gl, ThreadPoolExecutor(max_workers=3) as callers:
        gl_id = gl.submit(threading.get_ident).result()
        env = VNPTStationEnv(SceneConfig(seed=1, headless=False), render_executor=gl)
        for _ in range(3):
            callers.submit(env.render_rgb).result()
            callers.submit(env.render_rgb_depth).result()
            callers.submit(env.build, SceneConfig(seed=2, headless=False)).result()
        gl.submit(env.render_rgb).result(timeout=20)  # already on the GL thread: must not deadlock
        env.close()
    assert {kind for kind, _ in calls} == {"create", "render", "close"}
    assert {tid for _, tid in calls} == {gl_id}


def test_rebuild_waits_for_frame_in_flight() -> None:
    with ThreadPoolExecutor(max_workers=1) as gl:
        env = VNPTStationEnv(SceneConfig(seed=1, headless=True), render_executor=gl)
        model_before = env.model
        seen: list[bool] = []

        def _slow_frame() -> None:
            time.sleep(0.4)
            seen.append(env.model is model_before)

        gl.submit(_slow_frame)
        env.build(SceneConfig(seed=2, headless=True))
        assert seen == [True]
        env.close()


@pytest.mark.parametrize(
    ("text", "rule"),
    [
        ("Lấy từ khay đỏ bỏ sang khay xanh", "ALWAYS_COLOR_BLUE"),
        ("Chuyển đồ từ hộp xanh sang hộp đỏ", "ALWAYS_COLOR_RED"),
        ("Đưa modem từ khay bên trái về khay bên phải", "ALWAYS_SIDE_RIGHT"),
        ("Từ nay luôn đặt vào khay đỏ", "ALWAYS_COLOR_RED"),
    ],
)
def test_source_tray_is_not_a_competing_destination(text: str, rule: str) -> None:
    assert ActiveSkillClarifier().detect_language_rule_and_contradiction(text) == (rule, False, "")


@pytest.mark.parametrize(
    "text",
    [
        "Đặt vào khay đỏ và khay xanh",
        "Lấy đồ từ khay đỏ",
        "Chuyển từ khay đỏ sang khay xanh hoặc khay bên trái",
        "Không phải chuyển từ khay đỏ sang khay xanh",
    ],
)
def test_unclear_destination_still_pauses(text: str) -> None:
    rule, contradictory, reason = ActiveSkillClarifier().detect_language_rule_and_contradiction(text)
    assert rule is None and contradictory and reason


def test_recording_waits_for_scene_of_selected_map() -> None:
    import src.studio_server as srv

    eng = srv.RealTimeStudioEngine.__new__(srv.RealTimeStudioEngine)
    eng._lock = threading.Lock()
    eng._map_reset_flag = threading.Event()
    eng.map_id, eng.mount_mode = "ball_sorting", "fixed_bench"

    eng._latest_scene_state = {}
    with pytest.raises(RuntimeError):
        eng._wait_scene_ready(0.1)
    eng._latest_scene_state = {"map_id": "other_map", "mount_mode": "fixed_bench"}
    with pytest.raises(RuntimeError):
        eng._wait_scene_ready(0.1)

    ready = {"map_id": "ball_sorting", "mount_mode": "fixed_bench", "bodies": {}}
    threading.Timer(0.2, lambda: setattr(eng, "_latest_scene_state", ready)).start()
    eng._wait_scene_ready(5.0)

    eng._map_reset_flag.set()  # a pending reset means the published poses are about to change
    with pytest.raises(RuntimeError):
        eng._wait_scene_ready(0.1)


def _studio_client():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.vmimic_v10.studio_v10_router import create_v10_router

    app = FastAPI()
    app.include_router(create_v10_router())
    return TestClient(app)


def test_default_teaching_sentence_gives_a_usable_skill() -> None:
    """ "khay đỏ bên trái" names one tray twice: teaching works, and the robot asks only once the trays are swapped."""
    client = _studio_client()
    client.post("/api/v10/reset", json={"seed": 3001})
    taught = client.post("/api/v10/demonstrate", json={"train_act_mini": False}).json()  # same sentence as the page default
    assert taught["vault_state"] == "VERIFIED"

    client.post("/api/v10/reset", json={"seed": 3001})
    run = client.post("/api/v10/execute", json={"strategy": "object_centric"}).json()
    assert run["passed"] and run["target_tray_used"] == "tray_red"

    client.post("/api/v10/reset", json={"seed": 3001, "scenario": "swapped_trays"})
    asked = client.post("/api/v10/execute", json={"strategy": "object_centric"}).json()
    assert asked["final_mode"] == "CLARIFY" and asked["clarification_question_vi"]
    assert asked["target_tray_used"] is None


def test_studio_asks_before_a_spoken_rule_overrides_the_taught_one() -> None:
    from src.vmimic_v10.studio_v10_router import STATE_V10

    client = _studio_client()

    def _say(**body) -> dict:
        r = client.post("/api/v10/clarify", json=body)
        assert r.status_code == 200, r.text
        return r.json()

    def _run():
        return client.post("/api/v10/execute", json={"strategy": "object_centric", "observation_mode": "PRIVILEGED_SIM"})

    client.post("/api/v10/reset", json={"seed": 3001, "observation_mode": "PRIVILEGED_SIM"})
    taught = client.post(
        "/api/v10/demonstrate",
        json={"obj_id": "vnpt_modem", "tray_id": "tray_red", "instruction_vi": "Đặt modem vào khay xanh", "train_act_mini": False},
    )
    assert taught.status_code == 200, taught.text

    # The sentence contradicts the demo: the robot keeps the taught tray, asks, and does not move.
    pending = client.get("/api/v10/status").json()["clarification_pending"]
    assert pending["confirm_rule"] == "ALWAYS_COLOR_BLUE" and "khay đỏ" in pending["question_vi"]
    before = STATE_V10.env.get_eef_pos().copy()
    assert _run().status_code == 409
    assert np.allclose(STATE_V10.env.get_eef_pos(), before)

    kept = _say(confirm=False)
    assert (kept["status"], kept["resolved_hypothesis"]) == ("kept_taught_rule", "ALWAYS_COLOR_RED")
    assert client.post("/api/v10/clarify", json={"confirm": True}).status_code == 409  # nothing left to confirm

    unclear = _say(answer_vi="Hôm nay trời đẹp")
    assert (unclear["status"], unclear["resolved_hypothesis"]) == ("not_understood", "ALWAYS_COLOR_RED")

    asked = _say(answer_vi="Từ nay modem luôn đặt vào khay xanh")
    assert (asked["status"], asked["resolved_hypothesis"]) == ("confirm_needed", "ALWAYS_COLOR_RED")
    changed = _say(answer_vi="Theo lời nói")
    assert (changed["status"], changed["resolved_hypothesis"]) == ("clarified", "ALWAYS_COLOR_BLUE")
    assert changed["revalidated"] and changed["vault_state"] == "VERIFIED"

    client.post("/api/v10/reset", json={"seed": 3001, "observation_mode": "PRIVILEGED_SIM"})
    run = _run()
    assert run.status_code == 200, run.text
    assert run.json()["passed"] and run.json()["target_tray_used"] == "tray_blue"
