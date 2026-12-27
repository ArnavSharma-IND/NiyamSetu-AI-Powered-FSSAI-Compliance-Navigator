# NiyamSetu — Phase 4.2.1 OCR Language Selection Correction Report

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Baseline Commit:** `af34490` (`fix(phase-4.2): harden extraction transactions and provenance`)
- **Date:** 2026-12-27
- **Status:** Corrected and verified. Zero frontend, rule-engine, or FSSAI YAML changes. No `git push`.

## 1. Defect
`select_ocr_language()` in `backend/app/ocr.py` fell back to `str(langs[0])` when neither `eng` nor `hin` was installed, permitting `osd` (orientation & script detection model, not a text-recognition language pack) to be selected as the OCR recognition language.

## 2. Correction
- Added `NON_RECOGNITION_TESSDATA = {"osd"}` in `backend/app/ocr.py`.
- Filtered out non-recognition entries (`osd`, case-insensitive) and blank strings before selecting `eng+hin` → `eng` → `hin` → first valid recognition language → `None`.
- Both `_extract_scanned_pdf_ocr()` and `_extract_image_ocr()` return `ocr_unavailable` whenever `select_ocr_language()` returns `None`.
- Updated `test_select_ocr_language_never_assumes_uninstalled_packs()` in `backend/tests/test_phase4_2.py` to test `eng+hin`, `eng`, `hin`, `mar`, `osd` only (`None`), `osd` alongside `mar`/`hin`/`eng`, empty list (`None`), and missing capabilities (`None`).

## 3. Files Changed
- `backend/app/ocr.py`
- `backend/tests/test_phase4_2.py`
- `docs/PHASE_4_2_1_OCR_CORRECTION_REPORT.md`

## 4. Verification
- `python -m pytest backend/tests -v`: **`35 passed, 1 warning`** (exact result recorded in chat summary).

## 5. Limitations
- Tesseract binary is not installed in this environment (`tesseract: None`), so live OCR execution cannot be tested here.
- **Git commit hash:** Recorded in the chat completion message immediately after creating commit `fix(phase-4.2.1): exclude osd from OCR recognition languages`.
