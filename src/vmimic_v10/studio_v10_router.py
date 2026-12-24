"""
V-Mimic v10.1 — FastAPI Router for VNPT Internet Equipment Preparation Station
------------------------------------------------------------------------------
Mounted under `/api/v10/*` in `src/studio_server.py` without modifying any legacy
v9.0 routes or breaking any existing tests.

v10.1 Critical Safety & Integrity Upgrades:
  - Lock-free `/api/v10/disturb` for `e_stop`, `clear_estop`, `human_on`, `human_off`
    (never waits behind `STATE_V10.lock` during long-running execution — fixes I2!).
  - Strict immutable Verified Skill Bundle eligibility gate on `/api/v10/execute`
    (blocks REJECTED, DEPRECATED, EXPERIMENTAL, stale/mutated bundles with HTTP 409;
    isolated `allow_experimental=True` still blocks REJECTED/DEPRECATED — fixes I5!).
  - Clears stale `act_policy` whenever a new skill is taught; reports truthful
    `requested_strategy`, `executed_strategy`, `act_model_loaded`, `strategy_fallback_reason`.
  - Passes `safety_monitor` into `collect_teacher_demo` so teacher demos also obey E-stop.
  - Frame freshness telemetry (`frame_seq`, `frame_timestamp`, `frame_stale`, `last_render_error` — fixes I17!).
  - Re-validation gate on `/api/v10/clarify` so changing rules invalidates prior verification
    until re-validated (`revalidate=True` runs validation; `revalidate=False` leaves EXPERIMENTAL).
"""

from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from .active_clarifier import ActiveSkillClarifier, ClarificationState
from .failure_memory import FailureMemoryStore
from .formal_verifier import MAX_RETRIES, verify_supervisory_controller
from .neural_policy import (
    ObjectCentricACTPolicy,
    demos_to_chunk_dataset,
    train_act_policy,
)
from .object_centric_skill import (
    ObjectCentricSkill,
    collect_teacher_demo,
    extract_object_centric_skill,
)
from .perception import CameraObjectDetector, ObservationMode
from .recovery_bt import AutonomousStationExecutive, ExecutionStrategy
from .safety_monitor import RuntimeSafetyMonitor
from .verified_vault import VerifiedSkillVault, compute_bundle_digest, compute_file_sha256
from .vnpt_station_env import Embodiment, SceneConfig, VNPTStationEnv

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
BENCH_JSON = ROOT_DIR / "outputs" / "v10_benchmarks" / "benchmark_results.json"
BENCH_V10_1_JSON = ROOT_DIR / "outputs" / "v10_1_benchmarks" / "benchmark_v10_1_results.json"
SKILL_VERSION = "v10.1"


class _StationState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self._meta_lock = threading.Lock()  # microsecond snapshot lock ONLY
        self.env: VNPTStationEnv | None = None
        self.safety = RuntimeSafetyMonitor()
        self.detector = CameraObjectDetector()
        self.clarifier = ActiveSkillClarifier()
        self.memory = FailureMemoryStore()
        self.vault = VerifiedSkillVault()
        self.formal_report = verify_supervisory_controller()

        self.embodiment: Embodiment = "vnpt_arm_7dof"
        self.observation_mode: ObservationMode = "RGB_CAMERA_PERCEPTION"
        self.scenario: str = "nominal"
        self.seed: int = 3001
        self.pixel_noise_std: float = 0.0

        self.current_skill: ObjectCentricSkill | None = None
        self.current_skill_version: str = SKILL_VERSION
        self.current_bundle_digest: str = ""
        self.current_policy_ckpt_path: str = ""
        self.current_policy_ckpt_sha256: str = ""
        self.current_safety_constraints: dict[str, Any] = {}
        self.current_supported_embodiments: list[str] = ["vnpt_arm_7dof", "compact_arm_6dof"]
        self.current_provenance: dict[str, Any] = {}
        self.current_clarification: ClarificationState = ClarificationState()
        self.pending_question: dict[str, Any] | None = None
        self.act_policy: ObjectCentricACTPolicy | None = None
        self.act_train_report: dict[str, Any] | None = None
        self.last_trace: dict[str, Any] | None = None
        self.last_vnpt_call_audit: dict[str, Any] | None = None
        self.running_job: bool = False
        self.last_frame_jpeg: bytes = b""
        self.last_overlay_info: dict[str, Any] = {}
        self.frame_seq: int = 0
        self.frame_timestamp: float = 0.0
        self.frame_stale: bool = True
        self.last_render_error: str | None = None
        self._render_exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vmimic_gl")
        self.pending_mid_disturbance: dict[str, Any] | None = None
        self.pending_human_visual: bool | None = None
        self.vnpt_adapter_getter = None

    def compute_current_bundle_digest(self) -> str:
        if self.current_skill is None:
            return ""
        return compute_bundle_digest(
            skill_artifact=self.current_skill.to_dict(),
            provenance=self.current_provenance,
            disambiguated_rules=self.current_clarification.to_dict(),
            policy_checkpoint_sha256=self.current_policy_ckpt_sha256,
            supported_embodiments=self.current_supported_embodiments,
            safety_constraints=self.current_safety_constraints,
        )

    def ensure_env(self) -> VNPTStationEnv:
        if self.env is None:
            self.reset_env(self.scenario, self.seed, self.embodiment)
        assert self.env is not None
        return self.env

    def reset_env(self, scenario: str, seed: int, embodiment: Embodiment) -> dict[str, Any]:
        self.scenario = scenario
        self.seed = int(seed)
        self.embodiment = embodiment
        swap = scenario in ("swapped_trays", "ambiguous_swapped")
        rand = scenario in ("randomized", "ood_stress", "distractors", "ambiguous_swapped")
        cfg = SceneConfig(
            seed=self.seed,
            embodiment=embodiment,
            swap_trays=swap,
            include_distractor=True,
            randomize=rand,
            pos_jitter_x=0.055 if scenario == "ood_stress" else 0.035,
            pos_jitter_y=0.060 if scenario == "ood_stress" else 0.045,
            friction_scale_range=(0.68, 1.15) if scenario == "ood_stress" else (0.85, 1.15),
            mass_scale_range=(0.80, 1.28) if scenario == "ood_stress" else (0.90, 1.12),
            camera_width=320,
            camera_height=240,
            headless=False,
        )
        if self.env is None:
            self.env = VNPTStationEnv(cfg)
        else:
            # Close existing renderer on the dedicated GL thread before rebuilding
            try:
                self._render_exec.submit(self.env.close).result(timeout=5.0)
            except Exception:
                pass
            self.env.build(cfg)
        if scenario == "obstacle":
            self.env.disturb_place_obstacle((0.13, 0.08, 0.055))
        # Reset per-run counters ONLY (latched E-stop intentionally persists until explicit clear_estop!)
        self.safety.reset()
        self.safety.set_human_zone(False)
        self.pending_mid_disturbance = None
        self.pending_human_visual = None
        self.refresh_frame()
        return self.env.get_privileged_state()

    def _refresh_frame_on_gl_thread(self) -> bytes:
        assert self.env is not None
        hero = self.env.render_rgb(camera="hero_cam")
        det = self.detector.detect_scene(self.env, pixel_noise_std=self.pixel_noise_std)
        ov = det["annotated_rgb"]
        if hero.shape[:2] != ov.shape[:2]:
            ov = cv2.resize(ov, (hero.shape[1], hero.shape[0]))
        cv2.putText(hero, "3/4 SIM VIEW (MuJoCo)", (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (240, 248, 255), 1, cv2.LINE_AA)
        cv2.putText(ov, "OVERHEAD RGB-D PERCEPTION", (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (94, 242, 182), 1, cv2.LINE_AA)
        combo = np.hstack([hero, ov])
        bgr = cv2.cvtColor(combo, cv2.COLOR_RGB2BGR)
        ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        if not ok:
            raise RuntimeError("cv2.imencode returned False")
        with self._meta_lock:
            self.last_frame_jpeg = buf.tobytes()
            self.frame_seq += 1
            self.frame_timestamp = time.time()
            self.frame_stale = False
            self.last_render_error = None
            self.last_overlay_info = {
                "source": "RGB_CAMERA_PERCEPTION",
                "detected_objects": list(det["objects"].keys()),
                "detected_trays": list(det["trays"].keys()),
                "mean_confidence": det["mean_confidence"],
                "obstacle_detected": det["obstacle_xyz"] is not None,
                "human_detected": bool(det["human_hand_in_zone"]),
            }
        return self.last_frame_jpeg

    def refresh_frame(self) -> bytes:
        if self.env is None:
            return self.last_frame_jpeg
        try:
            # Always run MuJoCo/GLFW rendering on the dedicated single GL thread (fixes Windows WGL crashes!)
            return self._render_exec.submit(self._refresh_frame_on_gl_thread).result(timeout=10.0)
        except Exception as exc:
            # Never silently hide render failures (fixes I17!)
            with self._meta_lock:
                self.frame_stale = True
                self.last_render_error = f"{type(exc).__name__}: {exc}"
            return self.last_frame_jpeg


STATE_V10 = _StationState()


class ResetReq(BaseModel):
    scenario: str = "nominal"
    seed: int = 3001
    embodiment: Embodiment = "vnpt_arm_7dof"
    observation_mode: ObservationMode = "RGB_CAMERA_PERCEPTION"
    pixel_noise_std: float = 0.0


class DemoReq(BaseModel):
    obj_id: str = "vnpt_modem"
    tray_id: str = "tray_red"
    instruction_vi: str = "Đặt modem Wi-Fi VNPT vào khay đỏ bên trái nhẹ tay"
    train_act_mini: bool = True
    epochs: int = 18


class ManualConfigReq(BaseModel):
    obj_id: str = "vnpt_modem"
    tray_id: str = "tray_red"
    explicit_rule: str | None = None


class ClarifyReq(BaseModel):
    answer_vi: str = ""
    explicit_rule: str | None = None
    revalidate: bool = True


class ExecuteReq(BaseModel):
    strategy: ExecutionStrategy = "act_mini_guided"
    observation_mode: ObservationMode = "RGB_CAMERA_PERCEPTION"
    enable_recovery: bool = True
    enable_clarification: bool = True
    memory_mode: str = "retrieved"
    max_retries: int = Field(default=3, ge=0, le=MAX_RETRIES)
    allow_experimental: bool = False
    strict_strategy: bool = False


class DisturbReq(BaseModel):
    kind: str  # move_object | drop_object | place_obstacle | clear_obstacle | swap_trays | human_on | human_off | camera_noise | e_stop | clear_estop | cancel
    obj_id: str = "vnpt_modem"
    dx: float = 0.045
    dy: float = -0.045
    pixel_noise_std: float = 18.0
    schedule_mid_execution: bool = False


def _validate_skill_headless(skill: ObjectCentricSkill, tray_override: str | None, embodiment: Embodiment, memory: FailureMemoryStore, n_val: int = 5) -> tuple[int, int, list[dict[str, Any]]]:
    n_ok = 0
    s_viol = 0
    fails: list[dict[str, Any]] = []
    for vs in range(2001, 2001 + n_val):
        ve = VNPTStationEnv(SceneConfig(seed=vs, embodiment=embodiment, randomize=True, headless=True))
        try:
            ex = AutonomousStationExecutive(ve, failure_memory=memory)
            tr = ex.execute_skill(
                skill,
                strategy="object_centric",
                observation_mode="PRIVILEGED_SIM",
                target_tray_override=tray_override,
                enable_recovery=True,
                record_to_memory=False,
            )
            if tr.passed and tr.safety_violations == 0:
                n_ok += 1
            else:
                fails.append({"seed": vs, "failures": tr.failures_detected, "final_mode": tr.final_mode, "safety_violations": tr.safety_violations})
            s_viol += tr.safety_violations
        finally:
            ve.close()
    return n_ok, s_viol, fails


def create_v10_router(vnpt_adapter: Any = None) -> APIRouter:
    router = APIRouter(prefix="/api/v10", tags=["v10-vnpt-station"])
    STATE_V10.vnpt_adapter_getter = lambda: vnpt_adapter

    @router.get("/status")
    def v10_status() -> dict[str, Any]:
        """Lock-free snapshot so UI & monitoring remain responsive during active robot execution."""
        vnpt_rt = (
            vnpt_adapter.get_runtime_status()
            if vnpt_adapter is not None and hasattr(vnpt_adapter, "get_runtime_status")
            else {"execution_mode": "LOCAL_HEURISTIC"}
        )
        with STATE_V10._meta_lock:
            frame_seq = STATE_V10.frame_seq
            frame_ts = STATE_V10.frame_timestamp
            frame_stale = STATE_V10.frame_stale
            render_err = STATE_V10.last_render_error
            overlay = dict(STATE_V10.last_overlay_info)
            last_trace = STATE_V10.last_trace
            last_vnpt = STATE_V10.last_vnpt_call_audit

        sk = STATE_V10.current_skill
        ver = STATE_V10.current_skill_version
        vault_entry = STATE_V10.vault.get_skill(sk.skill_id, ver) if sk is not None else None
        return {
            "engine_version": "10.1.0",
            "scenario": STATE_V10.scenario,
            "seed": STATE_V10.seed,
            "embodiment": STATE_V10.embodiment,
            "observation_mode": STATE_V10.observation_mode,
            "pixel_noise_std": STATE_V10.pixel_noise_std,
            "running": STATE_V10.running_job,
            "vnpt_ai": vnpt_rt,
            "last_vnpt_call": last_vnpt,
            "perception_overlay": overlay,
            "frame_meta": {
                "seq": frame_seq,
                "timestamp": round(frame_ts, 3) if frame_ts else None,
                "stale": frame_stale,
                "render_error": render_err,
            },
            "has_skill": sk is not None and sk.valid,
            "skill_summary": (
                {
                    "skill_id": sk.skill_id,
                    "version": ver,
                    "skill_name": sk.skill_name,
                    "vault_state": vault_entry.get("state") if vault_entry else "UNREGISTERED",
                    "object_id": sk.primary_object_id,
                    "tray_id": sk.primary_tray_id,
                    "force_limit_n": sk.learned_force_ceiling_n,
                    "provenance_hash": sk.provenance_hash,
                    "bundle_digest": STATE_V10.current_bundle_digest,
                    "n_demos": sk.n_demos_used,
                    "grasp_offset_local_xyz": sk.grasp_offset_local_xyz,
                }
                if sk is not None
                else None
            ),
            "clarification_pending": STATE_V10.pending_question,
            "clarification_state": STATE_V10.current_clarification.to_dict(),
            "act_mini": STATE_V10.act_train_report,
            "act_model_loaded": STATE_V10.act_policy is not None,
            "safety": STATE_V10.safety.summary(),
            "formal_verified": bool(STATE_V10.formal_report.get("verified", False)),
            "uppaal_cli_verified": bool(STATE_V10.formal_report.get("uppaal_cli_verified", False)),
            "memory_stats": STATE_V10.memory.stats(),
            "vault_counts": {
                "total": len(STATE_V10.vault.list_skills()),
                "verified": len(STATE_V10.vault.list_skills("VERIFIED")),
                "experimental": len(STATE_V10.vault.list_skills("EXPERIMENTAL")),
                "rejected": len(STATE_V10.vault.list_skills("REJECTED")),
                "deprecated": len(STATE_V10.vault.list_skills("DEPRECATED")),
                "quarantined_files": len(STATE_V10.vault.list_quarantined_files()),
            },
            "last_trace": last_trace,
        }

    @router.post("/reset")
    def v10_reset(req: ResetReq) -> dict[str, Any]:
        with STATE_V10.lock:
            STATE_V10.observation_mode = req.observation_mode
            STATE_V10.pixel_noise_std = float(max(0.0, req.pixel_noise_std))
            st = STATE_V10.reset_env(req.scenario, req.seed, req.embodiment)
            return {
                "status": "reset",
                "scenario": req.scenario,
                "seed": req.seed,
                "embodiment": req.embodiment,
                "e_stop_latched": STATE_V10.safety.e_stop_latched,
                "objects": list(st["objects"].keys()),
            }

    @router.post("/manual_config")
    def v10_manual_config(req: ManualConfigReq) -> dict[str, Any]:
        """Explicit manual task configuration baseline (matched info comparator)."""
        with STATE_V10.lock:
            if STATE_V10.safety.is_stopped_or_cancelled():
                raise HTTPException(status_code=409, detail="Emergency stop active — clear E-stop before configuring.")
            # Build deterministic reference skill parameters on train seed 1001
            e_tmp = VNPTStationEnv(SceneConfig(seed=1001, embodiment=STATE_V10.embodiment, randomize=False, headless=True))
            try:
                d0 = collect_teacher_demo(e_tmp, req.obj_id, req.tray_id, demo_id="manual_cfg_ref", instruction_vi="", safety_monitor=STATE_V10.safety)
            finally:
                e_tmp.close()
            skill = extract_object_centric_skill([d0], skill_id=f"manual_{req.obj_id}_{req.tray_id}", skill_name=f"Cấu hình tay: {req.obj_id} -> {req.tray_id}", instruction_vi="")
            cstate = ClarificationState()
            if req.explicit_rule:
                STATE_V10.clarifier.update_from_language(cstate, "", explicit_rule=req.explicit_rule)
            else:
                rule_map = {"tray_red": "ALWAYS_COLOR_RED", "tray_blue": "ALWAYS_COLOR_BLUE"}
                STATE_V10.clarifier.update_from_language(cstate, "", explicit_rule=rule_map.get(req.tray_id, "ALWAYS_COLOR_RED"))
            skill.clarification_state = cstate.to_dict()

            # Clear any stale ACT policy from previous teaching session!
            STATE_V10.act_policy = None
            STATE_V10.act_train_report = None
            STATE_V10.current_policy_ckpt_path = ""
            STATE_V10.current_policy_ckpt_sha256 = ""
            STATE_V10.current_skill = skill
            STATE_V10.current_skill_version = SKILL_VERSION
            STATE_V10.current_clarification = cstate
            STATE_V10.pending_question = None
            STATE_V10.current_provenance = {"mode": "manual_config", "obj_id": req.obj_id, "tray_id": req.tray_id, "hash": skill.provenance_hash}
            STATE_V10.current_safety_constraints = {"learned_force_ceiling_n": skill.learned_force_ceiling_n, "max_retries": MAX_RETRIES}
            STATE_V10.current_supported_embodiments = ["vnpt_arm_7dof", "compact_arm_6dof"]

            entry = STATE_V10.vault.register_skill(
                skill_id=skill.skill_id,
                skill_name=skill.skill_name,
                version=SKILL_VERSION,
                provenance=STATE_V10.current_provenance,
                supported_embodiments=STATE_V10.current_supported_embodiments,
                preconditions=skill.preconditions,
                postconditions=skill.postconditions,
                environment_assumptions=["Configured explicit object and tray rule"],
                safety_constraints=STATE_V10.current_safety_constraints,
                skill_artifact=skill.to_dict(),
                disambiguated_rules=cstate.to_dict(),
                policy_checkpoint_path="",
                policy_checkpoint_sha256="",
            )
            n_ok, s_viol, fails = _validate_skill_headless(skill, req.tray_id, STATE_V10.embodiment, STATE_V10.memory, n_val=5)
            vault_entry = STATE_V10.vault.evaluate_and_transition(
                skill.skill_id, SKILL_VERSION, n_trials=5, n_passed=n_ok, safety_violations=s_viol, failure_cases=fails, observation_mode="PRIVILEGED_SIM"
            )
            STATE_V10.current_bundle_digest = vault_entry["bundle_digest"]
            return {
                "mode": "manual_config",
                "skill_id": skill.skill_id,
                "vault_state": vault_entry["state"],
                "resolved_hypothesis": cstate.resolved_hypothesis,
                "validation": vault_entry["evaluation_results"],
                "bundle_digest": entry["bundle_digest"],
            }

    @router.post("/demonstrate")
    def v10_demonstrate(req: DemoReq) -> dict[str, Any]:
        with STATE_V10.lock:
            if STATE_V10.safety.is_stopped_or_cancelled():
                raise HTTPException(status_code=409, detail="Emergency stop active — clear E-stop before teaching.")
            env = STATE_V10.ensure_env()

            # ALWAYS clear prior ACT policy & metadata so stale models can NEVER persist across skills (fixes I5!)
            STATE_V10.act_policy = None
            STATE_V10.act_train_report = None
            STATE_V10.current_policy_ckpt_path = ""
            STATE_V10.current_policy_ckpt_sha256 = ""

            demos = []
            base_cfg = SceneConfig(seed=1001, embodiment=STATE_V10.embodiment, randomize=False, headless=False)
            env.build(base_cfg)
            d0 = collect_teacher_demo(
                env,
                req.obj_id,
                req.tray_id,
                demo_id="vnpt_demo_1001",
                instruction_vi=req.instruction_vi,
                safety_monitor=STATE_V10.safety,
            )
            demos.append(d0)
            STATE_V10.refresh_frame()

            if req.train_act_mini and not STATE_V10.safety.is_stopped_or_cancelled():
                for ts in (1002, 1003, 1004):
                    if STATE_V10.safety.is_stopped_or_cancelled():
                        break
                    e_tmp = VNPTStationEnv(SceneConfig(seed=ts, embodiment=STATE_V10.embodiment, randomize=True, headless=True))
                    try:
                        di = collect_teacher_demo(
                            e_tmp,
                            req.obj_id,
                            req.tray_id,
                            demo_id=f"vnpt_demo_{ts}",
                            instruction_vi=req.instruction_vi,
                            safety_monitor=STATE_V10.safety,
                        )
                        if di.success:
                            demos.append(di)
                    finally:
                        e_tmp.close()

            skill = extract_object_centric_skill(
                demos,
                skill_id=f"vnpt_{req.obj_id}_pack",
                skill_name=f"Chuẩn bị {req.obj_id} -> {req.tray_id}",
                instruction_vi=req.instruction_vi,
            )
            STATE_V10.current_skill = skill
            STATE_V10.current_skill_version = SKILL_VERSION
            STATE_V10.current_clarification = ClarificationState.from_dict(skill.clarification_state)

            # Optional per-call VNPT AI NLU audit metadata (never pretends local is LIVE)
            vnpt_call_audit: dict[str, Any] = {
                "execution_mode": "LOCAL_HEURISTIC",
                "provider": "local_rule_parser",
                "fallback_triggered": False,
                "schema_valid": True,
            }
            if vnpt_adapter is not None and hasattr(vnpt_adapter, "parse_vietnamese_sorting_rule") and req.instruction_vi.strip():
                try:
                    parsed = vnpt_adapter.parse_vietnamese_sorting_rule(
                        req.instruction_vi,
                        available_trays=list(env.trays_meta.keys()),
                        available_objects=list(env.items_meta.keys()),
                    )
                    vnpt_call_audit = dict(parsed.get("provider_audit", vnpt_call_audit))
                except Exception as exc:
                    vnpt_call_audit = {
                        "execution_mode": "LOCAL_HEURISTIC",
                        "provider": "local_fallback_after_error",
                        "fallback_triggered": True,
                        "error": str(exc),
                        "schema_valid": False,
                    }
            with STATE_V10._meta_lock:
                STATE_V10.last_vnpt_call_audit = vnpt_call_audit

            # Check if trays swapped would introduce ambiguity
            swapped_trays = {
                "tray_red": {"pos": [0.21, -0.16, 0.005], "color": "red", "category": "fiber_home"},
                "tray_blue": {"pos": [0.21, 0.16, 0.005], "color": "blue", "category": "express_business"},
            }
            amb = STATE_V10.clarifier.evaluate_ambiguity(STATE_V10.current_clarification, skill.raw_demo_start_xyz[:2], swapped_trays)
            STATE_V10.pending_question = amb if amb["needs_clarification"] else None

            # Train genuine PyTorch ACT-mini on CPU using episode-level split when available
            act_report = None
            ckpt_path = ""
            ckpt_sha = ""
            if req.train_act_mini and skill.valid:
                ckpt_file = ROOT_DIR / "outputs" / "v10_vault" / "skills" / f"{skill.skill_id}_act_mini.pt"
                try:
                    from .neural_policy import train_act_policy_from_demos

                    model, rep = train_act_policy_from_demos(
                        demos,
                        req.obj_id,
                        req.tray_id,
                        epochs=max(8, min(40, req.epochs)),
                        save_path=ckpt_file,
                    )
                except ImportError:
                    obs_arr, act_chunks = demos_to_chunk_dataset(demos, req.obj_id, req.tray_id)
                    if len(obs_arr) < 8:
                        model, rep = None, None
                    else:
                        model, rep = train_act_policy(obs_arr, act_chunks, epochs=max(8, min(40, req.epochs)), save_path=ckpt_file)
                if model is not None and rep is not None:
                    STATE_V10.act_policy = model
                    ckpt_path = rep.checkpoint_path
                    ckpt_sha = compute_file_sha256(ckpt_path)
                    STATE_V10.current_policy_ckpt_path = ckpt_path
                    STATE_V10.current_policy_ckpt_sha256 = ckpt_sha
                    act_report = {
                        "architecture": rep.architecture,
                        "params_count": rep.params_count,
                        "n_train_samples": rep.n_train_samples,
                        "n_val_samples": rep.n_val_samples,
                        "epochs_run": rep.epochs_run,
                        "final_train_loss": rep.final_train_loss,
                        "best_val_loss": rep.best_val_loss,
                        "train_time_sec": rep.train_time_sec,
                        "split_strategy": getattr(rep, "split_strategy", "episode_level"),
                        "zero_episode_overlap": getattr(rep, "zero_episode_overlap", True),
                        "checkpoint_sha256": ckpt_sha,
                    }
                    STATE_V10.act_train_report = act_report

            STATE_V10.current_provenance = {
                "demo_ids": [d.demo_id for d in demos],
                "hash": skill.provenance_hash,
                "instruction_vi": req.instruction_vi,
                "vnpt_call_audit": vnpt_call_audit,
            }
            STATE_V10.current_safety_constraints = {"learned_force_ceiling_n": skill.learned_force_ceiling_n, "max_retries": MAX_RETRIES}
            STATE_V10.current_supported_embodiments = ["vnpt_arm_7dof", "compact_arm_6dof"]

            STATE_V10.vault.register_skill(
                skill_id=skill.skill_id,
                skill_name=skill.skill_name,
                version=SKILL_VERSION,
                provenance=STATE_V10.current_provenance,
                supported_embodiments=STATE_V10.current_supported_embodiments,
                preconditions=skill.preconditions,
                postconditions=skill.postconditions,
                environment_assumptions=["Tabletop clear enough for overhead RGB-D camera localization"],
                safety_constraints=STATE_V10.current_safety_constraints,
                skill_artifact=skill.to_dict(),
                disambiguated_rules=STATE_V10.current_clarification.to_dict(),
                policy_checkpoint_path=ckpt_path,
                policy_checkpoint_sha256=ckpt_sha,
            )

            n_val = 5
            n_ok, s_viol, fails = _validate_skill_headless(skill, req.tray_id, STATE_V10.embodiment, STATE_V10.memory, n_val=n_val)
            vault_entry = STATE_V10.vault.evaluate_and_transition(
                skill.skill_id,
                SKILL_VERSION,
                n_trials=n_val,
                n_passed=n_ok,
                safety_violations=s_viol,
                failure_cases=fails,
                min_pass_rate=0.80,
                min_trials=5,
                observation_mode="PRIVILEGED_SIM",
            )
            STATE_V10.current_bundle_digest = vault_entry.get("bundle_digest", "")

            STATE_V10.reset_env(STATE_V10.scenario, STATE_V10.seed, STATE_V10.embodiment)

            return {
                "skill_valid": skill.valid,
                "skill_id": skill.skill_id,
                "version": SKILL_VERSION,
                "vault_state": vault_entry["state"],
                "bundle_digest": STATE_V10.current_bundle_digest,
                "validation": vault_entry["evaluation_results"],
                "act_mini": act_report,
                "clarification": amb,
                "vnpt_call_audit": vnpt_call_audit,
                "demo_count": len(demos),
            }

    @router.post("/clarify")
    def v10_clarify(req: ClarifyReq) -> dict[str, Any]:
        with STATE_V10.lock:
            vnpt_call_audit: dict[str, Any] = {
                "execution_mode": "LOCAL_HEURISTIC",
                "provider": "local_rule_parser",
                "fallback_triggered": False,
                "schema_valid": True,
            }
            parsed_rule = req.explicit_rule
            if not parsed_rule and req.answer_vi.strip() and vnpt_adapter is not None and hasattr(vnpt_adapter, "parse_vietnamese_sorting_rule"):
                try:
                    env = STATE_V10.ensure_env()
                    nlu_res = vnpt_adapter.parse_vietnamese_sorting_rule(
                        req.answer_vi,
                        available_trays=list(env.trays_meta.keys()),
                        available_objects=list(env.items_meta.keys()),
                    )
                    vnpt_call_audit = dict(nlu_res.get("provider_audit", vnpt_call_audit))
                    if vnpt_call_audit.get("schema_valid", True) and not nlu_res.get("contradictory", False) and nlu_res.get("rule"):
                        parsed_rule = str(nlu_res["rule"])
                except Exception as exc:
                    vnpt_call_audit = {
                        "execution_mode": "LOCAL_HEURISTIC",
                        "provider": "local_fallback_after_error",
                        "fallback_triggered": True,
                        "error": str(exc),
                        "schema_valid": False,
                    }
            with STATE_V10._meta_lock:
                STATE_V10.last_vnpt_call_audit = vnpt_call_audit

            STATE_V10.clarifier.update_from_language(STATE_V10.current_clarification, req.answer_vi, explicit_rule=parsed_rule)
            STATE_V10.current_clarification.questions_asked += 1
            vault_state = None
            revalidated = False
            if STATE_V10.current_skill is not None:
                STATE_V10.current_skill.clarification_state = STATE_V10.current_clarification.to_dict()
                updated = STATE_V10.vault.update_disambiguated_rules(
                    STATE_V10.current_skill.skill_id,
                    STATE_V10.current_skill_version,
                    STATE_V10.current_clarification.to_dict(),
                )
                if updated is not None:
                    vault_state = updated.get("state")
                    STATE_V10.current_bundle_digest = updated.get("bundle_digest", "")
                if req.revalidate and STATE_V10.current_skill.valid and not STATE_V10.current_clarification.conflict_detected:
                    n_ok, s_viol, fails = _validate_skill_headless(
                        STATE_V10.current_skill,
                        STATE_V10.current_skill.primary_tray_id,
                        STATE_V10.embodiment,
                        STATE_V10.memory,
                        n_val=5,
                    )
                    ev = STATE_V10.vault.evaluate_and_transition(
                        STATE_V10.current_skill.skill_id,
                        STATE_V10.current_skill_version,
                        n_trials=5,
                        n_passed=n_ok,
                        safety_violations=s_viol,
                        failure_cases=fails,
                        min_pass_rate=0.80,
                        min_trials=5,
                        observation_mode="PRIVILEGED_SIM",
                    )
                    vault_state = ev.get("state")
                    STATE_V10.current_bundle_digest = ev.get("bundle_digest", "")
                    revalidated = True
            STATE_V10.pending_question = None if not STATE_V10.current_clarification.conflict_detected else {
                "needs_clarification": True,
                "conflict_detected": True,
                "question_vi": f"Có mâu thuẫn trong câu trả lời ({STATE_V10.current_clarification.conflict_reason}). Vui lòng chọn rõ 1 khay.",
            }
            return {
                "status": "clarified" if not STATE_V10.current_clarification.conflict_detected else "conflict_paused",
                "resolved_hypothesis": STATE_V10.current_clarification.resolved_hypothesis,
                "conflict_detected": STATE_V10.current_clarification.conflict_detected,
                "vault_state": vault_state,
                "revalidated": revalidated,
                "bundle_digest": STATE_V10.current_bundle_digest,
                "vnpt_call_audit": vnpt_call_audit,
                "clarification_state": STATE_V10.current_clarification.to_dict(),
            }

    @router.post("/execute")
    def v10_execute(req: ExecuteReq) -> dict[str, Any]:
        with STATE_V10.lock:
            if STATE_V10.current_skill is None or not STATE_V10.current_skill.valid:
                raise HTTPException(status_code=400, detail="Chưa có kỹ năng đã học. Hãy bấm '1. Dạy Robot (Demo)' trước.")

            skill = STATE_V10.current_skill
            live_digest = STATE_V10.compute_current_bundle_digest()
            elig = STATE_V10.vault.check_execution_eligibility(
                skill.skill_id,
                STATE_V10.current_skill_version,
                embodiment=STATE_V10.embodiment,
                observation_mode=req.observation_mode,
                current_bundle_digest=live_digest,
                allow_experimental=req.allow_experimental,
            )
            if not elig["eligible"]:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "error": "skill_execution_blocked",
                        "vault_state": elig["state"],
                        "reason": elig["reason"],
                        "channel": elig["channel"],
                    },
                )

            if req.strict_strategy and req.strategy == "act_mini_guided" and STATE_V10.act_policy is None:
                raise HTTPException(
                    status_code=409,
                    detail={"error": "act_model_not_loaded", "requested_strategy": req.strategy},
                )

            STATE_V10.running_job = True
            env = STATE_V10.ensure_env()
            STATE_V10.observation_mode = req.observation_mode
            mid_d = STATE_V10.pending_mid_disturbance
            STATE_V10.pending_mid_disturbance = None

            fired = {"done": False}

            def _mid_cb(step_i: int, e: VNPTStationEnv):
                # Sync any lock-free queued human intrusion visual on the simulator owner thread
                hv = STATE_V10.pending_human_visual
                if hv is not None:
                    STATE_V10.pending_human_visual = None
                    e.disturb_human_intrusion(hv)
                if mid_d is not None and not fired["done"] and step_i >= int(mid_d.get("at_step", 22)):
                    fired["done"] = True
                    kind = mid_d["kind"]
                    if kind == "move_object":
                        return e.disturb_move_object(mid_d.get("obj_id", "vnpt_modem"), mid_d.get("dx", 0.04), mid_d.get("dy", -0.04))
                    if kind == "drop_object":
                        return e.disturb_drop_object(mid_d.get("obj_id", "vnpt_modem"))
                    if kind == "place_obstacle":
                        return e.disturb_place_obstacle((0.12, 0.06, 0.055))
                    if kind == "swap_trays":
                        return e.disturb_swap_trays()
                return None

            def _on_step(_i: int, _stage: str, _meta: dict[str, Any]) -> None:
                STATE_V10.refresh_frame()

            try:
                exec_bt = AutonomousStationExecutive(
                    env=env,
                    safety_monitor=STATE_V10.safety,
                    detector=STATE_V10.detector,
                    failure_memory=STATE_V10.memory,
                    clarifier=STATE_V10.clarifier,
                )
                tr = exec_bt.execute_skill(
                    skill=skill,
                    strategy=req.strategy,
                    observation_mode=req.observation_mode,
                    enable_recovery=req.enable_recovery,
                    enable_clarification=req.enable_clarification,
                    memory_mode=req.memory_mode,  # type: ignore[arg-type]
                    act_policy=STATE_V10.act_policy,
                    pixel_noise_std=STATE_V10.pixel_noise_std,
                    mid_step_disturbance=_mid_cb,
                    on_step_callback=_on_step,
                    max_retries=req.max_retries,
                    strict_strategy=req.strict_strategy,
                    bundle_digest=live_digest,
                    execution_channel=elig["channel"],
                )
                t_dict = tr.to_dict()
                with STATE_V10._meta_lock:
                    STATE_V10.last_trace = t_dict
                if tr.clarification_needed:
                    sw_info = STATE_V10.clarifier.evaluate_ambiguity(
                        ClarificationState.from_dict(skill.clarification_state),
                        env.get_object_pose(skill.primary_object_id or "vnpt_modem")[0][:2],
                        env.trays_meta,
                    )
                    STATE_V10.pending_question = sw_info
                STATE_V10.refresh_frame()
                return t_dict
            finally:
                STATE_V10.running_job = False

    @router.post("/disturb")
    def v10_disturb(req: DisturbReq) -> dict[str, Any]:
        k = req.kind

        # CRITICAL (I2): Safety stop/cancel/human interlocks MUST bypass STATE_V10.lock completely!
        if k == "e_stop":
            STATE_V10.safety.trigger_estop("Judge clicked Emergency Stop")
            return {
                "disturbance": "e_stop",
                "latched": True,
                "immediate_lock_free": True,
                "running_job": STATE_V10.running_job,
            }
        if k == "clear_estop":
            STATE_V10.safety.clear_estop()
            return {
                "disturbance": "clear_estop",
                "latched": False,
                "immediate_lock_free": True,
                "running_job": STATE_V10.running_job,
            }
        if k == "cancel":
            STATE_V10.safety.request_cancel("Operator cancelled active execution")
            return {
                "disturbance": "cancel",
                "cancelled": True,
                "immediate_lock_free": True,
                "running_job": STATE_V10.running_job,
            }
        if k in ("human_on", "human_off"):
            present = (k == "human_on")
            STATE_V10.safety.set_human_zone(present, f"Human zone {'occupied' if present else 'cleared'}")
            if STATE_V10.lock.acquire(blocking=False):
                try:
                    env = STATE_V10.ensure_env()
                    out = env.disturb_human_intrusion(present)
                    STATE_V10.refresh_frame()
                    out["immediate_lock_free"] = True
                    return out
                finally:
                    STATE_V10.lock.release()
            STATE_V10.pending_human_visual = present
            return {
                "disturbance": "human_intrusion",
                "present": present,
                "immediate_lock_free": True,
                "visual_sync_queued": True,
            }

        with STATE_V10.lock:
            env = STATE_V10.ensure_env()
            if req.schedule_mid_execution and k in ("move_object", "drop_object", "place_obstacle", "swap_trays"):
                STATE_V10.pending_mid_disturbance = {
                    "kind": k,
                    "obj_id": req.obj_id,
                    "dx": req.dx,
                    "dy": req.dy,
                    "at_step": 18 if k == "move_object" else 42,
                }
                return {"scheduled": True, "disturbance": STATE_V10.pending_mid_disturbance}

            if k == "move_object":
                out = env.disturb_move_object(req.obj_id, dx=req.dx, dy=req.dy, dyaw=0.35)
            elif k == "drop_object":
                out = env.disturb_drop_object(req.obj_id)
            elif k == "place_obstacle":
                out = env.disturb_place_obstacle((0.12, 0.06, 0.055))
            elif k == "clear_obstacle":
                out = env.disturb_clear_obstacle()
            elif k == "swap_trays":
                out = env.disturb_swap_trays()
            elif k == "camera_noise":
                STATE_V10.pixel_noise_std = float(max(0.0, req.pixel_noise_std))
                out = {"disturbance": "camera_noise", "pixel_noise_std": STATE_V10.pixel_noise_std}
            else:
                raise HTTPException(status_code=400, detail=f"Unknown disturbance kind: {k}")

            STATE_V10.refresh_frame()
            return out

    @router.get("/frame.jpg")
    def v10_frame_jpg():
        with STATE_V10._meta_lock:
            data = STATE_V10.last_frame_jpeg
            seq = STATE_V10.frame_seq
            ts = STATE_V10.frame_timestamp
            stale = STATE_V10.frame_stale
        if not data:
            with STATE_V10.lock:
                STATE_V10.ensure_env()
                STATE_V10.refresh_frame()
            with STATE_V10._meta_lock:
                data = STATE_V10.last_frame_jpeg
                seq = STATE_V10.frame_seq
                ts = STATE_V10.frame_timestamp
                stale = STATE_V10.frame_stale
        if not data:
            raise HTTPException(status_code=503, detail="Station frame unavailable")
        return Response(
            content=data,
            media_type="image/jpeg",
            headers={
                "Cache-Control": "no-store",
                "X-Frame-Seq": str(seq),
                "X-Frame-Timestamp": f"{ts:.3f}",
                "X-Frame-Stale": "true" if stale else "false",
            },
        )

    @router.get("/stream")
    def v10_stream():
        def _gen():
            while True:
                data = STATE_V10.last_frame_jpeg
                if data:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + data + b"\r\n"
                time.sleep(0.12)

        return StreamingResponse(_gen(), media_type="multipart/x-mixed-replace; boundary=frame")

    @router.get("/vault")
    def v10_vault() -> dict[str, Any]:
        return {
            "skills": STATE_V10.vault.list_skills(),
            "quarantined_files": STATE_V10.vault.list_quarantined_files(),
            "failure_memory": STATE_V10.memory.stats(),
        }

    @router.get("/formal_verification")
    def v10_formal() -> dict[str, Any]:
        return STATE_V10.formal_report

    @router.get("/benchmarks")
    def v10_benchmarks() -> dict[str, Any]:
        if BENCH_V10_1_JSON.exists():
            return json.loads(BENCH_V10_1_JSON.read_text(encoding="utf-8"))
        if not BENCH_JSON.exists():
            return {"status": "not_run_yet"}
        return json.loads(BENCH_JSON.read_text(encoding="utf-8"))

    @router.get("/benchmarks/v10_0_legacy")
    def v10_benchmarks_legacy() -> dict[str, Any]:
        if not BENCH_JSON.exists():
            return {"status": "not_run_yet"}
        return json.loads(BENCH_JSON.read_text(encoding="utf-8"))

    return router
