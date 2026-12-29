"""
V-Mimic v10.1 — Active Hypothesis Disambiguation, Conflict Detection & Clarification
------------------------------------------------------------------------------------
When a human employee demonstrates placing an equipment item (e.g., VNPT modem)
into a red tray on the left, multiple competing hypotheses explain the goal:
  - ALWAYS_COLOR_RED     : Always place into the red tray (regardless of side).
  - ALWAYS_COLOR_BLUE    : Always place into the blue tray.
  - ALWAYS_SIDE_LEFT     : Always place into the left tray (regardless of color).
  - ALWAYS_SIDE_RIGHT    : Always place into the right tray.
  - NEAREST_TRAY         : Always place into the tray nearest to the object.
  - CATEGORY_FIBER_HOME  : Always place into the tray labeled `fiber_home`.
  - CATEGORY_EXPRESS     : Always place into the tray labeled `express_business`.

v10.1 Upgrades (I7, I9):
  - Tracks `conflict_detected`, `conflict_reason`, and `session_revision`.
  - Detects contradictory / negated / vague Vietnamese phrasing (never silently
    collapses posterior onto a guess!).
  - Adds `detect_demo_language_conflict(...)` so demo-vs-language contradictions
    always pause and ask the employee to resolve explicitly.
  - Symmetric across red/blue, left/right, nearest, and service categories.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

HYPOTHESES = (
    "ALWAYS_COLOR_RED",
    "ALWAYS_COLOR_BLUE",
    "ALWAYS_SIDE_LEFT",
    "ALWAYS_SIDE_RIGHT",
    "NEAREST_TRAY",
    "CATEGORY_FIBER_HOME",
    "CATEGORY_EXPRESS",
)

_SOURCE = r"\b(?:từ|khỏi)\s+(?:trong\s+|cái\s+)?(?:khay|hộp|rổ|thùng|bên|màu)\b"
_SOURCE_THEN_DEST = re.compile(
    _SOURCE + r".{0,30}?\s(?P<dst>(?:(?:bỏ|để|đặt|chuyển|đưa|cho|xếp|cất)\s+)?(?:sang|qua|vào|về|đến|tới)\b)"
)
_SOURCE_ONLY = re.compile(_SOURCE)
_CONCESSION_CLAUSE = re.compile(
    r"\b(?:bất kể|không kể|dù|du|regardless of)\s+(?:ở\s+)?"
    r"(?:bên\s+|khay\s+|màu\s+|vị trí\s+)?"
    r"(?:trái|phải|đỏ|xanh|màu|vị trí|side|color)"
    r"(?:\s*(?:hay|hoặc|or|/)\s*(?:ở\s+)?(?:bên\s+|khay\s+|màu\s+)?(?:trái|phải|đỏ|xanh|màu|vị trí|side|color))?",
    re.IGNORECASE,
)

HYPOTHESIS_LABELS_VI: dict[str, str] = {
    "ALWAYS_COLOR_RED": "Luôn đặt vào khay MÀU ĐỎ (bất kể trái/phải)",
    "ALWAYS_COLOR_BLUE": "Luôn đặt vào khay MÀU XANH (bất kể trái/phải)",
    "ALWAYS_SIDE_LEFT": "Luôn đặt vào khay BÊN TRÁI (bất kể màu)",
    "ALWAYS_SIDE_RIGHT": "Luôn đặt vào khay BÊN PHẢI (bất kể màu)",
    "NEAREST_TRAY": "Luôn đặt vào khay GẦN VẬT NHẤT",
    "CATEGORY_FIBER_HOME": "Luôn đặt vào khay đúng NHÓM DỊCH VỤ Internet gia đình (fiber_home)",
    "CATEGORY_EXPRESS": "Luôn đặt vào khay đúng NHÓM DỊCH VỤ doanh nghiệp/nhanh (express_business)",
}


def predict_tray_for_hypothesis(
    hypothesis: str,
    obj_pos_xy: tuple[float, float] | np.ndarray,
    trays: dict[str, dict[str, Any]],
) -> str | None:
    """Maps a goal hypothesis to a concrete tray_id in the current scene layout."""
    if not trays:
        return None
    items = list(trays.items())

    if hypothesis == "ALWAYS_COLOR_RED":
        for tid, info in items:
            if info.get("color") == "red" or "red" in tid:
                return tid
    elif hypothesis == "ALWAYS_COLOR_BLUE":
        for tid, info in items:
            if info.get("color") == "blue" or "blue" in tid:
                return tid
    elif hypothesis == "ALWAYS_SIDE_LEFT":
        return max(items, key=lambda kv: float(kv[1]["pos"][1]))[0]
    elif hypothesis == "ALWAYS_SIDE_RIGHT":
        return min(items, key=lambda kv: float(kv[1]["pos"][1]))[0]
    elif hypothesis == "NEAREST_TRAY":
        ox, oy = float(obj_pos_xy[0]), float(obj_pos_xy[1])
        return min(
            items,
            key=lambda kv: math.hypot(float(kv[1]["pos"][0]) - ox, float(kv[1]["pos"][1]) - oy),
        )[0]
    elif hypothesis == "CATEGORY_FIBER_HOME":
        for tid, info in items:
            if info.get("category") == "fiber_home":
                return tid
    elif hypothesis == "CATEGORY_EXPRESS":
        for tid, info in items:
            if info.get("category") == "express_business":
                return tid
    return None


def detect_demo_language_conflict(
    demo_tray_id: str,
    trays_at_demo: dict[str, dict[str, Any]],
    language_rule: str,
    obj_pos_xy: tuple[float, float] | np.ndarray,
) -> tuple[bool, str]:
    """Checks whether a stated Vietnamese rule contradicts the demonstrated placement tray."""
    if not demo_tray_id or not trays_at_demo or not language_rule:
        return False, ""
    if language_rule not in HYPOTHESES:
        return True, f"unsupported_rule:{language_rule}"
    pred = predict_tray_for_hypothesis(language_rule, obj_pos_xy, trays_at_demo)
    if pred is not None and pred != demo_tray_id:
        return True, f"demo_chose_{demo_tray_id}_but_language_rule_{language_rule}_predicts_{pred}"
    return False, ""


@dataclass
class ClarificationState:
    posterior: dict[str, float] = field(
        default_factory=lambda: {h: 1.0 / len(HYPOTHESES) for h in HYPOTHESES}
    )
    resolved_hypothesis: str | None = None
    questions_asked: int = 0
    conflict_detected: bool = False
    conflict_reason: str = ""
    session_revision: str = ""
    history: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "posterior": {k: round(float(v), 4) for k, v in self.posterior.items()},
            "resolved_hypothesis": self.resolved_hypothesis,
            "questions_asked": self.questions_asked,
            "conflict_detected": self.conflict_detected,
            "conflict_reason": self.conflict_reason,
            "session_revision": self.session_revision,
            "history": list(self.history),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ClarificationState":
        st = cls()
        if "posterior" in data:
            st.posterior = {h: float(data["posterior"].get(h, 0.0)) for h in HYPOTHESES}
        st.resolved_hypothesis = data.get("resolved_hypothesis")
        st.questions_asked = int(data.get("questions_asked", 0))
        st.conflict_detected = bool(data.get("conflict_detected", False))
        st.conflict_reason = str(data.get("conflict_reason", ""))
        st.session_revision = str(data.get("session_revision", ""))
        st.history = list(data.get("history", []))
        return st


_CAL_TRAYS_DEFAULT: dict[str, dict[str, Any]] = {
    "tray_red": {"pos": [0.21, 0.16, 0.005], "color": "red", "category": "fiber_home"},
    "tray_blue": {"pos": [0.21, -0.16, 0.005], "color": "blue", "category": "express_business"},
}
_CAL_TRAYS_SWAPPED: dict[str, dict[str, Any]] = {
    "tray_red": {"pos": [0.21, -0.16, 0.005], "color": "red", "category": "fiber_home"},
    "tray_blue": {"pos": [0.21, 0.16, 0.005], "color": "blue", "category": "express_business"},
}

# Deterministic Vietnamese calibration split (n_cal=29) spanning unambiguous Vietnamese
# instructions across all 7 hypotheses + single-demo layout-shift ambiguity cases.
DEFAULT_VIETNAMESE_CALIBRATION_SPLIT: tuple[dict[str, Any], ...] = (
    # --- 20 clear / disambiguated Vietnamese episodes ---
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Luôn đặt vào khay màu đỏ bất kể trái hay phải", "eval_xy": (0.04, 0.08), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_red"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Đặt modem vào khay đỏ dù bên trái hay bên phải", "eval_xy": (0.02, -0.05), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_red"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Từ nay luôn bỏ vào khay xanh bất kể vị trí", "eval_xy": (0.03, -0.09), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_blue"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Chuyển toàn bộ sang khay màu xanh", "eval_xy": (0.05, 0.07), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_blue"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Luôn đặt vào khay bên trái bất kể màu đỏ hay màu xanh", "eval_xy": (0.04, 0.08), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_blue"},
    {"demo_tray": "tray_red", "demo_xy": (-0.02, 0.05), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Xếp sang bên trái bất kể màu", "eval_xy": (-0.02, -0.06), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_red"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Luôn xếp vào khay bên phải bất kể màu", "eval_xy": (0.03, -0.09), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_red"},
    {"demo_tray": "tray_blue", "demo_xy": (0.05, -0.04), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Chuyển sang bên phải nhé", "eval_xy": (0.02, 0.06), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_blue"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Bỏ vào khay gần nhất", "eval_xy": (0.04, -0.09), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_blue"},
    {"demo_tray": "tray_blue", "demo_xy": (0.04, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Đặt vào khay gần nhất cho nhanh", "eval_xy": (0.04, 0.09), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_blue"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Phân loại theo gói gia đình", "eval_xy": (0.04, 0.08), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_red"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Xếp vào nhóm doanh nghiệp", "eval_xy": (0.03, -0.09), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_blue"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.04, 0.08), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_red"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.03, -0.09), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_blue"},
    {"demo_tray": "tray_red", "demo_xy": (0.02, 0.06), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.05, 0.10), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_red"},
    {"demo_tray": "tray_blue", "demo_xy": (0.01, -0.07), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.05, -0.10), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_blue"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Từ khay xanh chuyển sang khay đỏ", "eval_xy": (0.04, 0.08), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_red"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "Từ khay đỏ bỏ sang khay xanh", "eval_xy": (0.03, -0.09), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_blue"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_SWAPPED, "text_vi": "Luôn đặt vào khay màu đỏ", "eval_xy": (0.04, 0.08), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_red"},
    {"demo_tray": "tray_blue", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_SWAPPED, "text_vi": "Luôn đặt vào khay màu xanh", "eval_xy": (0.04, 0.08), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_blue"},
    # --- 9 ambiguous single-demo layout-shift episodes (true intent among consistent hypotheses) ---
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.04, -0.08), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_blue"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.03, 0.09), "eval_trays": _CAL_TRAYS_DEFAULT, "true_tray": "tray_red"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.04, -0.08), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_red"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.04, 0.08), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_red"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.04, 0.08), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_blue"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.03, -0.09), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_blue"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.03, -0.09), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_red"},
    {"demo_tray": "tray_red", "demo_xy": (0.04, 0.08), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.04, -0.08), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_blue"},
    {"demo_tray": "tray_blue", "demo_xy": (0.03, -0.09), "demo_trays": _CAL_TRAYS_DEFAULT, "text_vi": "", "eval_xy": (0.03, 0.09), "eval_trays": _CAL_TRAYS_SWAPPED, "true_tray": "tray_red"},
)


class ConformalCalibrator:
    """
    KnowNo (CoRL 2023) / IntroPlan (NeurIPS 2024) finite-sample split conformal calibrator.

    Given calibration nonconformity scores s_i = 1 - p_hat(y_i | x_i) for i = 1..n_cal
    and target miscoverage alpha in (0, 1):
        k    = ceil((n_cal + 1) * (1 - alpha))
        qhat = s_(k) if k <= n_cal else 1.0
        C_qhat(x) = { y : p_hat(y | x) >= 1 - qhat }

    Under exchangeability of calibration and test tasks, P(y_test in C_qhat(x_test)) >= 1 - alpha.
    """

    def __init__(
        self,
        alpha: float = 0.05,
        calibration_scores: Sequence[float] | None = None,
    ) -> None:
        if not (0.0 < float(alpha) < 1.0):
            raise ValueError(f"alpha must be in (0, 1), got {alpha}")
        self.alpha: float = float(alpha)
        self.scores: list[float] = []
        self.n_cal: int = 0
        self.qhat: float = 1.0
        if calibration_scores is not None:
            self.fit(calibration_scores)

    @property
    def threshold_prob(self) -> float:
        return max(0.0, min(1.0, 1.0 - self.qhat))

    @property
    def coverage_guarantee_pct(self) -> float:
        return round(100.0 * (1.0 - self.alpha), 2)

    @property
    def empirical_calibration_coverage_pct(self) -> float | None:
        if not self.scores:
            return None
        covered = sum(1 for s in self.scores if s <= self.qhat + 1e-12)
        return round(100.0 * covered / len(self.scores), 2)

    def fit(self, scores: Sequence[float]) -> float:
        vals = [float(np.clip(s, 0.0, 1.0)) for s in scores]
        if not vals:
            raise ValueError("calibration scores must be non-empty")
        vals.sort()
        self.scores = vals
        self.n_cal = len(vals)
        raw_k = round((self.n_cal + 1) * (1.0 - self.alpha), 12)
        k = int(math.ceil(raw_k))
        if k > self.n_cal:
            self.qhat = 1.0
        else:
            idx = max(0, min(self.n_cal - 1, k - 1))
            self.qhat = float(vals[idx])
        return self.qhat

    def fit_from_examples(
        self,
        clarifier: "ActiveSkillClarifier",
        examples: Sequence[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        split = examples if examples is not None else DEFAULT_VIETNAMESE_CALIBRATION_SPLIT
        scores: list[float] = []
        for ex in split:
            st = ClarificationState()
            clarifier.update_from_demonstration(st, ex["demo_xy"], ex["demo_tray"], ex["demo_trays"])
            txt = str(ex.get("text_vi", "") or "").strip()
            if txt:
                clarifier.update_from_language(st, txt)
            tray_probs, _ = clarifier._compute_tray_distribution(st, ex["eval_xy"], ex["eval_trays"])
            p_true = float(tray_probs.get(str(ex["true_tray"]), 0.0))
            scores.append(max(0.0, min(1.0, 1.0 - p_true)))
        self.fit(scores)
        return self.summary()

    def predict_set(self, probs: dict[str, float]) -> list[str]:
        if not probs:
            return []
        thresh = self.threshold_prob - 1e-12
        ranked = sorted(probs.items(), key=lambda kv: (-float(kv[1]), kv[0]))
        return [tid for tid, p in ranked if float(p) >= thresh]

    def summary(self) -> dict[str, Any]:
        return {
            "method": "KnowNo_Split_Conformal_FiniteSample",
            "alpha": round(self.alpha, 4),
            "qhat": round(self.qhat, 4),
            "threshold_prob": round(self.threshold_prob, 4),
            "n_cal": self.n_cal,
            "coverage_guarantee_pct": self.coverage_guarantee_pct,
            "empirical_calibration_coverage_pct": self.empirical_calibration_coverage_pct,
        }


class ActiveSkillClarifier:
    """Bayesian + KnowNo split-conformal ambiguity detector & conflict-aware Vietnamese clarification loop."""

    def __init__(
        self,
        mass_threshold: float = 0.85,
        tau_include: float = 0.12,
        conformal_alpha: float = 0.05,
        calibrator: ConformalCalibrator | None = None,
    ) -> None:
        self.mass_threshold = float(mass_threshold)
        self.tau_include = float(tau_include)
        if calibrator is not None:
            self.calibrator = calibrator
        else:
            self.calibrator = ConformalCalibrator(alpha=conformal_alpha)
            self.calibrator.fit_from_examples(self)

    def _normalize(self, p: dict[str, float]) -> dict[str, float]:
        tot = sum(max(0.0, v) for v in p.values())
        if tot <= 1e-12:
            return {h: 1.0 / len(HYPOTHESES) for h in HYPOTHESES}
        return {h: max(0.0, p.get(h, 0.0)) / tot for h in HYPOTHESES}

    def update_from_demonstration(
        self,
        state: ClarificationState,
        obj_pos_xy: tuple[float, float] | np.ndarray,
        chosen_tray_id: str,
        trays: dict[str, dict[str, Any]],
    ) -> ClarificationState:
        """Eliminates (down-weights sharply) hypotheses inconsistent with observed demo."""
        new_p: dict[str, float] = {}
        for h in HYPOTHESES:
            pred = predict_tray_for_hypothesis(h, obj_pos_xy, trays)
            lik = 0.99 if pred == chosen_tray_id else 0.01
            new_p[h] = state.posterior.get(h, 1.0 / len(HYPOTHESES)) * lik
        state.posterior = self._normalize(new_p)
        state.history.append({
            "event": "demo_evidence",
            "chosen_tray": chosen_tray_id,
            "consistent_hypotheses": [
                h for h in HYPOTHESES if predict_tray_for_hypothesis(h, obj_pos_xy, trays) == chosen_tray_id
            ],
        })
        self._maybe_resolve(state)
        return state

    def detect_language_rule_and_contradiction(self, text_vi: str) -> tuple[str | None, bool, str]:
        """
        Deterministically extracts a sorting rule OR flags contradictory/negated/vague phrasing.
        Returns `(matched_rule_or_None, is_contradictory, reason)`.
        """
        txt = (text_vi or "").lower().strip()
        if not txt:
            return None, False, ""

        # Vague / non-committal phrasing
        if any(k in txt for k in ("tùy ý", "tuy y", "để đại", "de dai", "khay nào cũng được", "sao cũng được", "đâu cũng được")):
            return None, True, "vague_noncommittal_instruction"

        # "từ khay đỏ sang khay xanh": the tray after "từ" is the source, not a competing destination.
        negation_txt = txt
        txt, n_src = _SOURCE_THEN_DEST.subn(r"\g<dst>", txt)
        if n_src == 0 and _SOURCE_ONLY.search(txt):
            return None, True, "source_given_without_destination"

        # Strip explicit concession clauses ("bất kể bên trái hay bên phải", "dù trái hay phải",
        # "bất kể màu đỏ hay màu xanh") before contradiction checks so they never falsely contradict.
        eval_txt = _CONCESSION_CLAUSE.sub(" ", txt)

        has_red = any(k in eval_txt for k in ("khay đỏ", "màu đỏ", "hộp đỏ", "rổ đỏ")) or bool(re.search(r"\bred\b", eval_txt))
        has_blue = any(k in eval_txt for k in ("khay xanh", "màu xanh", "hộp xanh", "rổ xanh")) or bool(re.search(r"\bblue\b", eval_txt))
        has_left = any(k in eval_txt for k in ("bên trái", "khay trái", "hộp trái")) or bool(re.search(r"\bleft\b", eval_txt))
        has_right = any(k in eval_txt for k in ("bên phải", "khay phải", "hộp phải")) or bool(re.search(r"\bright\b", eval_txt))
        has_nearest = ("gần nhất" in eval_txt) or bool(re.search(r"\b(?:nearest|closest)\b", eval_txt))
        has_fiber = any(k in eval_txt for k in ("gia đình", "nhóm", "loại", "phân loại")) or bool(re.search(r"\b(?:fiber|home|category)\b", eval_txt))
        has_express = any(k in eval_txt for k in ("doanh nghiệp", "nhanh")) or bool(re.search(r"\b(?:business|express)\b", eval_txt))
        has_neg = any(k in negation_txt for k in ("không phải", "đừng đặt", "đừng để", "khong phai", "dung dat", "trừ khay")) or bool(re.search(r"\bavoid\b", negation_txt))

        if has_neg:
            return None, True, "negated_instruction_requires_confirmation"
        if has_red and has_blue:
            return None, True, "contradictory_colors_red_and_blue"
        if has_left and has_right:
            return None, True, "contradictory_sides_left_and_right"
        if has_fiber and has_express:
            return None, True, "contradictory_categories_fiber_and_express"
        if any(k in eval_txt for k in (" hoặc ", " hay ")) and not any(k in txt for k in ("bất kể", "không kể", "dù ", "du ")):
            return None, True, "disjunctive_ambiguous_instruction"

        # Note: phrase "bất kể trái hay phải" / "bất kể màu" explicitly means ignore side/color!
        candidates: list[str] = []
        if has_red:
            candidates.append("ALWAYS_COLOR_RED")
        if has_blue:
            candidates.append("ALWAYS_COLOR_BLUE")
        ignore_side = any(k in txt for k in ("bất kể trái", "bất kể bên trái", "không kể trái", "không kể bên trái", "dù trái", "dù bên trái", "bất kể vị trí", "regardless of side"))
        ignore_color = any(k in txt for k in ("bất kể màu", "không kể màu", "dù màu", "regardless of color"))
        if has_left and not ignore_side:
            candidates.append("ALWAYS_SIDE_LEFT")
        if has_right and not ignore_side:
            candidates.append("ALWAYS_SIDE_RIGHT")
        if has_nearest:
            candidates.append("NEAREST_TRAY")
        if has_fiber and not ignore_color and not (has_red or has_blue):
            candidates.append("CATEGORY_FIBER_HOME")
        if has_express and not ignore_color and not (has_red or has_blue):
            candidates.append("CATEGORY_EXPRESS")

        if len(candidates) == 1:
            return candidates[0], False, ""
        if len(candidates) > 1:
            return None, True, f"multiple_competing_rules:{','.join(candidates)}"
        return None, False, ""

    def describes_taught_tray(
        self, text_vi: str, tray_id: str, obj_pos_xy: tuple[float, float] | np.ndarray, trays: dict[str, dict[str, Any]]
    ) -> bool:
        """True when the sentence names the taught tray in several ways that agree, e.g. "khay đỏ bên trái"."""
        _, _, reason = self.detect_language_rule_and_contradiction(text_vi)
        kind, _, rules = reason.partition(":")
        return kind == "multiple_competing_rules" and all(
            predict_tray_for_hypothesis(h, obj_pos_xy, trays) == tray_id for h in rules.split(",")
        )

    def update_from_language(
        self,
        state: ClarificationState,
        text_vi: str,
        explicit_rule: str | None = None,
    ) -> ClarificationState:
        """Applies Vietnamese language evidence with conflict & contradiction protection."""
        if explicit_rule:
            if explicit_rule in HYPOTHESES:
                new_p = {h: (0.98 if h == explicit_rule else 0.003) for h in HYPOTHESES}
                state.posterior = self._normalize(new_p)
                state.resolved_hypothesis = explicit_rule
                state.conflict_detected = False
                state.conflict_reason = ""
                state.history.append({
                    "event": "language_evidence",
                    "text_vi": text_vi,
                    "matched_rule": explicit_rule,
                })
                return state
            state.conflict_detected = True
            state.conflict_reason = f"unsupported_rule:{explicit_rule}"
            state.resolved_hypothesis = None
            state.history.append({
                "event": "language_evidence_unsupported",
                "text_vi": text_vi,
                "matched_rule": explicit_rule,
            })
            return state

        rule, contradictory, reason = self.detect_language_rule_and_contradiction(text_vi)
        if contradictory:
            state.conflict_detected = True
            state.conflict_reason = reason
            state.resolved_hypothesis = None
            state.history.append({
                "event": "language_evidence_contradictory",
                "text_vi": text_vi,
                "reason": reason,
            })
            return state

        if rule and rule in HYPOTHESES:
            new_p = {h: (0.98 if h == rule else 0.003) for h in HYPOTHESES}
            state.posterior = self._normalize(new_p)
            state.resolved_hypothesis = rule
            state.conflict_detected = False
            state.conflict_reason = ""
            state.history.append({
                "event": "language_evidence",
                "text_vi": text_vi,
                "matched_rule": rule,
            })
        else:
            state.history.append({
                "event": "language_evidence_ambiguous",
                "text_vi": text_vi,
                "matched_rule": None,
            })
        self._maybe_resolve(state)
        return state

    def _maybe_resolve(self, state: ClarificationState) -> None:
        if state.conflict_detected:
            state.resolved_hypothesis = None
            return
        top_h, top_p = max(state.posterior.items(), key=lambda kv: kv[1])
        if top_p >= self.mass_threshold:
            state.resolved_hypothesis = top_h

    def _compute_tray_distribution(
        self,
        state: ClarificationState,
        obj_pos_xy: tuple[float, float] | np.ndarray,
        trays: dict[str, dict[str, Any]],
    ) -> tuple[dict[str, float], dict[str, list[str]]]:
        tray_probs: dict[str, float] = {tid: 0.0 for tid in trays}
        hyp_by_tray: dict[str, list[str]] = {tid: [] for tid in trays}
        for h, p in state.posterior.items():
            if p < 1e-4:
                continue
            tid = predict_tray_for_hypothesis(h, obj_pos_xy, trays)
            if tid is not None and tid in tray_probs:
                tray_probs[tid] += p
                hyp_by_tray[tid].append(h)

        tot = sum(tray_probs.values())
        if tot > 1e-9:
            tray_probs = {k: v / tot for k, v in tray_probs.items()}
        return tray_probs, hyp_by_tray

    def evaluate_ambiguity(
        self,
        state: ClarificationState,
        obj_pos_xy: tuple[float, float] | np.ndarray,
        trays: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Computes action-level predictive distribution P(tray | scene) and KnowNo finite-sample
        split conformal prediction set C_qhat(x) = {y : p_hat(y|x) >= 1 - qhat}.
        Returns `needs_clarification=True` when competing plausible hypotheses disagree OR
        when an unresolved conflict is flagged.
        """
        if state.conflict_detected:
            return {
                "needs_clarification": True,
                "conflict_detected": True,
                "conflict_reason": state.conflict_reason,
                "recommended_tray": None,
                "top_tray_prob": 0.0,
                "action_entropy_bits": 0.0,
                "prediction_set": sorted(trays.keys()),
                "conformal_alpha": round(float(self.calibrator.alpha), 4),
                "conformal_qhat": round(float(self.calibrator.qhat), 4),
                "coverage_guarantee_pct": self.calibrator.coverage_guarantee_pct,
                "tray_probabilities": {},
                "competing": [],
                "question_vi": "Quy tắc chọn khay đang mâu thuẫn hoặc chưa rõ. Anh/chị vui lòng nói rõ một khay đích duy nhất.",
                "options_vi": [
                    {"hypothesis": "ALWAYS_COLOR_RED", "tray_id": "tray_red", "label_vi": HYPOTHESIS_LABELS_VI["ALWAYS_COLOR_RED"]},
                    {"hypothesis": "ALWAYS_COLOR_BLUE", "tray_id": "tray_blue", "label_vi": HYPOTHESIS_LABELS_VI["ALWAYS_COLOR_BLUE"]},
                ],
                "resolved_hypothesis": None,
            }

        tray_probs, hyp_by_tray = self._compute_tray_distribution(state, obj_pos_xy, trays)

        entropy = -sum(p * math.log2(p) for p in tray_probs.values() if p > 1e-9)
        max_tray, max_prob = max(tray_probs.items(), key=lambda kv: kv[1]) if tray_probs else (None, 0.0)

        pred_set = self.calibrator.predict_set(tray_probs)
        if not pred_set and max_tray is not None:
            pred_set = [max_tray]

        needs_clarification = (len(pred_set) > 1) and (max_prob < self.mass_threshold)
        competing = [
            {"tray_id": tid, "probability": round(tray_probs[tid], 3), "hypotheses": hyp_by_tray[tid]}
            for tid in pred_set
        ]

        question_vi = ""
        options_vi: list[dict[str, str]] = []
        if needs_clarification:
            ranked_h = sorted(state.posterior.items(), key=lambda kv: kv[1], reverse=True)
            seen_trays: set[str] = set()
            for h, p in ranked_h:
                if p < 0.05:
                    continue
                t_pred = predict_tray_for_hypothesis(h, obj_pos_xy, trays)
                if t_pred and t_pred not in seen_trays:
                    seen_trays.add(t_pred)
                    options_vi.append({
                        "hypothesis": h,
                        "tray_id": t_pred,
                        "label_vi": HYPOTHESIS_LABELS_VI.get(h, h),
                    })
                if len(options_vi) >= 3:
                    break
            opts_str = " hay ".join(f"[{i+1}] {o['label_vi']}" for i, o in enumerate(options_vi))
            question_vi = (
                f"Tôi chưa chắc quy tắc chọn khay khi bố cục bàn thay đổi (độ chắc chắn {max_prob*100:.0f}%). "
                f"Anh/chị muốn robot làm theo quy tắc nào: {opts_str}?"
            )

        return {
            "needs_clarification": needs_clarification,
            "conflict_detected": False,
            "conflict_reason": "",
            "recommended_tray": max_tray,
            "top_tray_prob": round(float(max_prob), 4),
            "action_entropy_bits": round(float(entropy), 4),
            "prediction_set": pred_set,
            "conformal_alpha": round(float(self.calibrator.alpha), 4),
            "conformal_qhat": round(float(self.calibrator.qhat), 4),
            "coverage_guarantee_pct": self.calibrator.coverage_guarantee_pct,
            "tray_probabilities": {k: round(float(v), 4) for k, v in tray_probs.items()},
            "competing": competing,
            "question_vi": question_vi,
            "options_vi": options_vi,
            "resolved_hypothesis": state.resolved_hypothesis,
        }
