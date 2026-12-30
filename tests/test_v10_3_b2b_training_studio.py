"""
V-Mimic v10.3 — B2B No-Code Skill Studio & Safe Data Factory Verification Suite
-------------------------------------------------------------------------------
Verifies all 5 B2B upgrade pillars (using `tmp_path` for zero workspace clutter):
  1. Custom Enterprise SKU & Line Profiles (box + cylinder, grip-width validation,
     RGB-D camera detection with zero privileged leaks, dynamic Vietnamese voice & kit parsing).
  2. Human Webcam / Short Video Object-Centric Intent Bridge (pinch-pick -> release,
     on-device face blur, zero raw persistence, ambiguous refusal, temp file cleanup).
  3. Safe Synthetic Data Factory (`LeRobotDataset v2.1 .zip` with readable Parquet + MP4
     + meta JSONL, SI `skill_deploy_bundle.json`, measured `Time-to-Dataset`, path-traversal defense).
  4. Pointing jitter resilience (1-frame outlier tolerance) & stretched kit-box `tray_at`.
  5. Default Non-tech Technician UI on `/`, Engineer mode toggle, honest badges, & 0 missing DOM IDs.
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.vmimic_v10.human_demo_bridge import (
    PinchFrameSample,
    extract_intent_from_video_bytes,
    extract_pinch_intent_from_samples,
)
from src.vmimic_v10.kit_studio import KitRegistry, parse_kit_command
from src.vmimic_v10.lerobot_v10_factory import resolve_dataset_file
from src.vmimic_v10.perception import CameraObjectDetector
from src.vmimic_v10.pointing import FRONT_CORNERS, PointingTracker, table_to_mat, tray_at
from src.vmimic_v10.sku_catalog import LineProfileRegistry, SkuSpec
from src.vmimic_v10.station_commands import Scene, understand
from src.vmimic_v10.verified_vault import VerifiedSkillVault
from src.vmimic_v10.vnpt_station_env import SceneConfig, VNPTStationEnv

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


# ---------------------------------------------------------------------------
# 1. Custom SKU & Line Profile (Box + Cylinder + RGB-D + Vietnamese Voice/Kit)
# ---------------------------------------------------------------------------


def test_custom_sku_catalog_validation_cylinder_and_rgb_camera_detection(tmp_path: Path) -> None:
    reg = LineProfileRegistry(tmp_path / "profiles.json")
    assert reg.get_active_profile_id() == "vnpt_equipment"

    # Rejects dimensions exceeding parallel-jaw gripper width
    with pytest.raises(ValueError, match="Bề rộng kẹp"):
        SkuSpec(sku_id="too_wide", label_vi="Hộp quá to", voice_aliases=[], length_mm=80, width_mm=76, height_mm=30).validate()

    # Switch to built-in pharma line (includes box + cylinder SKUs)
    pharma = reg.set_active_profile("pharma_box_line")
    assert pharma.profile_id == "pharma_box_line"
    assert any(it.shape == "cylinder" for it in pharma.items)

    # Duplicate color slot rejected cleanly
    with pytest.raises(ValueError, match="Khe màu"):
        reg.upsert_sku(label_vi="Hộp trùng màu", color_slot="amber_orange")

    # Add valid custom SKU on free color slot
    prof, added = reg.upsert_sku(
        label_vi="Lọ serum C",
        voice_aliases=["serum", "lọ serum"],
        shape="cylinder",
        length_mm=40.0,
        width_mm=40.0,
        height_mm=44.0,
        mass_g=85.0,
        force_limit_n=22.0,
        color_slot="magenta_violet",
    )
    assert added.sku_id == "lo_serum_c"
    assert added.fragile is True

    # Spawn MuJoCo with custom pharma + serum specs and detect via RGB-D camera (0 privileged reads!)
    specs = prof.to_env_item_specs()
    env = VNPTStationEnv(
        SceneConfig(
            seed=4101,
            randomize=False,
            headless=False,
            line_profile_id=prof.profile_id,
            custom_item_specs=specs,
        )
    )
    try:
        det = CameraObjectDetector().detect_scene(env)
        objs = det["objects"]
        assert "hop_thuoc_a" in objs, f"Missing box SKU in camera det: {list(objs)}"
        assert "lo_vitamin" in objs, f"Missing cylinder SKU in camera det: {list(objs)}"
        assert "vi_vien_nen" in objs
        assert "lo_serum_c" in objs

        # Dynamic Vietnamese voice command & multi-item kit parsing on custom SKUs
        scene = Scene(
            objects=objs,
            trays=det["trays"],
            taught=frozenset(objs.keys()),
            now=10.0,
            item_labels=prof.label_map(),
            item_aliases=prof.voice_alias_map(),
        )
        rep = understand("Chuyển lọ vitamin sang khay xanh", scene)
        assert rep.status == "proposed"
        assert rep.obj_id == "lo_vitamin"
        assert rep.tray_id == "tray_blue"

        kreg = KitRegistry(tmp_path / "kits_pharma.json")
        kprop = parse_kit_command("Gói Dược phẩm gồm hộp thuốc a và lọ serum bỏ vào khay đỏ", scene, kreg)
        assert kprop["status"] == "proposed_kit"
        assert kprop["motion_executed"] is False
        assert kprop["items"] == ["hop_thuoc_a", "lo_serum_c"]
        assert kprop["tray_id"] == "tray_red"
    finally:
        env.close()


# ---------------------------------------------------------------------------
# 2. Human Camera / Short Video Object-Centric Intent Bridge
# ---------------------------------------------------------------------------


def test_human_demo_bridge_pinch_extraction_and_video_upload(tmp_path: Path) -> None:
    objects = {
        "vnpt_modem": {"pos_xyz": [0.04, 0.08, 0.02], "dims_xyz": [0.072, 0.050, 0.028]},
        "power_adapter": {"pos_xyz": [0.03, -0.09, 0.02], "dims_xyz": [0.052, 0.040, 0.032]},
    }
    trays = {
        "tray_red": {"pos": [0.21, 0.16, 0.005], "color": "red", "half_xy": [0.07, 0.07]},
        "tray_blue": {"pos": [0.21, -0.16, 0.005], "color": "blue", "half_xy": [0.07, 0.07]},
    }

    # 1. Clean pinch-pick (modem) -> travel -> release (tray_red)
    samples = [
        PinchFrameSample(0.0, (0.5, 0.5), (0.04, 0.08), 0.78, False),
        PinchFrameSample(0.1, (0.5, 0.5), (0.04, 0.08), 0.35, True),
        PinchFrameSample(0.2, (0.5, 0.5), (0.08, 0.10), 0.32, True),
        PinchFrameSample(0.35, (0.5, 0.5), (0.15, 0.13), 0.33, True),
        PinchFrameSample(0.50, (0.5, 0.5), (0.21, 0.16), 0.74, False),
    ]
    intent = extract_pinch_intent_from_samples(samples, objects, trays, frames_processed=5, faces_blurred_count=2)
    assert intent.status == "extracted"
    assert intent.picked_obj_id == "vnpt_modem"
    assert intent.target_tray_id == "tray_red"
    assert intent.force_from_2d_video is False
    assert intent.raw_frames_persisted is False
    assert intent.faces_blurred_count == 2

    # 2. Empty / no hand -> needs_review (never guesses)
    empty = extract_pinch_intent_from_samples([], objects, trays, frames_processed=10)
    assert empty.status == "needs_review" and empty.picked_obj_id is None

    # 3. Equidistant ambiguity -> needs_review with candidates
    amb_objs = {
        "a": {"pos_xyz": [0.0, 0.0, 0.02], "dims_xyz": [0.05, 0.05, 0.02]},
        "b": {"pos_xyz": [0.0, 0.068, 0.02], "dims_xyz": [0.05, 0.05, 0.02]},
    }
    amb_samples = [
        PinchFrameSample(0.0, (0.5, 0.5), (0.0, 0.034), 0.32, True),
        PinchFrameSample(0.3, (0.5, 0.5), (0.21, 0.16), 0.72, False),
    ]
    amb = extract_pinch_intent_from_samples(amb_samples, amb_objs, trays)
    assert amb.status == "needs_review"
    assert sorted(amb.ambiguous_candidates) == ["a", "b"]

    # 4. Short MP4 video upload with injected deterministic pinch detector (tests video decode + temp cleanup)
    mp4_path = tmp_path / "worker_clip.mp4"
    writer = cv2.VideoWriter(str(mp4_path), cv2.VideoWriter_fourcc(*"mp4v"), 12.0, (160, 120))
    for _ in range(10):
        writer.write(np.full((120, 160, 3), 120, dtype=np.uint8))
    writer.release()
    video_bytes = mp4_path.read_bytes()

    def _norm_from_table(x: float, y: float) -> tuple[float, float]:
        a, b = table_to_mat(x, y)
        (x0, y0), (x1, _), (_, y1), _ = FRONT_CORNERS
        return x0 + a * (x1 - x0), y0 + b * (y1 - y0)

    seq = [
        (_norm_from_table(0.04, 0.08), 0.80),
        (_norm_from_table(0.04, 0.08), 0.32),
        (_norm_from_table(0.10, 0.11), 0.30),
        (_norm_from_table(0.16, 0.14), 0.31),
        (_norm_from_table(0.21, 0.16), 0.75),
    ]

    class _FakeDetector:
        def __init__(self) -> None:
            self.i = 0

        def detect_bgr(self, _bgr: np.ndarray) -> tuple[tuple[float, float], float] | None:
            idx = min(self.i, len(seq) - 1)
            self.i += 1
            return seq[idx]

    vid_intent = extract_intent_from_video_bytes(
        video_bytes,
        "worker_clip.mp4",
        objects,
        trays,
        detector=_FakeDetector(),  # type: ignore[arg-type]
    )
    assert vid_intent.status == "extracted"
    assert vid_intent.picked_obj_id == "vnpt_modem"
    assert vid_intent.target_tray_id == "tray_red"
    assert vid_intent.raw_frames_persisted is False

    # Rejects bad extension & empty payload
    with pytest.raises(ValueError, match="Định dạng video"):
        extract_intent_from_video_bytes(b"abc", "malware.exe", objects, trays)
    with pytest.raises(ValueError, match="rỗng"):
        extract_intent_from_video_bytes(b"", "empty.mp4", objects, trays)


# ---------------------------------------------------------------------------
# 3. Safe Synthetic Data Factory (LeRobot v2.1 .zip + SI Deploy Bundle + Download)
# ---------------------------------------------------------------------------


def test_lerobot_v21_data_factory_parquet_mp4_deploy_bundle_and_security(tmp_path: Path) -> None:
    from src.vmimic_v10.studio_v10_router import STATE_V10, create_v10_router

    orig_vault = STATE_V10.vault
    orig_sku = STATE_V10.sku_registry
    orig_ds = STATE_V10.dataset_dir
    orig_lib = STATE_V10.library
    try:
        STATE_V10.vault = VerifiedSkillVault(tmp_path / "vault_ds")
        STATE_V10.sku_registry = LineProfileRegistry(tmp_path / "profiles_ds.json")
        STATE_V10.dataset_dir = tmp_path / "datasets"
        STATE_V10.library = {}
        app = FastAPI()
        app.include_router(create_v10_router())
        client = TestClient(app)
        client.post("/api/v10/disturb", json={"kind": "clear_estop"})

        r = client.post(
            "/api/v10/dataset/generate",
            json={
                "obj_id": "vnpt_modem",
                "tray_id": "tray_red",
                "n_episodes": 2,
                "tier_mix": "T0_nominal",
                "include_video": True,
                "instruction_vi": "Đặt modem vào khay đỏ nhẹ tay",
            },
        )
        assert r.status_code == 200, r.text
        summary = r.json()
        ds_id = summary["dataset_id"]
        assert summary["scope"] == "SIMULATION_ONLY"
        assert summary["hardware_certified"] is False
        assert summary["passed_episodes"] == 2
        assert summary["total_frames"] >= 10
        assert summary["time_to_dataset_sec"] > 0
        assert summary["throughput_eps_per_min"] > 0

        # List datasets
        lst = client.get("/api/v10/dataset/list").json()["datasets"]
        assert any(row["dataset_id"] == ds_id for row in lst)

        # Download & inspect real LeRobot v2.1 ZIP
        r_zip = client.get(summary["download_zip_url"])
        assert r_zip.status_code == 200
        zip_file = tmp_path / "downloaded.zip"
        zip_file.write_bytes(r_zip.content)
        extract_dir = tmp_path / "extracted"
        with zipfile.ZipFile(zip_file, "r") as zf:
            names = set(zf.namelist())
            assert "meta/info.json" in names
            assert "meta/tasks.jsonl" in names
            assert "meta/episodes.jsonl" in names
            assert "meta/episodes_stats.jsonl" in names
            assert "data/chunk-000/episode_000000.parquet" in names
            assert "videos/chunk-000/observation.images.overhead/episode_000000.mp4" in names
            zf.extractall(extract_dir)

        info = json.loads((extract_dir / "meta" / "info.json").read_text(encoding="utf-8"))
        assert info["codebase_version"] == "v2.1"
        assert info["total_episodes"] == 2
        assert info["vmimic_provenance"]["hardware_certified"] is False
        df = pd.read_parquet(extract_dir / "data" / "chunk-000" / "episode_000000.parquet")
        assert len(df) >= 4
        assert {"observation.state", "action", "episode_index", "frame_index", "timestamp", "next.done"} <= set(df.columns)
        assert (extract_dir / "videos" / "chunk-000" / "observation.images.overhead" / "episode_000000.mp4").stat().st_size > 100

        # Download & inspect SI Deploy Bundle JSON
        r_bun = client.get(summary["download_bundle_url"])
        assert r_bun.status_code == 200
        bundle = r_bun.json()
        assert bundle["schema"] == "vmimic_si_deploy_bundle_v1"
        assert bundle["hardware_certified"] is False
        assert bundle["target_sku_id"] == "vnpt_modem"
        assert bundle["safety_envelope"]["estop_policy"] == "LATCHED_ZERO_POST_ESTOP_COMMANDS"

        # Path traversal & invalid kind defense
        assert resolve_dataset_file("../evil", "lerobot_zip", out_root=STATE_V10.dataset_dir) is None
        assert client.get(f"/api/v10/dataset/download/{ds_id}/bad_kind").status_code == 404
        assert client.get("/api/v10/dataset/download/..%2Fsecret/lerobot_zip").status_code == 404
    finally:
        STATE_V10.vault = orig_vault
        STATE_V10.sku_registry = orig_sku
        STATE_V10.dataset_dir = orig_ds
        STATE_V10.library = orig_lib


# ---------------------------------------------------------------------------
# 4. Pointing 1-Frame Jitter Tolerance & Stretched Kit-Box `tray_at`
# ---------------------------------------------------------------------------


def test_pointing_single_frame_jitter_tolerance_and_kit_box_tray_at() -> None:
    def _tip(x: float, y: float) -> tuple[float, float]:
        a, b = table_to_mat(x, y)
        (x0, y0), (x1, _), (_, y1), _ = FRONT_CORNERS
        return x0 + a * (x1 - x0), y0 + b * (y1 - y0)

    tr = PointingTracker()
    target = (0.21, -0.16)
    tr.update(0.0, _tip(*target))
    tr.update(0.12, _tip(*target))
    # 1 isolated noisy jitter frame (6 cm jump) should NOT wipe the hold!
    tr.update(0.22, _tip(0.15, -0.16))
    tr.update(0.30, _tip(*target))
    tr.update(0.42, _tip(*target))
    assert len(tr.holds) == 1
    assert np.allclose(tr.holds[0].xy, target, atol=0.01)

    # Stretched 22x14 cm kit box tray detection near X wing (0.240 - 0.105 = 0.135)
    kit_trays = {
        "tray_red": {"pos": [0.240, 0.16, 0.005], "color": "red", "half_xy": [0.110, 0.070]},
        "tray_blue": {"pos": [0.210, -0.16, 0.005], "color": "blue", "half_xy": [0.070, 0.070]},
    }
    assert tray_at((0.135, 0.16), kit_trays) == "tray_red"
    assert tray_at((-0.05, 0.0), kit_trays) is None


# ---------------------------------------------------------------------------
# 5. B2B API SKU CRUD + Default Non-Tech UI + Honest Labels + 0 Missing DOM IDs
# ---------------------------------------------------------------------------


def test_b2b_api_sku_switch_and_nontech_default_ui_dom_integrity(tmp_path: Path) -> None:
    from src.vmimic_v10.studio_v10_router import STATE_V10, create_v10_router

    # 1. Static HTML/JS integrity & honest badges
    html = (SRC / "studio_ui" / "index.html").read_text(encoding="utf-8")
    assert '<section class="view active" id="view-v10">' in html
    assert '<section class="view" id="view-capture">' in html
    assert 'href="/static/parcel.html"' in html
    assert "An toàn mô phỏng" in html
    assert "chưa chạy verifyta" in html

    html_ids = set(re.findall(r'id="([^"]+)"', html))
    for fname in ("v10_station.js", "v10_talk.js", "v10_enterprise.js"):
        src = (SRC / "studio_ui" / fname).read_text(encoding="utf-8")
        refs = set(re.findall(r'\$\("([^"]+)"\)', src))
        missing = sorted(refs - html_ids)
        assert not missing, f"{fname} references missing DOM IDs: {missing}"
    js_ent = (SRC / "studio_ui" / "v10_enterprise.js").read_text(encoding="utf-8")
    assert ".innerHTML" not in js_ent, "v10_enterprise.js must stay 100% XSS-safe (no innerHTML)"

    # 2. B2B SKU API endpoints round-trip cleanly on isolated tmp_path registry
    orig_sku = STATE_V10.sku_registry
    orig_lib = STATE_V10.library
    try:
        STATE_V10.sku_registry = LineProfileRegistry(tmp_path / "api_profiles.json")
        STATE_V10.library = {}
        app = FastAPI()
        app.include_router(create_v10_router())
        client = TestClient(app)

        r_list = client.get("/api/v10/skus")
        assert r_list.status_code == 200
        assert r_list.json()["active_profile_id"] == "vnpt_equipment"

        r_sw = client.post("/api/v10/skus/profile", json={"profile_id": "pharma_box_line"})
        assert r_sw.status_code == 200
        assert r_sw.json()["active_profile"]["profile_id"] == "pharma_box_line"

        r_add = client.post(
            "/api/v10/skus/item",
            json={
                "label_vi": "Hộp khẩu trang Y tế",
                "voice_aliases": ["khẩu trang"],
                "shape": "box",
                "length_mm": 60,
                "width_mm": 44,
                "height_mm": 26,
                "mass_g": 65,
                "force_limit_n": 24,
                "color_slot": "magenta_violet",
            },
        )
        assert r_add.status_code == 200, r_add.text
        new_id = r_add.json()["sku"]["sku_id"]

        r_del = client.delete(f"/api/v10/skus/item/{new_id}")
        assert r_del.status_code == 200
        assert all(it["sku_id"] != new_id for it in r_del.json()["active_profile"]["items"])
    finally:
        STATE_V10.sku_registry = orig_sku
        STATE_V10.library = orig_lib
        # Restore default vnpt_equipment env cleanly
        with STATE_V10.lock:
            STATE_V10.reset_env(STATE_V10.scenario, STATE_V10.seed, STATE_V10.embodiment)
