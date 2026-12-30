"""
V-Mimic v10.2 (Round 2 MVP) — 3-Item Equipment Kit Studio Engine
------------------------------------------------------------------
Turns the standalone CLI kit prototype (`benchmark_kit_prototype.py`) into a
safe, reusable Studio capability:
  * `KitRegistry`: thread-safe named-kit persistence (`outputs/v10_1_kits/kits.json`).
  * `KitTrialLogger`: logs 5-person x 2-kit acceptance trials against Slide 16
    targets (>= 90% pointing accuracy, < 3000 ms response, 0 premature motion).
  * `parse_kit_command()`: matches Vietnamese multi-item speech + pointing holds
    ("Gói Gia đình gồm cái này, cái này và cái này, bỏ vào đây"), explicit item
    lists, named-kit recall ("Đóng Gói Gia đình" / "Combo Văn phòng" / "Bộ Doanh nghiệp"),
    and kit reverse ("Làm ngược lại"). NEVER moves the robot and NEVER silently
    substitutes a missing or unspecified tray.
  * `KitSlotExecutive(AutonomousStationExecutive)`: packs 1–4 items cleanly into a
    real 22x14 cm kit box (`kit_box_mode=True`) and returns them LIFO to their
    observed home poses with ZERO privileged reads in `RGB_CAMERA_PERCEPTION`.
  * `ensure_kit_skills_verified()`: certifies kit skills through `VerifiedSkillVault`
    before execution.
"""

from __future__ import annotations

import json
import math
import re
import threading
import time
import unicodedata
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import numpy as np

from .active_clarifier import ClarificationState
from .benchmark_two_way import _taught_skill
from .formal_verifier import MAX_RETRIES
from .object_centric_skill import (
    CONTROL_TICK_S,
    ObjectCentricSkill,
    plan_reanchored_waypoints,
    segment_steps,
    wrap_angle,
)
from .perception import ObservationMode
from .pointing import Hold, items_at, tray_at
from .recovery_bt import AutonomousStationExecutive
from .station_commands import (
    AFTER_WORD_S,
    BEFORE_WORD_S,
    ITEM_WORDS,
    RECENT_S,
    SPEECH_LAG_S,
    Scene,
    item_label,
    tray_label,
)
from .vnpt_station_env import (
    ITEM_SPECS,
    KIT_BOX_HALF_XY,
    KIT_BOX_XY,
    SceneConfig,
    VNPTStationEnv,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_KIT_DIR = ROOT_DIR / "outputs" / "v10_1_kits"
VALID_KIT_ITEMS: tuple[str, ...] = ("vnpt_modem", "power_adapter", "cable_pack", "sim_kit")
DEFAULT_KIT_ITEMS: tuple[str, ...] = ("vnpt_modem", "power_adapter", "cable_pack")
MAX_KIT_ITEMS = 4
MIN_KIT_ITEMS = 1
RETURN_TOLERANCE_M = 0.02

# Real 22x14 cm kit box geometry & gentle packing control constants
BOX_XY: tuple[float, float] = KIT_BOX_XY
BOX_HALF_XY: tuple[float, float] = KIT_BOX_HALF_XY
KIT_CARRY_SPEED_MPS = 0.20
KIT_APPROACH_SPEED_MPS = 0.50
KIT_TURN_SPEED_RAD_S = 0.70
KIT_FINGER_CLEARANCE_M = 0.008
KIT_PLACE_LOWER_M = 0.005

# Exclude single-item noun phrases ("bộ phát", "bộ sạc", "bộ sim", "bộ nguồn", "gói sim", "gói cáp") from kit prefixes
_KIT_PREFIX = r"(?:gói(?!\s+(?:sim|cáp|nguồn|modem)\b)|combo|bộ(?!\s+(?:phát|sạc|sim|nguồn|cáp)\b))"
_KIT_NAME_RE = re.compile(
    rf"\b(?P<name>{_KIT_PREFIX}\s+[^,.;:!?]+?)(?=\s+(?:gồm|bao gồm|có|lấy|gồm có|vào|vô|bỏ|đặt|để|sang|qua)\b|[,.;:!?]|$)",
    re.IGNORECASE,
)
_KIT_CREATE_RE = re.compile(rf"\b{_KIT_PREFIX}\b.*\b(?:gồm|bao gồm|có)\b", re.IGNORECASE)
_KIT_CALL_RE = re.compile(
    rf"\b(?:đóng|xếp|chuẩn bị|làm|lấy)\s+(?P<prefix>{_KIT_PREFIX})\s+(?P<name>[^,.;:!?]+)",
    re.IGNORECASE,
)
_KIT_REVERSE_RE = re.compile(r"\b(?:ngược lại|đảo lại|trả gói|trả về chỗ cũ|chỗ cũ|hoàn tác|khách hủy)\b", re.IGNORECASE)
_POINTER_TOKEN_RE = re.compile(r"\b(?:cái|món|cục|gói|bộ|thứ|đồ|hộp)\s+(?:này|đó|kia|ấy|đấy)\b", re.IGNORECASE)
_ITEM_TOKEN_RE = re.compile(
    r"\b(?:" + "|".join(f"(?P<{oid}>{words})" for oid, words in ITEM_WORDS.items()) + r")\b",
    re.IGNORECASE,
)
# Preposition- or tray-noun-guarded tray hint regex: matches "vào đây"/"vào hộp này"/"khay đỏ", never "cái đó"/"cái kia"
_TRAY_HINT_RE = re.compile(
    r"\b(?:"
    r"(?:khay|thùng|rổ|bên|màu)(?:\s+màu)?(?:\s+bên)?\s+(?P<word_noun>đỏ|xanh|trái|phải|đây|đó|kia|này)"
    r"|hộp(?:\s+màu)?(?:\s+bên)?\s+(?P<word_box>đỏ|xanh|trái|phải)"
    r"|(?:vào|vô|sang|qua|đến|tới|lên|về)\s+(?:trong\s+)?(?:khay|hộp|thùng|rổ|bên|chỗ|ô)?\s*(?P<word_prep>đỏ|xanh|trái|phải|đây|đó|kia|này)"
    r")\b",
    re.IGNORECASE,
)


@dataclass
class KitSpec:
    kit_name: str
    items: list[str]
    tray_id: str = "tray_red"
    created_utc: str = ""
    source: str = "studio_proposal"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _normalize_kit_key(name: str) -> str:
    raw = re.sub(r"\s+", " ", (name or "").strip()).lower().replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", raw)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


class KitRegistry:
    """Thread-safe JSON persistence for named equipment kits."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else (DEFAULT_KIT_DIR / "kits.json")
        self._lock = threading.Lock()

    def _load_unlocked(self) -> dict[str, dict[str, Any]]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_unlocked(self, data: dict[str, dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def save_kit(
        self,
        kit_name: str,
        items: Sequence[str],
        tray_id: str = "tray_red",
        source: str = "studio",
        valid_items: Sequence[str] | None = None,
    ) -> KitSpec:
        clean_name = re.sub(r"\s+", " ", (kit_name or "").strip())
        if not clean_name:
            raise ValueError("Tên gói không được để trống.")
        allowed = set(valid_items) if valid_items is not None else set(VALID_KIT_ITEMS)
        dedup_items: list[str] = []
        for oid in items:
            if oid not in allowed:
                raise ValueError(f"Thiết bị không hợp lệ: {oid}")
            if oid not in dedup_items:
                dedup_items.append(oid)
        if not (MIN_KIT_ITEMS <= len(dedup_items) <= MAX_KIT_ITEMS):
            raise ValueError(f"Một gói cần {MIN_KIT_ITEMS}–{MAX_KIT_ITEMS} món khác nhau.")
        spec = KitSpec(
            kit_name=clean_name,
            items=dedup_items,
            tray_id=tray_id,
            created_utc=datetime.now(timezone.utc).isoformat(),
            source=source,
        )
        key = _normalize_kit_key(clean_name)
        with self._lock:
            data = self._load_unlocked()
            for old_k in [k for k in data if _normalize_kit_key(k) == key and k != key]:
                del data[old_k]
            data[key] = spec.to_dict()
            self._save_unlocked(data)
        return spec

    def get_kit(self, kit_name: str) -> KitSpec | None:
        key = _normalize_kit_key(kit_name)
        with self._lock:
            data = self._load_unlocked()
            raw = data.get(key)
            if raw is None:
                for k, v in data.items():
                    if _normalize_kit_key(k) == key:
                        raw = v
                        break
        if not isinstance(raw, dict):
            return None
        return KitSpec(**raw)

    def list_kits(self) -> list[dict[str, Any]]:
        with self._lock:
            data = self._load_unlocked()
        return list(data.values())

    def delete_kit(self, kit_name: str) -> bool:
        key = _normalize_kit_key(kit_name)
        with self._lock:
            data = self._load_unlocked()
            matched = [k for k in data if k == key or _normalize_kit_key(k) == key]
            if not matched:
                return False
            for k in matched:
                del data[k]
            self._save_unlocked(data)
        return True


class KitTrialLogger:
    """Append-only JSONL logger for Round 2 5-person x 2-kit human acceptance trials."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else (DEFAULT_KIT_DIR / "human_trials.jsonl")
        self._lock = threading.Lock()

    def record(
        self,
        *,
        participant_id: str,
        kit_name: str,
        n_items: int,
        pointing_hits: int,
        pointing_total: int,
        response_ms: float,
        motion_before_confirm: int = 0,
        packed_ok: bool = False,
        returned_ok: bool | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        entry = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "participant_id": participant_id.strip(),
            "kit_name": kit_name.strip(),
            "n_items": int(n_items),
            "pointing_hits": int(pointing_hits),
            "pointing_total": int(pointing_total),
            "response_ms": round(float(response_ms), 1),
            "motion_before_confirm": int(motion_before_confirm),
            "packed_ok": bool(packed_ok),
            "returned_ok": None if returned_ok is None else bool(returned_ok),
            "notes": notes.strip()[:300],
        }
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def summary(self) -> dict[str, Any]:
        rows: list[dict[str, Any]] = []
        with self._lock:
            if self.path.exists():
                for line in self.path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        if not rows:
            return {
                "total_trials": 0,
                "participants": 0,
                "pointing_accuracy_pct": None,
                "max_response_ms": None,
                "total_premature_motions": 0,
                "acceptance_targets": {
                    "min_pointing_accuracy_pct": 90.0,
                    "max_response_ms": 3000.0,
                    "max_premature_motions": 0,
                },
                "meets_targets": False,
            }
        hits = sum(int(r.get("pointing_hits", 0)) for r in rows)
        total_pt = sum(int(r.get("pointing_total", 0)) for r in rows)
        acc = round(100.0 * hits / total_pt, 1) if total_pt > 0 else None
        max_ms = max(float(r.get("response_ms", 0.0)) for r in rows)
        premature = sum(int(r.get("motion_before_confirm", 0)) for r in rows)
        participants = len({str(r.get("participant_id", "")) for r in rows if r.get("participant_id")})
        return {
            "total_trials": len(rows),
            "participants": participants,
            "pointing_hits": hits,
            "pointing_total": total_pt,
            "pointing_accuracy_pct": acc,
            "max_response_ms": round(max_ms, 1),
            "total_premature_motions": premature,
            "acceptance_targets": {
                "min_pointing_accuracy_pct": 90.0,
                "max_response_ms": 3000.0,
                "max_premature_motions": 0,
            },
            "meets_targets": bool(
                (acc is None or acc >= 90.0) and max_ms < 3000.0 and premature == 0
            ),
        }


def _resolve_tray_word(word: str, trays: dict[str, dict[str, Any]]) -> str | None:
    w = word.lower()
    if w == "đỏ":
        return "tray_red" if "tray_red" in trays else None
    if w == "xanh":
        return "tray_blue" if "tray_blue" in trays else None
    if w in ("trái", "phải") and trays:
        ordered = sorted(trays.items(), key=lambda kv: float(kv[1]["pos"][1]), reverse=True)
        return ordered[0][0] if w == "trái" else ordered[-1][0]
    return None


def _hold_at_word_time(holds: Sequence[Hold], now: float, age_s: float | None) -> Hold | None:
    if not holds:
        return None
    if age_s is None:
        return holds[-1]
    t_word = now - float(age_s) - SPEECH_LAG_S
    matches = [h for h in holds if h.start - AFTER_WORD_S <= t_word <= h.end + BEFORE_WORD_S]
    if not matches:
        return None
    return min(matches, key=lambda h: abs(0.5 * (h.start + h.end) - t_word))


def _match_holds_to_pointers(
    text: str,
    scene: Scene,
    pointer_spans: list[re.Match[str]],
    word_ages_s: Sequence[float] | None,
) -> tuple[list[str], list[str]]:
    """Matches N sequential 'cái này' tokens to N item-only pointing holds in chronological order."""
    if not pointer_spans:
        return [], []
    # Filter to holds landing on tabletop items BEFORE slicing so a trailing tray hold never drops the 1st item
    item_holds = [h for h in sorted(scene.holds, key=lambda h: h.start) if items_at(h.xy, scene.objects)]
    if not item_holds:
        return [], []
    if word_ages_s is not None:
        chosen: list[Hold] = []
        for m in pointer_spans:
            word_idx = len(text[: m.start()].split())
            age = word_ages_s[min(word_idx, len(word_ages_s) - 1)] if word_ages_s else None
            h = _hold_at_word_time(item_holds, scene.now, age)
            if h is not None:
                chosen.append(h)
    else:
        recent = [h for h in item_holds if scene.now - h.end <= RECENT_S]
        chosen = recent[-len(pointer_spans) :] if len(recent) >= len(pointer_spans) else recent

    items: list[str] = []
    ambiguous: list[str] = []
    for h in chosen:
        found = items_at(h.xy, scene.objects)
        if len(found) == 1:
            if found[0] not in items:
                items.append(found[0])
        elif len(found) > 1:
            ambiguous.extend(item_label(o) for o in found if item_label(o) not in ambiguous)
    return items, ambiguous


def _extract_kit_name(text: str) -> str:
    m = _KIT_NAME_RE.search(text)
    if m:
        raw = m.group("name").strip()
        return raw[:1].upper() + raw[1:] if raw else "Gói thiết bị"
    m_call = _KIT_CALL_RE.search(text)
    if m_call:
        prefix = m_call.group("prefix").strip()
        raw = m_call.group("name").strip()
        full = f"{prefix} {raw}"
        return full[:1].upper() + full[1:]
    return "Gói Gia đình"


def parse_kit_command(
    text_vi: str,
    scene: Scene,
    registry: KitRegistry,
    word_ages_s: Sequence[float] | None = None,
    *,
    last_kit_run: dict[str, Any] | None = None,
    explicit_items: Sequence[str] | None = None,
    explicit_kit_name: str | None = None,
    explicit_tray_id: str | None = None,
    explicit_action: str | None = None,
) -> dict[str, Any]:
    """Parses a Vietnamese kit creation/recall/reverse command WITHOUT moving the robot."""
    t0 = time.perf_counter()
    text = (text_vi or "").strip()
    kit_name = (explicit_kit_name or "").strip() or _extract_kit_name(text)

    def _done(payload: dict[str, Any]) -> dict[str, Any]:
        payload["response_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        payload["motion_executed"] = False
        return payload

    # 1. Reverse last kit run ("Làm ngược lại" / explicit action="return")
    if explicit_action == "return" or (_KIT_REVERSE_RE.search(text) and not explicit_items):
        if not last_kit_run or not last_kit_run.get("items"):
            return _done({
                "status": "ask",
                "action": "return",
                "kit_name": kit_name,
                "items": [],
                "tray_id": explicit_tray_id if explicit_tray_id in scene.trays else None,
                "ambiguous_items": [],
                "message_vi": "Chưa có gói nào vừa được xếp để trả ngược về chỗ cũ.",
            })
        rev_items = list(last_kit_run["items"])
        labels = ", ".join(item_label(o) for o in rev_items)
        return _done({
            "status": "proposed_kit",
            "action": "return",
            "kit_name": last_kit_run.get("kit_name", kit_name),
            "items": rev_items,
            "tray_id": last_kit_run.get("tray_id", "tray_red"),
            "ambiguous_items": [],
            "message_vi": (
                f"Xác nhận trả {last_kit_run.get('kit_name', 'gói')} ({labels}) về vị trí ban đầu theo thứ tự ngược lại?"
            ),
        })

    # 2. Resolve tray strictly from explicit arg, preposition/noun-guarded speech, or pointing hold (NO silent fallback!)
    tray_id: str | None = None
    missing_tray_hint: str | None = None
    tray_matches = list(_TRAY_HINT_RE.finditer(text))
    if explicit_tray_id is not None:
        if explicit_tray_id in scene.trays:
            tray_id = explicit_tray_id
        else:
            missing_tray_hint = tray_label(explicit_tray_id)
    if tray_id is None and missing_tray_hint is None:
        tray_holds = [h for h in sorted(scene.holds, key=lambda h: h.start) if tray_at(h.xy, scene.trays)]
        for tm in reversed(tray_matches):
            word = (tm.group("word_noun") or tm.group("word_box") or tm.group("word_prep") or "").lower()
            if not word:
                continue
            if word in ("đây", "đó", "kia", "này"):
                if word_ages_s is not None:
                    w_idx = len(text[: tm.start()].split())
                    age = word_ages_s[min(w_idx, len(word_ages_s) - 1)] if word_ages_s else None
                    h_tr = _hold_at_word_time(tray_holds, scene.now, age)
                    if h_tr is not None:
                        tray_id = tray_at(h_tr.xy, scene.trays)
                elif tray_holds:
                    recent_tr = [h for h in tray_holds if scene.now - h.end <= RECENT_S]
                    if recent_tr:
                        tray_id = tray_at(recent_tr[-1].xy, scene.trays)
            else:
                resolved = _resolve_tray_word(word, scene.trays)
                if resolved is not None:
                    tray_id = resolved
                else:
                    missing_tray_hint = f"khay {word}" if word in ("đỏ", "xanh") else f"khay bên {word}"
            if tray_id or missing_tray_hint:
                break

    # 3. Resolve items: click fallback -> named kit recall -> explicit names -> multi-point holds
    allowed_items = set(scene.objects.keys()) | set(VALID_KIT_ITEMS)
    if scene.item_aliases:
        allowed_items |= set(scene.item_aliases.keys())
    items: list[str] = []
    ambiguous: list[str] = []
    if explicit_items:
        for oid in explicit_items:
            if oid in allowed_items and oid not in items:
                items.append(oid)
    else:
        # Check saved kit recall first when sentence doesn't contain "gồm"
        if not _KIT_CREATE_RE.search(text):
            saved = registry.get_kit(kit_name)
            if saved is not None:
                items = list(saved.items)
                if tray_id is None and missing_tray_hint is None:
                    if saved.tray_id in scene.trays:
                        tray_id = saved.tray_id
                    else:
                        missing_tray_hint = tray_label(saved.tray_id)

        if not items:
            # Explicit item names in text (supports custom enterprise SKU voice aliases!)
            item_token_re = _ITEM_TOKEN_RE
            if scene.item_aliases:
                merged_words = dict(ITEM_WORDS)
                merged_words.update(scene.item_aliases)
                item_token_re = re.compile(
                    r"\b(?:" + "|".join(f"(?P<{oid}>{words})" for oid, words in merged_words.items()) + r")\b",
                    re.IGNORECASE,
                )
            for m_it in item_token_re.finditer(text):
                oid = m_it.lastgroup
                if oid and oid not in items:
                    items.append(oid)

        if not items:
            # Multi-item speech + pointing holds ("gồm cái này, cái này và cái này, bỏ vào đây")
            # Exclude pointer tokens already consumed as a tray hint (e.g., "vào hộp này")
            tray_spans = [tm.span() for tm in tray_matches]
            ptr_spans = [
                pm
                for pm in _POINTER_TOKEN_RE.finditer(text)
                if not any(a <= pm.start() < b for a, b in tray_spans)
            ]
            items, ambiguous = _match_holds_to_pointers(text, scene, ptr_spans, word_ages_s)

    if ambiguous:
        return _done({
            "status": "ask",
            "action": "pack",
            "kit_name": kit_name,
            "items": items,
            "tray_id": tray_id,
            "ambiguous_items": ambiguous,
            "message_vi": f"Hai món đang đứng sát chỗ tay chỉ ({', '.join(ambiguous)}). Anh/chị chỉ lại rõ hơn hoặc bấm chọn giúp em.",
        })

    if not items:
        return _done({
            "status": "ask",
            "action": "pack",
            "kit_name": kit_name,
            "items": [],
            "tray_id": tray_id,
            "ambiguous_items": [],
            "message_vi": 'Em chưa nhận đủ món trong gói. Anh/chị chỉ từng món khi nói "gồm cái này, cái này..." hoặc bấm chọn trực tiếp.',
        })

    if missing_tray_hint is not None:
        return _done({
            "status": "blocked",
            "action": "pack",
            "kit_name": kit_name,
            "items": items,
            "tray_id": None,
            "ambiguous_items": [],
            "message_vi": f"Camera chưa thấy {missing_tray_hint}. Robot tạm dừng an toàn, không tự ý đổi sang khay khác.",
        })

    if tray_id is None:
        return _done({
            "status": "ask",
            "action": "pack",
            "kit_name": kit_name,
            "items": items,
            "tray_id": None,
            "ambiguous_items": [],
            "message_vi": f"Anh/chị muốn xếp {kit_name} vào khay nào (khay đỏ, khay xanh, hay chỉ tay vào khay)?",
        })

    missing = [item_label(o) for o in items if o not in scene.objects]
    if missing:
        return _done({
            "status": "blocked",
            "action": "pack",
            "kit_name": kit_name,
            "items": items,
            "tray_id": tray_id,
            "ambiguous_items": [],
            "message_vi": f"Chưa thấy trên bàn: {', '.join(missing)}. Robot không chạy.",
        })

    labels = ", ".join(item_label(o) for o in items)
    return _done({
        "status": "proposed_kit",
        "action": "pack",
        "kit_name": kit_name,
        "items": items,
        "tray_id": tray_id,
        "ambiguous_items": [],
        "message_vi": f"Xác nhận {kit_name}: xếp {len(items)} món ({labels}) vào {tray_label(tray_id)}? Nói \"Đồng ý\" hoặc bấm nút để robot bắt đầu.",
    })


def _is_kit_sentence(text_vi: str, registry: KitRegistry) -> bool:
    txt = (text_vi or "").strip().lower()
    if not txt:
        return False
    if _KIT_CREATE_RE.search(txt):
        return True
    if _KIT_CALL_RE.search(txt):
        return True
    if re.search(rf"\b{_KIT_PREFIX}\s+", txt, re.IGNORECASE):
        name = _extract_kit_name(text_vi)
        if (
            registry.get_kit(name) is not None
            or _POINTER_TOKEN_RE.search(txt)
            or len(list(_ITEM_TOKEN_RE.finditer(txt))) >= 2
        ):
            return True
    return False


class KitSlotExecutive(AutonomousStationExecutive):
    """
    Closed-loop executive specialized for multi-item kit packing into a real 22x14 cm
    kit box (`kit_box_mode=True`) and LIFO return to observed home spots.
    Zero global monkeypatching, real parent-box wall verification, and zero privileged
    reads in `RGB_CAMERA_PERCEPTION`.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._slot_mode: Literal["pack", "return"] | None = None
        self._slot_target_key: str | None = None
        self._slot_target_meta: dict[str, Any] | None = None
        self._slot_parent_tray: str = "tray_red"
        self._slot_box_xy: tuple[float, float] = BOX_XY
        self._slot_target_xy: tuple[float, float] = BOX_XY
        self._slot_target_yaw: float = 0.0
        self._slot_item_width: float = 0.05
        self._slot_grasp_long_axis: bool = False

    def _segment_steps(
        self,
        stage: str,
        base_steps: int,
        from_pos: np.ndarray,
        to_pos: np.ndarray,
        speed_scale: float = 1.0,
    ) -> int:
        return segment_steps(
            stage,
            base_steps,
            from_pos,
            to_pos,
            speed_scale,
            carry_speed_mps=KIT_CARRY_SPEED_MPS,
        )

    def _plan_waypoints(self, skill: ObjectCentricSkill, **kwargs: Any) -> list[dict[str, Any]]:
        if self._slot_mode is None:
            return super()._plan_waypoints(skill, **kwargs)

        in_box = self._slot_mode == "pack"
        target_yaw = self._slot_target_yaw
        start = self.env.get_eef_pos()

        raw_dims = kwargs.get("obj_dims")
        dims_ref = raw_dims if (raw_dims is not None and len(raw_dims) >= 2) else skill.object_dims_ref
        cam_len = max(float(dims_ref[0]), float(dims_ref[1])) if len(dims_ref) >= 2 else self._slot_item_width
        cam_wid = min(float(dims_ref[0]), float(dims_ref[1])) if len(dims_ref) >= 2 else self._slot_item_width
        # Floor against static catalog dimensions so LED/edge erosion never under-opens the jaws
        custom_ds = getattr(getattr(self.env, "cfg", None), "custom_item_specs", None) or {}
        spec = custom_ds.get(skill.primary_object_id or "") or ITEM_SPECS.get(skill.primary_object_id or "")
        if spec is not None:
            hs = spec["half_size"]
            nom_len = max(2.0 * float(hs[0]), 2.0 * float(hs[1]))
            nom_wid = min(2.0 * float(hs[0]), 2.0 * float(hs[1]))
            item_len = max(cam_len, nom_len)
            item_wid = max(cam_wid, nom_wid)
        else:
            item_len, item_wid = cam_len, cam_wid
        max_gap = float(self.env.get_gripper_max_gap_m())

        plan_kwargs = dict(kwargs)
        plan_kwargs["obj_dims"] = [item_len, item_wid, float(dims_ref[2]) if len(dims_ref) >= 3 else 0.028]
        if not in_box and item_len <= min(max_gap, 0.079) - 0.014:
            # Include the 4 real kit-box walls (from camera-observed box_xy + static BOX_HALF_XY)
            # for compact items (<= 65 mm) so return grasps automatically rotate +90 deg away from walls!
            nb = dict(plan_kwargs.get("neighbor_objects") or {})
            bx, by = self._slot_box_xy
            hx, hy = BOX_HALF_XY
            wt = 0.005
            nb["__kit_wall_px"] = {"pos_xyz": [bx + hx + wt, by, 0.02], "dims_xyz": [2 * wt, 2 * (hy + wt), 0.034], "yaw_rad": 0.0}
            nb["__kit_wall_nx"] = {"pos_xyz": [bx - hx - wt, by, 0.02], "dims_xyz": [2 * wt, 2 * (hy + wt), 0.034], "yaw_rad": 0.0}
            nb["__kit_wall_py"] = {"pos_xyz": [bx, by + hy + wt, 0.02], "dims_xyz": [2 * (hx + wt), 2 * wt, 0.034], "yaw_rad": 0.0}
            nb["__kit_wall_ny"] = {"pos_xyz": [bx, by - hy - wt, 0.02], "dims_xyz": [2 * (hx + wt), 2 * wt, 0.034], "yaw_rad": 0.0}
            plan_kwargs["neighbor_objects"] = nb

        base_wps = plan_reanchored_waypoints(skill, aligned_kit_pick=True, **plan_kwargs)
        if not base_wps:
            return base_wps

        obj_yaw = float(kwargs.get("obj_yaw", 0.0))

        # For 4-item rotated packing, grasp compact items across their long axis so jaws stay along world Y at PLACE
        pick_yaw = float(base_wps[0]["yaw"])
        if in_box and self._slot_grasp_long_axis and item_len <= max_gap - 0.012:
            pick_yaw = wrap_angle(obj_yaw + math.pi / 2.0)
            while pick_yaw > math.pi / 2.0:
                pick_yaw -= math.pi
            while pick_yaw < -math.pi / 2.0:
                pick_yaw += math.pi

        # Compute actual grasped width perpendicular to pick_yaw (handles +90 deg neighbor/wall-avoiding return grasps!)
        # item_len / item_wid are already floored against catalog ITEM_SPECS, so no extra inflation is needed.
        rel_yaw = wrap_angle(pick_yaw - obj_yaw)
        eff_span = abs(math.sin(rel_yaw)) * item_len + abs(math.cos(rel_yaw)) * item_wid
        eff_span = min(max(eff_span, self._slot_item_width), max_gap - 0.002)

        jaw_clear = 0.006 if not in_box else KIT_FINGER_CLEARANCE_M
        travel = self.env.gap - 0.004
        jaw = float(
            np.clip(
                2.0 * (self.env.gap - 0.006 - eff_span / 2.0 - jaw_clear) / travel - 1.0,
                -1.0,
                -0.05,
            )
        )

        out: list[dict[str, Any]] = []
        for wp in base_wps:
            wp = dict(wp)
            stage = wp["stage"]
            x, y, z = wp["pos"]
            if stage in ("APPROACH", "GRASP", "LIFT"):
                wp["yaw"] = pick_yaw
            if stage == "APPROACH":
                far = math.dist(start, wp["pos"])
                wp["steps"] = max(
                    wp["steps"],
                    math.ceil(0.5 * math.pi * far / (KIT_APPROACH_SPEED_MPS * CONTROL_TICK_S)),
                )
            if stage in ("TRANSPORT", "PLACE", "RETREAT"):
                place_goal_yaw = target_yaw if in_box else wrap_angle(target_yaw + rel_yaw)
                turn = (place_goal_yaw - pick_yaw + math.pi / 2.0) % math.pi - math.pi / 2.0
                if stage == "TRANSPORT":
                    wp["steps"] = max(
                        wp["steps"],
                        math.ceil(0.5 * math.pi * abs(turn) / (KIT_TURN_SPEED_RAD_S * CONTROL_TICK_S)),
                    )
                wp["yaw"] = float(pick_yaw) + turn
            if stage == "PLACE" and in_box:
                wp["pos"] = [x, y, max(0.025, z - KIT_PLACE_LOWER_M)]
            if stage != "RETREAT" and wp["grip"] < 0.0:
                wp["grip"] = jaw
            if stage == "RETREAT":
                # Leave the kit box cleanly with tight jaw width before opening fingers fully
                out.append({**wp, "pos": [x, y, max(z - 0.02, 0.14)], "grip": jaw})
            out.append(wp)
        return out

    def observe(
        self,
        obs_mode: ObservationMode,
        pixel_noise_std: float = 0.0,
        occlusion_rect: tuple[int, int, int, int] | None = None,
    ) -> dict[str, Any]:
        seen = super().observe(obs_mode, pixel_noise_std=pixel_noise_std, occlusion_rect=occlusion_rect)
        if self._slot_target_key and self._slot_target_meta is not None:
            trays = dict(seen.get("trays") or {})
            trays[self._slot_target_key] = dict(self._slot_target_meta)
            seen["trays"] = trays
        return seen

    def _verify_privileged_placement(self, obj_id: str, target_tray: str) -> dict[str, Any]:
        if self._slot_mode == "pack":
            # Strictly verify against the REAL parent tray/kit-box walls (never virtual slot center!)
            return self.env.verify_task_success(obj_id, self._slot_parent_tray, settle_steps=0)
        if self._slot_mode == "return":
            opos, oyaw = self.env.get_object_pose(obj_id)
            hx, hy, _hz = self.env.items_meta[obj_id]["half_size"]
            tx, ty = self._slot_target_xy
            dist = math.hypot(float(opos[0]) - tx, float(opos[1]) - ty)
            forces_now = self.env.get_contact_forces()
            grip_w = self.env.get_gripper_width()
            min_obj_w = min(float(hx), float(hy)) * 2.0
            gripper_cmd_open = bool(self.env.grip_cmd_norm < 0.0)
            physically_detached = bool(
                gripper_cmd_open
                and (not self.env.is_object_grasped(obj_id))
                and float(forces_now["finger_object_n"]) < 0.25
                and grip_w > (min_obj_w + 0.004)
            )
            resting = bool(0.004 <= float(opos[2]) <= 0.060)
            passed = bool(dist <= RETURN_TOLERANCE_M and resting and physically_detached)
            return {
                "passed": passed,
                "verification_source": "PRIVILEGED_SIM",
                "obj_id": obj_id,
                "target_tray_id": target_tray,
                "placed_in_tray_id": None,
                "obj_pos": [round(float(v), 4) for v in opos],
                "obj_yaw_rad": round(float(oyaw), 4),
                "tray_pos": [round(tx, 4), round(ty, 4), 0.0],
                "dist_to_center_cm": round(dist * 100.0, 2),
                "inside_tray_xy": bool(dist <= RETURN_TOLERANCE_M),
                "full_footprint_contained": bool(dist <= RETURN_TOLERANCE_M),
                "resting_in_tray": resting,
                "gripper_released": gripper_cmd_open,
                "physically_detached": physically_detached,
                "settled_stable": True,
                "finger_object_n": round(float(forces_now["finger_object_n"]), 2),
                "gripper_width_m": round(float(grip_w), 4),
            }
        return super()._verify_privileged_placement(obj_id, target_tray)

    def _verify_camera_placement(
        self,
        post_obs: dict[str, Any],
        obj_id: str,
        target_tray: str,
        fallback_tray_pos: np.ndarray,
        fallback_obj_dims: np.ndarray,
    ) -> dict[str, Any]:
        if self._slot_mode == "pack":
            # Verify against REAL parent kit-box walls (BOX_HALF_XY centered on observed box_xy)
            trays_now = post_obs.get("trays") or {}
            parent_meta = trays_now.get(self._slot_parent_tray)
            bx, by = (
                (float(parent_meta["pos"][0]), float(parent_meta["pos"][1]))
                if parent_meta is not None
                else self._slot_box_xy
            )
            box_obs = dict(post_obs)
            box_trays = dict(trays_now)
            box_trays[self._slot_parent_tray] = {
                **(parent_meta or {}),
                "pos": [bx, by, 0.005],
                "half_xy": [BOX_HALF_XY[0], BOX_HALF_XY[1]],
                "radius": max(BOX_HALF_XY),
            }
            box_obs["trays"] = box_trays
            return super()._verify_camera_placement(
                box_obs,
                obj_id,
                self._slot_parent_tray,
                np.array([bx, by, 0.005], dtype=np.float64),
                fallback_obj_dims,
            )
        if self._slot_mode == "return":
            forces_now = self.env.get_contact_forces()
            grip_w = float(self.env.get_gripper_width())
            gripper_cmd_open = bool(self.env.grip_cmd_norm < 0.0)
            physically_detached = bool(
                gripper_cmd_open
                and (not self.env.is_object_grasped_proprioceptive())
                and float(forces_now["finger_object_n"]) < 0.25
                and grip_w > 0.020
            )
            post_obj = (post_obs.get("objects") or {}).get(obj_id)
            tx, ty = self._slot_target_xy
            if post_obj is None:
                return {
                    "passed": False,
                    "verification_source": "RGB_CAMERA_PERCEPTION",
                    "obj_id": obj_id,
                    "target_tray_id": target_tray,
                    "placed_in_tray_id": None,
                    "obj_pos": None,
                    "obj_yaw_rad": None,
                    "tray_pos": [round(tx, 4), round(ty, 4), 0.0],
                    "dist_to_center_cm": None,
                    "inside_tray_xy": False,
                    "full_footprint_contained": False,
                    "resting_in_tray": False,
                    "gripper_released": gripper_cmd_open,
                    "physically_detached": physically_detached,
                    "settled_stable": True,
                    "finger_object_n": round(float(forces_now["finger_object_n"]), 2),
                    "gripper_width_m": round(grip_w, 4),
                }
            opos = np.asarray(post_obj["pos_xyz"], dtype=np.float64)
            oyaw = float(post_obj.get("yaw_rad", 0.0))
            dist = math.hypot(float(opos[0]) - tx, float(opos[1]) - ty)
            resting = bool(0.004 <= float(opos[2]) <= 0.065)
            # Allow 6 mm camera localization budget over RETURN_TOLERANCE_M on self-check
            cam_ok = bool(dist <= RETURN_TOLERANCE_M + 0.006 and resting and physically_detached)
            return {
                "passed": cam_ok,
                "verification_source": "RGB_CAMERA_PERCEPTION",
                "obj_id": obj_id,
                "target_tray_id": target_tray,
                "placed_in_tray_id": None,
                "obj_pos": [round(float(v), 4) for v in opos],
                "obj_yaw_rad": round(oyaw, 4),
                "tray_pos": [round(tx, 4), round(ty, 4), 0.0],
                "dist_to_center_cm": round(dist * 100.0, 2),
                "inside_tray_xy": bool(dist <= RETURN_TOLERANCE_M + 0.006),
                "full_footprint_contained": bool(dist <= RETURN_TOLERANCE_M + 0.006),
                "resting_in_tray": resting,
                "gripper_released": gripper_cmd_open,
                "physically_detached": physically_detached,
                "settled_stable": True,
                "finger_object_n": round(float(forces_now["finger_object_n"]), 2),
                "gripper_width_m": round(grip_w, 4),
                "camera_confidence": round(float(post_obj.get("confidence", 0.0)), 3),
            }
        return super()._verify_camera_placement(post_obs, obj_id, target_tray, fallback_tray_pos, fallback_obj_dims)

    def execute_kit_slot(
        self,
        skill: ObjectCentricSkill,
        *,
        mode: Literal["pack", "return"],
        parent_tray_id: str,
        box_xy: tuple[float, float],
        target_xy: tuple[float, float],
        target_yaw: float,
        item_width: float,
        observation_mode: ObservationMode,
        bundle_digest: str = "",
        execution_channel: str = "VERIFIED_PRODUCTION",
        on_step_callback: Any = None,
        grasp_long_axis: bool = False,
    ) -> Any:
        slot_key = "__kit_slot" if mode == "pack" else "__kit_home"
        self._slot_mode = mode
        self._slot_target_key = slot_key
        self._slot_parent_tray = parent_tray_id
        self._slot_box_xy = (float(box_xy[0]), float(box_xy[1]))
        self._slot_target_xy = (float(target_xy[0]), float(target_xy[1]))
        self._slot_target_yaw = float(target_yaw)
        self._slot_item_width = float(max(0.032, min(item_width, 0.068)))
        self._slot_grasp_long_axis = bool(grasp_long_axis)
        self._slot_target_meta = {
            "pos": [float(target_xy[0]), float(target_xy[1]), 0.005 if mode == "pack" else 0.0],
            "color": "",
            "category": "slot" if mode == "pack" else "home",
            "radius": 0.07,
            "half_xy": [BOX_HALF_XY[0], BOX_HALF_XY[1]] if mode == "pack" else [0.07, 0.07],
        }
        try:
            return self.execute_skill(
                skill,
                strategy="object_centric",
                observation_mode=observation_mode,
                target_tray_override=slot_key,
                enable_recovery=True,
                record_to_memory=False,
                on_step_callback=on_step_callback,
                bundle_digest=bundle_digest,
                execution_channel=execution_channel,
            )
        finally:
            self._slot_mode = None
            self._slot_target_key = None
            self._slot_target_meta = None
            self._slot_grasp_long_axis = False


def _build_reference_skill(
    oid: str,
    tray_id: str,
    custom_item_specs: dict[str, dict[str, Any]] | None = None,
) -> ObjectCentricSkill:
    if not custom_item_specs and oid in ITEM_SPECS:
        return _taught_skill(oid)
    from .object_centric_skill import collect_teacher_demo, extract_object_centric_skill

    env = VNPTStationEnv(
        SceneConfig(
            seed=1001,
            randomize=False,
            headless=True,
            custom_item_specs=custom_item_specs,
        )
    )
    try:
        skill = extract_object_centric_skill([collect_teacher_demo(env, oid, tray_id)])
    finally:
        env.close()
    if not skill.valid:
        raise RuntimeError(f"Không thể tạo kỹ năng mẫu cho SKU '{oid}'.")
    return skill


def _validate_kit_skill_headless(
    skill: ObjectCentricSkill,
    tray_id: str,
    embodiment: str,
    memory: Any,
    n_val: int = 5,
    custom_item_specs: dict[str, dict[str, Any]] | None = None,
) -> tuple[int, int, list[dict[str, Any]]]:
    n_ok = 0
    s_viol = 0
    fails: list[dict[str, Any]] = []
    for vs in range(2101, 2101 + n_val):
        ve = VNPTStationEnv(
            SceneConfig(
                seed=vs,
                embodiment=embodiment,  # type: ignore[arg-type]
                randomize=True,
                headless=True,
                custom_item_specs=custom_item_specs,
            )
        )
        try:
            ex = AutonomousStationExecutive(ve, failure_memory=memory)
            tr = ex.execute_skill(
                skill,
                strategy="object_centric",
                observation_mode="PRIVILEGED_SIM",
                target_tray_override=tray_id,
                enable_recovery=True,
                record_to_memory=False,
            )
            if tr.passed and tr.safety_violations == 0:
                n_ok += 1
            else:
                fails.append({"seed": vs, "failures": tr.failures_detected, "final_mode": tr.final_mode})
            s_viol += tr.safety_violations
        finally:
            ve.close()
    return n_ok, s_viol, fails


def ensure_kit_skills_verified(
    station: Any,
    items: Sequence[str] = DEFAULT_KIT_ITEMS,
    tray_id: str = "tray_red",
) -> dict[str, dict[str, Any]]:
    """
    Ensures every item in a kit has a vault-backed VERIFIED skill bundle before execution.
    Reuses session-taught verified skills when eligible; otherwise certifies the reference
    object-centric kit skill through `station.vault` (caching verified digests across runs).
    """
    from .studio_v10_router import DEMO_SOURCE, SKILL_VERSION, TaughtSkill

    certified: dict[str, dict[str, Any]] = {}
    ver = getattr(station, "current_skill_version", SKILL_VERSION)
    emb = getattr(station, "embodiment", "vnpt_arm_7dof")

    for oid in items:
        # 1. Reuse operator-taught verified skill if present, vault-eligible, AND checked for this tray
        taught = station.library.get(oid)
        if taught is not None and taught.skill.valid and (emb, tray_id) in taught.checked:
            digest = taught.bundle_digest()
            gate = station.vault.check_execution_eligibility(
                taught.skill.skill_id,
                ver,
                embodiment=emb,
                current_bundle_digest=digest,
            )
            if gate["eligible"] and gate["state"] == "VERIFIED":
                certified[oid] = {
                    "skill": taught.skill,
                    "skill_id": taught.skill.skill_id,
                    "bundle_digest": digest,
                    "vault_state": gate["state"],
                    "channel": gate["channel"],
                    "skill_source": "session_verified",
                }
                continue

        # 2. Build distinct per-(item, tray) kit skill backed by station.vault
        custom_specs = getattr(getattr(station, "env", None), "cfg", None)
        custom_item_specs = getattr(custom_specs, "custom_item_specs", None)
        base_skill = _build_reference_skill(oid, tray_id, custom_item_specs=custom_item_specs)
        kit_skill = replace(
            base_skill,
            skill_id=f"kit_{oid}_{tray_id}_pack",
            skill_name=f"Kit {oid} -> {tray_id}",
        )
        cstate = ClarificationState.from_dict(kit_skill.clarification_state)
        provenance = {
            "demo_ids": [f"kit_ref_{oid}_1001"],
            "demo_source": DEMO_SOURCE,
            "kit_certified": True,
            "target_tray": tray_id,
            "hash": kit_skill.provenance_hash,
        }
        safety_constraints = {
            "learned_force_ceiling_n": kit_skill.learned_force_ceiling_n,
            "max_retries": MAX_RETRIES,
        }
        supported_emb = ["vnpt_arm_7dof", "compact_arm_6dof"]
        kit_taught = TaughtSkill(
            skill=kit_skill,
            clarification=cstate,
            provenance=provenance,
            policy_sha256="",
            supported_embodiments=supported_emb,
            safety_constraints=safety_constraints,
        )
        digest = kit_taught.bundle_digest()

        gate = station.vault.check_execution_eligibility(
            kit_skill.skill_id,
            ver,
            embodiment=emb,
            current_bundle_digest=digest,
        )
        if not (gate["eligible"] and gate["state"] == "VERIFIED"):
            station.vault.register_skill(
                skill_id=kit_skill.skill_id,
                skill_name=kit_skill.skill_name,
                version=ver,
                provenance=provenance,
                supported_embodiments=supported_emb,
                preconditions=kit_skill.preconditions,
                postconditions=kit_skill.postconditions,
                environment_assumptions=["22x14 cm kit box inside overhead RGB-D camera FOV"],
                safety_constraints=safety_constraints,
                skill_artifact=kit_skill.to_dict(),
                disambiguated_rules=cstate.to_dict(),
                policy_checkpoint_path="",
                policy_checkpoint_sha256="",
            )
            n_ok, s_viol, fails = _validate_kit_skill_headless(
                kit_skill, tray_id, emb, station.memory, n_val=5, custom_item_specs=custom_item_specs
            )
            ev = station.vault.evaluate_and_transition(
                kit_skill.skill_id,
                ver,
                n_trials=5,
                n_passed=n_ok,
                safety_violations=s_viol,
                failure_cases=fails,
                min_pass_rate=0.80,
                min_trials=5,
                observation_mode="PRIVILEGED_SIM",
            )
            gate = station.vault.check_execution_eligibility(
                kit_skill.skill_id,
                ver,
                embodiment=emb,
                current_bundle_digest=digest,
            )
            if not gate["eligible"]:
                raise RuntimeError(
                    f"Kit skill {kit_skill.skill_id} failed vault certification ({ev.get('state')}: {gate.get('reason')})"
                )

        kit_taught.checked.add((emb, tray_id))
        if oid not in station.library:
            station.library[oid] = kit_taught

        certified[oid] = {
            "skill": kit_skill,
            "skill_id": kit_skill.skill_id,
            "bundle_digest": digest,
            "vault_state": gate["state"],
            "channel": gate["channel"],
            "skill_source": "vault_certified_kit",
        }
    return certified


def _compute_kit_slots(
    ordered: list[str],
    box_xy: tuple[float, float],
    captured_homes: dict[str, dict[str, Any]],
    gripper_max_gap_m: float = 0.085,
    custom_specs: dict[str, dict[str, Any]] | None = None,
) -> list[tuple[tuple[float, float], float, float, bool]]:
    """
    Computes non-overlapping slot centers `(xy, place_yaw, item_width_m, grasp_long_axis)`
    strictly inside the 22x14 cm kit box. When 4 items require 90 deg rotation, compact items
    are grasped across their long axis so gripper pads remain along world Y (zero X pad overhang
    into neighbors or box walls), while wider items reserve explicit outer-wall pad clearance.
    """
    dims_list: list[tuple[float, float]] = []
    for oid in ordered:
        h = captured_homes.get(oid, {})
        sz = h.get("size")
        cat_spec = (custom_specs or {}).get(oid) or ITEM_SPECS.get(oid)
        hs = cat_spec["half_size"] if cat_spec else (0.028, 0.022, 0.014)
        nom_maj = max(2.0 * float(hs[0]), 2.0 * float(hs[1]))
        nom_min = min(2.0 * float(hs[0]), 2.0 * float(hs[1]))
        if sz and len(sz) >= 2:
            # Never under-estimate physical box dimensions below nominal due to camera depth edge erosion
            lmaj = max(max(float(sz[0]), float(sz[1])), nom_maj)
            lmin = max(min(float(sz[0]), float(sz[1])), nom_min)
        else:
            lmaj, lmin = nom_maj, nom_min
        dims_list.append((lmaj, lmin))

    box_len_x = 2.0 * BOX_HALF_XY[0]
    sum_maj = sum(d[0] for d in dims_list)
    use_rotated = (sum_maj + (len(ordered) + 1) * 0.008) > box_len_x
    bx, by = float(box_xy[0]), float(box_xy[1])

    if not use_rotated:
        slot_lengths = [d[0] for d in dims_list]
        gap = max(0.005, (box_len_x - sum(slot_lengths)) / (len(ordered) + 1))
        x_cursor = bx - BOX_HALF_XY[0]
        slots: list[tuple[tuple[float, float], float, float, bool]] = []
        for (_lmaj, lmin), s_len in zip(dims_list, slot_lengths, strict=True):
            sx = x_cursor + gap + 0.5 * s_len
            x_cursor += gap + s_len
            slots.append(((sx, by), 0.0, lmin, False))
        return slots

    # 90-deg rotated packing: compact items (long <= max_gap - 14 mm) grasp across long axis -> pads stay along world Y!
    slot_lengths = [d[1] for d in dims_list]
    can_long = [d[0] <= min(float(gripper_max_gap_m), 0.079) - 0.014 for d in dims_list]
    n = len(ordered)
    min_gaps = [0.004] * (n + 1)
    for i in range(n):
        if not can_long[i]:
            # Jaws will be along world X: guarantee >= 21 mm clearance on left (clears -X wall even with open jaws)
            # and >= 8 mm on right so the adjacent item's 44 mm jaw pad never nudges this item toward the wall!
            min_gaps[i] = max(min_gaps[i], 0.021)
            min_gaps[i + 1] = max(min_gaps[i + 1], 0.020 if i == n - 1 else 0.008)

    slack = max(0.0, box_len_x - sum(slot_lengths) - sum(min_gaps))
    extra_per_gap = slack / (n + 1)
    gaps = [g + extra_per_gap for g in min_gaps]

    x_cursor = bx - BOX_HALF_XY[0]
    slots = []
    for i, ((lmaj, lmin), s_len) in enumerate(zip(dims_list, slot_lengths, strict=True)):
        sx = x_cursor + gaps[i] + 0.5 * s_len
        x_cursor += gaps[i] + s_len
        if can_long[i]:
            # Grasp across lmaj and place at yaw=0.0 -> item sits rotated 90 deg with pads safely along world Y!
            slots.append(((sx, by), 0.0, lmaj, True))
        else:
            slots.append(((sx, by), math.pi / 2.0, lmin, False))
    return slots


def execute_kit_on_station(
    station: Any,
    items: Sequence[str],
    tray_id: str,
    action: str,
    observation_mode: ObservationMode,
    *,
    home_poses: dict[str, dict[str, Any]] | None = None,
    kit_name: str = "Gói thiết bị",
    box_xy_hint: tuple[float, float] | None = None,
) -> dict[str, Any]:
    """
    Runs a multi-item kit pack or LIFO return sequentially on `station.env`
    strictly through `KitSlotExecutive` + `SafeExecutionBoundary` with vault-backed
    certified kit skills and zero privileged leaks in `RGB_CAMERA_PERCEPTION`.
    """
    env: VNPTStationEnv = station.ensure_env()
    ordered = list(reversed(items)) if action == "return" else list(items)
    cam_only = observation_mode == "RGB_CAMERA_PERCEPTION"

    # Switch station env to real 22x14 cm kit box before packing when not already in kit_box_mode
    if action == "pack" and (not env.cfg.kit_box_mode or env.cfg.kit_box_tray_id != tray_id):
        kit_cfg = replace(
            env.cfg,
            kit_box_mode=True,
            kit_box_tray_id=tray_id,
        )
        env.build(kit_cfg)
        station.refresh_frame()

    # Certify all required kit skills through VerifiedSkillVault before any motion
    certified = ensure_kit_skills_verified(station, items=ordered, tray_id=tray_id)

    exec_agent = KitSlotExecutive(
        env,
        safety_monitor=station.safety,
        detector=station.detector,
        failure_memory=station.memory,
        clarifier=station.clarifier,
    )

    captured_homes: dict[str, dict[str, Any]] = {
        k: dict(v) for k, v in (home_poses or {}).items()
    }
    box_xy: tuple[float, float] = (
        (float(box_xy_hint[0]), float(box_xy_hint[1]))
        if box_xy_hint is not None
        else (BOX_XY if tray_id == "tray_red" else (BOX_XY[0], -BOX_XY[1]))
    )

    # Capture pre-pack home poses & box position strictly using active observation_mode!
    if action == "pack":
        if cam_only:
            obs0 = exec_agent.observe("RGB_CAMERA_PERCEPTION", pixel_noise_std=getattr(station, "pixel_noise_std", 0.0))
            tr0 = (obs0.get("trays") or {}).get(tray_id)
            if tr0 is not None:
                box_xy = (float(tr0["pos"][0]), float(tr0["pos"][1]))
            for oid in ordered:
                det_o = (obs0.get("objects") or {}).get(oid)
                if det_o is not None:
                    captured_homes[oid] = {
                        "xy": [float(det_o["pos_xyz"][0]), float(det_o["pos_xyz"][1])],
                        "yaw": float(det_o["yaw_rad"]),
                        "size": [float(det_o["dims_xyz"][0]), float(det_o["dims_xyz"][1])],
                    }
        else:
            if tray_id in env.trays_meta:
                tp0 = env.trays_meta[tray_id]["pos"]
                box_xy = (float(tp0[0]), float(tp0[1]))
            for oid in ordered:
                if oid in env.items_meta:
                    p, y = env.get_object_pose(oid)
                    dims = env.items_meta[oid]["dims"]
                    captured_homes[oid] = {
                        "xy": [float(p[0]), float(p[1])],
                        "yaw": float(y),
                        "size": [float(dims[0]), float(dims[1])],
                    }
    elif not cam_only and tray_id in env.trays_meta:
        tp0 = env.trays_meta[tray_id]["pos"]
        box_xy = (float(tp0[0]), float(tp0[1]))

    custom_specs = getattr(env.cfg, "custom_item_specs", None)
    slots = _compute_kit_slots(ordered, box_xy, captured_homes, env.get_gripper_max_gap_m(), custom_specs=custom_specs) if action == "pack" else []
    results: list[dict[str, Any]] = []
    final_mode = "SUCCESS"
    peak_n = 0.0

    def _on_step(_s: int, _stage: str, _meta: dict[str, Any]) -> None:
        station.refresh_frame()

    for idx, oid in enumerate(ordered):
        if station.safety.is_stopped_or_cancelled():
            final_mode = "ESTOP" if (station.safety.estop_event.is_set() or station.safety.e_stop_latched) else "SAFE_STOP"
            break

        cert_info = certified[oid]
        skill: ObjectCentricSkill = cert_info["skill"]

        grasp_long = False
        if action == "pack":
            slot_xy, slot_yaw, item_w, grasp_long = slots[idx]
            mode_arg: Literal["pack", "return"] = "pack"
        else:
            home = captured_homes.get(oid)
            if home is None:
                results.append({
                    "obj_id": oid,
                    "label_vi": item_label(oid),
                    "skill_source": cert_info["skill_source"],
                    "vault_state": cert_info["vault_state"],
                    "passed": False,
                    "final_mode": "SAFE_STOP",
                    "peak_transient_force_n": 0.0,
                    "back_error_cm": None,
                })
                final_mode = "PARTIAL"
                continue
            slot_xy = (float(home["xy"][0]), float(home["xy"][1]))
            slot_yaw = float(home.get("yaw", 0.0))
            sz = home.get("size")
            if sz and len(sz) >= 2:
                item_w = min(float(sz[0]), float(sz[1]))
            else:
                cat_spec = (custom_specs or {}).get(oid) or ITEM_SPECS.get(oid)
                hs = cat_spec["half_size"] if cat_spec else (0.028, 0.022, 0.014)
                item_w = min(2.0 * float(hs[0]), 2.0 * float(hs[1]))
            mode_arg = "return"

        trace = exec_agent.execute_kit_slot(
            skill,
            mode=mode_arg,
            parent_tray_id=tray_id,
            box_xy=box_xy,
            target_xy=slot_xy,
            target_yaw=slot_yaw,
            item_width=item_w,
            observation_mode=observation_mode,
            bundle_digest=cert_info["bundle_digest"],
            execution_channel=cert_info["channel"],
            on_step_callback=_on_step,
            grasp_long_axis=grasp_long,
        )
        peak_n = max(peak_n, float(trace.peak_transient_force_n))
        ok = bool(trace.passed)
        back_err_cm: float | None = None
        if action == "return" and oid in captured_homes:
            if cam_only:
                v_pos = (trace.final_verdict or {}).get("obj_pos")
                if v_pos is not None:
                    dist = math.hypot(
                        float(v_pos[0]) - float(captured_homes[oid]["xy"][0]),
                        float(v_pos[1]) - float(captured_homes[oid]["xy"][1]),
                    )
                    back_err_cm = round(dist * 100.0, 2)
            else:
                p_after, _ = env.get_object_pose(oid)
                dist = math.hypot(
                    float(p_after[0]) - float(captured_homes[oid]["xy"][0]),
                    float(p_after[1]) - float(captured_homes[oid]["xy"][1]),
                )
                back_err_cm = round(dist * 100.0, 2)
                ok = bool(dist <= RETURN_TOLERANCE_M and trace.passed)

        results.append({
            "obj_id": oid,
            "label_vi": item_label(oid),
            "skill_id": cert_info["skill_id"],
            "skill_source": cert_info["skill_source"],
            "vault_state": cert_info["vault_state"],
            "bundle_digest": cert_info["bundle_digest"],
            "passed": ok,
            "final_mode": trace.final_mode,
            "peak_transient_force_n": round(float(trace.peak_transient_force_n), 2),
            "back_error_cm": back_err_cm,
        })
        if trace.final_mode in ("ESTOP", "SAFE_PAUSE_HUMAN", "SAFE_STOP", "ABORT_FAULT") and not trace.passed:
            final_mode = trace.final_mode
            break

    if not station.safety.is_stopped_or_cancelled():
        exec_agent.step_aside(station.refresh_frame)
    station.refresh_frame()

    n_ok = sum(1 for r in results if r["passed"])
    if final_mode == "SUCCESS" and n_ok < len(ordered):
        final_mode = "PARTIAL"
    return {
        "kit_name": kit_name,
        "action": action,
        "tray_id": tray_id,
        "box_xy": [round(float(box_xy[0]), 4), round(float(box_xy[1]), 4)],
        "kit_box_mode": bool(env.cfg.kit_box_mode),
        "requested_items": ordered,
        "completed_count": n_ok,
        "total_items": len(ordered),
        "all_passed": n_ok == len(ordered),
        "final_mode": final_mode,
        "peak_transient_force_n": round(peak_n, 2),
        "home_poses": captured_homes,
        "items": results,
    }
