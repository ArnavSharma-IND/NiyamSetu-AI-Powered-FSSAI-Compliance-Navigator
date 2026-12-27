# NiyamSetu — Phase 0.2: Primary Source Verification Report

- **Project:** NiyamSetu (EY Techathon 7.0 — Challenge III)
- **Team:** Arnav Sharma (Technical Lead & Solution Architect), Sourasish Karak (Market Research & Strategy Lead)
- **Date:** 2026-12-27
- **Status:** **4 of 6 primary official FSSAI PDFs downloaded, hashed, and inspected directly. 7 rules & 15 cases promoted to `VERIFIED` (pending human second-member sign-off). 7 rules & 10 cases remain `UNRESOLVED`. 5 cases remain `HOLDOUT`.**

No Phase 1 application code or `NiyamSetu_FSSAI_Pitch_Deck.pptx` was modified. Phase 2 has **not** started.

---

## 1. Document-by-Document Verification Summary

| Source ID | Official File | Verified Findings | Limitations / Open Gaps |
|---|---|---|---|
| **`SRC-001`** | `Compendium_Licensing_Regulations_04_08_2021.pdf` (101 pp., v2 09.11.2017, SHA-256 `041EF7E7...6FD8`) | Verified **Schedule 1 Items I–X** verbatim (p.10): dairy `>50,000 L/day`, veg oil `>2 MT/day`, slaughterhouses, meat `>500 kg/day`, general processing `>2 MT/day` *(except grains, cereals & pulses milling units)*, 100% EOU, commercial importers, novel/unestablished safety foods, multi-state FBOs, Central Govt catering. Verified **Form B 18-item document checklist** (Schedule 2 Annexure-2, p.20) incl. water test report (item 8), blueprint/layout (item 2), machinery/HP list (item 4), premises proof (item 9). Verified **Reg 2.1.1(1)–(2)** (Form A + self-declaration). | Compendium predates 2026 amendments and does not include an e-commerce KoB clause. |
| **`SRC-002`** | `1_Notification dt 10_03_2026.pdf` (5 pp., Gazette No. 172, `CG-DL-E-12032026-270872`, published 11 Mar 2026, SHA-256 `4BB6E9CD...E352`) | Verified **Reg 2** (`1.2.1(4)` replaces "Petty Food Manufacturer" with "Petty Food Business Operator", removes old ₹12L/100 kg/L/day text), **Reg 3(a)(ii)** (`2.1.1(7)` Street Vendors Act 2014 deemed registration; `2.1.1(8)` enabling power for turnover/classification), **Reg 3(b)** (`2.1.2(6)` enabling power for Licensing Authority criteria), **Reg 3(c)** (`2.1.7` perpetual validity, deemed suspension on unpaid fee/missing return, 30-day closure surrender with no refund), **Reg 3(d)** (`2.1.17` dynamic risk-based inspection & third-party audit). | Does not itself contain the ₹1.5 Cr / ₹50 Cr numbers (delegated to orders like `SRC-003`). |
| **`SRC-003`** | `Order dated 13thMarch2026_Revised Turnover threshold.pdf` (4 pp. EN+HI, digitally signed Sweety Behera 13-03-2026 17:40:55, SHA-256 `5B28F6E8...80D90`) | **Verified verbatim (EN p.1 & HI p.3):** Registration = `up to Rs. 1.5 crore` (`₹1.5 करोड़ तक`, **inclusive**); State License = `above Rs. 1.5 crore and up to Rs. 50 crore` (`₹1.5 करोड़ से अधिक तथा ₹50 करोड़ तक`); Central License = `above 50 Cr` (`₹50 करोड़ से अधिक`). **Para 4** supersedes earlier orders/regulations *with respect to turnover thresholds or criteria*. **Para 5**: effective **`01.04.2026`**. | Para 4 wording (*"turnover thresholds or criteria"*) does not explicitly list Schedule 1 Items I–X, leaving turnover-vs-capacity precedence ambiguous (`UQ-003`). |
| **`SRC-004`** | `order_27032026.pdf` (4 pp., digitally signed Sweety Behera 27-03-2026 19:50:37, SHA-256 `FC54F79F...6F56`) | Verified **Q1–Q16**: confirms `01.04.2026` start (Q2), *"no change in jurisdiction of Licensing/Registering Authorities"* (Q3), perpetual validity (Q4), multi-year fee option (Q5), fee adjustment & zero migration fee (Q6–Q7), Street Vendors deemed registration + Schedule 4 (Q8), unchanged licence number & automatic backend migration (Q10–Q11), pending applications get perpetual validity if issued on/after 01.04.2026 (Q12), high-risk commodities keep hygiene/safety/testing obligations (Q15). | Does not explicitly clarify whether Schedule 1 capacity triggers (`> 2 MT/day`, dairy, meat) still override the new turnover bands. |
| **`SRC-005`** | FoSCoS `search-eligibility/SL` | Returned 4,181-byte HTML SPA shell only. | **NOT ARCHIVED as readable matrix** — manual browser capture needed. |
| **`SRC-006`** | FoSCoS Documents Required | Redirect returned **HTTP 404**. | **NOT ARCHIVED** — manual browser capture needed for Form A upload checklist. |

---

## 2. Regulatory Questions Status (`UQ-001` to `UQ-012`)

- **RESOLVED (4):** `UQ-001` (exact thresholds & inclusive/exclusive boundaries), `UQ-002` (effective date `01.04.2026` & migration), `UQ-008` (perpetual validity & deemed suspension), `UQ-009` (Street Vendors Act 2014 deemed registration).
- **PARTIALLY RESOLVED (3):** `UQ-004` (milling exemption text verified, post-2026 precedence pending), `UQ-006` (EOU/Importer text verified, post-2026 precedence pending), `UQ-010` (Form B 18-item checklist verified in `SRC-001` p.20; Form A upload checklist pending `SRC-006`).
- **UNRESOLVED (5):** `UQ-003` (turnover vs. Schedule 1 capacity precedence), `UQ-005` (e-commerce seller vs. marketplace), `UQ-007` (multi-state HO vs. unit licence), `UQ-011` (FSS Act 2006 Section 3(n) PDF), `UQ-012` (EY Techathon organizer confirmation).

See [UNRESOLVED_REGULATORY_QUESTIONS.md](file:///c:/Users/Arnav%20Sharma/Desktop/Family%20Documents%20%26%20Files/Arnav/Resources%20For%20Resume/Group%20Project/NiyamSetu/docs/UNRESOLVED_REGULATORY_QUESTIONS.md) for full details.

---

## 3. Rules & Cases Updated + Validation Output

- **`data/rules_sheet.csv`:** 14 total — **7 `VERIFIED`** (`RULE-001`, `RULE-002`, `RULE-003`, `RULE-004`, `RULE-010`, `RULE-012`, `RULE-014`), **7 `UNRESOLVED`** (`RULE-005`–`RULE-009`, `RULE-011`, `RULE-013`).
- **`data/cases.csv`:** 30 total — **15 `VERIFIED`** (`CASE-001`–`CASE-012`, `CASE-014`, `CASE-022`, `CASE-025`), **10 `UNRESOLVED`** (`CASE-013`, `CASE-015`–`CASE-021`, `CASE-023`, `CASE-024`), **5 `HOLDOUT`** (`CASE-026`–`CASE-030`, untouched/untuned).

**Final validation output (exit code 0):**
```text
Rules: 14 total (7 VERIFIED, 7 UNRESOLVED)
Cases: 30 total (15 VERIFIED, 10 UNRESOLVED, 5 HOLDOUT)
Bad cols: [] []
Bad refs: [] [] []
Verified cases referencing non-VERIFIED rules: []
VALIDATION: PASS
```

*(Note: during validation, one unquoted comma in `CASE-024` was caught and fixed before the passing run.)*

---

## 4. Remaining Human Actions Before Phase 2

1. **Second-member human review (Arnav Sharma & Sourasish Karak):** Spot-check the 4 archived PDFs in `data/sources/` against `data/rules_sheet.csv` and `data/cases.csv`.
2. **Optional manual FoSCoS capture:** Open `https://foscos.fssai.gov.in/` in a browser to check live post-01.04.2026 handling of `UQ-003` (capacity overrides), `UQ-005` (e-commerce), `UQ-007` (multi-state HO), and `SRC-006` (Form A document checklist).
3. **Note on `UQ-003`:** Because `SRC-003` Para 4 and `SRC-004` Q3 genuinely leave turnover-vs-capacity precedence open, it is ideal for NiyamSetu's **mandatory ambiguity / escalation scenario** (the engine must return `NEEDS_CLARIFICATION` or `ESCALATE` with both `SRC-001` and `SRC-003`, never guess!).

**Stopping here for human review and explicit approval before starting Phase 2.**
