# NiyamSetu — Phase 4.1 Remediation Report: Extraction Review & Document Lifecycle

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Baseline Commit:** `8d43afa` (`feat(phase-4): implement speech and document extraction`)
- **Date:** 2026-12-27
- **Final Recommendation:** **APPROVED WITH CONDITIONS** (Tesseract OCR binary remains uninstalled in this environment; all implemented paths pass tests cleanly)
- **Scope:** Individual extraction review, backend confirmation enforcement, transactional document-delete reconciliation, provenance metadata, and scanned-PDF OCR fallback adapter. Zero rule-engine threshold changes; `UQ-003` unchanged; Phase 5 NOT started; no `git push`.

---

## 1. Findings Remediated

| Finding | Root Cause | Exact Correction |
|---|---|---|
| **H-01** (Individual extraction review) | Phase 4 showed an extraction preview without per-candidate review operations or review state persistence. | Added `review_status` (`pending | confirmed | rejected | unresolved`), `extraction_method`, `page_number`, `reviewed_at` columns with idempotent `ALTER TABLE` migration in `db.py`. Added `POST /sessions/{session_id}/extractions/{extraction_id}/review` (`confirm`, `reject`, `leave_unresolved`, optional edited `value`, explicit `resolve_conflict`) and `GET /sessions/{session_id}/facts`. Built individual candidate cards in `Intake.tsx` with editable draft input, Confirm, Reject, Leave unresolved, and conflict-resolution checkbox. |
| **H-02** (Document deletion reconciliation) | Deleting an uploaded document cascaded `extractions` but left dependent `proposed` or `conflicting` rows stale in `facts`. | Added transactional `delete_uploaded_document_and_reconcile()` in `db.py`: confirmed facts are **never** silently deleted (audit logs `fact_provenance_updated`); proposed/conflicting facts sourced exclusively from the deleted document are removed (`fact_removed_with_document`); multi-source facts recalculate remaining non-rejected evidence without auto-confirming (`fact_reconciled`). Frontend refreshes both `facts` and `extractions` after inline-confirmed removal. |
| **M-01** (Scanned-PDF OCR fallback) | Scanned/empty PDFs returned immediately without checking OCR language capabilities or rendering pages. | Added `get_tesseract_capabilities()`, `get_ocr_timeout_seconds()` (default 15s), and `_extract_scanned_pdf_ocr()` using `pypdfium2` page rendering + `pytesseract` (bounded to `DEFAULT_MAX_PDF_PAGES=20`). Honestly returns `ocr_unavailable` when Tesseract is absent. |

---

## 2. Backend Enforcement & Security

- Session ownership and candidate ID ownership verified (`404` on invalid ID or cross-session access).
- Target `fact_key` validated against `ALLOWED_FACT_KEYS` (`422` otherwise) and non-negative numeric checks enforced.
- Confirming a conflicting or different already-confirmed fact returns **`409 Conflict`** unless `resolve_conflict=true`.
- Every review, reconciliation, and deletion event is recorded in `audit`.
- No internal storage keys or filesystem paths are exposed.

---

## 3. Files Changed

- `backend/app/models.py` — Extended `ExtractedCandidateFact`; added `ExtractionReviewRequest` & `ExtractionReviewResponse`.
- `backend/app/db.py` — Schema + idempotent migration for `extractions`; added `get_extraction`, `update_extraction_review`, `delete_uploaded_document_and_reconcile`.
- `backend/app/ocr.py` — Added `get_tesseract_capabilities`, `get_ocr_timeout_seconds`, `_extract_scanned_pdf_ocr`.
- `backend/app/routes.py` — Added `GET /sessions/{id}/facts` and `POST /sessions/{id}/extractions/{extraction_id}/review`; wired reconciliation into `DELETE /sessions/{id}/documents/{document_id}`.
- `backend/tests/test_phase4_1.py` — New tests for individual review, cross-session rejection, `409` conflict guard, delete reconciliation, and scanned-PDF OCR capability detection.
- `frontend/src/api/client.ts` — Added `listFacts`, `listExtractions`, `reviewExtraction`, and updated `ExtractedCandidateFact`.
- `frontend/src/pages/Intake.tsx` — Individual candidate review cards, conflict checkbox, inline document-remove confirmation.
- `frontend/src/App.tsx` — Wired `handleReviewExtraction` and post-delete refresh of `facts` + `extractions`.
- `frontend/src/App.test.tsx` — Added end-to-end individual candidate edit/confirm, conflict checkbox, and doc remove confirmation test.
- `docs/PHASE_4_1_REMEDIATION_REPORT.md` — This report.

No new dependencies were installed. Pre-existing untracked `docs/PHASE_3_INDEPENDENT_VERIFICATION_REPORT.md` was preserved untouched.

---

## 4. Exact Test Results & OCR Verification

- **OCR environment check:** `tesseract: None` (Tesseract binary is **not** installed here; scanned PDFs and images honestly return `ocr_unavailable`).
- **Backend (`python -m pytest backend/tests -v`):** **`32 passed, 1 warning in 3.43s`**
  - *(First run had 1 failure in `test_scanned_pdf_and_tesseract_capability_detection`: blank `reportlab` canvas lacked `showPage()`, producing a 0-page PDF. Fixed helper to emit a valid 1-page blank PDF and re-ran cleanly.)*
- **Frontend (`vitest`):** **`Test Files 1 passed (1)`, `Tests 8 passed (8)`** (`1224ms` tests, `20.72s` total).
- **TypeScript (`tsc --noEmit`):** **exit code `0`** (0 errors).
- **Vite build (`vite build`):** **built in `2.38s`** (`dist/index.html` `1.49 kB`, CSS `19.39 kB`, JS `199.64 kB`).

---

## 5. Remaining Risks & Limitations

- Live OCR execution on scanned PDFs/images requires installing Tesseract (`eng` + `hin`) and `pytesseract` on the demo laptop.
- `faster-whisper` server-side audio transcription remains unimplemented (browser-native Web Speech API used).
- Visual browser screenshots (`1440px`/`768px`/`360px`) not captured in this environment (no Playwright installed).
- **Git commit hash:** Recorded in the chat completion message immediately after creating commit `fix(phase-4.1): enforce extraction review and document provenance`.

**Stopping here for Arnav Sharma's explicit review and approval before Phase 5.**
