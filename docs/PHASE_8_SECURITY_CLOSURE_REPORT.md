# NiyamSetu — Phase 8 Security Closure Report

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Date:** 2026-12-27
- **Local Demo Status:** **`ACCEPTABLE FOR LOCAL DEMONSTRATION`**
- **Public Production Status:** **`NOT READY` (blocked by `S-09` authentication + live infra checks)**

## Final Security Finding Classification

| ID | Description | Status | Classification |
|---|---|---|---|
| **S-01** | `backend/uploads/` & `uploads/` ignored in `.gitignore` | Remediated in Phase 6 (`d8d6377`) | **Resolved** |
| **S-02** | Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) | Remediated in Phase 6 (`d8d6377`) | **Resolved** |
| **S-03** | Sanitized global FastAPI exception handler (`500` JSON, no tracebacks) | Remediated in Phase 6 (`d8d6377`) | **Resolved** |
| **S-04** | SQLite `timeout=5.0` & `PRAGMA busy_timeout = 5000;` | Remediated in Phase 6 (`d8d6377`) | **Resolved** |
| **S-05** | Delete confirmation modal `Escape`-key dismissal | Remediated in Phase 6 (`d8d6377`) | **Resolved** |
| **S-06** | 7 npm dev-dependency advisories (1 moderate, 3 high, 3 critical; **0 prod**) | Documented (`vite@6.4.6`, `vitest@3.2.7`, `postcss@8.5.35` non-breaking; `jsdom@29.1.1` major) | **Accepted for local demonstration only** |
| **S-07** | 40 `ruff` style/import/broad-catch lints | Documented (zero functional defects) | **Requires future implementation** |
| **S-08** | Backend non-root `appuser` + frontend `npm ci` | Remediated in Phase 7 (`29c1f0b`); Docker live runtime NOT VERIFIED here | **Resolved (code-level)** |
| **S-09** | User authentication & authorization | Not implemented (localhost-only demo) | **Deployment blocker (public hosting)** |

## Prerequisites Before Any Public Hosting
1. Implement user authentication (e.g., OIDC/JWT) and enforce per-user session ownership.
2. Place behind TLS termination with strict production CORS origins.
3. Patch non-breaking npm dev dependencies (`vite@6.4.6`, `vitest@3.2.7`, `postcss@8.5.35`).
4. Verify Docker Compose build/startup and container logs on the target host.
5. Configure automated retention/cleanup for uploaded files and SQLite backups.
