"""Pure deterministic FSSAI readiness rule engine (no eval, no LLM)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from app.models import (
    BusinessActivity,
    EvaluationResult,
    FactRecord,
    FactStatus,
    Pathway,
    RequirementItem,
    RequirementStatus,
)

DEFAULT_RULES_PATH = Path(__file__).resolve().parent / "rules" / "fssai.yaml"


def load_ruleset(rules_path: Path | str | None = None) -> dict[str, Any]:
    path = Path(rules_path) if rules_path is not None else DEFAULT_RULES_PATH
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict) or "rules" not in data or "version" not in data:
        raise ValueError(f"Invalid ruleset YAML at {path}")
    return data


def _eval_condition(condition: dict[str, Any], facts: dict[str, Any]) -> bool:
    """Safely evaluate typed YAML rule conditions without eval()."""
    if condition.get("always") is True:
        return True
    if condition.get("superseded") is True:
        return False
    field = condition.get("field")
    if not field or field not in facts:
        return False
    val = facts[field]
    op = condition.get("op")
    if op == "eq":
        return val == condition.get("value")
    if not isinstance(val, (int, float)) or isinstance(val, bool):
        return False
    if op == "lte":
        return val <= condition["value"]
    if op == "lt":
        return val < condition["value"]
    if op == "gt":
        return val > condition["value"]
    if op == "gt_and_lte":
        return condition["min_exclusive"] < val <= condition["max_inclusive"]
    raise ValueError(f"Unsupported condition operator: {op!r}")


def _form_b_requirements(rules_by_id: dict[str, dict[str, Any]]) -> list[RequirementItem]:
    rule = rules_by_id["RULE-012"]
    return [
        RequirementItem(
            requirement_id=req["requirement_id"],
            label=req["label"],
            status=RequirementStatus(req["status"]),
            reason="Listed in official Form B document checklist (SRC-001 Schedule 2 Annexure-2, p.20).",
            source_id=rule["source_id"],
            rule_id=rule["rule_id"],
        )
        for req in rule.get("requirements", [])
    ]


def _form_a_requirements() -> list[RequirementItem]:
    return [
        RequirementItem(
            requirement_id="FORM-A-01",
            label="Form A registration application + Schedule 4 Part I self-attested hygiene declaration",
            status=RequirementStatus.APPLICABLE,
            reason="Statutory requirement under FSS (Licensing and Registration) Regulations 2011, Reg 2.1.1(1)-(2) (SRC-001 p.3).",
            source_id="SRC-001",
            rule_id="RULE-001",
        ),
        RequirementItem(
            requirement_id="FORM-A-UNRESOLVED",
            label="Additional FoSCoS supporting-document uploads for Form A Registration",
            status=RequirementStatus.UNRESOLVED,
            reason="Live FoSCoS upload checklist (SRC-006) returned HTTP 404 during Phase 0.2; confirm directly on foscos.fssai.gov.in (UQ-010).",
            source_id="SRC-001",
            rule_id="RULE-001",
        ),
    ]


def evaluate_facts(
    fact_records: list[FactRecord],
    ruleset: dict[str, Any] | None = None,
) -> EvaluationResult:
    """Evaluate only confirmed facts deterministically.

    Safety invariants:
    - Unconfirmed ('proposed') facts never decide a pathway.
    - Conflicting facts halt evaluation with NEEDS_CLARIFICATION.
    - Unresolved regulatory conditions (UQ-003, UQ-005, UQ-006, UQ-007, UQ-011)
      safely return ESCALATE or NEEDS_CLARIFICATION instead of guessing.
    """
    loaded = ruleset if ruleset is not None else load_ruleset()
    rule_version: str = loaded["version"]
    rules_by_id: dict[str, dict[str, Any]] = {r["rule_id"]: r for r in loaded["rules"]}
    perpetual_note = rules_by_id["RULE-004"]["explanation"]

    conflicting = [f for f in fact_records if f.status == FactStatus.CONFLICTING]
    proposed = [f for f in fact_records if f.status == FactStatus.PROPOSED]
    confirmed_map: dict[str, Any] = {
        f.key: f.value for f in fact_records if f.status == FactStatus.CONFIRMED
    }

    # 1. Conflicting facts never silently produce a pathway.
    if conflicting:
        keys = ", ".join(sorted({f.key for f in conflicting}))
        return EvaluationResult(
            pathway=Pathway.NEEDS_CLARIFICATION,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-003"],
            reason=f"Conflicting values detected for fact(s): {keys}. Owner must confirm one accurate value before evaluation.",
            next_question=f"Which value is accurate for {keys}?",
        )

    # 2. Scope guard: Street Vendors Act 2014 deemed registration (VERIFIED RULE-010).
    activity = confirmed_map.get("business_activity")
    if confirmed_map.get("street_vendor_act_registered") is True or activity == BusinessActivity.STREET_VENDOR.value:
        rule_10 = rules_by_id["RULE-010"]
        return EvaluationResult(
            pathway=Pathway.ESCALATE,
            verdict_decided=True,
            rule_version=rule_version,
            matched_rule_ids=[rule_10["rule_id"]],
            source_ids=[rule_10["source_id"], "SRC-004"],
            reason=rule_10["explanation"],
            notes=[perpetual_note],
        )

    # 3. Scope guard: Non-food business (UQ-011 — FSS Act 2006 Sec 3(1)(n) PDF not archived).
    if activity == BusinessActivity.NON_FOOD.value or confirmed_map.get("is_food_business") is False:
        return EvaluationResult(
            pathway=Pathway.ESCALATE,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-001"],
            unresolved_questions=["UQ-011"],
            reason="Non-food business appears out of FSSAI scope. Escalate for verification because the FSS Act 2006 Section 3(1)(n) primary PDF is not yet archived in data/sources/ (UQ-011).",
        )

    # 4. Unconfirmed facts must be confirmed before reaching the decision rules.
    if proposed and "annual_turnover_inr" not in confirmed_map:
        pending_keys = ", ".join(sorted({f.key for f in proposed}))
        return EvaluationResult(
            pathway=Pathway.NEEDS_CLARIFICATION,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-003"],
            reason=f"Extracted fact(s) require owner confirmation before evaluation: {pending_keys}.",
            next_question=f"Please confirm the proposed value for {pending_keys}.",
        )

    # 5. Missing mandatory fact: annual_turnover_inr.
    if "annual_turnover_inr" not in confirmed_map or confirmed_map["annual_turnover_inr"] is None:
        return EvaluationResult(
            pathway=Pathway.NEEDS_CLARIFICATION,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-003"],
            reason="Confirmed annual turnover (in INR) is required to evaluate FSSAI eligibility under the 13 March 2026 Order.",
            next_question="What is your expected or actual annual turnover in INR (for example, ₹45 lakh or ₹2 crore)?",
        )

    turnover = confirmed_map["annual_turnover_inr"]
    if not isinstance(turnover, (int, float)) or isinstance(turnover, bool) or turnover < 0:
        raise ValueError("annual_turnover_inr must be a non-negative number.")

    # 6. Unclear food category / novel or nutraceutical food (UQ-006 / SRC-001 Item VIII).
    if activity in {BusinessActivity.NOVEL_OR_NUTRACEUTICAL.value, BusinessActivity.UNCLEAR.value}:
        return EvaluationResult(
            pathway=Pathway.ESCALATE,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-001"],
            unresolved_questions=["UQ-006"],
            reason="Food category is unclear or may involve novel/nutraceutical/proprietary ingredients (Schedule 1 Item VIII). Human FSSAI review is required.",
        )

    # 7. Unresolved activity/structure overrides (UQ-005, UQ-006, UQ-007) — never guess!
    if confirmed_map.get("is_100_percent_eou") is True:
        return EvaluationResult(
            pathway=Pathway.ESCALATE,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-001", "SRC-003"],
            unresolved_questions=["UQ-006"],
            reason="100% Export-Oriented Unit (Schedule 1 Item VI, SRC-001 p.10). Post-01.04.2026 interaction with SRC-003 turnover thresholds is unresolved (UQ-006); escalate to human review.",
        )

    if confirmed_map.get("imports_commercial_ingredients") is True:
        return EvaluationResult(
            pathway=Pathway.ESCALATE,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-001", "SRC-003"],
            unresolved_questions=["UQ-006"],
            reason="Commercial importer (Schedule 1 Item VII, SRC-001 p.10). Post-01.04.2026 interaction with SRC-003 turnover thresholds is unresolved (UQ-006); escalate to human review.",
        )

    if confirmed_map.get("multi_state_operation") is True:
        return EvaluationResult(
            pathway=Pathway.ESCALATE,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-001", "SRC-003"],
            unresolved_questions=["UQ-007"],
            reason="Business operates across two or more states (Schedule 1 Item IX, SRC-001 p.10). Post-01.04.2026 Head Office vs. unit licensing interaction is unresolved (UQ-007); escalate to human review.",
        )

    if confirmed_map.get("sells_via_ecommerce") is True:
        return EvaluationResult(
            pathway=Pathway.ESCALATE,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-001", "SRC-003"],
            unresolved_questions=["UQ-005"],
            reason="Online/e-commerce food sales detected. Official e-commerce seller vs. marketplace classification is not yet archived in data/sources/ (UQ-005); escalate for confirmation.",
        )

    # 8. Edible oil missing capacity clarification (CASE-013).
    if activity == BusinessActivity.EDIBLE_OIL.value and confirmed_map.get("daily_capacity_mt") is None:
        return EvaluationResult(
            pathway=Pathway.NEEDS_CLARIFICATION,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-001", "SRC-003"],
            unresolved_questions=["UQ-003"],
            reason="Edible oil processing may have capacity-based conditions under Schedule 1 Item II (SRC-001 p.10). Please provide installed daily capacity.",
            next_question="What is your installed edible oil processing capacity in MT per day?",
        )

    # 9. UQ-003: Unresolved interaction between legacy Schedule 1 capacity limits and
    # the 13 March 2026 turnover order. Never coerce missing capacity to zero, and do
    # NOT force a turnover-only verdict when required capacity facts are absent or high!
    if turnover <= 500_000_000:
        if activity == BusinessActivity.DAIRY.value:
            milk_lpd = confirmed_map.get("daily_milk_litres")
            milk_mt_yr = confirmed_map.get("annual_milk_solids_mt")
            if (milk_lpd is not None and milk_lpd > 50_000) or (
                milk_mt_yr is not None and milk_mt_yr > 2_500
            ):
                return EvaluationResult(
                    pathway=Pathway.ESCALATE,
                    verdict_decided=False,
                    rule_version=rule_version,
                    matched_rule_ids=[],
                    source_ids=["SRC-001", "SRC-003"],
                    unresolved_questions=["UQ-003"],
                    reason=(
                        "Potential conflict (UQ-003): turnover falls under Registration/State band (SRC-003 Para 3), "
                        "but dairy capacity exceeds Schedule 1 Item I (>50,000 L/day or >2,500 MT/yr, SRC-001 p.10). "
                        "Because SRC-003 Para 4 and SRC-004 Q3 do not explicitly clarify precedence, do not guess — escalate."
                    ),
                )
            missing_dairy: list[str] = []
            if milk_lpd is None:
                missing_dairy.append("daily liquid milk handling (L/day)")
            if milk_mt_yr is None:
                missing_dairy.append("annual milk solids capacity (MT/year)")
            if missing_dairy:
                missing_label = " and ".join(missing_dairy)
                return EvaluationResult(
                    pathway=Pathway.NEEDS_CLARIFICATION,
                    verdict_decided=False,
                    rule_version=rule_version,
                    matched_rule_ids=[],
                    source_ids=["SRC-001", "SRC-003"],
                    unresolved_questions=["UQ-003"],
                    reason=(
                        f"Missing confirmed dairy capacity ({missing_label}). "
                        "Missing capacity cannot be treated as zero because the interaction between "
                        "Schedule 1 Item I (SRC-001 p.10) and SRC-003 turnover limits remains unresolved (UQ-003)."
                    ),
                    next_question=f"Please provide and confirm your {missing_label} (enter 0 if not applicable).",
                )

        if activity == BusinessActivity.MEAT_PROCESSING.value:
            meat_kg = confirmed_map.get("daily_meat_kg")
            meat_mt_yr = confirmed_map.get("annual_meat_mt")
            if (meat_kg is not None and meat_kg > 500) or (
                meat_mt_yr is not None and meat_mt_yr > 150
            ):
                return EvaluationResult(
                    pathway=Pathway.ESCALATE,
                    verdict_decided=False,
                    rule_version=rule_version,
                    matched_rule_ids=[],
                    source_ids=["SRC-001", "SRC-003"],
                    unresolved_questions=["UQ-003"],
                    reason=(
                        "Potential conflict (UQ-003): turnover falls under Registration/State band (SRC-003 Para 3), "
                        "but meat processing capacity exceeds Schedule 1 Item IV (>500 kg/day or >150 MT/yr, SRC-001 p.10). "
                        "Escalate rather than forcing a turnover-only answer."
                    ),
                )
            missing_meat: list[str] = []
            if meat_kg is None:
                missing_meat.append("daily meat processing capacity (kg/day)")
            if meat_mt_yr is None:
                missing_meat.append("annual meat processing capacity (MT/year)")
            if missing_meat:
                missing_label = " and ".join(missing_meat)
                return EvaluationResult(
                    pathway=Pathway.NEEDS_CLARIFICATION,
                    verdict_decided=False,
                    rule_version=rule_version,
                    matched_rule_ids=[],
                    source_ids=["SRC-001", "SRC-003"],
                    unresolved_questions=["UQ-003"],
                    reason=(
                        f"Missing confirmed meat processing capacity ({missing_label}). "
                        "Missing capacity cannot be treated as zero because the interaction between "
                        "Schedule 1 Item IV (SRC-001 p.10) and SRC-003 turnover limits remains unresolved (UQ-003)."
                    ),
                    next_question=f"Please provide and confirm your {missing_label} (enter 0 if not applicable).",
                )

        daily_mt = confirmed_map.get("daily_capacity_mt")
        if (
            activity != BusinessActivity.GRAIN_CEREAL_PULSE_MILLING.value
            and daily_mt is not None
            and daily_mt > 2.0
        ):
            return EvaluationResult(
                pathway=Pathway.ESCALATE,
                verdict_decided=False,
                rule_version=rule_version,
                matched_rule_ids=[],
                source_ids=["SRC-001", "SRC-003"],
                unresolved_questions=["UQ-003"],
                reason=(
                    "Potential conflict (UQ-003): turnover falls under Registration/State band (SRC-003 Para 3), "
                    "but installed capacity exceeds 2 MT/day (Schedule 1 Item V, SRC-001 p.10). "
                    "Because post-01.04.2026 precedence is unresolved, escalate to human review."
                ),
            )

    # 10. Evaluate VERIFIED YAML pathway rules (RULE-001, RULE-002, RULE-003).
    pathway_rules = [r for r in loaded["rules"] if r.get("rule_type") == "pathway"]
    matches = [r for r in pathway_rules if _eval_condition(r["condition"], confirmed_map)]

    if len(matches) == 0:
        return EvaluationResult(
            pathway=Pathway.NEEDS_CLARIFICATION,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=[],
            source_ids=["SRC-003"],
            reason="No verified rule matched the provided confirmed facts.",
            next_question="Could you confirm your annual turnover and primary food manufacturing activity?",
        )

    if len(matches) > 1:
        matched_ids = [m["rule_id"] for m in matches]
        source_ids = sorted({m["source_id"] for m in matches})
        return EvaluationResult(
            pathway=Pathway.ESCALATE,
            verdict_decided=False,
            rule_version=rule_version,
            matched_rule_ids=matched_ids,
            source_ids=source_ids,
            reason=f"Conflicting rules matched ({', '.join(matched_ids)}); refusing to emit a single verdict.",
        )

    matched = matches[0]
    pathway = Pathway(matched["outcome"])
    matched_ids = [matched["rule_id"], "RULE-004"]
    source_ids = [matched["source_id"], "SRC-002"]

    if pathway in {Pathway.STATE, Pathway.CENTRAL}:
        requirements = _form_b_requirements(rules_by_id)
        matched_ids.append("RULE-012")
        source_ids.append("SRC-001")
    else:
        requirements = _form_a_requirements()
        source_ids.append("SRC-001")

    # Preserve deterministic deduplicated ordering.
    dedup_sources = list(dict.fromkeys(source_ids))

    return EvaluationResult(
        pathway=pathway,
        verdict_decided=True,
        rule_version=rule_version,
        matched_rule_ids=matched_ids,
        source_ids=dedup_sources,
        reason=matched["explanation"],
        notes=[perpetual_note],
        requirements=requirements,
    )
