# NiyamSetu — Phase 3.1 Defect Remediation Report

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Baseline Commit:** `d7e5d6a` (`feat(phase-3): implement NiyamSetu frontend journey`)
- **Date:** 2026-12-27
- **Status:** All targeted defects (`H-01`, `H-02`, `M-01`, `M-02`, `M-03`) remediated and verified. **Zero backend files modified; Phase 4 NOT started; no `git push`.**

---

## 1. Preflight Check

- **Repository root:** `C:/Users/Arnav Sharma/Desktop/Family Documents & Files/Arnav/Resources For Resume/Group Project/NiyamSetu`
- **`backend/app/__init__.py` & `backend/tests/__init__.py`:** `git diff` returned empty (no uncommitted modifications present in this workspace).
- **Pre-existing untracked file:** `docs/PHASE_3_INDEPENDENT_VERIFICATION_REPORT.md` (preserved untouched, excluded from this commit).

---

## 2. Defects Remediated

| Finding ID | File(s) Modified | Root Cause | Exact Correction |
|---|---|---|---|
| **H-01** | `frontend/src/App.tsx` | `handleIntakeSubmit` called `setApiHealthy(false)` on *every* caught error, including HTTP `422`/`500` responses proving the server was reachable. | Check `err instanceof ApiError`. HTTP responses keep `apiHealthy(true)` and show the server error message; only non-`ApiError` transport/network failures call `setApiHealthy(false)`. Successful requests restore `apiHealthy(true)`. Same guard added to `handleConfirmAndEvaluate` and `handleConfirmDelete`, plus visible error banner on `result`/`checklist` views. |
| **H-02** | `frontend/src/pages/Confirm.tsx` | Clearing `annual_turnover_inr` or `daily_capacity_mt` omitted the key from `PATCH /sessions/{id}/facts`, leaving stale values in SQLite. | Always send both `annual_turnover_inr` and `daily_capacity_mt` with explicit `null` when cleared (or numeric value when populated), preserving `origin: "typed"` and `status: "confirmed"`. Backend `FactUpdateItem` and `engine.py` already handle `None` safely (verified by inspection & backend tests). |
| **M-01** | `frontend/src/App.tsx` | `handleIntakeSubmit` replaced local `facts` with `res.proposed_facts`, losing previously stored session facts on re-intake. | Added pure exported `reconcileProposedFacts(existing, incoming)` helper: unchanged facts retain existing status (`confirmed` stays `confirmed`); new keys are added as `proposed`; changed `confirmed` facts become `conflicting`; changed `proposed`/`conflicting` facts adopt the newly proposed value. |
| **M-02** | `frontend/src/pages/Confirm.tsx` | Missing conditional inputs for dairy (`daily_milk_litres`, `annual_milk_solids_mt`) and meat (`daily_meat_kg`, `annual_meat_mt`) capacities checked by `backend/app/engine.py` for `UQ-003`. | Added non-negative numeric inputs rendered conditionally only when `activity === "dairy"` or `activity === "meat_processing"`, sending explicit `null` when cleared and `status: "confirmed"` on explicit confirmation. Zero threshold changes or regulatory logic edits. |
| **M-03** | `frontend/src/App.test.tsx` | Only 3 tests existed; secondary UI states and regression paths were uncovered. | Expanded to **6 comprehensive tests** covering `reconcileProposedFacts`, HTTP `422`/`500` vs. network failure + recovery, explicit `null` clearing + `NEEDS_CLARIFICATION` + `diff` banner, conditional dairy/meat inputs, all 4 checklist groups, delete cancel, and delete API failure. |

---

## 3. Test & Build Results (Verified)

### Backend regression (`python -m pytest backend/tests -v`)
```text
======================== 21 passed, 1 warning in 1.38s ========================
```

### Frontend tests, TypeScript check, and Vite build
Command: `Set-Location frontend; node node_modules/vitest/vitest.mjs run; if ($LASTEXITCODE -eq 0) { node node_modules/typescript/bin/tsc --noEmit }; if ($LASTEXITCODE -eq 0) { node node_modules/vite/bin/vite.js build }`
```text
 Test Files  1 passed (1)
      Tests  6 passed (6)
   Start at  17:27:36
   Duration  18.88s (transform 162ms, setup 516ms, collect 457ms, tests 698ms, environment 2.65s, prepare 1.34s)

vite v6.2.0 building for production...
✓ 35 modules transformed.
dist/index.html                   1.49 kB │ gzip:  0.72 kB
dist/assets/index-mEzPrtto.css   18.45 kB │ gzip:  4.65 kB
dist/assets/index-KWPUcrl7.js   187.91 kB │ gzip: 56.66 kB
✓ built in 1.99s
```
- `tsc --noEmit`: exit code `0` (0 errors).

*(Note: during the first run of the expanded suite, 5 of 6 passed and 1 assertion expected `"Delete failed"` whereas `client.ts` `deleteSession()` formats `"Failed to delete session (HTTP 500)"`. Updated the test assertion to match the actual client message and re-ran cleanly.)*

---

## 4. Remaining Limitations

- **M-04 (visual screenshots):** Playwright/browser automation is not installed here, so `1440px`, `768px`, and `360px` visual screenshots were **not** captured.
- **L-01 / L-02 (low):** Delete dialog `Escape`-key/focus trap and footer arrow `aria-label` wording remain deferred.
- **Phase 1 npm audit:** Dev-dependency upgrades (`vite`, `vitest`, `postcss`, `jsdom`) were intentionally left untouched.
- **Git commit hash:** Recorded in the chat completion message immediately after creating commit `fix(phase-3.1): remediate frontend journey defects`.

**Stopping here for Arnav Sharma's review before Phase 4.**
