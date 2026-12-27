"""Pure deterministic readiness summary, checklist, and action-plan builder (Phase 5).

Zero LLM usage, zero invented requirements, zero modifications to rule-engine decisions.
Task completion is strictly user preparation state and never affects regulatory verdicts.
"""

from __future__ import annotations

from typing import Any

from app.models import (
    ActionPlanItem,
    ChecklistTaskItem,
    FactRecord,
    FactStatus,
    Pathway,
    ReadinessSummaryResponse,
    RequirementItem,
    RequirementStatus,
    SourceReference,
)


def derive_readiness_status(pathway: Pathway) -> str:
    if pathway in {Pathway.REGISTRATION, Pathway.STATE, Pathway.CENTRAL}:
        return "READY_FOR_PREPARATION"
    if pathway == Pathway.NEEDS_CLARIFICATION:
        return "NEEDS_CLARIFICATION"
    return "ESCALATE"


def build_readiness_summary(
    session_id: str,
    rule_version: str,
    facts: list[FactRecord],
    latest_eval: dict[str, Any] | None,
    sources: list[SourceReference],
) -> ReadinessSummaryResponse:
    confirmed = [f for f in facts if f.status == FactStatus.CONFIRMED]
    business_activity = next(
        (str(f.value) for f in confirmed if f.key == "business_activity" and f.value is not None),
        None,
    )

    if latest_eval is None:
        return ReadinessSummaryResponse(
            session_id=session_id,
            readiness_status="NEEDS_CLARIFICATION",
            pathway=None,
            verdict_decided=False,
            rule_version=rule_version,
            business_activity=business_activity,
            confirmed_facts=confirmed,
            reason="No evaluation has been run yet. Confirm your business facts and run evaluation.",
            next_question="Please confirm your annual turnover and primary food business activity.",
            recommended_next_action="Review and confirm your facts, then evaluate.",
            sources=sources,
        )

    res = latest_eval["results"]
    pathway = Pathway(res["pathway"])
    r_status = derive_readiness_status(pathway)

    if r_status == "NEEDS_CLARIFICATION":
        next_action = "Return to fact confirmation to provide or resolve missing/conflicting facts."
    elif r_status == "ESCALATE":
        next_action = "Escalate to a qualified FSSAI officer or compliance advisor with the cited sources."
    else:
        next_action = "Review the preparation checklist below. Completing tasks helps you prepare; nothing is submitted."

    return ReadinessSummaryResponse(
        session_id=session_id,
        readiness_status=r_status,  # type: ignore[arg-type]
        pathway=pathway,
        verdict_decided=bool(res.get("verdict_decided", False)),
        rule_version=str(latest_eval["rule_version"]),
        business_activity=business_activity,
        confirmed_facts=confirmed,
        reason=str(res.get("reason", "")),
        next_question=res.get("next_question"),
        unresolved_questions=list(res.get("unresolved_questions", [])),
        matched_rule_ids=list(res.get("matched_rule_ids", [])),
        sources=sources,
        limitations=[
            "Readiness guidance only — not an FSSAI approval or legal advice.",
            "Completing checklist items does not guarantee licence/registration approval.",
            "Unresolved regulatory questions remain explicitly open and are never guessed.",
        ],
        recommended_next_action=next_action,
    )


def build_checklist_items(
    latest_eval: dict[str, Any] | None,
    completed_ids: set[str],
) -> list[ChecklistTaskItem]:
    if latest_eval is None:
        return []
    raw_reqs = latest_eval["results"].get("requirements", [])
    items: list[ChecklistTaskItem] = []
    for raw in raw_reqs:
        req = RequirementItem(**raw)
        items.append(
            ChecklistTaskItem(
                requirement_id=req.requirement_id,
                label=req.label,
                status=req.status,
                reason=req.reason,
                source_id=req.source_id,
                rule_id=req.rule_id,
                completed=req.requirement_id in completed_ids,
            )
        )
    return items


def build_action_plan(
    facts: list[FactRecord],
    latest_eval: dict[str, Any] | None,
    completed_ids: set[str],
) -> list[ActionPlanItem]:
    """Deterministic prioritized preparation plan (1 = highest priority)."""
    actions: list[ActionPlanItem] = []

    # Priority 1: missing/clarification from latest evaluation
    if latest_eval is not None:
        res = latest_eval["results"]
        if res.get("next_question"):
            actions.append(
                ActionPlanItem(
                    action_id="ACT-CLARIFY",
                    title="Provide missing required fact",
                    reason=str(res.get("reason", "Clarification required before evaluation.")),
                    priority=1,
                    related_ref="next_question",
                    status="pending",
                    next_step=str(res["next_question"]),
                )
            )

    # Priority 2: conflicting facts requiring explicit user resolution
    for fact in facts:
        if fact.status == FactStatus.CONFLICTING:
            actions.append(
                ActionPlanItem(
                    action_id=f"ACT-CONFLICT-{fact.key}",
                    title=f"Resolve conflicting value for {fact.key}",
                    reason="Competing values exist; the rule engine will not choose between them automatically.",
                    priority=2,
                    related_ref=fact.key,
                    status="pending",
                    next_step=f"Review and confirm one accurate value for {fact.key}.",
                )
            )

    if latest_eval is None:
        if not actions:
            actions.append(
                ActionPlanItem(
                    action_id="ACT-EVALUATE",
                    title="Confirm facts and run evaluation",
                    reason="No deterministic evaluation exists yet for this session.",
                    priority=1,
                    related_ref="session",
                    status="pending",
                    next_step="Open Confirm facts, verify your details, and evaluate.",
                )
            )
        return actions

    res = latest_eval["results"]
    # Priority 3: unresolved regulatory questions / escalation
    for uq in res.get("unresolved_questions", []):
        actions.append(
            ActionPlanItem(
                action_id=f"ACT-ESCALATE-{uq}",
                title=f"Human review required ({uq})",
                reason="Official regulatory text is ambiguous or not yet archived; NiyamSetu does not guess.",
                priority=3,
                related_ref=uq,
                status="pending",
                next_step=f"Consult a qualified FSSAI authority or advisor regarding {uq}.",
            )
        )

    # Priority 4: applicable requirements; Priority 5: conditional requirements
    for raw in res.get("requirements", []):
        req = RequirementItem(**raw)
        is_done = req.requirement_id in completed_ids
        if req.status == RequirementStatus.APPLICABLE:
            actions.append(
                ActionPlanItem(
                    action_id=f"ACT-REQ-{req.requirement_id}",
                    title=f"Prepare: {req.label}",
                    reason=req.reason,
                    priority=4,
                    related_ref=req.requirement_id,
                    status="completed" if is_done else "pending",
                    next_step="Keep this document/information ready for your own filing (not uploaded to government).",
                )
            )
        elif req.status == RequirementStatus.CONDITIONAL:
            actions.append(
                ActionPlanItem(
                    action_id=f"ACT-COND-{req.requirement_id}",
                    title=f"Check applicability: {req.label}",
                    reason=req.reason,
                    priority=5,
                    related_ref=req.requirement_id,
                    status="completed" if is_done else "pending",
                    next_step="Confirm whether this conditional requirement applies to your unit.",
                )
            )

    actions.sort(key=lambda item: (item.priority, item.action_id))
    return actions
