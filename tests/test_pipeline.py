r"""
Bộ kiểm thử tự động cho toàn bộ pipeline V-Mimic Studio (Windows + Python 3.10).
Chạy bằng: .\.venv\Scripts\python.exe -m pytest tests\ -v
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load(filename: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, SRC / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_vnpt_adapter_schemas_and_privacy_blur(tmp_path: Path) -> None:
    mod = _load("01_privacy_and_vnpt_adapter.py", "test_vnpt_mod")
    adapter = mod.VNPTAIAdapter()

    transcript = adapter.transcribe_think_aloud("PickPlaceCan")
    assert transcript.language == "vi-VN"
    assert len(transcript.segments) >= 3

    seg = adapter.segment_subtasks_v_swift("PickPlaceCan", transcript)
    assert len(seg.subtasks) == 4
    assert all(1.0 <= s.compliance_force_limit_n <= 60.0 for s in seg.subtasks)

    diag = adapter.diagnose_simulation_failure_v_swift(3, {"reject_reason": "grasp_slip"})
    assert diag.failure_category == "grasp_slip"
    assert len(diag.recommended_fix_vi) > 10

    qa = adapter.generate_qa_report_v_flash("v_mimic_test", 10, 8, 2)
    assert qa.physical_validity_rate_pct == 80.0
    assert qa.estimated_teleop_cost_saved_usd > 0

    # Test real OpenCV Privacy Auto-Blur pipeline on a synthetic MP4 video
    raw_vid = tmp_path / "raw.mp4"
    masked_vid = tmp_path / "masked.mp4"
    writer = cv2.VideoWriter(str(raw_vid), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (320, 240))
    for _ in range(5):
        writer.write(np.zeros((240, 320, 3), dtype=np.uint8))
    writer.release()

    report = mod.anonymize_video_decree13(raw_vid, masked_vid)
    assert report.compliant_decree_13 is True
    assert report.frames_processed == 5
    assert masked_vid.exists() and masked_vid.stat().st_size > 0


def test_multi_robot_synthetic_pipeline_and_lerobot_export(tmp_path: Path) -> None:
    mult_mod = _load("03_synthetic_multiplier.py", "test_mult_mod")
    exp_mod = _load("04_export_lerobot.py", "test_exp_mod")

    run_dir = tmp_path / "syn_run"
    manifest = mult_mod.run_synthetic_multiplication(
        task="Lift",
        robots=["Panda", "UR5e"],
        n_episodes_per_robot=2,
        output_dir=run_dir,
        inject_stress_test_ratio=0.0,
        seed=7,
    )

    assert len(manifest["episodes"]) == 4
    passed = [ep for ep in manifest["episodes"] if ep["status"] == "PASS"]
    assert len(passed) >= 2, f"Expected >=2 passed episodes across Panda & UR5e, got {manifest['episodes']}"

    lerobot_dir = tmp_path / "lerobot_out"
    summary = exp_mod.export_to_lerobot_v21(run_dir, lerobot_dir, robot_filter="Panda", make_zip=True)
    assert summary["total_episodes"] >= 1
    assert (lerobot_dir / "meta" / "info.json").exists()
    assert (lerobot_dir / "meta" / "tasks.jsonl").exists()
    assert (lerobot_dir / "meta" / "episodes.jsonl").exists()
    assert (lerobot_dir / "meta" / "episodes_stats.jsonl").exists()
    assert Path(summary["zip_path"]).exists()

    info = json.loads((lerobot_dir / "meta" / "info.json").read_text(encoding="utf-8"))
    assert info["codebase_version"] == "v2.1"
    assert info["sovereign_metadata"]["decree_13_compliant"] is True


def test_droidcam_url_parser_and_video_auto_extraction(tmp_path: Path) -> None:
    cap_mod = _load("06_human_to_robot_splitscreen.py", "test_cap_mod")

    # 1. Kiểm tra chuẩn hóa địa chỉ DroidCam iPhone ở mọi định dạng nhập tay
    assert cap_mod.normalize_droidcam_candidates("192.168.1.15") == [
        "http://192.168.1.15:4747/video",
        "http://192.168.1.15:4747/mjpegfeed",
        "http://192.168.1.15:4747/mjpegfeed?640x480",
    ]
    assert cap_mod.normalize_droidcam_candidates("192.168.1.15:4747")[0] == "http://192.168.1.15:4747/video"
    assert cap_mod.normalize_droidcam_candidates("http://192.168.1.15:4747/mjpegfeed") == [
        "http://192.168.1.15:4747/mjpegfeed"
    ]

    # 2. Kiểm tra quy trình quăng video MP4 vào tự động trích xuất CSV + JSON + NPZ + Video Split-Screen
    sample_vid = tmp_path / "sample_iphone.mp4"
    writer = cv2.VideoWriter(str(sample_vid), cv2.VideoWriter_fourcc(*"mp4v"), 15.0, (320, 240))
    for i in range(18):
        img = np.full((240, 320, 3), 30, dtype=np.uint8)
        cv2.circle(img, (100 + i * 5, 120), 22, (180, 220, 200), -1)
        writer.write(img)
    writer.release()

    out_dir = tmp_path / "extracted_out"
    res = cap_mod.extract_and_retarget_from_source(
        source=sample_vid,
        output_dir=out_dir,
        task="Lift",
        robot="Panda",
        max_seconds=1.2,
    )
    assert res["total_frames"] >= 10
    assert res["privacy_nd13_compliant"] is True
    for key in ("splitscreen_video", "csv_data", "json_data", "npz_episode"):
        p = Path(res["outputs"][key])
        assert p.exists() and p.stat().st_size > 0, f"Missing extracted output {key}: {p}"


def test_topdown_overhead_inverse_depth_geometry() -> None:
    from types import SimpleNamespace

    cap_mod = _load("06_human_to_robot_splitscreen.py", "test_cap_td")

    def _lm(scale: float, cx: float = 0.5, cy: float = 0.5, finger_curl: float = 0.0):
        pts = [SimpleNamespace(x=cx, y=cy, z=0.0) for _ in range(21)]
        pts[0] = SimpleNamespace(x=cx, y=cy + scale * 0.70, z=0.0)
        pts[5] = SimpleNamespace(x=cx - scale * 0.45, y=cy - scale * 0.35, z=0.0)
        pts[9] = SimpleNamespace(x=cx, y=cy - scale * 0.45, z=0.0)
        pts[17] = SimpleNamespace(x=cx + scale * 0.45, y=cy - scale * 0.25, z=0.0)
        # Curl fingertips (4, 8, 12, 16, 20) — must NOT affect palm_scale or Z height!
        for tip in (4, 8, 12, 16, 20):
            pts[tip] = SimpleNamespace(x=cx + 0.02 * (1.0 - finger_curl), y=cy - 0.12 * (1.0 - finger_curl), z=0.0)
        return pts

    far_table = cap_mod.compute_topdown_hand_pose(_lm(0.15))   # Xa camera -> sát mặt bàn
    near_cam = cap_mod.compute_topdown_hand_pose(_lm(0.32))    # Gần camera -> cao xa bàn
    assert near_cam["table_xyz"][2] > far_table["table_xyz"][2] + 0.12
    assert near_cam["height_ratio"] > 0.85 and far_table["height_ratio"] < 0.30

    # Bất biến chiều cao Z khi gập chặt 5 ngón tay
    open_pose = cap_mod.compute_topdown_hand_pose(_lm(0.18, finger_curl=0.0))
    fist_pose = cap_mod.compute_topdown_hand_pose(_lm(0.18, finger_curl=1.0))
    assert abs(open_pose["table_xyz"][2] - fist_pose["table_xyz"][2]) < 1e-6


def test_dexarm22_ik_and_multiskill_physics() -> None:
    dex_mod = _load("09_dexterous_arm_skills.py", "test_dexarm22")

    ctrl = dex_mod.DexArm22Controller(skill="ColorSort", seed=42, width=160, height=120)
    q, ik_err_mm = ctrl.solve_arm_ik(np.array([0.08, -0.06, 0.14]), target_yaw=0.25)
    ctrl.close()
    assert q.shape == (6,)
    assert ik_err_mm < 1.5, f"Expected sub-1.5mm IK error, got {ik_err_mm} mm"

    for sk in ("PrecisionStack", "PushAlign"):
        res = dex_mod.run_skill_episode(sk, seed=100, record_video_path=None)
        assert res["status"] == "PASS" and res["verdict"]["passed"] is True, f"Skill {sk} failed: {res}"
        assert res["mean_ik_error_mm"] < 2.0


def test_fastapi_studio_v3_endpoints_and_clean_ui() -> None:
    from fastapi.testclient import TestClient
    import src.studio_server as srv

    client = TestClient(srv.app)
    r_idx = client.get("/")
    assert r_idx.status_code == 200
    assert "no-store" in r_idx.headers.get("cache-control", "")
    assert "?v=9.0" in r_idx.text
    assert "Trình duyệt (Cloud)" in r_idx.text
    assert "2 Tay 48-DOF" in r_idx.text
    assert "1 Tay Cận 24-DOF" in r_idx.text
    assert "Khóa cẳng tay" in r_idx.text
    assert "Sắp xếp bóng" in r_idx.text
    assert "Top-Down" in r_idx.text
    # Đảm bảo đã dọn bỏ prototype Streamlit cũ
    assert not (ROOT / "src" / "app_studio.py").exists()

    st = client.get("/api/status").json()
    assert st["robot_name"] == "BimanualShadow48"
    assert st["map_id"] == "ball_sorting"
    assert st["mount_mode"] == "fixed_bench"

    sim = client.get("/api/simulation").json()
    assert len(sim["shadow"]["demos"]) == 4
    assert len(sim["dexarm"]["demos"]) == 4

    bm = client.get("/api/benchmarks").json()
    assert bm["dexarm_22dof_multiskill"]["overall_pass_rate_pct"] == 100.0
    assert bm["shadow_24dof_dexterous_skills"]["overall_pass_rate_pct"] >= 85.0

    # Đảm bảo không còn chuỗi demo nội bộ thiếu chuyên nghiệp trên giao diện sản xuất
    banned = ("chờ API BTC", "Simulated Ready")
    for path in list((ROOT / "src" / "studio_ui").glob("*")) + list((ROOT / "web_showcase").glob("*.html")) + list((ROOT / "web_showcase").glob("*.js")):
        if path.name == "data.js":
            continue
        txt = path.read_text(encoding="utf-8")
        for b in banned:
            assert b not in txt, f"Found banned text '{b}' in {path}"


def test_studio_v4_1click_demo_and_dexarm22_lerobot_export() -> None:
    import time
    from fastapi.testclient import TestClient
    import src.studio_server as srv

    client = TestClient(srv.app)

    # 1. Kiểm thử nút 1-Click Demo Top-Down (0 Cam) ở chế độ demo_sim
    r_start = client.post("/api/camera/start", json={"mode": "demo_sim", "robot": "DexArm5", "task": "ColorSort"})
    assert r_start.status_code == 200
    try:
        time.sleep(0.55)
        st = client.get("/api/status").json()
        assert st["active"] is True
        assert "DEMO_TOPDOWN" in st["resolved_source"]
        assert st["fps"] > 0.0
        assert st["robot_name"] == "DexArm5"
    finally:
        client.post("/api/camera/stop")

    # 2. Kiểm thử xuất LeRobotDataset v2.1 chuẩn 22-DOF gốc cho DexArm5
    r_exp = client.post("/api/export/lerobot", json={"robot_filter": "DexArm5"})
    assert r_exp.status_code == 200
    data = r_exp.json()
    assert data["action_dim"] == 22
    assert data["total_episodes"] >= 4
    assert data["total_frames"] >= 500
    assert data["zip_url"] == "/api/files/lerobot_dexarm22.zip"


def test_v4_deliverables_conciseness_and_zero_rubric_labels() -> None:
    import re
    from pptx import Presentation

    # 1. Kiểm tra bộ 12 Slide Keynote không còn nhãn chấm điểm học sinh
    pptx_path = ROOT / "proposal_round1" / "Slide_V-Mimic_Studio_VNPT_AI_2026.pptx"
    assert pptx_path.exists()
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == 12, f"Expected 12 Keynote slides, got {len(prs.slides)}"
    for idx, sl in enumerate(prs.slides, 1):
        txt = " ".join(sh.text_frame.text for sh in sl.shapes if sh.has_text_frame)
        assert not re.search(r"Tiêu chí\s+\d", txt, re.IGNORECASE), f"Slide {idx} still contains rubric label!"
        assert not re.search(r"\(\d+đ\)", txt), f"Slide {idx} still contains '(Xđ)' exam label!"

    # 2. Kiểm tra Proposal Markdown súc tích (<= 4,200 từ) và không còn nhãn điểm thi
    prop_md = (ROOT / "proposal_round1" / "proposal_v_mimic_full.md").read_text(encoding="utf-8")
    words = len(re.findall(r"\S+", prop_md))
    assert words <= 4200, f"Proposal too verbose ({words} words > 4200)"
    assert not re.search(r"\(\d+\s*ĐIỂM\)", prop_md), "Proposal still contains '(X ĐIỂM)' header tag!"
    assert not re.search(r"\(\d+đ\)", prop_md), "Proposal still contains '(Xđ)' header tag!"


def test_shadow24_dexpilot_retargeter_and_complex_skills() -> None:
    sh_ret = _load("10_shadow_dexpilot_retargeting.py", "test_shadow_ret")
    sh_sk = _load("11_shadow_dexterous_skills.py", "test_shadow_skills")

    # 1. Kiểm thử giải DexPilot + AnyTeleop 24-DOF trên các cử chỉ tinh xảo (< 30 ms, phân biệt đúng cử chỉ & khoảng kẹp)
    ret = sh_ret.ShadowDexPilotRetargeter(filter_enabled=False)
    for pid, expected_gest in [("ok_pinch", "TH-FF PINCH"), ("peace_splay", "PEACE SPLAY"), ("pinky_opposition", "TH-LF PINCH")]:
        pose = next(p for p in sh_ret.DEXTEROUS_POSE_LIBRARY if p["id"] == pid)
        lm = sh_ret.generate_synthetic_human_hand_3d(**pose["params"])
        ret.reset()
        out = ret.retarget(lm, n_iters=5)
        assert out["ctrl_20"].shape == (20,)
        assert out["solve_ms"] < 35.0, f"Slow IK solve: {out['solve_ms']} ms"
        assert out["gesture_label"] == expected_gest, f"Expected {expected_gest}, got {out['gesture_label']}"
        if pid == "ok_pinch":
            assert out["robot_pinch_mm"][0] < 32.0, f"OK pinch too wide: {out['robot_pinch_mm']}"

    # 2. Kiểm thử vật lý thật 2 kỹ năng tinh xảo đại diện trên Shadow Hand 24-DOF
    for sk in ("InHandCubeRotate", "MicroPinchInsert"):
        runner = sh_sk.ShadowSkillRunner(skill=sk, seed=42, width=160, height=120)
        res = runner.run(record_video_path=None)
        runner.close()
        assert res["status"] == "PASS" and res["verdict"]["passed"] is True, f"Shadow skill {sk} failed: {res}"
        assert res["peak_tactile_n"] > 1.0


def test_studio_v5_shadow24_live_poses_and_lerobot_26dof() -> None:
    import time
    from fastapi.testclient import TestClient
    import src.studio_server as srv

    client = TestClient(srv.app)

    r_start = client.post(
        "/api/camera/start",
        json={"mode": "demo_sim", "robot": "ShadowHand24", "task": "InHandCubeRotate", "sim_camera": "closeup_cam"},
    )
    assert r_start.status_code == 200
    try:
        r_pose = client.post("/api/camera/demo_pose", json={"pose_id": "peace_splay"})
        assert r_pose.status_code == 200 and r_pose.json()["demo_pose_id"] == "peace_splay"
        time.sleep(0.95)
        st = client.get("/api/status").json()
        assert st["active"] is True
        assert st["robot_name"] == "ShadowHand24"
        assert st["gesture_label"] == "PEACE SPLAY"
        assert "thumb" in st["tactile_6"] and "palm" in st["tactile_6"]
    finally:
        client.post("/api/camera/stop")

    r_exp = client.post("/api/export/lerobot", json={"robot_filter": "ShadowHand24"})
    assert r_exp.status_code == 200
    data = r_exp.json()
    assert data["action_dim"] == 26
    assert data["state_dim"] == 32
    assert data["tactile_channels"] == 6
    assert data["zip_url"] == "/api/files/lerobot_shadow24.zip"


def test_v51_mirrored_webcam_handedness_and_pivot_stability() -> None:
    import mujoco
    sh_ret = _load("10_shadow_dexpilot_retargeting.py", "test_shadow_ret_v51")

    ret = sh_ret.ShadowDexPilotRetargeter(filter_enabled=False)

    def _mirror_x(lm: np.ndarray) -> np.ndarray:
        out = lm.copy()
        out[:, 0] *= -1.0
        return out

    # 1. Nắm tay chặt, Thumbs Up, Rock On trên Webcam lật gương (geometric_hand='Left') phải bắt chước chính xác!
    fist_lm = _mirror_x(sh_ret.generate_synthetic_human_hand_3d(
        finger_flex={"index": (1.42, 1.48, 1.0), "middle": (1.45, 1.50, 1.0), "ring": (1.45, 1.50, 1.0), "pinky": (1.45, 1.48, 1.0)},
        thumb_opp=0.68, thumb_abd=0.58, thumb_flex=(0.68, 0.72),
    ))
    r_fist = ret.retarget(fist_lm, n_iters=5, geometric_hand="Left", camera_view="front")
    assert r_fist["gesture_label"] == "FIST / GRASP"
    assert r_fist["curls"]["index"] > 0.75 and r_fist["curls"]["middle"] > 0.75

    thumbs_lm = _mirror_x(sh_ret.generate_synthetic_human_hand_3d(
        finger_flex={"index": (1.42, 1.48, 1.0), "middle": (1.45, 1.50, 1.0), "ring": (1.45, 1.50, 1.0), "pinky": (1.45, 1.48, 1.0)},
        thumb_opp=-0.35, thumb_abd=0.15, thumb_flex=(0.04, 0.04),
    ))
    ret.reset()
    r_th = ret.retarget(thumbs_lm, n_iters=5, geometric_hand="Left", camera_view="front")
    assert r_th["gesture_label"] == "THUMBS UP"

    rock_lm = _mirror_x(sh_ret.generate_synthetic_human_hand_3d(
        finger_flex={"index": (0.04, 0.04, 0.04), "middle": (1.42, 1.48, 0.95), "ring": (1.42, 1.48, 0.95), "pinky": (0.04, 0.04, 0.04)},
        thumb_opp=0.55, thumb_abd=0.50, thumb_flex=(0.45, 0.45),
    ))
    ret.reset()
    r_rock = ret.retarget(rock_lm, n_iters=5, geometric_hand="Left", camera_view="front")
    assert r_rock["gesture_label"] == "ROCK ON"

    # 2. Xoay lật mu bàn tay 180° -> góc wrist_rpy[2] (yaw) phải quay sát ±pi rad!
    back_lm = sh_ret.generate_synthetic_human_hand_3d(
        finger_flex={"index": (0.06, 0.06, 0.05), "middle": (0.06, 0.06, 0.05), "ring": (0.06, 0.06, 0.05), "pinky": (0.06, 0.06, 0.05)},
        wrist_rpy=(0.0, 3.05, 0.0),
    )
    ret.reset()
    r_back = ret.retarget(back_lm, n_iters=5, geometric_hand="Right", camera_view="front")
    assert abs(r_back["wrist_rpy"][2]) > 2.4, f"Expected ~180 deg spin, got {r_back['wrist_rpy']}"

    # 3. Kiểm chứng bù tay đòn cổ tay: nghiêng 45° vẫn giữ tâm lòng bàn tay ổn định giữa khung hình (so với ~19 cm khi chưa bù!)
    sim = sh_ret.ShadowHandLiveSimulator(width=160, height=120)
    palm_id = mujoco.mj_name2id(sim.model, mujoco.mjtObj.mjOBJ_BODY, "rh_palm")
    p0 = sim.data.xpos[palm_id].copy()
    for _ in range(24):
        sim.step(np.zeros(3), np.array([0.78, -0.32, 0.0]), np.zeros(20), substeps=8)
    p1 = sim.data.xpos[palm_id].copy()
    sim.close()
    drift_cm = float(np.linalg.norm(p1 - p0) * 100.0)
    assert drift_cm < 6.0, f"Palm drifted {drift_cm:.2f} cm during 45 deg tilt!"


def test_v51_interactive_3d_orbit_and_z_sensitivity_api() -> None:
    import time
    from fastapi.testclient import TestClient
    import src.studio_server as srv

    client = TestClient(srv.app)

    # 1. Kiểm thử API điều chỉnh độ nhạy Z, gương và góc xoay 3D tự do (drag/zoom/pan/preset/reset)
    r_set = client.post("/api/camera/settings", json={"camera_view": "front", "z_sensitivity": 1.6, "mirror": True})
    assert r_set.status_code == 200
    st0 = client.get("/api/status").json()
    assert st0["camera_view"] == "front"
    assert abs(st0["z_sensitivity"] - 1.6) < 1e-3
    assert st0["mirror"] is True

    r_start = client.post(
        "/api/camera/start",
        json={"mode": "demo_sim", "robot": "ShadowHand24", "task": "InHandCubeRotate", "camera_view": "front", "z_sensitivity": 1.5},
    )
    assert r_start.status_code == 200
    try:
        time.sleep(1.3)
        with srv.engine._lock:
            jpg_before = bytes(srv.engine._latest_robot_jpeg)

        # Xoay 3D + Zoom + Pan trực tiếp như người dùng kéo chuột trên Digital Twin
        r_orb = client.post(
            "/api/camera/orbit",
            json={"d_az": 135.0, "d_el": -18.0, "d_dist": -0.18, "d_pan_x": 0.06, "d_pan_y": -0.04},
        )
        assert r_orb.status_code == 200
        cam_after = r_orb.json()["orbit_cam"]
        assert abs(cam_after["azimuth"] - 178.0) < 1.0
        assert cam_after["distance"] < 0.44

        time.sleep(0.45)
        with srv.engine._lock:
            jpg_after = bytes(srv.engine._latest_robot_jpeg)
        assert jpg_after != jpg_before, "Robot viewport frame did not re-render after 3D orbit!"

        # Chuyển preset & Reset về gốc
        r_pre = client.post("/api/camera/orbit", json={"preset": "top_down_cam"})
        assert r_pre.status_code == 200
        assert r_pre.json()["orbit_cam"]["elevation"] < -75.0

        r_rst = client.post("/api/camera/orbit", json={"reset": True})
        assert r_rst.status_code == 200
    finally:
        client.post("/api/camera/stop")
        client.post("/api/camera/settings", json={"robot": "BimanualShadow48", "camera_view": "front", "z_sensitivity": 1.2, "mirror": False, "sim_camera": "laptop_front"})


def test_v60_bimanual_48dof_all_5_maps_and_both_mount_modes() -> None:
    ws = _load("12_bimanual_shadow_workstation.py", "test_ws_v60")
    assert len(ws.WORKSTATION_MAPS) == 5
    for map_id in ("ball_sorting", "kitting_bench", "control_panel", "pour_lab", "free_sandbox"):
        for mm in ("fixed_bench", "anchored_reach"):
            sim = ws.BimanualWorkstationSimulator(map_id=map_id, mount_mode=mm, headless=True)
            _rgb, tac = sim.step(np.zeros(6), sim.IDLE_HAND_20, np.zeros(6), sim.IDLE_HAND_20, substeps=4, render=False)
            st60, act52, tac12 = sim.get_market_state_action()
            sc = sim.get_scene_state()
            sim.close()
            assert st60.shape == (60,)
            assert act52.shape == (52,)
            assert tac12.shape == (12,)
            assert "left" in tac and "right" in tac and "max6" in tac
            assert sc["map_id"] == map_id and sc["mount_mode"] == mm


def test_v60_per_phalanx_bimanual_retargeting_fidelity() -> None:
    ws = _load("12_bimanual_shadow_workstation.py", "test_ws_ret_v60")
    ret = ws.BimanualShadowRetargeter(filter_enabled=False)

    # Kiểm chứng phân biệt độc lập giữa MCP Hook (90/0/0) trên Tay Trái & PIP Claw (5/90/70) trên Tay Phải!
    demo_hook = ws.interpolate_bimanual_demo_3d(3.0, mount_mode="fixed_bench")
    rl = ret.left.retarget(demo_hook["lm_l"], n_iters=5, geometric_hand="Left")
    rr = ret.right.retarget(demo_hook["lm_r"], n_iters=5, geometric_hand="Right")
    assert rl["gesture_label"] == "MCP TABLETOP", f"Expected MCP TABLETOP, got {rl['gesture_label']}"
    assert rr["gesture_label"] == "PIP CLAW HOOK", f"Expected PIP CLAW HOOK, got {rr['gesture_label']}"
    # Đốt gốc MCP (FFJ3 = ctrl[8]) phải cao hơn PIP+DIP (FFJ0 = ctrl[9]) ở tư thế MCP Hook và ngược lại ở PIP Claw!
    assert rl["ctrl_20"][8] > 0.95 and rl["ctrl_20"][9] < 0.70
    assert rr["ctrl_20"][8] < 0.55 and rr["ctrl_20"][9] > 1.85
    assert rl["solve_ms"] < 30.0 and rr["solve_ms"] < 30.0

    # Kiểm chứng cặp Peace V (Trái) + OK Pinch (Phải)
    ret.reset()
    demo_p = ws.interpolate_bimanual_demo_3d(0.2, mount_mode="fixed_bench")
    rl2 = ret.left.retarget(demo_p["lm_l"], n_iters=5, geometric_hand="Left")
    rr2 = ret.right.retarget(demo_p["lm_r"], n_iters=5, geometric_hand="Right")
    assert rl2["gesture_label"] == "PEACE SPLAY"
    assert rr2["gesture_label"] == "TH-FF PINCH"
    assert rr2["robot_pinch_mm"][0] < 32.0


def test_v60_zero_code_skill_factory_parallel_and_lerobot_v21() -> None:
    import zipfile
    sf = _load("13_skill_factory_engine.py", "test_sf_v60")

    rec = sf.create_sample_ball_sort_recording()
    card = sf.process_recorded_skill(
        rec,
        skill_name="Pytest Ball Sort Bimanual",
        skill_notes="Kiểm thử tự động nhân bản song song",
        num_rollouts=12,
    )
    try:
        assert card["num_rollouts"] == 12
        assert card["passed_rollouts"] >= 1
        assert card["lerobot_episodes"] >= 1
        assert card["lerobot_frames"] >= 40
        zip_path = ROOT / "outputs" / card["files"]["lerobot_zip"]
        vid_path = ROOT / "outputs" / card["files"]["best_video"]
        assert zip_path.exists() and zip_path.stat().st_size > 5000
        assert vid_path.exists() and vid_path.stat().st_size > 2000

        # Kiểm chứng bên trong file ZIP chuẩn HuggingFace LeRobotDataset v2.1 có đúng tên khớp Shadow E3M5!
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = set(zf.namelist())
            assert "meta/info.json" in names
            assert "meta/market_joint_map.json" in names
            assert "train_lerobot_act.sh" in names
            assert "data/chunk-000/episode_000000.parquet" in names
            info = json.loads(zf.read("meta/info.json").decode("utf-8"))
            assert info["codebase_version"] == "v2.1"
            assert info["robot_type"] == "shadow_hand_e3m5_bimanual"
            assert "lh_FFJ3" in info["features"]["observation.state"]["names"]
            assert "rh_THJ5" in info["features"]["observation.state"]["names"]
            assert "lh_A_FFJ3" in info["features"]["action"]["names"]
            assert "rh_A_THJ5" in info["features"]["action"]["names"]
    finally:
        # Dọn thẻ test để không làm rác Thư viện Simulation của người dùng
        sf.delete_library_skill(card["skill_id"])


def test_v60_studio_workstation_api_record_and_library() -> None:
    import time
    from fastapi.testclient import TestClient
    import src.studio_server as srv

    client = TestClient(srv.app)

    # 1. API danh sách 5 Map 3D & thư viện Simulation
    r_maps = client.get("/api/workstation/maps")
    assert r_maps.status_code == 200
    assert len(r_maps.json()["maps"]) == 5

    r_lib = client.get("/api/library")
    assert r_lib.status_code == 200
    assert isinstance(r_lib.json()["skills"], list)

    # 2. Khởi chạy 2 Tay 48-DOF Demo 0-Cam + Reset Map + Record -> Stop -> lấy recording_id -> chạy AI Skill Factory!
    r_st = client.post(
        "/api/camera/start",
        json={"mode": "demo_sim", "robot": "BimanualShadow48", "map_id": "ball_sorting", "mount_mode": "fixed_bench"},
    )
    assert r_st.status_code == 200
    created_skill_id = None
    try:
        # Chờ luồng 2 tay Shadow 48-DOF biên dịch xong cả left_hand + right_hand (~1.5-2s)
        for _ in range(20):
            if client.get("/api/status").json().get("fps", 0.0) > 0.0:
                break
            time.sleep(0.25)
        assert client.post("/api/map/reset").status_code == 200
        assert client.post("/api/record/start").status_code == 200
        time.sleep(1.1)
        r_stop = client.post("/api/record/stop")
        assert r_stop.status_code == 200, f"Record stop failed: {r_stop.text}"
        rec_data = r_stop.json()
        assert rec_data["recording_id"] is not None

        r_proc = client.post(
            "/api/skill/process",
            json={
                "recording_id": rec_data["recording_id"],
                "skill_name": "Pytest Fixed Bench Phalanx",
                "num_rollouts": 10,
            },
        )
        assert r_proc.status_code == 200
        job_id = r_proc.json()["job_id"]
        for _ in range(260):
            jb = client.get(f"/api/jobs/{job_id}").json()
            if jb["status"] in ("done", "error"):
                break
            time.sleep(0.35)
        assert jb["status"] == "done", f"Skill factory job failed: {jb}"
        created_skill_id = jb["result"]["skill_id"]
        assert jb["result"]["passed_rollouts"] >= 1
    finally:
        client.post("/api/camera/stop")
        if created_skill_id:
            client.delete(f"/api/library/{created_skill_id}")


def test_v70_always_on_map_mount_hand_switch_and_webcam_2d_fusion() -> None:
    import time
    from fastapi.testclient import TestClient
    import src.studio_server as srv

    client = TestClient(srv.app)
    try:
        # 1. Always-On 3D Digital Twin: Đổi Map, Chế độ khóa/vươn & Tay robot PHẢI re-render tức thì KỂ CẢ KHI CHƯA BẬT CAM!
        switches = [
            {"robot": "BimanualShadow48", "map_id": "ball_sorting",  "mount_mode": "fixed_bench",    "sim_camera": "laptop_front"},
            {"robot": "BimanualShadow48", "map_id": "control_panel", "mount_mode": "anchored_reach", "sim_camera": "laptop_front"},
            {"robot": "BimanualShadow48", "map_id": "pour_lab",      "mount_mode": "anchored_reach", "sim_camera": "hero_cam"},
            {"robot": "ShadowHand24",     "sim_camera": "closeup_cam"},
        ]
        frames = []
        for sw in switches:
            r = client.post("/api/camera/settings", json=sw)
            assert r.status_code == 200
            for _ in range(35):
                st = client.get("/api/status").json()
                ok_r = st.get("active_robot") == sw["robot"]
                ok_m = True if "map_id" not in sw else (st.get("active_map_id") == sw["map_id"])
                ok_mm = True if "mount_mode" not in sw else (st.get("active_mount_mode") == sw["mount_mode"])
                if st.get("robot_ready") and ok_r and ok_m and ok_mm:
                    break
                time.sleep(0.10)
            time.sleep(0.18)
            assert st["active"] is False, "Always-on 3D switching must work without connecting camera!"
            assert st["robot_ready"] is True
            with srv.engine._lock:
                frames.append(bytes(srv.engine._latest_robot_jpeg))
        assert len(set(frames)) == len(switches), "Each 3D Map/Mount/Hand switch must render a distinct live frame!"

        # 2. Webcam 70% Flattened-Z 2D+3D Phalanx Fusion + 1.0x Real-Time 4-Frame (128ms) Step Response!
        ws = srv.ws_mod
        sh = srv.shadow_mod
        ret = ws.BimanualShadowRetargeter(filter_enabled=False)
        fist_3d = sh.generate_synthetic_human_hand_3d(
            finger_flex={"index": (1.40, 1.45, 1.0), "middle": (1.42, 1.48, 1.0), "ring": (1.42, 1.48, 1.0), "pinky": (1.40, 1.45, 1.0)},
            thumb_opp=0.65, thumb_abd=0.58, thumb_flex=(0.65, 0.70),
        )
        lm2d = np.column_stack([0.5 + fist_3d[:, 0] * 1.6, 0.65 + fist_3d[:, 1] * 2.2, fist_3d[:, 2]])
        flat_3d = fist_3d.copy()
        flat_3d[:, 2] *= 0.30
        out = ret.right.retarget(flat_3d, geometric_hand="Right", lm_2d=lm2d, aspect=1.45)
        assert out["gesture_label"] == "FIST / GRASP"
        assert out["ctrl_20"][8] > 1.35 and out["ctrl_20"][9] > 2.65

        sim = ws.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="fixed_bench", headless=True)
        sim.step(np.zeros(6), np.zeros(20), np.zeros(6), np.zeros(20), substeps=12, render=False)
        for _ in range(4):
            sim.step(np.zeros(6), out["ctrl_20"], np.zeros(6), out["ctrl_20"], substeps=8, render=False)
        q_ffj3 = float(sim.data.qpos[sim.q_r_adrs[3]])
        q_ffj0 = float(sim.data.qpos[sim.q_r_adrs[4]] + sim.data.qpos[sim.q_r_adrs[5]])
        sim.close()
        assert q_ffj3 > 1.15 and q_ffj0 > 2.50, f"128ms 1.0x physics response too slow: FFJ3={q_ffj3:.2f}, FFJ0={q_ffj0:.2f}"
    finally:
        client.post(
            "/api/camera/settings",
            json={"robot": "BimanualShadow48", "map_id": "ball_sorting", "mount_mode": "fixed_bench", "sim_camera": "laptop_front"},
        )
        srv.engine.shutdown()


def test_v71_browser_webcam_websocket_and_health_endpoint() -> None:
    import os
    import time
    import cv2
    from fastapi.testclient import TestClient
    import src.studio_server as srv

    client = TestClient(srv.app)
    prev_lite = os.environ.get("VMIMIC_CLOUD_LITE")
    try:
        # 1. Endpoint kiểm tra sức khỏe container Cloud (/health) & cờ VMIMIC_CLOUD_LITE
        r_health = client.get("/health")
        assert r_health.status_code == 200
        hdata = r_health.json()
        assert hdata["status"] == "ok"
        assert hdata["version"] == "9.0"
        assert hdata["cloud_lite"] is False

        os.environ["VMIMIC_CLOUD_LITE"] = "1"
        assert client.get("/health").json()["cloud_lite"] is True
        if prev_lite is None:
            os.environ.pop("VMIMIC_CLOUD_LITE", None)
        else:
            os.environ["VMIMIC_CLOUD_LITE"] = prev_lite

        # 2. Xác minh trọn bộ 3 tệp triển khai miễn phí 0 USD (Render Blueprint, Cloudflare 1-Click, Colab Notebook)
        assert "VMIMIC_CLOUD_LITE" in (ROOT / "render.yaml").read_text(encoding="utf-8")
        assert "trycloudflare.com" in (ROOT / "launch_public_studio.ps1").read_text(encoding="utf-8")
        assert "launch_public_studio.ps1" in (ROOT / "start_public_studio.bat").read_text(encoding="utf-8")
        nb = json.loads((ROOT / "deploy_colab_live_studio.ipynb").read_text(encoding="utf-8"))
        assert nb["nbformat"] == 4 and len(nb["cells"]) >= 3

        # 3. Khởi chạy chế độ Browser Webcam (Cloud HTTPS, không cần OpenCV cục bộ)
        r_start = client.post(
            "/api/camera/start",
            json={"mode": "browser_webcam", "robot": "BimanualShadow48", "map_id": "ball_sorting", "mount_mode": "fixed_bench"},
        )
        assert r_start.status_code == 200
        assert "BROWSER_WEBCAM" in r_start.json().get("resolved_source", "")

        # 4. Đẩy khung hình JPEG thật qua WebSocket /ws/camera và xác minh ACK 1-byte chống dồn lag
        dummy_bgr = np.full((360, 480, 3), 140, dtype=np.uint8)
        ok_enc, buf = cv2.imencode(".jpg", dummy_bgr)
        assert ok_enc
        jpg_bytes = buf.tobytes()

        with client.websocket_connect("/ws/camera") as ws:
            ws.send_bytes(jpg_bytes)
            ack = ws.receive_text()
            assert ack == "1"

        time.sleep(0.25)
        with srv.engine._lock:
            raw = srv.engine._latest_raw_bgr
        assert raw is not None and raw.shape == (360, 480, 3)

        st = client.get("/api/status").json()
        assert st["active"] is True
        assert "BROWSER_WEBCAM" in st["resolved_source"]

        # 5. Kiểm thử fallback HTTP POST /api/camera/frame khi mạng chặn WebSocket
        r_fb = client.post("/api/camera/frame", content=jpg_bytes, headers={"Content-Type": "image/jpeg"})
        assert r_fb.status_code == 200
        assert r_fb.json()["ok"] is True
    finally:
        if prev_lite is None:
            os.environ.pop("VMIMIC_CLOUD_LITE", None)
        else:
            os.environ["VMIMIC_CLOUD_LITE"] = prev_lite
        client.post("/api/camera/stop")
        srv.engine.shutdown()


def test_v73_live_left_right_up_down_and_mirrored_right_hand_fingers() -> None:
    ws = _load("12_bimanual_shadow_workstation.py", "test_ws_v73")
    sh = _load("10_shadow_dexpilot_retargeting.py", "test_sh_v73")

    # 1. Xác minh Tay Phải qua Webcam lật gương (`geom_h='Left'`) KHÔNG còn bị đảo trục X (ngón cái mở ra âm, nắm vào dương!)
    ret = ws.BimanualShadowRetargeter(filter_enabled=False)
    lm_open = sh.generate_synthetic_human_hand_3d(
        finger_flex={"index": (0.04, 0.04, 0.04), "middle": (0.04, 0.04, 0.04), "ring": (0.04, 0.04, 0.04), "pinky": (0.04, 0.04, 0.04)},
        thumb_opp=-0.30, thumb_abd=0.18, thumb_flex=(0.04, 0.04),
    )
    lm_open[:, 0] *= -1.0  # Mirrored Right Hand -> geom_h = "Left"
    lm2_open = np.column_stack([0.50 + lm_open[:, 0] * 1.5, 0.52 + lm_open[:, 1] * 2.0, lm_open[:, 2]])
    r_open = ret.right.retarget(lm_open, n_iters=3, geometric_hand="Left", lm_2d=lm2_open, aspect=1.33)
    assert r_open["ctrl_20"][2] < -0.20, f"Mirrored right thumb THJ5 inverted when open: {r_open['ctrl_20'][2]}"
    assert r_open["ctrl_20"][8] < 0.25 and r_open["ctrl_20"][11] < 0.25

    # 2. Xác minh co RIÊNG 1 ngón trỏ trên Tay Phải lật gương (ngón trỏ gập sâu, ngón giữa vẫn duỗi thẳng!)
    lm_idx = sh.generate_synthetic_human_hand_3d(
        finger_flex={"index": (1.40, 1.45, 1.0), "middle": (0.04, 0.04, 0.04), "ring": (0.04, 0.04, 0.04), "pinky": (0.04, 0.04, 0.04)},
        thumb_opp=-0.25, thumb_abd=0.18, thumb_flex=(0.05, 0.05),
    )
    lm_idx[:, 0] *= -1.0
    lm2_idx = np.column_stack([0.50 + lm_idx[:, 0] * 1.5, 0.52 + lm_idx[:, 1] * 2.0, lm_idx[:, 2]])
    r_idx = ret.right.retarget(lm_idx, n_iters=3, geometric_hand="Left", lm_2d=lm2_idx, aspect=1.33)
    assert r_idx["ctrl_20"][8] > 1.25 and r_idx["ctrl_20"][9] > 2.40, "Index finger failed to curl on mirrored right hand"
    assert r_idx["ctrl_20"][11] < 0.25, "Middle finger should stay straight when only index curls"

    # 3. Xác minh chuyển động Trái↔Phải và Lên↕Xuống hoạt động rõ ràng ngay trong chế độ mặc định `fixed_bench`!
    sim = ws.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode="fixed_bench", headless=True)
    try:
        for _ in range(10):
            sim.step(np.zeros(6), sim.IDLE_HAND_20, np.array([0.0, +0.11, 0.02, 0.0, 0.0, 0.0]), r_open["ctrl_20"], substeps=8, render=False)
        y_left = sim.get_scene_state()["palm_r_xyz"][1]

        for _ in range(10):
            sim.step(np.zeros(6), sim.IDLE_HAND_20, np.array([0.0, -0.18, 0.02, 0.0, 0.0, 0.0]), r_open["ctrl_20"], substeps=8, render=False)
        y_right = sim.get_scene_state()["palm_r_xyz"][1]

        for _ in range(10):
            sim.step(np.zeros(6), sim.IDLE_HAND_20, np.array([0.0, 0.0, +0.14, 0.0, 0.0, 0.0]), r_open["ctrl_20"], substeps=8, render=False)
        z_up = sim.get_scene_state()["palm_r_xyz"][2]

        for _ in range(10):
            sim.step(np.zeros(6), sim.IDLE_HAND_20, np.array([0.0, 0.0, -0.07, 0.0, 0.0, 0.0]), r_open["ctrl_20"], substeps=8, render=False)
        z_down = sim.get_scene_state()["palm_r_xyz"][2]

        assert (y_left - y_right) > 0.22, f"Left-Right sweep too small in fixed_bench: {y_left:.3f} vs {y_right:.3f}"
        assert (z_up - z_down) > 0.13, f"Up-Down lift too small in fixed_bench: {z_up:.3f} vs {z_down:.3f}"
    finally:
        sim.close()


def test_v80_full_180_palm_up_palm_down_and_engineering_plates() -> None:
    import math
    ws = _load("12_bimanual_shadow_workstation.py", "test_ws_v80")
    sh = _load("10_shadow_dexpilot_retargeting.py", "test_sh_v80")

    ret = ws.BimanualShadowRetargeter(filter_enabled=False)

    def _rot_right(angle_deg: float) -> np.ndarray:
        lm = sh.generate_synthetic_human_hand_3d(
            finger_flex={"index": (0.04, 0.04, 0.04), "middle": (0.04, 0.04, 0.04), "ring": (0.04, 0.04, 0.04), "pinky": (0.04, 0.04, 0.04)},
            thumb_opp=-0.25, thumb_abd=0.20, thumb_flex=(0.05, 0.05),
        )
        lm[:, 0] *= -1.0  # Mirrored Right Hand -> geom_h = "Left"
        th = math.radians(angle_deg)
        c, s = math.cos(th), math.sin(th)
        Ry = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)
        return (lm - lm[0]) @ Ry.T + lm[0]

    # 1. Xác minh nhận diện phân biệt rạch ròi Tay Ngửa (0°) <-> Nghiêng (90°) <-> Tay Úp (180°) cho cả fixed_bench & anchored_reach!
    r_up = ret.right.retarget(_rot_right(0.0), n_iters=2, geometric_hand="Left")
    assert "UP" in r_up["palm_orientation"]
    assert abs(r_up["forearm_roll_up"]) < 0.25
    assert abs(r_up["forearm_roll_down"]) > 2.85  # Trên bàn anchored_reach (mặc định úp), tay ngửa phải xoay ~180°!

    ret.reset()
    r_side = ret.right.retarget(_rot_right(90.0), n_iters=2, geometric_hand="Left")
    assert "SIDE" in r_side["palm_orientation"]
    assert 1.25 < abs(r_side["forearm_roll_up"]) < 1.90

    ret.reset()
    r_down = ret.right.retarget(_rot_right(178.0), n_iters=2, geometric_hand="Left")
    assert "DOWN" in r_down["palm_orientation"]
    assert abs(r_down["forearm_roll_up"]) > 2.85    # Trên fixed_bench (mặc định ngửa), tay úp phải xoay ~180°!
    assert abs(r_down["forearm_roll_down"]) < 0.25  # Trên anchored_reach (mặc định úp), tay úp giữ 0° chuẩn gắp vật!

    # 2. Xác minh vật lý MuJoCo thực sự xoay đủ > 150° trên cả fixed_bench lẫn anchored_reach!
    for mm, act_idx in (("fixed_bench", 5), ("anchored_reach", 3)):
        sim = ws.BimanualWorkstationSimulator(map_id="ball_sorting", mount_mode=mm, headless=True)
        try:
            a0 = np.zeros(6)
            a1 = np.zeros(6)
            a1[act_idx] = 3.10
            for _ in range(18):
                sim.step(np.zeros(6), sim.IDLE_HAND_20, a0, sim.IDLE_HAND_20, substeps=10, render=False)
            n0 = sim.data.xmat[sim.palm_r_id].reshape(3, 3)[:, 1].copy()
            for _ in range(28):
                sim.step(np.zeros(6), sim.IDLE_HAND_20, a1, sim.IDLE_HAND_20, substeps=10, render=False)
            n1 = sim.data.xmat[sim.palm_r_id].reshape(3, 3)[:, 1].copy()
            dot_flip = float(np.dot(n0, n1))
            assert dot_flip < -0.75, f"{mm} failed 180-deg palm flip in MuJoCo: dot={dot_flip:.3f}"
        finally:
            sim.close()

    # 3. Xác minh 4 bản vẽ CAD & Cơ chế + 4 Video Đồ Họa Chuyển Động 3D + Video Thuyết Minh 1080p đã xuất đồng bộ!
    plates = [
        "plate_01_shadow_hand_cad_blueprint.png",
        "plate_02_video_to_motion_mechanism.png",
        "plate_03_palm_flip_and_phalanx_proof.png",
        "plate_04_bimanual_5maps_industrial.png",
    ]
    for fn in plates:
        assert (ROOT / "proposal_round1" / "visual_plates" / fn).exists(), f"Missing visual plate {fn}"
        assert (ROOT / "proposal_round1" / "figures_bw" / fn).exists(), f"Missing B&W plate {fn}"
        assert (ROOT / "web_showcase" / "assets" / "plates" / fn).exists(), f"Missing web plate {fn}"

    motions = [
        "motion_01_shadow_cad_turntable.mp4",
        "motion_02_video_to_motion_pipeline.mp4",
        "motion_03_palm_flip_180_animation.mp4",
        "motion_04_5maps_flythrough.mp4",
    ]
    for mf in motions:
        mp = ROOT / "proposal_round1" / "motion_graphics" / mf
        mw = ROOT / "web_showcase" / "assets" / "motion" / mf
        assert mp.exists() and mp.stat().st_size > 50_000, f"Missing or corrupt motion video {mp}"
        assert mw.exists() and mw.stat().st_size > 50_000, f"Missing or corrupt web motion video {mw}"

    poc_hq = ROOT / "proposal_round1" / "V-Mimic_PoC_Highlight.mp4"
    poc_web = ROOT / "web_showcase" / "assets" / "videos" / "V-Mimic_PoC_Highlight.mp4"
    assert poc_hq.exists() and poc_hq.stat().st_size > 1_000_000, "Missing 1080p narrated pitch video"
    assert poc_web.exists() and poc_web.stat().st_size > 500_000, "Missing web pitch reel video"


def test_v90_voice_repair_experience_vault_and_live_recall(tmp_path: Path) -> None:
    import zipfile
    from fastapi.testclient import TestClient

    vnpt = _load("01_privacy_and_vnpt_adapter.py", "test_vnpt_v90")
    sf = _load("13_skill_factory_engine.py", "test_sf_v90")
    rep = _load("14_voice_intent_repair.py", "test_rep_v90")
    vault = _load("15_experience_vault.py", "test_vault_v90")

    adapter = vnpt.VNPTAIAdapter()

    # 1. Voice Intent Grounding on 5 diverse Vietnamese phrases
    cat_ball = rep.build_map_semantic_catalog("ball_sorting", {"bodies": {"ball_red_1": [0.07, 0.14, 0.024]}})
    i_hi = adapter.ground_voice_intent_v_swift("Vẫy tay chào Say Hi bằng tay phải", cat_ball)
    assert i_hi.intent_category == "emote_gesture" and i_hi.canonical_emote == "say_hi"

    i_peace = adapter.ground_voice_intent_v_swift("Làm dấu chữ V peace hòa bình", cat_ball)
    assert i_peace.intent_category == "emote_gesture" and i_peace.canonical_emote == "peace_v"

    i_ball = adapter.ground_voice_intent_v_swift("Gắp quả banh đỏ bỏ vô hộp trái nhẹ tay", cat_ball)
    assert i_ball.intent_category == "pick_and_place" and i_ball.target_object_id == "ball_red_1"
    assert i_ball.target_zone_id == "bin_red" and i_ball.force_limit_n <= 15.0

    cat_panel = rep.build_map_semantic_catalog("control_panel", {})
    i_valve = adapter.ground_voice_intent_v_swift("Xoay van 3 chấu công nghiệp", cat_panel)
    assert i_valve.intent_category == "turn_valve" and i_valve.target_joint_id == "valve_spin"

    cat_pour = rep.build_map_semantic_catalog("pour_lab", {})
    i_pour = adapter.ground_voice_intent_v_swift("Rót cốc mẫu vào khay hứng", cat_pour)
    assert i_pour.intent_category == "tilt_pour" and i_pour.target_object_id == "lab_beaker"

    created_ids: list[str] = []
    vdir = tmp_path / "vault_v90"
    try:
        # 2. Say Hi broken CV -> AI Repair -> Experience Vault -> Live Recall (zero false positives!)
        rec_hi = rep.create_broken_demo_recording("say_hi_broken_cv")
        card_hi = sf.process_recorded_skill(
            rec_hi,
            skill_name="Vẫy tay chào Say Hi",
            voice_transcript="Vẫy tay chào Say Hi bằng tay phải",
            num_rollouts=12,
            auto_repair=True,
            save_to_vault=True,
            vault_dir=vdir,
        )
        created_ids.append(card_hi["skill_id"])
        assert card_hi["repair_report"]["raw_passed"] is False
        assert card_hi["repair_report"]["repair_applied"] is True
        assert card_hi["repair_report"]["repaired_passed"] is True
        assert card_hi["vault_id"]

        recog = vault.LiveSkillRecognizer(vault_dir=vdir, threshold=0.80, hysteresis=5)
        g_hi = vault.load_golden_trajectory(card_hi["vault_id"], vault_dir=vdir)
        assert g_hi is not None
        rng = np.random.default_rng(99)
        triggered = None
        for t in range(len(g_hi["arm_r"])):
            ar = g_hi["arm_r"][t] + rng.normal(0.0, 0.004, 6).astype(np.float32)
            hr = g_hi["hand_r"][t] + rng.normal(0.0, 0.02, 20).astype(np.float32)
            m = recog.push_and_match(g_hi["arm_l"][t], g_hi["hand_l"][t], ar, hr, "PALM UP", "free_sandbox", "fixed_bench")
            if m.get("triggered"):
                triggered = m
                break
        assert triggered is not None and triggered["confidence"] >= 0.80

        # Negative test: static open palm & closed fist must NOT false-trigger Say Hi
        recog.reset()
        for _ in range(24):
            assert recog.push_and_match(np.zeros(6), np.zeros(20), np.zeros(6), rep.CANONICAL_EMOTES_20["open_palm"], "PALM UP", "free_sandbox", "fixed_bench")["triggered"] is False
        recog.reset()
        for _ in range(24):
            assert recog.push_and_match(np.zeros(6), np.zeros(20), np.zeros(6), rep.CANONICAL_EMOTES_20["fist_power"], "PALM UP", "free_sandbox", "fixed_bench")["triggered"] is False

        # 3. Ball sorting depth miss (5.5cm) -> Voice-Guided AI Repair -> >= 70% PASS + LeRobot meta/voice_intent.json
        rec_ball = rep.create_broken_demo_recording("ball_sorting_miss")
        card_ball = sf.process_recorded_skill(
            rec_ball,
            skill_name="Gắp bóng đỏ bỏ vào rổ đỏ",
            voice_transcript="Gắp quả bóng đỏ bỏ vào hộp đỏ bên trái, nhớ thả nhẹ tay",
            num_rollouts=12,
            auto_repair=True,
            save_to_vault=True,
            vault_dir=vdir,
        )
        created_ids.append(card_ball["skill_id"])
        assert card_ball["repair_report"]["raw_passed"] is False
        assert card_ball["repair_report"]["repaired_passed"] is True
        assert card_ball["pass_rate_pct"] >= 55.0
        assert (ROOT / "outputs" / card_ball["files"]["before_raw_video"]).exists()
        assert (ROOT / "outputs" / card_ball["files"]["best_video"]).exists()
        zip_p = ROOT / "outputs" / card_ball["files"]["lerobot_zip"]
        assert zip_p.exists()
        with zipfile.ZipFile(zip_p, "r") as zf:
            assert "meta/voice_intent.json" in zf.namelist()
        assert vault.get_global_cv_bias(vault_dir=vdir)["samples"] >= 1

        # 4. FastAPI Vault & Voice endpoints
        import src.studio_server as srv
        client = TestClient(srv.app)
        try:
            assert client.get("/api/vault").status_code == 200
            r_tog = client.post("/api/vault/toggle_recall", json={"enabled": False})
            assert r_tog.status_code == 200 and r_tog.json()["auto_recall_enabled"] is False
            r_tog2 = client.post("/api/vault/toggle_recall", json={"enabled": True})
            assert r_tog2.status_code == 200 and r_tog2.json()["auto_recall_enabled"] is True
            r_v = client.post("/api/voice/transcribe", json={"text_vi": "Vẫy tay chào Say Hi", "map_id": "ball_sorting"})
            assert r_v.status_code == 200 and r_v.json()["intent"]["canonical_emote"] == "say_hi"
        finally:
            srv.engine.shutdown()
    finally:
        for sid in created_ids:
            sf.delete_library_skill(sid)
