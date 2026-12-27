# NiyamSetu — Phase 3.2 Regulatory Input Safety Correction Report (`UQ-003`)

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Baseline Commit:** `89fe18a` (`fix(phase-3.1): remediate frontend journey defects`)
- **Date:** 2026-12-27
- **Final Recommendation:** **APPROVED**
- **Scope:** Narrow backend safety correction only (`backend/app/engine.py` + `backend/tests/test_engine.py`). Zero frontend changes, zero rule threshold changes, zero Phase 4 work, no `git push`.

---

## 1. Executive Summary

Previously, the `UQ-003` block in `backend/app/engine.py` coerced missing (`None`) dairy, meat, and general daily capacity values to `0` using `or 0`. For a dairy or meat-processing business whose turnover was `<= ₹50 crore`, omitting capacity fields silently bypassed Schedule 1 capacity-conflict checks and issued a turnover-only `REGISTRATION` or `STATE` verdict.

This correction removes every `or 0` coercion in the `UQ-003` block and enforces explicit confirmed dairy (`daily_milk_litres`, `annual_milk_solids_mt`) and meat (`daily_meat_kg`, `annual_meat_mt`) capacity facts before allowing a turnover-based verdict.

---

## 2. UQ-003 Problem & Root Cause

Lines 258, 259, 275, 276, and 292 of `backend/app/engine.py` used:
- `confirmed_map.get("daily_milk_litres") or 0`
- `confirmed_map.get("annual_milk_solids_mt") or 0`
- `confirmed_map.get("daily_meat_kg") or 0`
- `confirmed_map.get("annual_meat_mt") or 0`
- `confirmed_map.get("daily_capacity_mt") or 0`

Because `None or 0 == 0`, missing or unconfirmed (`proposed`) capacity values were indistinguishable from an explicitly confirmed `0`.

---

## 3. Previous vs. Corrected Behaviour

| Scenario (`turnover <= ₹50 Cr`) | Previous Behaviour | Corrected Behaviour |
|---|---|---|
| Dairy, high confirmed milk/solids | `ESCALATE` (`UQ-003`) | `ESCALATE` (`UQ-003`, cites `SRC-001` & `SRC-003`) — even if the other dairy metric is missing |
| Dairy, missing `daily_milk_litres` or `annual_milk_solids_mt` | Treated as `0` → guessed `REGISTRATION`/`STATE` | `NEEDS_CLARIFICATION` (`verdict_decided=False`, `UQ-003`, targeted `next_question`) |
| Dairy, both explicitly confirmed `0` | `REGISTRATION`/`STATE` | `REGISTRATION`/`STATE` (explicit `0` preserved distinct from `None`) |
| Meat, high confirmed daily/annual | `ESCALATE` (`UQ-003`) | `ESCALATE` (`UQ-003`, cites `SRC-001` & `SRC-003`) — even if the other meat metric is missing |
| Meat, missing `daily_meat_kg` or `annual_meat_mt` | Treated as `0` → guessed `REGISTRATION`/`STATE` | `NEEDS_CLARIFICATION` (`verdict_decided=False`, `UQ-003`, targeted `next_question`) |
| Meat, both explicitly confirmed `0` | `REGISTRATION`/`STATE` | `REGISTRATION`/`STATE` (explicit `0` preserved distinct from `None`) |
| Dairy/meat with `proposed` capacity | Ignored → treated as `0` | `NEEDS_CLARIFICATION` (`UQ-003`) |
| Dairy/meat with `conflicting` capacity | `NEEDS_CLARIFICATION` | `NEEDS_CLARIFICATION` (unchanged) |
| Unrelated activity omitting dairy/meat fields | `REGISTRATION`/`STATE` | `REGISTRATION`/`STATE` (unchanged; not blocked) |
| General `daily_capacity_mt` omitted | `or 0` | Explicit `daily_mt is not None and daily_mt > 2.0` (no `or 0`) |

---

## 4. Exact Files Changed

- `backend/app/engine.py` — Removed all `or 0` coercions in step 9 (`UQ-003`); added explicit missing-field `NEEDS_CLARIFICATION` returns for `dairy` and `meat_processing`.
- `backend/tests/test_engine.py` — Added 4 focused regression tests (`test_dairy_missing_capacities_require_clarification_uq003`, `test_dairy_explicit_zero_vs_proposed_vs_conflicting_vs_nonzero`, `test_meat_missing_capacities_require_clarification_uq003`, `test_unrelated_activity_not_blocked_by_missing_dairy_or_meat_fields`).
- `docs/PHASE_3_2_SAFETY_CORRECTION_REPORT.md` — This report.

No frontend files were modified (Phase 3.1 `Confirm.tsx` and `Result.tsx` already handle explicit `null`, `NEEDS_CLARIFICATION`, `next_question`, and `UQ-003`).

---

## 5. Verification & Test Results

### Backend (`python -m pytest backend/tests -v`)
```text
======================== 25 passed, 1 warning in 1.61s ========================
```
- **Dairy tests:** missing both, missing `daily_milk_litres`, missing `annual_milk_solids_mt`, explicit `0`/`0`, `proposed` capacity, `conflicting` capacity, confirmed high `annual_milk_solids_mt` → **all passed**.
- **Meat tests:** missing `daily_meat_kg`, missing `annual_meat_mt`, explicit `0`/`0`, confirmed high `annual_meat_mt` → **all passed**.
- **Unrelated activity:** `general_manufacturing` without dairy/meat fields → **`REGISTRATION`, passed**.
- **Regression:** 15/15 `VERIFIED` cases passed; 10/10 `UNRESOLVED` cases safely handled; 5 `HOLDOUT` cases untouched.

### Phase 0 Data Integrity Check
```text
Rules: 14 (7 VERIFIED)
Cases: 30 (15 VERIFIED, 10 UNRESOLVED, 5 HOLDOUT)
Bad VERIFIED deps: []
DATA_INTEGRITY: PASS
```

---

## 6. API Compatibility & Regulatory Integrity

- **API compatibility:** Zero schema changes. `EvaluationResult` already returns `NEEDS_CLARIFICATION`, `next_question`, `unresolved_questions`, and `source_ids`.
- **Regulatory integrity:** Still strictly **7 `VERIFIED` rules**, `UQ-003` remains **`UNRESOLVED`**, zero invented thresholds, zero changes to `data/rules_sheet.csv` or `data/cases.csv`.

---

## 7. Remaining Limitations

- Frontend/backend live browser integration (Playwright) was not run in this environment; frontend files were unchanged since Phase 3.1 (`6/6` Vitest passed).
- `UQ-003`, `UQ-005`, `UQ-006`, `UQ-007`, `UQ-010` (Form A uploads), and `UQ-011` remain unresolved pending official primary clarifications.
- **Git commit hash:** Recorded in the chat completion message immediately after creating commit `fix(phase-3.2): enforce explicit dairy and meat capacity facts`.

**Final Recommendation: `APPROVED` — Stopping here for Arnav Sharma's review before Phase 4.**
