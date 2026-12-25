"""Spoken commands and pointing at the station: what is understood, what is asked, and what never moves the robot."""

from __future__ import annotations

import time

import cv2
import mujoco
import numpy as np
import pytest

from src.vmimic_v10.pointing import (
    FRONT_CORNERS,
    ITEM_REACH_M,
    FingertipFinder,
    Hold,
    PointingTracker,
    items_at,
    table_to_mat,
    table_to_overhead,
    tray_at,
)
from src.vmimic_v10.station_commands import Scene, says_stop, understand

_ITEMS = {
    "vnpt_modem": ((0.209, 0.16), (0.072, 0.05)),  # in the red tray
    "power_adapter": ((0.03, -0.088), (0.052, 0.04)),
    "cable_pack": ((-0.029, 0.0), (0.048, 0.048)),
    "sim_kit": ((0.099, -0.011), (0.056, 0.04)),
}
OBJECTS = {k: {"pos_xyz": [*p, 0.02], "dims_xyz": [*d, 0.03]} for k, (p, d) in _ITEMS.items()}
TRAYS = {"tray_red": {"pos": [0.21, 0.16, 0.005], "color": "red"}, "tray_blue": {"pos": [0.21, -0.16, 0.005], "color": "blue"}}
ON_ADAPTER, ON_BLUE = (0.03, -0.09), (0.2, -0.15)
POINTED = {"holds": [Hold(96, 97.5, ON_ADAPTER), Hold(98, 99.6, ON_BLUE)]}
MOVED = {"last_move": {"obj_id": "vnpt_modem", "from_tray": "tray_blue", "to_tray": "tray_red"}}
FROM_TABLE = {"last_move": {"obj_id": "vnpt_modem", "from_tray": None, "to_tray": "tray_red"}}


def _scene(**known) -> Scene:
    return Scene(OBJECTS, TRAYS, taught=frozenset(OBJECTS), now=100.0, **known)


@pytest.mark.parametrize(
    ("text", "known", "obj", "tray"),
    [
        ("Chuyển modem sang khay xanh", {}, "vnpt_modem", "tray_blue"),
        ("chuyển đồ ở khay đỏ sang khay xanh được không", {}, "vnpt_modem", "tray_blue"),
        ("từ khay đỏ chuyển modem qua khay xanh nhé", {}, "vnpt_modem", "tray_blue"),
        ("chuyển modem sang khay xanh luôn", {}, "vnpt_modem", "tray_blue"),
        ("chuyển modem sang bên kia", {}, "vnpt_modem", "tray_blue"),
        ("chuyển nó sang khay còn lại", MOVED, "vnpt_modem", "tray_blue"),
        ("làm ngược lại đi", MOVED, "vnpt_modem", "tray_blue"),
        ("bỏ dây mạng vô khay đỏ", {}, "cable_pack", "tray_red"),
        ("chuyển hộp sim vào khai đỏ", {}, "sim_kit", "tray_red"),  # as speech recognition may write it
        ("bỏ cái này vào đây", POINTED, "power_adapter", "tray_blue"),
        ("bỏ cái này vô đây", POINTED, "power_adapter", "tray_blue"),
        ("bỏ hộp này vào hộp kia", POINTED, "power_adapter", "tray_blue"),
        ("khay xanh", {"draft_obj": "sim_kit"}, "sim_kit", "tray_blue"),  # answers "vào khay nào?"
        ("cái này", {**POINTED, "draft_tray": "tray_red"}, "power_adapter", "tray_red"),
        ("đây", {**POINTED, "draft_obj": "sim_kit"}, "sim_kit", "tray_blue"),
    ],
)
def test_command_is_understood(text: str, known: dict, obj: str, tray: str) -> None:
    r = understand(text, _scene(**known))
    assert (r.status, r.obj_id, r.tray_id) == ("proposed", obj, tray), r.message_vi


@pytest.mark.parametrize(
    ("text", "known", "status"),
    [
        ("bỏ cái này vào đây", {}, "ask"),  # nobody is pointing
        ("lấy modem", {}, "ask"),
        ("đặt sim vào khay đỏ hay khay xanh", {}, "ask"),
        ("đưa cục nguồn với sim vào khay đỏ", {}, "ask"),
        ("làm ngược lại", {}, "ask"),
        ("làm ngược lại", FROM_TABLE, "ask"),  # the station robot cannot put things back on the table
        ("chuyển sim này vào khay đỏ", POINTED, "ask"),  # says SIM, points at the adapter
        ("để modem ở khay đỏ", {}, "blocked"),  # already there
        ("đừng chuyển modem sang khay xanh", {}, "no"),
        ("không phải", {}, "no"),
        ("đúng rồi", {}, "yes"),
        ("từ nay luôn đặt modem vào khay xanh", {}, "rule"),
        ("hôm nay trời đẹp", {}, "not_understood"),
        ("", {}, "not_understood"),
    ],
)
def test_anything_else_is_not_a_command(text: str, known: dict, status: str) -> None:
    assert understand(text, _scene(**known)).status == status


@pytest.mark.parametrize("text", ["dừng", "Dừng lại!", "robot ơi dừng lại đi", "chuyển modem sang khay xanh dừng", "stop"])
def test_stop_wins_over_everything(text: str) -> None:
    assert says_stop(text) and understand(text, _scene()).status == "stop"


def test_untaught_item_is_refused() -> None:
    scene = _scene()
    scene.taught = frozenset({"vnpt_modem"})
    assert understand("chuyển sim vào khay đỏ", scene).status == "blocked"


def test_each_word_is_paired_with_what_the_finger_was_on_then() -> None:
    holds = [Hold(96.0, 96.8, (0.099, -0.011)), Hold(97.2, 98.0, ON_BLUE), Hold(98.6, 99.9, ON_ADAPTER)]
    # The finger wandered on to the adapter after the sentence; "cái này" was said over the SIM box.
    ages = [3.3, 3.2, 3.0, 2.2, 2.0]
    r = understand("bỏ cái này vào đây", _scene(holds=holds), ages)
    assert (r.obj_id, r.tray_id) == ("sim_kit", "tray_blue")


# --- pointing ---------------------------------------------------------------------------------------------
def _tip(x: float, y: float) -> tuple[float, float]:
    """Webcam picture place (webcam facing the user) of a place on the robot's table."""
    a, b = table_to_mat(x, y)
    (x0, y0), (x1, _), (_, y1), _ = FRONT_CORNERS
    return x0 + a * (x1 - x0), y0 + b * (y1 - y0)


def test_a_place_counts_only_after_the_finger_stays_there() -> None:
    tr = PointingTracker()
    for i in range(10):  # sweeping across the table
        tr.update(0.1 * i, _tip(0.0, -0.25 + 0.05 * i))
    assert tr.xy is not None and not tr.holds
    for i in range(6):
        tr.update(1.0 + 0.1 * i, _tip(*ON_ADAPTER))
    assert len(tr.holds) == 1 and np.allclose(tr.holds[0].xy, ON_ADAPTER, atol=1e-3)

    tr.update(1.6, None)  # one missed picture does not break the hold
    tr.update(1.7, _tip(*ON_ADAPTER))
    assert len(tr.holds) == 1 and tr.holds[0].end == 1.7
    tr.update(1.8, (0.02, 0.95))  # finger far outside the mat
    assert tr.xy is None


def test_close_call_returns_both_items() -> None:
    assert items_at(ON_ADAPTER, OBJECTS) == ["power_adapter"]
    assert items_at((0.4, 0.4), OBJECTS) == []
    between = {"a": {"pos_xyz": [0, 0, 0], "dims_xyz": [0.05, 0.05, 0.03]}, "b": {"pos_xyz": [0, 0.07, 0], "dims_xyz": [0.05, 0.05, 0.03]}}
    assert sorted(items_at((0.0, 0.034), between)) == ["a", "b"]
    assert tray_at(ON_BLUE, TRAYS) == "tray_blue" and tray_at((0.0, 0.0), TRAYS) is None


def test_bad_corners_are_refused() -> None:
    crossed = [(0.1, 0.1), (0.9, 0.9), (0.9, 0.1), (0.1, 0.9)]
    tiny = [(0.1, 0.1), (0.15, 0.1), (0.15, 0.15), (0.1, 0.15)]
    for corners in (crossed, tiny):
        with pytest.raises(ValueError):
            PointingTracker(corners)


def test_cursor_lands_on_the_right_spot_of_the_overhead_picture() -> None:
    from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv

    env = VNPTStationEnv(SceneConfig(seed=3001, randomize=False, headless=True))
    try:
        cam = mujoco.mj_name2id(env.model, mujoco.mjtObj.mjOBJ_CAMERA, "overhead_cam")
        f = 0.5 / np.tan(np.radians(env.model.cam_fovy[cam]) / 2)
        for x, y in ((0.0, 0.0), (0.21, -0.16), (-0.1, 0.3)):
            p = env.data.cam_xmat[cam].reshape(3, 3).T @ (np.array([x, y, 0.0]) - env.data.cam_xpos[cam])
            expected = (0.5 - f * p[0] / p[2] * 3 / 4, 0.5 + f * p[1] / p[2])
            assert np.allclose(table_to_overhead(x, y), expected, atol=0.01)
    finally:
        env.close()


def test_fingertip_is_found_on_a_rendered_hand() -> None:
    from src.vmimic_v10.benchmark_talk_point import PointingHandScene, sheet_corners, to_sheet

    hand, finder = PointingHandScene(), FingertipFinder()
    hand.set_webcam(np.array([0.0, 0.0, 0.62]), 0.0, 0.0)
    x, y = 0.05, 0.05  # robot's table
    rgb = hand.picture(to_sheet(x, y), yaw=0.3, pitch=0.6, roll=0.0)
    jpeg = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))[1].tobytes()
    tracker = PointingTracker(sheet_corners(hand))
    tracker.update(0.0, finder.find(jpeg))
    assert tracker.xy is not None and np.linalg.norm(np.subtract(tracker.xy, (x, y))) < ITEM_REACH_M
    blank = cv2.imencode(".jpg", np.full((480, 640, 3), 200, np.uint8))[1].tobytes()
    assert FingertipFinder().find(blank) is None
    with pytest.raises(ValueError):
        finder.find(b"not a picture")


# --- through the station's routes ---------------------------------------------------------------------------
@pytest.fixture
def station(monkeypatch: pytest.MonkeyPatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.vmimic_v10.studio_v10_router import STATE_V10, create_v10_router

    monkeypatch.setattr(STATE_V10, "library", {})
    # The finger's place arrives as text, so these tests do not depend on MediaPipe.
    monkeypatch.setattr(FingertipFinder, "find", lambda self, body: tuple(map(float, body.split(b","))) if body else None)
    app = FastAPI()
    app.include_router(create_v10_router())
    client = TestClient(app)
    client.post("/api/v10/disturb", json={"kind": "clear_estop"})
    client.post("/api/v10/reset", json={"seed": 3001})
    yield client, STATE_V10
    client.post("/api/v10/disturb", json={"kind": "clear_estop"})
    client.post("/api/v10/reset", json={"seed": 3001})


def _teach(client, obj_id: str, tray_id: str = "tray_red") -> None:
    r = client.post("/api/v10/manual_config", json={"obj_id": obj_id, "tray_id": tray_id})
    assert r.status_code == 200 and r.json()["vault_state"] == "VERIFIED", r.text


def _say(client, text: str, **more) -> dict:
    return client.post("/api/v10/command", json={"text_vi": text, **more}).json()


def _hold(client, xy: tuple[float, float]) -> dict:
    t_end = time.monotonic() + 0.6
    while time.monotonic() < t_end:
        seen = client.post("/api/v10/point/frame", content=b"%f,%f" % _tip(*xy)).json()
        time.sleep(0.05)
    return seen


def _item_xy(state, obj_id: str) -> tuple[float, float]:
    return tuple(state.last_scene["objects"][obj_id]["pos_xyz"][:2])


def _tray_xy(state, tray_id: str) -> tuple[float, float]:
    return tuple(state.last_scene["trays"][tray_id]["pos"][:2])


def test_point_and_speak_then_do_the_reverse(station) -> None:
    """The requested use: teach items once, then "this, over there" and "the other way round" need no code."""
    client, state = station
    _teach(client, "vnpt_modem")
    _teach(client, "power_adapter")  # teaching a second item must not take away the first
    client.post("/api/v10/reset", json={"seed": 3001})

    assert _hold(client, _item_xy(state, "vnpt_modem"))["on"][0]["kind"] == "item"
    seen = _hold(client, _tray_xy(state, "tray_blue"))
    assert seen["held"] and [s["kind"] for s in seen["on"]] == ["tray"]

    before = _item_xy(state, "vnpt_modem")
    plan = _say(client, "bỏ cái này vào đây")
    assert (plan["status"], plan["obj_id"], plan["tray_id"]) == ("proposed", "vnpt_modem", "tray_blue"), plan
    pos_now = state.env.get_object_pose("vnpt_modem")[0][:2]
    assert np.allclose(pos_now, before, atol=0.02), "the robot moved before staff agreed"

    ok = _say(client, "đúng rồi")
    assert ok["status"] == "approved" and ok["proposal_id"] == plan["proposal_id"]
    run = client.post("/api/v10/command/run", json={"proposal_id": ok["proposal_id"]}).json()
    assert run["passed"] and run["target_tray_used"] == "tray_blue"

    assert _say(client, "làm ngược lại")["status"] == "ask"  # it came from the table
    for text, tray in (("chuyển nó sang khay đỏ", "tray_red"), ("làm ngược lại", "tray_blue")):
        plan = _say(client, text)
        assert (plan["status"], plan["obj_id"], plan["tray_id"]) == ("proposed", "vnpt_modem", tray), plan
        run = client.post("/api/v10/command/run", json={"proposal_id": plan["proposal_id"]}).json()
        assert run["passed"] and run["target_tray_used"] == tray


def test_robot_only_runs_the_command_that_was_approved(station) -> None:
    client, state = station
    assert _say(client, "chuyển modem sang khay xanh")["status"] == "blocked"  # not taught yet
    _teach(client, "vnpt_modem")
    client.post("/api/v10/reset", json={"seed": 3001})
    run = lambda pid: client.post("/api/v10/command/run", json={"proposal_id": pid}).status_code  # noqa: E731

    assert _say(client, "đúng rồi")["status"] == "ask"  # nothing is waiting
    assert run("made-up") == 409
    old = _say(client, "chuyển modem sang khay xanh")["proposal_id"]
    new = _say(client, "chuyển modem sang khay đỏ")["proposal_id"]
    assert run(old) == 409 and run(new) == 409  # a wrong id also withdraws what was waiting

    refused = _say(client, "chuyển modem sang khay xanh")["proposal_id"]
    assert _say(client, "không phải")["status"] == "no" and run(refused) == 409

    moved = _say(client, "chuyển modem sang khay xanh")["proposal_id"]
    client.post("/api/v10/reset", json={"seed": 3002})
    assert run(moved) == 409  # that proposal was about another scene
    assert state.commands.last_move is None


def test_spoken_stop_works_while_the_robot_is_busy(station) -> None:
    client, state = station
    _teach(client, "vnpt_modem")
    client.post("/api/v10/reset", json={"seed": 3001})
    pid = _say(client, "chuyển modem sang khay xanh")["proposal_id"]
    with state.lock:  # what a running job holds
        assert _say(client, "chuyển modem sang khay đỏ")["status"] == "busy"
        assert _say(client, "dừng lại")["status"] == "stop"
    assert state.safety.is_stopped_or_cancelled()
    assert client.post("/api/v10/command/run", json={"proposal_id": pid}).status_code == 409
    again = _say(client, "chuyển modem sang khay xanh")
    r = client.post("/api/v10/command/run", json={"proposal_id": again["proposal_id"]})
    assert r.status_code == 409 and "E-STOP" in r.json()["detail"]  # stays stopped until someone clears it


def test_spoken_stop_halts_a_run_under_way(station) -> None:
    import threading

    client, state = station
    _teach(client, "vnpt_modem")
    client.post("/api/v10/reset", json={"seed": 3001})
    pid = _say(client, "chuyển modem sang khay đỏ")["proposal_id"]
    out: dict = {}
    job = threading.Thread(target=lambda: out.update(client.post("/api/v10/command/run", json={"proposal_id": pid}).json()))
    job.start()
    while not state.running_job and job.is_alive():
        time.sleep(0.005)
    assert _say(client, "dừng")["status"] == "stop"
    job.join(timeout=60)
    assert out and not out["passed"] and state.commands.last_move is None


def test_webcam_input_limits(station) -> None:
    client, _ = station
    assert client.post("/api/v10/point/frame", content=b"").json() == {"hand": False, "cursor": None, "held": False, "on": []}
    assert client.post("/api/v10/point/frame", content=b"0" * 2_000_001).status_code == 413
    assert client.post("/api/v10/point/corners", json={"corners": [[0, 0], [1, 1], [1, 0], [0, 1]]}).status_code == 422
    assert client.post("/api/v10/point/corners", json={"corners": None}).json() == {"facing_user": True}
    page = client.get("/api/v10/point/mat").text
    assert page.count("<circle") == 2 + 5 and "size:A3" in page  # two trays, four items and the distractor
