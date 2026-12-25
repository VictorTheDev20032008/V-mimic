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
        self.last_move: dict[str, Any] | None = None
        self.forget()

    def forget(self) -> None:
        """The scene was rebuilt: earlier commands no longer describe it."""
        with self.lock:
            self.proposal: dict[str, Any] | None = None
            self.draft: tuple[float, str | None, str | None] = (0.0, None, None)
            self.last_move = None
            self.tracker.clear()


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

    @router.post("/command")
    def v10_command(req: CommandReq) -> dict[str, Any]:
        if says_stop(req.text_vi):  # first of all, and without waiting for any job
            station.safety.trigger_estop("Spoken stop command")
            with cmd.lock:
                cmd.proposal = None
            return {"status": "stop", "message_vi": 'Đã dừng khẩn cấp. Bấm "Xóa E-STOP" khi an toàn để robot chạy lại.'}
        now = time.monotonic()
        if not station.last_scene["trays"] and not station.lock.locked():
            with station.lock:
                station.ensure_env()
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
            )
        reply = understand(req.text_vi, scene, req.word_ages_s)

        if station.lock.locked():
            return {"status": "busy", "message_vi": 'Robot đang bận, lúc này chỉ nhận lệnh "dừng".'}

        with cmd.lock:
            waiting = cmd.proposal if cmd.proposal and now - cmd.proposal["t"] < PROPOSAL_TTL_S else None
            if reply.status == "yes":
                if waiting is None:
                    return {"status": "ask", "message_vi": "Không có lệnh nào đang chờ đồng ý."}
                return {"status": "approved", "message_vi": "", "proposal_id": waiting["id"]}
            if reply.status == "rule":  # the page passes it on to /clarify, which changes the skill taught last
                latest = station.current_skill.primary_object_id if station.current_skill is not None else None
                if latest is None or reply.obj_id not in (None, latest):
                    only = f" Món vừa dạy là {item_label(latest)}." if latest else ""
                    return {"status": "blocked", "message_vi": f"Quy tắc lâu dài chỉ đổi được cho món vừa dạy.{only}"}
                return _reply(reply)
            if reply.status == "not_understood":  # maybe background talk: keep whatever is waiting
                return _reply(reply)
            cmd.proposal = None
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
