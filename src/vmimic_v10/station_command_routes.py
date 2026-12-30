"""
V-Mimic v10.1 — Station routes for spoken commands and pointing (`/api/v10/command*`, `/api/v10/point/*`)
--------------------------------------------------------------------------------------------------------
A sentence only ever produces a proposal. The robot moves in `/command/run`, for the one proposal that staff
approved, and only when the item was taught, the vault still accepts its skill and the target tray passed
the same 5-run check that teaching uses.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Callable
from html import escape
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .kit_studio import (
    _KIT_REVERSE_RE,
    _is_kit_sentence,
    KitRegistry,
    KitTrialLogger,
    execute_kit_on_station,
    parse_kit_command,
)
from .perception import ObservationMode
from .pointing import (
    FRONT_CORNERS,
    MAT_X,
    MAT_Y,
    FingertipFinder,
    PointingTracker,
    items_at,
    table_to_mat,
    table_to_overhead,
    tray_at,
)
from .station_commands import Reply, Scene, item_label, says_stop, tray_holding, tray_label, understand

PROPOSAL_TTL_S = 120.0
DRAFT_TTL_S = 30.0
MAX_WEBCAM_JPEG_BYTES = 2_000_000


class CommandState:
    """What the station remembers between sentences. `lock` is only held for quick reads and writes."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.tracker = PointingTracker()
        self.finger = FingertipFinder()
        self.kit_registry = KitRegistry()
        self.kit_trials = KitTrialLogger()
        self.last_move: dict[str, Any] | None = None
        self.last_move_t: float = 0.0
        self.last_kit_run: dict[str, Any] | None = None
        self.last_kit_run_t: float = 0.0
        self.forget()

    def forget(self) -> None:
        """The scene was rebuilt: earlier commands no longer describe it."""
        with self.lock:
            self.proposal: dict[str, Any] | None = None
            self.kit_proposal: dict[str, Any] | None = None
            self.draft: tuple[float, str | None, str | None] = (0.0, None, None)
            self.last_move = None
            self.last_move_t = 0.0
            self.last_kit_run = None
            self.last_kit_run_t = 0.0
            self.tracker.clear()


class KitProposeReq(BaseModel):
    text_vi: str = Field(default="", max_length=400)
    kit_name: str | None = Field(default=None, max_length=80)
    items: list[str] | None = Field(default=None, max_length=4)
    tray_id: str | None = Field(default=None, max_length=32)
    action: str | None = Field(default=None, max_length=16)  # pack | return
    word_ages_s: list[float] | None = Field(default=None, max_length=200)


class KitRunReq(BaseModel):
    proposal_id: str
    observation_mode: ObservationMode = "RGB_CAMERA_PERCEPTION"


class KitTrialLogReq(BaseModel):
    participant_id: str = Field(min_length=1, max_length=40)
    kit_name: str = Field(min_length=1, max_length=80)
    n_items: int = Field(ge=1, le=4)
    pointing_hits: int = Field(ge=0, le=10)
    pointing_total: int = Field(ge=0, le=10)
    response_ms: float = Field(ge=0.0, le=60000.0)
    motion_before_confirm: int = Field(default=0, ge=0, le=10)
    packed_ok: bool = False
    returned_ok: bool | None = None
    notes: str = Field(default="", max_length=300)


class CommandReq(BaseModel):
    text_vi: str = Field(max_length=400)
    word_ages_s: list[float] | None = Field(default=None, max_length=200)  # one per word; None when typed


class RunCommandReq(BaseModel):
    proposal_id: str
    observation_mode: ObservationMode = "RGB_CAMERA_PERCEPTION"


class CornersReq(BaseModel):
    corners: list[tuple[float, float]] | None = None  # None: webcam facing the user


def add_command_routes(
    router: APIRouter,
    station: Any,
    validate_tray: Callable[[Any, str], tuple[int, int]],
    run_skill: Callable[..., dict[str, Any]],
) -> None:
    """`station` is the router's `_StationState`; the callables are its 5-run check and its runner."""
    cmd: CommandState = station.commands

    def _reply(reply: Reply, **extra: Any) -> dict[str, Any]:
        return {"status": reply.status, "message_vi": reply.message_vi, **extra}

    def _active_sku_maps() -> tuple[dict[str, str] | None, dict[str, str] | None]:
        reg = getattr(station, "sku_registry", None)
        if reg is None:
            return None, None
        prof = reg.get_active_profile()
        return prof.label_map(), prof.voice_alias_map()

    @router.post("/command")
    def v10_command(req: CommandReq) -> dict[str, Any]:
        if says_stop(req.text_vi):  # first of all, and without waiting for any job
            station.safety.trigger_estop("Spoken stop command")
            with cmd.lock:
                cmd.proposal = None
                cmd.kit_proposal = None
            return {"status": "stop", "message_vi": 'Đã dừng khẩn cấp. Bấm "Xóa E-STOP" khi an toàn để robot chạy lại.'}
        now = time.monotonic()
        if not station.last_scene["trays"] and not station.lock.locked():
            with station.lock:
                station.ensure_env()
        lbls, aliases = _active_sku_maps()
        with cmd.lock:
            drafted_at, draft_obj, draft_tray = cmd.draft
            fresh = now - drafted_at < DRAFT_TTL_S
            scene = Scene(
                objects=station.last_scene["objects"],
                trays=station.last_scene["trays"],
                holds=list(cmd.tracker.holds),
                now=now,
                taught=frozenset(station.library),
                last_move=cmd.last_move,
                draft_obj=draft_obj if fresh else None,
                draft_tray=draft_tray if fresh else None,
                item_labels=lbls,
                item_aliases=aliases,
            )
            last_kit = dict(cmd.last_kit_run) if cmd.last_kit_run else None
            last_kit_t = cmd.last_kit_run_t
            last_move_t = cmd.last_move_t
        reply = understand(req.text_vi, scene, req.word_ages_s)

        if station.lock.locked():
            return {"status": "busy", "message_vi": 'Robot đang bận, lúc này chỉ nhận lệnh "dừng".'}

        # Route spoken kit creation / recall / kit-reverse cleanly through parse_kit_command (0 robot motion)
        txt_low = (req.text_vi or "").strip().lower()
        wants_kit_reverse = bool(
            last_kit is not None
            and _KIT_REVERSE_RE.search(txt_low)
            and (scene.last_move is None or last_kit_t >= last_move_t or "gói" in txt_low or "chỗ cũ" in txt_low)
        )
        if reply.status not in ("stop", "yes", "no", "rule") and (
            _is_kit_sentence(req.text_vi, cmd.kit_registry) or wants_kit_reverse
        ):
            out = parse_kit_command(
                req.text_vi,
                scene,
                cmd.kit_registry,
                req.word_ages_s,
                last_kit_run=last_kit,
            )
            with cmd.lock:
                cmd.proposal = None
                cmd.draft = (0.0, None, None)
                if out["status"] == "proposed_kit":
                    pid = uuid.uuid4().hex
                    cmd.kit_proposal = {
                        "id": pid,
                        "t": now,
                        "kit_name": out["kit_name"],
                        "items": list(out["items"]),
                        "tray_id": out["tray_id"],
                        "action": out["action"],
                    }
                    out["proposal_id"] = pid
                else:
                    cmd.kit_proposal = None
            return out

        with cmd.lock:
            waiting = cmd.proposal if cmd.proposal and now - cmd.proposal["t"] < PROPOSAL_TTL_S else None
            waiting_kit = cmd.kit_proposal if cmd.kit_proposal and now - cmd.kit_proposal["t"] < PROPOSAL_TTL_S else None
            if reply.status == "yes":
                if waiting_kit is not None and (waiting is None or waiting_kit["t"] >= waiting["t"]):
                    return {
                        "status": "approved_kit",
                        "message_vi": "",
                        "proposal_id": waiting_kit["id"],
                        "kit_name": waiting_kit["kit_name"],
                        "action": waiting_kit["action"],
                        "items": list(waiting_kit["items"]),
                        "tray_id": waiting_kit["tray_id"],
                    }
                if waiting is None:
                    return {"status": "ask", "message_vi": "Không có lệnh nào đang chờ đồng ý."}
                return {"status": "approved", "message_vi": "", "proposal_id": waiting["id"]}
            if reply.status == "no":
                cmd.proposal = None
                cmd.kit_proposal = None
                cmd.draft = (0.0, None, None)
                return _reply(reply)
            if reply.status == "rule":  # the page passes it on to /clarify, which changes the skill taught last
                latest = station.current_skill.primary_object_id if station.current_skill is not None else None
                if latest is None or reply.obj_id not in (None, latest):
                    only = f" Món vừa dạy là {item_label(latest)}." if latest else ""
                    return {"status": "blocked", "message_vi": f"Quy tắc lâu dài chỉ đổi được cho món vừa dạy.{only}"}
                return _reply(reply)
            if reply.status == "not_understood":  # maybe background talk: keep whatever is waiting
                return _reply(reply)
            cmd.proposal = None
            cmd.kit_proposal = None
            cmd.draft = (now, reply.obj_id, reply.tray_id) if reply.status == "ask" else (0.0, None, None)
            if reply.status != "proposed":
                return _reply(reply, obj_id=reply.obj_id, tray_id=reply.tray_id)
            cmd.proposal = {
                "id": uuid.uuid4().hex,
                "t": now,
                "obj_id": reply.obj_id,
                "from_tray": reply.from_tray,
                "tray_id": reply.tray_id,
            }
            return _reply(reply, proposal_id=cmd.proposal["id"], obj_id=reply.obj_id, tray_id=reply.tray_id)

    @router.post("/command/run")
    def v10_command_run(req: RunCommandReq) -> dict[str, Any]:
        with station.lock:
            with cmd.lock:
                todo, cmd.proposal = cmd.proposal, None
            if todo is None or todo["id"] != req.proposal_id or time.monotonic() - todo["t"] > PROPOSAL_TTL_S:
                raise HTTPException(status_code=409, detail="Lệnh này không còn hiệu lực. Anh/chị ra lệnh lại.")
            if station.safety.is_stopped_or_cancelled():
                raise HTTPException(status_code=409, detail='Robot đang dừng khẩn cấp. Bấm "Xóa E-STOP" trước.')
            obj_id, tray_id = todo["obj_id"], todo["tray_id"]
            seen = station.last_scene
            if obj_id not in seen["objects"] or tray_holding(obj_id, seen["objects"], seen["trays"]) != todo["from_tray"]:
                raise HTTPException(status_code=409, detail=f"{item_label(obj_id)} đã đổi chỗ. Anh/chị ra lệnh lại.")

            taught = station.library.get(obj_id)
            if taught is None:
                raise HTTPException(status_code=409, detail=f"Robot chưa được dạy {item_label(obj_id)}.")
            digest = taught.bundle_digest()
            gate = station.vault.check_execution_eligibility(
                taught.skill.skill_id,
                station.current_skill_version,
                embodiment=station.embodiment,
                observation_mode=req.observation_mode,
                current_bundle_digest=digest,
            )
            if not gate["eligible"]:
                raise HTTPException(
                    status_code=409, detail=f"Bài dạy {item_label(obj_id)} chưa đạt kiểm định ({gate['state']}: {gate['reason']})."
                )
            # Teaching checked one tray. Check any other tray the same way before its first real use.
            if (station.embodiment, tray_id) not in taught.checked:
                n_ok, violations = validate_tray(taught.skill, tray_id)
                if n_ok < 4 or violations:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Chạy thử {item_label(obj_id)} vào {tray_label(tray_id)} chỉ đạt {n_ok}/5 nên robot không làm.",
                    )
                taught.checked.add((station.embodiment, tray_id))
            return run_skill(
                taught.skill, tray_id=tray_id, observation_mode=req.observation_mode, bundle_digest=digest, channel=gate["channel"]
            )

    @router.get("/kits")
    def v10_list_kits() -> dict[str, Any]:
        return {
            "kits": cmd.kit_registry.list_kits(),
            "trial_summary": cmd.kit_trials.summary(),
        }

    @router.post("/kit/propose")
    def v10_kit_propose(req: KitProposeReq) -> dict[str, Any]:
        """Creates a multi-item kit proposal (pack or LIFO return) with ZERO robot motion."""
        if says_stop(req.text_vi):
            station.safety.trigger_estop("Spoken stop command")
            with cmd.lock:
                cmd.kit_proposal = None
                cmd.proposal = None
            return {"status": "stop", "motion_executed": False, "message_vi": 'Đã dừng khẩn cấp. Bấm "Xóa E-STOP" khi an toàn để robot chạy lại.'}
        now = time.monotonic()
        if not station.last_scene["trays"] and not station.lock.locked():
            with station.lock:
                station.ensure_env()
        lbls, aliases = _active_sku_maps()
        with cmd.lock:
            scene = Scene(
                objects=station.last_scene["objects"],
                trays=station.last_scene["trays"],
                holds=list(cmd.tracker.holds),
                now=now,
                taught=frozenset(station.library),
                last_move=cmd.last_move,
                item_labels=lbls,
                item_aliases=aliases,
            )
            last_kit = dict(cmd.last_kit_run) if cmd.last_kit_run else None
        out = parse_kit_command(
            req.text_vi,
            scene,
            cmd.kit_registry,
            req.word_ages_s,
            last_kit_run=last_kit,
            explicit_items=req.items,
            explicit_kit_name=req.kit_name,
            explicit_tray_id=req.tray_id,
            explicit_action=req.action,
        )
        if out["status"] == "proposed_kit":
            pid = uuid.uuid4().hex
            with cmd.lock:
                cmd.kit_proposal = {
                    "id": pid,
                    "t": now,
                    "kit_name": out["kit_name"],
                    "items": list(out["items"]),
                    "tray_id": out["tray_id"],
                    "action": out["action"],
                }
            out["proposal_id"] = pid
        else:
            with cmd.lock:
                cmd.kit_proposal = None
        return out

    @router.post("/kit/run")
    def v10_kit_run(req: KitRunReq) -> dict[str, Any]:
        """Executes ONLY the explicitly approved kit proposal through SafeExecutionBoundary."""
        with station.lock:
            with cmd.lock:
                todo, cmd.kit_proposal = cmd.kit_proposal, None
            if todo is None or todo["id"] != req.proposal_id or time.monotonic() - todo["t"] > PROPOSAL_TTL_S:
                raise HTTPException(status_code=409, detail="Đề xuất gói không còn hiệu lực. Anh/chị đề xuất lại.")
            if station.safety.is_stopped_or_cancelled():
                raise HTTPException(status_code=409, detail='Robot đang dừng hoặc E-STOP. Bấm "Xóa E-STOP" hoặc "Reset" trước.')
            if todo["action"] == "pack":
                lbls, _ = _active_sku_maps()
                valid_ids = list(lbls.keys()) if lbls else None
                cmd.kit_registry.save_kit(
                    todo["kit_name"],
                    todo["items"],
                    tray_id=todo["tray_id"],
                    source="studio_confirmed",
                    valid_items=valid_ids,
                )
            home_poses = None
            box_xy_hint = None
            with cmd.lock:
                if todo["action"] == "return" and cmd.last_kit_run:
                    home_poses = cmd.last_kit_run.get("home_poses")
                    bxy = cmd.last_kit_run.get("box_xy")
                    if bxy and len(bxy) >= 2:
                        box_xy_hint = (float(bxy[0]), float(bxy[1]))
            station.running_job = True
            try:
                result = execute_kit_on_station(
                    station,
                    todo["items"],
                    todo["tray_id"],
                    todo["action"],
                    req.observation_mode,
                    home_poses=home_poses,
                    kit_name=todo["kit_name"],
                    box_xy_hint=box_xy_hint,
                )
            finally:
                station.running_job = False
            with cmd.lock:
                if todo["action"] == "pack":
                    packed_ok = [r["obj_id"] for r in result.get("items", []) if r.get("passed")]
                    if packed_ok:
                        cmd.last_kit_run = {
                            "kit_name": todo["kit_name"],
                            "items": packed_ok,
                            "tray_id": todo["tray_id"],
                            "box_xy": result.get("box_xy"),
                            "home_poses": result["home_poses"],
                        }
                        cmd.last_kit_run_t = time.monotonic()
                elif result["all_passed"]:
                    cmd.last_kit_run = None
                elif cmd.last_kit_run:
                    returned_ok = {r["obj_id"] for r in result.get("items", []) if r.get("passed")}
                    remaining = [oid for oid in cmd.last_kit_run.get("items", []) if oid not in returned_ok]
                    if remaining:
                        cmd.last_kit_run["items"] = remaining
                    else:
                        cmd.last_kit_run = None
            return result

    @router.post("/kit/trial_log")
    def v10_kit_trial_log(req: KitTrialLogReq) -> dict[str, Any]:
        entry = cmd.kit_trials.record(**req.model_dump())
        return {"recorded": entry, "trial_summary": cmd.kit_trials.summary()}

    @router.post("/point/corners")
    def v10_point_corners(req: CornersReq) -> dict[str, Any]:
        with cmd.lock:
            try:
                cmd.tracker.set_corners(req.corners or FRONT_CORNERS)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"facing_user": req.corners is None}

    @router.post("/point/frame")
    async def v10_point_frame(request: Request) -> dict[str, Any]:
        """Body: one JPEG from the webcam. It is read in memory and not stored."""
        jpeg = await request.body()
        if len(jpeg) > MAX_WEBCAM_JPEG_BYTES:
            raise HTTPException(status_code=413, detail="Ảnh webcam quá lớn.")
        return await run_in_threadpool(_point, jpeg)

    def _point(jpeg: bytes) -> dict[str, Any]:
        t = time.monotonic()
        try:
            tip = cmd.finger.find(jpeg)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        objects, trays = station.last_scene["objects"], station.last_scene["trays"]
        with cmd.lock:
            cmd.tracker.update(t, tip)
            xy = cmd.tracker.xy
            hold = cmd.tracker.holds[-1] if cmd.tracker.holds else None
        held = hold is not None and hold.end == t
        on: list[dict[str, Any]] = []
        if xy is not None:
            place = hold.xy if held and hold is not None else xy
            tray_id = tray_at(place, trays)
            on = [_spot(item_label(oid), objects[oid]["pos_xyz"], "item") for oid in items_at(place, objects)]
            on += [_spot(tray_label(tray_id), trays[tray_id]["pos"], "tray")] if tray_id else []
        return {"hand": tip is not None, "cursor": table_to_overhead(*xy) if xy else None, "held": held, "on": on}

    def _spot(label: str, pos: Any, kind: str) -> dict[str, Any]:
        return {"label": label, "kind": kind, "at": table_to_overhead(pos[0], pos[1])}

    @router.get("/point/mat", response_class=HTMLResponse)
    def v10_point_mat() -> str:
        """A3 sheet to print: the table as it is now, with the four numbered corners to mark on the webcam picture."""
        if not station.last_scene["trays"] and not station.lock.locked():
            with station.lock:
                station.ensure_env()
        w, h, edge = 390.0, 267.0, 15.0
        per_m = w / (MAT_Y[1] - MAT_Y[0])
        shapes = []
        for tid, tr in station.last_scene["trays"].items():
            a, b = table_to_mat(*tr["pos"][:2])
            colour = {"red": "#c62828", "blue": "#1565c0"}.get(tr["color"], "#444")
            shapes.append(
                f'<circle cx="{a * w:.1f}" cy="{b * h:.1f}" r="{0.07 * per_m:.1f}" fill="none" stroke="{colour}" stroke-width="2.5"/>'
                f'<text x="{a * w:.1f}" y="{b * h + 36:.1f}" fill="{colour}">{escape(tray_label(tid))}</text>'
            )
        for oid, o in station.last_scene["objects"].items():
            a, b = table_to_mat(*o["pos_xyz"][:2])
            half = 0.5 * per_m * max(o["dims_xyz"][:2])
            shapes.append(
                f'<circle cx="{a * w:.1f}" cy="{b * h:.1f}" r="{half:.1f}" fill="#eee" stroke="#222"/>'
                f'<text x="{a * w:.1f}" y="{b * h + half + 7:.1f}">{escape(item_label(oid))}</text>'
            )
        for n, (x, y, dx, dy) in enumerate(((0, 0, 1, 1), (w, 0, -1, 1), (w, h, -1, -1), (0, h, 1, -1)), 1):
            shapes.append(
                f'<path d="M{x} {y + 14 * dy}V{y}H{x + 14 * dx}" fill="none" stroke="#000" stroke-width="1.5"/>'
                f'<text x="{x + 9 * dx}" y="{y + 9 * dy + 3}" font-weight="bold">{n}</text>'
            )
        return (
            "<!doctype html><html lang='vi'><meta charset='utf-8'><title>Tấm lót chỉ tay · V-Mimic</title>"
            "<style>@page{size:A3 landscape;margin:0}body{margin:0}svg{display:block;width:100vw;max-height:100vh}"
            "text{font:7px sans-serif;text-anchor:middle}</style>"
            f"<svg viewBox='{-edge} {-edge} {w + 2 * edge} {h + 2 * edge}'>{''.join(shapes)}</svg></html>"
        )
