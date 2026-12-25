"""Hợp đồng dữ liệu giữa 7 tầng. Mọi thứ đi vào từ người dùng hoặc LLM đều `extra="forbid"` và cấm NaN/Inf."""

from __future__ import annotations

import unicodedata
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


# --- Tầng 1–2: lời nói -------------------------------------------------------


class TranscriptPayload(Strict):
    text: str = Field(min_length=1, max_length=600)
    source: Literal["web_speech", "vnpt_smartvoice", "text"] = "text"
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    is_final: bool = True

    @field_validator("text")
    @classmethod
    def _compose(cls, text: str) -> str:
        return unicodedata.normalize("NFC", text)  # vài bộ gõ gửi dấu rời, nhìn giống hệt nhưng so chuỗi sẽ trượt


# --- Tầng 3: não LLM ---------------------------------------------------------

ProviderMode = Literal["LIVE_GEMINI", "LOCAL_LLM", "LIVE_VNPT", "LOCAL_HEURISTIC", "VAULT_RECALL", "SCRIPTED"]


class ProviderAudit(Strict):
    """Ai thật sự ra quyết định này. Không bao giờ chứa khoá."""

    mode: ProviderMode
    provider: str
    model: str = ""
    latency_ms: float | None = None
    http_status: int | None = None
    schema_valid: bool = True
    fallback_triggered: bool = False
    fallback_reason: str = ""
    timestamp_utc: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="milliseconds"))


# --- Tầng 4: biên vật lý ------------------------------------------------------


class ClampEvent(Strict):
    field: str
    requested: str | float | None
    applied: str | float | None
    reason_vi: str


# --- Tầng 6: Physics Gate ------------------------------------------------------


class GateVerdict(Strict):
    """Phán quyết từ trạng thái vật lý. LLM không ghi được vào đây."""

    passed: bool
    checks: dict[str, bool]
    failures_vi: list[str] = Field(default_factory=list)
    resting_location: str | None = None
    wrong_bin: bool = False  # kiện vừa được chuyển sang một khay khác đích
    peak_parcel_force_n: float | None = None
    parcel_force_limit_n: float | None = None
    peak_robot_env_force_n: float | None = None
    physics_warnings: list[str] = Field(default_factory=list)

    @property
    def unsafe(self) -> bool:
        return not (self.checks.get("force_within_limit", True) and self.checks.get("robot_contact_safe", True)
                    and self.checks.get("nothing_fell", True))


# --- Kết quả một bước và một phiên ----------------------------------------------

StepStatus = Literal["ok", "failed", "rejected", "halted", "preview"]


class StepResult(Strict):
    turn: int
    tool: str
    requested: dict[str, Any]
    executed: dict[str, Any] | None = None
    status: StepStatus
    code: str = ""
    message_vi: str = ""
    blocked_by: str | None = None  # vật đang cản, nếu bị từ chối vì vật đó
    grasp_attempts: int | None = None
    release_height_m: float | None = None
    duration_sim_s: float | None = None
    clamps: list[ClampEvent] = Field(default_factory=list)
    gate: GateVerdict | None = None


# claim_rejected: bộ não khai "xong" nhưng vật lý không xác nhận, kể cả sau khi đã được nhắc
EpisodeStatus = Literal["running", "completed", "claim_rejected", "awaiting_user", "aborted", "estopped", "turn_limit", "error"]


class EpisodeMetrics(Strict):
    ordinary_success: bool
    clean_completion: bool
    unsafe_execution: bool
    wrong_target_placement: bool
    abstention: bool
    invalid_physics_trial: bool
    intent_verified: bool | None = None  # chỉ có giá trị khi có mục tiêu niêm phong (benchmark)


class EpisodeReport(Strict):
    episode_id: str
    session_revision: int
    command_vi: str
    transcript_source: str
    preview: bool = False
    status: EpisodeStatus
    message_vi: str = ""
    turns_used: int = 0
    steps: list[StepResult] = Field(default_factory=list)
    provider_audit: list[ProviderAudit] = Field(default_factory=list)
    metrics: EpisodeMetrics | None = None
    initial_state: dict[str, Any] = Field(default_factory=dict)
    final_state: dict[str, Any] = Field(default_factory=dict)
    estop: dict[str, Any] | None = None
    started_utc: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="milliseconds"))
    wall_time_s: float | None = None
    vault_id: str | None = None


# --- Tầng 7: kho kinh nghiệm ------------------------------------------------------

VaultState = Literal["EXPERIMENTAL", "VERIFIED", "REJECTED", "DEPRECATED"]


class TrialOutcome(Strict):
    """Kết quả một lượt chạy lại khi kiểm chứng."""

    seed: int
    passed: bool
    unsafe: bool
    invalid: bool
    status: str = ""


class ValidationRecord(Strict):
    n_trials: int
    n_passed: int
    wilson_ci_95_pct: tuple[float, float]
    unsafe_trials: int
    invalid_trials: int
    trials: list[TrialOutcome]
    digest: str


class VaultEntry(Strict):
    vault_id: str
    state: VaultState = "EXPERIMENTAL"
    command_vi: str
    action_trace: list[dict[str, Any]]
    initial_state: dict[str, Any]
    final_state: dict[str, Any]
    step_gates: list[GateVerdict]
    provider_audit: list[ProviderAudit]
    physics_fingerprint: str
    bundle_digest: str
    created_utc: str
    updated_utc: str
    validation: ValidationRecord | None = None
    state_reason: str = "awaiting_validation"
