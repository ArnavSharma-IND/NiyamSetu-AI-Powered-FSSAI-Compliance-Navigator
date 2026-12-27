"""Pydantic schemas for NiyamSetu Phase 2 backend."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Pathway(str, Enum):
    REGISTRATION = "REGISTRATION"
    STATE = "STATE"
    CENTRAL = "CENTRAL"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    ESCALATE = "ESCALATE"


class RequirementStatus(str, Enum):
    APPLICABLE = "applicable"
    CONDITIONAL = "conditional"
    INAPPLICABLE = "inapplicable"
    UNRESOLVED = "unresolved"


class FactOrigin(str, Enum):
    SPEECH = "speech"
    TYPED = "typed"
    OCR = "ocr"


class FactStatus(str, Enum):
    PROPOSED = "proposed"
    CONFIRMED = "confirmed"
    CONFLICTING = "conflicting"


class SessionState(str, Enum):
    COLLECT = "COLLECT"
    CONFIRM = "CONFIRM"
    EVALUATE = "EVALUATE"
    CLARIFY = "CLARIFY"
    CHECKLIST = "CHECKLIST"
    DRAFT = "DRAFT"
    ESCALATE = "ESCALATE"


class BusinessActivity(str, Enum):
    GENERAL_MANUFACTURING = "general_manufacturing"
    GRAIN_CEREAL_PULSE_MILLING = "grain_cereal_pulse_milling"
    DAIRY = "dairy"
    MEAT_PROCESSING = "meat_processing"
    EDIBLE_OIL = "edible_oil"
    STREET_VENDOR = "street_vendor"
    NOVEL_OR_NUTRACEUTICAL = "novel_or_nutraceutical"
    NON_FOOD = "non_food"
    UNCLEAR = "unclear"


class SourceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    official_url: str | None = None
    effective_date: str | None = None
    clause: str = Field(..., min_length=1)
    text: str | None = None


class FactRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(..., min_length=1, max_length=64)
    value: Any
    origin: FactOrigin = FactOrigin.TYPED
    status: FactStatus = FactStatus.PROPOSED

    @field_validator("key")
    @classmethod
    def validate_key(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned or " " in cleaned:
            raise ValueError("Fact key must be a non-empty identifier without spaces.")
        return cleaned


class FactUpdateItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(..., min_length=1, max_length=64)
    value: Any
    origin: FactOrigin = FactOrigin.TYPED
    status: FactStatus = FactStatus.CONFIRMED

    @field_validator("value")
    @classmethod
    def reject_negative_numeric_metrics(cls, v: Any, info: Any) -> Any:
        key = info.data.get("key", "")
        if key in {
            "annual_turnover_inr",
            "daily_capacity_mt",
            "daily_milk_litres",
            "annual_milk_solids_mt",
            "daily_meat_kg",
            "annual_meat_mt",
        }:
            if v is not None:
                if not isinstance(v, (int, float)) or isinstance(v, bool):
                    raise ValueError(f"{key} must be a non-negative number.")
                if v < 0:
                    raise ValueError(f"{key} cannot be negative.")
        return v


class FactPatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    facts: list[FactUpdateItem] = Field(..., min_length=1)


class SessionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: Literal["en", "hi", "mixed"] = "en"


class SessionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    language: str
    state: SessionState
    rule_version: str
    created_at: str


class TextInputRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=4000)
    origin: Literal["typed", "speech"] = "typed"


class ExtractedCandidateFact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int | None = None
    key: str
    value: Any
    origin: FactOrigin
    status: FactStatus
    review_status: Literal["pending", "confirmed", "rejected", "unresolved"] = "pending"
    evidence: str
    confidence: Literal["high", "medium", "low"] = "medium"
    ambiguity_note: str | None = None
    extraction_method: str | None = None
    page_number: int | None = None
    document_id: str | None = None
    document_name: str | None = None
    created_at: str | None = None


class ExtractionReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["confirm", "reject", "leave_unresolved"]
    value: Any = None
    resolve_conflict: bool = False


class ExtractionReviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    extraction: ExtractedCandidateFact
    updated_facts: list[FactRecord]
    message: str


class UploadedDocumentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    session_id: str
    filename: str
    content_type: str
    size_bytes: int
    status: Literal["uploaded", "processed", "empty", "ocr_unavailable", "failed"]
    text_preview: str | None = None
    error_message: str | None = None
    created_at: str


class DocumentProcessResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document: UploadedDocumentResponse
    extracted_facts: list[ExtractedCandidateFact]
    message: str


class TextInputResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    transcript: str
    proposed_facts: list[FactRecord]
    extracted_facts: list[ExtractedCandidateFact] = Field(default_factory=list)
    state: SessionState
    message: str


class RequirementItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirement_id: str
    label: str
    status: RequirementStatus
    reason: str
    source_id: str
    rule_id: str


class AuditEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    event: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_now_iso)


class EvaluationDiff(BaseModel):
    model_config = ConfigDict(extra="forbid")

    previous_pathway: Pathway | None = None
    new_pathway: Pathway
    changed: bool = False
    reason: str | None = None


class EvaluationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pathway: Pathway
    verdict_decided: bool
    rule_version: str
    matched_rule_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    sources: list[SourceReference] = Field(default_factory=list)
    reason: str
    next_question: str | None = None
    unresolved_questions: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    requirements: list[RequirementItem] = Field(default_factory=list)
    diff: EvaluationDiff | None = None
    guidance_disclaimer: str = (
        "Readiness guidance only, not a government approval or legal advice. "
        "Nothing is submitted to FSSAI or FoSCoS."
    )


class ReadinessSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    readiness_status: Literal["READY_FOR_PREPARATION", "NEEDS_CLARIFICATION", "ESCALATE"]
    pathway: Pathway | None = None
    verdict_decided: bool
    rule_version: str
    business_activity: str | None = None
    confirmed_facts: list[FactRecord] = Field(default_factory=list)
    reason: str
    next_question: str | None = None
    unresolved_questions: list[str] = Field(default_factory=list)
    matched_rule_ids: list[str] = Field(default_factory=list)
    sources: list[SourceReference] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    recommended_next_action: str
    guidance_disclaimer: str = (
        "Readiness guidance only, not an approval. Nothing is submitted to FSSAI or FoSCoS."
    )


class ChecklistTaskItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirement_id: str
    label: str
    status: RequirementStatus
    reason: str
    source_id: str
    rule_id: str
    completed: bool = False


class ChecklistTaskUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    completed: bool


class ChecklistResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    items: list[ChecklistTaskItem]
    completed_count: int
    total_count: int


class ActionPlanItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_id: str
    title: str
    reason: str
    priority: int
    related_ref: str
    status: Literal["pending", "completed"]
    next_step: str


class HistoryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    events: list[AuditEvent]
