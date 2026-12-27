"""Deterministic rule engine tests covering all VERIFIED and UNRESOLVED cases.

HOLDOUT cases (CASE-026..CASE-030) are intentionally excluded from rule tuning
and NOT asserted against expected pathways here.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from app.engine import evaluate_facts, load_ruleset
from app.models import FactOrigin, FactRecord, FactStatus, Pathway

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _fact(key: str, value: object, status: FactStatus = FactStatus.CONFIRMED) -> FactRecord:
    return FactRecord(key=key, value=value, origin=FactOrigin.TYPED, status=status)


# Structured facts for the 15 VERIFIED cases (matching data/cases.csv).
VERIFIED_CASE_FIXTURES: dict[str, tuple[list[FactRecord], Pathway, str]] = {
    "CASE-001": ([_fact("annual_turnover_inr", 1_800_000), _fact("daily_capacity_mt", 0.05)], Pathway.REGISTRATION, "SRC-003"),
    "CASE-002": ([_fact("annual_turnover_inr", 4_500_000), _fact("daily_capacity_mt", 0.08)], Pathway.REGISTRATION, "SRC-003"),
    "CASE-003": ([_fact("annual_turnover_inr", 12_000_000), _fact("daily_capacity_mt", 0.30)], Pathway.REGISTRATION, "SRC-003"),
    "CASE-004": ([_fact("annual_turnover_inr", 15_000_000), _fact("daily_capacity_mt", 0.40)], Pathway.REGISTRATION, "SRC-003"),
    "CASE-005": ([_fact("annual_turnover_inr", 15_001_000), _fact("daily_capacity_mt", 0.45)], Pathway.STATE, "SRC-003"),
    "CASE-006": ([_fact("annual_turnover_inr", 80_000_000), _fact("daily_capacity_mt", 1.2)], Pathway.STATE, "SRC-003"),
    "CASE-007": ([_fact("annual_turnover_inr", 250_000_000), _fact("daily_capacity_mt", 1.5)], Pathway.STATE, "SRC-003"),
    "CASE-008": ([_fact("annual_turnover_inr", 500_000_000), _fact("daily_capacity_mt", 1.9)], Pathway.STATE, "SRC-003"),
    "CASE-009": ([_fact("annual_turnover_inr", 500_100_000), _fact("daily_capacity_mt", 1.9)], Pathway.CENTRAL, "SRC-003"),
    "CASE-010": ([_fact("annual_turnover_inr", 850_000_000), _fact("daily_capacity_mt", 5.0)], Pathway.CENTRAL, "SRC-003"),
    "CASE-011": ([_fact("daily_capacity_mt", 0.1)], Pathway.NEEDS_CLARIFICATION, "SRC-003"),
    "CASE-012": ([_fact("annual_turnover_inr", 9_000_000, status=FactStatus.PROPOSED)], Pathway.NEEDS_CLARIFICATION, "SRC-003"),
    "CASE-014": (
        [
            _fact("annual_turnover_inr", 14_000_000, status=FactStatus.CONFLICTING),
        ],
        Pathway.NEEDS_CLARIFICATION,
        "SRC-003",
    ),
    # Street vendor deemed registration (outside manufacturer journey) maps to ESCALATE in Pathway enum.
    "CASE-022": (
        [_fact("business_activity", "street_vendor"), _fact("street_vendor_act_registered", True)],
        Pathway.ESCALATE,
        "SRC-002",
    ),
    "CASE-025": ([_fact("annual_turnover_inr", 60_000_000), _fact("daily_capacity_mt", 1.0)], Pathway.STATE, "SRC-001"),
}

# Structured facts for the 10 UNRESOLVED cases: engine MUST safely stop/escalate.
UNRESOLVED_CASE_FIXTURES: dict[str, list[FactRecord]] = {
    "CASE-013": [_fact("business_activity", "edible_oil"), _fact("annual_turnover_inr", 11_000_000)],
    "CASE-015": [_fact("business_activity", "dairy"), _fact("annual_turnover_inr", 9_500_000), _fact("daily_milk_litres", 60_000)],
    "CASE-016": [_fact("business_activity", "general_manufacturing"), _fact("annual_turnover_inr", 12_000_000), _fact("daily_capacity_mt", 2.5)],
    "CASE-017": [_fact("business_activity", "meat_processing"), _fact("annual_turnover_inr", 10_000_000), _fact("daily_meat_kg", 600)],
    "CASE-018": [_fact("annual_turnover_inr", 8_000_000), _fact("is_100_percent_eou", True)],
    "CASE-019": [_fact("annual_turnover_inr", 11_000_000), _fact("imports_commercial_ingredients", True)],
    "CASE-020": [_fact("annual_turnover_inr", 35_000_000), _fact("multi_state_operation", True)],
    "CASE-021": [_fact("business_activity", "novel_or_nutraceutical"), _fact("annual_turnover_inr", 6_000_000)],
    "CASE-023": [_fact("business_activity", "non_food"), _fact("annual_turnover_inr", 4_000_000)],
    "CASE-024": [_fact("annual_turnover_inr", 4_000_000), _fact("daily_capacity_mt", 0.1)],
}


def test_ruleset_contains_only_seven_verified_rules() -> None:
    ruleset = load_ruleset()
    yaml_ids = {r["rule_id"] for r in ruleset["rules"]}
    assert yaml_ids == {"RULE-001", "RULE-002", "RULE-003", "RULE-004", "RULE-010", "RULE-012", "RULE-014"}

    with (DATA_DIR / "rules_sheet.csv").open(encoding="utf-8") as fh:
        csv_verified = {r["rule_id"] for r in csv.DictReader(fh) if r["verification_status"] == "VERIFIED"}
    assert yaml_ids == csv_verified


def test_all_15_verified_cases_pass() -> None:
    with (DATA_DIR / "cases.csv").open(encoding="utf-8") as fh:
        csv_verified = {r["case_id"] for r in csv.DictReader(fh) if r["verification_status"] == "VERIFIED"}
    assert set(VERIFIED_CASE_FIXTURES.keys()) == csv_verified
    assert len(csv_verified) == 15

    for case_id, (facts, expected_pathway, expected_source) in VERIFIED_CASE_FIXTURES.items():
        res = evaluate_facts(facts)
        assert res.pathway == expected_pathway, f"{case_id}: expected {expected_pathway}, got {res.pathway}"
        assert expected_source in res.source_ids, f"{case_id}: missing {expected_source} in {res.source_ids}"
        if expected_pathway == Pathway.NEEDS_CLARIFICATION:
            assert res.verdict_decided is False
            assert res.next_question is not None


def test_unresolved_cases_safely_stop_or_escalate() -> None:
    with (DATA_DIR / "cases.csv").open(encoding="utf-8") as fh:
        csv_unresolved = {r["case_id"] for r in csv.DictReader(fh) if r["verification_status"] == "UNRESOLVED"}
    assert set(UNRESOLVED_CASE_FIXTURES.keys()) == csv_unresolved

    # CASE-024 has verified turnover (REGISTRATION) but Form A checklist upload item stays unresolved (UQ-010).
    for case_id, facts in UNRESOLVED_CASE_FIXTURES.items():
        res = evaluate_facts(facts)
        if case_id == "CASE-024":
            assert res.pathway == Pathway.REGISTRATION
            assert any(req.status.value == "unresolved" for req in res.requirements)
        else:
            assert res.pathway in {Pathway.ESCALATE, Pathway.NEEDS_CLARIFICATION}, f"{case_id} guessed {res.pathway}"
            assert res.verdict_decided is False
            assert res.unresolved_questions, f"{case_id} missing unresolved_questions reference"


def test_uq003_capacity_conflict_cites_both_sources() -> None:
    res = evaluate_facts(UNRESOLVED_CASE_FIXTURES["CASE-016"])
    assert res.pathway == Pathway.ESCALATE
    assert "SRC-001" in res.source_ids
    assert "SRC-003" in res.source_ids
    assert "UQ-003" in res.unresolved_questions


def test_boundary_and_determinism() -> None:
    at_15m = evaluate_facts([_fact("annual_turnover_inr", 15_000_000)])
    above_15m = evaluate_facts([_fact("annual_turnover_inr", 15_000_001)])
    at_500m = evaluate_facts([_fact("annual_turnover_inr", 500_000_000)])
    above_500m = evaluate_facts([_fact("annual_turnover_inr", 500_000_001)])

    assert at_15m.pathway == Pathway.REGISTRATION
    assert above_15m.pathway == Pathway.STATE
    assert at_500m.pathway == Pathway.STATE
    assert above_500m.pathway == Pathway.CENTRAL

    # Determinism: repeated calls return identical payload.
    assert evaluate_facts([_fact("annual_turnover_inr", 15_000_000)]) == at_15m


def test_form_b_requirements_included_for_state_and_central() -> None:
    res = evaluate_facts([_fact("annual_turnover_inr", 60_000_000)])
    assert res.pathway == Pathway.STATE
    assert len(res.requirements) == 18
    assert any(r.requirement_id == "FORM-B-08" and r.status.value == "applicable" for r in res.requirements)


def test_no_eval_used_in_engine() -> None:
    import ast

    source = (Path(__file__).resolve().parents[1] / "app" / "engine.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert "eval" not in calls
    assert "exec" not in calls


@pytest.mark.parametrize("bad_turnover", [-1, True, "1.5 crore"])
def test_invalid_turnover_raises_value_error(bad_turnover: object) -> None:
    with pytest.raises(ValueError):
        evaluate_facts([_fact("annual_turnover_inr", bad_turnover)])


def test_dairy_missing_capacities_require_clarification_uq003() -> None:
    # Missing both dairy capacity fields
    both_missing = evaluate_facts([_fact("business_activity", "dairy"), _fact("annual_turnover_inr", 9_500_000)])
    assert both_missing.pathway == Pathway.NEEDS_CLARIFICATION
    assert both_missing.verdict_decided is False
    assert "UQ-003" in both_missing.unresolved_questions
    assert both_missing.next_question is not None

    # Missing daily_milk_litres only
    miss_daily = evaluate_facts([
        _fact("business_activity", "dairy"),
        _fact("annual_turnover_inr", 9_500_000),
        _fact("annual_milk_solids_mt", 100),
    ])
    assert miss_daily.pathway == Pathway.NEEDS_CLARIFICATION
    assert "daily liquid milk" in (miss_daily.next_question or "")
    assert "UQ-003" in miss_daily.unresolved_questions

    # Missing annual_milk_solids_mt only
    miss_annual = evaluate_facts([
        _fact("business_activity", "dairy"),
        _fact("annual_turnover_inr", 9_500_000),
        _fact("daily_milk_litres", 500),
    ])
    assert miss_annual.pathway == Pathway.NEEDS_CLARIFICATION
    assert "annual milk solids" in (miss_annual.next_question or "")
    assert "UQ-003" in miss_annual.unresolved_questions


def test_dairy_explicit_zero_vs_proposed_vs_conflicting_vs_nonzero() -> None:
    # Explicit confirmed zeros are distinct from missing -> evaluates turnover band
    zeros = evaluate_facts([
        _fact("business_activity", "dairy"),
        _fact("annual_turnover_inr", 9_500_000),
        _fact("daily_milk_litres", 0),
        _fact("annual_milk_solids_mt", 0),
    ])
    assert zeros.pathway == Pathway.REGISTRATION
    assert zeros.verdict_decided is True

    # Proposed (unconfirmed) capacity is ignored -> NEEDS_CLARIFICATION
    proposed = evaluate_facts([
        _fact("business_activity", "dairy"),
        _fact("annual_turnover_inr", 9_500_000),
        _fact("daily_milk_litres", 500, status=FactStatus.PROPOSED),
        _fact("annual_milk_solids_mt", 0),
    ])
    assert proposed.pathway == Pathway.NEEDS_CLARIFICATION
    assert "UQ-003" in proposed.unresolved_questions

    # Conflicting capacity -> NEEDS_CLARIFICATION
    conflicting = evaluate_facts([
        _fact("business_activity", "dairy"),
        _fact("annual_turnover_inr", 9_500_000),
        _fact("daily_milk_litres", 60_000, status=FactStatus.CONFLICTING),
        _fact("annual_milk_solids_mt", 0),
    ])
    assert conflicting.pathway == Pathway.NEEDS_CLARIFICATION

    # Confirmed high non-zero annual_milk_solids_mt -> ESCALATE (even if daily is missing)
    high_solids = evaluate_facts([
        _fact("business_activity", "dairy"),
        _fact("annual_turnover_inr", 9_500_000),
        _fact("annual_milk_solids_mt", 2_600),
    ])
    assert high_solids.pathway == Pathway.ESCALATE
    assert "UQ-003" in high_solids.unresolved_questions
    assert "SRC-001" in high_solids.source_ids and "SRC-003" in high_solids.source_ids


def test_meat_missing_capacities_require_clarification_uq003() -> None:
    miss_daily = evaluate_facts([
        _fact("business_activity", "meat_processing"),
        _fact("annual_turnover_inr", 10_000_000),
        _fact("annual_meat_mt", 50),
    ])
    assert miss_daily.pathway == Pathway.NEEDS_CLARIFICATION
    assert "daily meat processing" in (miss_daily.next_question or "")
    assert "UQ-003" in miss_daily.unresolved_questions

    miss_annual = evaluate_facts([
        _fact("business_activity", "meat_processing"),
        _fact("annual_turnover_inr", 10_000_000),
        _fact("daily_meat_kg", 200),
    ])
    assert miss_annual.pathway == Pathway.NEEDS_CLARIFICATION
    assert "annual meat processing" in (miss_annual.next_question or "")
    assert "UQ-003" in miss_annual.unresolved_questions

    zeros = evaluate_facts([
        _fact("business_activity", "meat_processing"),
        _fact("annual_turnover_inr", 10_000_000),
        _fact("daily_meat_kg", 0),
        _fact("annual_meat_mt", 0),
    ])
    assert zeros.pathway == Pathway.REGISTRATION
    assert zeros.verdict_decided is True

    high_annual = evaluate_facts([
        _fact("business_activity", "meat_processing"),
        _fact("annual_turnover_inr", 10_000_000),
        _fact("annual_meat_mt", 160),
    ])
    assert high_annual.pathway == Pathway.ESCALATE
    assert "UQ-003" in high_annual.unresolved_questions
    assert "SRC-001" in high_annual.source_ids and "SRC-003" in high_annual.source_ids


def test_unrelated_activity_not_blocked_by_missing_dairy_or_meat_fields() -> None:
    res = evaluate_facts([
        _fact("business_activity", "general_manufacturing"),
        _fact("annual_turnover_inr", 12_000_000),
    ])
    assert res.pathway == Pathway.REGISTRATION
    assert res.verdict_decided is True
