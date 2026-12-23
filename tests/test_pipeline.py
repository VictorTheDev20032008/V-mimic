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
    assert "Shadow Hand 24-DOF" in r_idx.text
    assert "DexArm 5-Finger (22-DOF)" in r_idx.text
    assert "Top-Down" in r_idx.text

    st = client.get("/api/status").json()
    assert st["robot_name"] == "ShadowHand24"
    assert st["camera_view"] == "top_down"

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
        client.post("/api/camera/settings", json={"camera_view": "top_down", "z_sensitivity": 1.2, "mirror": False, "sim_camera": "closeup_cam"})
