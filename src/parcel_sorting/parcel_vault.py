"""Tầng 7 — Experience Vault: chỉ kinh nghiệm qua Physics Gate mới vào kho, chỉ mục VERIFIED mới được gọi lại.

Mỗi mục là một tệp `entries/<vault_id>.json`; phiên trượt và mục bị loại nằm riêng ở `quarantine/`.
`bundle_digest` (SHA-256) khoá chuỗi hành động + câu lệnh + tham số vật lý; `validation.digest` khoá luôn kết quả
kiểm chứng, nên sửa tay hành động hay trạng thái đều bị phát hiện.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .config import VAULT, VAULT_DIR, physics_fingerprint
from .llm_client import unaccent
from .schemas import EpisodeReport, TrialOutcome, ValidationRecord, VaultEntry, VaultState


class VaultConflict(RuntimeError):
    """Mục không được dùng: bị sửa, chưa kiểm chứng, bị loại hoặc hết hạn. HTTP 409."""


class VaultMissing(KeyError):
    """Không có mục này. HTTP 404."""


def wilson_ci_95(successes: int, total: int) -> tuple[float, float]:
    """Khoảng tin cậy Wilson 95% (phần trăm). Cùng công thức với kho v10.1, tách riêng để hai gói độc lập."""
    if total <= 0:
        return 0.0, 0.0
    z = 1.959963984540054
    p = successes / total
    denom = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denom
    return round(max(0.0, center - half) * 100, 1), round(min(1.0, center + half) * 100, 1)


def _digest(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def bundle_digest(command_vi: str, action_trace: list[dict[str, Any]], fingerprint: str) -> str:
    return _digest({"command": command_vi, "actions": action_trace, "physics": fingerprint})


def command_key(text: str) -> str:
    """Hai câu coi là một nếu chỉ khác dấu, hoa thường, dấu câu."""
    return re.sub(r"[^\w ]+", " ", unaccent(text)).strip()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ParcelVault:
    """Mọi lần đọc và ghi tệp đều giữ `_lock`: trên Windows không thay được một tệp đang có luồng khác mở."""

    def __init__(self, root: Path = VAULT_DIR) -> None:
        self._entries, self._quarantine = Path(root) / "entries", Path(root) / "quarantine"
        self._lock = threading.RLock()
        self._summary: tuple[Any, dict[str, int]] = (None, {})

    # -- ghi nhớ --------------------------------------------------------------------

    def remember(self, report: EpisodeReport, frames: list[dict[str, Any]] | None = None) -> VaultEntry | None:
        """Phiên sạch thành mục EXPERIMENTAL; phiên trượt/không an toàn vào quarantine và trả None.

        Chuỗi đã có trong kho thì trả mục cũ. Chuỗi đã bị REJECTED thì một lần chạy sạch không xoá được án: trả None.
        """
        if report.preview or report.metrics is None:
            return None
        if not report.metrics.clean_completion:
            if report.status not in ("awaiting_user", "running"):
                self._write(self._quarantine / f"{report.episode_id}.json",
                            {"vault_id": report.episode_id, "reason": f"episode_{report.status}", "episode": report.model_dump()})
            return None
        trace = [{"tool": s.tool, "args": s.requested} for s in report.steps if s.status == "ok"]
        fingerprint = physics_fingerprint()
        digest = bundle_digest(report.command_vi, trace, fingerprint)
        known = next((e for e in self.entries() if e.bundle_digest == digest and e.state != "DEPRECATED"), None)
        if known is not None:
            return None if known.state == "REJECTED" else known
        entry = VaultEntry(
            vault_id=f"pv_{uuid.uuid4().hex[:10]}", command_vi=report.command_vi, action_trace=trace,
            initial_state=report.initial_state, final_state=report.final_state,
            step_gates=[s.gate for s in report.steps if s.gate is not None], provider_audit=report.provider_audit,
            physics_fingerprint=fingerprint, bundle_digest=digest, created_utc=_now(), updated_utc=_now(),
        )
        self._save(entry)
        if frames:
            self._save_frames(entry.vault_id, frames)
        return entry

    # -- đọc ------------------------------------------------------------------------

    def path_of(self, vault_id: str) -> Path:
        if not re.fullmatch(r"pv_[0-9a-f]{10}", vault_id):
            raise VaultMissing(vault_id)
        return self._entries / f"{vault_id}.json"

    def frames_path(self, vault_id: str) -> Path:
        return self.path_of(vault_id).with_suffix(".npz")

    def get(self, vault_id: str) -> VaultEntry:
        path = self.path_of(vault_id)
        with self._lock:
            if not path.exists():
                raise VaultMissing(vault_id)
            text = path.read_text(encoding="utf-8")
        try:
            return VaultEntry.model_validate_json(text)
        except ValidationError as exc:
            raise VaultConflict(f"{vault_id}: tệp hỏng hoặc sai cấu trúc") from exc

    @staticmethod
    def _newest_first(folder: Path) -> list[Path]:
        return sorted(folder.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)

    def entries(self) -> list[VaultEntry]:
        out = []
        with self._lock:
            for path in self._newest_first(self._entries):
                try:
                    out.append(self.get(path.stem))
                except (VaultConflict, VaultMissing):
                    continue  # `corrupt_files()` kể tên chúng
        return out

    def quarantined(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = [_read_quarantine(p) for p in self._newest_first(self._quarantine)]
        return [r for r in rows if r is not None]

    def corrupt_files(self) -> list[str]:
        """Tên các tệp không đọc được, để người vận hành biết thay vì âm thầm biến mất."""
        with self._lock:
            readable = {f"{e.vault_id}.json" for e in self.entries()}
            return [p.name for p in self._newest_first(self._entries) if p.name not in readable] + [
                p.name for p in self._newest_first(self._quarantine) if _read_quarantine(p) is None]

    def summary(self) -> dict[str, int]:
        """Đếm theo trạng thái. UI hỏi vài lần mỗi giây nên chỉ đọc lại tệp khi thư mục thật sự đổi."""
        with self._lock:
            files = [p.stat() for folder in (self._entries, self._quarantine) for p in sorted(folder.glob("*.json"))]
            signature = tuple((f.st_ino, f.st_mtime_ns, f.st_size) for f in files)
            if self._summary[0] != signature:
                counts = {"VERIFIED": 0, "EXPERIMENTAL": 0, "REJECTED": 0, "DEPRECATED": 0}
                for e in self.entries():
                    counts[e.state] += 1
                self._summary = (signature, {**counts, "QUARANTINED": len(list(self._quarantine.glob("*.json")))})
            return dict(self._summary[1])

    # -- toàn vẹn -------------------------------------------------------------------

    @staticmethod
    def problem_with(entry: VaultEntry) -> str:
        """Chuỗi rỗng nếu mục còn nguyên vẹn; ngược lại là lý do."""
        if bundle_digest(entry.command_vi, entry.action_trace, entry.physics_fingerprint) != entry.bundle_digest:
            return "bundle_digest_mismatch"
        if entry.physics_fingerprint != physics_fingerprint():
            return "physics_config_changed"
        if entry.state == "VERIFIED":
            v = entry.validation
            if v is None or v.digest != _validation_digest(entry.bundle_digest, v.trials) or _judge(v.trials)[0] != "VERIFIED":
                return "validation_record_mismatch"
        return ""

    def require_intact(self, vault_id: str) -> VaultEntry:
        entry = self.get(vault_id)
        problem = self.problem_with(entry)
        if problem:
            raise VaultConflict(f"{vault_id}: {problem}")
        return entry

    def require_runnable(self, vault_id: str) -> VaultEntry:
        entry = self.require_intact(vault_id)
        if entry.state != "VERIFIED":
            raise VaultConflict(f"{vault_id}: trạng thái {entry.state}, chỉ mục VERIFIED mới được gọi lại")
        return entry

    def recall(self, command_vi: str) -> VaultEntry | None:
        key = command_key(command_vi)
        return next((e for e in self.entries() if e.state == "VERIFIED" and command_key(e.command_vi) == key and not self.problem_with(e)), None)

    # -- vòng đời -------------------------------------------------------------------

    def apply_validation(self, vault_id: str, trials: list[TrialOutcome]) -> VaultEntry:
        """Xét thăng hạng. Một vi phạm an toàn là loại, bất kể số lượt."""
        entry = self.require_intact(vault_id)
        if entry.state in ("REJECTED", "DEPRECATED"):
            raise VaultConflict(f"{vault_id}: trạng thái {entry.state} không thể kiểm chứng lại")
        state, reason = _judge(trials)
        passed = sum(t.passed for t in trials)
        entry = entry.model_copy(update={
            "state": state, "state_reason": reason, "updated_utc": _now(),
            "validation": ValidationRecord(
                n_trials=len(trials), n_passed=passed, wilson_ci_95_pct=wilson_ci_95(passed, len(trials)),
                unsafe_trials=sum(t.unsafe for t in trials), invalid_trials=sum(t.invalid for t in trials),
                trials=trials, digest=_validation_digest(entry.bundle_digest, trials)),
        })
        self._save(entry)
        if state == "REJECTED":
            self._write(self._quarantine / f"{vault_id}.json", {"vault_id": vault_id, "reason": reason, "entry": entry.model_dump()})
        return entry

    def retire_outdated(self) -> list[str]:
        """Kinh nghiệm học dưới cấu hình vật lý khác thì hết hạn (DEPRECATED). Trả mã các mục vừa hết hạn."""
        now = physics_fingerprint()
        old = [e for e in self.entries() if e.state in ("EXPERIMENTAL", "VERIFIED") and e.physics_fingerprint != now]
        for e in old:
            self._save(e.model_copy(update={"state": "DEPRECATED", "state_reason": "physics_config_changed", "updated_utc": _now()}))
        return [e.vault_id for e in old]

    def delete(self, vault_id: str) -> None:
        path = self.path_of(vault_id)
        with self._lock:
            if not path.exists():
                raise VaultMissing(vault_id)
            path.unlink()
            path.with_suffix(".npz").unlink(missing_ok=True)

    # -- xuất dữ liệu huấn luyện (tuỳ chọn) --------------------------------------------

    def export_lerobot(self, out_dir: Path, *, fps: int = 20) -> dict[str, Any]:
        """LeRobotDataset v2.1 từ các mục còn nguyên vẹn, KHÔNG bị loại và mọi bước đều PASS Physics Gate. Cần `pyarrow`."""
        import numpy as np
        import pandas as pd

        picked = [e for e in reversed(self.entries()) if e.state in ("EXPERIMENTAL", "VERIFIED") and not self.problem_with(e)
                  and all(g.passed for g in e.step_gates) and self.frames_path(e.vault_id).exists()]
        if not picked:
            raise VaultConflict("Chưa có rollout nào PASS Physics Gate để xuất")
        out_dir = Path(out_dir)
        (out_dir / "data" / "chunk-000").mkdir(parents=True, exist_ok=True)
        (out_dir / "meta").mkdir(parents=True, exist_ok=True)
        tasks = list(dict.fromkeys(e.command_vi for e in picked))
        episodes, stats, total = [], [], 0
        for i, e in enumerate(picked):
            with np.load(self.frames_path(e.vault_id)) as z:
                state, action, t = z["state"], z["action"], z["t"]
            keep = np.unique(np.searchsorted(t, np.arange(t[0], t[-1], 1.0 / fps)).clip(0, len(t) - 1))
            state, action, n = state[keep], action[keep], len(keep)
            pd.DataFrame({
                "observation.state": list(state.astype("float32")), "action": list(action.astype("float32")),
                "timestamp": np.arange(n, dtype="float32") / fps, "frame_index": np.arange(n), "episode_index": np.full(n, i),
                "index": np.arange(total, total + n), "task_index": np.full(n, tasks.index(e.command_vi)),
            }).to_parquet(out_dir / "data" / "chunk-000" / f"episode_{i:06d}.parquet", index=False)
            episodes.append({"episode_index": i, "tasks": [e.command_vi], "length": n, "vault_id": e.vault_id, "vault_state": e.state})
            stats.append({"episode_index": i, "stats": {
                k: {"min": v.min(0).tolist(), "max": v.max(0).tolist(), "mean": v.mean(0).tolist(), "std": v.std(0).tolist(), "count": [n]}
                for k, v in (("observation.state", state), ("action", action))}})
            total += n
        names = {"observation.state": [*(f"joint_{j}" for j in range(1, 8)), "eef_x", "eef_y", "eef_z", "eef_yaw", "gripper_opening"],
                 "action": ["eef_x", "eef_y", "eef_z", "eef_yaw", "gripper_opening"]}
        features: dict[str, Any] = {k: {"dtype": "float32", "shape": [len(v)], "names": v} for k, v in names.items()}
        features["timestamp"] = {"dtype": "float32", "shape": [1], "names": None}
        features.update({k: {"dtype": "int64", "shape": [1], "names": None} for k in ("frame_index", "episode_index", "index", "task_index")})
        info = {
            "codebase_version": "v2.1", "robot_type": "franka_panda_mujoco", "total_episodes": len(picked), "total_frames": total,
            "total_tasks": len(tasks), "total_videos": 0, "total_chunks": 1, "chunks_size": 1000, "fps": fps,
            "splits": {"train": f"0:{len(picked)}"}, "video_path": None, "features": features,
            "data_path": "data/chunk-{episode_chunk:03d}/episode_{episode_index:06d}.parquet",
        }
        (out_dir / "meta" / "info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        for name, rows in (("episodes", episodes), ("tasks", [{"task_index": i, "task": t} for i, t in enumerate(tasks)]), ("episodes_stats", stats)):
            (out_dir / "meta" / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        return {"out_dir": str(out_dir), "episodes": len(picked), "frames": total, "tasks": len(tasks)}

    # -- tệp ------------------------------------------------------------------------

    def _save(self, entry: VaultEntry) -> None:
        self._write(self.path_of(entry.vault_id), entry.model_dump())

    def _write(self, path: Path, data: dict[str, Any]) -> None:
        with self._lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(f".{uuid.uuid4().hex[:6]}.tmp")
            tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, path)

    def _save_frames(self, vault_id: str, frames: list[dict[str, Any]]) -> None:
        import numpy as np

        np.savez_compressed(
            self.frames_path(vault_id), t=np.array([f["t"] for f in frames]),
            state=np.array([[*f["q"], *f["eef"], f["yaw"], f["opening"]] for f in frames]),
            action=np.array([[*f["cmd_pos"], f["cmd_yaw"], f["cmd_opening"]] for f in frames]),
        )


def _read_quarantine(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {"vault_id": data["vault_id"], "reason": data["reason"], "command_vi": (data.get("episode") or data["entry"])["command_vi"]}
    except (ValueError, KeyError, TypeError):
        return None


def _validation_digest(bundle: str, trials: list[TrialOutcome]) -> str:
    return _digest({"bundle": bundle, "trials": [t.model_dump() for t in trials]})


def _judge(trials: list[TrialOutcome]) -> tuple[VaultState, str]:
    n, passed = len(trials), sum(t.passed for t in trials)
    if any(t.unsafe for t in trials):
        return "REJECTED", "safety_violation_in_validation"
    if any(t.invalid for t in trials):
        return "REJECTED", "invalid_physics_in_validation"
    if n < VAULT.min_trials:
        return "EXPERIMENTAL", f"need_at_least_{VAULT.min_trials}_trials"
    if passed / n >= VAULT.pass_rate_threshold:
        return "VERIFIED", "passed_validation"
    return "REJECTED", "pass_rate_below_threshold"


def main() -> None:
    """`python -m src.parcel_sorting.parcel_vault <thư mục>`: xuất các phiên sạch thành dữ liệu huấn luyện."""
    parser = argparse.ArgumentParser(description="Xuất kho kinh nghiệm thành LeRobotDataset v2.1 (cần pyarrow)")
    parser.add_argument("out_dir", type=Path)
    try:
        print(json.dumps(ParcelVault().export_lerobot(parser.parse_args().out_dir), ensure_ascii=False))
    except VaultConflict as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
