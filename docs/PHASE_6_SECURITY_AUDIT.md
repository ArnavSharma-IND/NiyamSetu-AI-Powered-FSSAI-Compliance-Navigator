# NiyamSetu — Phase 6 Security & Reliability Audit

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Baseline Commit:** `69f514b` (`feat(phase-5): implement readiness guidance and preparation workflow`)
- **Date:** 2026-12-27
- **Methodology:** Source-level review of `backend/`, `frontend/`, `.gitignore`, Dockerfiles, `ruff` static analysis, and `npm audit --json`.

## Findings Summary

| ID | Severity | Area | Finding & Evidence | Remediation / Status |
|---|---|---|---|---|
| **S-01** | **HIGH** | `.gitignore` | `backend/uploads/` and `uploads/` were not listed in `.gitignore`, risking accidental commit of uploaded documents. | **Fixed in Phase 6** (added both entries to `.gitignore`). |
| **S-02** | **HIGH** | `backend/app/main.py` | Missing HTTP security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`). | **Fixed in Phase 6** via HTTP middleware. |
| **S-03** | **HIGH** | `backend/app/main.py` | No global FastAPI exception handler; unhandled errors could emit default plain-text/trace responses. | **Fixed in Phase 6** — logs exception type only and returns sanitized JSON `500`. |
| **S-04** | **MEDIUM** | `backend/app/db.py` | `sqlite3.connect` lacked explicit `timeout=5.0` and `PRAGMA busy_timeout = 5000;` for concurrent access resilience. | **Fixed in Phase 6**. |
| **S-05** | **MEDIUM** | `frontend/src/App.tsx` | Delete confirmation modal (`role="dialog"`) did not dismiss on `Escape` key (`L-01` from Phase 3 audit). | **Fixed in Phase 6** via `keydown` listener respecting `isBusy`. |
| **S-06** | **MEDIUM** | `frontend/package.json` (`npm audit`) | 7 dev-dependency vulnerabilities (0 production): `vite` 6.2.0 (critical → `6.4.6`), `vitest` 3.0.9 (critical → `3.2.7`, fixes `tinypool` & `@vitest/mocker`), `postcss` 8.5.3 (high → `8.5.35`), `jsdom` 26.0.0 (high via `parse5` → major `29.1.1`). | **Deferred** — zero production runtime impact; avoid blind upgrades without dedicated compatibility pass. |
| **S-07** | **LOW** | `backend/` (`ruff`) | 40 style/lint findings (primarily `I001` import sorting, unused `typing.Any`, `UP035`/`UP017`, `BLE001` broad catches in `ocr.py` which intentionally isolate arbitrary PDF/OCR failures). | **Deferred** — cosmetic/refactor scope outside targeted hardening. |
| **S-08** | **LOW** | Dockerfiles | `backend/Dockerfile` runs as root; `frontend/Dockerfile` uses `npm install` instead of `npm ci`. | **Deferred** — address in Phase 9 deployment polish. |
| **S-09** | **INFO** | Architecture | No user authentication layer (acceptable for localhost-only demo; required before any public hosting). | **Documented**. |

## Verified Clean Areas
- Parameterized SQL throughout `backend/app/db.py` and `backend/app/retrieval.py` (FTS5 queries quote individual tokens).
- Magic-byte signature verification + 5 MB size cap + SHA-256 dedup + sanitized filenames + UUID storage keys never exposed.
- Zero `eval()`/`exec()` in `backend/app/engine.py` (AST-verified).
- No hardcoded secrets or paid API keys in repository.
- CORS restricted to explicit localhost origins (`allow_credentials=False`).
- Docker Compose binds both services strictly to `127.0.0.1`.
