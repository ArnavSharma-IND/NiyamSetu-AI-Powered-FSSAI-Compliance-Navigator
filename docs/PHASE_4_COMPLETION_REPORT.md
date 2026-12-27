# NiyamSetu — Phase 4 Completion Report: Speech, Document Extraction & OCR

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Baseline Commit:** `5568295` (`fix(phase-3.2): enforce explicit dairy and meat capacity facts`)
- **Date:** 2026-12-27
- **Status:** Implemented, tested, built cleanly. **Rule engine untouched; `UQ-003` unchanged; zero paid APIs; Phase 5 NOT started; no `git push`.**

---

## 1. Capability Matrix (Honest Status)

| Capability | Status | Details |
|---|---|---|
| Browser Web Speech API voice panel (`Intake.tsx`) | **Implemented & environment-dependent** | Detects `SpeechRecognition` / `webkitSpeechRecognition`, handles permission denial, keeps transcript editable, shows clear unsupported-browser fallback. |
| Local PDF embedded-text extraction (`ocr.py` + `pypdfium2`) | **Implemented & tested** | Tested end-to-end with real PDF generated via `reportlab`. Validates `%PDF-` signature, max 20 pages, corrupt/empty PDFs. |
| Local image OCR (`ocr.py` + Tesseract) | **Implemented, environment-dependent** | `tesseract` binary and `pytesseract` are **NOT installed** in this environment. Returns honest `status="ocr_unavailable"` with manual-entry guidance; does **not** claim offline image OCR works here. |
| Structured deterministic fact extractor (`extract.py`) | **Implemented & tested** | English/Hindi keywords (`करोड़`, `लाख`, `crore`, `lakh`), turnover ranges flagged ambiguous (`value=None`), `kg/day`→`MT/day`, dairy/meat/EOU/importer/multi-state/e-commerce hints with evidence snippets & confidence. |
| Backend confirmation gate (`_persist_candidates_safely`) | **Implemented & tested** | Extracted facts are always `proposed` (or `conflicting` if disagreeing with another doc or a `confirmed` fact). Never auto-confirms, never overwrites `confirmed` silently, never auto-evaluates. |
| Document upload, isolation, dedup, deletion APIs | **Implemented & tested** | `POST/GET/DELETE /sessions/{id}/documents`, `POST .../process`, `GET /sessions/{id}/extractions`. Magic-byte check, configurable 5 MB limit, SHA-256 dedup, sanitized filenames, UUID storage keys never exposed. |
| Server-side `faster-whisper` audio endpoint | **Not implemented** | `faster-whisper` is not installed in this environment; browser-native Web Speech API used instead to avoid heavy/unverified dependencies. |

---

## 2. Files Created & Modified

### Created
- `backend/app/extract.py`
- `backend/app/ocr.py`
- `backend/tests/test_phase4.py`
- `docs/PHASE_4_COMPLETION_REPORT.md`

### Modified
- `backend/app/models.py` — Added `ExtractedCandidateFact`, `UploadedDocumentResponse`, `DocumentProcessResponse`, optional `origin` on `TextInputRequest`, `extracted_facts` on `TextInputResponse`.
- `backend/app/db.py` — Added `uploaded_documents` and `extractions` tables (foreign keys + cascade delete + indexes) and parameterized CRUD helpers.
- `backend/app/routes.py` — Added Phase 4 document/extraction endpoints, upgraded `/text` to use `extract.py`, enforced safe conflict persistence and session-delete file cleanup.
- `backend/requirements.txt` — Pinned `pypdfium2==5.15.2` and `python-multipart==0.0.22` (both already installed).
- `frontend/src/api/client.ts` — Added typed `uploadDocument`, `listDocuments`, `processDocument`, `deleteDocument`, and optional `origin` on `submitText`.
- `frontend/src/pages/Intake.tsx` — Added Voice Input panel, Document Upload panel, OCR text preview, and Extracted Candidate Facts preview with evidence & ambiguity notes.
- `frontend/src/App.tsx` — Wired document upload/process/delete handlers and extraction state into Intake and session reset.
- `frontend/src/App.test.tsx` — Added voice unsupported-browser fallback test (`7/7` passing).

Unchanged: `backend/app/engine.py`, `backend/app/rules/fssai.yaml`, `data/`, `Landing.tsx`, `Confirm.tsx`, `Result.tsx`, `Checklist.tsx`.

---

## 3. Security & Privacy Controls

- Validates both MIME type **and** magic bytes (`%PDF-`, PNG, JPEG).
- Enforces configurable `MAX_UPLOAD_BYTES` (default `5 MB`) and rejects empty (`400`), oversized (`413`), unsupported/spoofed (`415`), and duplicate SHA-256 (`409`) uploads.
- Sanitizes filenames, stores files under UUID keys outside frontend public assets (`UPLOAD_DIR`), never leaks filesystem paths, enforces strict session ownership, and deletes stored files on document or session deletion.
- Treated as untrusted input: never executed, never sent to third-party services, no Aadhaar/PAN collection.

---

## 4. Test & Build Results (Verified)

- **Backend (`python -m pytest backend/tests -v`):** **`29 passed, 1 warning in 2.66s`**
  - Covers valid PDF upload/extraction, ambiguous ranged turnover, conflicting documents, confirmed-fact protection, session isolation, dedup, corrupt PDF, empty/oversized/spoofed/unsupported uploads, honest image `ocr_unavailable`, plus all 25 Phase 2/3.2 regression tests.
- **Frontend (`vitest`):** **`Test Files 1 passed (1)`, `Tests 7 passed (7)`** (`776ms` tests, `19.00s` total).
- **TypeScript (`tsc --noEmit`):** **exit code `0`** (0 errors).
- **Vite build (`vite build`):** **built in `2.16s`** (`dist/index.html` `1.49 kB`, CSS `18.94 kB`, JS `196.40 kB`).

---

## 5. Remaining Limitations & Risks

- **Tesseract OCR not installed** in this environment (`tesseract_bin: None`, `pytesseract: False`), so scanned PDFs and images return `ocr_unavailable`. Install Tesseract (`eng` + `hin`) on the demo laptop to enable live OCR.
- **Web Speech API** support varies by browser (works best in Chrome/Edge; Firefox/jsdom show typed fallback).
- **`faster-whisper`** offline audio model is not bundled in this commit.
- **`backend/uploads/`** should stay ignored / cleaned in demo resets (added outside `frontend/public/`).
- **Git commit hash:** Recorded in the chat completion message immediately after creating commit `feat(phase-4): implement speech and document extraction`.

**Stopping here for Arnav Sharma's explicit review and approval before Phase 5.**
