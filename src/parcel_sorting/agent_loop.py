"""Vòng lặp kín: LLM chọn hành động → Physics Envelope → Panda → Physics Gate → quan sát thật → LLM tự replan.

`AgentLoop.run(transcript) -> EpisodeReport`; khi LLM hỏi lại, `resume(câu trả lời)` tiếp tục đúng hội thoại đó.
"""

from __future__ import annotations

import math
import re
import time
import unicodedata
import uuid
from typing import Any, Callable

from .config import BINS, LIMITS, LOOK
from .controller_tools import PICKUP_ZONE, Abort, AskUser, Done, MoveEef, PickAndPlace, ToolCallError, action_args, parse_tool_call
from .executor import PandaExecutor
from .llm_client import BrainChain, Conversation, ProviderError, Turn
from .panda_env import ParcelWorld
from .physics_envelope import CertifiedPickAndPlace, PhysicsEnvelope, SafetySignals
from .physics_gate import score_episode, unmet_targets
from .schemas import EpisodeReport, EpisodeStatus, StepResult, TranscriptPayload

Listener = Callable[[dict[str, Any]], None]

# ---------------------------------------------------------------------------
# Lệnh dừng khẩn: nhận diện bằng luật, không qua LLM
# ---------------------------------------------------------------------------

_STOP_ANYWHERE = re.compile(r"dừng khẩn|dừng ngay|dừng lại ngay|ngừng ngay|e[\s-]?stop|emergency stop|dung khan")
_STOP_FIRST = re.compile(r"^(?:robot |ơi |này |hãy |ê )*(?:dừng|ngừng|stop|dung lai|dung ngay|ngung lai|dung$)(?!\w)")


def is_emergency_stop(text: str) -> bool:
    """Câu bắt đầu bằng "dừng/ngừng/stop", hoặc chứa "dừng khẩn", "dừng ngay", "e-stop". Thà dừng nhầm còn hơn sót."""
    t = re.sub(r"[!.,?…]+", " ", unicodedata.normalize("NFC", text).lower())
    t = re.sub(r"\s+", " ", t).strip()
    return bool(_STOP_ANYWHERE.search(t) or _STOP_FIRST.match(t))


# ---------------------------------------------------------------------------
# Quan sát
# ---------------------------------------------------------------------------


def _num(v: float) -> float | None:
    """JSON không có NaN/Inf; vật lý hỏng thì toạ độ là null."""
    return round(float(v), 3) if math.isfinite(v) else None


def describe_scene(world: ParcelWorld, signals: SafetySignals) -> dict[str, Any]:
    """Trạng thái cảnh cho LLM và UI. Nguồn: trạng thái mô phỏng (chưa qua camera nhận dạng)."""
    states = world.parcels()
    surfaces = []
    for b in BINS:
        c = world.bin_center(b.id)
        surfaces.append({
            "id": b.id, "label": b.label_vi, "present": c is not None,
            "center_xy": [_num(v) for v in c] if c is not None else None,
            "contains": [p for p, s in states.items() if s.location == b.id],
        })
    surfaces.append({"id": PICKUP_ZONE, "label": "Vùng gắp", "present": True, "center_xy": list(LOOK.pick_mat_center_xy),
                     "contains": [p for p, s in states.items() if s.location == PICKUP_ZONE]})
    obstacle = world.obstacle_xy()
    return {
        "robot": {"eef_xyz": [_num(v) for v in world.eef_pos()], "gripper_opening_m": _num(world.gripper_opening()),
                  "holding": world.held_parcel()},
        "parcels": [
            {"id": p, "location": s.location, "xyz": [_num(v) for v in s.pos],
             **({"on_top_of": s.on_top_of} if s.on_top_of else {}), **({"covered_by": s.covered_by} if s.covered_by else {}),
             **({"tipped_over": True} if not s.upright else {})}
            for p, s in states.items()
        ],
        "surfaces": surfaces,
        "obstacle_xy": [_num(v) for v in obstacle] if obstacle is not None else None,
        "human_in_zone": signals.human_present,
        "estop_active": signals.estop_active,
    }


# ---------------------------------------------------------------------------
# Vòng lặp
# ---------------------------------------------------------------------------


class AgentLoop:
    """Một phiên làm việc cho một câu lệnh. `preview=True` chỉ hỏi LLM và chấm envelope, không cử động.

    `sync_scene` được gọi khi robot đứng yên, ngay trước khi quan sát và trước khi chứng nhận một hành động: chỗ để
    người gọi áp dụng những thay đổi trên bàn đã xảy ra trong lúc bộ não đang nghĩ.
    """

    def __init__(
        self, world: ParcelWorld, brains: BrainChain, *, signals: SafetySignals | None = None, preview: bool = False,
        listener: Listener | None = None, recorder: Callable[[dict], None] | None = None,
        expected_sequence: list[tuple[str, str]] | None = None, sync_scene: Callable[[], None] | None = None,
    ) -> None:
        self.world, self.brains, self.preview = world, brains, preview
        self.signals = signals or SafetySignals()
        self.envelope = PhysicsEnvelope(world, self.signals)
        self.executor = PandaExecutor(world, self.envelope, self.signals, recorder=recorder)
        self._listener = listener
        self._expected = expected_sequence
        self._sync_scene = sync_scene or (lambda: None)
        self._report: EpisodeReport | None = None
        self._convo: Conversation | None = None
        self._challenged = False
        self._open_from = 0  # bước trượt trước mốc này không còn là mục tiêu, vì người dùng đã trả lời sau đó

    # -- giao diện ----------------------------------------------------------------

    def run(self, transcript: TranscriptPayload) -> EpisodeReport:
        self.executor.boundary.arm()
        self._sync_scene()
        scene = describe_scene(self.world, self.signals)
        self._convo = Conversation(command=transcript.text, scene=scene)
        self._report = EpisodeReport(
            episode_id=f"ep_{uuid.uuid4().hex[:10]}", session_revision=self.world.revision, command_vi=transcript.text,
            transcript_source=transcript.source, preview=self.preview, status="running", initial_state=scene,
        )
        self._emit("episode_started", command=transcript.text, preview=self.preview)
        return self._drive()

    def resume(self, reply_vi: str) -> EpisodeReport:
        if self._report is None or self._convo is None or self._report.status != "awaiting_user":
            raise ValueError("Không có câu hỏi nào đang chờ trả lời")
        self.executor.boundary.arm()
        self._sync_scene()
        self._open_from, self._challenged = len(self._report.steps), False
        self._convo.turns[-1].observation = {"user_reply": reply_vi, "scene": describe_scene(self.world, self.signals)}
        self._report.status = "running"
        self._report.command_vi = f"{self._report.command_vi} · {reply_vi.strip()}"[:600]  # Vault không được nhớ câu mơ hồ như thể nó đủ nghĩa
        self._emit("user_reply", text=reply_vi)
        return self._drive()

    @property
    def report(self) -> EpisodeReport | None:
        return self._report

    # -- bên trong -----------------------------------------------------------------

    def _emit(self, kind: str, **data: Any) -> None:
        if self._listener is not None:
            self._listener({"kind": kind, "t": round(time.time(), 3), **data})

    def _drive(self) -> EpisodeReport:
        assert self._report is not None
        t0 = time.perf_counter()
        status, message = self._turns()
        return self._finish(status, message, time.perf_counter() - t0)

    def _turns(self) -> tuple[EpisodeStatus, str]:
        report, convo = self._report, self._convo
        assert report is not None and convo is not None
        while True:
            if self.executor.boundary.estopped:
                return self._estopped()
            if not self.world.is_finite():
                return "error", "Mô phỏng vật lý đã hỏng (NaN), kết quả không dùng được. Hãy đặt lại bàn rồi ra lệnh lại."
            if self.world.revision != report.session_revision:
                return "error", "Phiên cũ: cảnh đã được đặt lại. Hãy ra lệnh mới."
            if report.turns_used >= LIMITS.max_agent_turns:
                return "turn_limit", f"Đã dùng hết {LIMITS.max_agent_turns} lượt cho câu lệnh này."
            report.turns_used += 1
            turn = report.turns_used
            self._emit("thinking", turn=turn)
            try:
                reply = self.brains.decide(convo)
            except ProviderError as exc:
                return "error", f"Không bộ não nào trả lời được ({exc.reason})."
            if self.executor.boundary.estopped:  # người dùng dừng trong lúc LLM đang nghĩ
                return self._estopped()
            raw_args = reply.args if isinstance(reply.args, dict) else {}
            self._emit("decision", turn=turn, tool=str(reply.name)[:40], args=raw_args, audit=reply.audit.model_dump())
            try:
                action = parse_tool_call(reply.name, reply.args)
            except ToolCallError as exc:
                self.brains.report_validity(False)
                step = StepResult(turn=turn, tool=str(reply.name)[:40], requested=_printable(raw_args), status="rejected",
                                  code="INVALID_TOOL_CALL", message_vi=str(exc))
                self._record(convo, step, str(reply.name)[:40], raw_args, reply.raw)
                continue
            self.brains.report_validity(True)

            if isinstance(action, AskUser):
                convo.turns.append(Turn("ask_user", action_args(action), {}, reply.raw))
                return "awaiting_user", action.question_vi
            if isinstance(action, Abort):
                return "aborted", action.reason_vi
            if isinstance(action, Done):
                objection = self._objection()
                if objection and self._challenged:
                    return "claim_rejected", f"Bộ não khai đã xong nhưng vật lý không xác nhận: {objection}"
                if objection:
                    self._challenged = True
                    self._emit("done_rejected", turn=turn, reason_vi=objection)
                    convo.turns.append(Turn("done", action_args(action), {
                        "accepted": False, "reason": objection, "scene": describe_scene(self.world, self.signals)}, reply.raw))
                    continue
                return "completed", action.summary_vi

            self._sync_scene()
            step = self._act(turn, action)
            self._challenged = False  # đã làm thêm việc nên lần khai "xong" sau được xét lại từ đầu
            self._record(convo, step, action.tool, action_args(action), reply.raw)
            if step.code == "HUMAN_TIMEOUT":
                return "aborted", step.message_vi

    def _estopped(self) -> tuple[EpisodeStatus, str]:
        return "estopped", f"E-Stop: {self.signals.estop_reason}. Lệnh này đã bị hủy; gỡ E-Stop rồi ra lệnh mới."

    def _objection(self) -> str:
        """Vì sao chưa thể tin lời "xong"? Chuỗi rỗng nếu vật lý đồng ý."""
        assert self._report is not None
        if self.preview:
            return ""
        if not any(s.tool in ("pick_and_place", "move_eef") and s.status == "ok" for s in self._report.steps):
            return "Chưa có hành động nào thành công. Nếu không làm được, hãy gọi abort hoặc ask_user."
        unmet = unmet_targets(self.world, self._report.steps, self._open_from)
        return "; ".join(unmet) + ". Hãy làm nốt, hoặc gọi ask_user hay abort nếu không làm được." if unmet else ""

    def _act(self, turn: int, action: PickAndPlace | MoveEef) -> StepResult:
        verdict = self.envelope.check(action)
        requested = action_args(action)
        self._emit("envelope", turn=turn, allowed=verdict.allowed, code=verdict.reject_code, message_vi=verdict.message_vi,
                   clamps=[c.model_dump() for c in verdict.clamps])
        if not verdict.allowed or verdict.certified is None:
            return StepResult(turn=turn, tool=action.tool, requested=requested, status="rejected", code=verdict.reject_code,
                              message_vi=verdict.message_vi, blocked_by=verdict.blocked_by, clamps=verdict.clamps)
        executed = _executed_args(verdict.certified, requested)
        if self.preview:
            return StepResult(turn=turn, tool=action.tool, requested=requested, executed=executed, status="preview", code="PREVIEW",
                              message_vi="Xem trước: Physics Envelope cho phép, robot không cử động. Hãy giả định bước này đã đạt.", clamps=verdict.clamps)
        out = self.executor.execute(verdict.certified)
        halted = out.code in ("ESTOP_ACTIVE", "HUMAN_TIMEOUT", "PHYSICS_INVALID")  # IK_LOST không ở đây: robot vẫn khoẻ, LLM được thử cách khác
        return StepResult(
            turn=turn, tool=action.tool, requested=requested, executed=executed, status="ok" if out.ok else "halted" if halted else "failed",
            code=out.code, message_vi=out.message_vi, grasp_attempts=out.grasp_attempts, release_height_m=out.release_height_m,
            duration_sim_s=out.duration_sim_s, clamps=verdict.clamps, gate=out.gate,
        )

    def _record(self, convo: Conversation, step: StepResult, name: str, args: dict[str, Any], raw: dict[str, Any] | None) -> None:
        assert self._report is not None
        self._report.steps.append(step)
        observation = {"step": step.model_dump(exclude={"requested", "turn", "tool"}, exclude_none=True)}
        if not self.preview:
            observation["scene"] = describe_scene(self.world, self.signals)
        convo.turns.append(Turn(name, args, observation, raw))
        self._emit("step", step=step.model_dump())

    def _finish(self, status: EpisodeStatus, message: str, elapsed: float) -> EpisodeReport:
        report = self._report
        assert report is not None
        boundary = self.executor.boundary
        report.status, report.message_vi = status, message
        report.provider_audit = list(self.brains.audits)
        report.final_state = describe_scene(self.world, self.signals)
        report.wall_time_s = round((report.wall_time_s or 0.0) + elapsed, 2)
        if status == "estopped":
            report.estop = {"reason": self.signals.estop_reason, "commands_after_estop": boundary.commands_after_estop, **(boundary.stop_report or {})}
        if not self.preview:
            report.metrics = score_episode(
                report.steps, claimed_done=status == "completed", declined=status in ("awaiting_user", "aborted"),
                unmet=unmet_targets(self.world, report.steps, self._open_from), commands_after_estop=boundary.commands_after_estop, expected_sequence=self._expected,
            )
        self._emit("episode_finished", status=status, message_vi=message, metrics=report.metrics.model_dump() if report.metrics else None)
        return report


def _executed_args(c: Any, requested: dict[str, Any]) -> dict[str, Any]:
    """Tham số sau khi biên vật lý đã kẹp trần (thứ robot thật sự làm)."""
    if isinstance(c, CertifiedPickAndPlace):
        return {**requested, "grip_force_n": round(c.grip_force_n, 2), "speed_mps": c.speed_mps,
                "approach_height_m": round(c.approach_height_m, 4), "place_height_m": round(c.release_height_m, 4),
                "transit_z_m": round(c.transit_z, 3), "place_xy": [round(v, 4) for v in c.place.xy]}
    return {"x": round(c.position[0], 4), "y": round(c.position[1], 4), "z": round(c.position[2], 4),
            "yaw_deg": requested["yaw_deg"], "gripper_open": c.gripper_open}


def _printable(args: dict[str, Any]) -> dict[str, Any]:
    """Giữ nguyên thứ LLM gửi để soi lỗi, nhưng luôn tuần tự hoá được (NaN, object lạ thành chữ)."""
    return {str(k)[:40]: v if isinstance(v, (str, bool, int)) or (isinstance(v, float) and v == v and abs(v) != float("inf")) else repr(v)[:80]
            for k, v in list(args.items())[:16]}
