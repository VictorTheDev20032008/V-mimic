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
