"""Gọi Gemini THẬT với ngân sách cứng, để biết khoá và model trong .env có điều khiển được robot không.

    python -m src.parcel_sorting.live_smoke              # 2 câu lệnh, tối đa 8 request
    python -m src.parcel_sorting.live_smoke --budget 3   # chỉ câu đầu

Ngân sách bị chặn ở tầng HTTP nên vòng lặp hỏng cũng không vượt được. Không in và không ghi khoá.
Mỗi lần chạy được nối thêm vào outputs/parcel_benchmarks/live_gemini_smoke.json, kể cả khi hỏng.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any

import httpx

from .agent_loop import AgentLoop
from .config import BENCHMARK_DIR, load_llm_settings
from .llm_client import BrainFactory
from .panda_env import ParcelWorld, SceneSetup
from .schemas import TranscriptPayload

COMMANDS: tuple[tuple[str, list[tuple[str, str]]], ...] = (
    ("Cho sim kit vào khay chuẩn giúp tôi", [("K5", "bin_B")]),
    ("Đưa kiện K3 qua khay B trước, kiểm tra xong thì chuyển nó sang khay A", [("K3", "bin_B"), ("K3", "bin_A")]),
)
MAX_BUDGET = 8


class MeteredTransport(httpx.BaseTransport):
    """Đếm request và chặn cứng khi hết ngân sách. Chỉ ghi mã HTTP, độ trễ và mã lỗi của Google."""

    def __init__(self, budget: int) -> None:
        self.budget = budget
        self.calls: list[dict[str, Any]] = []
        self._inner = httpx.HTTPTransport()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if len(self.calls) >= self.budget:
            raise httpx.ConnectError("Hết ngân sách request của lần smoke này")
        call: dict[str, Any] = {"http_status": None, "latency_ms": None}
        self.calls.append(call)
        t0 = time.perf_counter()
        response = self._inner.handle_request(request)
        body = response.read()
        call.update(http_status=response.status_code, latency_ms=round((time.perf_counter() - t0) * 1000))
        if response.status_code != 200:
            call["error"] = _google_error(body)
        return httpx.Response(response.status_code, headers={"content-type": response.headers.get("content-type", "")}, content=body)


def _google_error(body: bytes) -> dict[str, Any]:
    try:
        error = json.loads(body)["error"]
        return {"status": error.get("status"), "reasons": [d["reason"] for d in error.get("details", []) if "reason" in d]}
    except (ValueError, KeyError, TypeError):
        return {"status": "unreadable"}


def run(budget: int) -> dict[str, Any]:
    settings = replace(load_llm_settings(), provider="gemini")
    if not settings.gemini_api_key:
        raise SystemExit("GEMINI_API_KEY chưa có trong .env")
    meter = MeteredTransport(min(budget, MAX_BUDGET))
    factory, world, episodes = BrainFactory(transport=meter), ParcelWorld(visual=False), []
    for text, expected in COMMANDS:
        if meter.budget - len(meter.calls) < len(expected) + 1:
            episodes.append({"command_vi": text, "skipped": "không đủ ngân sách request"})
            continue
        world.reset(SceneSetup(seed=0))
        report = AgentLoop(world, factory.chain(settings), expected_sequence=expected).run(TranscriptPayload(text=text))
        episodes.append({
            "command_vi": text, "expected_sequence": expected, "status": report.status, "message_vi": report.message_vi,
            "steps": [{"tool": s.tool, "requested": s.requested, "status": s.status, "code": s.code} for s in report.steps],
            "metrics": report.metrics.model_dump() if report.metrics else None,
            "provider_audit": [a.model_dump() for a in report.provider_audit],
        })
        if any(c["http_status"] != 200 for c in meter.calls):
            break  # hỏng thì dừng ngay, không đốt thêm quota
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": settings.gemini_model,
        "requests_sent": len(meter.calls), "http": meter.calls, "episodes": episodes,
        "decided_by_gemini": sum(a["mode"] == "LIVE_GEMINI" and a["http_status"] == 200 for e in episodes for a in e.get("provider_audit", [])),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke Gemini thật, có ngân sách cứng")
    parser.add_argument("--budget", type=int, default=MAX_BUDGET)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    result = run(args.budget)
    BENCHMARK_DIR.mkdir(parents=True, exist_ok=True)
    path = BENCHMARK_DIR / "live_gemini_smoke.json"
    attempts = json.loads(path.read_text(encoding="utf-8"))["attempts"] if path.exists() else []
    attempts.append(result)  # giữ cả những lần hỏng
    record = {"total_requests": sum(a["requests_sent"] for a in attempts), "attempts": attempts}
    path.write_text(json.dumps(record, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("model", "requests_sent", "http", "decided_by_gemini")}, ensure_ascii=False))
    for e in result["episodes"]:
        print(e["command_vi"], "=>", e.get("skipped") or (e["status"], [f"{s['requested'].get('parcel_id')}→{s['requested'].get('target_bin_id')} {s['status']}" for s in e["steps"]], "đúng ý:", e["metrics"]["intent_verified"]))
    return 0 if all(c["http_status"] == 200 for c in result["http"]) else 2


if __name__ == "__main__":
    raise SystemExit(main())
