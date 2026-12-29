"""API tests for V-Mimic v10.0 VNPT Service Center Web Studio Router."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_v10_studio_endpoints_end_to_end() -> None:
    import src.studio_server as srv

    client = TestClient(srv.app)
    try:
        # 1. Health preserves legacy version=9.0 AND reports v10_engine=10.0
        h = client.get("/health").json()
        assert h["version"] == "9.0"
        assert h["v10_engine"] == "10.0"

        # 2. v10 Status & Formal Verifier
        r_st = client.get("/api/v10/status")
        assert r_st.status_code == 200
        assert r_st.json()["formal_verified"] is True
        assert r_st.json()["vnpt_ai"]["execution_mode"] in ("LIVE_VNPT", "LOCAL_HEURISTIC", "MOCK_CONTRACT")

        r_fv = client.get("/api/v10/formal_verification")
        assert r_fv.status_code == 200
        assert r_fv.json()["verified"] is True

        # 3. Reset station
        r_rst = client.post("/api/v10/reset", json={"scenario": "nominal", "seed": 3001, "embodiment": "vnpt_arm_7dof", "observation_mode": "RGB_CAMERA_PERCEPTION"})
        assert r_rst.status_code == 200

        # 4. Frame endpoint returns real JPEG
        r_fr = client.get("/api/v10/frame.jpg")
        assert r_fr.status_code == 200
        assert r_fr.headers["content-type"] == "image/jpeg"
        assert len(r_fr.content) > 2000

        # 5. Teach skill (with tiny epochs for fast test)
        r_demo = client.post(
            "/api/v10/demonstrate",
            json={"obj_id": "vnpt_modem", "tray_id": "tray_red", "instruction_vi": "Đặt modem vào khay", "train_act_mini": True, "epochs": 8},
        )
        assert r_demo.status_code == 200
        d_json = r_demo.json()
        assert d_json["skill_valid"] is True
        assert d_json["vault_state"] in ("VERIFIED", "EXPERIMENTAL", "REJECTED")

        # 6. Clarify & Execute
        r_cl = client.post("/api/v10/clarify", json={"answer_vi": "Luôn đặt vào khay đỏ"})
        assert r_cl.status_code == 200
        assert r_cl.json()["resolved_hypothesis"] == "ALWAYS_COLOR_RED"

        r_ex = client.post("/api/v10/execute", json={"strategy": "object_centric", "observation_mode": "PRIVILEGED_SIM", "enable_recovery": True})
        assert r_ex.status_code == 200
        assert "passed" in r_ex.json()

        # 7. Disturb (human intrusion & E-stop)
        assert client.post("/api/v10/disturb", json={"kind": "human_on"}).status_code == 200
        assert client.post("/api/v10/disturb", json={"kind": "human_off"}).status_code == 200
        assert client.post("/api/v10/disturb", json={"kind": "e_stop"}).status_code == 200
        assert client.post("/api/v10/disturb", json={"kind": "clear_estop"}).status_code == 200

        # 8. Vault endpoint
        r_v = client.get("/api/v10/vault")
        assert r_v.status_code == 200
        assert len(r_v.json()["skills"]) >= 1
    finally:
        srv.engine.shutdown()


def test_security_files_traversal_and_droidcam_validation() -> None:
    """Regression tests for P0 #3 & P1 #14: block traversal/dir reads and local file paths in droidcam_ip."""
    import src.studio_server as srv

    client = TestClient(srv.app)
    try:
        # Path traversal & empty dir must return 404 (not 200 or 500)
        assert client.get("/api/files/").status_code == 404
        assert client.get("/api/files/../../README.md").status_code == 404
        # Local file path rejected in droidcam_wifi mode
        r_bad = client.post("/api/camera/start", json={"mode": "droidcam_wifi", "droidcam_ip": "file:///etc/passwd"})
        assert r_bad.status_code == 400
        r_bad2 = client.post("/api/camera/start", json={"mode": "droidcam_wifi", "droidcam_ip": "C:\\Windows\\win.ini"})
        assert r_bad2.status_code == 400
        r_bad3 = client.post("/api/camera/start", json={"mode": "droidcam_wifi", "droidcam_ip": "http://169.254.169.254:80/latest"})
        assert r_bad3.status_code == 400
    finally:
        srv.engine.shutdown()


def test_v10_kit_mvp_propose_registry_and_trial_logger(tmp_path) -> None:
    """Tests Round 2 3-item kit parser, zero-motion propose gate, KitRegistry, and KitTrialLogger."""
    from src.vmimic_v10.kit_studio import KitRegistry, KitTrialLogger, parse_kit_command
    from src.vmimic_v10.pointing import Hold
    from src.vmimic_v10.station_commands import Scene

    scene = Scene(
        objects={
            "vnpt_modem": {"pos_xyz": [0.22, -0.08, 0.02], "dims_xyz": [0.06, 0.04, 0.02]},
            "power_adapter": {"pos_xyz": [0.22, 0.04, 0.02], "dims_xyz": [0.04, 0.04, 0.02]},
            "cable_pack": {"pos_xyz": [0.30, 0.00, 0.02], "dims_xyz": [0.05, 0.04, 0.02]},
            "sim_kit": {"pos_xyz": [0.30, -0.10, 0.01], "dims_xyz": [0.04, 0.03, 0.01]},
        },
        trays={
            "tray_red": {"pos": [0.22, 0.16, 0.0], "color": "red"},
            "tray_blue": {"pos": [0.22, -0.20, 0.0], "color": "blue"},
        },
        holds=[
            Hold(start=1.0, end=1.8, xy=(0.22, -0.08)),
            Hold(start=2.5, end=3.3, xy=(0.22, 0.04)),
            Hold(start=4.0, end=4.8, xy=(0.30, 0.00)),
            Hold(start=5.5, end=6.2, xy=(0.22, 0.16)),
        ],
        now=7.0,
    )
    reg = KitRegistry(tmp_path / "kits.json")

    # 1. Multi-item pointing creation ("Gói Gia đình gồm cái này, cái này và cái này, bỏ vào đây")
    prop = parse_kit_command(
        "Gói Gia đình gồm cái này, cái này và cái này, bỏ vào đây",
        scene,
        reg,
        word_ages_s=[6.5, 6.2, 6.0, 5.8, 5.2, 5.0, 4.0, 3.8, 3.2, 2.5, 2.3, 1.5, 1.2, 1.0],
    )
    assert prop["status"] == "proposed_kit"
    assert prop["motion_executed"] is False
    assert prop["kit_name"] == "Gói Gia đình"
    assert prop["items"] == ["vnpt_modem", "power_adapter", "cable_pack"]
    assert prop["tray_id"] == "tray_red"

    # 2. Persist named kit & recall by name
    reg.save_kit("Gói Gia đình", prop["items"], tray_id="tray_blue")
    recalled = parse_kit_command("Đóng Gói Gia đình", scene, reg)
    assert recalled["status"] == "proposed_kit"
    assert recalled["items"] == ["vnpt_modem", "power_adapter", "cable_pack"]
    assert recalled["tray_id"] == "tray_blue"

    # 3. Trial logger summary vs Slide 16 targets
    logger = KitTrialLogger(tmp_path / "trials.jsonl")
    logger.record(
        participant_id="P1", kit_name="Gói Gia đình", n_items=3,
        pointing_hits=3, pointing_total=3, response_ms=120.5, motion_before_confirm=0, packed_ok=True,
    )
    s = logger.summary()
    assert s["total_trials"] == 1
    assert s["pointing_accuracy_pct"] == 100.0
    assert s["meets_targets"] is True

    # 4. API endpoints propose with zero motion & clear_cancel works
    import src.studio_server as srv

    client = TestClient(srv.app)
    try:
        r_cancel = client.post("/api/v10/disturb", json={"kind": "cancel"})
        assert r_cancel.status_code == 200 and r_cancel.json()["cancelled"] is True
        r_cc = client.post("/api/v10/disturb", json={"kind": "clear_cancel"})
        assert r_cc.status_code == 200 and r_cc.json()["cancelled"] is False

        r_prop = client.post(
            "/api/v10/kit/propose",
            json={
                "text_vi": "Gói Gia đình gồm modem, nguồn và cáp bỏ vào khay đỏ",
                "kit_name": "Gói Gia đình",
                "items": ["vnpt_modem", "power_adapter", "cable_pack"],
                "tray_id": "tray_red",
            },
        )
        assert r_prop.status_code == 200
        pj = r_prop.json()
        assert pj["status"] == "proposed_kit"
        assert pj["motion_executed"] is False
        assert pj["proposal_id"]

        r_kits = client.get("/api/v10/kits")
        assert r_kits.status_code == 200
        assert "trial_summary" in r_kits.json()
    finally:
        srv.engine.shutdown()
