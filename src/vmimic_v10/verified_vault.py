"""
V-Mimic v10.1 — Trustworthy Verified Skill Vault & Immutable Bundle Eligibility Gate
------------------------------------------------------------------------------------
Upgrades skill storage into a strict, auditable registry with explicit lifecycle states:
  - EXPERIMENTAL : Newly extracted skill (or invalidated after rule/artifact mutation).
  - VERIFIED     : Passed randomized validation gate (pass_rate >= 0.80 AND 0 safety violations)
                   bound to an immutable `verified_bundle_digest`.
  - REJECTED     : Failed validation gate OR had ANY safety violation (even with n_trials < min_trials!);
                   quarantined and BLOCKED from execution/export.
  - DEPRECATED   : Superseded by a newer skill version; BLOCKED from execution.

Failed rollouts are NEVER merged into verified datasets; they are stored separately
under `quarantine/` for failure diagnostics and recovery memory learning.
"""

from __future__ import annotations

import hashlib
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


def compute_file_sha256(path: str | Path) -> str:
    """Returns full SHA-256 hex digest of a file, or empty string if missing/empty."""
    if not path:
        return ""
    p = Path(path)
    if not p.exists() or not p.is_file():
        return ""
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_bundle_digest(
    *,
    skill_artifact: dict[str, Any],
    provenance: dict[str, Any],
    disambiguated_rules: dict[str, Any],
    policy_checkpoint_sha256: str,
    supported_embodiments: list[str],
    safety_constraints: dict[str, Any],
) -> str:
    """Computes deterministic SHA-256 digest binding skill + provenance + rules + model + safety."""
    payload = {
        "provenance_hash": skill_artifact.get("provenance_hash", provenance.get("hash", "")),
        "primary_object_id": skill_artifact.get("primary_object_id"),
        "primary_tray_id": skill_artifact.get("primary_tray_id"),
        "grasp_offset_local_xyz": skill_artifact.get("grasp_offset_local_xyz"),
        "place_offset_local_xyz": skill_artifact.get("place_offset_local_xyz"),
        "learned_force_ceiling_n": skill_artifact.get("learned_force_ceiling_n"),
        "resolved_hypothesis": disambiguated_rules.get("resolved_hypothesis"),
        "disambiguated_rules": disambiguated_rules,
        "policy_checkpoint_sha256": policy_checkpoint_sha256 or "",
        "supported_embodiments": sorted(str(e) for e in supported_embodiments),
        "safety_constraints": safety_constraints,
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class VerifiedSkillVault:
    """Trustworthy lifecycle-gated registry for immutable object-centric skill bundles."""

    def __init__(self, vault_root: str | Path | None = None) -> None:
        self.root = Path(vault_root) if vault_root is not None else DEFAULT_VAULT_ROOT
        self.root.mkdir(parents=True, exist_ok=True)
        self.registry_file = self.root / "skill_registry.json"
        self.quarantine_dir = self.root / "quarantine"
        self.quarantine_dir.mkdir(parents=True, exist_ok=True)
        self.skills_dir = self.root / "skills"
        self.skills_dir.mkdir(parents=True, exist_ok=True)

    def _load_unlocked(self) -> dict[str, Any]:
        if not self.registry_file.exists():
            return {"schema_version": "10.1", "skills": []}
        try:
            data = json.loads(self.registry_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("skills"), list):
                return data
            return {"schema_version": "10.1", "skills": []}
        except Exception:
            return {"schema_version": "10.1", "skills": []}

    def _save_unlocked(self, data: dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = self.registry_file.with_suffix(f".{uuid.uuid4().hex[:6]}.tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(str(tmp), str(self.registry_file))

    def _load(self) -> dict[str, Any]:
        with _LOCK:
            return self._load_unlocked()

    def _save(self, data: dict[str, Any]) -> None:
        with _LOCK:
            self._save_unlocked(data)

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
        policy_checkpoint_sha256: str = "",
        validated_observation_mode: str = "",
        known_limitations: list[str] | None = None,
    ) -> dict[str, Any]:
        """Registers a new immutable skill bundle strictly as EXPERIMENTAL until validated."""
        art_path = self.skills_dir / f"{skill_id}_{version}.json"

        rules = disambiguated_rules or {}
        ckpt_sha = policy_checkpoint_sha256 or compute_file_sha256(policy_checkpoint_path)
        digest = compute_bundle_digest(
            skill_artifact=skill_artifact,
            provenance=provenance,
            disambiguated_rules=rules,
            policy_checkpoint_sha256=ckpt_sha,
            supported_embodiments=supported_embodiments,
            safety_constraints=safety_constraints,
        )

        entry = {
            "skill_id": skill_id,
            "skill_name": skill_name,
            "version": version,
            "state": "EXPERIMENTAL",
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "provenance": provenance,
            "supported_embodiments": list(supported_embodiments),
            "preconditions": list(preconditions),
            "postconditions": list(postconditions),
            "environment_assumptions": list(environment_assumptions),
            "safety_constraints": dict(safety_constraints),
            "disambiguated_rules": dict(rules),
            "policy_checkpoint_path": policy_checkpoint_path,
            "policy_checkpoint_sha256": ckpt_sha,
            "validated_observation_mode": validated_observation_mode,
            "bundle_digest": digest,
            "verified_bundle_digest": "",
            "verification_invalidated_reason": "",
            "artifact_path": str(art_path),
            "evaluation_results": {},
            "failure_history": [],
            "known_limitations": known_limitations
            or [
                "Validated in MuJoCo simulation only; real-world hardware requires force-limited pilot testing.",
                "RGB-D camera detector assumes visible, non-completely-occluded target objects.",
            ],
        }

        with _LOCK:
            self.skills_dir.mkdir(parents=True, exist_ok=True)
            art_tmp = art_path.with_suffix(f".{uuid.uuid4().hex[:6]}.tmp")
            art_tmp.write_text(json.dumps(skill_artifact, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(str(art_tmp), str(art_path))
            reg = self._load_unlocked()
            reg["skills"] = [s for s in reg["skills"] if not (s["skill_id"] == skill_id and s["version"] == version)]
            reg["skills"].insert(0, entry)
            self._save_unlocked(reg)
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
        observation_mode: str = "",
    ) -> dict[str, Any]:
        """
        Applies strict promotion gate (safety violations ALWAYS reject regardless of n_trials!):
          - If safety_violations > 0 -> REJECTED + quarantined (even if n_trials < min_trials!)
          - Else if n_trials < min_trials -> stays EXPERIMENTAL
          - Else if pass_rate >= min_pass_rate -> VERIFIED (locks verified_bundle_digest!)
          - Else -> REJECTED + quarantined!
        """
        with _LOCK:
            reg = self._load_unlocked()
            target = next((s for s in reg["skills"] if s["skill_id"] == skill_id and s["version"] == version), None)
            if target is None:
                raise KeyError(f"Skill {skill_id}@{version} not found in registry")

            rate = (n_passed / n_trials) if n_trials > 0 else 0.0
            ci_lo, ci_hi = wilson_ci_95(n_passed, n_trials)
            if safety_violations > 0:
                new_state: SkillState = "REJECTED"
            elif n_trials < min_trials:
                new_state = "EXPERIMENTAL"
            elif rate >= min_pass_rate:
                new_state = "VERIFIED"
            else:
                new_state = "REJECTED"

            target["state"] = new_state
            target["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            if observation_mode:
                target["validated_observation_mode"] = observation_mode
            if new_state == "VERIFIED":
                target["verified_bundle_digest"] = target.get("bundle_digest", "")
                target["verification_invalidated_reason"] = ""
            else:
                target["verified_bundle_digest"] = ""

            target["evaluation_results"] = {
                "n_trials": n_trials,
                "n_passed": n_passed,
                "pass_rate_pct": round(rate * 100.0, 1),
                "wilson_ci_95_pct": [ci_lo, ci_hi],
                "safety_violations": safety_violations,
                "observation_mode": observation_mode or target.get("validated_observation_mode", ""),
                "promotion_gate": {
                    "min_pass_rate_pct": round(min_pass_rate * 100.0, 1),
                    "min_trials": min_trials,
                    "max_safety_violations": 0,
                },
            }
            if failure_cases:
                target["failure_history"] = (target.get("failure_history", []) + failure_cases)[-50:]
                self.quarantine_rollouts(skill_id, version, failure_cases)

            self._save_unlocked(reg)
            return dict(target)

    def quarantine_rollouts(
        self,
        skill_id: str,
        version: str,
        failed_rollouts: list[dict[str, Any]],
    ) -> str:
        """Stores failed rollouts strictly separately from verified datasets."""
        q_path = self.quarantine_dir / f"{skill_id}_{version}_{int(time.time())}_{uuid.uuid4().hex[:4]}.json"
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
        with _LOCK:
            reg = self._load_unlocked()
            target = next((s for s in reg["skills"] if s["skill_id"] == skill_id and s["version"] == version), None)
            if target is None:
                raise KeyError(f"Skill {skill_id}@{version} not found")
            target["state"] = "DEPRECATED"
            target["verified_bundle_digest"] = ""
            target["verification_invalidated_reason"] = reason or "deprecated_by_operator"
            target["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            if reason:
                target.setdefault("known_limitations", []).append(f"Deprecated: {reason}")
            self._save_unlocked(reg)
            return dict(target)

    def update_disambiguated_rules(self, skill_id: str, version: str, rules: dict[str, Any]) -> dict[str, Any] | None:
        """Updates rules and INVALIDATES verification status if the bundle digest changed."""
        with _LOCK:
            reg = self._load_unlocked()
            target = next((s for s in reg["skills"] if s["skill_id"] == skill_id and s["version"] == version), None)
            if target is None:
                return None

            old_digest = target.get("bundle_digest", "")
            art_path = Path(target.get("artifact_path", ""))
            art_data: dict[str, Any] = {}
            if art_path.exists():
                try:
                    art_data = json.loads(art_path.read_text(encoding="utf-8"))
                except Exception:
                    art_data = {}

            new_digest = compute_bundle_digest(
                skill_artifact=art_data,
                provenance=target.get("provenance", {}),
                disambiguated_rules=rules,
                policy_checkpoint_sha256=target.get("policy_checkpoint_sha256", ""),
                supported_embodiments=target.get("supported_embodiments", []),
                safety_constraints=target.get("safety_constraints", {}),
            )
            target["disambiguated_rules"] = dict(rules)
            target["bundle_digest"] = new_digest
            target["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

            if new_digest != old_digest and target.get("state") == "VERIFIED":
                target["state"] = "EXPERIMENTAL"
                target["verified_bundle_digest"] = ""
                target["verification_invalidated_reason"] = "disambiguated_rules_changed"

            self._save_unlocked(reg)
            return dict(target)

    def get_skill(self, skill_id: str, version: str) -> dict[str, Any] | None:
        return next(
            (s for s in self._load().get("skills", []) if s.get("skill_id") == skill_id and s.get("version") == version),
            None,
        )

    def check_execution_eligibility(
        self,
        skill_id: str,
        version: str,
        *,
        embodiment: str,
        observation_mode: str = "",
        current_bundle_digest: str | None = None,
        allow_experimental: bool = False,
        require_matching_observation_mode: bool = False,
    ) -> dict[str, Any]:
        """
        Strict fail-closed runtime eligibility gate before ANY robot motion begins.
        Blocks REJECTED, DEPRECATED, stale/missing/mutated digests, unsupported embodiments,
        tampered checkpoints, and (unless allow_experimental=True) EXPERIMENTAL skills.
        Tracks `observation_mode_mismatch` telemetry (opt-in hard block via
        `require_matching_observation_mode=True`).
        """
        entry = self.get_skill(skill_id, version)
        if entry is None:
            return {
                "eligible": False,
                "state": "MISSING",
                "channel": "BLOCKED",
                "reason": f"Skill {skill_id}@{version} is not registered in vault",
                "bundle_digest": "",
                "validated_observation_mode": "",
                "observation_mode_mismatch": False,
            }

        state = str(entry.get("state", "EXPERIMENTAL"))
        digest = str(entry.get("bundle_digest", "")).strip()
        validated_obs_mode = str(entry.get("validated_observation_mode", "") or "").strip()
        obs_mismatch = bool(
            observation_mode
            and validated_obs_mode
            and observation_mode != validated_obs_mode
        )
        obs_meta = {
            "validated_observation_mode": validated_obs_mode,
            "observation_mode_mismatch": obs_mismatch,
        }

        # Hard blocks — NEVER allowed even in experimental mode!
        if state == "REJECTED":
            return {"eligible": False, "state": state, "channel": "BLOCKED", "reason": "skill_rejected_and_quarantined", "bundle_digest": digest, **obs_meta}
        if state == "DEPRECATED":
            return {"eligible": False, "state": state, "channel": "BLOCKED", "reason": "skill_deprecated", "bundle_digest": digest, **obs_meta}

        # Embodiment compatibility check
        supported = entry.get("supported_embodiments", [])
        if supported and embodiment not in supported:
            return {
                "eligible": False,
                "state": state,
                "channel": "BLOCKED",
                "reason": f"unsupported_embodiment:{embodiment}",
                "bundle_digest": digest,
                **obs_meta,
            }

        # Checkpoint integrity check (detect tampered or missing model file!)
        ckpt_path = str(entry.get("policy_checkpoint_path", ""))
        ckpt_sha_expected = str(entry.get("policy_checkpoint_sha256", ""))
        if ckpt_sha_expected:
            actual_sha = compute_file_sha256(ckpt_path)
            if not actual_sha or actual_sha != ckpt_sha_expected:
                return {
                    "eligible": False,
                    "state": state,
                    "channel": "BLOCKED",
                    "reason": "policy_checkpoint_digest_mismatch",
                    "bundle_digest": digest,
                    **obs_meta,
                }

        # Bundle digest match check (fail-closed on missing or mutated digest!)
        if current_bundle_digest is not None:
            if not digest or current_bundle_digest != digest:
                return {
                    "eligible": False,
                    "state": state,
                    "channel": "BLOCKED",
                    "reason": "bundle_digest_mismatch_mutated_skill_or_rules",
                    "bundle_digest": digest,
                    **obs_meta,
                }

        if state == "VERIFIED":
            ver_digest = str(entry.get("verified_bundle_digest", "")).strip()
            # Fail-closed: VERIFIED MUST carry a non-empty verified_bundle_digest matching bundle_digest!
            if not digest or not ver_digest or ver_digest != digest:
                return {
                    "eligible": False,
                    "state": state,
                    "channel": "BLOCKED",
                    "reason": "verified_bundle_digest_missing_or_stale",
                    "bundle_digest": digest,
                    **obs_meta,
                }
            if require_matching_observation_mode and obs_mismatch:
                return {
                    "eligible": False,
                    "state": state,
                    "channel": "BLOCKED",
                    "reason": f"observation_mode_mismatch:{validated_obs_mode}->{observation_mode}",
                    "bundle_digest": digest,
                    **obs_meta,
                }
            return {
                "eligible": True,
                "state": state,
                "channel": "VERIFIED_PRODUCTION",
                "reason": "ok",
                "bundle_digest": digest,
                **obs_meta,
            }

        # EXPERIMENTAL state
        if allow_experimental:
            return {
                "eligible": True,
                "state": state,
                "channel": "EXPERIMENTAL_ISOLATED",
                "reason": "allowed_under_explicit_experimental_flag",
                "bundle_digest": digest,
                **obs_meta,
            }
        return {
            "eligible": False,
            "state": state,
            "channel": "BLOCKED",
            "reason": f"skill_not_verified:{entry.get('verification_invalidated_reason') or 'awaiting_validation'}",
            "bundle_digest": digest,
            **obs_meta,
        }

    def list_skills(self, state: SkillState | None = None) -> list[dict[str, Any]]:
        skills = self._load().get("skills", [])
        if state is None:
            return skills
        return [s for s in skills if s.get("state") == state]

    def get_verified_skills(self) -> list[dict[str, Any]]:
        return self.list_skills(state="VERIFIED")

    def list_quarantined_files(self) -> list[str]:
        return sorted(str(p.name) for p in self.quarantine_dir.glob("*.json"))
