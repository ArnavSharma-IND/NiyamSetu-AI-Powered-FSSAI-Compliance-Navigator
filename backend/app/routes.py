"""FastAPI routes for Phase 2 session, fact confirmation, evaluation, and deletion."""

from __future__ import annotations

import logging
import re
import sqlite3
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app import db
from app.engine import evaluate_facts, load_ruleset
from app.models import (
    EvaluationDiff,
    EvaluationResult,
    FactOrigin,
    FactPatchRequest,
    FactRecord,
    FactStatus,
    Pathway,
    SessionCreateRequest,
    SessionResponse,
    SessionState,
    TextInputRequest,
    TextInputResponse,
)
from app.retrieval import resolve_source_references

logger = logging.getLogger("niyamsetu.routes")
router = APIRouter(tags=["sessions"])


def get_conn() -> sqlite3.Connection:
    conn = db.connect_db()
    try:
        yield conn
    finally:
        conn.close()


def _extract_proposed_facts_basic(text: str) -> list[FactRecord]:
    """Minimal deterministic Phase 2 text extractor (expanded in Phase 4).

    All extracted facts are strictly status='proposed' and never reach the rule
    engine until explicitly confirmed via PATCH /sessions/{id}/facts.
    """
    proposed: list[FactRecord] = []
    lowered = text.lower().replace(",", "")

    cr_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:crore|crores|cr)\b", lowered)
    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac|lacs)\b", lowered)
    if cr_match:
        inr = float(cr_match.group(1)) * 10_000_000
        proposed.append(
            FactRecord(
                key="annual_turnover_inr",
                value=inr,
                origin=FactOrigin.TYPED,
                status=FactStatus.PROPOSED,
            )
        )
    elif lakh_match:
        inr = float(lakh_match.group(1)) * 100_000
        proposed.append(
            FactRecord(
                key="annual_turnover_inr",
                value=inr,
                origin=FactOrigin.TYPED,
                status=FactStatus.PROPOSED,
            )
        )

    mt_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:mt|metric\s*ton(?:ne)?s?)\s*(?:/|per\s*)day\b", lowered)
    if mt_match:
        proposed.append(
            FactRecord(
                key="daily_capacity_mt",
                value=float(mt_match.group(1)),
                origin=FactOrigin.TYPED,
                status=FactStatus.PROPOSED,
            )
        )

    if any(kw in lowered for kw in ["dairy", "milk"]):
        proposed.append(
            FactRecord(
                key="business_activity",
                value="dairy",
                origin=FactOrigin.TYPED,
                status=FactStatus.PROPOSED,
            )
        )
    elif any(kw in lowered for kw in ["meat", "slaughter"]):
        proposed.append(
            FactRecord(
                key="business_activity",
                value="meat_processing",
                origin=FactOrigin.TYPED,
                status=FactStatus.PROPOSED,
            )
        )
    elif any(kw in lowered for kw in ["flour mill", "grain mill", "pulse mill", "dal mill", "cereal mill"]):
        proposed.append(
            FactRecord(
                key="business_activity",
                value="grain_cereal_pulse_milling",
                origin=FactOrigin.TYPED,
                status=FactStatus.PROPOSED,
            )
        )
    elif any(kw in lowered for kw in ["street vendor", "chaat cart", "hawker"]):
        proposed.append(
            FactRecord(
                key="business_activity",
                value="street_vendor",
                origin=FactOrigin.TYPED,
                status=FactStatus.PROPOSED,
            )
        )
    elif any(kw in lowered for kw in ["edible oil", "cooking oil"]):
        proposed.append(
            FactRecord(
                key="business_activity",
                value="edible_oil",
                origin=FactOrigin.TYPED,
                status=FactStatus.PROPOSED,
            )
        )
    elif any(kw in lowered for kw in ["manufactur", "snack", "spice", "pickle", "bakery", "cookie", "jam", "juice"]):
        proposed.append(
            FactRecord(
                key="business_activity",
                value="general_manufacturing",
                origin=FactOrigin.TYPED,
                status=FactStatus.PROPOSED,
            )
        )

    return proposed


@router.post("/sessions", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: SessionCreateRequest | None = None,
    conn: sqlite3.Connection = Depends(get_conn),
) -> SessionResponse:
    req = payload or SessionCreateRequest()
    ruleset = load_ruleset()
    session_id = str(uuid.uuid4())
    row = db.create_session(
        conn,
        session_id=session_id,
        language=req.language,
        state=SessionState.COLLECT.value,
        rule_version=ruleset["version"],
    )
    logger.info("Created session %s (lang=%s)", session_id, req.language)
    return SessionResponse(**row)


@router.post("/sessions/{session_id}/text", response_model=TextInputResponse)
def submit_text(
    session_id: str,
    payload: TextInputRequest,
    conn: sqlite3.Connection = Depends(get_conn),
) -> TextInputResponse:
    if db.get_session(conn, session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")

    proposed = _extract_proposed_facts_basic(payload.text)
    for fact in proposed:
        db.upsert_fact(
            conn,
            session_id=session_id,
            key=fact.key,
            value=fact.value,
            origin=fact.origin.value,
            status=fact.status.value,
        )

    new_state = SessionState.CONFIRM if proposed else SessionState.COLLECT
    db.update_session_state(conn, session_id, new_state.value)
    return TextInputResponse(
        session_id=session_id,
        transcript=payload.text,
        proposed_facts=proposed,
        state=new_state,
        message=(
            "Review and confirm proposed facts before evaluation."
            if proposed
            else "No structured facts detected yet; please provide turnover and food business activity."
        ),
    )


@router.patch("/sessions/{session_id}/facts", response_model=list[FactRecord])
def patch_facts(
    session_id: str,
    payload: FactPatchRequest,
    conn: sqlite3.Connection = Depends(get_conn),
) -> list[FactRecord]:
    if db.get_session(conn, session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")

    for item in payload.facts:
        db.upsert_fact(
            conn,
            session_id=session_id,
            key=item.key,
            value=item.value,
            origin=item.origin.value,
            status=item.status.value,
        )

    # Editing or confirming any fact returns the session to EVALUATE.
    db.update_session_state(conn, session_id, SessionState.EVALUATE.value)
    stored = db.list_facts(conn, session_id)
    return [
        FactRecord(
            key=row["key"],
            value=row["value"],
            origin=FactOrigin(row["origin"]),
            status=FactStatus(row["status"]),
        )
        for row in stored
    ]


@router.post("/sessions/{session_id}/evaluate", response_model=EvaluationResult)
def evaluate_session(
    session_id: str,
    conn: sqlite3.Connection = Depends(get_conn),
) -> EvaluationResult:
    session = db.get_session(conn, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")

    previous = db.get_latest_evaluation(conn, session_id)
    stored_facts = db.list_facts(conn, session_id)
    fact_records = [
        FactRecord(
            key=row["key"],
            value=row["value"],
            origin=FactOrigin(row["origin"]),
            status=FactStatus(row["status"]),
        )
        for row in stored_facts
    ]

    result = evaluate_facts(fact_records)
    result.sources = resolve_source_references(conn, result.source_ids)

    if previous is not None:
        prev_pathway = Pathway(previous["pathway"])
        result.diff = EvaluationDiff(
            previous_pathway=prev_pathway,
            new_pathway=result.pathway,
            changed=prev_pathway != result.pathway,
            reason=(
                f"Pathway changed from {prev_pathway.value} to {result.pathway.value}."
                if prev_pathway != result.pathway
                else f"Pathway unchanged ({result.pathway.value})."
            ),
        )

    db.record_evaluation(
        conn,
        session_id=session_id,
        pathway=result.pathway.value,
        results=result.model_dump(mode="json"),
        rule_version=result.rule_version,
    )

    if result.pathway == Pathway.NEEDS_CLARIFICATION:
        next_state = SessionState.CLARIFY
    elif result.pathway == Pathway.ESCALATE:
        next_state = SessionState.ESCALATE
    else:
        next_state = SessionState.CHECKLIST
    db.update_session_state(conn, session_id, next_state.value)

    return result


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: str,
    conn: sqlite3.Connection = Depends(get_conn),
) -> Response:
    deleted = db.delete_session(conn, session_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    logger.info("Deleted session %s", session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
