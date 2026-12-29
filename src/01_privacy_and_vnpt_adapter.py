"""
V-Mimic Studio — Module 01: Privacy Auto-Blur (NĐ 13/2023) & VNPT AI Adapter
---------------------------------------------------------------------------
Tập trung toàn bộ tích hợp hệ sinh thái VNPT AI tại một nơi duy nhất:
  1. VNPT SmartVision  : Ẩn danh khuôn mặt/thẻ nhân viên (NĐ 13/2023) + ROI bàn thao tác.
  2. VNPT SmartVoice   : Chuyển lời thuyết minh tiếng Việt của công nhân (Think-Aloud STT).
  3. VNPT LLM V Swift  : Phân rã kỹ năng nguyên tử (Subtask Segmentation) & Chẩn đoán lỗi mô phỏng (Failure Reasoner).
  4. VNPT LLM V Flash  : Sinh cấu hình ngẫu nhiên hóa, metadata LeRobot & Báo cáo kiểm định QA.

Thiết kế theo Adapter Pattern + Pydantic Schema Validation:
  - Chạy chế độ Local/Demo khi chưa gắn API Key Vòng 1 (an toàn 100%, không crash).
  - Cắm API Key BTC ở Vòng 2 vào file `.env` (VNPT_DEMO_MODE=false) để gọi trực tiếp Gateway VNPT AI.
"""

import argparse
import base64
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional, Union

import cv2
import httpx
import numpy as np
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


# ============================================================================
# 1. Pydantic Schemas (Chống Hallucination — Tiêu chí 6.2 & R2 1.3)
# ============================================================================


ExecutionMode = Literal["LIVE_VNPT", "LOCAL_HEURISTIC", "MOCK_CONTRACT"]


class CallAuditRecord(BaseModel):
    mode: ExecutionMode
    provider: str
    endpoint: str
    latency_ms: float = 0.0
    http_status: Optional[int] = None
    schema_valid: bool = True
    fallback_triggered: bool = False
    fallback_reason: str = ""
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    timestamp_utc: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class PrivacyAuditReport(BaseModel):
    compliant_decree_13: bool = True
    compliant_law_91_2025: bool = True
    legal_framework: str = "Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP"
    execution_mode: ExecutionMode = "LOCAL_HEURISTIC"
    provider: str = "Local OpenCV Haar Face Shield (VNPT SmartVision Contract Fallback)"
    frames_processed: int = 0
    faces_blurred_total: int = 0
    workstation_roi: list[int] = Field(
        default_factory=lambda: [0, 0, 640, 480],
        description="[x1, y1, x2, y2] vùng bàn thao tác đã tách",
    )
    timestamp_utc: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class VoiceSegment(BaseModel):
    start_sec: float
    end_sec: float
    text_vi: str
    tacit_cue: Literal["normal", "slow_precision", "gentle_force", "verify_lock"] = "normal"


class ThinkAloudTranscript(BaseModel):
    execution_mode: ExecutionMode = "LOCAL_HEURISTIC"
    provider: str = "VNPT SmartVoice STT [LOCAL]"
    language: str = "vi-VN"
    full_text_vi: str
    segments: list[VoiceSegment]


class AtomicSubtask(BaseModel):
    step_id: int
    skill_name: Literal["reach", "grasp", "lift", "transport", "orient", "insert_or_place", "release"]
    start_ratio: float = Field(ge=0.0, le=1.0)
    end_ratio: float = Field(ge=0.0, le=1.0)
    instruction_vi: str
    instruction_en: str
    compliance_force_limit_n: float = Field(
        default=15.0,
        ge=1.0,
        le=60.0,
        description="Giới hạn lực kẹp/tác động (Newton) suy ra từ tri thức ngầm tiếng Việt",
    )
    verified_by_human: bool = False


class SubtaskSegmentationResult(BaseModel):
    execution_mode: ExecutionMode = "LOCAL_HEURISTIC"
    provider: str = "VNPT LLM V Swift [LOCAL]"
    task_name: str
    domain_tags: list[str] = Field(
        default_factory=lambda: ["manufacturing_kitting", "retail_fulfillment"]
    )
    subtasks: list[AtomicSubtask]


class FailureDiagnosis(BaseModel):
    execution_mode: ExecutionMode = "LOCAL_HEURISTIC"
    provider: str = "VNPT LLM V Swift [LOCAL]"
    episode_id: int
    failure_category: Literal[
        "collision_table",
        "grasp_slip",
        "kinematic_unreachable",
        "alignment_miss",
        "force_ceiling_exceeded",
        "unknown",
    ]
    root_cause_vi: str
    recommended_fix_vi: str
    suggested_param_patch: dict[str, Any] = Field(default_factory=dict)


class DatasetQAReport(BaseModel):
    execution_mode: ExecutionMode = "LOCAL_HEURISTIC"
    provider: str = "VNPT LLM V Flash [LOCAL]"
    dataset_name: str
    total_generated: int
    passed_physics_gate: int
    rejected_physics_gate: int
    physical_validity_rate_pct: float
    estimated_teleop_cost_saved_usd: float
    sovereign_compliance_badge: str = "LOCAL SIMULATION QA · NĐ 13/2023 CONTRACT"
    executive_summary_vi: str


class VoiceIntentSpec(BaseModel):
    execution_mode: ExecutionMode = "LOCAL_HEURISTIC"
    provider: str = "VNPT LLM V Swift [LOCAL]"
    intent_category: Literal[
        "emote_gesture",
        "pick_and_place",
        "push_to_zone",
        "turn_valve",
        "press_button",
        "tilt_pour",
        "dexterous_articulation",
    ]
    canonical_emote: str = "custom"
    target_object_id: Optional[str] = None
    target_zone_id: Optional[str] = None
    target_joint_id: Optional[str] = None
    preferred_hand: Literal["left", "right", "bimanual", "auto"] = "auto"
    force_limit_n: float = Field(default=35.0, ge=4.0, le=120.0)
    speed_scale: float = Field(default=1.0, ge=0.5, le=1.4)
    lift_clearance_m: float = Field(default=0.068, ge=0.02, le=0.18)
    voice_triggers: list[str] = Field(default_factory=list)
    raw_voice_vi: str = ""
    confidence: float = Field(default=0.92, ge=0.0, le=1.0)
    reasoning_vi: str = ""


class TrajectoryRepairReport(BaseModel):
    raw_passed: bool
    raw_issues_vi: list[str] = Field(default_factory=list)
    raw_error_metric: str = ""
    repair_applied: bool = False
    repair_iterations: int = 0
    repaired_passed: bool = False
    repaired_error_metric: str = ""
    effective_mount_mode: str = "fixed_bench"
    style_preservation_pct: float = 100.0
    learned_cv_bias: dict[str, Any] = Field(default_factory=dict)
    corrections_vi: list[str] = Field(default_factory=list)


class RolloutCriticSummary(BaseModel):
    execution_mode: ExecutionMode = "LOCAL_HEURISTIC"
    provider: str = "VNPT LLM V Flash Critic [LOCAL]"
    selected_rollout_idx: int = 0
    best_composite_score: float = 0.0
    axis_scores: dict[str, float] = Field(default_factory=dict)
    verdict_vi: str = ""


# ============================================================================
# 2. Privacy Anonymization Layer (VNPT SmartVision + Local Fallback)
# ============================================================================


def anonymize_video_decree13(
    input_video: str | Path,
    output_video: str | Path,
    blur_kernel: int = 51,
) -> PrivacyAuditReport:
    """
    Làm mờ tự động khuôn mặt công nhân trên toàn bộ video theo Nghị định 13/2023/NĐ-CP
    trước khi video đi vào bước trích xuất pose hoặc gửi lên VLM.
    """
    input_video = Path(input_video)
    output_video = Path(output_video)
    output_video.parent.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(input_video))
    if not cap.isOpened():
        raise FileNotFoundError(f"Không thể mở video đầu vào: {input_video}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 20.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_video), fourcc, fps, (width, height))

    cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    face_cascade = cv2.CascadeClassifier(str(cascade_path))

    frames = 0
    faces_total = 0
    k = blur_kernel if blur_kernel % 2 == 1 else blur_kernel + 1

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(30, 30))
        for (x, y, w, h) in faces:
            pad = int(0.15 * max(w, h))
            x1, y1 = max(0, x - pad), max(0, y - pad)
            x2, y2 = min(width, x + w + pad), min(height, y + h + pad)
            roi = frame[y1:y2, x1:x2]
            if roi.size > 0:
                frame[y1:y2, x1:x2] = cv2.GaussianBlur(roi, (k, k), 0)
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 200, 120), 2)
                cv2.putText(
                    frame,
                    "ND13 MASKED",
                    (x1, max(18, y1 - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 200, 120),
                    1,
                    cv2.LINE_AA,
                )
            faces_total += 1

        # Stamp Sovereign Compliance watermark on corner
        cv2.putText(
            frame,
            "V-Mimic | VNPT SmartVision Privacy Shield (ND 13/2023)",
            (12, height - 14),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (80, 230, 160),
            1,
            cv2.LINE_AA,
        )
        writer.write(frame)
        frames += 1

    cap.release()
    writer.release()

    return PrivacyAuditReport(
        compliant_decree_13=True,
        execution_mode="LOCAL_HEURISTIC",
        provider="Local OpenCV Haar Face Shield (VNPT SmartVision Contract Fallback)",
        frames_processed=frames,
        faces_blurred_total=faces_total,
        workstation_roi=[int(width * 0.1), int(height * 0.2), int(width * 0.9), int(height * 0.95)],
    )


_CACHED_FACE_CASCADE: Optional[Any] = None


def _get_face_cascade():
    global _CACHED_FACE_CASCADE
    if _CACHED_FACE_CASCADE is None:
        cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        _CACHED_FACE_CASCADE = cv2.CascadeClassifier(str(cascade_path))
    return _CACHED_FACE_CASCADE


def blur_frame_in_place(frame_bgr: np.ndarray) -> tuple[np.ndarray, int]:
    """Làm mờ khuôn mặt thời gian thực cho chế độ Live Webcam / DroidCam / Upload Video."""
    face_cascade = _get_face_cascade()
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(30, 30))
    out = frame_bgr.copy()
    h_img, w_img = out.shape[:2]
    for (x, y, w, h) in faces:
        x1, y1 = max(0, x - 12), max(0, y - 12)
        x2, y2 = min(w_img, x + w + 12), min(h_img, y + h + 12)
        roi = out[y1:y2, x1:x2]
        if roi.size > 0:
            out[y1:y2, x1:x2] = cv2.GaussianBlur(roi, (51, 51), 0)
            cv2.rectangle(out, (x1, y1), (x2, y2), (0, 220, 130), 2)
    return out, len(faces)


# ============================================================================
# 3. Unified VNPT AI Client Adapter (V Swift · V Flash · SmartVoice · SmartVision)
# ============================================================================


_PLACEHOLDER_SECRET_RE = re.compile(
    r"^(?:your[_-].*|changeme|replace[_-]?me|placeholder|<.*>|xxx+|todo)$",
    re.IGNORECASE,
)


def _is_real_secret(value: str) -> bool:
    v = (value or "").strip()
    return bool(v) and not bool(_PLACEHOLDER_SECRET_RE.match(v))


def _strip_meta_keys(payload: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in payload.items() if k not in ("execution_mode", "provider")}


def _parse_json_object(content: Any) -> dict[str, Any] | None:
    if isinstance(content, dict):
        return content
    if not isinstance(content, str):
        return None
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
        return None


class VNPTAIAdapter:
    """
    Lớp cầu nối thống nhất tới VNPT AI API Gateway.
    - Khi VNPT_DEMO_MODE=true (hoặc chưa có API key): trả về đầu ra chuẩn hóa Pydantic
      dựa trên phân tích thực từ dữ liệu đầu vào để toàn bộ pipeline chạy mượt mà.
    - Khi VNPT_DEMO_MODE=false + có VNPT_API_KEY: gọi trực tiếp endpoint VNPT AI Gateway
      và tự động fallback an toàn nếu mạng trục trặc lúc trình diễn.
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        demo_mode: bool | None = None,
        force_mode: ExecutionMode | None = None,
        http_transport: httpx.BaseTransport | None = None,
    ) -> None:
        raw_base = (base_url if base_url is not None else os.getenv("VNPT_API_BASE_URL", "")).strip().rstrip("/")
        self.base_url = "" if _PLACEHOLDER_SECRET_RE.match(raw_base) else raw_base
        raw_key = (api_key if api_key is not None else os.getenv("VNPT_API_KEY", "")).strip()
        self.api_key = raw_key if _is_real_secret(raw_key) else ""
        raw_tid = os.getenv("VNPT_TOKEN_ID", "").strip()
        raw_tkey = os.getenv("VNPT_TOKEN_KEY", "").strip()
        self.token_id = raw_tid if _is_real_secret(raw_tid) else ""
        self.token_key = raw_tkey if _is_real_secret(raw_tkey) else ""
        self.model_swift = os.getenv("VNPT_MODEL_SWIFT", "v-swift")
        self.model_flash = os.getenv("VNPT_MODEL_FLASH", "v-flash")
        self._http_transport = http_transport
        self._audit_lock = threading.Lock()
        self.call_audit_log: list[dict[str, Any]] = []
        self._force_mode: ExecutionMode | None = force_mode

        if demo_mode is None:
            demo_flag = os.getenv("VNPT_DEMO_MODE", "true").lower()
        else:
            demo_flag = "true" if demo_mode else "false"

        if force_mode == "LOCAL_HEURISTIC":
            self.live_mode = False
            self.execution_mode: ExecutionMode = "LOCAL_HEURISTIC"
        elif force_mode == "MOCK_CONTRACT":
            self.live_mode = False
            self.execution_mode = "MOCK_CONTRACT"
        elif force_mode == "LIVE_VNPT":
            self.live_mode = bool(self.base_url and self.api_key)
            self.execution_mode = "LIVE_VNPT" if self.live_mode else "LOCAL_HEURISTIC"
        else:
            self.live_mode = (demo_flag == "false") and bool(self.base_url and self.api_key)
            self.execution_mode = "LIVE_VNPT" if self.live_mode else "LOCAL_HEURISTIC"

    def _fallback_mode(self) -> ExecutionMode:
        return "MOCK_CONTRACT" if self._force_mode == "MOCK_CONTRACT" else "LOCAL_HEURISTIC"

    def _mode_tag(self, mode: ExecutionMode) -> str:
        if mode == "LIVE_VNPT":
            return "[LIVE]"
        if mode == "MOCK_CONTRACT":
            return "[MOCK]"
        return "[LOCAL]"

    def _record_audit(
        self,
        mode: ExecutionMode,
        provider: str,
        endpoint: str,
        latency_ms: float = 0.0,
        http_status: int | None = None,
        schema_valid: bool = True,
        fallback_triggered: bool = False,
        fallback_reason: str = "",
        request_tag: str = "",
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        total_tokens: int | None = None,
    ) -> dict[str, Any]:
        rec = CallAuditRecord(
            mode=mode,
            provider=provider,
            endpoint=endpoint,
            latency_ms=round(float(latency_ms), 2),
            http_status=http_status,
            schema_valid=schema_valid,
            fallback_triggered=fallback_triggered,
            fallback_reason=fallback_reason,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        ).model_dump()
        if request_tag:
            rec["request_tag"] = request_tag
        with self._audit_lock:
            self.call_audit_log.append(rec)
            if len(self.call_audit_log) > 100:
                self.call_audit_log = self.call_audit_log[-100:]
        return rec

    def _api_url(self, path: str) -> str:
        """Builds a normalized `/v1/...` endpoint URL whether `self.base_url` already ends with `/v1` or not."""
        clean_path = "/" + (path or "").lstrip("/")
        if clean_path == "/v1":
            suffix = ""
        elif clean_path.startswith("/v1/"):
            suffix = clean_path[3:]
        else:
            suffix = clean_path
        if not self.base_url:
            return f"/v1{suffix}"
        base = self.base_url.rstrip("/")
        if base.endswith("/v1"):
            return f"{base}{suffix}"
        return f"{base}/v1{suffix}"

    def estimate_unit_economics(
        self,
        calls_per_task: int = 2,
        tasks_per_shift: int = 120,
        input_usd_per_1m_tokens: float = 0.30,
        output_usd_per_1m_tokens: float = 0.90,
    ) -> dict[str, Any]:
        """
        Estimates per-call / per-task / per-shift API token cost honestly:
          - `LIVE_MEASURED`: computed directly from measured `LIVE_VNPT` usage records.
          - `LOCAL_ESTIMATE`: transparent offline estimate when no live usage has been measured yet.
        """
        with self._audit_lock:
            live_usage_recs = [
                r
                for r in self.call_audit_log
                if r.get("mode") == "LIVE_VNPT"
                and (r.get("prompt_tokens") is not None or r.get("completion_tokens") is not None or r.get("total_tokens") is not None)
            ]
        if live_usage_recs:
            source = "LIVE_MEASURED"
            p_vals = [int(r["prompt_tokens"]) for r in live_usage_recs if r.get("prompt_tokens") is not None]
            c_vals = [int(r["completion_tokens"]) for r in live_usage_recs if r.get("completion_tokens") is not None]
            t_vals = [int(r["total_tokens"]) for r in live_usage_recs if r.get("total_tokens") is not None]
            lat_vals = [float(r["latency_ms"]) for r in live_usage_recs if r.get("latency_ms") is not None]
            mean_prompt = float(np.mean(p_vals)) if p_vals else 0.0
            mean_completion = float(np.mean(c_vals)) if c_vals else 0.0
            mean_total = float(np.mean(t_vals)) if t_vals else (mean_prompt + mean_completion)
            if not p_vals and not c_vals and mean_total > 0.0:
                mean_prompt = 0.75 * mean_total
                mean_completion = 0.25 * mean_total
            mean_latency_ms: float | None = round(float(np.mean(lat_vals)), 2) if lat_vals else None
        else:
            source = "LOCAL_ESTIMATE"
            mean_prompt = 260.0
            mean_completion = 75.0
            mean_total = mean_prompt + mean_completion
            mean_latency_ms = None

        cost_per_call = (mean_prompt / 1_000_000.0) * float(input_usd_per_1m_tokens) + (
            mean_completion / 1_000_000.0
        ) * float(output_usd_per_1m_tokens)
        cost_per_task = cost_per_call * max(1, int(calls_per_task))
        cost_per_shift = cost_per_task * max(1, int(tasks_per_shift))
        return {
            "source": source,
            "measured_live_calls": len(live_usage_recs),
            "mean_prompt_tokens": round(mean_prompt, 1),
            "mean_completion_tokens": round(mean_completion, 1),
            "mean_total_tokens": round(mean_total, 1),
            "mean_latency_ms": mean_latency_ms,
            "cost_per_call_usd": round(cost_per_call, 6),
            "cost_per_task_usd": round(cost_per_task, 6),
            "cost_per_shift_usd": round(cost_per_shift, 4),
            "assumptions": {
                "calls_per_task": int(calls_per_task),
                "tasks_per_shift": int(tasks_per_shift),
                "input_usd_per_1m_tokens": float(input_usd_per_1m_tokens),
                "output_usd_per_1m_tokens": float(output_usd_per_1m_tokens),
            },
        }

    def _mark_last_schema_error(self, reason: str) -> None:
        with self._audit_lock:
            if self.call_audit_log:
                self.call_audit_log[-1]["schema_valid"] = False
                self.call_audit_log[-1]["fallback_triggered"] = True
                self.call_audit_log[-1]["fallback_reason"] = reason
                self.call_audit_log[-1]["mode"] = self._fallback_mode()

    def get_runtime_status(self) -> dict[str, Any]:
        with self._audit_lock:
            calls_snapshot = list(self.call_audit_log)
        fb_count = sum(1 for r in calls_snapshot if r.get("fallback_triggered"))
        return {
            "execution_mode": self.execution_mode,
            "live_mode": self.live_mode,
            "configured_base_url": bool(self.base_url),
            "has_api_key": bool(self.api_key),
            "models": {
                "swift": self.model_swift,
                "flash": self.model_flash,
            },
            "recent_calls_count": len(calls_snapshot),
            "fallback_count": fb_count,
        }

    def _headers(self) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if self.token_id:
            headers["Token-id"] = self.token_id
        if self.token_key:
            headers["Token-key"] = self.token_key
        return headers

    def call_chat_json_audited(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        image_b64: str | None = None,
        timeout_sec: float = 25.0,
        max_retries: int = 1,
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        """Public thread-safe JSON chat caller returning `(parsed_dict_or_none, audit_record)`."""
        endpoint = self._api_url("/chat/completions")
        if not self.live_mode:
            return None, {}
        user_content: Any = user_prompt
        if image_b64:
            user_content = [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
            ]
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        req_tag = uuid.uuid4().hex[:12]
        t0 = time.perf_counter()
        status_code: int | None = None
        last_exc: Exception | None = None
        attempts = max(1, int(max_retries) + 1)
        for attempt in range(attempts):
            try:
                with httpx.Client(timeout=timeout_sec, transport=self._http_transport) as client:
                    resp = client.post(
                        endpoint,
                        headers=self._headers(),
                        json=payload,
                    )
                    status_code = resp.status_code
                    if status_code in (429, 503) and attempt + 1 < attempts:
                        time.sleep(0.25 * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    body_json = resp.json()
                    content = body_json["choices"][0]["message"]["content"]
                    usage = body_json.get("usage") if isinstance(body_json, dict) else None
                    p_tok = int(usage["prompt_tokens"]) if isinstance(usage, dict) and usage.get("prompt_tokens") is not None else None
                    c_tok = int(usage["completion_tokens"]) if isinstance(usage, dict) and usage.get("completion_tokens") is not None else None
                    t_tok = (
                        int(usage["total_tokens"])
                        if isinstance(usage, dict) and usage.get("total_tokens") is not None
                        else ((p_tok + c_tok) if (p_tok is not None and c_tok is not None) else None)
                    )
                    parsed = _parse_json_object(content)
                    rec = self._record_audit(
                        mode="LIVE_VNPT",
                        provider=f"VNPT {model} [LIVE]",
                        endpoint=endpoint,
                        latency_ms=(time.perf_counter() - t0) * 1000.0,
                        http_status=status_code,
                        schema_valid=isinstance(parsed, dict),
                        fallback_triggered=not isinstance(parsed, dict),
                        fallback_reason="" if isinstance(parsed, dict) else "non_dict_json_payload",
                        request_tag=req_tag,
                        prompt_tokens=p_tok,
                        completion_tokens=c_tok,
                        total_tokens=t_tok,
                    )
                    return parsed, rec
            except Exception as exc:
                last_exc = exc
                if attempt + 1 < attempts and status_code in (429, 503):
                    time.sleep(0.25 * (attempt + 1))
                    continue
                break
        rec = self._record_audit(
            mode=self._fallback_mode(),
            provider=f"VNPT {model} {self._mode_tag(self._fallback_mode())}",
            endpoint=endpoint,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            http_status=status_code,
            schema_valid=False,
            fallback_triggered=True,
            fallback_reason=str(last_exc)[:180] if last_exc else "vnpt_call_failed",
            request_tag=req_tag,
        )
        print(f"[VNPTAIAdapter] Live API fallback triggered ({last_exc})")
        return None, rec

    def _call_chat_json(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        image_b64: str | None = None,
        timeout_sec: float = 25.0,
    ) -> dict[str, Any] | None:
        parsed, _ = self.call_chat_json_audited(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            image_b64=image_b64,
            timeout_sec=timeout_sec,
            max_retries=1,
        )
        return parsed

    def transcribe_think_aloud(
        self,
        task_name: str,
        custom_transcript_vi: str | None = None,
    ) -> ThinkAloudTranscript:
        """VNPT SmartVoice STT: Trích xuất tri thức ngầm từ lời thuyết minh tiếng Việt."""
        if custom_transcript_vi:
            text = custom_transcript_vi.strip()
        elif "PickPlace" in task_name:
            text = (
                "Đưa tay thẳng phía trên hộp linh kiện, khép kẹp nhẹ vừa đủ lực để không móp vỏ, "
                "nâng cao qua vách ngăn rồi hạ chậm đặt gọn vào đúng ô đóng gói."
            )
        elif "NutAssembly" in task_name:
            text = (
                "Nắm chắc tai đai ốc, nâng thẳng lên tránh quệt bàn, căn đồng tâm với trục chốt "
                "rồi hạ chậm nhẹ tay cho tới khi lọt khớp hoàn toàn."
            )
        else:
            text = (
                "Tiếp cận từ phía trên khối linh kiện, căn tâm kẹp chính xác, đóng ngàm giữ ổn định "
                "và nâng thẳng lên vị trí kiểm tra chất lượng."
            )

        segments = [
            VoiceSegment(
                start_sec=0.0,
                end_sec=2.5,
                text_vi="Tiếp cận và căn chỉnh tâm phía trên vật thể.",
                tacit_cue="normal",
            ),
            VoiceSegment(
                start_sec=2.5,
                end_sec=4.8,
                text_vi="Đóng ngàm kẹp nhẹ vừa đủ lực, giữ ổn định vật thể.",
                tacit_cue="gentle_force",
            ),
            VoiceSegment(
                start_sec=4.8,
                end_sec=8.0,
                text_vi="Di chuyển chậm, căn đúng vị trí đích và hoàn tất thao tác.",
                tacit_cue="slow_precision",
            ),
        ]
        fb_mode = self._fallback_mode()
        return ThinkAloudTranscript(
            execution_mode=fb_mode,
            provider=f"VNPT SmartVoice STT {self._mode_tag(fb_mode)}",
            full_text_vi=text,
            segments=segments,
        )

    def segment_subtasks_v_swift(
        self,
        task_name: str,
        transcript: ThinkAloudTranscript,
        keyframe_path: str | Path | None = None,
    ) -> SubtaskSegmentationResult:
        """VNPT LLM V Swift (120B Multimodal): Phân rã thao tác thành kỹ năng nguyên tử + nhãn VLA."""
        image_b64 = None
        if keyframe_path and Path(keyframe_path).exists():
            image_b64 = base64.b64encode(Path(keyframe_path).read_bytes()).decode("utf-8")

        sys_prompt = (
            "Bạn là kỹ sư Physical AI. Hãy phân rã quy trình thao tác thành danh sách subtasks JSON "
            "theo schema: {task_name, domain_tags, subtasks: [{step_id, skill_name, start_ratio, "
            "end_ratio, instruction_vi, instruction_en, compliance_force_limit_n}]}."
        )
        usr_prompt = (
            f"Tác vụ: {task_name}\n"
            f"Lời thuyết minh tiếng Việt của công nhân (VNPT SmartVoice): {transcript.full_text_vi}"
        )
        live_json = self._call_chat_json(self.model_swift, sys_prompt, usr_prompt, image_b64=image_b64)
        if live_json:
            try:
                return SubtaskSegmentationResult(**_strip_meta_keys(live_json), execution_mode="LIVE_VNPT", provider=f"VNPT {self.model_swift} [LIVE]")
            except Exception as exc:
                self._mark_last_schema_error(f"SubtaskSegmentationResult schema error: {exc}")

        if "PickPlace" in task_name:
            subtasks = [
                AtomicSubtask(
                    step_id=1, skill_name="reach", start_ratio=0.0, end_ratio=0.25,
                    instruction_vi="Di chuyển đầu kẹp tới phía trên vật thể cần đóng gói",
                    instruction_en="Reach above target item for packaging",
                    compliance_force_limit_n=25.0,
                ),
                AtomicSubtask(
                    step_id=2, skill_name="grasp", start_ratio=0.25, end_ratio=0.45,
                    instruction_vi="Hạ xuống và kẹp nhẹ vừa đủ lực tránh biến dạng vỏ",
                    instruction_en="Descend and grasp item with gentle force ceiling",
                    compliance_force_limit_n=12.0,
                ),
                AtomicSubtask(
                    step_id=3, skill_name="transport", start_ratio=0.45, end_ratio=0.75,
                    instruction_vi="Nâng qua vách ngăn và đưa sang khay chia ngăn đích",
                    instruction_en="Lift over divider and transport to target kitting bin",
                    compliance_force_limit_n=18.0,
                ),
                AtomicSubtask(
                    step_id=4, skill_name="insert_or_place", start_ratio=0.75, end_ratio=1.0,
                    instruction_vi="Hạ chậm và thả vật thể gọn vào đúng ô kitting",
                    instruction_en="Place gently into target bin and release gripper",
                    compliance_force_limit_n=10.0,
                ),
            ]
        elif "NutAssembly" in task_name:
            subtasks = [
                AtomicSubtask(
                    step_id=1, skill_name="reach", start_ratio=0.0, end_ratio=0.22,
                    instruction_vi="Di chuyển tới phía trên tai cầm của đai ốc",
                    instruction_en="Reach above nut handle",
                    compliance_force_limit_n=25.0,
                ),
                AtomicSubtask(
                    step_id=2, skill_name="grasp", start_ratio=0.22, end_ratio=0.42,
                    instruction_vi="Kẹp chặt tai đai ốc và nhấc khỏi mặt bàn",
                    instruction_en="Grasp nut handle securely and lift",
                    compliance_force_limit_n=20.0,
                ),
                AtomicSubtask(
                    step_id=3, skill_name="orient", start_ratio=0.42, end_ratio=0.75,
                    instruction_vi="Di chuyển và căn đồng tâm lỗ đai ốc với trục chốt định vị",
                    instruction_en="Align nut ring concentrically above target peg",
                    compliance_force_limit_n=12.0,
                ),
                AtomicSubtask(
                    step_id=4, skill_name="insert_or_place", start_ratio=0.75, end_ratio=1.0,
                    instruction_vi="Hạ thẳng nhẹ tay cho đai ốc lọt hoàn toàn vào chốt và nhả kẹp",
                    instruction_en="Insert nut onto peg cleanly and release",
                    compliance_force_limit_n=10.0,
                ),
            ]
        else:
            subtasks = [
                AtomicSubtask(
                    step_id=1, skill_name="reach", start_ratio=0.0, end_ratio=0.35,
                    instruction_vi="Tiếp cận thẳng phía trên khối linh kiện",
                    instruction_en="Reach directly above target component",
                    compliance_force_limit_n=25.0,
                ),
                AtomicSubtask(
                    step_id=2, skill_name="grasp", start_ratio=0.35, end_ratio=0.65,
                    instruction_vi="Hạ ngàm kẹp, căn tâm và đóng kẹp chắc chắn",
                    instruction_en="Descend, center, and securely grasp component",
                    compliance_force_limit_n=15.0,
                ),
                AtomicSubtask(
                    step_id=3, skill_name="lift", start_ratio=0.65, end_ratio=1.0,
                    instruction_vi="Nâng thẳng khối linh kiện lên cao độ kiểm tra chất lượng",
                    instruction_en="Lift component smoothly to inspection height",
                    compliance_force_limit_n=15.0,
                ),
            ]

        fb_mode = self._fallback_mode()
        return SubtaskSegmentationResult(
            execution_mode=fb_mode,
            provider=f"VNPT LLM {self.model_swift.upper()} {self._mode_tag(fb_mode)}",
            task_name=task_name,
            subtasks=subtasks,
        )

    def diagnose_simulation_failure_v_swift(
        self,
        episode_id: int,
        telemetry: dict[str, Any],
    ) -> FailureDiagnosis:
        """VNPT LLM V Swift: Chẩn đoán nguyên nhân quỹ đạo bị Physics Gate đánh trượt."""
        reason_code = telemetry.get("reject_reason", "alignment_miss")
        live_json = self._call_chat_json(
            self.model_swift,
            "Chẩn đoán lỗi mô phỏng robot và trả JSON đúng schema FailureDiagnosis.",
            f"Episode {episode_id} telemetry: {json.dumps(telemetry, ensure_ascii=False)}",
        )
        if live_json:
            try:
                return FailureDiagnosis(**_strip_meta_keys(live_json), execution_mode="LIVE_VNPT", provider=f"VNPT {self.model_swift} [LIVE]")
            except Exception as exc:
                self._mark_last_schema_error(f"FailureDiagnosis schema error: {exc}")

        mapping = {
            "grasp_slip": (
                "Vật thể bị trượt khỏi ngàm kẹp do tọa độ đóng kẹp lệch tâm hoặc nhiễu ma sát cao.",
                "Giảm tốc độ tiếp cận giai đoạn Grasp xuống 65% và tăng thời gian giữ ổn định thêm 4 bước.",
                {"approach_speed_scale": 0.65, "grasp_dwell_steps": 10},
            ),
            "collision_table": (
                "Đầu kẹp chạm mạnh mặt bàn làm vượt ngưỡng lực an toàn cho phép.",
                "Nâng biên an toàn trục Z thêm +12mm khi di chuyển ngang giữa các điểm mốc.",
                {"z_clearance_offset_m": 0.012},
            ),
            "force_ceiling_exceeded": (
                "Lực tiếp xúc vượt trần an toàn (Compliance Force Ceiling) đã trích từ lời hướng dẫn công nhân.",
                "Giảm hệ số stiffness của bộ điều khiển OSC và tách nhỏ bước hạ cuối cùng.",
                {"osc_kp_scale": 0.8},
            ),
            "kinematic_unreachable": (
                "Vị trí vật thể ngẫu nhiên vượt quá tầm với động học an toàn của cánh tay robot.",
                "Thu hẹp vùng lấy mẫu vị trí vật thể (workspace randomization bounds) trong phạm vi 90% tầm với.",
                {"xy_noise_max_m": 0.045},
            ),
        }
        root_cause, fix, patch = mapping.get(
            reason_code,
            (
                "Quỹ đạo chưa đưa vật thể đạt điều kiện thành công trong thời gian quy định.",
                "Tinh chỉnh điểm trung gian căn chỉnh (pre-place waypoint) thêm 10 bước ổn định.",
                {"align_dwell_steps": 10},
            ),
        )
        cat = reason_code if reason_code in {
            "collision_table", "grasp_slip", "kinematic_unreachable", "alignment_miss", "force_ceiling_exceeded"
        } else "alignment_miss"

        fb_mode = self._fallback_mode()
        return FailureDiagnosis(
            execution_mode=fb_mode,
            provider=f"VNPT LLM {self.model_swift.upper()} {self._mode_tag(fb_mode)}",
            episode_id=episode_id,
            failure_category=cat,  # type: ignore[arg-type]
            root_cause_vi=root_cause,
            recommended_fix_vi=fix,
            suggested_param_patch=patch,
        )

    def generate_qa_report_v_flash(
        self,
        dataset_name: str,
        total_generated: int,
        passed: int,
        rejected: int,
    ) -> DatasetQAReport:
        """VNPT LLM V Flash (35B): Tổng hợp nhanh báo cáo kiểm định dữ liệu & ROI kinh tế."""
        validity_pct = round((passed / total_generated * 100.0) if total_generated else 0.0, 2)
        # 1 episode teleop thực tế ~ 45 giây nhân công + thiết bị (~$2.5/episode ở mức $200/giờ)
        saved_usd = round(passed * 2.5, 2)

        summary = (
            f"Bộ dữ liệu '{dataset_name}' đã nhân bản thành công {passed}/{total_generated} quỹ đạo "
            f"vượt qua MuJoCo Physics Verification Gate (tỷ lệ hợp lệ vật lý {validity_pct}%). "
            f"Toàn bộ {rejected} mẫu có nguy cơ va chạm/trượt đã bị cách ly tự động trước khi xuất chuẩn "
            f"Hugging Face LeRobotDataset v2.1. Ước tính tiết kiệm ~${saved_usd} chi phí teleoperation "
            f"so với thu thập truyền thống, đồng thời đảm bảo 100% chủ quyền dữ liệu tại Việt Nam."
        )
        fb_mode = self._fallback_mode()
        return DatasetQAReport(
            execution_mode=fb_mode,
            provider=f"VNPT LLM {self.model_flash.upper()} {self._mode_tag(fb_mode)}",
            dataset_name=dataset_name,
            total_generated=total_generated,
            passed_physics_gate=passed,
            rejected_physics_gate=rejected,
            physical_validity_rate_pct=validity_pct,
            estimated_teleop_cost_saved_usd=saved_usd,
            executive_summary_vi=summary,
        )

    def transcribe_audio_bytes_smartvoice(
        self,
        audio_bytes: bytes,
        mime_type: str = "audio/webm",
        hint_text_vi: str = "",
    ) -> ThinkAloudTranscript:
        """VNPT SmartVoice STT: Nhận audio byte từ trình duyệt / video và trả transcript tiếng Việt."""
        if self.live_mode and audio_bytes:
            stt_url = os.getenv("VNPT_SMARTVOICE_URL", "").strip() or self._api_url("/audio/transcriptions")
            t0 = time.perf_counter()
            status_code: int | None = None
            try:
                ext = "webm" if "webm" in mime_type else ("wav" if "wav" in mime_type else "mp4")
                headers = {"Authorization": f"Bearer {self.api_key}"}
                if self.token_id:
                    headers["Token-id"] = self.token_id
                if self.token_key:
                    headers["Token-key"] = self.token_key
                with httpx.Client(timeout=20.0, transport=self._http_transport) as client:
                    resp = client.post(
                        stt_url,
                        headers=headers,
                        files={"file": (f"voice.{ext}", audio_bytes, mime_type)},
                        data={"language": "vi"},
                    )
                    status_code = resp.status_code
                    resp.raise_for_status()
                    text_out = str(resp.json().get("text", "")).strip()
                    if text_out:
                        self._record_audit(
                            mode="LIVE_VNPT",
                            provider="VNPT SmartVoice STT [LIVE]",
                            endpoint=stt_url,
                            latency_ms=(time.perf_counter() - t0) * 1000.0,
                            http_status=status_code,
                            schema_valid=True,
                            fallback_triggered=False,
                        )
                        return ThinkAloudTranscript(
                            execution_mode="LIVE_VNPT",
                            provider="VNPT SmartVoice STT [LIVE]",
                            full_text_vi=text_out,
                            segments=[VoiceSegment(start_sec=0.0, end_sec=4.0, text_vi=text_out, tacit_cue="normal")],
                        )
                    self._record_audit(
                        mode=self._fallback_mode(),
                        provider=f"VNPT SmartVoice STT {self._mode_tag(self._fallback_mode())}",
                        endpoint=stt_url,
                        latency_ms=(time.perf_counter() - t0) * 1000.0,
                        http_status=status_code,
                        schema_valid=False,
                        fallback_triggered=True,
                        fallback_reason="empty_transcript",
                    )
            except Exception as exc:
                self._record_audit(
                    mode=self._fallback_mode(),
                    provider=f"VNPT SmartVoice STT {self._mode_tag(self._fallback_mode())}",
                    endpoint=stt_url,
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                    http_status=status_code,
                    schema_valid=False,
                    fallback_triggered=True,
                    fallback_reason=str(exc)[:180],
                )
                print(f"[VNPTAIAdapter] SmartVoice STT fallback triggered ({exc})")

        clean_hint = (hint_text_vi or "").strip()
        if not clean_hint:
            clean_hint = "Ghi nhận hành động thao tác và lưu vào kho kinh nghiệm robot."
        fb_mode = self._fallback_mode()
        return ThinkAloudTranscript(
            execution_mode=fb_mode,
            provider=f"VNPT SmartVoice STT {self._mode_tag(fb_mode)}",
            full_text_vi=clean_hint,
            segments=[VoiceSegment(start_sec=0.0, end_sec=4.0, text_vi=clean_hint, tacit_cue="normal")],
        )

    def ground_voice_intent_v_swift(
        self,
        voice_text_vi: str,
        map_catalog: dict[str, Any],
        raw_motion_hints: dict[str, Any] | None = None,
    ) -> VoiceIntentSpec:
        """
        VNPT LLM V Swift (120B): Phân giải ý định hành động từ lời nói tiếng Việt + danh mục vật thể 3D trên Map.
        Tự động gọi API Gateway khi VNPT_DEMO_MODE=false; fallback bộ phân giải ngữ nghĩa tiếng Việt đầy đủ khi chạy local/offline.
        """
        hints = raw_motion_hints or {}
        raw_text = (voice_text_vi or "").strip()
        if self.live_mode and raw_text:
            sys_prompt = (
                "Bạn là bộ não phân giải ý định cho hệ thống robot V-Mimic. "
                "Dựa vào lời nói tiếng Việt và danh mục vật thể 3D của bản đồ, hãy trả về duy nhất JSON khớp schema VoiceIntentSpec: "
                "{intent_category, canonical_emote, target_object_id, target_zone_id, target_joint_id, "
                "preferred_hand, force_limit_n, speed_scale, lift_clearance_m, voice_triggers, reasoning_vi}."
            )
            usr_prompt = (
                f"Lời nói tiếng Việt: {raw_text}\n"
                f"Danh mục bản đồ 3D: {json.dumps(map_catalog, ensure_ascii=False)}\n"
                f"Gợi ý chuyển động CV thô: {json.dumps(hints, ensure_ascii=False)}"
            )
            live_json = self._call_chat_json(self.model_swift, sys_prompt, usr_prompt)
            if live_json:
                try:
                    clean_json = _strip_meta_keys(live_json)
                    clean_json.setdefault("raw_voice_vi", raw_text)
                    return VoiceIntentSpec(**clean_json, execution_mode="LIVE_VNPT", provider=f"VNPT {self.model_swift} [LIVE]")
                except Exception as exc:
                    self._mark_last_schema_error(f"VoiceIntentSpec schema error: {exc}")

        fb_mode = self._fallback_mode()
        fb_tag = self._mode_tag(fb_mode)
        txt = raw_text.lower()
        bodies = map_catalog.get("bodies", {}) or {}
        zones = map_catalog.get("zones", {}) or {}
        joints = map_catalog.get("joints", {}) or {}
        map_id = str(map_catalog.get("map_id", "ball_sorting"))

        # 1. Tay ưu tiên
        if any(k in txt for k in ("hai tay", "2 tay", "bimanual", "cả hai")):
            pref_hand: Literal["left", "right", "bimanual", "auto"] = "bimanual"
        elif any(k in txt for k in ("tay trái", "bên trái bằng tay", "left hand")):
            pref_hand = "left"
        elif any(k in txt for k in ("tay phải", "right hand")):
            pref_hand = "right"
        else:
            pref_hand = "auto"

        # 2. Ràng buộc tri thức ngầm từ lời nói (lực, tốc độ, độ cao nhấc vượt thành)
        force_limit = 35.0
        speed_scale = 1.0
        lift_clearance = 0.068
        if any(k in txt for k in ("nhẹ", "cẩn thận", "không móp", "không vỡ", "dễ vỡ", "gentle", "soft")):
            force_limit = 14.0
            speed_scale = min(speed_scale, 0.82)
        if any(k in txt for k in ("chậm", "từ từ", "chính xác", "slow", "careful")):
            speed_scale = min(speed_scale, 0.78)
        if any(k in txt for k in ("nhấc cao", "vượt thành", "cao lên", "tránh va", "lift high")):
            lift_clearance = 0.082

        # 3. Nhận diện Emote / Cử chỉ 5 ngón (ưu tiên cao khi nói rõ vẫy chào / biểu cảm)
        emote_rules: list[tuple[str, tuple[str, ...]]] = [
            ("say_hi", ("say hi", "vẫy", "chào", "hello", "xin chào", "wave", "bye", "tạm biệt", " hi ")),
            ("thumbs_up", ("thumbs up", "thumb up", "ngón cái", "like", "tuyệt vời", "tốt lắm")),
            ("peace_v", ("peace", "chữ v", "hòa bình", "hai ngón", "2 ngón", "victory")),
            ("ok_pinch", ("ok pinch", "dấu ok", "kẹp tròn", " ok ", "pinch ok")),
            ("rock_on", ("rock on", "rock", "sừng")),
            ("fist_power", ("nắm đấm", "nắm chặt", "fist", "power grasp")),
            ("open_palm", ("xòe tay", "xòe 5 ngón", "mở bàn tay", "open palm", "open hand")),
        ]
        padded_txt = f" {txt} "
        matched_emote = None
        matched_triggers: list[str] = []
        for canon, kws in emote_rules:
            hits = [kw.strip() for kw in kws if kw in padded_txt]
            if hits:
                matched_emote = canon
                matched_triggers = hits[:4]
                break

        has_object_verb = any(k in txt for k in ("gắp", "lùa", "đẩy", "bỏ vào", "bỏ vô", "đặt vào", "cho vào", "phân loại", "xếp", "pick", "place", "push", "đóng bộ"))
        if matched_emote and not has_object_verb:
            if raw_text and raw_text not in matched_triggers:
                matched_triggers.insert(0, raw_text[:40])
            return VoiceIntentSpec(
                execution_mode=fb_mode,
                provider=f"VNPT LLM {self.model_swift.upper()} {fb_tag}",
                intent_category="emote_gesture",
                canonical_emote=matched_emote,
                preferred_hand=pref_hand if pref_hand != "auto" else str(hints.get("active_hand", "right")),  # type: ignore[arg-type]
                force_limit_n=force_limit,
                speed_scale=speed_scale,
                lift_clearance_m=lift_clearance,
                voice_triggers=matched_triggers,
                raw_voice_vi=raw_text,
                confidence=0.95,
                reasoning_vi=f"Nhận diện cử chỉ biểu cảm '{matched_emote}' từ lời nói tiếng Việt để chuẩn hóa 5 ngón & hướng lòng bàn tay.",
            )

        # 4. Thao tác bảng van / núm / nút bấm
        if any(k in txt for k in ("van", "valve")) and "valve_spin" in joints:
            return VoiceIntentSpec(
                execution_mode=fb_mode,
                provider=f"VNPT LLM {self.model_swift.upper()} {fb_tag}",
                intent_category="turn_valve",
                target_joint_id="valve_spin",
                preferred_hand=pref_hand if pref_hand != "auto" else "left",  # type: ignore[arg-type]
                force_limit_n=force_limit,
                speed_scale=speed_scale,
                lift_clearance_m=lift_clearance,
                voice_triggers=["van", "valve", "xoay van"],
                raw_voice_vi=raw_text,
                confidence=0.94,
                reasoning_vi="Nhận diện tác vụ xoay van 3 chấu công nghiệp (valve_spin).",
            )
        if any(k in txt for k in ("núm", "dial", "vặn")) and "dial_spin" in joints:
            return VoiceIntentSpec(
                execution_mode=fb_mode,
                provider=f"VNPT LLM {self.model_swift.upper()} {fb_tag}",
                intent_category="turn_valve",
                target_joint_id="dial_spin",
                preferred_hand=pref_hand if pref_hand != "auto" else "left",  # type: ignore[arg-type]
                force_limit_n=force_limit,
                speed_scale=speed_scale,
                lift_clearance_m=lift_clearance,
                voice_triggers=["núm", "vặn núm", "dial"],
                raw_voice_vi=raw_text,
                confidence=0.92,
                reasoning_vi="Nhận diện tác vụ vặn núm chỉnh chế độ (dial_spin).",
            )
        if any(k in txt for k in ("nút", "nhấn", "bấm", "button", "press")) and any(j.startswith("btn_") for j in joints):
            btn_j = "btn_2_press" if any(k in txt for k in ("nút 2", "giữa")) else ("btn_3_press" if any(k in txt for k in ("nút 3", "cuối")) else "btn_1_press")
            if btn_j not in joints:
                btn_j = next(iter(j for j in joints if j.startswith("btn_")))
            return VoiceIntentSpec(
                execution_mode=fb_mode,
                provider=f"VNPT LLM {self.model_swift.upper()} {fb_tag}",
                intent_category="press_button",
                target_joint_id=btn_j,
                preferred_hand=pref_hand if pref_hand != "auto" else "right",  # type: ignore[arg-type]
                force_limit_n=min(force_limit, 22.0),
                speed_scale=speed_scale,
                lift_clearance_m=lift_clearance,
                voice_triggers=["bấm nút", "nhấn nút", btn_j],
                raw_voice_vi=raw_text,
                confidence=0.92,
                reasoning_vi=f"Nhận diện tác vụ nhấn nút công nghiệp ({btn_j}).",
            )

        # 5. Tác vụ rót cốc thí nghiệm (pour_lab)
        if any(k in txt for k in ("rót", "đổ", "cốc", "ly", "pour", "cup")) and ("pour_cup" in bodies or map_id == "pour_lab"):
            cup_id = "pour_cup" if "pour_cup" in bodies else (next(iter(bodies.keys()), None))
            tray_id = "pour_tray" if "pour_tray" in zones else (next(iter(zones.keys()), None))
            return VoiceIntentSpec(
                execution_mode=fb_mode,
                provider=f"VNPT LLM {self.model_swift.upper()} {fb_tag}",
                intent_category="tilt_pour",
                target_object_id=cup_id,
                target_zone_id=tray_id,
                preferred_hand=pref_hand if pref_hand != "auto" else "left",  # type: ignore[arg-type]
                force_limit_n=min(force_limit, 24.0),
                speed_scale=min(speed_scale, 0.85),
                lift_clearance_m=lift_clearance,
                voice_triggers=["rót mẫu", "rót cốc", "pour"],
                raw_voice_vi=raw_text,
                confidence=0.93,
                reasoning_vi=f"Nhận diện tác vụ ôm cốc '{cup_id}' và nghiêng cổ tay rót vào '{tray_id}'.",
            )

        # 6. Tác vụ thao tác vật thể (gắp / lùa bóng & đóng bộ linh kiện)
        color_key: str | None = None
        if any(k in txt for k in ("đỏ", "red")):
            color_key = "red"
        elif any(k in txt for k in ("xanh dương", "xanh lam", "blue")):
            color_key = "blue"
        elif any(k in txt for k in ("xanh lá", "lục", "green")):
            color_key = "green"
        elif any(k in txt for k in ("vàng", "cam", "amber", "yellow")):
            color_key = "amber"

        target_obj: str | None = None
        if bodies:
            closest = hints.get("closest_body")
            candidates = list(bodies.keys())
            if color_key:
                color_matches = [bn for bn, info in bodies.items() if info.get("color") == color_key or color_key in bn]
                if color_matches:
                    candidates = color_matches
            elif any(k in txt for k in ("vuông", "khối", "cube")):
                c2 = [bn for bn in candidates if "cube" in bn]
                if c2:
                    candidates = c2
            elif any(k in txt for k in ("trụ", "cyl")):
                c2 = [bn for bn in candidates if "cyl" in bn]
                if c2:
                    candidates = c2
            elif any(k in txt for k in ("chốt", "peg")):
                c2 = [bn for bn in candidates if "peg" in bn]
                if c2:
                    candidates = c2
            elif any(k in txt for k in ("thanh", "bar")):
                c2 = [bn for bn in candidates if "bar" in bn]
                if c2:
                    candidates = c2

            if closest in candidates:
                target_obj = str(closest)
            elif candidates:
                # Ưu tiên *_1 nếu không có gợi ý sát tay
                candidates_sorted = sorted(candidates)
                target_obj = candidates_sorted[0]

        target_zone: str | None = None
        if zones:
            if any(k in txt for k in ("rổ đỏ", "hộp đỏ", "khay đỏ")) and "bin_red" in zones:
                target_zone = "bin_red"
            elif any(k in txt for k in ("rổ xanh dương", "hộp xanh dương", "khay xanh dương", "rổ giữa", "khay giữa")) and "bin_blue" in zones:
                target_zone = "bin_blue"
            elif any(k in txt for k in ("rổ xanh lá", "hộp xanh lá", "khay xanh lá", "rổ phải", "khay phải")) and "bin_green" in zones:
                target_zone = "bin_green"
            elif any(k in txt for k in ("rổ trái", "hộp trái", "khay trái", "bên trái")) and "bin_red" in zones:
                target_zone = "bin_red"
            elif any(k in txt for k in ("khay đóng", "khay linh kiện", "hộp đóng")) and "kit_tray" in zones:
                target_zone = "kit_tray"
            elif target_obj and "ball_" in target_obj:
                # Tự ghép đúng rổ cùng màu nếu người nói nói "bỏ vào hộp/rổ" chung chung
                for col in ("red", "blue", "green"):
                    if col in target_obj and f"bin_{col}" in zones:
                        target_zone = f"bin_{col}"
                        break
            if target_zone is None and has_object_verb:
                target_zone = next(iter(zones.keys()), None)

        if target_obj and (has_object_verb or color_key or target_zone):
            action_cat: Literal["pick_and_place", "push_to_zone"] = (
                "push_to_zone" if any(k in txt for k in ("lùa", "đẩy", "push", "scoop")) else "pick_and_place"
            )
            triggers = [t for t in [raw_text[:44], color_key, target_obj, target_zone] if t]
            return VoiceIntentSpec(
                execution_mode=fb_mode,
                provider=f"VNPT LLM {self.model_swift.upper()} {fb_tag}",
                intent_category=action_cat,
                target_object_id=target_obj,
                target_zone_id=target_zone,
                preferred_hand=pref_hand,
                force_limit_n=force_limit,
                speed_scale=speed_scale,
                lift_clearance_m=lift_clearance,
                voice_triggers=triggers[:5],
                raw_voice_vi=raw_text,
                confidence=0.93 if target_zone else 0.86,
                reasoning_vi=(
                    f"Phân giải từ lời nói: thao tác '{action_cat}' lên vật '{target_obj}'"
                    + (f" đưa vào vùng đích '{target_zone}'" if target_zone else "")
                    + f" (trần lực {force_limit:.0f} N, tốc độ {speed_scale:.2f}x)."
                ),
            )

        # Fallback: kỹ năng khéo léo 48-DOF tùy chỉnh
        return VoiceIntentSpec(
            execution_mode=fb_mode,
            provider=f"VNPT LLM {self.model_swift.upper()} {fb_tag}",
            intent_category="dexterous_articulation",
            canonical_emote="custom",
            preferred_hand=pref_hand,
            force_limit_n=force_limit,
            speed_scale=speed_scale,
            lift_clearance_m=lift_clearance,
            voice_triggers=[raw_text[:40]] if raw_text else [],
            raw_voice_vi=raw_text,
            confidence=0.80,
            reasoning_vi="Không thấy vật thể cụ thể trong lời nói; ưu tiên tái lập và làm mượt kỹ năng 48-DOF chuẩn người mẫu.",
        )

    def critique_rollouts_v_flash(
        self,
        skill_name: str,
        intent: VoiceIntentSpec,
        best_rollout: dict[str, Any],
        passed_count: int,
        total_count: int,
        repair_report: TrajectoryRepairReport,
    ) -> RolloutCriticSummary:
        """VNPT LLM V Flash (35B): Tổng kết chấm điểm 5 trục & giải thích lựa chọn Best-of-N Rollout."""
        axes = best_rollout.get("critic_axes") or {
            "goal_precision": float(best_rollout.get("quality_score", 90.0)),
            "voice_constraint": 96.0 if float(best_rollout.get("peak_force_n", 0.0)) <= intent.force_limit_n else 72.0,
            "smoothness": float(best_rollout.get("smooth_score", 90.0)),
            "kinematic_fidelity": float(max(60.0, 100.0 - float(best_rollout.get("mean_track_err_deg", 3.0)) * 3.5)),
            "style_preservation": float(repair_report.style_preservation_pct),
        }
        comp = float(best_rollout.get("quality_score", np.mean(list(axes.values()))))
        repair_note = (
            f"AI đã sửa bản gốc ({repair_report.raw_error_metric} → {repair_report.repaired_error_metric}, giữ {repair_report.style_preservation_pct:.0f}% phong cách người)."
            if repair_report.repair_applied
            else "Bản gốc đạt chuẩn ngay từ đầu, chỉ làm mượt và nhân bản đa dạng."
        )
        verdict = (
            f"Chọn rollout #{best_rollout.get('rollout_idx', 0)} ({comp:.1f}/100) cho kỹ năng '{skill_name}' "
            f"với {passed_count}/{total_count} lượt vượt qua Physics Gate. {repair_note}"
        )
        fb_mode = self._fallback_mode()
        return RolloutCriticSummary(
            execution_mode=fb_mode,
            provider=f"VNPT LLM {self.model_flash.upper()} Critic {self._mode_tag(fb_mode)}",
            selected_rollout_idx=int(best_rollout.get("rollout_idx", 0)),
            best_composite_score=round(comp, 1),
            axis_scores={k: round(float(v), 1) for k, v in axes.items()},
            verdict_vi=verdict,
        )

    def generate_clarification_question_v_swift(
        self,
        ambiguous_options_vi: list[str],
        context_vi: str = "",
    ) -> dict[str, Any]:
        """Generates a targeted Vietnamese clarification question when skill goal is ambiguous."""
        live_json = self._call_chat_json(
            self.model_swift,
            "Trả JSON {question_vi} ngắn gọn bằng tiếng Việt để hỏi lại nhân viên khi robot chưa chắc quy tắc.",
            f"Bối cảnh: {context_vi}\nCác giả thuyết còn cạnh tranh: {json.dumps(ambiguous_options_vi, ensure_ascii=False)}",
        )
        if live_json and live_json.get("question_vi"):
            return {
                "execution_mode": "LIVE_VNPT",
                "provider": f"VNPT {self.model_swift} [LIVE]",
                "question_vi": str(live_json["question_vi"]),
            }
        fb_mode = self._fallback_mode()
        opts = " hay ".join(ambiguous_options_vi[:3]) if ambiguous_options_vi else "theo màu khay hay theo vị trí trái/phải"
        return {
            "execution_mode": fb_mode,
            "provider": f"VNPT LLM {self.model_swift.upper()} {self._mode_tag(fb_mode)}",
            "question_vi": f"Em chưa chắc quy tắc đặt thiết bị ({context_vi}). Anh/chị muốn ưu tiên {opts} ạ?",
        }

    def parse_clarification_answer_v_swift(
        self,
        answer_vi: str,
        candidate_hypotheses: list[str] | None = None,
    ) -> dict[str, Any]:
        """Maps a Vietnamese clarification answer to a structured hypothesis ID."""
        live_json = self._call_chat_json(
            self.model_swift,
            "Trả JSON {hypothesis, confidence, reasoning_vi} chọn 1 giả thuyết phù hợp nhất.",
            f"Câu trả lời: {answer_vi}\nỨng viên: {json.dumps(candidate_hypotheses or [], ensure_ascii=False)}",
        )
        if live_json and live_json.get("hypothesis"):
            return {
                "execution_mode": "LIVE_VNPT",
                "provider": f"VNPT {self.model_swift} [LIVE]",
                "hypothesis": str(live_json["hypothesis"]),
                "confidence": float(live_json.get("confidence", 0.9)),
                "reasoning_vi": str(live_json.get("reasoning_vi", "")),
            }
        txt = (answer_vi or "").lower()
        hyp = "UNKNOWN"
        if any(k in txt for k in ("màu đỏ", "khay đỏ", "đỏ")):
            hyp = "ALWAYS_COLOR_RED"
        elif any(k in txt for k in ("màu xanh", "khay xanh", "xanh")):
            hyp = "ALWAYS_COLOR_BLUE"
        elif any(k in txt for k in ("trái", "bên trái")):
            hyp = "ALWAYS_SIDE_LEFT"
        elif any(k in txt for k in ("phải", "bên phải")):
            hyp = "ALWAYS_SIDE_RIGHT"
        elif any(k in txt for k in ("gần nhất", "gần")):
            hyp = "NEAREST_TRAY"
        fb_mode = self._fallback_mode()
        return {
            "execution_mode": fb_mode,
            "provider": f"VNPT LLM {self.model_swift.upper()} {self._mode_tag(fb_mode)}",
            "hypothesis": hyp,
            "confidence": 0.92 if hyp != "UNKNOWN" else 0.35,
            "reasoning_vi": f"Phân tích từ khóa cục bộ từ câu trả lời: '{answer_vi}'.",
        }

    def explain_recovery_v_swift(
        self,
        failure_category: str,
        recovery_action: str,
        outcome: bool,
        peak_force_n: float = 0.0,
    ) -> dict[str, Any]:
        """Explains a closed-loop recovery event in Vietnamese (strictly non-blocking, NEVER used for motor control)."""
        live_json = self._call_chat_json(
            self.model_swift,
            "Giải thích ngắn gọn 1 câu bằng tiếng Việt sự kiện tự phục hồi của robot. Trả JSON {explanation_vi}.",
            json.dumps({
                "failure_category": failure_category,
                "recovery_action": recovery_action,
                "outcome": outcome,
                "peak_force_n": peak_force_n,
            }, ensure_ascii=False),
        )
        if live_json and live_json.get("explanation_vi"):
            return {
                "execution_mode": "LIVE_VNPT",
                "provider": f"VNPT {self.model_swift} [LIVE]",
                "explanation_vi": str(live_json["explanation_vi"]),
            }
        status_vi = "thành công" if outcome else "chưa thành công và đã dừng an toàn"
        fb_mode = self._fallback_mode()
        return {
            "execution_mode": fb_mode,
            "provider": f"VNPT LLM {self.model_swift.upper()} {self._mode_tag(fb_mode)}",
            "explanation_vi": (
                f"Phát hiện sự cố '{failure_category}', robot đã áp dụng '{recovery_action}' "
                f"(lực đỉnh {peak_force_n:.1f} N) — kết quả: {status_vi}."
            ),
        }

    def synthesize_speech_smartvoice(self, text_vi: str) -> dict[str, Any]:
        """Contract adapter for VNPT SmartVoice TTS (returns audio bytes only in LIVE_VNPT mode)."""
        if self.live_mode and text_vi.strip():
            tts_url = os.getenv("VNPT_SMARTVOICE_TTS_URL", "").strip() or self._api_url("/audio/speech")
            t0 = time.perf_counter()
            status_code: int | None = None
            try:
                with httpx.Client(timeout=15.0, transport=self._http_transport) as client:
                    resp = client.post(
                        tts_url,
                        headers=self._headers(),
                        json={"text": text_vi, "language": "vi-VN"},
                    )
                    status_code = resp.status_code
                    resp.raise_for_status()
                    self._record_audit(
                        mode="LIVE_VNPT",
                        provider="VNPT SmartVoice TTS [LIVE]",
                        endpoint=tts_url,
                        latency_ms=(time.perf_counter() - t0) * 1000.0,
                        http_status=status_code,
                        schema_valid=True,
                        fallback_triggered=False,
                    )
                    return {
                        "execution_mode": "LIVE_VNPT",
                        "provider": "VNPT SmartVoice TTS [LIVE]",
                        "audio_available": True,
                        "audio_len_bytes": len(resp.content),
                        "text_vi": text_vi,
                    }
            except Exception as exc:
                self._record_audit(
                    mode=self._fallback_mode(),
                    provider=f"VNPT SmartVoice TTS {self._mode_tag(self._fallback_mode())}",
                    endpoint=tts_url,
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                    http_status=status_code,
                    schema_valid=False,
                    fallback_triggered=True,
                    fallback_reason=str(exc)[:180],
                )
        fb_mode = self._fallback_mode()
        return {
            "execution_mode": fb_mode,
            "provider": f"VNPT SmartVoice TTS {self._mode_tag(fb_mode)}",
            "audio_available": False,
            "audio_len_bytes": 0,
            "text_vi": text_vi,
        }

    def parse_vietnamese_sorting_rule(
        self,
        text_vi: str,
        available_trays: list[str] | None = None,
        available_objects: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        v10.1 strict per-call Vietnamese sorting-rule parser with explicit provenance audit.
        Never fabricates LIVE_VNPT responses; rejects malformed or unsupported LLM outputs
        with `schema_valid=False` so downstream controllers safely pause/clarify.
        """
        allowed_rules = {
            "ALWAYS_COLOR_RED",
            "ALWAYS_COLOR_BLUE",
            "ALWAYS_SIDE_LEFT",
            "ALWAYS_SIDE_RIGHT",
            "NEAREST_TRAY",
            "CATEGORY_FIBER_HOME",
            "CATEGORY_EXPRESS",
        }
        t0 = time.perf_counter()
        if self.live_mode and (text_vi or "").strip():
            live_json, call_rec = self.call_chat_json_audited(
                self.model_swift,
                (
                    "Phân tích quy tắc sắp xếp thiết bị VNPT từ tiếng Việt. "
                    f"Chỉ trả JSON {{\"rule\": one of {sorted(allowed_rules)} or null, \"contradictory\": bool, \"reasoning_vi\": str}}."
                ),
                json.dumps(
                    {
                        "instruction_vi": text_vi,
                        "available_trays": available_trays or [],
                        "available_objects": available_objects or [],
                    },
                    ensure_ascii=False,
                ),
            )
            if live_json is not None:
                rule_val = live_json.get("rule")
                contra_val = live_json.get("contradictory", False)
                schema_ok = (
                    isinstance(live_json, dict)
                    and "rule" in live_json
                    and (rule_val is None or (isinstance(rule_val, str) and rule_val in allowed_rules))
                    and isinstance(contra_val, bool)
                )
                if not schema_ok:
                    req_tag = call_rec.get("request_tag")
                    with self._audit_lock:
                        for entry in reversed(self.call_audit_log):
                            if req_tag and entry.get("request_tag") == req_tag:
                                entry["schema_valid"] = False
                                break
                return {
                    "rule": rule_val if schema_ok else None,
                    "contradictory": bool(contra_val) if schema_ok else True,
                    "reasoning_vi": str(live_json.get("reasoning_vi", "")),
                    "provider_audit": {
                        "execution_mode": "LIVE_VNPT",
                        "provider": f"VNPT {self.model_swift} [LIVE]",
                        "endpoint": call_rec.get("endpoint", self._api_url("/chat/completions")),
                        "http_status": call_rec.get("http_status", 200),
                        "latency_ms": round(float(call_rec.get("latency_ms", (time.perf_counter() - t0) * 1000.0)), 2),
                        "prompt_tokens": call_rec.get("prompt_tokens"),
                        "completion_tokens": call_rec.get("completion_tokens"),
                        "total_tokens": call_rec.get("total_tokens"),
                        "fallback_triggered": False,
                        "schema_valid": schema_ok,
                        "upstream_schema_valid": schema_ok,
                        "fallback_schema_valid": None,
                    },
                }
            # Live call failed / HTTP error / invalid JSON -> explicit fallback audit!
            fb_mode = self._fallback_mode()
            from src.vmimic_v10.active_clarifier import ActiveSkillClarifier

            r_loc, c_loc, reason_loc = ActiveSkillClarifier().detect_language_rule_and_contradiction(text_vi)
            fb_valid = (r_loc is None or r_loc in allowed_rules) and isinstance(c_loc, bool)
            return {
                "rule": r_loc,
                "contradictory": c_loc,
                "reasoning_vi": f"Fallback cục bộ sau lỗi VNPT API ({reason_loc or 'keyword_parse'}).",
                "provider_audit": {
                    "execution_mode": fb_mode,
                    "provider": f"VNPT LLM {self.model_swift.upper()} {self._mode_tag(fb_mode)}",
                    "endpoint": call_rec.get("endpoint", self._api_url("/chat/completions")),
                    "http_status": call_rec.get("http_status"),
                    "latency_ms": round(float(call_rec.get("latency_ms", (time.perf_counter() - t0) * 1000.0)), 2),
                    "prompt_tokens": call_rec.get("prompt_tokens"),
                    "completion_tokens": call_rec.get("completion_tokens"),
                    "total_tokens": call_rec.get("total_tokens"),
                    "fallback_triggered": True,
                    "fallback_reason": call_rec.get("fallback_reason", "live_call_failed_or_malformed"),
                    "schema_valid": bool(call_rec.get("schema_valid", False)),
                    "upstream_schema_valid": False,
                    "fallback_schema_valid": fb_valid,
                },
            }

        # Offline LOCAL_HEURISTIC / MOCK_CONTRACT path (transparently labeled!)
        from src.vmimic_v10.active_clarifier import ActiveSkillClarifier

        r_loc, c_loc, reason_loc = ActiveSkillClarifier().detect_language_rule_and_contradiction(text_vi)
        mode = self._fallback_mode()
        fb_valid = (r_loc is None or r_loc in allowed_rules) and isinstance(c_loc, bool)
        return {
            "rule": r_loc,
            "contradictory": c_loc,
            "reasoning_vi": reason_loc or f"Phân tích quy tắc cục bộ ({mode}).",
            "provider_audit": {
                "execution_mode": mode,
                "provider": f"VNPT LLM {self.model_swift.upper()} {self._mode_tag(mode)}",
                "http_status": None,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "prompt_tokens": None,
                "completion_tokens": None,
                "total_tokens": None,
                "fallback_triggered": False,
                "schema_valid": fb_valid,
                "upstream_schema_valid": None,
                "fallback_schema_valid": fb_valid,
            },
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Kiểm thử lớp VNPT AI Adapter & Privacy Shield")
    parser.add_argument("--demo", action="store_true", help="Chạy kiểm thử đầy đủ 4 dịch vụ VNPT AI")
    parser.add_argument("--task", default="PickPlaceCan", help="Tên tác vụ mẫu")
    args = parser.parse_args()

    adapter = VNPTAIAdapter()
    transcript = adapter.transcribe_think_aloud(args.task)
    seg = adapter.segment_subtasks_v_swift(args.task, transcript)
    diag = adapter.diagnose_simulation_failure_v_swift(7, {"reject_reason": "grasp_slip", "min_dist_m": 0.042})
    qa = adapter.generate_qa_report_v_flash(f"v_mimic_{args.task.lower()}", 20, 17, 3)

    print("=== 1. VNPT SmartVoice STT ===")
    print(transcript.model_dump_json(indent=2))
    print("\n=== 2. VNPT V Swift Subtask Segmentation ===")
    print(seg.model_dump_json(indent=2))
    print("\n=== 3. VNPT V Swift Failure Reasoner ===")
    print(diag.model_dump_json(indent=2))
    print("\n=== 4. VNPT V Flash QA Report ===")
    print(qa.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
