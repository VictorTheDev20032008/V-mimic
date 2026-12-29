"""Các bộ não điều khiển sau một giao diện chung: `brain.decide(convo) -> Reply(name, args, audit)`.

Adapter thật: VNPT V Swift (ưu tiên số 1 ở chế độ auto), LLM cục bộ (OpenAI-compatible), Gemini REST gốc, bộ luật dự phòng tiếng Việt,
phát lại từ Vault, kịch bản cố định (test/benchmark). `BrainChain` chuyển sang bộ não kế tiếp khi bộ não hiện tại hỏng
và ghi lý do vào `ProviderAudit`; một phiên không bao giờ quay ngược lại bộ não đã hỏng.
"""

from __future__ import annotations

import importlib.util
import json
import re
import time
import unicodedata
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Protocol, Sequence

import httpx

from .config import BIN_BY_ID, BINS, LLM, PARCEL_BY_ID, PARCELS, ROOT_DIR, LLMSettings
from .controller_tools import PICKUP_ZONE, function_declarations, json_protocol_prompt, system_prompt
from .schemas import ProviderAudit, ProviderMode

LLM_LABELS = ("vnpt", "local", "gemini")  # thứ tự thử ở chế độ auto: ưu tiên VNPT AI có chủ quyền
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


@dataclass
class Turn:
    name: str
    args: dict[str, Any]
    observation: dict[str, Any]
    raw: dict[str, Any] | None = None  # nội dung gốc của nhà cung cấp (chữ ký suy nghĩ Gemini)


@dataclass
class Conversation:
    command: str
    scene: dict[str, Any]
    turns: list[Turn] = field(default_factory=list)

    def opening(self) -> str:
        return (f"YÊU CẦU CỦA NGƯỜI DÙNG:\n<<<{self.command}>>>\n\n"
                f"QUAN SÁT HIỆN TẠI:\n{json.dumps(self.scene, ensure_ascii=False)}")


@dataclass
class Reply:
    name: Any
    args: Any
    audit: ProviderAudit
    raw: dict[str, Any] | None = None


class ProviderError(RuntimeError):
    """Bộ não không trả lời được. `audit` mô tả lần gọi hỏng."""

    def __init__(self, reason: str, audit: ProviderAudit) -> None:
        super().__init__(reason)
        self.reason = reason
        self.audit = audit.model_copy(update={"fallback_triggered": True, "fallback_reason": reason, "schema_valid": False})


class Brain(Protocol):
    label: str

    def decide(self, convo: Conversation) -> Reply: ...


# ---------------------------------------------------------------------------
# HTTP dùng chung
# ---------------------------------------------------------------------------


def _post_json(url: str, *, headers: dict[str, str], body: dict[str, Any], audit: ProviderAudit,
               transport: httpx.BaseTransport | None) -> tuple[dict[str, Any], ProviderAudit]:
    """Một POST; riêng 503 (quá tải tạm thời) được thử lại đúng một lần. Lỗi nào cũng thành `ProviderError`, không kèm nội dung phản hồi."""
    t0 = time.perf_counter()
    status: int | None = None
    try:
        with httpx.Client(timeout=LLM.request_timeout_s, transport=transport) as client:
            resp = client.post(url, headers=headers, json=body)
            if resp.status_code == 503:
                time.sleep(LLM.overloaded_retry_s)
                resp = client.post(url, headers=headers, json=body)
        status = resp.status_code
        audit = audit.model_copy(update={"latency_ms": round((time.perf_counter() - t0) * 1000, 1), "http_status": status})
        if status != 200:
            raise ProviderError(f"http_{status}", audit)
        data = resp.json()
        if not isinstance(data, dict):
            raise ProviderError("reply_not_object", audit)
    except httpx.HTTPError as exc:
        audit = audit.model_copy(update={"latency_ms": round((time.perf_counter() - t0) * 1000, 1)})
        raise ProviderError(f"network_{type(exc).__name__}", audit) from None
    except json.JSONDecodeError:
        raise ProviderError("reply_not_json", audit) from None
    return data, audit


def _extract_json_action(text: Any) -> tuple[Any, Any]:
    """Lấy object JSON đầu tiên trong văn bản LLM (chấp nhận rào ``` và chữ thừa)."""
    if isinstance(text, str):
        start = text.find("{")
        if start >= 0:
            try:
                obj, _ = json.JSONDecoder().raw_decode(text[start:])
                if isinstance(obj, dict):
                    return obj.get("tool"), obj.get("args", {})
            except json.JSONDecodeError:
                pass
    return None, None


# ---------------------------------------------------------------------------
# Gemini (REST gốc)
# ---------------------------------------------------------------------------


class GeminiBrain:
    """`generateContent` với function calling. Khoá chỉ nằm trong header `x-goog-api-key`; không kiểm tra tiền tố khoá."""

    label = "gemini"

    def __init__(self, api_key: str, model: str, transport: httpx.BaseTransport | None = None) -> None:
        self._key, self._model, self._transport = api_key, model, transport

    def decide(self, convo: Conversation) -> Reply:
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt()}]},
            "contents": self._contents(convo),
            "tools": [{"functionDeclarations": function_declarations()}],
            "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
        }
        if LLM.gemini_thinking_level and not self._model.startswith("gemini-2"):  # dòng 2.x báo lỗi 400 với tham số này
            body["generationConfig"] = {"thinkingConfig": {"thinkingLevel": LLM.gemini_thinking_level}}
        data, audit = _post_json(
            GEMINI_ENDPOINT.format(model=self._model),
            headers={"x-goog-api-key": self._key}, body=body,
            audit=ProviderAudit(mode="LIVE_GEMINI", provider="Google Gemini API", model=self._model), transport=self._transport,
        )
        candidate = (data.get("candidates") or [{}])[0]
        content = candidate.get("content") or {}
        parts = content.get("parts") or []
        if not parts:
            why = candidate.get("finishReason") or (data.get("promptFeedback") or {}).get("blockReason") or "unknown"
            raise ProviderError(f"empty_reply_{why}", audit)
        raw = {"role": "model", "parts": parts}
        call = next((p["functionCall"] for p in parts if "functionCall" in p), None)
        if call is None:
            return Reply(None, None, audit, raw)
        return Reply(call.get("name"), call.get("args") or {}, audit, raw)

    @staticmethod
    def _contents(convo: Conversation) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [{"role": "user", "parts": [{"text": convo.opening()}]}]
        for turn in convo.turns:
            out.append(turn.raw or {"role": "model", "parts": [{"functionCall": {"name": turn.name, "args": turn.args}}]})
            answers: list[dict[str, Any]] = []
            for part in out[-1]["parts"]:
                call = part.get("functionCall")
                if call is None:
                    continue
                first = not answers
                response = turn.observation if first else {"status": "not_executed", "message": "Mỗi lượt chỉ chạy một công cụ"}
                answer = {"name": call.get("name"), "response": response}
                if call.get("id"):
                    answer["id"] = call["id"]
                answers.append({"functionResponse": answer})
            out.append({"role": "user", "parts": answers or [{"text": json.dumps(turn.observation, ensure_ascii=False)}]})
        return out


# ---------------------------------------------------------------------------
# LLM không có function calling gốc: một object JSON mỗi lượt
# ---------------------------------------------------------------------------


def _chat_messages(convo: Conversation) -> list[dict[str, str]]:
    messages = [{"role": "system", "content": system_prompt() + json_protocol_prompt()}, {"role": "user", "content": convo.opening()}]
    for turn in convo.turns:
        messages.append({"role": "assistant", "content": json.dumps({"tool": turn.name, "args": turn.args}, ensure_ascii=False)})
        messages.append({"role": "user", "content": "KẾT QUẢ:\n" + json.dumps(turn.observation, ensure_ascii=False)})
    return messages


class LocalLLMBrain:
    """Ollama, LM Studio, vLLM... qua `/chat/completions`."""

    label = "local"

    def __init__(self, base_url: str, model: str, transport: httpx.BaseTransport | None = None) -> None:
        self._url, self._model, self._transport = f"{base_url.rstrip('/')}/chat/completions", model, transport

    def decide(self, convo: Conversation) -> Reply:
        data, audit = _post_json(
            self._url, headers={},
            body={"model": self._model, "messages": _chat_messages(convo), "temperature": 0.1, "response_format": {"type": "json_object"}},
            audit=ProviderAudit(mode="LOCAL_LLM", provider="Local LLM", model=self._model), transport=self._transport,
        )
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderError("reply_shape", audit) from None
        name, args = _extract_json_action(text)
        return Reply(name, args, audit)


class VNPTBrain:
    """V Swift qua `VNPTAIAdapter` có sẵn trong repo; chỉ dùng khi adapter thật sự ở chế độ LIVE_VNPT."""

    label = "vnpt"

    def __init__(self, adapter: Any, timeout_sec: float = 45.0) -> None:
        self._adapter = adapter
        self._timeout_sec = timeout_sec

    def decide(self, convo: Conversation) -> Reply:
        model = getattr(self._adapter, "model_swift", "v-swift")
        base = ProviderAudit(mode="LIVE_VNPT", provider="VNPT AI", model=model)
        if not getattr(self._adapter, "live_mode", False):
            raise ProviderError("vnpt_not_live", base)
        messages = _chat_messages(convo)
        transcript = "\n\n".join(f"[{m['role']}]\n{m['content']}" for m in messages[1:])
        if hasattr(self._adapter, "call_chat_json_audited"):
            parsed, record = self._adapter.call_chat_json_audited(
                model=model,
                system_prompt=messages[0]["content"],
                user_prompt=transcript,
                timeout_sec=self._timeout_sec,
                max_retries=1,
            )
        else:
            earlier = {id(r) for r in self._adapter.call_audit_log}
            parsed = self._adapter._call_chat_json(model, messages[0]["content"], transcript, timeout_sec=self._timeout_sec)
            mine = [r for r in self._adapter.call_audit_log if id(r) not in earlier and f"VNPT {model} " in str(r.get("provider"))]
            record = mine[-1] if mine else {}
        audit = base.model_copy(update={"latency_ms": record.get("latency_ms"), "http_status": record.get("http_status")})
        if parsed is None:
            raise ProviderError(f"http_{record['http_status']}" if record.get("http_status") else "vnpt_call_failed", audit)
        tool_name = parsed.get("tool")
        raw_args = parsed.get("args")
        args = raw_args if isinstance(raw_args, dict) else {}
        if not isinstance(tool_name, str) or not tool_name.strip():
            raise ProviderError("reply_shape", audit)
        return Reply(tool_name.strip(), args, audit)


# ---------------------------------------------------------------------------
# Bộ luật dự phòng tiếng Việt (offline, tất định)
# ---------------------------------------------------------------------------


def unaccent(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return re.sub(r"\s+", " ", "".join(c for c in text if not unicodedata.combining(c))).strip()


_NUMBER_WORDS = {"mot": "1", "hai": "2", "ba": "3", "bon": "4", "tu": "4", "nam": "5", "sau": "6"}
_PARCEL_RE = re.compile(r"\b(?:kien hang so|kien so|goi so|hop so|kien hang|kien|goi|hop|ca|k)\s*(\d+|mot|hai|ba|bon|nam|sau)\b")
_ALL_RE = re.compile(r"\b(?:tat ca|toan bo|het (?:cac )?(?:kien|hang)|moi kien)\b")
_SORT_RE = re.compile(r"\b(?:phan loai|sap xep)\b")
_NEGATED_RE = re.compile(r"\b(?:dung|khong|cho) (?:dua|gap|dung|cham|chuyen|lay|di chuyen|dong|bo|dat|duoc)\b")
_BIN_WORD_RE = re.compile(r"\bkhay\s+(\w+)")
_GENERIC_BIN_WORDS = {"nao", "phu", "dung", "thich", "khac", "do", "nay", "kia", "tuong", "cua", "dich", "roi", "va"}


def _bin_patterns() -> list[tuple[re.Pattern[str], str]]:
    table = [(unaccent(alias), b.id) for b in BINS for alias in (*b.aliases_vi, b.id)]
    table += [("khay be", "bin_B"), ("khay xe", "bin_C"), ("khay ah", "bin_A"), ("vung gap", PICKUP_ZONE), ("tham", PICKUP_ZONE)]
    table = [(a, t) for a, t in table if t == PICKUP_ZONE or t in BIN_BY_ID]
    return [(re.compile(rf"\b{re.escape(a)}\b"), t) for a, t in sorted(table, key=lambda x: -len(x[0]))]


@dataclass
class ParsedCommand:
    goals: list[tuple[str, str]]
    parcels: list[str]
    targets: list[str]
    question_vi: str = ""
    grip_mode: str = "standard"
    speed: str = "normal"


def parse_vietnamese_command(text: str) -> ParsedCommand:
    """Đọc câu lệnh thành chuỗi (kiện, đích) theo thứ tự nói. Không chắc thì trả câu hỏi, không đoán."""
    t = unaccent(text)
    gentle = re.search(r"\b(?:nhe nhang|nhe tay|can than)\b", t)
    style = {"grip_mode": "gentle", "speed": "slow"} if gentle else {"speed": "fast"} if re.search(r"\bnhanh\b", t) else {}
    if _NEGATED_RE.search(t):
        return ParsedCommand([], [], [], "Bạn muốn tôi không động vào kiện nào, và cần tôi làm gì tiếp theo?")

    mentions: list[tuple[int, str, Any]] = []
    masked = t

    def claim(start: int, end: int) -> None:
        nonlocal masked
        masked = masked[:start] + "#" * (end - start) + masked[end:]

    for pattern, target in _bin_patterns():
        for m in list(pattern.finditer(masked)):
            source = re.search(r"\b(?:tu|o|trong|tai|dang o)\s*$", t[: m.start()])  # "từ khay B" là nơi lấy, không phải đích
            mentions.append((m.start(), "source" if source else "target", target))
            claim(m.start(), m.end())
    for m in list(_BIN_WORD_RE.finditer(masked)):
        if m.group(1) not in _GENERIC_BIN_WORDS and not m.group(1).startswith("#"):
            known = ", ".join(b.label_vi for b in BINS)
            return ParsedCommand([], [], [], f"Trạm không có khay '{m.group(1).upper()}'. Bạn muốn dùng khay nào trong: {known}?")
    for p in PARCELS:
        for m in list(re.finditer(rf"\b{re.escape(unaccent(p.name_vi))}\b", masked)):
            mentions.append((m.start(), "parcel", [p.id]))
            claim(m.start(), m.end())
    for badge in {p.badge for p in PARCELS}:
        for m in list(re.finditer(rf"\b(?:kien|hang|goi|mon)(?: hang)? {re.escape(unaccent(badge))}\b", masked)):
            mentions.append((m.start(), "parcel", [p.id for p in PARCELS if p.badge == badge]))
            claim(m.start(), m.end())
    for m in list(_PARCEL_RE.finditer(masked)):
        pid = "K" + _NUMBER_WORDS.get(m.group(1), m.group(1))
        if pid not in PARCEL_BY_ID:
            return ParsedCommand([], [], [], f"Tôi không thấy kiện {pid}. Các kiện trên bàn: {', '.join(PARCEL_BY_ID)}. Bạn muốn kiện nào?")
        mentions.append((m.start(), "parcel", [pid]))
    for m in _ALL_RE.finditer(masked):
        mentions.append((m.start(), "parcel", [p.id for p in PARCELS]))
    mentions.sort(key=lambda x: x[0])

    goals: list[tuple[str, str]] = []
    group: list[str] = []
    closed = False
    for _, kind, value in mentions:
        if kind == "parcel":
            if closed:
                group, closed = [], False
            group += [p for p in value if p not in group]
        elif kind == "target" and group:
            goals += [(p, value) for p in group]
            closed = True
    parcels = [p for _, k, v in mentions if k == "parcel" for p in v]
    targets = [v for _, k, v in mentions if k == "target"]
    sorting = _SORT_RE.search(t) is not None
    if sorting and not targets:
        goals = [(p, PARCEL_BY_ID[p].fallback_bin) for p in (dict.fromkeys(parcels) or PARCEL_BY_ID)]
        return ParsedCommand(goals, parcels, targets, **style)
    question = ""
    if not parcels and not targets:
        question = "Tôi chưa hiểu yêu cầu. Bạn muốn chuyển kiện nào (K1 đến K6) vào khay nào?"
    elif not parcels:
        question = "Bạn muốn chuyển kiện nào (K1 đến K6)?"
    elif group and not closed:
        question = f"Bạn muốn đặt {', '.join(group)} vào khay nào?"
        goals = []
    elif not goals:
        question = "Bạn nói rõ giúp tôi kiện nào vào khay nào nhé?"
    return ParsedCommand(goals, parcels, targets, question, **style)


class RuleBrain:
    """Bộ não dự phòng: suy ra bước kế tiếp hoàn toàn từ lịch sử hội thoại, nên tiếp quản được giữa chừng."""

    label = "rule"
    MAX_RETRIES = 2

    def decide(self, convo: Conversation) -> Reply:
        t0 = time.perf_counter()
        name, args = self._next(convo)
        audit = ProviderAudit(mode="LOCAL_HEURISTIC", provider="Bộ luật tiếng Việt offline", model="rule-vi",
                              latency_ms=round((time.perf_counter() - t0) * 1000, 2))
        return Reply(name, args, audit)

    def _next(self, convo: Conversation) -> tuple[str, dict[str, Any]]:
        plan = parse_vietnamese_command(convo.command)
        goals, question, start = plan.goals, plan.question_vi, 0
        for i, turn in enumerate(convo.turns):
            if turn.name == "ask_user" and "user_reply" in turn.observation:
                left = goals[self._progress(goals, convo.turns[start:i])[0]:]
                reply = parse_vietnamese_command(turn.observation["user_reply"])
                if reply.goals:
                    goals, question = reply.goals, ""
                elif reply.targets and not reply.parcels:
                    waiting = list(dict.fromkeys([p for p, _ in left] or plan.parcels))
                    goals, question = [(p, reply.targets[-1]) for p in waiting], "" if waiting else reply.question_vi
                elif reply.parcels and plan.targets:
                    goals, question = [(p, plan.targets[-1]) for p in reply.parcels], ""
                else:
                    goals, question = [], reply.question_vi
                start = i + 1
        if not goals:
            return "ask_user", {"question_vi": question or "Bạn muốn chuyển kiện nào vào khay nào?"}

        done, failures = self._progress(goals, convo.turns[start:])
        if done == len(goals):
            moved = ", ".join(f"{p} vào {_target_label(t)}" for p, t in goals)
            return "done", {"summary_vi": f"Đã xong: {moved}."}
        pid, target = goals[done]
        last = convo.turns[-1].observation.get("step", {}) if len(convo.turns) > start else {}
        code, blocker = last.get("code", ""), last.get("blocked_by")
        if last.get("status") in ("rejected", "failed") and failures:
            if blocker in PARCEL_BY_ID and blocker != pid:
                return "pick_and_place", {"parcel_id": blocker, "target_bin_id": PICKUP_ZONE}
            if code in ("BIN_NOT_PRESENT", "UNKNOWN_BIN", "NO_SPACE", "TARGET_CHANGED"):
                return "ask_user", {"question_vi": f"{last.get('message_vi', '')} Bạn muốn đặt {pid} vào khay nào?"[:400]}
            if last["status"] == "rejected" or failures > self.MAX_RETRIES:
                return "abort", {"reason_vi": f"Không chuyển được {pid}: {last.get('message_vi', code)}"[:600]}
        return "pick_and_place", {"parcel_id": pid, "target_bin_id": target, "grip_mode": plan.grip_mode, "speed": plan.speed}

    @staticmethod
    def _progress(goals: Sequence[tuple[str, str]], turns: Sequence[Turn]) -> tuple[int, int]:
        """(số mục tiêu đã đạt theo thứ tự, số lần trượt liên tiếp của mục tiêu đang làm)."""
        done = failures = 0
        for turn in turns:
            if turn.observation.get("step", {}).get("code") == "INVALID_TOOL_CALL":
                continue  # lỗi cú pháp của LLM trước, robot chưa hề thử
            if done < len(goals) and turn.name == "pick_and_place" and (turn.args.get("parcel_id"), turn.args.get("target_bin_id")) == goals[done]:
                if turn.observation.get("step", {}).get("status") in ("ok", "preview"):
                    done, failures = done + 1, 0
                else:
                    failures += 1
        return done, failures


def _target_label(target: str) -> str:
    return BIN_BY_ID[target].label_vi if target in BIN_BY_ID else "vùng gắp"


# ---------------------------------------------------------------------------
# Phát lại và kịch bản
# ---------------------------------------------------------------------------


class ScriptedBrain:
    """Chuỗi tool-call cố định; phần tử có thể là hàm nhận `Conversation` để phản ứng theo quan sát thật."""

    label = "scripted"
    _mode: ProviderMode = "SCRIPTED"
    _provider = "Kịch bản cố định"

    def __init__(self, calls: Sequence[tuple[str, Any] | Callable[[Conversation], tuple[str, Any]]]) -> None:
        self._calls = list(calls)
        self._i = 0

    def decide(self, convo: Conversation) -> Reply:
        audit = ProviderAudit(mode=self._mode, provider=self._provider)
        if self._i >= len(self._calls):
            raise ProviderError("script_exhausted", audit)
        call = self._calls[self._i]
        self._i += 1
        name, args = call(convo) if callable(call) else call
        return Reply(name, args, audit)


class RecallBrain(ScriptedBrain):
    """Phát lại chuỗi đã VERIFIED. Một bước không đạt là nhường ngay cho bộ não kế tiếp trong chuỗi."""

    label = "vault"
    _mode = "VAULT_RECALL"

    def __init__(self, vault_id: str, action_trace: list[dict[str, Any]]) -> None:
        self._provider = f"Experience Vault {vault_id}"
        super().__init__([(a["tool"], a["args"]) for a in action_trace] + [("done", {"summary_vi": f"Đã làm lại theo kinh nghiệm {vault_id}."})])

    def decide(self, convo: Conversation) -> Reply:
        if convo.turns and convo.turns[-1].observation.get("step", {}).get("status") not in ("ok", "preview"):
            raise ProviderError("recall_step_failed", ProviderAudit(mode=self._mode, provider=self._provider))
        return super().decide(convo)


# ---------------------------------------------------------------------------
# Chuỗi dự phòng
# ---------------------------------------------------------------------------


class BrainChain:
    """Dùng bộ não đầu tiên còn chạy được. `audits` giữ mọi lần gọi, kể cả lần hỏng."""

    def __init__(self, brains: Sequence[Brain], *, fallback_reason: str = "", on_failure: Callable[[str, str], None] | None = None) -> None:
        if not brains:
            raise ValueError("Cần ít nhất một bộ não")
        self._brains = list(brains)
        self._i = 0
        self._reason = fallback_reason
        self._invalid = 0
        self._on_failure = on_failure
        self.audits: list[ProviderAudit] = []

    def decide(self, convo: Conversation) -> Reply:
        while True:
            brain = self._brains[self._i]
            try:
                reply = brain.decide(convo)
            except ProviderError as exc:
                self.audits.append(exc.audit)
                if self._on_failure is not None:
                    self._on_failure(brain.label, exc.reason)
                if not self._advance(f"{brain.label}: {exc.reason}"):
                    raise
                continue
            if self._reason:
                reply = replace(reply, audit=reply.audit.model_copy(update={"fallback_triggered": True, "fallback_reason": self._reason}))
            self.audits.append(reply.audit)
            return reply

    def report_validity(self, valid: bool) -> None:
        """Vòng lặp agent báo tool-call vừa rồi có đúng hợp đồng không; hỏng liên tiếp thì đổi bộ não."""
        if valid:
            self._invalid = 0
            return
        self.audits[-1] = self.audits[-1].model_copy(update={"schema_valid": False})
        self._invalid += 1
        if self._invalid >= LLM.max_invalid_replies and self._advance(f"{self._brains[self._i].label}: invalid_tool_calls"):
            self._invalid = 0

    def _advance(self, reason: str) -> bool:
        if self._i + 1 >= len(self._brains):
            return False
        self._i += 1
        self._reason = f"{self._reason}; {reason}" if self._reason else reason
        return True


class BrainFactory:
    """Dựng `BrainChain` theo `LLMSettings`; nhớ nhà cung cấp vừa lỗi để không gọi dồn dập (bảo vệ quota)."""

    def __init__(self, vnpt_adapter: Any = None, transport: httpx.BaseTransport | None = None, clock: Callable[[], float] = time.monotonic) -> None:
        self._vnpt, self._transport, self._clock = vnpt_adapter, transport, clock
        self._cooling: dict[str, tuple[float, str]] = {}

    def _note_failure(self, label: str, reason: str) -> None:
        if label in LLM_LABELS:
            self._cooling[label] = (self._clock() + LLM.provider_cooldown_s, reason)

    def _unavailable(self, label: str, s: LLMSettings) -> str | None:
        until, why = self._cooling.get(label, (0.0, ""))
        if self._clock() < until:
            return f"cooldown_after_{why}"
        if label == "gemini":
            return None if s.gemini_api_key else "no_api_key"
        if label == "local":
            return None if s.local_base_url else "no_base_url"
        return None if getattr(self._adapter(), "live_mode", False) else "not_live"

    def _adapter(self) -> Any:
        if self._vnpt is None:
            spec = importlib.util.spec_from_file_location("parcel_vnpt_adapter", ROOT_DIR / "src" / "01_privacy_and_vnpt_adapter.py")
            assert spec and spec.loader
            module = importlib.util.module_from_spec(spec)
            import sys

            sys.modules[spec.name] = module  # Pydantic cần tra được module khi dựng schema
            spec.loader.exec_module(module)
            self._vnpt = module.VNPTAIAdapter()
        return self._vnpt

    def _wanted(self, s: LLMSettings) -> list[str]:
        return list(LLM_LABELS) if s.provider == "auto" else [] if s.provider == "rule" else [s.provider]

    def chain(self, s: LLMSettings, first: Brain | None = None) -> BrainChain:
        brains: list[Brain] = [first] if first else []
        skipped = []
        for label in self._wanted(s):
            why = self._unavailable(label, s)
            if why:
                skipped.append(f"{label}: {why}")
            elif label == "gemini":
                brains.append(GeminiBrain(s.gemini_api_key, s.gemini_model, self._transport))
            elif label == "local":
                brains.append(LocalLLMBrain(s.local_base_url, s.local_model, self._transport))
            else:
                brains.append(VNPTBrain(self._adapter()))
        no_llm = not any(b.label in (*LLM_LABELS, "vault") for b in brains)
        brains.append(RuleBrain())
        return BrainChain(brains, fallback_reason="; ".join(skipped) if no_llm else "", on_failure=self._note_failure)

    def status(self, s: LLMSettings) -> dict[str, Any]:
        """Cho UI: chỉ có/không, không bao giờ kèm khoá."""
        providers = {label: self._unavailable(label, s) for label in LLM_LABELS}
        active = next((p for p in self._wanted(s) if providers[p] is None), "rule")
        mode = {"gemini": "LIVE_GEMINI", "local": "LOCAL_LLM", "vnpt": "LIVE_VNPT", "rule": "LOCAL_HEURISTIC"}[active]
        vnpt_model = getattr(self._vnpt, "model_swift", "v-swift") if self._vnpt is not None else "v-swift"
        model = {"vnpt": vnpt_model, "gemini": s.gemini_model, "local": s.local_model}.get(active, "")
        return {"configured": s.provider, "active": active, "mode": mode, "model": model,
                "providers": {k: {"available": v is None, "reason": v or ""} for k, v in providers.items()}}
