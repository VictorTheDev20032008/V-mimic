"""
V-Mimic v10.0 — Active Hypothesis Disambiguation & Human Clarification (KnowNo-style)
-------------------------------------------------------------------------------------
When a human employee demonstrates placing an equipment item (e.g., VNPT modem)
into a red tray on the left, multiple competing hypotheses explain the goal:
  - ALWAYS_COLOR_RED     : Always place into the red tray (regardless of side).
  - ALWAYS_COLOR_BLUE    : Always place into the blue tray.
  - ALWAYS_SIDE_LEFT     : Always place into the left tray (regardless of color).
  - ALWAYS_SIDE_RIGHT    : Always place into the right tray.
  - NEAREST_TRAY         : Always place into the tray nearest to the object.
  - CATEGORY_FIBER_HOME  : Always place into the tray labeled `fiber_home`.
  - CATEGORY_EXPRESS     : Always place into the tray labeled `express_business`.

Algorithm:
  1. Maintain Bayesian posterior P(h | D, L) over hypotheses given demonstrations
     and Vietnamese language evidence.
  2. On a new scene layout s, map each hypothesis h to its predicted tray y(h, s)
     and form the action-level predictive distribution P(y | s).
  3. Build the conformal/mass prediction set C(s) = {y : P(y | s) >= threshold_tau}.
  4. Ask a targeted Vietnamese clarification question ONLY when |C(s)| > 1
     (i.e. genuine ambiguity changes which physical tray the robot would pick!).
  5. Update posterior from the employee's answer & persist into the skill so future
     swapped/novel layouts execute autonomously with 0 extra questions.
"""

from __future__ import annotations

import math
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
        # +Y is left from operator view looking along +X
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


@dataclass
class ClarificationState:
    posterior: dict[str, float] = field(
        default_factory=lambda: {h: 1.0 / len(HYPOTHESES) for h in HYPOTHESES}
    )
    resolved_hypothesis: str | None = None
    questions_asked: int = 0
    history: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "posterior": {k: round(float(v), 4) for k, v in self.posterior.items()},
            "resolved_hypothesis": self.resolved_hypothesis,
            "questions_asked": self.questions_asked,
            "history": list(self.history),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ClarificationState":
        st = cls()
        if "posterior" in data:
            st.posterior = {h: float(data["posterior"].get(h, 0.0)) for h in HYPOTHESES}
        st.resolved_hypothesis = data.get("resolved_hypothesis")
        st.questions_asked = int(data.get("questions_asked", 0))
        st.history = list(data.get("history", []))
        return st


class ActiveSkillClarifier:
    """Bayesian + Conformal ambiguity detector & Vietnamese clarification loop."""

    def __init__(self, mass_threshold: float = 0.85, tau_include: float = 0.12) -> None:
        self.mass_threshold = float(mass_threshold)
        self.tau_include = float(tau_include)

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
            # Soft likelihood 0.99 for consistent, 0.01 for inconsistent (robust to occasional noise)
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

    def update_from_language(
        self,
        state: ClarificationState,
        text_vi: str,
        explicit_rule: str | None = None,
    ) -> ClarificationState:
        """Applies Vietnamese language evidence (from VNPT AI NLU or structured answer)."""
        txt = (text_vi or "").lower()
        rule = explicit_rule

        if not rule:
            if any(k in txt for k in ("khay đỏ", "màu đỏ", "hộp đỏ", "rổ đỏ", "red")):
                rule = "ALWAYS_COLOR_RED"
            elif any(k in txt for k in ("khay xanh", "màu xanh", "hộp xanh", "rổ xanh", "blue")):
                rule = "ALWAYS_COLOR_BLUE"
            elif any(k in txt for k in ("bên trái", "khay trái", "hộp trái", "left")):
                rule = "ALWAYS_SIDE_LEFT"
            elif any(k in txt for k in ("bên phải", "khay phải", "hộp phải", "right")):
                rule = "ALWAYS_SIDE_RIGHT"
            elif any(k in txt for k in ("gần nhất", "nearest", "closest")):
                rule = "NEAREST_TRAY"
            elif any(k in txt for k in ("fiber", "gia đình", "home", "loại internet", "nhóm sản phẩm", "category", "modem")):
                # Only treat as disambiguating if explicitly mentions category/product/fiber/home
                if any(k in txt for k in ("fiber", "gia đình", "home", "nhóm", "loại", "category", "phân loại")):
                    rule = "CATEGORY_FIBER_HOME"
            elif any(k in txt for k in ("doanh nghiệp", "business", "express", "nhanh")):
                rule = "CATEGORY_EXPRESS"

        if rule and rule in HYPOTHESES:
            new_p = {h: (0.98 if h == rule else 0.003) for h in HYPOTHESES}
            state.posterior = self._normalize(new_p)
            state.resolved_hypothesis = rule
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
        top_h, top_p = max(state.posterior.items(), key=lambda kv: kv[1])
        if top_p >= self.mass_threshold:
            state.resolved_hypothesis = top_h

    def evaluate_ambiguity(
        self,
        state: ClarificationState,
        obj_pos_xy: tuple[float, float] | np.ndarray,
        trays: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Computes action-level predictive distribution P(tray | scene) and conformal set C(s).
        Returns `needs_clarification=True` ONLY when competing plausible hypotheses disagree on
        which physical tray to target in THIS scene!
        """
        tray_probs: dict[str, float] = {tid: 0.0 for tid in trays}
        hyp_by_tray: dict[str, list[str]] = {tid: [] for tid in trays}
        for h, p in state.posterior.items():
            if p < 1e-4:
                continue
            tid = predict_tray_for_hypothesis(h, obj_pos_xy, trays)
            if tid is not None and tid in tray_probs:
                tray_probs[tid] += p
                hyp_by_tray[tid].append(h)

        # Normalize tray distribution
        tot = sum(tray_probs.values())
        if tot > 1e-9:
            tray_probs = {k: v / tot for k, v in tray_probs.items()}

        # Shannon entropy
        entropy = -sum(p * math.log2(p) for p in tray_probs.values() if p > 1e-9)
        max_tray, max_prob = max(tray_probs.items(), key=lambda kv: kv[1]) if tray_probs else (None, 0.0)

        # Conformal/probability prediction set: trays with probability >= tau_include
        pred_set = [tid for tid, p in sorted(tray_probs.items(), key=lambda kv: kv[1], reverse=True) if p >= self.tau_include]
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
            # Find top 2 competing hypotheses that disagree on tray!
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
            "recommended_tray": max_tray,
            "top_tray_prob": round(float(max_prob), 4),
            "action_entropy_bits": round(float(entropy), 4),
            "prediction_set": pred_set,
            "tray_probabilities": {k: round(float(v), 4) for k, v in tray_probs.items()},
            "competing": competing,
            "question_vi": question_vi,
            "options_vi": options_vi,
            "resolved_hypothesis": state.resolved_hypothesis,
        }
