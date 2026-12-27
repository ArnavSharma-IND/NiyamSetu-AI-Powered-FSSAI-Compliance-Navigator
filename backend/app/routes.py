"""FastAPI routes for Phase 2–4 session, extraction, upload, confirmation, and evaluation."""

from __future__ import annotations

import hashlib
import logging
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status

from app import db
from app.engine import evaluate_facts, load_ruleset
from app.extract import CandidateFact, extract_candidate_facts
from app.models import (
    DocumentProcessResponse,
    EvaluationDiff,
    EvaluationResult,
    ExtractedCandidateFact,
    ExtractionReviewRequest,
    ExtractionReviewResponse,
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
    UploadedDocumentResponse,
)

ALLOWED_FACT_KEYS = {
    "annual_turnover_inr",
    "daily_capacity_mt",
    "daily_milk_litres",
    "annual_milk_solids_mt",
    "daily_meat_kg",
    "annual_meat_mt",
    "business_activity",
    "is_100_percent_eou",
    "imports_commercial_ingredients",
    "multi_state_operation",
    "sells_via_ecommerce",
    "street_vendor_act_registered",
    "is_food_business",
}

NUMERIC_FACT_KEYS = {
    "annual_turnover_inr",
    "daily_capacity_mt",
    "daily_milk_litres",
    "annual_milk_solids_mt",
    "daily_meat_kg",
    "annual_meat_mt",
}
from app.ocr import (
    ALLOWED_CONTENT_TYPES,
    DEFAULT_PREVIEW_CHARS,
    detect_file_kind,
    extract_text_from_file,
    get_max_upload_bytes,
    get_upload_dir,
    sanitize_filename,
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


def _to_doc_response(row: dict[str, Any]) -> UploadedDocumentResponse:
    return UploadedDocumentResponse(
        id=row["id"],
        session_id=row["session_id"],
        filename=row["filename"],
        content_type=row["content_type"],
        size_bytes=row["size_bytes"],
        status=row["status"],
        text_preview=row.get("text_preview"),
        error_message=row.get("error_message"),
        created_at=row["created_at"],
    )


def _to_extracted_model(c: CandidateFact, effective_status: FactStatus) -> ExtractedCandidateFact:
    return ExtractedCandidateFact(
        key=c.key,
        value=c.value,
        origin=c.origin,
        status=effective_status,
        evidence=c.evidence,
        confidence=c.confidence,  # type: ignore[arg-type]
        ambiguity_note=c.ambiguity_note,
        document_id=c.document_id,
        document_name=c.document_name,
    )


def _persist_candidates_safely(
    conn: sqlite3.Connection,
    session_id: str,
    candidates: list[CandidateFact],
    extraction_method: str | None = None,
) -> tuple[list[FactRecord], list[ExtractedCandidateFact]]:
    """Persist proposed facts without ever silently overwriting a confirmed fact.

    - If an existing fact is 'confirmed' and differs from the newly extracted value,
      flag it 'conflicting' so the user must explicitly resolve it.
    - If two documents disagree on the same key, flag it 'conflicting'.
    """
    existing_map = {row["key"]: row for row in db.list_facts(conn, session_id)}
    proposed_records: list[FactRecord] = []
    extracted_models: list[ExtractedCandidateFact] = []

    for c in candidates:
        existing = existing_map.get(c.key)
        effective_status = FactStatus.PROPOSED

        if existing is not None and c.value is not None:
            same_val = existing["value"] == c.value
            if existing["status"] == FactStatus.CONFIRMED.value and not same_val:
                effective_status = FactStatus.CONFLICTING
            elif existing["status"] == FactStatus.PROPOSED.value and not same_val and c.document_id is not None:
                effective_status = FactStatus.CONFLICTING
            elif existing["status"] == FactStatus.CONFIRMED.value and same_val:
                # Preserve confirmed status if unchanged.
                effective_status = FactStatus.CONFIRMED

        if effective_status != FactStatus.CONFIRMED:
            db.upsert_fact(
                conn,
                session_id=session_id,
                key=c.key,
                value=c.value,
                origin=c.origin.value,
                status=effective_status.value,
            )

        ext_id = db.record_extraction(
            conn,
            session_id=session_id,
            document_id=c.document_id,
            fact_key=c.key,
            value=c.value,
            origin=c.origin.value,
            status=effective_status.value,
            evidence=c.evidence,
            confidence=c.confidence,
            ambiguity_note=c.ambiguity_note,
            extraction_method=extraction_method,
        )

        proposed_records.append(
            FactRecord(key=c.key, value=c.value, origin=c.origin, status=effective_status)
        )
        model = _to_extracted_model(c, effective_status)
        model.id = ext_id
        model.extraction_method = extraction_method
        extracted_models.append(model)

    return proposed_records, extracted_models


def _remove_stored_file(storage_key: str) -> None:
    upload_dir = get_upload_dir().resolve()
    target = (upload_dir / Path(storage_key).name).resolve()
    if target.parent == upload_dir and target.is_file():
        target.unlink(missing_ok=True)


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

    origin = FactOrigin.SPEECH if payload.origin == "speech" else FactOrigin.TYPED
    candidates = extract_candidate_facts(payload.text, origin=origin)
    method = "regex_speech" if origin == FactOrigin.SPEECH else "regex_typed"
    proposed, extracted_models = _persist_candidates_safely(
        conn, session_id, candidates, extraction_method=method
    )

    new_state = SessionState.CONFIRM if proposed else SessionState.COLLECT
    db.update_session_state(conn, session_id, new_state.value)
    return TextInputResponse(
        session_id=session_id,
        transcript=payload.text,
        proposed_facts=proposed,
        extracted_facts=extracted_models,
        state=new_state,
        message=(
            "Review and confirm proposed facts before evaluation."
            if proposed
            else "No structured facts detected yet; please provide turnover and food business activity."
        ),
    )


@router.post(
    "/sessions/{session_id}/documents",
    response_model=UploadedDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    session_id: str,
    file: UploadFile = File(...),
    conn: sqlite3.Connection = Depends(get_conn),
) -> UploadedDocumentResponse:
    if db.get_session(conn, session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")

    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type. Only PDF, PNG, and JPEG files are allowed.",
        )

    max_bytes = get_max_upload_bytes()
    data = await file.read(max_bytes + 1)
    if len(data) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).",
        )

    kind = detect_file_kind(data)
    if kind is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File content does not match a valid PDF, PNG, or JPEG signature.",
        )

    sha256 = hashlib.sha256(data).hexdigest()
    existing = db.get_uploaded_document_by_sha(conn, session_id, sha256)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This exact document has already been uploaded in the current session.",
        )

    doc_id = str(uuid.uuid4())
    ext = {"pdf": ".pdf", "png": ".png", "jpeg": ".jpg"}[kind]
    storage_key = f"{doc_id}{ext}"
    upload_dir = get_upload_dir().resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = (upload_dir / storage_key).resolve()
    target.write_bytes(data)

    safe_name = sanitize_filename(file.filename)
    row = db.create_uploaded_document(
        conn,
        doc_id=doc_id,
        session_id=session_id,
        filename=safe_name,
        content_type=content_type,
        size_bytes=len(data),
        sha256=sha256,
        storage_key=storage_key,
    )
    logger.info("Uploaded document %s for session %s (%d bytes)", doc_id, session_id, len(data))
    return _to_doc_response(row)


@router.get("/sessions/{session_id}/documents", response_model=list[UploadedDocumentResponse])
def list_documents(
    session_id: str,
    conn: sqlite3.Connection = Depends(get_conn),
) -> list[UploadedDocumentResponse]:
    if db.get_session(conn, session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return [_to_doc_response(r) for r in db.list_uploaded_documents(conn, session_id)]


@router.post(
    "/sessions/{session_id}/documents/{document_id}/process",
    response_model=DocumentProcessResponse,
)
def process_document(
    session_id: str,
    document_id: str,
    conn: sqlite3.Connection = Depends(get_conn),
) -> DocumentProcessResponse:
    if db.get_session(conn, session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")

    doc = db.get_uploaded_document(conn, session_id, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    upload_dir = get_upload_dir().resolve()
    target = (upload_dir / Path(doc["storage_key"]).name).resolve()
    if not target.is_file() or target.parent != upload_dir:
        updated = db.update_uploaded_document(
            conn, session_id, document_id, "failed", None, "Stored document file is unavailable."
        )
        assert updated is not None
        return DocumentProcessResponse(
            document=_to_doc_response(updated),
            extracted_facts=[],
            message="Stored document file could not be located.",
        )

    data = target.read_bytes()
    kind = detect_file_kind(data)
    if kind is None:
        updated = db.update_uploaded_document(
            conn, session_id, document_id, "failed", None, "Invalid file signature."
        )
        assert updated is not None
        return DocumentProcessResponse(
            document=_to_doc_response(updated),
            extracted_facts=[],
            message="File signature validation failed.",
        )

    extraction = extract_text_from_file(target, kind)
    preview = extraction.text[:DEFAULT_PREVIEW_CHARS] if extraction.text else None
    updated = db.update_uploaded_document(
        conn, session_id, document_id, extraction.status, preview, extraction.error_message
    )
    assert updated is not None

    extracted_models: list[ExtractedCandidateFact] = []
    if extraction.status == "processed" and extraction.text:
        candidates = extract_candidate_facts(
            extraction.text,
            origin=FactOrigin.OCR,
            document_id=document_id,
            document_name=doc["filename"],
        )
        _, extracted_models = _persist_candidates_safely(
            conn,
            session_id,
            candidates,
            extraction_method="pdf_text" if kind == "pdf" else "image_ocr",
        )
        if extracted_models:
            db.update_session_state(conn, session_id, SessionState.CONFIRM.value)

    message = (
        f"Extracted {len(extracted_models)} candidate fact(s). Please review and confirm before evaluation."
        if extracted_models
        else (extraction.error_message or "No structured facts detected in the document.")
    )
    return DocumentProcessResponse(
        document=_to_doc_response(updated),
        extracted_facts=extracted_models,
        message=message,
    )


@router.get("/sessions/{session_id}/extractions", response_model=list[ExtractedCandidateFact])
def get_extractions(
    session_id: str,
    conn: sqlite3.Connection = Depends(get_conn),
) -> list[ExtractedCandidateFact]:
    if db.get_session(conn, session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return [ExtractedCandidateFact(**row) for row in db.list_extractions(conn, session_id)]


@router.get("/sessions/{session_id}/facts", response_model=list[FactRecord])
def get_facts(
    session_id: str,
    conn: sqlite3.Connection = Depends(get_conn),
) -> list[FactRecord]:
    if db.get_session(conn, session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return [
        FactRecord(
            key=row["key"],
            value=row["value"],
            origin=FactOrigin(row["origin"]),
            status=FactStatus(row["status"]),
        )
        for row in db.list_facts(conn, session_id)
    ]


@router.post(
    "/sessions/{session_id}/extractions/{extraction_id}/review",
    response_model=ExtractionReviewResponse,
)
def review_extraction(
    session_id: str,
    extraction_id: int,
    payload: ExtractionReviewRequest,
    conn: sqlite3.Connection = Depends(get_conn),
) -> ExtractionReviewResponse:
    if db.get_session(conn, session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")

    ext = db.get_extraction(conn, session_id, extraction_id)
    if ext is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Extraction candidate not found.")

    fact_key = str(ext["key"])
    if fact_key not in ALLOWED_FACT_KEYS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported fact field: {fact_key}",
        )

    existing_facts = {row["key"]: row for row in db.list_facts(conn, session_id)}
    existing = existing_facts.get(fact_key)

    if payload.action == "confirm":
        final_value = payload.value if payload.value is not None else ext["value"]
        if fact_key in NUMERIC_FACT_KEYS and final_value is not None:
            if not isinstance(final_value, (int, float)) or isinstance(final_value, bool) or final_value < 0:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{fact_key} must be a non-negative number.",
                )

        if existing is not None:
            is_conflict = existing["status"] == FactStatus.CONFLICTING.value
            replaces_confirmed = (
                existing["status"] == FactStatus.CONFIRMED.value and existing["value"] != final_value
            )
            if (is_conflict or replaces_confirmed) and not payload.resolve_conflict:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "This fact conflicts with an existing confirmed or competing value. "
                        "Set resolve_conflict=true to replace it explicitly."
                    ),
                )

        db.upsert_fact(
            conn,
            session_id=session_id,
            key=fact_key,
            value=final_value,
            origin=ext["origin"],
            status=FactStatus.CONFIRMED.value,
        )
        updated_ext = db.update_extraction_review(
            conn, session_id, extraction_id, "confirmed", FactStatus.CONFIRMED.value, final_value
        )
        db.record_audit(
            conn,
            session_id,
            "extraction_confirmed",
            {
                "extraction_id": extraction_id,
                "key": fact_key,
                "value": final_value,
                "resolve_conflict": payload.resolve_conflict,
            },
        )
        conn.commit()
        message = f"Confirmed '{fact_key}'."

    elif payload.action == "reject":
        updated_ext = db.update_extraction_review(
            conn, session_id, extraction_id, "rejected", ext["status"], ext["value"]
        )
        # Remove only if fact was NOT independently confirmed and has no other active evidence.
        if existing is not None and existing["status"] != FactStatus.CONFIRMED.value:
            other_active = conn.execute(
                """
                SELECT value_json, origin FROM extractions
                WHERE session_id = ? AND fact_key = ? AND id != ? AND review_status != 'rejected'
                """,
                (session_id, fact_key, extraction_id),
            ).fetchall()
            if not other_active:
                conn.execute("DELETE FROM facts WHERE session_id = ? AND key = ?", (session_id, fact_key))
        db.record_audit(
            conn,
            session_id,
            "extraction_rejected",
            {"extraction_id": extraction_id, "key": fact_key},
        )
        conn.commit()
        message = f"Rejected candidate for '{fact_key}'."

    else:  # leave_unresolved
        updated_ext = db.update_extraction_review(
            conn, session_id, extraction_id, "unresolved", FactStatus.PROPOSED.value, ext["value"]
        )
        db.record_audit(
            conn,
            session_id,
            "extraction_left_unresolved",
            {"extraction_id": extraction_id, "key": fact_key},
        )
        conn.commit()
        message = f"Left candidate for '{fact_key}' unresolved."

    assert updated_ext is not None
    stored_facts = [
        FactRecord(
            key=row["key"],
            value=row["value"],
            origin=FactOrigin(row["origin"]),
            status=FactStatus(row["status"]),
        )
        for row in db.list_facts(conn, session_id)
    ]
    return ExtractionReviewResponse(
        extraction=ExtractedCandidateFact(**updated_ext),
        updated_facts=stored_facts,
        message=message,
    )


@router.delete(
    "/sessions/{session_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(
    session_id: str,
    document_id: str,
    conn: sqlite3.Connection = Depends(get_conn),
) -> Response:
    if db.get_session(conn, session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    storage_key, _ = db.delete_uploaded_document_and_reconcile(conn, session_id, document_id)
    if storage_key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    _remove_stored_file(storage_key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
    docs = db.list_uploaded_documents(conn, session_id) if db.get_session(conn, session_id) else []
    deleted = db.delete_session(conn, session_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    for doc in docs:
        _remove_stored_file(doc["storage_key"])
    logger.info("Deleted session %s", session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
