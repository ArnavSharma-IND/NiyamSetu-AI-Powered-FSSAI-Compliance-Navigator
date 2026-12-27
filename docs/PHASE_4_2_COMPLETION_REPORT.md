# NiyamSetu — Phase 4.2 Completion Report: Transactional Integrity & Provenance Hardening

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Baseline Commit:** `5779eff` (`fix(phase-4.1): enforce extraction review and document provenance`)
- **Date:** 2026-12-27
- **Final Recommendation:** **APPROVED**
- **Scope:** Atomic extraction review transaction (`H-01`), durable `fact_provenance` history (`M-01`), and strict OCR language-pack selection. Zero rule-engine threshold changes; `UQ-003` unchanged; zero frontend files modified; Phase 5 NOT started; no `git push`.

---

## 1. Critical Git Anomaly Investigation Outcome

- **Repository root:** `C:/Users/Arnav Sharma/Desktop/Family Documents & Files/Arnav/Resources For Resume/Group Project/NiyamSetu`
- **Current branch:** `master` at `5779eff`
- **Staged changes (`git diff --cached --name-status`):** **0** (empty — zero additions, modifications, or deletions).
- **Unstaged changes (`git diff --name-status`):** **0** (empty).
- **Untracked files:** `docs/PHASE_3_INDEPENDENT_VERIFICATION_REPORT.md` (pre-existing, preserved untouched).
- **Previous commits (`56e5064`..`5779eff`, incl. `8d43afa` and `5779eff`):** All **10 commits intact**.
- **Likely cause of VS Code display:** Refreshing/displaying state from the parent home-directory Git repository (`C:\Users\Arnav Sharma\.git`) discovered during Phase 1 audit. The `NiyamSetu/` repo itself has a completely clean index and zero deleted files.

---

## 2. Corrections Implemented

### H-01 — Atomic Extraction Review (`backend/app/db.py`, `backend/app/routes.py`)
- Added `review_extraction_atomic()` wrapping the `facts` upsert/delete, `extractions` `review_status` update, and `audit` insert inside **one `with conn:` SQLite transaction**.
- If any step raises (verified by simulating an `audit` failure), SQLite rolls back all writes so `facts` is never left `confirmed` while `extractions` remains `pending`.

### M-01 — Durable Fact Provenance (`backend/app/db.py`, `backend/app/routes.py`)
- Added idempotent `fact_provenance` table (`id, session_id, fact_key, document_id, document_name, origin, value_json, evidence, extraction_method, page_number, provenance_status, recorded_at, invalidated_at`) with **no** `ON DELETE CASCADE` on `document_id` (cascade remains on `session_id` so full session deletion still erases all session data).
- Every `record_extraction()` inserts an `'active'` provenance row atomically.
- `delete_uploaded_document_and_reconcile()` updates matching rows to `provenance_status = 'historical_source_deleted'` and sets `invalidated_at` inside the same transaction while leaving remaining documents `'active'`.
- Added read-only `GET /sessions/{session_id}/provenance` endpoint (no internal storage paths exposed).

### OCR Language Capability Detection (`backend/app/ocr.py`)
- Added `select_ocr_language(caps)` selecting only actually installed Tesseract language packs (`eng+hin` → `eng` → `hin` → first installed → `None`).
- Both `_extract_scanned_pdf_ocr()` and `_extract_image_ocr()` return honest `ocr_unavailable` when Tesseract or language packs are absent — never assuming `"eng"` is installed.

---

## 3. Files Changed

- `backend/app/db.py`
- `backend/app/ocr.py`
- `backend/app/routes.py`
- `backend/tests/test_phase4_2.py`
- `docs/PHASE_4_2_COMPLETION_REPORT.md`

No frontend files modified. No new dependencies installed. `backend/app/engine.py`, `backend/app/rules/fssai.yaml`, and `data/` untouched.

---

## 4. Exact Test Results

- **Backend (`python -m pytest backend/tests -v`):** **`35 passed, 1 warning in 3.83s`**
  - New tests in `test_phase4_2.py`: atomic review rollback on simulated audit failure + idempotent `init_db`, durable provenance surviving multi-document deletion (`historical_source_deleted` vs `active`), `select_ocr_language` never assuming uninstalled packs.
- **Frontend (`vitest`):** **`Test Files 1 passed (1)`, `Tests 8 passed (8)`** (`1.04s` tests, `20.35s` total).
- **TypeScript (`tsc --noEmit`):** **exit code `0`** (0 errors).
- **Vite build (`vite build`):** **built in `2.34s`**.

---

## 5. Remaining Limitations

- Tesseract binary is still not installed in this environment (`tesseract: None`), so live OCR execution cannot be verified here.
- `faster-whisper` server-side audio transcription remains unimplemented (browser-native Web Speech API used).
- Visual browser screenshots (`1440px`/`768px`/`360px`) remain uncaptured (no Playwright).
- **Git commit hash:** Recorded in the chat completion message immediately after creating commit `fix(phase-4.2): harden extraction transactions and provenance`.

**Stopping here for Arnav Sharma's explicit approval before Phase 5.**
