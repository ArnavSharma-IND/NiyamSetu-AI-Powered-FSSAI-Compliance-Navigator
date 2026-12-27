# NiyamSetu — Phase 0 Final Verification & Closure Review

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Team:** Arnav Sharma (Technical Lead & Solution Architect), Sourasish Karak (Market Research & Strategy Lead)
- **Review Date:** 2026-12-27
- **Previous Commits:** `56e5064` (Phase 1 foundation), `3edc4c9` (Phase 0.2 regulatory research)
- **Final Phase 0 Decision:** **APPROVED WITH CONDITIONS**

---

## 1. Executive Summary

All four primary official FSSAI PDFs (`SRC-001`–`SRC-004`) are archived locally in `data/sources/` with SHA-256 checksums and exact clause citations. Every `VERIFIED` rule (**7 of 14**) maps to a locally archived primary PDF with a recorded effective date and unambiguous wording. Every `VERIFIED` case (**15 of 30**) references **only** `VERIFIED` rules. Five `HOLDOUT` cases (`CASE-026`–`CASE-030`) remain protected and untuned.

No invented rules or unofficial sources were used. Where official texts leave genuine ambiguity or where live FoSCoS pages could not be fetched (`SRC-005`, `SRC-006`), items remain **`UNRESOLVED`** with explicit **safe system behaviour** defined below.

---

## 2. Rule Integrity Audit (All 14 Rules)

| rule_id | source_id | Local PDF Exists? | Effective From | Status | Safe Prototype Behaviour |
|---|---|---|---|---|---|
| `RULE-001` | `SRC-003` | Yes | `2026-04-01` | **VERIFIED** | Turnover `<= ₹1.5 Cr` → `REGISTRATION` (unless conflict/override flag active) |
| `RULE-002` | `SRC-003` | Yes | `2026-04-01` | **VERIFIED** | Turnover `> ₹1.5 Cr` and `<= ₹50 Cr` → `STATE` (unless conflict/override flag active) |
| `RULE-003` | `SRC-003` | Yes | `2026-04-01` | **VERIFIED** | Turnover `> ₹50 Cr` → `CENTRAL` |
| `RULE-004` | `SRC-002` | Yes | `2026-03-11` | **VERIFIED** | Guidance note: perpetual validity, deemed suspension on unpaid fee/missing return, 30-day surrender |
| `RULE-005` | `SRC-001` | Yes | `2011-08-05` | **UNRESOLVED** | Conflict with `SRC-003` Para 4 (`UQ-003`) → if capacity `> 2 MT/day` (non-milling) & turnover `<= ₹50 Cr`, return `ESCALATE` citing **both** `SRC-001` & `SRC-003` |
| `RULE-006` | `SRC-001` | Yes | `2011-08-05` | **UNRESOLVED** | Conflict with `SRC-003` Para 4 (`UQ-003`) → dairy `> 50,000 L/day` or `> 2,500 MT/yr` & turnover `<= ₹50 Cr` → `ESCALATE` citing both |
| `RULE-007` | `SRC-001` | Yes | `2011-08-05` | **UNRESOLVED** | Conflict with `SRC-003` Para 4 (`UQ-003`) → meat `> 500 kg/day` or `> 150 MT/yr` & turnover `<= ₹50 Cr` → `ESCALATE` citing both |
| `RULE-008` | `SRC-001` | Yes | `2011-08-05` | **UNRESOLVED** | EOU / Importer / Novel food / E-commerce (`UQ-005`, `UQ-006`) → `ESCALATE` for human check |
| `RULE-009` | `SRC-001` | Yes | `2011-08-05` | **UNRESOLVED** | Multi-state FBO (`UQ-007`) → `ESCALATE` citing `SRC-001` Schedule 1 Item IX |
| `RULE-010` | `SRC-002` | Yes | `2026-03-11` | **VERIFIED** | Street Vendors Act 2014 deemed registration (outside manufacturer journey; Schedule 4 applies) |
| `RULE-011` | `SRC-001` | Yes | `2011-08-05` | **UNRESOLVED** | Form A statutory declaration verified; live FoSCoS upload checklist (`SRC-006`) 404 → mark extra Form A uploads `unresolved` |
| `RULE-012` | `SRC-001` | Yes | `2011-08-05` | **VERIFIED** | Form B 18-item official checklist (`SRC-001` Schedule 2 Annexure-2, p.20) |
| `RULE-013` | `SRC-005` | No (SPA) | `2006-08-23` | **UNRESOLVED** | Non-food activity (`UQ-011`, FSS Act 2006 Sec 3(1)(n) PDF not archived) → `ESCALATE` / out-of-scope |
| `RULE-014` | `SRC-003` | Yes | `2011-08-05` (until `2026-03-31`) | **VERIFIED** | Historical marker preventing reuse of superseded ₹12L / ₹20Cr limits |

---

## 3. Verified Cases & Holdout Protection

- **15 `VERIFIED` cases** (all verified to reference **only** `VERIFIED` rules):
  `CASE-001`, `CASE-002`, `CASE-003`, `CASE-004`, `CASE-005`, `CASE-006`, `CASE-007`, `CASE-008`, `CASE-009`, `CASE-010`, `CASE-011`, `CASE-012`, `CASE-014`, `CASE-022`, `CASE-025`.
- **10 `UNRESOLVED` cases** (trigger `NEEDS_CLARIFICATION` or `ESCALATE`, never guessed):
  `CASE-013`, `CASE-015`, `CASE-016`, `CASE-017`, `CASE-018`, `CASE-019`, `CASE-020`, `CASE-021`, `CASE-023`, `CASE-024`.
- **5 `HOLDOUT` cases** (protected for Phase 8; never used for rule tuning):
  `CASE-026`, `CASE-027`, `CASE-028`, `CASE-029`, `CASE-030`.

---

## 4. Unresolved Issues & Scope Impact

| Issue | Affects Prototype Scope? | Mitigation / Safe System Behaviour |
|---|---|---|
| `UQ-003` (Capacity vs. turnover precedence) | **Yes (positive feature)** | Authentic regulatory ambiguity! Engine emits conflict with **both** `SRC-001` & `SRC-003` and returns `ESCALATE` / `NEEDS_CLARIFICATION` rather than guessing. |
| `UQ-005` (E-commerce applicability) | Low (edge case) | Outside core offline small-manufacturer journey; flag online sellers for `ESCALATE` until official e-commerce PDF is archived. |
| `UQ-007` (Multi-state licensing) | Low (edge case) | Single-unit small manufacturer is core scope; multi-state FBOs route to `ESCALATE`. |
| `UQ-010` (Form A FoSCoS uploads, `SRC-006`) | Medium | Core Form A + Annexure-1 self-declaration verified; remaining upload hints stay `unresolved` until manual FoSCoS capture. |
| `UQ-011` (FSS Act 2006 Sec 3(1)(n) PDF) | Low | Non-food inputs cleanly route to `ESCALATE` / out-of-scope. |
| `UQ-012` (Organizer confirmation) | Scope assumption | Must be confirmed by team outside the repo with EY Techathon organizers. |

---

## 5. Independent Two-Person Review Checklist (**NOT YET SIGNED OFF**)

> **Honesty notice:** Two-person human approval has **NOT** occurred yet. Do **not** check these boxes until both reviewers actually inspect the PDFs.

### Arnav Sharma (Technical Lead & Solution Architect)
- [ ] Opened `SRC-001`, `SRC-002`, `SRC-003`, `SRC-004` in `data/sources/` and spot-checked key clauses.
- [ ] Verified ₹1.5 Cr / ₹50 Cr inclusive/exclusive boundary wording in `SRC-003` Para 3 (EN & HI).
- [ ] Verified `RULE-005`–`RULE-007` remain `UNRESOLVED` pending FoSCoS check.
- [ ] Approved Phase 2 start using **only** `VERIFIED` rules for deterministic verdicts and `ESCALATE`/`NEEDS_CLARIFICATION` for `UNRESOLVED` triggers.

### Sourasish Karak (Market Research & Strategy Lead)
- [ ] Independently checked `data/rules_sheet.csv` against `data/sources/` PDFs.
- [ ] Confirmed `data/cases.csv` accurately represents realistic small food manufacturers (and synthetic data only).
- [ ] Confirmed `CASE-026`–`CASE-030` remain untouched as `HOLDOUT`.
- [ ] Checked `UQ-012` (EY Techathon 7.0 organizer confirmation of FSSAI journey).

---

## 6. Final Decision

**`APPROVED WITH CONDITIONS`**

Phase 0 provides a trustworthy, primary-source-backed, honestly scoped regulatory baseline ready for **Phase 2 (Core backend / deterministic rule engine)**, **with conditions**:
1. Both team members complete the manual review checklist above (no false sign-off claimed).
2. Phase 2 must encode `UNRESOLVED` rules (`RULE-005`–`RULE-009`, `RULE-011`, `RULE-013`) strictly as **conflict/unresolved/escalation triggers**, never as guessed verdicts.
3. Optional follow-up: manually capture `SRC-005` / `SRC-006` from a browser on `foscos.fssai.gov.in` and confirm `UQ-012` with organizers.

**Stopping here for explicit human review and approval before Phase 2.**
