<p align="center">
  <img src="docs/assets/niyamsetu-hero.svg" alt="NiyamSetu — 3D Isometric Hero Illustration showing a small food-business storefront, floating FSSAI regulatory document cards, dimensional verification shield, and SPEAK, CONFIRM, DECIDE, PREPARE workflow nodes" width="100%">
</p>

<h1 align="center">NiyamSetu</h1>

<p align="center">
  <strong>Voice-First FSSAI Regulatory Readiness Navigator for Small Food Businesses</strong><br>
  <em>EY Techathon 7.0 — Challenge III: AI for Every Business</em>
</p>

<p align="center">
  <img src="docs/assets/niyamsetu-badges.svg" alt="Stack badges: Python 3.13, FastAPI 0.115, React 18, TypeScript 5.7, Vite 6.2, SQLite FTS5, 7 Verified Rules, Docker" width="100%">
</p>

**IMPORTANT:** This is a documentation and visual-assets task only. Do not modify application source code, backend logic, frontend functionality, regulatory rules, datasets, dependencies, or existing project functionality.

---

## Introduction & Problem Statement

Small food businesses in India face fragmented regulatory rules across FSSAI Registration, State Licence, and Central Licence tiers. Turnover thresholds, capacity-based exceptions, document checklists, and recent amendments can be difficult to navigate—especially when a founder prefers describing their business in Hindi, English, or mixed phrasing.

**NiyamSetu** translates that problem into a calm, auditable readiness journey without letting AI improvise legal conclusions:

- **Input flexibility:** Founders can speak, type, or upload supporting PDF/image records in Hindi or English.
- **Explicit trust boundary:** Extracted inputs are treated strictly as *proposed* facts until the owner reviews and confirms them.
- **Deterministic authority:** Only a pure Python rule engine backed by archived official FSSAI PDFs (`SRC-001`–`SRC-004`) evaluates pathways—never an LLM and never `eval()`.
- **Safe handling of ambiguity:** Unresolved regulatory questions route cleanly to clarification or escalation rather than fabricated certainty.

---

## Core Workflow

<p align="center">
  <img src="docs/assets/niyamsetu-workflow.svg" alt="NiyamSetu workflow diagram: SPEAK proposes facts, an explicit Human Confirmation Gate isolates unconfirmed inputs, DECIDE runs the deterministic YAML rule engine over 7 VERIFIED rules, and PREPARE builds the readiness pack and checklist" width="100%">
</p>

Theme:
- Background: near-black `#0D0D0D`
- Primary accent: amber `#F0A24C`
- Secondary brown: `#5A3418`
- White headlines and muted grey descriptions.
- Premium, cinematic, minimal and sophisticated.
- Use subtle gradients, depth, layered objects, shadows and isometric perspective.

Avoid generic AI-generated-looking layouts, excessive emojis, excessive badges and clutter.

## 2. Create a custom 3D hero asset

### Intake, Documents & Extraction
| Capability | Implementation |
|---|---|
| **Voice & typed intake** | Browser-native Web Speech API (permission handling, editable transcript, typed fallback; no paid APIs) supporting English, Hindi, and mixed phrasing. |
| **Document upload** | Accepts PDF, PNG, or JPEG (max 5 MB, MIME + magic-byte validation, SHA-256 deduplication, session-isolated UUID storage outside public assets). Embedded PDF text extracted locally via `pypdfium2`. |
| **Honest OCR fallback** | Scanned PDFs and images probe for local Tesseract and installed language packs (`eng`/`hin`, explicitly excluding `osd`). When unavailable, returns `ocr_unavailable` with manual-entry guidance rather than faking OCR. |

### Confirmation Gate & Provenance
| Capability | Implementation |
|---|---|
| **Individual candidate review** | Edit, confirm, reject, or leave extracted candidates unresolved with evidence snippets, confidence labels, ambiguity flags (`between 1 and 2 crore` stays `value: null`), and explicit conflict resolution (`409 Conflict` guard). |
| **Atomic confirmation** | Single SQLite transaction wraps fact updates, extraction review status, and audit logging. |
| **Durable provenance** | `fact_provenance` preserves historical source metadata marked `historical_source_deleted` if a document is deleted, while independently confirmed facts remain intact. |

### Deterministic Evaluation & Preparation
| Capability | Implementation |
|---|---|
| **Deterministic FSSAI rule engine** | Pure Python evaluator (`zero eval()`, `zero LLM`) over the **7 `VERIFIED` rules** (`version: 2026.04.01-v1`) traced to 4 archived primary FSSAI PDFs (`SRC-001`–`SRC-004`). |
| **Ambiguity & escalation safety** | Missing, unconfirmed, or conflicting facts return `NEEDS_CLARIFICATION`; unresolved questions (`UQ-003` dairy/meat/general capacity vs. March 2026 turnover order, `UQ-005`, `UQ-006`, `UQ-007`, `UQ-011`) safely return `ESCALATE` or `NEEDS_CLARIFICATION` citing official sources. |
| **Official clause retrieval** | SQLite FTS5 search over the 4 archived official FSSAI PDFs (no private compliance sites indexed). |
| **Readiness summary & action plan** | `READY_FOR_PREPARATION`, `NEEDS_CLARIFICATION`, or `ESCALATE` with confirmed facts, source references, effective dates, limitations, and deterministic P1–P5 action ordering. |
| **Persistent checklist & history** | Grouped into `applicable`, `conditional`, `unresolved`, and `inapplicable` with reversible user-only completion (`checklist_tasks`), uploaded document tracker, and read-only audit session history. |

### Security & Reliability Hardening
- Strict localhost CORS allowlist and HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`).
- Sanitized global `500` error handler (no stack traces leaked to clients).
- SQLite `foreign_keys=1` and `busy_timeout=5000` with parameterized queries throughout.
- Non-root backend Dockerfile (`appuser`) and reproducible `npm ci` frontend Dockerfile.

`docs/assets/niyamsetu-hero.svg`

## Architecture & Technology Stack

| Layer | Technology | Role |
|---|---|---|
| **Frontend** | React 18, TypeScript 5.7, Vite 6.2, Tailwind CSS 3.4, Vitest 3.0 | Guided 5-screen journey (`Landing`, `Intake`, `Confirm`, `Result`, `Checklist`), typed API client, component tests |
| **Backend** | Python 3.13, FastAPI 0.115, Pydantic 2.12, PyYAML 6.0 | Typed REST API, strict validation, deterministic engine, pack builder |
| **Storage & Retrieval** | SQLite + FTS5 | Sessions, facts, sources, documents, extractions, provenance, checklist tasks, audit log, official clause search |
| **PDF & OCR** | `pypdfium2` + optional local Tesseract (`eng`/`hin`, excludes `osd`) | Local PDF embedded-text extraction and honest OCR capability detection |
| **Speech** | Browser-native Web Speech API | Optional voice input with editable transcript and typed fallback |
| **Containers** | Docker Compose | Localhost-bound (`127.0.0.1`) backend (`8000`) and frontend (`5173`) |

Requirements:
- SVG must render correctly on GitHub.
- No JavaScript, external scripts, embedded HTML or `foreignObject`.
- No external image dependencies.
- Keep the illustration responsive and lightweight.
- Ensure the important composition remains visible at desktop and mobile widths.

## 3. README structure

```text
NiyamSetu/
├── .env.example                 # Localhost CORS & API base URL defaults (no secrets)
├── .gitignore                   # Ignores .env, node_modules, dist, *.db, backend/uploads/, pitch deck
├── docker-compose.yml           # Localhost-bound backend (8000) & frontend (5173)
├── data/
│   ├── rules_sheet.csv          # 14 rules (7 VERIFIED, 7 UNRESOLVED)
│   ├── cases.csv                # 30 synthetic cases (15 VERIFIED, 10 UNRESOLVED, 5 HOLDOUT)
│   └── sources/                 # 4 archived official FSSAI PDFs + archive README
├── backend/
│   ├── Dockerfile               # Python 3.13-slim running as non-root appuser
│   ├── requirements.txt         # Pinned Python dependencies
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, security headers, sanitized 500 handler
│   │   ├── models.py            # Pydantic v2 schemas & enums
│   │   ├── db.py                # SQLite schema, idempotent migrations, atomic transactions
│   │   ├── routes.py            # REST endpoints (sessions, text, facts, docs, extractions, readiness, checklist, action-plan, history, provenance)
│   │   ├── engine.py            # Pure deterministic rule engine (no eval(), no LLM)
│   │   ├── rules/fssai.yaml     # 7 VERIFIED rules only (version 2026.04.01-v1)
│   │   ├── retrieval.py         # SQLite FTS5 over official clauses
│   │   ├── extract.py           # Deterministic EN/HI candidate fact extractor
│   │   ├── ocr.py               # Magic-byte validation, PDF text & optional Tesseract OCR
│   │   └── pack.py              # Readiness summary, checklist & prioritized action-plan builder
│   └── tests/                   # 10 pytest modules (45 tests)
├── frontend/
│   ├── Dockerfile               # Node 22-alpine using npm ci
│   ├── package.json             # Pinned React, Vite, TypeScript, Tailwind & Vitest versions
│   ├── package-lock.json
│   └── src/
│       ├── api/client.ts        # Typed FastAPI client
│       ├── components/          # BridgeMark.tsx, ProgressBar.tsx
│       ├── pages/               # Landing.tsx, Intake.tsx, Confirm.tsx, Result.tsx, Checklist.tsx
│       ├── App.tsx              # Journey orchestration, API health, delete confirmation modal
│       └── App.test.tsx         # 9 Vitest component/journey tests
└── docs/
    ├── assets/                  # Custom 3D isometric SVGs (hero, workflow, badges)
    └── *.md                     # Project rules, Phase 0–8 reports, security audit, demo runbook
```

1. Hero banner.
2. NiyamSetu title and concise project description.
3. Technology badges.
4. Project introduction and problem statement.
5. Core workflow: SPEAK → CONFIRM → DECIDE → PREPARE.
6. Implemented features, presented in visually structured sections.
7. Architecture and technology stack.
8. Project structure.
9. Installation and setup.
10. Testing and verification.
11. Regulatory safety and known limitations.
12. Project status and team.
13. Documentation links.

Use GitHub-compatible Markdown and tables where useful.

### Prerequisites
- **Python 3.13+**
- **Node.js 22+** and `npm`
- **Optional:** Tesseract OCR (`eng` + `hin`) for image and scanned-PDF OCR
- **Optional:** Chrome or Edge for browser-native Web Speech API

### Environment Variables
Copy `.env.example` to `.env` if you want to override defaults (`.env` is gitignored):

- `CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`
- `VITE_API_BASE_URL=http://localhost:8000`
- Optional backend variables: `DATABASE_PATH`, `UPLOAD_DIR`, `MAX_UPLOAD_BYTES` (default 5 MB), `OCR_TIMEOUT_SECONDS` (default 15s), `LOG_LEVEL`.

### Backend (`http://127.0.0.1:8000`)
The SQLite database and FTS5 source index initialize automatically on FastAPI startup.

```powershell
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health check: `http://127.0.0.1:8000/health`

### Frontend (`http://127.0.0.1:5173`)

```powershell
cd frontend
npm install
npm run dev
```

> **Windows note:** If the project folder path contains `&` (e.g., `Family Documents & Files`), npm `.cmd` shims fail. Run Vite directly via Node instead: `node node_modules/vite/bin/vite.js`.

### Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

> *Live Docker Compose startup was **not** executed in this build environment because the Docker daemon was offline; `docker compose config` validated cleanly.*

Preserve all useful setup commands, testing instructions and documentation links.

## 5. GitHub compatibility

### Backend (45 tests)

```powershell
python -m pytest backend/tests -v
```

### Frontend (9 tests), TypeScript & Production Build

```powershell
cd frontend
npm test
npx tsc --noEmit
npm run build
```

> *On Windows paths containing `&`, invoke directly via `node`: `node node_modules/vitest/vitest.mjs run`, `node node_modules/typescript/bin/tsc --noEmit`, `node node_modules/vite/bin/vite.js build`.*

### Regulatory Data Integrity Check

```powershell
python -c "import csv; rules=list(csv.DictReader(open('data/rules_sheet.csv', encoding='utf-8'))); cases=list(csv.DictReader(open('data/cases.csv', encoding='utf-8'))); r_map={r['rule_id']:r for r in rules}; assert len(rules)==14 and sum(r['verification_status']=='VERIFIED' for r in rules)==7 and len(cases)==30 and sum(c['verification_status']=='VERIFIED' for c in cases)==15 and sum(c['verification_status']=='UNRESOLVED' for c in cases)==10 and sum(c['verification_status']=='HOLDOUT' for c in cases)==5 and not [(c['case_id'],ru) for c in cases if c['verification_status']=='VERIFIED' for ru in c['rule_id'].split(';') if r_map[ru]['verification_status']!='VERIFIED']; print('FINAL_REGULATORY_INTEGRITY: PASS')"
```

## 7. Git requirements

- Inspect branch, HEAD and working-tree status first.
- Preserve all unrelated changes and untracked files.
- Do not amend or rewrite commits.
- Do not push.
- Create a separate local commit only after successful validation:

| Area | Status / Limitation |
|---|---|
| **Non-approval disclaimer** | Guidance only. Never submits to FSSAI/FoSCoS, never claims government approval, and never provides legal advice. |
| **Rule-base scope** | `data/rules_sheet.csv` contains **14 rules** (**7 `VERIFIED`**, **7 `UNRESOLVED`**). Only the 7 `VERIFIED` rules are executable in `backend/app/rules/fssai.yaml`. |
| **Synthetic dataset** | `data/cases.csv` contains **30 synthetic test cases** (**15 `VERIFIED`**, **10 `UNRESOLVED`**, **5 `HOLDOUT`**). No real user or business PII is stored. |
| **Unresolved questions** | `UQ-003` (Schedule 1 capacity triggers vs. 13 March 2026 turnover order), `UQ-005` (e-commerce), `UQ-006` (EOU/importer/novel precedence), `UQ-007` (multi-state HO), `UQ-010` (Form A extra FoSCoS uploads), and `UQ-011` (FSS Act 2006 Sec 3(1)(n) PDF) remain explicitly `UNRESOLVED` and route to clarification or escalation. |
| **OCR availability** | Tesseract OCR is optional and was **not** installed in the build/audit environment; scanned PDFs and images return `ocr_unavailable` honestly. |
| **Speech recognition** | Depends on browser support for Web Speech API; typed input remains the universal fallback. |
| **Browser & Docker checks** | Automated Playwright screenshots (`1440px`/`768px`/`360px`) and live Docker Compose startup were not executed in this environment (`docker compose config` passed). |
| **Authentication (`S-09`)** | Not implemented. Bind to `localhost` for local demonstrations; add authentication, TLS, and strict production CORS before any public hosting. |
| **Dev-dependency advisories (`S-06`)** | `npm audit` reports 7 dev-only vulnerabilities (0 production). Deferred pending compatibility pass. |

Write a completion report documenting assets created, design changes, validation and commit hash.

## Project Status & Team

- **Status:** Phases 0–8 completed (baseline commit `5bfc0b5`). Assessed as **`RELEASE_READY_FOR_LOCAL_DEMONSTRATION`** (not public production).
- **Competition:** EY Techathon 7.0 — Challenge III: AI for Every Business.

| Team Member | Role |
|---|---|
| **Arnav Sharma** | Technical Lead & Solution Architect |
| **Sourasish Karak** | Market Research & Strategy Lead |

---

## Documentation Links

| Category | Documents |
|---|---|
| **Core Governance & Research** | [Project Rules](docs/PROJECT_RULES.md) · [Regulatory Source Register](docs/REGULATORY_SOURCE_REGISTER.md) · [Unresolved Regulatory Questions](docs/UNRESOLVED_REGULATORY_QUESTIONS.md) · [Phase 0 Final Review](docs/PHASE_0_FINAL_REVIEW.md) |
| **Foundation & Core Engine** | [Phase 1 Foundation Audit](docs/PHASE_1_FOUNDATION_AUDIT_REPORT.md) · [Phase 2 Completion Report](docs/PHASE_2_COMPLETION_REPORT.md) |
| **Frontend Journey & Safety** | [Phase 3 Completion Report](docs/PHASE_3_COMPLETION_REPORT.md) · [Phase 3.1 Remediation](docs/PHASE_3_1_REMEDIATION_REPORT.md) · [Phase 3.2 Safety Correction](docs/PHASE_3_2_SAFETY_CORRECTION_REPORT.md) |
| **Speech, Docs & OCR** | [Phase 4 Completion Report](docs/PHASE_4_COMPLETION_REPORT.md) · [Phase 4.1 Remediation](docs/PHASE_4_1_REMEDIATION_REPORT.md) · [Phase 4.2 Hardening](docs/PHASE_4_2_COMPLETION_REPORT.md) · [Phase 4.2.1 OCR Correction](docs/PHASE_4_2_1_OCR_CORRECTION_REPORT.md) |
| **Readiness, Security & Integration** | [Phase 5 Completion Report](docs/PHASE_5_COMPLETION_REPORT.md) · [Phase 6 Security Audit](docs/PHASE_6_SECURITY_AUDIT.md) · [Phase 6 Completion Report](docs/PHASE_6_COMPLETION_REPORT.md) · [Phase 7 Integration Audit](docs/PHASE_7_INTEGRATION_AUDIT.md) · [Phase 7 Completion Report](docs/PHASE_7_COMPLETION_REPORT.md) |
| **Final Closure & Demo** | [Phase 8 Final Repository Audit](docs/PHASE_8_FINAL_REPOSITORY_AUDIT.md) · [Phase 8 Regulatory Integrity Report](docs/PHASE_8_REGULATORY_INTEGRITY_REPORT.md) · [Phase 8 Security Closure Report](docs/PHASE_8_SECURITY_CLOSURE_REPORT.md) · [Phase 8 Demo Runbook](docs/PHASE_8_DEMO_RUNBOOK.md) · [Phase 8 Completion Report](docs/PHASE_8_COMPLETION_REPORT.md) · [Final Documentation Closure Report](docs/FINAL_DOCUMENTATION_CLOSURE_REPORT.md) |
