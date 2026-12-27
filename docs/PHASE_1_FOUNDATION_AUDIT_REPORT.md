# NiyamSetu — Phase 1 Foundation Audit & Phase 0 Readiness Assessment

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III: AI for Every Business)
- **Team:** Arnav Sharma (Technical Lead & Solution Architect), Sourasish Karak (Market Research & Strategy Lead)
- **Audit date:** 2026-12-27
- **Scope:** Source-level audit of Phase 1 foundation + Phase 0 readiness assessment (no Phase 2 work started)
- **Pitch deck:** `NiyamSetu_FSSAI_Pitch_Deck.pptx` left untouched

---

## 1. Executive Summary

The Phase 1 foundation skeleton is clean, well-scoped, free of fabricated regulatory rules, and passes backend (`pytest`), frontend (`vitest`), TypeScript (`tsc --noEmit`), and Vite production build checks. `docker compose config` validates cleanly under Docker Compose v5.8.1.

However, this audit identified **three major operational/security items** and **several minor hardening items** before Phase 2 should begin:

1. **No project-level `.git` repository:** `git status` inside `NiyamSetu/` walks up to a parent repository at `C:\Users\Arnav Sharma\.git`.
2. **Docker runtime unverified:** Docker Desktop daemon (`dockerDesktopLinuxEngine`) is not running, so `docker compose up --build` could not be executed.
3. **7 npm dev-dependency vulnerabilities (0 production):** `vite`, `vitest`, and `postcss` have non-breaking patches; `jsdom` (via `parse5`) requires a major version bump. One minimal Phase 1 hardening fix was applied in this audit (`frontend/vite.config.ts`: `server.host` changed from `"0.0.0.0"` to `"127.0.0.1"`).

**Workflow deviation recorded:** The initial plan expected an implementation-plan handover assessment before execution. Instead, Phase 1 was executed immediately. All working Phase 1 files were preserved; only the single `server.host` hardening edit was applied during this audit.

**Phase 0 status:** `data/sources/`, `data/rules_sheet.csv`, and `data/cases.csv` do **not** exist yet. Phase 0 (human-verified official FSSAI research) is pending.

**Final Recommendation:** **APPROVED WITH CONDITIONS** (see Section 13).

---

## 2. Actual Repository Structure Inspected

Excluded from listing: `node_modules/`, `dist/`, `__pycache__/`, `.pytest_cache/`.

```text
NiyamSetu/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── NiyamSetu_FSSAI_Pitch_Deck.pptx   (untouched, not modified)
├── README.md
├── docs/
│   └── PROJECT_RULES.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── __init__.py
│   │   └── main.py
│   └── tests/
│       ├── __init__.py
│       └── test_health.py
└── frontend/
    ├── Dockerfile
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── postcss.config.js
    ├── tailwind.config.js
    ├── tsconfig.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── App.test.tsx
        ├── index.css
        ├── main.tsx
        ├── vite-env.d.ts
        └── test/
            └── setup.ts
```

**Structure assessment:**
- Naming and separation (`backend/`, `frontend/`, `docs/`) are consistent and ready to scale for `data/`, `e2e/`, and `scripts/` in later phases.
- **Missing (expected pending Phase 0):** `data/sources/`, `data/rules_sheet.csv`, `data/cases.csv`.
- **Missing (operational gap):** `.git/` at project root (`Test-Path .git` returned `False`; git resolves to `C:\Users\Arnav Sharma\.git`).

---

## 3. Backend Audit

Files inspected: `backend/app/main.py`, `backend/requirements.txt`, `backend/tests/test_health.py`, `backend/Dockerfile`.

- **Entrypoint (`backend/app/main.py`):** Minimal FastAPI app (`APP_VERSION = "0.1.0"`), clear metadata description stating no government submission. Clean and Python 3.13 compatible (`dict[str, str]`).
- **Health endpoint:** `GET /health` returns HTTP 200 with `{"status": "ok", "service": "niyamsetu-api", "version": "0.1.0"}`.
- **CORS configuration:** Reads `CORS_ORIGINS` env var with default `http://localhost:5173,http://127.0.0.1:5173`; `allow_credentials=False`; explicit method list (`GET, POST, PATCH, DELETE, OPTIONS`) and header list (`Content-Type`). No wildcard `*` origins.
- **Requirements (`backend/requirements.txt`):** All 6 top-level packages pinned (`fastapi==0.115.6`, `uvicorn==0.34.0`, `pydantic==2.12.5`, `python-dotenv==1.2.4`, `pytest==8.3.4`, `httpx==0.28.1`). Note: `python-dotenv` is not imported yet in Phase 1 (harmless, intended for later env loading), and transitive dependencies are not locked.
- **Tests (`backend/tests/test_health.py`):** Clean `TestClient` smoke test covering status 200 and exact JSON body.
- **Error handling / config:** Appropriate for Phase 1. Phase 2 will need structured error handling (422/404/validation) and explicit config loading.
- **Python 3.13 compatibility:** **Verified** — `pytest` ran and passed on Python 3.13.3 (with deprecation warnings from `pytest-asyncio` and Starlette `TestClient`).

---

## 4. Frontend Audit

Files inspected: `frontend/package.json`, `frontend/tsconfig.json`, `frontend/vite.config.ts`, `frontend/src/App.tsx`, `frontend/src/App.test.tsx`, `frontend/Dockerfile`.

- **React & structure:** React 18.3.1 functional component with `AbortController` cleanup on unmount, clean discriminated union state (`loading | ok | error`), accessible `role="status"` and `aria-live="polite"`.
- **Disclaimer:** Displays `"Readiness guidance only, not an approval. Nothing is submitted to any government portal."`
- **API health integration:** Reads `import.meta.env.VITE_API_BASE_URL` with fallback `http://localhost:8000`. Checks `res.ok`, parses JSON, handles network/HTTP failures gracefully.
- **TypeScript (`tsconfig.json`):** `strict: true`, `noUnusedLocals: true`, `noUnusedParameters: true`, `noFallthroughCasesInSwitch: true`. Minor note: `types` includes `vitest/globals` and `@testing-library/jest-dom` for all of `src/`.
- **Vite (`vite.config.ts`):** Proxies `/api` to `http://localhost:8000`. **Defect fixed:** `server.host` was `"0.0.0.0"` and was changed to `"127.0.0.1"` during this audit so local dev stays localhost-bound.
- **Tailwind / PostCSS:** Tailwind 3.4.17 configured properly; production CSS bundle generated cleanly.
- **Tests (`App.test.tsx`):** 2 tests pass (loading -> healthy state, and error state on fetch rejection).
- **Package scripts & lockfile:** `package-lock.json` exists and matches `package.json`. Minor Windows environment issue: workspace path contains `&` (`Family Documents & Files`), which breaks npm's `.cmd` shims (`npm test` / `npm run build`). Direct invocation via `node node_modules/...` works cleanly.
- **Build:** **Verified** — `tsc --noEmit` and `vite build` both succeeded with exit code 0.

---

## 5. Docker and Environment Audit

Files inspected: `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.env.example`, `.gitignore`.

- **Port bindings:** Both services bind strictly to `127.0.0.1` (`127.0.0.1:8000:8000` and `127.0.0.1:5173:5173`). Good for local demo security.
- **Build contexts:** `./backend` and `./frontend` are clean and minimal.
- **Health checks:** Backend defines a Python `urllib.request.urlopen` healthcheck on `http://127.0.0.1:8000/health`; frontend uses `depends_on: backend: condition: service_healthy`.
- **Environment variables:** `.env.example` contains only non-secret localhost URLs (`CORS_ORIGINS`, `VITE_API_BASE_URL`). `env_file` has `required: false` so Compose works even before copying `.env.example`.
- **Dockerfile observations (minor):**
  - `backend/Dockerfile` runs as root (no non-root user).
  - `frontend/Dockerfile` uses `npm install` rather than `npm ci`, and runs the Vite dev server (expected for Phase 1; final deployment should evaluate static build serving).
  - `frontend/Dockerfile` passes `--host 0.0.0.0` in `CMD`, which is needed inside the container for Docker host port-forwarding (`127.0.0.1:5173:5173`).
- **Validation result:**
  - `docker compose config`: **VERIFIED PASS** (exit code 0, Docker Compose v5.8.1).
  - `docker compose up --build`: **NOT RUN / BLOCKED** — Docker daemon is not running (`npipe:////./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.`).

---

## 6. Dependency and Security Audit

### npm Audit (7 vulnerabilities: 0 prod, 7 dev — 1 moderate, 3 high, 3 critical)

Source: `npm --prefix frontend audit --json` (297 total packages: 4 prod, 292 dev).

| Package | Severity | Direct / Transitive | Key Advisory / Issue | Remediation | Breaking Change? |
|---|---|---|---|---|---|
| `vite` (6.2.0) | **Critical** | Direct (dev) | Network-exposed dev server RCE (`GHSA-p4f5-76q4-ffq7`), Windows `launch-editor` & `fs.deny` bypasses (`GHSA-587h-7wmj-h5pm`, `GHSA-p9ff-h696-f583`, etc.) | Upgrade `vite` to `6.4.6` | No (`isSemVerMajor: false`) |
| `vitest` (3.0.9) | **Critical** | Direct (dev) | UI server arbitrary file read/exec (`GHSA-5xrq-8626-4rwp`) + via `@vitest/mocker` & `tinypool` | Upgrade `vitest` to `3.2.7` | No (`isSemVerMajor: false`) |
| `tinypool` | **Critical** | Transitive (via `vitest`) | Prototype pollution gadget to RCE (`GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`) | Fixed by `vitest@3.2.7` | No (`isSemVerMajor: false`) |
| `@vitest/mocker` | **Moderate** | Transitive (via `vitest`) | Path traversal / mock code injection (`GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`) | Fixed by `vitest@3.2.7` | No (`isSemVerMajor: false`) |
| `postcss` (8.5.3) | **High** | Direct (dev) | Path traversal in `sourceMappingURL` (`GHSA-6g55-p6wh-862q`, `GHSA-r28c-9q8g-f849`), CSS stringify XSS (`GHSA-qx2v-qp2m-jg93`) | Upgrade `postcss` to `8.5.35` | No (`isSemVerMajor: false`) |
| `jsdom` (26.0.0) | **High** | Direct (dev) | Via `parse5` | Upgrade `jsdom` to `29.1.1` | **Yes** (`isSemVerMajor: true`) |
| `parse5` | **High** | Transitive (via `jsdom`) | DoS via incorrect low-surrogate pairing (`GHSA-wp8c-jm64-5g84`) | Fixed by `jsdom@29.1.1` | **Yes** (requires `jsdom` major bump) |

No packages were upgraded automatically during this audit, per the correction policy.

### Secrets, Rules, and Configuration Check
- **Exposed secrets:** None found. `.env.example` holds only localhost defaults; `.gitignore` ignores `.env`, `.env.local`, `*.db`, `*.sqlite*`.
- **`docs/PROJECT_RULES.md` verification:** All 8 required rules are present and explicit:
  1. No fabricated regulatory rules (`data/` only; return `unresolved` if absent)
  2. No paid API dependencies
  3. Synthetic data only (no Aadhaar/PAN)
  4. Only confirmed facts reach the rule engine
  5. Only deterministic rules decide (speech/OCR/LLM may only propose or rephrase)
  6. No government submissions, approval claims, or legal advice
  7. Strict phase-by-phase execution & scoped changes
  8. Honest completion reporting + phase review gate

---

## 7. Actual Commands Executed

1. `Get-ChildItem -Recurse -Force` (excluding `node_modules`, `dist`, `__pycache__`, `.pytest_cache`, `.git`) — verified actual file tree.
2. `Test-Path .git; Test-Path data; git status 2>&1` — verified `.git` is `False`, `data` is `False`, and `git status` walked up to `C:\Users\Arnav Sharma\.git`.
3. `npm --prefix frontend audit --json` — initially blocked (403) inside sandbox; re-run outside sandbox, returned full JSON (7 dev vulnerabilities).
4. `docker compose version; docker info --format "{{.ServerVersion}}"; docker compose config` — outside sandbox, confirmed Compose v5.8.1 and valid YAML; daemon not running.
5. `python -m pytest backend/tests` — re-run after audit edit, passed.
6. `Set-Location frontend; node node_modules/vitest/vitest.mjs run; if ($LASTEXITCODE -eq 0) { node node_modules/typescript/bin/tsc --noEmit }; if ($LASTEXITCODE -eq 0) { node node_modules/vite/bin/vite.js build }` — re-run after `frontend/vite.config.ts` fix, passed.

---

## 8. Actual Test Results

- **Verified PASS — Backend (`pytest`):** `1 passed, 1 warning in 0.44s` (`backend/tests/test_health.py::test_health_returns_ok`). (Also emits `PytestDeprecationWarning` from `pytest_asyncio` unset loop scope.)
- **Verified PASS — Frontend (`vitest`):** `Test Files 1 passed (1)`, `Tests 2 passed (2)` (`src/App.test.tsx`, 31ms test time, 16.40s total).
- **Verified PASS — TypeScript (`tsc --noEmit`):** exit code 0 (0 errors).
- **Verified PASS — Vite production build:** `dist/index.html` (0.47 kB), `dist/assets/index-C3oA7u2w.css` (6.85 kB), `dist/assets/index-K81Fj2xe.js` (145.44 kB), built in 1.14s.
- **Verified PASS — Compose YAML validation (`docker compose config`):** exit code 0.
- **NOT RUN (Blocked) — Docker runtime (`docker compose up --build`):** Docker Desktop daemon not running.

---

## 9. Defects Identified and Corrections Made

| # | Severity | Defect | Impact | Action Taken / Proposed |
|---|---|---|---|---|
| 1 | **Major** | No project-level `.git` repository (`git status` hits parent home repo) | Risk of committing unrelated files or losing NiyamSetu history | **Not modified** (needs user decision: run `git init` in `NiyamSetu/`) |
| 2 | **Major** | Docker daemon not running | `docker compose up --build` cannot be verified | **Not modified** (start Docker Desktop and re-run) |
| 3 | **Major** | 3 critical + 3 high + 1 moderate npm dev-dependency vulnerabilities | Dev-server/test-runner exposure (0 prod impact) | **Not upgraded** (recommended targeted non-breaking upgrades: `vite@6.4.6`, `vitest@3.2.7`, `postcss@8.5.35`; evaluate `jsdom@29.1.1` separately) |
| 4 | **Minor** | `frontend/vite.config.ts` bound `server.host` to `"0.0.0.0"` | Exposes dev server beyond localhost (amplifies Vite `GHSA-p4f5-76q4-ffq7`) | **Fixed** — changed `server.host` to `"127.0.0.1"` (`frontend/Dockerfile` still passes `--host 0.0.0.0` explicitly for container networking). Re-verified via Vitest + `tsc` + `vite build`. |
| 5 | **Minor** | Windows path contains `&` (`Family Documents & Files`) | Breaks `npm test` / `npm run build` `.cmd` shims on Windows | **Documented** — run via `node node_modules/...` or move repo to a path without `&`. |
| 6 | **Minor** | `frontend/Dockerfile` uses `npm install` instead of `npm ci` | Less reproducible container builds | Defer to next Docker update once lockfile is committed. |
| 7 | **Minor** | `backend/Dockerfile` runs as root; `requirements.txt` lacks transitive lockfile | Minor hardening / reproducibility gap | Defer to hardening phase (Phase 7) or next Docker pass. |
| 8 | **Minor** | `frontend/tsconfig.json` includes `vitest/globals` globally for `src/` | Test globals visible in app source types | Defer to Phase 3 frontend refactor. |
| 9 | **Info** | `pytest` emits 2 deprecation warnings (`pytest-asyncio`, Starlette `TestClient`) | Log noise only | Defer; optionally add `pytest.ini` in Phase 2. |
| 10 | **Info** | Workflow deviation: Phase 1 executed before an initial handover assessment | Sequence diverged from original instruction | Recorded accurately here; existing Phase 1 work preserved. |

---

## 10. Remaining Blockers

1. **Phase 0 deliverables missing (`data/`):** Phase 2 cannot start until human-verified official sources, `data/rules_sheet.csv`, and `data/cases.csv` exist.
2. **Docker Desktop daemon offline:** Prevents verifying `docker compose up --build` and container healthcheck behavior.
3. **No local `.git` repository inside `NiyamSetu/`:** Prevents safe phase-by-phase commits until initialized.

---

## 11. Phase 0 Readiness Assessment

**Current status:** **PENDING — NOT STARTED.** `data/` does not exist in the workspace (`Test-Path data` returned `False`).

Per project rules, **no FSSAI thresholds, exceptions, or document requirements are assumed or populated here.** Specifically, the ₹1.5 crore / ₹50 crore figures and any capacity-based exceptions mentioned in the draft plan remain **unverified** until confirmed against primary official FSSAI documents.

### Proposed Phase 0 Human Research Checklist (for Arnav Sharma & Sourasish Karak)

- [ ] **Create directory layout:** `data/sources/`, `data/rules_sheet.csv`, `data/cases.csv`.
- [ ] **Collect official FSSAI regulations:** Food Safety and Standards (Licensing and Registration of Food Businesses) Regulations and applicable amendments — save PDFs/official copies in `data/sources/` with URLs and effective dates.
- [ ] **Collect official FSSAI orders/amendments:** Specifically locate and read the primary official order cited in the plan (13 March 2026, if confirmed on `fssai.gov.in`) rather than private compliance summaries.
- [ ] **Collect official FoSCoS eligibility matrix:** Verify Kind of Business (KoB), turnover bands, capacity triggers, and any exceptions directly from `foscos.fssai.gov.in`.
- [ ] **Collect official document checklists:** Record mandatory vs. conditional documents per tier directly from official FSSAI/FoSCoS sources.
- [ ] **Record provenance for every row in `data/rules_sheet.csv`:** rule ID, source ID, clause/section, official URL, effective date, condition, outcome, and mark unclear/conflicting text as `unresolved` (do not interpret).
- [ ] **Author 30 synthetic cases in `data/cases.csv`:** Cover all five mandatory scenarios (turnover change altering pathway, missing document, ambiguous condition, unmet requirement, human escalation) and flag 5 cases as holdout until Phase 8.
- [ ] **Independent two-person check:** Second team member verifies every row against the saved primary document in `data/sources/`.

---

## 12. Recommended Next Actions

1. Initialize a dedicated Git repository inside `NiyamSetu/` (`git init`) so Phase 1 can be committed cleanly without touching parent directory files.
2. Start Docker Desktop and run `docker compose up --build` to verify container startup and `http://localhost:8000/health` + `http://localhost:5173`.
3. Approve and apply the 3 non-breaking dev-dependency patches (`vite@6.4.6`, `vitest@3.2.7`, `postcss@8.5.35`), re-run Vitest + `tsc` + `vite build`, and decide separately on `jsdom@29.1.1`.
4. (Optional, Windows DX) Move the repo to a folder path without `&` so standard `npm test` / `npm run build` commands work directly.
5. Complete **Phase 0** human verification and populate `data/sources/`, `data/rules_sheet.csv`, and `data/cases.csv` before authorizing **Phase 2: Core backend**.

---

## 13. Final Recommendation

**APPROVED WITH CONDITIONS**

Phase 1's source code is clean, accurate, minimal, rule-compliant, and verified by passing backend, frontend, TypeScript, Vite build, and Compose config checks. Proceeding to **Phase 2** should wait until:
1. Phase 0 official `data/` deliverables are completed and human-verified,
2. Docker Compose startup is verified with Docker Desktop running,
3. A dedicated `.git` repository is initialized inside `NiyamSetu/`, and
4. The non-breaking `vite` / `vitest` / `postcss` dev-dependency patches are reviewed and applied.

---

*Distinction summary:*
- **Verified:** file tree, source contents, `docs/PROJECT_RULES.md`, `pytest` (1 passed), `vitest` (2 passed), `tsc --noEmit` (0 errors), `vite build` (pass), `docker compose config` (pass), `npm audit --json` (7 dev vulns, 0 prod), `vite.config.ts` fix.
- **Unverified / Assumptions:** all FSSAI regulatory thresholds/orders/exceptions (pending Phase 0); `python-dotenv` runtime usage (unused in Phase 1).
- **Could not run:** `docker compose up --build` (Docker Desktop daemon not running).
- **Still pending:** Phase 0 (`data/`), `git init`, non-breaking npm dev upgrades, Phase 2+.
