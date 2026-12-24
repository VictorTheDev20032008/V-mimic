"""Unit tests for V-Mimic v10.0 VNPT Station MuJoCo Env & Overhead RGB-D Perception."""

from __future__ import annotations

import numpy as np
import pytest

from src.vmimic_v10.perception import CameraObjectDetector
from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv


def test_vnpt_station_dual_embodiments_and_ik() -> None:
    for emb in ("vnpt_arm_7dof", "compact_arm_6dof"):
        env = VNPTStationEnv(SceneConfig(seed=10, embodiment=emb, randomize=False, headless=True))
        try:
            q, err_mm = env.solve_ik(np.array([0.14, 0.08, 0.08]), target_yaw=0.25)
            assert len(q) == (7 if emb == "vnpt_arm_7dof" else 6)
            assert err_mm < 2.5, f"{emb} IK error too high: {err_mm:.2f} mm"
            st = env.get_privileged_state()
            assert st["source"] == "PRIVILEGED_SIM"
            assert "vnpt_modem" in st["objects"]
            assert "tray_red" in st["trays"] and "tray_blue" in st["trays"]
        finally:
            env.close()


def test_vnpt_station_disturbances_and_post_release_verify() -> None:
    env = VNPTStationEnv(SceneConfig(seed=22, randomize=False, headless=True))
    try:
        p0, _ = env.get_object_pose("vnpt_modem")
        env.disturb_move_object("vnpt_modem", dx=0.04, dy=-0.04, dyaw=0.3)
        p1, _ = env.get_object_pose("vnpt_modem")
        assert np.linalg.norm(p1[:2] - p0[:2]) > 0.03

        env.disturb_swap_trays()
        assert env.trays_meta["tray_red"]["pos"][1] < 0.0
        assert env.trays_meta["tray_blue"]["pos"][1] > 0.0

        obs = env.disturb_place_obstacle((0.12, 0.04, 0.055))
        assert env.get_obstacle_pose() is not None
        assert obs["obstacle_xyz"][0] == pytest.approx(0.12, abs=1e-3)
        env.disturb_clear_obstacle()
        assert env.get_obstacle_pose() is None

        env.disturb_human_intrusion(True)
        assert env.human_intruding is True
        env.disturb_human_intrusion(False)
        assert env.human_intruding is False

        v = env.verify_task_success("vnpt_modem", "tray_red", settle_steps=5)
        assert v["passed"] is False
    finally:
        env.close()


def test_overhead_rgbd_perception_accuracy_and_occlusion_confidence() -> None:
    env = VNPTStationEnv(SceneConfig(seed=42, randomize=False, headless=False, camera_width=320, camera_height=240))
    det = CameraObjectDetector()
    try:
        res = det.detect_scene(env)
        gt = env.get_privileged_state()
        assert res["source"] == "RGB_CAMERA_PERCEPTION"
        assert "vnpt_modem" in res["objects"], f"Modem not detected; got {list(res['objects'].keys())}"
        assert "tray_red" in res["trays"] and "tray_blue" in res["trays"]
        err = det.evaluate_localization_error(res, gt)
        assert err["per_object_xy_err_mm"]["vnpt_modem"] < 18.0, f"Modem loc error too high: {err}"

        # Inject heavy occlusion directly over modem bbox -> confidence drops!
        bx1, by1, bx2, by2 = res["objects"]["vnpt_modem"]["bbox_px"]
        occ_res = det.detect_scene(env, occlusion_rect=(bx1 - 4, by1 - 4, bx2 + 4, by2 + 4))
        modem_occ = occ_res["objects"].get("vnpt_modem")
        assert modem_occ is None or modem_occ["confidence"] < 0.65

        # Detect obstacle & human intrusion from camera!
        env.disturb_place_obstacle((0.12, 0.04, 0.055))
        env.disturb_human_intrusion(True)
        res_d = det.detect_scene(env)
        assert res_d["obstacle_xyz"] is not None
        assert res_d["human_hand_in_zone"] is True
    finally:
        env.close()
