"""Tests for Pydantic schemas and validation rules."""

import pytest
from pydantic import ValidationError

from app.models import (
    FactOrigin,
    FactPatchRequest,
    FactRecord,
    FactStatus,
    Pathway,
    RequirementStatus,
    SessionCreateRequest,
    TextInputRequest,
)


def test_pathway_and_requirement_enums_match_contract() -> None:
    assert {p.value for p in Pathway} == {
        "REGISTRATION",
        "STATE",
        "CENTRAL",
        "NEEDS_CLARIFICATION",
        "ESCALATE",
    }
    assert {s.value for s in RequirementStatus} == {
        "applicable",
        "conditional",
        "inapplicable",
        "unresolved",
    }


def test_fact_record_rejects_spaces_in_key() -> None:
    with pytest.raises(ValidationError):
        FactRecord(key="annual turnover", value=100, origin=FactOrigin.TYPED, status=FactStatus.CONFIRMED)


def test_fact_patch_rejects_negative_turnover() -> None:
    with pytest.raises(ValidationError):
        FactPatchRequest(facts=[{"key": "annual_turnover_inr", "value": -1}])


def test_fact_patch_rejects_bool_as_turnover() -> None:
    with pytest.raises(ValidationError):
        FactPatchRequest(facts=[{"key": "annual_turnover_inr", "value": True}])


def test_session_create_rejects_unsupported_language() -> None:
    with pytest.raises(ValidationError):
        SessionCreateRequest(language="fr")  # type: ignore[arg-type]


def test_text_input_rejects_empty_string() -> None:
    with pytest.raises(ValidationError):
        TextInputRequest(text="")
