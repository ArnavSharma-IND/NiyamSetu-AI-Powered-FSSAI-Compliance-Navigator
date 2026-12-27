# NiyamSetu — Phase 2 Completion Report: Core Backend & Deterministic Rule Engine

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Date:** 2026-12-27
- **Rule Version:** `2026.04.01-v1`
- **Status:** Implemented and verified (`21 passed` via `pytest`). **Frontend untouched; Phase 3 NOT started.**

---

## 1. Architecture Implemented

```text
FastAPI (backend/app/main.py)
  ├── GET /health                         (Phase 1 preserved, version 0.2.0)
  └── routes.py                           (POST /sessions, /text, PATCH /facts, POST /evaluate, DELETE /sessions/{id})
        ├── models.py                     (strict Pydantic v2 schemas & enums)
        ├── db.py                         (SQLite: sessions, facts, sources, documents, evaluations, audit + FTS5)
        ├── retrieval.py                  (SQLite FTS5 over 4 archived official FSSAI PDFs only)
        └── engine.py                     (pure deterministic evaluator; zero eval(), zero LLM)
              └── rules/fssai.yaml        (strictly the 7 VERIFIED rules from data/rules_sheet.csv)
```

Core invariant enforced: **only `confirmed` facts reach the decision rules; only the deterministic rule engine decides.**

---

## 2. Files Created & Modified

### Created
- `backend/app/models.py`
- `backend/app/db.py`
- `backend/app/rules/fssai.yaml`
- `backend/app/retrieval.py`
- `backend/app/engine.py`
- `backend/app/routes.py`
- `backend/tests/test_models.py`
- `backend/tests/test_database.py`
- `backend/tests/test_retrieval.py`
- `backend/tests/test_engine.py`
- `backend/tests/test_routes.py`
- `docs/PHASE_2_COMPLETION_REPORT.md`

### Modified
- `backend/app/main.py` — wired FastAPI lifespan (`init_db` + `seed_sources`) and `sessions_router`; preserved `GET /health` and CORS.
- `backend/requirements.txt` — pinned `PyYAML==6.0.3`.

---

## 3. Database Schema (`backend/app/db.py`)

Parameterized SQL throughout, `PRAGMA foreign_keys = ON`, cascade deletes on session removal, and indexes on `session_id`:
- `sessions (id, language, state, rule_version, created_at)`
- `facts (id, session_id, key, value_json, origin, status, updated_at)` — `UNIQUE(session_id, key)`
- `sources (id, title, official_url, effective_date, clause, text)`
- `sources_fts (source_id, title, clause, text)` — SQLite **FTS5** virtual table
- `documents (id, session_id, requirement_id, status, updated_at)` — `UNIQUE(session_id, requirement_id)`
- `evaluations (id, session_id, pathway, results_json, rule_version, created_at)`
- `audit (id, session_id, event, payload_json, created_at)`

---

## 4. API Endpoints (`backend/app/routes.py`)

| Method & Path | Purpose | Status Codes |
|---|---|---|
| `GET /health` | Service health check (Phase 1 preserved) | `200` |
| `POST /sessions` | Start a session (`en`, `hi`, `mixed`) | `201`, `422` |
| `POST /sessions/{id}/text` | Store basic deterministic extracted facts as `status='proposed'` | `200`, `404`, `422` |
| `PATCH /sessions/{id}/facts` | Confirm or edit facts; returns session to `EVALUATE` & logs audit | `200`, `404`, `422` |
| `POST /sessions/{id}/evaluate` | Deterministic evaluation + FTS5 sources + before/after diff | `200`, `404` |
| `DELETE /sessions/{id}` | Cascade delete session and all associated rows | `204`, `404` |

Pathway enum: `REGISTRATION`, `STATE`, `CENTRAL`, `NEEDS_CLARIFICATION`, `ESCALATE`.
Requirement status enum: `applicable`, `conditional`, `inapplicable`, `unresolved`.

---

## 5. Rule Mapping (`backend/app/rules/fssai.yaml` vs. `data/rules_sheet.csv`)

| rule_id | CSV Status | Source ID | Effective From | YAML Role / Outcome |
|---|---|---|---|---|
| `RULE-001` | `VERIFIED` | `SRC-003` | `2026-04-01` | `pathway`: `annual_turnover_inr <= 15000000` → `REGISTRATION` |
| `RULE-002` | `VERIFIED` | `SRC-003` | `2026-04-01` | `pathway`: `15000000 < annual_turnover_inr <= 500000000` → `STATE` |
| `RULE-003` | `VERIFIED` | `SRC-003` | `2026-04-01` | `pathway`: `annual_turnover_inr > 500000000` → `CENTRAL` |
| `RULE-004` | `VERIFIED` | `SRC-002` | `2026-03-11` | `note`: `PERPETUAL_VALIDITY_NOTE` |
| `RULE-010` | `VERIFIED` | `SRC-002` | `2026-03-11` | `scope_guard`: Street Vendors Act 2014 deemed registration → `ESCALATE` |
| `RULE-012` | `VERIFIED` | `SRC-001` | `2011-08-05` | `checklist`: Official 18-item Form B checklist (10 `applicable`, 8 `conditional`) |
| `RULE-014` | `VERIFIED` | `SRC-003` | `2011-08-05` (until `2026-03-31`) | `historical_marker`: Superseded legacy ₹12L/₹20Cr limits |

**Excluded from YAML (handled strictly as safe `ESCALATE`/`NEEDS_CLARIFICATION`/`unresolved` guards in `engine.py`):**
`RULE-005`–`RULE-007` (`UQ-003` capacity conflict), `RULE-008` (`UQ-005`/`UQ-006` EOU/importer/novel/e-commerce), `RULE-009` (`UQ-007` multi-state), `RULE-011` (`UQ-010` Form A extra uploads), `RULE-013` (`UQ-011` non-food).

---

## 6. Actual Test Results & Commands Executed

1. `python -m pytest backend/tests -v` (first run: 20 passed, 1 failed — `test_no_eval_used_in_engine` matched the docstring `"without eval()"`). Upgraded test to inspect Python AST `Call` nodes (`eval` / `exec`).
2. `python -m pytest backend/tests -v` (final run):
   ```text
   ======================== 21 passed, 1 warning in 0.89s ========================
   ```
   - All **15 `VERIFIED` cases** pass (`CASE-001`–`CASE-012`, `CASE-014`, `CASE-022`, `CASE-025`).
   - All **10 `UNRESOLVED` cases** safely stop/escalate or flag unresolved requirements (`CASE-013`, `CASE-015`–`CASE-021`, `CASE-023`, `CASE-024`).
   - All **5 `HOLDOUT` cases** (`CASE-026`–`CASE-030`) excluded from rule tuning and tests.
   - `UQ-003` capacity conflict test confirms **both** `SRC-001` and `SRC-003` are cited.
   - Exact boundary tests (`15000000` vs `15000001`, `500000000` vs `500000001`) and determinism pass.
   - Existing Phase 1 health test (`test_health.py`) continues to pass.

---

## 7. Unresolved Limitations & Remaining Issues

- `UQ-003` (Schedule 1 capacity vs. March 2026 turnover order), `UQ-005` (e-commerce), `UQ-006` (EOU/importer/novel precedence), `UQ-007` (multi-state HO), `UQ-010` (Form A extra uploads, `SRC-006` 404), and `UQ-011` (FSS Act 2006 Section 3(1)(n) PDF) remain unresolved and route safely to `ESCALATE` / `NEEDS_CLARIFICATION` / `unresolved`.
- Text extractor in `routes.py` is intentionally minimal for Phase 2; full Hindi/code-mixed extraction, faster-whisper speech, and Tesseract OCR belong to Phase 4.
- `pytest` emits two deprecation warnings (`pytest-asyncio` unset loop scope, Starlette `TestClient` `BlockingPortal`).
- Two-person human review of Phase 0 PDFs remains pending.
- **Git commit hash:** recorded in the chat completion message immediately after creating commit `feat(phase-2): implement deterministic FSSAI rule engine` (not amended back into this file to preserve single clean commit history).

**Stopping here for explicit approval before Phase 3.**
