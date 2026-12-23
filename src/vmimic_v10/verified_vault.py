"""
V-Mimic v10.0 — Trustworthy Verified Skill Vault & Quarantine Registry
----------------------------------------------------------------------
Upgrades skill storage into a strict, auditable registry with explicit lifecycle states:
  - EXPERIMENTAL : Newly extracted skill awaiting sufficient simulation validation.
  - VERIFIED     : Passed randomized validation gate (pass_rate >= 0.80 AND 0 safety violations).
  - REJECTED     : Failed validation gate; quarantined and BLOCKED from production execution/export.
  - DEPRECATED   : Superseded by a newer skill version.

Failed rollouts are NEVER merged into verified datasets; they are stored separately
under `quarantine/` for failure diagnostics and recovery memory learning.
"""

from __future__ import annotations

import json
import math
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Literal

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_VAULT_ROOT = ROOT_DIR / "outputs" / "v10_vault"
SkillState = Literal["EXPERIMENTAL", "VERIFIED", "REJECTED", "DEPRECATED"]

_LOCK = threading.Lock()


def wilson_ci_95(successes: int, total: int) -> tuple[float, float]:
    """95% Wilson score confidence interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = successes / total
    denom = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * total)) / total) / denom
    return (round(max(0.0, center - half) * 100.0, 1), round(min(1.0, center + half) * 100.0, 1))


class VerifiedSkillVault:
    """Trustworthy lifecycle-gated registry for object-centric skills."""

    def __init__(self, vault_root: str | Path | None = None) -> None:
        self.root = Path(vault_root) if vault_root is not None else DEFAULT_VAULT_ROOT
        self.root.mkdir(parents=True, exist_ok=True)
        self.registry_file = self.root / "skill_registry.json"
        self.quarantine_dir = self.root / "quarantine"
        self.quarantine_dir.mkdir(parents=True, exist_ok=True)
        self.skills_dir = self.root / "skills"
        self.skills_dir.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict[str, Any]:
        if not self.registry_file.exists():
            return {"schema_version": "10.0", "skills": []}
        try:
            return json.loads(self.registry_file.read_text(encoding="utf-8"))
        except Exception:
            return {"schema_version": "10.0", "skills": []}

    def _save(self, data: dict[str, Any]) -> None:
        with _LOCK:
            self.root.mkdir(parents=True, exist_ok=True)
            tmp = self.registry_file.with_suffix(f".{uuid.uuid4().hex[:6]}.tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(str(tmp), str(self.registry_file))

    def register_skill(
        self,
        skill_id: str,
        skill_name: str,
        version: str,
        provenance: dict[str, Any],
        supported_embodiments: list[str],
        preconditions: list[str],
        postconditions: list[str],
        environment_assumptions: list[str],
        safety_constraints: dict[str, Any],
        skill_artifact: dict[str, Any],
        disambiguated_rules: dict[str, Any] | None = None,
        policy_checkpoint_path: str = "",
        known_limitations: list[str] | None = None,
    ) -> dict[str, Any]:
        """Registers a new skill strictly as EXPERIMENTAL until validated."""
        art_path = self.skills_dir / f"{skill_id}_{version}.json"
        art_path.write_text(json.dumps(skill_artifact, indent=2, ensure_ascii=False), encoding="utf-8")

        entry = {
            "skill_id": skill_id,
            "skill_name": skill_name,
            "version": version,
            "state": "EXPERIMENTAL",
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "provenance": provenance,
            "supported_embodiments": supported_embodiments,
            "preconditions": preconditions,
            "postconditions": postconditions,
            "environment_assumptions": environment_assumptions,
            "safety_constraints": safety_constraints,
            "disambiguated_rules": disambiguated_rules or {},
            "policy_checkpoint_path": policy_checkpoint_path,
            "artifact_path": str(art_path),
            "evaluation_results": {},
            "failure_history": [],
            "known_limitations": known_limitations
            or [
                "Validated in MuJoCo simulation only; real-world hardware requires force-limited pilot testing.",
                "RGB-D camera detector assumes visible, non-completely-occluded target objects.",
            ],
        }

        reg = self._load()
        reg["skills"] = [s for s in reg["skills"] if not (s["skill_id"] == skill_id and s["version"] == version)]
        reg["skills"].insert(0, entry)
        self._save(reg)
        return entry

    def evaluate_and_transition(
        self,
        skill_id: str,
        version: str,
        n_trials: int,
        n_passed: int,
        safety_violations: int,
        failure_cases: list[dict[str, Any]] | None = None,
        min_pass_rate: float = 0.80,
        min_trials: int = 5,
    ) -> dict[str, Any]:
        """
        Applies strict promotion gate:
          - If n_trials < min_trials -> stays EXPERIMENTAL
          - If safety_violations > 0 or pass_rate < min_pass_rate -> REJECTED + quarantined!
          - Else -> VERIFIED
        """
        reg = self._load()
        target = next((s for s in reg["skills"] if s["skill_id"] == skill_id and s["version"] == version), None)
        if target is None:
            raise KeyError(f"Skill {skill_id}@{version} not found in registry")

        rate = (n_passed / n_trials) if n_trials > 0 else 0.0
        ci_lo, ci_hi = wilson_ci_95(n_passed, n_trials)
        if n_trials < min_trials:
            new_state: SkillState = "EXPERIMENTAL"
        elif safety_violations == 0 and rate >= min_pass_rate:
            new_state = "VERIFIED"
        else:
            new_state = "REJECTED"

        target["state"] = new_state
        target["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        target["evaluation_results"] = {
            "n_trials": n_trials,
            "n_passed": n_passed,
            "pass_rate_pct": round(rate * 100.0, 1),
            "wilson_ci_95_pct": [ci_lo, ci_hi],
            "safety_violations": safety_violations,
            "promotion_gate": {
                "min_pass_rate_pct": round(min_pass_rate * 100.0, 1),
                "min_trials": min_trials,
                "max_safety_violations": 0,
            },
        }
        if failure_cases:
            target["failure_history"] = (target.get("failure_history", []) + failure_cases)[-50:]
            self.quarantine_rollouts(skill_id, version, failure_cases)

        self._save(reg)
        return target

    def quarantine_rollouts(
        self,
        skill_id: str,
        version: str,
        failed_rollouts: list[dict[str, Any]],
    ) -> str:
        """Stores failed rollouts strictly separately from verified datasets."""
        q_path = self.quarantine_dir / f"{skill_id}_{version}_{int(time.time())}.json"
        q_path.write_text(
            json.dumps(
                {
                    "skill_id": skill_id,
                    "version": version,
                    "quarantined": True,
                    "verified_for_training": False,
                    "count": len(failed_rollouts),
                    "rollouts": failed_rollouts,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return str(q_path)

    def deprecate(self, skill_id: str, version: str, reason: str = "") -> dict[str, Any]:
        reg = self._load()
        target = next((s for s in reg["skills"] if s["skill_id"] == skill_id and s["version"] == version), None)
        if target is None:
            raise KeyError(f"Skill {skill_id}@{version} not found")
        target["state"] = "DEPRECATED"
        target["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        if reason:
            target.setdefault("known_limitations", []).append(f"Deprecated: {reason}")
        self._save(reg)
        return target

    def update_disambiguated_rules(self, skill_id: str, version: str, rules: dict[str, Any]) -> None:
        reg = self._load()
        target = next((s for s in reg["skills"] if s["skill_id"] == skill_id and s["version"] == version), None)
        if target is not None:
            target["disambiguated_rules"] = rules
            target["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self._save(reg)

    def list_skills(self, state: SkillState | None = None) -> list[dict[str, Any]]:
        skills = self._load().get("skills", [])
        if state is None:
            return skills
        return [s for s in skills if s.get("state") == state]

    def get_verified_skills(self) -> list[dict[str, Any]]:
        return self.list_skills(state="VERIFIED")

    def list_quarantined_files(self) -> list[str]:
        return sorted(str(p.name) for p in self.quarantine_dir.glob("*.json"))
