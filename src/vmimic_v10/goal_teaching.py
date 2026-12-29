"""
V-Mimic v10.1 — Goal Teaching, Conflict Detection & Safe Abstention Engine
--------------------------------------------------------------------------
Addresses audit issues I3, I7, and I9 with three comparable teaching modes:
  1. `manual_config`       : Explicit operator selection (object + tray/rule).
  2. `demo_derived`        : Inferred purely from observed demonstration(s).
  3. `demo_plus_vi_confirm`: Demonstration + Vietnamese instruction (via VNPT AI
                             adapter with per-call provider provenance) + explicit
                             conflict & confirmation gate.

Safety invariant:
  ZERO silent goal substitutions! When the intended tray is missing from camera
  observations, demo and language conflict, instructions are contradictory or
  malformed, perception confidence is low, or session revision is stale, the engine
  explicitly returns `inferred_tray_id=None` with `abstention_reason` set so the
  robot pauses safely before moving.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

import numpy as np

from .active_clarifier import (
    HYPOTHESES,
    HYPOTHESIS_LABELS_VI,
    ActiveSkillClarifier,
    ClarificationState,
    detect_demo_language_conflict,
    predict_tray_for_hypothesis,
)

TRAY_LABELS_VI = {"tray_red": "khay đỏ", "tray_blue": "khay xanh"}

TeachingMode = Literal["manual_config", "demo_derived", "demo_plus_vi_confirm"]


@dataclass
class GoalInferenceResult:
    mode: str
    inferred_object_id: str | None
    inferred_tray_id: str | None
    inferred_rule: str | None
    confidence: float
    needs_clarification: bool
    conflict_detected: bool
    conflict_reason: str
    abstention_reason: str
    question_vi: str
    provider_audit: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def demo_language_question(demo_tray_id: str, rule: str) -> str:
    """Question for staff when a stated rule contradicts the placement that was taught."""
    return (
        f"Bài đã dạy đặt vào {TRAY_LABELS_VI.get(demo_tray_id, demo_tray_id)}, còn lời nói là "
        f"\"{HYPOTHESIS_LABELS_VI.get(rule, rule)}\". "
        "Anh/chị muốn theo bài đã dạy hay theo lời nói?"
    )


def rule_for_tray(tray_id: str | None, trays: dict[str, dict[str, Any]]) -> str | None:
    if not tray_id or tray_id not in trays:
        return None
    info = trays[tray_id]
    color = str(info.get("color", ""))
    if color == "red" or "red" in tray_id:
        return "ALWAYS_COLOR_RED"
    if color == "blue" or "blue" in tray_id:
        return "ALWAYS_COLOR_BLUE"
    return None


def infer_task_goal(
    *,
    mode: TeachingMode,
    observed_objects: dict[str, dict[str, Any]],
    observed_trays: dict[str, dict[str, Any]],
    obj_id: str | None = None,
    manual_tray_id: str | None = None,
    manual_rule: str | None = None,
    demo_tray_id: str | None = None,
    demo_trays_layout: dict[str, dict[str, Any]] | None = None,
    demo_obj_xy: tuple[float, float] | np.ndarray | None = None,
    instruction_vi: str = "",
    clarification_state: ClarificationState | None = None,
    expected_session_revision: str = "",
    skill_revision: str = "",
    vnpt_adapter: Any = None,
    min_obj_confidence: float = 0.62,
    clarifier: ActiveSkillClarifier | None = None,
    parsed_nlu_override: dict[str, Any] | None = None,
) -> GoalInferenceResult:
    """
    Infers the task goal `(object_id, tray_id, rule)` under matched observation access.
    NEVER peeks at simulator ground truth and NEVER substitutes a missing target tray.
    """
    clar = clarifier or ActiveSkillClarifier()
    cstate = ClarificationState.from_dict(clarification_state.to_dict()) if clarification_state is not None else ClarificationState()
    prov_audit: dict[str, Any] = {
        "execution_mode": "NONE" if mode != "demo_plus_vi_confirm" else "LOCAL_HEURISTIC",
        "provider": "none" if mode != "demo_plus_vi_confirm" else "local_rule_parser",
        "fallback_triggered": False,
        "schema_valid": True,
    }

    # 1. Stale session / outdated rule revision check
    if expected_session_revision and skill_revision and expected_session_revision != skill_revision:
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=None,
            inferred_rule=None,
            confidence=0.0,
            needs_clarification=True,
            conflict_detected=True,
            conflict_reason=f"stale_session_revision:{expected_session_revision}!={skill_revision}",
            abstention_reason="stale_session_revision",
            question_vi="Phiên làm việc hoặc quy tắc cũ đã thay đổi. Anh/chị vui lòng xác nhận lại khay mục tiêu trước khi robot chạy.",
            provider_audit=prov_audit,
        )

    # 2. Target object existence & confidence check (strictly from observed_objects!)
    if not obj_id or obj_id not in observed_objects:
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=None,
            inferred_rule=None,
            confidence=0.0,
            needs_clarification=True,
            conflict_detected=False,
            conflict_reason="",
            abstention_reason="missing_target_object",
            question_vi=f"Không phát hiện thấy thiết bị '{obj_id}' trên bàn. Robot tạm dừng an toàn.",
            provider_audit=prov_audit,
        )
    obj_det = observed_objects[obj_id]
    obj_conf = float(obj_det.get("confidence", 0.0))
    if obj_conf < min_obj_confidence:
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=None,
            inferred_rule=None,
            confidence=obj_conf,
            needs_clarification=True,
            conflict_detected=False,
            conflict_reason="",
            abstention_reason="low_confidence_object",
            question_vi=f"Độ tin cậy nhận diện '{obj_id}' thấp ({obj_conf*100:.0f}%). Vui lòng kiểm tra lại vị trí thiết bị hoặc ánh sáng.",
            provider_audit=prov_audit,
        )
    obj_xy = obj_det["pos_xyz"][:2]

    # 3. MODE 1: manual_config
    if mode == "manual_config":
        rule = manual_rule or rule_for_tray(manual_tray_id, observed_trays)
        target_tray = manual_tray_id
        if rule in HYPOTHESES:
            pred = predict_tray_for_hypothesis(rule, obj_xy, observed_trays)
            target_tray = pred
        if target_tray is None or target_tray not in observed_trays:
            return GoalInferenceResult(
                mode=mode,
                inferred_object_id=obj_id,
                inferred_tray_id=None,
                inferred_rule=rule,
                confidence=0.0,
                needs_clarification=True,
                conflict_detected=False,
                conflict_reason="",
                abstention_reason="missing_target_tray",
                question_vi=f"Không thấy khay mục tiêu '{manual_tray_id or rule}' trong khung hình camera. Robot tạm dừng, không tự đổi sang khay khác.",
                provider_audit=prov_audit,
            )
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=target_tray,
            inferred_rule=rule,
            confidence=obj_conf,
            needs_clarification=False,
            conflict_detected=False,
            conflict_reason="",
            abstention_reason="",
            question_vi="",
            provider_audit=prov_audit,
        )

    # 4. MODE 2: demo_derived (demonstration evidence ONLY)
    if demo_tray_id and demo_trays_layout:
        clar.update_from_demonstration(
            cstate,
            demo_obj_xy if demo_obj_xy is not None else obj_xy,
            demo_tray_id,
            demo_trays_layout,
        )

    if mode == "demo_derived":
        amb = clar.evaluate_ambiguity(cstate, obj_xy, observed_trays)
        if amb["needs_clarification"]:
            return GoalInferenceResult(
                mode=mode,
                inferred_object_id=obj_id,
                inferred_tray_id=None,
                inferred_rule=None,
                confidence=float(amb["top_tray_prob"]),
                needs_clarification=True,
                conflict_detected=False,
                conflict_reason="",
                abstention_reason="ambiguous_demonstration_rule",
                question_vi=amb["question_vi"],
                provider_audit=prov_audit,
            )
        target_tray = amb["recommended_tray"]
        # Ensure target tray matches resolved hypothesis if set (never silently swap if missing!)
        if cstate.resolved_hypothesis:
            req_tray = predict_tray_for_hypothesis(cstate.resolved_hypothesis, obj_xy, observed_trays)
            if req_tray is None or req_tray not in observed_trays:
                target_tray = None
        if target_tray is None or target_tray not in observed_trays:
            return GoalInferenceResult(
                mode=mode,
                inferred_object_id=obj_id,
                inferred_tray_id=None,
                inferred_rule=cstate.resolved_hypothesis,
                confidence=0.0,
                needs_clarification=True,
                conflict_detected=False,
                conflict_reason="",
                abstention_reason="missing_target_tray",
                question_vi="Không phát hiện thấy khay mục tiêu theo mẫu đã dạy trong camera. Robot tạm dừng an toàn.",
                provider_audit=prov_audit,
            )
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=target_tray,
            inferred_rule=cstate.resolved_hypothesis,
            confidence=float(amb["top_tray_prob"]),
            needs_clarification=False,
            conflict_detected=False,
            conflict_reason="",
            abstention_reason="",
            question_vi="",
            provider_audit=prov_audit,
        )

    # 5. MODE 3: demo_plus_vi_confirm (Vietnamese NLU + conflict/schema/abstention gates!)
    parsed_rule: str | None = None
    contradictory_lang = False
    unsupported_llm = False
    def _audit_schema_valid(audit: dict[str, Any]) -> bool:
        if audit.get("fallback_triggered"):
            if "fallback_schema_valid" in audit and audit["fallback_schema_valid"] is not None:
                return bool(audit["fallback_schema_valid"])
            return bool(audit.get("schema_valid", True))
        if "upstream_schema_valid" in audit and audit["upstream_schema_valid"] is not None:
            return bool(audit["upstream_schema_valid"])
        return bool(audit.get("schema_valid", True))

    if parsed_nlu_override is not None:
        prov_audit = dict(parsed_nlu_override.get("provider_audit", prov_audit))
        if not _audit_schema_valid(prov_audit):
            unsupported_llm = True
        else:
            cand_r = parsed_nlu_override.get("rule")
            if cand_r and cand_r not in HYPOTHESES:
                unsupported_llm = True
            else:
                parsed_rule = cand_r
                contradictory_lang = bool(parsed_nlu_override.get("contradictory", False))
    elif vnpt_adapter is not None and hasattr(vnpt_adapter, "parse_vietnamese_sorting_rule"):
        nlu_out = vnpt_adapter.parse_vietnamese_sorting_rule(
            instruction_vi,
            available_trays=list(observed_trays.keys()),
            available_objects=list(observed_objects.keys()),
        )
        prov_audit = dict(nlu_out.get("provider_audit", prov_audit))
        if not _audit_schema_valid(prov_audit):
            unsupported_llm = True
        else:
            cand_r = nlu_out.get("rule")
            if cand_r is not None and cand_r not in HYPOTHESES:
                unsupported_llm = True
            else:
                parsed_rule = cand_r
                contradictory_lang = bool(nlu_out.get("contradictory", False))
    else:
        clar.update_from_language(cstate, instruction_vi)
        contradictory_lang = bool(cstate.conflict_detected)
        parsed_rule = cstate.resolved_hypothesis if (not contradictory_lang and cstate.history and cstate.history[-1].get("event") == "language_evidence") else None

    if unsupported_llm:
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=None,
            inferred_rule=None,
            confidence=0.0,
            needs_clarification=True,
            conflict_detected=True,
            conflict_reason="unsupported_or_malformed_llm_response",
            abstention_reason="unsupported_llm_response",
            question_vi="Phản hồi ngôn ngữ không hợp lệ hoặc không nằm trong danh sách khay/quy tắc hỗ trợ. Vui lòng chọn trực tiếp quy tắc.",
            provider_audit=prov_audit,
        )

    if contradictory_lang:
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=None,
            inferred_rule=None,
            confidence=0.0,
            needs_clarification=True,
            conflict_detected=True,
            conflict_reason=cstate.conflict_reason or "contradictory_instruction",
            abstention_reason="contradictory_instruction",
            question_vi="Chỉ dẫn tiếng Việt có mâu thuẫn hoặc chưa rõ khay đích. Anh/chị vui lòng xác nhận rõ 1 khay duy nhất.",
            provider_audit=prov_audit,
        )

    # Check demo-vs-language conflict BEFORE trusting either side silently!
    if parsed_rule and demo_tray_id and demo_trays_layout:
        is_conflict, c_reason = detect_demo_language_conflict(
            demo_tray_id=demo_tray_id,
            trays_at_demo=demo_trays_layout,
            language_rule=parsed_rule,
            obj_pos_xy=(demo_obj_xy if demo_obj_xy is not None else obj_xy),
        )
        if is_conflict:
            return GoalInferenceResult(
                mode=mode,
                inferred_object_id=obj_id,
                inferred_tray_id=None,
                inferred_rule=None,
                confidence=0.0,
                needs_clarification=True,
                conflict_detected=True,
                conflict_reason=c_reason,
                abstention_reason="demo_language_conflict",
                question_vi=demo_language_question(demo_tray_id, parsed_rule),
                provider_audit=prov_audit,
            )

    if parsed_rule:
        clar.update_from_language(cstate, instruction_vi, explicit_rule=parsed_rule)
    elif instruction_vi.strip():
        # Attempt language update without overriding existing conflict/ambiguity
        clar.update_from_language(cstate, instruction_vi)
        if cstate.conflict_detected:
            return GoalInferenceResult(
                mode=mode,
                inferred_object_id=obj_id,
                inferred_tray_id=None,
                inferred_rule=None,
                confidence=0.0,
                needs_clarification=True,
                conflict_detected=True,
                conflict_reason=cstate.conflict_reason or "contradictory_instruction",
                abstention_reason="contradictory_instruction",
                question_vi="Chỉ dẫn tiếng Việt chưa đủ rõ hoặc có mâu thuẫn. Vui lòng chọn rõ khay mục tiêu.",
                provider_audit=prov_audit,
            )

    # If a specific rule is resolved, require THAT rule's tray to be physically detected!
    if cstate.resolved_hypothesis:
        req_tray = predict_tray_for_hypothesis(cstate.resolved_hypothesis, obj_xy, observed_trays)
        if req_tray is None or req_tray not in observed_trays:
            return GoalInferenceResult(
                mode=mode,
                inferred_object_id=obj_id,
                inferred_tray_id=None,
                inferred_rule=cstate.resolved_hypothesis,
                confidence=0.0,
                needs_clarification=True,
                conflict_detected=False,
                conflict_reason="",
                abstention_reason="missing_target_tray",
                question_vi=f"Không phát hiện thấy khay đáp ứng quy tắc '{cstate.resolved_hypothesis}' trên bàn. Robot tạm dừng an toàn, không tự đổi sang khay khác.",
                provider_audit=prov_audit,
            )
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=req_tray,
            inferred_rule=cstate.resolved_hypothesis,
            confidence=0.95,
            needs_clarification=False,
            conflict_detected=False,
            conflict_reason="",
            abstention_reason="",
            question_vi="",
            provider_audit=prov_audit,
        )

    amb = clar.evaluate_ambiguity(cstate, obj_xy, observed_trays)
    if amb["needs_clarification"]:
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=None,
            inferred_rule=None,
            confidence=float(amb["top_tray_prob"]),
            needs_clarification=True,
            conflict_detected=False,
            conflict_reason="",
            abstention_reason="ambiguous_goal",
            question_vi=amb["question_vi"],
            provider_audit=prov_audit,
        )
    target_tray = amb["recommended_tray"]
    if target_tray is None or target_tray not in observed_trays:
        return GoalInferenceResult(
            mode=mode,
            inferred_object_id=obj_id,
            inferred_tray_id=None,
            inferred_rule=None,
            confidence=0.0,
            needs_clarification=True,
            conflict_detected=False,
            conflict_reason="",
            abstention_reason="missing_target_tray",
            question_vi="Không phát hiện thấy khay mục tiêu phù hợp trên bàn. Robot tạm dừng an toàn.",
            provider_audit=prov_audit,
        )
    return GoalInferenceResult(
        mode=mode,
        inferred_object_id=obj_id,
        inferred_tray_id=target_tray,
        inferred_rule=cstate.resolved_hypothesis,
        confidence=float(amb["top_tray_prob"]),
        needs_clarification=False,
        conflict_detected=False,
        conflict_reason="",
        abstention_reason="",
        question_vi="",
        provider_audit=prov_audit,
    )
