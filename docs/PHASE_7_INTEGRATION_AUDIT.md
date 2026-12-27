# NiyamSetu — Phase 7 Integration Audit

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Baseline Commit:** `d8d6377` (`fix(phase-6): harden application security and reliability`)
- **Date:** 2026-12-27

## 1. End-to-End Architecture Summary

```text
React + TypeScript + Vite (frontend/src/)
  ├── Landing.tsx     (warm dark editorial landing, sample panel, quick start)
  ├── Intake.tsx      (Web Speech API voice + typed text + PDF/image upload + per-candidate review)
  ├── Confirm.tsx     (editable facts, explicit null clearing, dairy/meat UQ-003 fields, confirm gate)
  ├── Result.tsx      (deterministic pathway, diff, next_question, action plan, official sources)
  └── Checklist.tsx   (grouped requirements, persistent task completion, doc tracker, read-only history)
          │
          ▼ HTTP/JSON (localhost:8000, strict CORS, security headers, sanitized 500s)
FastAPI Backend (backend/app/)
  ├── main.py         (lifespan init/seed, CORS, security headers, global Exception handler)
  ├── routes.py       (session, text, facts, docs, extract, review, provenance, evaluate, readiness, checklist, action-plan, history)
  ├── extract.py      (deterministic EN/HI candidate fact extraction, ambiguity detection)
  ├── ocr.py          (magic bytes, 5 MB cap, pypdfium2 PDF text, safe Tesseract fallback w/o 'osd')
  ├── engine.py       (pure deterministic FSSAI evaluator; zero eval(), zero LLM, UQ-003 explicit capacity)
  ├── rules/fssai.yaml (7 VERIFIED rules only, version 2026.04.01-v1)
  ├── retrieval.py    (SQLite FTS5 over 4 archived official FSSAI PDFs only)
  ├── pack.py         (readiness summary, checklist builder, prioritized action plan)
  └── db.py           (SQLite w/ FK cascade, busy_timeout=5000, atomic review & delete reconciliation, durable fact_provenance)
```

## 2. Integration Boundaries Checked

- **Confirmed-fact boundary:** Speech, typed text, and PDF/OCR outputs always enter as `proposed` (or `conflicting`). Neither the frontend nor `extract.py`/`ocr.py` can decide a licensing pathway.
- **Checklist isolation:** `PATCH /sessions/{id}/checklist/{requirement_id}` mutates `checklist_tasks` only and never alters `facts` or `evaluations`.
- **Provenance durability:** Deleting an uploaded document reconciles dependent `proposed`/`conflicting` facts inside one transaction and marks `fact_provenance` rows `'historical_source_deleted'` while preserving independently `confirmed` facts.
- **Regulatory traceability:** Every `VERIFIED` rule (`7`) and `VERIFIED` case (`15`) traces to archived official PDFs (`SRC-001`–`SRC-004`). `UQ-003` dairy/meat/general capacity ambiguities safely return `NEEDS_CLARIFICATION` or `ESCALATE`.

## 3. Gaps & Phase 6 Deferred Items Reviewed

| Item | Status in Phase 7 | Notes |
|---|---|---|
| **S-06** (npm dev-dep vulns) | **Deferred (documented)** | 7 dev-dependency findings, 0 production vulnerabilities; avoid forced/major bumps before demo. |
| **S-07** (`ruff` style lints) | **Deferred (documented)** | Style/import-sort items and intentional broad catches in `ocr.py`; zero functional defects. |
| **S-08** (Docker hardening) | **Remediated in Phase 7** | Added non-root user (`appuser`) in `backend/Dockerfile` and switched `frontend/Dockerfile` to `npm ci`. Runtime `docker compose up` remains unverified here (Docker daemon offline). |
| **S-09** (Authentication) | **Deferred (documented)** | Acceptable for localhost-only hackathon demo; mandatory before any public hosting. |
| **Browser screenshots** | **Environment-limited** | Playwright / headless browser tooling is not installed in this environment (`playwright_py: False`). Real-browser screenshots under `docs/evidence/phase-7/` could not be generated here. |
