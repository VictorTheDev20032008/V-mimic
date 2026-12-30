"""
V-Mimic v10.1 — One-time station commands from speech plus pointing
------------------------------------------------------------------
"Chuyển modem sang khay xanh", "bỏ cái này vào đây" (while pointing), "làm ngược lại", "dừng".

`understand()` only works out what was meant. It never moves the robot: a complete command comes back as
status "proposed" and the station asks staff to approve it. Anything unclear comes back as a question.
Lasting rules ("từ nay luôn...") are not handled here; they belong to the existing /clarify step.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from .active_clarifier import predict_tray_for_hypothesis
from .goal_teaching import TRAY_LABELS_VI
from .pointing import TRAY_RADIUS_M, Hold, items_at, tray_at
from .vnpt_station_env import ITEM_SPECS

ITEM_WORDS = {
    "vnpt_modem": r"modem|mô[ -]?đem|mô[ -]?đen|router|bộ phát|cục phát|wi-?fi",
    "power_adapter": r"nguồn|adapter|cục sạc|bộ sạc",
    "cable_pack": r"cáp|dây mạng|dây lan",
    "sim_kit": r"sim",
}
TRAY_WORD_RULES = {
    "đỏ": "ALWAYS_COLOR_RED",
    "xanh": "ALWAYS_COLOR_BLUE",
    "trái": "ALWAYS_SIDE_LEFT",
    "phải": "ALWAYS_SIDE_RIGHT",
}

_THIS = r"(?:này|đó|kia|ấy|đấy|đây)"
_TO_WORDS = ("vào", "vô", "sang", "qua", "về", "đến", "tới", "lên", "xuống")
_STOP = re.compile(r"\b(?:dừng|ngừng|ngưng|stop|khẩn cấp|đứng lại|đứng yên)\b")
# "luôn" before a verb means "always"; at the end of a sentence it only means "right away".
_LASTING = re.compile(
    r"\b(?:từ nay|từ giờ|lúc nào cũng|mọi lần|mặc định|theo lời nói|theo bài đã dạy|luôn(?= (?!đi\b|nhé\b|nha\b|ạ\b)\w))\b"
)
_REVERSE = re.compile(r"\b(?:ngược lại|đảo lại|chỗ cũ|như cũ|hoàn tác|trả lại|trả về|quay lại)\b")
_NEGATION = re.compile(r"\b(?:không|đừng|hủy|huỷ|khoan|chưa)\b")
_POLITE_END = re.compile(r" (?:có )?(?:được|đúng|phải) (?:không|chưa)(?: ạ| nhỉ| em)?$")
_POLITE_FILLER = re.compile(r"\b(?:ạ|nhé|nha|rồi|em|anh|chị|robot|ơi|vậy|đã|luôn|thế)\b")
_FILLER = re.compile(r"\b(?:ạ|nhé|nha|đi|rồi|em|anh|chị|robot|ơi|vậy|đã|luôn|lệnh|thế)\b")
_CANCEL_PHRASE = re.compile(
    r"^(?:thôi\s+)?(?:bỏ(?:\s+(?:cái\s+)?lệnh(?:\s+này)?)?\s+(?:đi|qua)|bỏ\s+(?:cái\s+)?lệnh(?:\s+này)?|(?:hủy|huỷ)\s+bỏ(?:\s+(?:cái\s+)?lệnh(?:\s+này)?)?|(?:hủy|huỷ)\s+(?:cái\s+)?lệnh(?:\s+này)?)$"
)
_YES = {"đúng", "đồng ý", "ok", "oke", "okay", "ừ", "ừm", "làm", "chạy", "được", "xác nhận", "chính xác", "phải", "vâng", "dạ", "có"}
_NO = {"không", "không phải", "không đúng", "sai", "nhầm", "thôi", "hủy", "huỷ", "khoan", "đừng", "không làm", "chưa", "bỏ đi", "bỏ qua", "bỏ lệnh", "bỏ lệnh đi", "hủy bỏ", "huỷ bỏ"}
# Speech recognition often writes "khay" as a more common word that sounds alike (word count stays the same).
_MISHEARD_TRAY = re.compile(rf"\b(?:khai|khây|khoai|cay)(?= (?:đỏ|xanh|trái|phải|{_THIS})\b)")

_ITEM_NAME = re.compile(
    r"\b(?:" + "|".join(f"(?P<{oid}>{words})" for oid, words in ITEM_WORDS.items()) + rf")\b(?P<this> {_THIS}\b)?"
)
_ITEM_THIS = re.compile(rf"\b(?:cái|món|cục|gói|bộ|thứ|đồ|hộp) {_THIS}\b")
_ITEM_IT = re.compile(r"\bnó\b")
_MANY = re.compile(r"\b(?:tất cả|mọi món|các món|cả hai|hết)\b")
_TRAY = re.compile(
    rf"\b(?:(?P<prep>từ|khỏi|ở|trong|{'|'.join(_TO_WORDS)}|để|đặt|bỏ) )?(?:trong )?(?:cái )?(?:"
    r"(?:khay|hộp|thùng|rổ|bên|màu)(?: màu)?(?: bên)? (?P<word>đỏ|xanh|trái|phải)(?P<this> " + _THIS + r"\b)?"
    rf"|(?P<box>khay|thùng|rổ|bên|chỗ|ô|hộp|cái) (?P<ptr>{_THIS}|còn lại|khác)"
    r"|(?P<bare>đỏ|xanh|trái|phải|đây|đó|kia))\b"
)
_POINT_ONLY = re.compile(rf"(?:ở )?{_THIS}(?: {_THIS})?")

HOW_TO_SAY_VI = 'Anh/chị thử nói: "chuyển modem sang khay xanh", hoặc chỉ tay và nói "bỏ cái này vào đây".'
SPEECH_LAG_S = 0.5  # a word reaches the screen about this long after it is said (estimate, not measured on staff)
BEFORE_WORD_S = 2.0
AFTER_WORD_S = 0.5
RECENT_S = 20.0  # typed commands have no word times: use what was pointed at recently


@dataclass
class Scene:
    """What the station knows when the sentence arrives. Positions come from the overhead camera."""

    objects: dict[str, dict[str, Any]]
    trays: dict[str, dict[str, Any]]
    holds: Iterable[Hold] = ()
    now: float = 0.0
    taught: frozenset[str] = frozenset()
    last_move: dict[str, Any] | None = None  # {"obj_id", "from_tray" (None: the table), "to_tray"}
    draft_obj: str | None = None  # left over from an unfinished command
    draft_tray: str | None = None
    item_labels: dict[str, str] | None = None
    item_aliases: dict[str, str] | None = None


@dataclass
class Reply:
    status: str  # stop | rule | yes | no | proposed | ask | blocked | not_understood
    message_vi: str = ""
    obj_id: str | None = None
    tray_id: str | None = None
    from_tray: str | None = None


class _Ask(Exception):
    """A question for staff; raised while filling in one part of the command."""


def item_label(obj_id: str, custom_labels: dict[str, str] | None = None) -> str:
    if custom_labels and obj_id in custom_labels:
        return str(custom_labels[obj_id])
    return str(ITEM_SPECS[obj_id]["label_vi"]) if obj_id in ITEM_SPECS else obj_id


def build_item_name_regex(item_aliases: dict[str, str] | None = None) -> tuple[re.Pattern[str], dict[str, str]]:
    if not item_aliases:
        return _ITEM_NAME, ITEM_WORDS
    merged = dict(ITEM_WORDS)
    merged.update(item_aliases)
    pat = re.compile(
        r"\b(?:" + "|".join(f"(?P<{oid}>{words})" for oid, words in merged.items()) + rf")\b(?P<this> {_THIS}\b)?"
    )
    return pat, merged


def tray_label(tray_id: str | None) -> str:
    return TRAY_LABELS_VI.get(tray_id, tray_id) if tray_id else "mặt bàn"


def tray_holding(obj_id: str, objects: dict[str, dict[str, Any]], trays: dict[str, dict[str, Any]]) -> str | None:
    """Tray the item lies in according to the camera (None: on the table, or not seen)."""
    if obj_id not in objects:
        return None
    xy = objects[obj_id]["pos_xyz"][:2]
    for tid, tr in trays.items():
        half = tr.get("half_xy")
        if isinstance(half, (list, tuple)) and len(half) == 2:
            if abs(xy[0] - tr["pos"][0]) <= float(half[0]) and abs(xy[1] - tr["pos"][1]) <= float(half[1]):
                return tid
        elif math.dist(xy, tr["pos"][:2]) <= TRAY_RADIUS_M:
            return tid
    return None


class _Sentence:
    def __init__(self, text: str, scene: Scene, word_ages: Sequence[float] | None) -> None:
        self.s = text
        self.scene = scene
        self.ages = word_ages
        self._item_re, self._item_words = build_item_name_regex(scene.item_aliases)
        self.trays = [m for m in _TRAY.finditer(text) if self._names_a_tray(m)]
        taken = [m.span() for m in self.trays]
        self.names = list(self._item_re.finditer(text))
        self.item_points = [m for m in _ITEM_THIS.finditer(text) if not any(a <= m.start() < b for a, b in taken)]

    @staticmethod
    def _names_a_tray(m: re.Match[str]) -> bool:
        prep = m["prep"]
        if m["bare"]:
            return prep is not None and not (prep == "bỏ" and m["bare"] in ("đỏ", "xanh"))
        if m["box"] in ("hộp", "cái"):  # "hộp này" alone is an item; "vào hộp này" is a tray
            return prep in _TO_WORDS or prep in ("từ", "khỏi", "ở", "trong")
        return True

    # --- pointing ---------------------------------------------------------------------------------------
    def pointed(self, end: int, kind: str) -> list[str]:
        """Items (or the tray) the finger was held on around the time the word ending at `end` was said."""
        word_i = self.s.count(" ", 0, end)
        if self.ages is not None and word_i < len(self.ages):
            shown = self.scene.now - self.ages[word_i]
            lo, hi, said = shown - BEFORE_WORD_S, shown + AFTER_WORD_S, shown - SPEECH_LAG_S
        else:
            lo, hi, said = self.scene.now - RECENT_S, self.scene.now, self.scene.now
        best: tuple[float, list[str]] | None = None
        for h in self.scene.holds:
            if h.end < lo or h.start > hi:
                continue
            if kind == "item":
                hit = items_at(h.xy, self.scene.objects)
            else:
                tid = tray_at(h.xy, self.scene.trays)
                hit = [tid] if tid else []
            gap = max(0.0, h.start - said, said - h.end)
            if hit and (best is None or gap <= best[0]):
                best = (gap, hit)
        return best[1] if best else []

    # --- item -------------------------------------------------------------------------------------------
    def item(self, source: str | None) -> str | None:
        sc = self.scene
        named = {next(k for k in self._item_words if m[k]) for m in self.names}
        if len(named) > 1 or len(self.item_points) > 1 or _MANY.search(self.s):
            raise _Ask("Mỗi lệnh chỉ chuyển một món. Anh/chị muốn chuyển món nào trước?")
        if named:
            obj = named.pop()
            with_this = next((m for m in self.names if m["this"]), None)
            if with_this is not None:
                hit = self.pointed(with_this.end(), "item")
                if hit and obj not in hit:
                    raise _Ask(
                        f"Anh/chị nói {item_label(obj, sc.item_labels)} nhưng tay chỉ vào "
                        f"{item_label(hit[0], sc.item_labels)}. Món nào đúng?"
                    )
            return obj
        if self.item_points:
            return self._one_item(self.pointed(self.item_points[0].end(), "item"), "Chưa thấy tay chỉ vào món nào.")
        if _ITEM_IT.search(self.s):
            obj = sc.draft_obj or (sc.last_move or {}).get("obj_id")
            if obj is None:
                raise _Ask('"Nó" là món nào? Anh/chị nói tên món hoặc chỉ tay vào món đó.')
            return obj
        if source is not None:
            inside = [o for o in sc.objects if tray_holding(o, sc.objects, sc.trays) == source]
            if not inside:
                raise _Ask(f"Camera không thấy món nào trong {tray_label(source)}.")
            return self._one_item(inside, "")
        if sc.draft_obj:
            return sc.draft_obj
        hit = self.pointed(len(self.s), "item")
        return self._one_item(hit, "") if hit else None

    def _one_item(self, hit: list[str], none_vi: str) -> str:
        if not hit:
            raise _Ask(f'{none_vi} Giữ yên đầu ngón trỏ ở món đó rồi nói lại, hoặc nói tên món.')
        if len(hit) > 1:
            lbls = ", ".join(item_label(o, self.scene.item_labels) for o in hit)
            raise _Ask(f"Có {len(hit)} món ở chỗ đó: {lbls}. Anh/chị chọn món nào?")
        return hit[0]

    # --- trays ------------------------------------------------------------------------------------------
    def split_trays(self) -> tuple[list[re.Match[str]], list[re.Match[str]]]:
        """(mentions of where the item is now, mentions of where it should go)"""
        src: list[re.Match[str]] = []
        dst: list[re.Match[str]] = []
        role = dst
        for i, m in enumerate(self.trays):
            to_follows = any(n["prep"] in _TO_WORDS for n in self.trays[i + 1 :])
            if m["prep"] in ("từ", "khỏi"):
                role = src
            elif m["prep"] in _TO_WORDS or m["prep"] in ("để", "đặt", "bỏ"):
                role = dst
            elif i == 0 or m["prep"]:
                role = src if to_follows else dst
            # otherwise it describes the tray just named, e.g. "khay đỏ bên trái"
            role.append(m)
        return src, dst

    def tray(self, mentions: list[re.Match[str]], obj_id: str | None) -> str | None:
        sc = self.scene
        found: set[str] = set()
        for m in mentions:
            word = m["word"] or (m["bare"] if m["bare"] in TRAY_WORD_RULES else None)
            if word:
                tid = predict_tray_for_hypothesis(TRAY_WORD_RULES[word], (0.0, 0.0), sc.trays)
                want = {"đỏ": "red", "xanh": "blue"}.get(word)
                if tid is None:
                    raise _Ask(f"Camera chưa thấy khay {want and word or 'bên ' + word}.")
                hit = self.pointed(m.end(), "tray") if m["this"] else []
                if hit and hit[0] != tid:
                    raise _Ask(f"Anh/chị nói {tray_label(tid)} nhưng tay chỉ vào {tray_label(hit[0])}. Khay nào đúng?")
                found.add(tid)
                continue
            here = tray_holding(obj_id, sc.objects, sc.trays) if obj_id else None
            others = [t for t in sc.trays if t != here] if here else []
            if m["ptr"] in ("còn lại", "khác"):
                hit = others
            else:
                hit = self.pointed(m.end(), "tray") or (others if "kia" in (m["ptr"], m["bare"]) else [])
            if len(hit) != 1:
                raise _Ask("Chưa thấy tay chỉ vào khay nào. Giữ yên đầu ngón trỏ ở khay đó rồi nói lại, hoặc nói màu khay.")
            found.add(hit[0])
        if len(found) > 1:
            raise _Ask("Câu nói nhắc tới hai khay khác nhau. Anh/chị muốn đặt vào khay nào?")
        return found.pop() if found else None


def _tidy(text_vi: str) -> str:
    s = unicodedata.normalize("NFC", text_vi or "").lower()
    s = " ".join(re.sub(r"[.,!?;:\"“”…]+(?=\s|$)", "", s).split())
    return _MISHEARD_TRAY.sub("khay", s)


def says_stop(text_vi: str) -> bool:
    return _STOP.search(_tidy(text_vi)) is not None


def understand(text_vi: str, scene: Scene, word_ages: Sequence[float] | None = None) -> Reply:
    """`word_ages[i]`: seconds since the i-th word of the sentence first showed up (None for typed text)."""
    s = _tidy(text_vi)
    if _STOP.search(s):
        return Reply("stop")
    if _LASTING.search(s):
        item_re, words_map = build_item_name_regex(scene.item_aliases)
        name = item_re.search(s)
        return Reply("rule", obj_id=next((k for k in words_map if name[k]), None) if name else None)
    s = _POLITE_END.sub("", s)
    s_no_polite = " ".join(_POLITE_FILLER.sub(" ", s).split())
    core = " ".join(_FILLER.sub(" ", s).split())
    if s in _NO or s_no_polite in _NO or core in _NO or _CANCEL_PHRASE.fullmatch(s_no_polite):
        return Reply("no", "Đã bỏ lệnh.")
    if s in _YES or core in _YES:
        return Reply("yes")
    if _NEGATION.search(s):
        return Reply("no", "Câu có ý phủ định nên robot không làm gì. Anh/chị nói lại món và khay muốn đặt.")

    sent = _Sentence(s, scene, word_ages)
    src, dst = sent.split_trays()
    if _REVERSE.search(s) and not dst:
        return _reverse(scene)
    if not (sent.trays or sent.names or sent.item_points or _ITEM_IT.search(s)):
        if not _POINT_ONLY.fullmatch(s) or not (scene.draft_obj or scene.draft_tray):
            return Reply("not_understood", f"Chưa hiểu câu này. {HOW_TO_SAY_VI}")

    obj: str | None = None
    tray: str | None = None
    question = ""
    try:
        obj = sent.item(sent.tray(src, None))
    except _Ask as q:
        question = str(q)
    try:
        if _POINT_ONLY.fullmatch(s) and scene.draft_obj:
            tray = next(iter(sent.pointed(len(s), "tray")), None)
        else:
            tray = sent.tray(dst, obj) or scene.draft_tray
    except _Ask as q:
        question = question or str(q)
    if obj is None and not question:
        question = "Chuyển món nào? Anh/chị nói tên món hoặc chỉ tay vào món đó."
    if obj is not None and not question and tray is None:
        question = f"Đặt {item_label(obj, scene.item_labels)} vào khay nào? Anh/chị nói màu khay hoặc chỉ tay vào khay."
    return _check(scene, obj, tray, question)


def _reverse(scene: Scene) -> Reply:
    last = scene.last_move
    if last is None:
        return Reply("ask", "Robot chưa chuyển món nào từ lúc đặt lại trạm nên chưa có gì để làm ngược lại.")
    if last["from_tray"] is None:
        return Reply(
            "ask",
            f"{item_label(last['obj_id'], scene.item_labels)} lúc đầu nằm trên mặt bàn. Robot ở trạm này chỉ biết đặt vào khay, "
            "chưa biết trả về mặt bàn. Anh/chị muốn chuyển sang khay nào?",
            obj_id=last["obj_id"],
        )
    return _check(scene, last["obj_id"], last["from_tray"], "")


def _check(scene: Scene, obj: str | None, tray: str | None, question: str) -> Reply:
    if obj is not None and obj not in scene.taught:
        return Reply("blocked", f"Robot chưa được dạy {item_label(obj, scene.item_labels)}. Dạy món này một lần rồi ra lệnh lại.")
    if obj is not None and obj not in scene.objects:
        return Reply("blocked", f"Camera chưa thấy {item_label(obj, scene.item_labels)} trên bàn.")
    if question:
        return Reply("ask", question, obj_id=obj, tray_id=tray)
    assert obj is not None and tray is not None
    if tray not in scene.trays:
        return Reply("blocked", f"Camera chưa thấy {tray_label(tray)}.")
    now_in = tray_holding(obj, scene.objects, scene.trays)
    if now_in == tray:
        return Reply("blocked", f"{item_label(obj, scene.item_labels)} đã nằm trong {tray_label(tray)} rồi.")
    return Reply(
        "proposed",
        f"Lấy {item_label(obj, scene.item_labels)} từ {tray_label(now_in)}, đặt vào {tray_label(tray)}. Đúng không?",
        obj_id=obj,
        tray_id=tray,
        from_tray=now_in,
    )
