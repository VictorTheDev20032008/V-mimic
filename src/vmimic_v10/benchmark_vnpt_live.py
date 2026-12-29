"""
V-Mimic v10.2 — Live VNPT AI API Benchmark Harness (Ready for Round 2, 29/12/2026)
-----------------------------------------------------------------------------------
Reads `.env` (`VNPT_API_BASE_URL`, `VNPT_API_KEY`, `VNPT_TOKEN_ID`, `VNPT_TOKEN_KEY`,
`VNPT_MODEL_SWIFT`, `VNPT_MODEL_FLASH`, `VNPT_DEMO_MODE=false`) and evaluates:
  1. 10 Vietnamese sorting-rule calls on `VNPTAIAdapter.parse_vietnamese_sorting_rule()`
  2. 5 multi-stage parcel-sorting calls on `VNPTBrain.decide()` (Priority #1 in auto mode)

Records per-call `prompt_tokens`, `completion_tokens`, `total_tokens`, latency p50/p95,
and `adapter.estimate_unit_economics()` (`LOCAL_ESTIMATE` offline, `LIVE_MEASURED` live).

NEVER fabricates live results: when `--dry-run` is passed or no real API key is
configured, prints clear offline status + `LOCAL_ESTIMATE` unit economics and exits 0 cleanly.

Run:
    .\\.venv\\Scripts\\python.exe -m src.vmimic_v10.benchmark_vnpt_live --dry-run
    .\\.venv\\Scripts\\python.exe -m src.vmimic_v10.benchmark_vnpt_live
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
OUT_PATH = ROOT_DIR / "outputs" / "v10_1_benchmarks" / "vnpt_live_report.json"

V10_RULE_PROMPTS: list[tuple[str, str | None, bool]] = [
    ("Đặt modem vào khay đỏ", "ALWAYS_COLOR_RED", False),
    ("Từ nay luôn bỏ vào khay xanh", "ALWAYS_COLOR_BLUE", False),
    ("Chuyển thiết bị sang bên trái", "ALWAYS_SIDE_LEFT", False),
    ("Xếp toàn bộ vào khay bên phải", "ALWAYS_SIDE_RIGHT", False),
    ("Bỏ vào khay gần nhất", "NEAREST_TRAY", False),
    ("Đặt vào khay đỏ hoặc khay xanh", None, True),
    ("Không đặt vào khay đỏ", None, True),
    ("Modem để đâu cũng được", None, True),
    ("Gói cáp quang gia đình vào khay đỏ", "ALWAYS_COLOR_RED", False),
    ("Đổi sang khay xanh bên phải nhé", None, True),
]

PARCEL_PROMPTS: list[str] = [
    "Đưa K3 qua khay B trước, rồi chuyển sang khay A",
    "Cho ly thủy tinh K1 vào khay A nhẹ tay",
    "Chuyển K5 sang khay B",
    "Đưa kiện nặng K4 vào khay C",
    "Đưa K2 vào khay B",
]


def _load_adapter_cls() -> Any:
    spec = importlib.util.spec_from_file_location(
        "vnpt_live_bench_adapter",
        ROOT_DIR / "src" / "01_privacy_and_vnpt_adapter.py",
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.VNPTAIAdapter


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((pct / 100.0) * (len(s) - 1)))))
    return round(s[idx], 2)


def _summarize_tokens(rows: list[dict[str, Any]]) -> dict[str, Any]:
    p_vals = [int(r["prompt_tokens"]) for r in rows if r.get("prompt_tokens") is not None]
    c_vals = [int(r["completion_tokens"]) for r in rows if r.get("completion_tokens") is not None]
    t_vals = [int(r["total_tokens"]) for r in rows if r.get("total_tokens") is not None]
    return {
        "measured_calls": len(t_vals),
        "prompt_tokens_total": sum(p_vals) if p_vals else None,
        "completion_tokens_total": sum(c_vals) if c_vals else None,
        "total_tokens_total": sum(t_vals) if t_vals else None,
        "mean_prompt_tokens": round(statistics.mean(p_vals), 1) if p_vals else None,
        "mean_completion_tokens": round(statistics.mean(c_vals), 1) if c_vals else None,
        "mean_total_tokens": round(statistics.mean(t_vals), 1) if t_vals else None,
    }


def run_benchmark(
    *,
    dry_run: bool = False,
    adapter: Any | None = None,
    out_path: str | Path | None = None,
    include_parcel: bool = True,
) -> dict[str, Any]:
    ad = adapter if adapter is not None else _load_adapter_cls()()
    if dry_run or not ad.live_mode:
        econ = ad.estimate_unit_economics()
        report = {
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "live_mode": bool(ad.live_mode),
            "dry_run": bool(dry_run),
            "execution_mode": ad.execution_mode,
            "configured_base_url": bool(ad.base_url),
            "has_api_key": bool(ad.api_key),
            "models": {"swift": ad.model_swift, "flash": ad.model_flash},
            "token_usage": {
                "measured_calls": 0,
                "prompt_tokens_total": None,
                "completion_tokens_total": None,
                "total_tokens_total": None,
            },
            "unit_economics": econ,
            "note": (
                "Offline / dry-run: no live VNPT API calls were made and zero live metrics were fabricated. "
                "Unit economics are tagged LOCAL_ESTIMATE. Set VNPT_DEMO_MODE=false, VNPT_API_BASE_URL, "
                "and VNPT_API_KEY in `.env` on Round 2 (29/12/2026) for LIVE_MEASURED metrics."
            ),
            "v10_rule_prompts_count": len(V10_RULE_PROMPTS),
            "parcel_prompts_count": len(PARCEL_PROMPTS),
        }
        print(
            f"[benchmark_vnpt_live] status={ad.execution_mode} live_mode={ad.live_mode} "
            f"dry_run={dry_run} unit_economics_source={econ['source']} "
            f"est_shift_usd={econ['cost_per_shift_usd']}"
        )
        return report

    # 1. v10.1 Vietnamese sorting rule benchmark
    v10_rows: list[dict[str, Any]] = []
    v10_lat: list[float] = []
    for text_vi, exp_rule, exp_contra in V10_RULE_PROMPTS:
        res = ad.parse_vietnamese_sorting_rule(
            text_vi,
            available_trays=["tray_red", "tray_blue"],
            available_objects=["vnpt_modem", "power_adapter", "cable_pack", "sim_kit"],
        )
        audit = res.get("provider_audit") if isinstance(res.get("provider_audit"), dict) else {}
        exec_mode = audit.get("execution_mode", res.get("execution_mode"))
        schema_valid = bool(audit.get("schema_valid", res.get("schema_valid", False)))
        lat = float(audit.get("latency_ms", res.get("latency_ms", 0.0)) or 0.0)
        if lat > 0:
            v10_lat.append(lat)
        p_tok = audit.get("prompt_tokens")
        c_tok = audit.get("completion_tokens")
        t_tok = audit.get("total_tokens")
        ok = (
            exec_mode == "LIVE_VNPT"
            and schema_valid
            and (bool(res.get("contradictory")) == exp_contra if exp_contra else res.get("rule") == exp_rule)
        )
        v10_rows.append({
            "text_vi": text_vi,
            "expected_rule": exp_rule,
            "expected_contradictory": exp_contra,
            "actual_rule": res.get("rule"),
            "actual_contradictory": res.get("contradictory"),
            "execution_mode": exec_mode,
            "schema_valid": schema_valid,
            "upstream_schema_valid": audit.get("upstream_schema_valid"),
            "fallback_schema_valid": audit.get("fallback_schema_valid"),
            "latency_ms": round(lat, 2),
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "total_tokens": t_tok,
            "ok": ok,
        })

    # 2. Parcel Sorting VNPTBrain benchmark (single-turn JSON tool call check)
    parcel_rows: list[dict[str, Any]] = []
    parcel_lat: list[float] = []
    if include_parcel:
        from src.parcel_sorting.agent_loop import describe_scene
        from src.parcel_sorting.llm_client import Conversation, VNPTBrain
        from src.parcel_sorting.panda_env import ParcelWorld, SceneSetup
        from src.parcel_sorting.physics_envelope import SafetySignals

        brain = VNPTBrain(ad)
        world = ParcelWorld(visual=False)
        world.reset(SceneSetup(seed=2001))
        scene = describe_scene(world, SafetySignals())
        for cmd in PARCEL_PROMPTS:
            convo = Conversation(command=cmd, scene=scene)
            before_n = len(getattr(ad, "call_audit_log", []))
            try:
                reply = brain.decide(convo)
                lat = float(reply.audit.latency_ms or 0.0)
                if lat > 0:
                    parcel_lat.append(lat)
                rec = ad.call_audit_log[-1] if len(getattr(ad, "call_audit_log", [])) > before_n else {}
                parcel_rows.append({
                    "command_vi": cmd,
                    "tool": reply.name,
                    "args": reply.args,
                    "mode": reply.audit.mode,
                    "http_status": reply.audit.http_status,
                    "latency_ms": round(lat, 2),
                    "prompt_tokens": rec.get("prompt_tokens"),
                    "completion_tokens": rec.get("completion_tokens"),
                    "total_tokens": rec.get("total_tokens"),
                    "ok": bool(reply.name),
                })
            except Exception as exc:
                rec = ad.call_audit_log[-1] if len(getattr(ad, "call_audit_log", [])) > before_n else {}
                parcel_rows.append({
                    "command_vi": cmd,
                    "error": str(exc),
                    "prompt_tokens": rec.get("prompt_tokens"),
                    "completion_tokens": rec.get("completion_tokens"),
                    "total_tokens": rec.get("total_tokens"),
                    "ok": False,
                })

    all_rows = v10_rows + parcel_rows
    all_lat = v10_lat + parcel_lat
    econ = ad.estimate_unit_economics()
    report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "live_mode": True,
        "execution_mode": ad.execution_mode,
        "models": {"swift": ad.model_swift, "flash": ad.model_flash},
        "latency_overall": {
            "p50_ms": _percentile(all_lat, 50),
            "p95_ms": _percentile(all_lat, 95),
            "mean_ms": round(statistics.mean(all_lat), 2) if all_lat else None,
        },
        "token_usage": _summarize_tokens(all_rows),
        "unit_economics": econ,
        "v10_rules": {
            "total": len(v10_rows),
            "live_count": sum(1 for r in v10_rows if r["execution_mode"] == "LIVE_VNPT"),
            "schema_valid_count": sum(1 for r in v10_rows if r["schema_valid"]),
            "passed_count": sum(1 for r in v10_rows if r["ok"]),
            "latency_p50_ms": _percentile(v10_lat, 50),
            "latency_p95_ms": _percentile(v10_lat, 95),
            "latency_mean_ms": round(statistics.mean(v10_lat), 2) if v10_lat else None,
            "token_usage": _summarize_tokens(v10_rows),
            "rows": v10_rows,
        },
        "parcel_vnpt_brain": {
            "total": len(parcel_rows),
            "passed_count": sum(1 for r in parcel_rows if r["ok"]),
            "latency_p50_ms": _percentile(parcel_lat, 50),
            "latency_p95_ms": _percentile(parcel_lat, 95),
            "latency_mean_ms": round(statistics.mean(parcel_lat), 2) if parcel_lat else None,
            "token_usage": _summarize_tokens(parcel_rows),
            "rows": parcel_rows,
        },
    }
    target_path = Path(out_path) if out_path is not None else OUT_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[benchmark_vnpt_live] saved report -> {target_path} (unit_economics={econ['source']})")
    return report


def main() -> None:
    p = argparse.ArgumentParser(description="Live VNPT AI API benchmark harness (no fabricated offline metrics)")
    p.add_argument("--dry-run", action="store_true", help="Report config readiness without calling external APIs")
    args = p.parse_args()
    run_benchmark(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
