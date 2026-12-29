"""FastAPI `/api/parcel/*` và `ParcelStudio`, nơi giữ cảnh đang chạy, camera, phiên và kho kinh nghiệm.

Quy tắc luồng: chỉ luồng đang giữ `_run_lock` mới được bước vật lý. E-Stop và cờ người đi thẳng qua
`SafetySignals`, không bao giờ chờ khoá đó.
"""

from __future__ import annotations

import json
import logging
import queue
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Iterator, Literal

import cv2
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.routing import APIRoute
from pydantic import Field

from .agent_loop import AgentLoop, describe_scene, is_emergency_stop
from .benchmark import replay_on_seeds
from .config import (
    BENCHMARK_DIR, BIN_BY_ID, BINS, CAMERA_IDS, CAMERAS, DEFAULT_CAMERA, DEMO_OBSTACLE_XY, LIMITS, PARCEL_BY_ID, PARCELS, VAULT, VAULT_DIR, VIEW,
    WRIST_CAMERA_ID, WRIST_CAMERA_LABEL_VI, load_llm_settings,
)
from .llm_client import BrainFactory, RecallBrain
from .panda_env import TICK_S, PandaModelMissing, ParcelWorld, SceneRenderer, SceneSetup
from .parcel_vault import ParcelVault, VaultConflict, VaultMissing
from .physics_envelope import SafetySignals
from .schemas import EpisodeReport, Strict, TranscriptPayload, VaultEntry

log = logging.getLogger("parcel_sorting")
MAX_AUDIO_BYTES = 8_000_000

# Mã hợp lệ lấy thẳng từ config.py: thêm camera, kiện, khay ở đó là API nhận ngay.
CameraId = Literal[CAMERA_IDS]  # type: ignore[valid-type]
ParcelId = Literal[tuple(PARCEL_BY_ID)]  # type: ignore[valid-type]
BinId = Literal[tuple(BIN_BY_ID)]  # type: ignore[valid-type]


class Busy(RuntimeError):
    """Robot đang chạy một câu lệnh khác. HTTP 409."""


@dataclass
class _Change:
    """Một thay đổi trên bàn đang chờ luồng giữ `_run_lock` áp dụng."""

    apply: Callable[[], None]
    what: str
    done: bool = False
    refused: str = ""


class ParcelStudio:
    """Trạm phân loại đang sống: một thế giới MuJoCo, một luồng vẽ, tối đa một phiên chạy tại một thời điểm."""

    def __init__(self, vnpt_adapter: Any = None, *, vault_dir: Path = VAULT_DIR, playback_speed: float = VIEW.playback_speed) -> None:
        self.signals = SafetySignals()
        self.vault = ParcelVault(vault_dir)
        self.vault.retire_outdated()
        self.brains = BrainFactory(vnpt_adapter)
        self.vnpt = vnpt_adapter
        self.playback_speed = playback_speed
        self.camera: str = DEFAULT_CAMERA
        self.world: ParcelWorld | None = None
        self._renderer: SceneRenderer | None = None
        self._run_lock = threading.Lock()
        self._boot_lock = threading.Lock()
        self._validate_lock = threading.Lock()
        self._event_lock = threading.Lock()  # chỉ giữ trong lúc thêm một dòng nhật ký
        self._loop: AgentLoop | None = None
        self._frames: list[dict[str, Any]] = []
        self._running = False
        self._pending: queue.SimpleQueue[_Change] = queue.SimpleQueue()
        self._events: deque[dict[str, Any]] = deque(maxlen=400)
        self._event_seq = 0
        self._last_episode: dict[str, Any] | None = None
        self._scene: dict[str, Any] = {}
        self._scene_seq = 0
        self._jpeg = b""
        self._frame_key: tuple[Any, ...] = ()
        self._frame_seq = 0
        self._frame_ts = 0.0
        self._frame_error: str | None = None
        self._closed = False
        self._last_publish = 0.0

    # -- khởi động, đóng ---------------------------------------------------------

    def ensure_ready(self) -> ParcelWorld:
        with self._boot_lock:
            if self.world is None:
                self.world = ParcelWorld(visual=True)
                self._renderer = SceneRenderer(self.world)
                self._publish(force=True)
                self.render_frame()
            return self.world

    def close(self) -> None:
        """Đóng ngữ cảnh OpenGL. Router gọi khi server tắt."""
        if self._closed:
            return
        self._closed = True
        if self._renderer is not None:
            self._renderer.close()

    # -- khung hình ----------------------------------------------------------------

    def _publish(self, force: bool = False) -> None:
        now = time.perf_counter()
        if not force and now - self._last_publish < 1.0 / VIEW.fps:
            return
        assert self.world is not None and self._renderer is not None
        self._last_publish = now
        self._renderer.publish()
        self._scene = describe_scene(self.world, self.signals)
        self._scene_seq += 1

    def _led(self) -> Literal["idle", "running", "alert"]:
        if self.signals.estop_active or self.signals.human_present:
            return "alert"
        return "running" if self._running else "idle"

    def render_frame(self) -> bytes:
        """Vẽ khung mới nếu cảnh, camera hoặc đèn trạng thái đã đổi; lỗi vẽ được ghi lại, không giấu."""
        key = (self._scene_seq, self.camera, self._led(), self.signals.human_present)
        if key == self._frame_key and self._jpeg:
            return self._jpeg
        assert self._renderer is not None
        try:
            rgb = self._renderer.render(key[1], led=key[2], human=key[3])
            ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), VIEW.jpeg_quality])
            if not ok:
                raise RuntimeError("cv2.imencode thất bại")
            self._jpeg, self._frame_key, self._frame_error = buf.tobytes(), key, None
            self._frame_seq += 1
            self._frame_ts = time.time()
        except Exception as exc:  # ảnh cũ vẫn được trả về, nhưng state báo frame_stale=true
            self._frame_error = f"{type(exc).__name__}: {exc}"
        return self._jpeg

    def stream(self) -> Iterator[bytes]:
        while not self._closed:
            t0 = time.perf_counter()
            jpeg = self.render_frame()
            yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n"
            time.sleep(max(0.002, (1.0 / VIEW.fps if self._running else 0.12) - (time.perf_counter() - t0)))

    # -- trạng thái ------------------------------------------------------------------

    def state(self, since: int = 0) -> dict[str, Any]:
        """Toàn bộ thứ UI cần, kèm các dòng nhật ký sau `since`. `event_seq` luôn khớp với dòng cuối được trả."""
        with self._event_lock:
            event_seq, events = self._event_seq, [e for e in self._events if e["seq"] > since]
        world = self.ensure_ready()
        behind = self._frame_key[:1] != (self._scene_seq,) and time.time() - self._frame_ts > VIEW.stale_after_s
        boundary = self._loop.executor.boundary if self._loop else None
        return {
            "ready": True, "running": self._running, "session_revision": world.revision,
            "camera": self.camera, "frame_seq": self._frame_seq, "frame_timestamp": round(self._frame_ts, 3) or None,
            "frame_stale": bool(self._frame_error or behind), "frame_error": self._frame_error,
            "estop_active": self.signals.estop_active, "estop_reason": self.signals.estop_reason if self.signals.estop_active else "",
            "human_present": self.signals.human_present, "missing_bins": sorted(world.missing_bins),
            "provider_status": self.brains.status(load_llm_settings()), "smartvoice_live": bool(getattr(self.vnpt, "live_mode", False)), "scene": self._scene,
            "awaiting_question": self._question(), "commands_issued": boundary.commands_issued if boundary else 0,
            "last_episode": self._last_episode, "vault_summary": self.vault.summary(), "event_seq": event_seq, "events": events,
        }

    def _question(self) -> str | None:
        r = self._loop.report if self._loop else None
        return r.message_vi if r is not None and r.status == "awaiting_user" and not self._running else None

    def _log(self, event: dict[str, Any]) -> None:
        with self._event_lock:
            self._event_seq += 1
            self._events.append({"seq": self._event_seq, **event})

    def _note(self, kind: str, **data: Any) -> None:
        self._log({"kind": kind, "t": round(time.time(), 3), **data})

    # -- an toàn (không khoá) và nhiễu --------------------------------------------------

    def emergency_stop(self, reason: str) -> None:
        self.signals.trigger_estop(reason)
        self._note("estop", reason_vi=reason)

    def disturb(self, req: "DisturbRequest") -> str:
        """Trả "applied" hoặc "queued" (robot đang chạy, áp dụng ở tick kế tiếp)."""
        k = req.kind
        if k == "e_stop":
            self.emergency_stop("Nút E-Stop trên màn hình")
        elif k == "clear_estop":
            self.signals.clear_estop()
        elif k in ("human_on", "human_off"):
            self.signals.set_human(k == "human_on")
        else:
            self.ensure_ready()
            return self._change_scene(lambda: self._apply(req), k)
        self._note("disturb", what=k)
        return "applied"

    def _change_scene(self, change: Callable[[], None], what: str) -> str:
        """Xếp hàng TRƯỚC rồi mới thử khoá; bên trả khoá thì trả TRƯỚC rồi mới xem hàng đợi. Nhờ vậy không thay đổi nào bị bỏ quên."""
        ticket = _Change(change, what)
        self._pending.put(ticket)
        self._apply_if_idle()
        if ticket.refused:
            raise ValueError(ticket.refused)
        return "applied" if ticket.done else "queued"

    def _apply_if_idle(self) -> None:
        while not self._pending.empty() and self._run_lock.acquire(blocking=False):
            try:
                self._apply_at_rest()
            finally:
                self._run_lock.release()

    def _apply_at_rest(self) -> None:
        """Robot đang đứng yên: áp dụng hàng đợi rồi cho kiện nằm ổn trước khi ai đó đọc vị trí."""
        assert self.world is not None
        if self._drain_pending():
            self.world.hold_here()
            for _ in range(30):
                self.world.tick()
            self._publish(force=True)

    def _drain_pending(self) -> bool:
        """Áp dụng mọi thay đổi đang chờ; trả True nếu có. Chỉ luồng giữ `_run_lock` được gọi."""
        any_done = False
        while True:
            try:
                ticket = self._pending.get_nowait()
            except queue.Empty:
                return any_done
            try:
                ticket.apply()
                ticket.done = any_done = True
                self._note("disturb", what=ticket.what)
            except ValueError as exc:
                ticket.refused = str(exc)
                if self._running:  # người bấm nút đã nhận trả lời "queued", nên báo qua nhật ký
                    self._note("disturb_refused", what=ticket.what, reason_vi=str(exc))

    def _apply(self, req: "DisturbRequest") -> None:
        w = self.world
        assert w is not None
        if req.kind == "place_obstacle":
            w.place_obstacle((req.x if req.x is not None else DEMO_OBSTACLE_XY[0], req.y if req.y is not None else DEMO_OBSTACLE_XY[1]))
        elif req.kind == "clear_obstacle":
            w.clear_obstacle()
        elif req.kind == "move_parcel":
            if w.held_parcel() == req.parcel_id:
                raise ValueError(f"{req.parcel_id} đang nằm trong gripper")
            w.nudge_parcel(req.parcel_id, req.dx, req.dy)
        elif req.kind == "swap_bins":
            w.swap_bins(req.bin_id, req.other_bin_id)
        elif req.kind == "remove_bin":
            w.remove_bin(req.bin_id)
        elif req.kind == "restore_bin":
            w.restore_bin(req.bin_id)

    # -- chạy phiên --------------------------------------------------------------------

    def reset(self, setup: SceneSetup) -> int:
        world = self.ensure_ready()
        if not self._run_lock.acquire(blocking=False):
            raise Busy("Robot đang chạy; hãy chờ xong hoặc bấm E-Stop trước khi đặt lại")
        try:
            while not self._pending.empty():  # thay đổi dành cho bàn cũ
                self._pending.get_nowait().refused = "Bàn vừa được đặt lại"
            world.reset(setup)
            self._loop = None
            self._publish(force=True)
        finally:
            self._run_lock.release()
            self._apply_if_idle()
        self.render_frame()
        self._note("reset", seed=setup.seed)
        return world.revision

    def start_command(self, transcript: TranscriptPayload, *, preview: bool, recall: bool, vault_id: str | None) -> "Job":
        world = self.ensure_ready()
        recalled = self.vault.require_runnable(vault_id) if vault_id else self.vault.recall(transcript.text) if recall and not preview else None
        if recalled is not None and vault_id:
            transcript = transcript.model_copy(update={"text": recalled.command_vi})
        first = RecallBrain(recalled.vault_id, recalled.action_trace) if recalled else None
        chain = self.brains.chain(load_llm_settings(), first)

        def begin() -> EpisodeReport:
            self._frames = []
            self._loop = AgentLoop(world, chain, signals=self.signals, preview=preview, listener=self._log, recorder=self._frames.append,
                                   sync_scene=self._apply_at_rest)
            self._loop.executor.on_tick = self._tick_hook()
            return self._loop.run(transcript)

        return self._launch(begin)

    def start_reply(self, answer_vi: str) -> "Job":
        loop = self._loop
        if loop is None or self._question() is None:
            raise VaultConflict("Không có câu hỏi nào đang chờ trả lời")

        def resume() -> EpisodeReport:
            loop.executor.on_tick = self._tick_hook()
            return loop.resume(answer_vi)

        return self._launch(resume)

    def _launch(self, work: Callable[[], EpisodeReport]) -> "Job":
        if not self._run_lock.acquire(blocking=False):
            raise Busy("Robot đang chạy một câu lệnh khác")
        job = Job()
        self._running = True

        def body() -> None:
            try:
                report = work()
                entry = self.vault.remember(report, self._frames)
                report.vault_id = entry.vault_id if entry else None
                job.report = report
                self._last_episode = report.model_dump()
            except Exception as exc:
                log.exception("Phiên phân loại hỏng giữa chừng")
                job.error = f"{type(exc).__name__}: {exc}"
                self._note("crash", message_vi=job.error)
            finally:
                try:
                    self._apply_at_rest()
                    self._publish(force=True)
                finally:
                    self._running = False
                    self._run_lock.release()
                    try:
                        self._apply_if_idle()
                    finally:
                        job.finished.set()

        threading.Thread(target=body, name="parcel-episode", daemon=True).start()
        return job

    def _tick_hook(self) -> Callable[[str], None]:
        """Sau mỗi tick: áp dụng nhiễu đang chờ, đẩy trạng thái ra UI, giữ nhịp thời gian thực."""
        clock = {"next": time.perf_counter()}

        def hook(_stage: str) -> None:
            self._drain_pending()
            self._publish()
            if self.playback_speed > 0:
                now = time.perf_counter()
                clock["next"] = max(clock["next"] + TICK_S / self.playback_speed, now - 0.05)
                if clock["next"] > now:
                    time.sleep(clock["next"] - now)

        return hook

    # -- kho kinh nghiệm ------------------------------------------------------------------

    def validate(self, vault_id: str) -> VaultEntry:
        """Chạy lại một mục trên các bàn khác nhau rồi xét thăng hạng. Tốn CPU nên mỗi lúc chỉ một lượt."""
        entry = self.vault.require_intact(vault_id)
        if entry.state in ("REJECTED", "DEPRECATED"):
            raise VaultConflict(f"Mục đang ở trạng thái {entry.state}")
        if not self._validate_lock.acquire(blocking=False):
            raise Busy("Đang kiểm chứng một mục khác, hãy chờ xong")
        try:
            return self.vault.apply_validation(vault_id, replay_on_seeds(entry, VAULT.validation_seeds))
        finally:
            self._validate_lock.release()


class Job:
    def __init__(self) -> None:
        self.finished = threading.Event()
        self.report: EpisodeReport | None = None
        self.error: str | None = None


# ---------------------------------------------------------------------------
# Hợp đồng HTTP
# ---------------------------------------------------------------------------


class ResetRequest(Strict):
    seed: int = Field(default=0, ge=0, le=2**31 - 1)
    scenario: Literal["nominal", "stacked", "obstacle", "missing_bin"] = "nominal"


class CameraRequest(Strict):
    camera: CameraId


class CommandRequest(TranscriptPayload):
    dry_run: bool = False
    execute: bool = True
    wait: bool = False
    use_recall: bool = True
    vault_id: str | None = Field(default=None, max_length=24)
    session_revision: int | None = None


class ClarifyRequest(Strict):
    answer_vi: str = Field(min_length=1, max_length=600)
    wait: bool = False


class DisturbRequest(Strict):
    kind: Literal["e_stop", "clear_estop", "human_on", "human_off", "place_obstacle", "clear_obstacle", "move_parcel",
                  "swap_bins", "remove_bin", "restore_bin"]
    parcel_id: ParcelId = "K3"
    bin_id: BinId = "bin_C"
    other_bin_id: BinId = "bin_A"
    x: float | None = Field(default=None, ge=LIMITS.ws_min_m[0], le=LIMITS.ws_max_m[0])
    y: float | None = Field(default=None, ge=LIMITS.ws_min_m[1], le=LIMITS.ws_max_m[1])
    dx: float = Field(default=0.03, ge=-0.08, le=0.08)
    dy: float = Field(default=0.0, ge=-0.08, le=0.08)


class ValidateRequest(Strict):
    vault_id: str = Field(max_length=24)


_SCENARIOS: dict[str, Callable[[int], SceneSetup]] = {
    "nominal": lambda seed: SceneSetup(seed=seed),
    "stacked": lambda seed: SceneSetup(seed=seed, stacked=(("K5", "K4"),)),
    "obstacle": lambda seed: SceneSetup(seed=seed, obstacle_xy=DEMO_OBSTACLE_XY),
    "missing_bin": lambda seed: SceneSetup(seed=seed, missing_bins=("bin_C",)),
}


class _PandaRoute(APIRoute):
    """Thiếu model Panda là 503 kèm lý do ở mọi route, không phải 500."""

    def get_route_handler(self) -> Callable[[Request], Any]:
        handle = super().get_route_handler()

        async def guarded(request: Request) -> Response:
            try:
                return await handle(request)
            except PandaModelMissing as exc:
                raise HTTPException(503, str(exc)) from None

        return guarded


def create_parcel_router(vnpt_adapter: Any = None, studio: ParcelStudio | None = None) -> APIRouter:
    s = studio or ParcelStudio(vnpt_adapter)

    @asynccontextmanager
    async def lifespan(_app: Any) -> AsyncIterator[None]:
        yield
        await run_in_threadpool(s.close)

    router = APIRouter(prefix="/api/parcel", tags=["parcel-sorting"], route_class=_PandaRoute, lifespan=lifespan)

    def stop_or_refuse(text: str) -> Response | None:
        """Lệnh dừng được thi hành ngay: không LLM, không khoá, không chờ. Lệnh khác bị từ chối khi E-Stop còn chốt."""
        if is_emergency_stop(text):
            s.emergency_stop(f"Lệnh dừng: \u201c{text}\u201d")
            return JSONResponse({"accepted": True, "emergency_stop": True, "episode": None})
        if s.signals.estop_active:
            raise HTTPException(409, "E-Stop đang chốt. Bấm Gỡ E-Stop khi khu vực đã an toàn.")
        return None

    def finish(job: Job, wait: bool) -> Response:
        if not wait:
            return JSONResponse({"accepted": True, "emergency_stop": False, "episode": None}, status_code=202)
        job.finished.wait()
        if job.report is None:
            raise HTTPException(500, job.error or "Phiên kết thúc bất thường")
        return JSONResponse({"accepted": True, "emergency_stop": False, "episode": job.report.model_dump()})

    @router.get("/state")
    def get_state(since: int = 0) -> dict[str, Any]:
        return s.state(since)

    @router.get("/catalog")
    def get_catalog() -> dict[str, Any]:
        """Dữ liệu tĩnh cho UI, đọc thẳng từ config.py."""
        cameras = [{"id": c.id, "label": c.label_vi} for c in CAMERAS] + [{"id": WRIST_CAMERA_ID, "label": WRIST_CAMERA_LABEL_VI}]
        return {
            "parcels": [{"id": p.id, "name": p.name_vi, "badge": p.badge, "color": p.color, "mass_kg": p.mass_kg, "fragile": p.fragile,
                         "crush_force_n": p.crush_force_n} for p in PARCELS],
            "bins": [{"id": b.id, "label": b.label_vi, "sublabel": b.sublabel_vi, "color": b.color} for b in BINS],
            "cameras": cameras, "max_agent_turns": LIMITS.max_agent_turns,
            "vault_policy": {"min_trials": VAULT.min_trials, "pass_rate_threshold": VAULT.pass_rate_threshold, "n_seeds": len(VAULT.validation_seeds)},
        }

    @router.post("/reset")
    def post_reset(req: ResetRequest) -> dict[str, Any]:
        try:
            return {"status": "reset", "session_revision": s.reset(_SCENARIOS[req.scenario](req.seed)), "scenario": req.scenario, "seed": req.seed}
        except Busy as exc:
            raise HTTPException(409, str(exc)) from None

    @router.post("/camera")
    def post_camera(req: CameraRequest) -> dict[str, Any]:
        s.camera = req.camera
        return {"camera": s.camera}

    @router.post("/command")
    def post_command(req: CommandRequest) -> Response:
        if (stopped := stop_or_refuse(req.text)) is not None:
            return stopped
        if not req.is_final:
            raise HTTPException(422, "Câu nói chưa kết thúc. Chỉ lệnh dừng mới được nhận khi đang nghe dở.")
        if req.session_revision is not None and req.session_revision != s.ensure_ready().revision:
            raise HTTPException(409, "Trang đang hiển thị cảnh cũ. Tải lại trạng thái rồi ra lệnh lại.")
        transcript = TranscriptPayload(text=req.text, source=req.source, confidence=req.confidence)
        try:
            job = s.start_command(transcript, preview=req.dry_run or not req.execute, recall=req.use_recall, vault_id=req.vault_id)
        except (Busy, VaultConflict) as exc:
            raise HTTPException(409, str(exc)) from None
        except VaultMissing:
            raise HTTPException(404, "Không có mục kinh nghiệm này") from None
        return finish(job, req.wait)

    @router.post("/transcribe")
    async def post_transcribe(request: Request) -> dict[str, Any]:
        """Thân yêu cầu là âm thanh thô. Chỉ trả chữ khi VNPT SmartVoice thật sự nghe được; không bao giờ bịa câu."""
        audio = await request.body()
        if not s.vnpt or not getattr(s.vnpt, "live_mode", False):
            raise HTTPException(503, "VNPT SmartVoice đang tắt. Hãy dùng Chrome hoặc Edge để nói, hoặc gõ lệnh.")
        if not 0 < len(audio) <= MAX_AUDIO_BYTES:
            raise HTTPException(413 if audio else 422, "Đoạn ghi âm trống hoặc quá dài")
        mime = request.headers.get("content-type", "audio/webm")
        heard = await run_in_threadpool(s.vnpt.transcribe_audio_bytes_smartvoice, audio, mime)
        if heard.execution_mode != "LIVE_VNPT":
            raise HTTPException(502, "VNPT SmartVoice không trả lời được. Hãy nói lại hoặc gõ lệnh.")
        return {"text": heard.full_text_vi, "source": "vnpt_smartvoice", "mode": heard.execution_mode}

    @router.post("/clarify")
    def post_clarify(req: ClarifyRequest) -> Response:
        if (stopped := stop_or_refuse(req.answer_vi)) is not None:
            return stopped
        try:
            job = s.start_reply(req.answer_vi)
        except (Busy, VaultConflict) as exc:
            raise HTTPException(409, str(exc)) from None
        return finish(job, req.wait)

    @router.post("/disturb")
    def post_disturb(req: DisturbRequest) -> dict[str, Any]:
        try:
            result = s.disturb(req)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        return {"kind": req.kind, "result": result, "estop_active": s.signals.estop_active, "human_present": s.signals.human_present}

    @router.get("/stream")
    def get_stream() -> StreamingResponse:
        s.ensure_ready()  # thiếu model thì báo lỗi trước khi bắt đầu gửi khung hình
        return StreamingResponse(
            s.stream(),
            media_type="multipart/x-mixed-replace; boundary=frame",
            headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"},
        )

    @router.get("/frame.jpg")
    def get_frame() -> Response:
        s.ensure_ready()
        return Response(s.render_frame(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @router.get("/vault")
    def get_vault() -> dict[str, Any]:
        entries = [
            {"vault_id": e.vault_id, "state": e.state, "state_reason": e.state_reason, "command_vi": e.command_vi,
             "actions": [a["args"].get("parcel_id", a["tool"]) + (f" → {a['args']['target_bin_id']}" if "target_bin_id" in a["args"] else "") for a in e.action_trace],
             "bundle_digest": e.bundle_digest, "problem": s.vault.problem_with(e), "created_utc": e.created_utc,
             "validation": e.validation.model_dump(exclude={"trials", "digest"}) if e.validation else None}
            for e in s.vault.entries()
        ]
        return {"summary": s.vault.summary(), "entries": entries, "quarantine": s.vault.quarantined()[:30], "corrupt_files": s.vault.corrupt_files()}

    @router.post("/vault/validate_and_promote")
    def post_validate(req: ValidateRequest) -> dict[str, Any]:
        try:
            after = s.validate(req.vault_id)
        except (Busy, VaultConflict) as exc:
            raise HTTPException(409, str(exc)) from None
        except VaultMissing:
            raise HTTPException(404, "Không có mục kinh nghiệm này") from None
        return {"vault_id": after.vault_id, "state": after.state, "state_reason": after.state_reason,
                "validation": after.validation.model_dump() if after.validation else None}

    @router.delete("/vault/{vault_id}")
    def delete_vault(vault_id: str) -> dict[str, Any]:
        try:
            s.vault.delete(vault_id)
        except VaultMissing:
            raise HTTPException(404, "Không có mục kinh nghiệm này") from None
        return {"deleted": vault_id}

    @router.get("/benchmarks")
    def get_benchmarks() -> dict[str, Any]:
        path = BENCHMARK_DIR / "results.json"
        if not path.exists():
            return {"available": False, "results": None}
        return {"available": True, "results": json.loads(path.read_text(encoding="utf-8"))}

    return router
