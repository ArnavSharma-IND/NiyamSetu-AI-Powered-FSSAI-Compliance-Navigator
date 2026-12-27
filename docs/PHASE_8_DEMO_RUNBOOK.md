# NiyamSetu — Phase 8 Demo Runbook (EY Techathon 7.0)

## 1. Prerequisites
- Python 3.13+, Node.js 22+, npm (local demo laptop, 16 GB RAM recommended).
- Optional: Tesseract OCR (`eng` + `hin`) for image/scanned-PDF OCR; Chrome/Edge for browser-native Web Speech API.
- **No paid API keys required.** Use synthetic data only (never enter Aadhaar or PAN numbers).

## 2. Startup Commands (Local, without Docker)

**Terminal 1 — Backend (`http://127.0.0.1:8000`):**
```powershell
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Verify: `http://127.0.0.1:8000/health` returns `{"status":"ok","service":"niyamsetu-api","version":"0.2.0"}`.

**Terminal 2 — Frontend (`http://127.0.0.1:5173`):**
```powershell
cd frontend
npm install
# On Windows paths containing '&', run Vite directly via Node:
node node_modules/vite/bin/vite.js
```

## 3. Six-Step Demo Script (Synthetic Data Only)

1. **Product Introduction (Landing page):** Show `"Know the rule. Confirm the facts."`, the `Sample` readiness-pack preview, official source links (`fssai.gov.in`, `foscos.fssai.gov.in`), and `"API ready"` indicator. Click **Check my readiness**.
2. **Business Intake:** Describe a fictional small food manufacturer:
   > *"We manufacture packaged snacks with annual turnover 8 crore and capacity 1.2 MT/day."*
   (Optionally test **Start voice input** in Chrome/Edge or upload a synthetic PDF.) Click **Extract & review facts**.
3. **Fact Confirmation:** Show proposed facts (`annual_turnover_inr = 80000000`, `business_activity = general_manufacturing`, `daily_capacity_mt = 1.2`). Tick the explicit confirmation box and click **Confirm facts & evaluate**.
4. **Deterministic Evaluation:** Show **`STATE LICENCE (Guidance)`**, rule IDs (`RULE-002`, `RULE-004`, `RULE-012`), effective date (`2026-04-01`), **Official source references** (`SRC-003`, `SRC-002`, `SRC-001`), and `"Readiness guidance only, not an approval."`
5. **Preparation Workflow:** Show the **Prioritized action plan**, click **View requirements checklist**, toggle a task complete (e.g. `FORM-B-08`), show the updated progress counter, uploaded document tracker, and read-only **Session history**.
6. **Safety & Trust (`UQ-003` ambiguity):** Click **Edit facts & re-evaluate**, change `daily_capacity_mt` to `2.5` and `annual_turnover_inr` to `12000000`, confirm, and re-evaluate → system safely displays **`ESCALATE FOR HUMAN REVIEW`** citing **both** `SRC-001` & `SRC-003` (`UQ-003`) instead of guessing. Finish by demonstrating **Delete session data** confirmation modal.

## 4. Troubleshooting
- **`npm run dev` fails on Windows path containing `&`:** Use `node node_modules/vite/bin/vite.js`.
- **Voice button says unavailable:** Use Chrome/Edge or rely on the typed input fallback.
- **Image OCR says `ocr_unavailable`:** Tesseract is not installed; use embedded-text PDF or type details manually.

## 5. Shutdown
Stop both terminals (`Ctrl+C`). Session data can be erased from the UI via **Delete session data** or by removing `backend/niyamsetu.db` and `backend/uploads/`.
