# ProcureFlow AI — Autonomous Procurement Automation Platform

> **"Replace a department, not a task."**  
> Hackathon Track: **Automation**  
> **Simulation Notice:** This application is a hackathon demonstration. All users, vendors, quotations, approvals, and generated Purchase Orders are fictional and simulated (`SIMULATED — NOT A REAL PURCHASE ORDER`). No real orders or payments are executed.

---

## Architecture Overview

ProcureFlow AI automates the end-to-end corporate procurement lifecycle while preserving deterministic financial controls and mandatory human-in-the-loop approvals:

1. **Intake & AI Document Extraction**: Accepts manual requests or PDF/TXT/DOCX uploads via **PyMuPDF** / **python-docx**. Uses **Google Gemini** (`GEMINI_API_KEY`) for structured field extraction and explanation, with a clearly labeled **Rule-Based Fallback** when no API key is configured. Missing financial fields are never invented and route safely to `NEEDS_INFO`.
2. **Deterministic Workflow State Machine**: 12 explicit states (`SUBMITTED`, `EXTRACTING`, `NEEDS_INFO`, `VALIDATING`, `DUPLICATE_CHECK`, `POLICY_CHECK`, `QUOTING`, `PENDING_APPROVAL`, `APPROVED`, `REJECTED`, `PO_GENERATED`, `FAILED`) with idempotency guards and step tracking.
3. **Deterministic Policy & Duplicate Engine**: Uses Python `Decimal` and SQL `NUMERIC(14, 2)` exclusively—zero floating-point financial calculations. Detects duplicate requests, budget/department cap breaches, and suspicious vendor quotes.
4. **Simulated Vendor Gateway & Failure Recovery**: Queries 3 simulated vendors (*Northstar Office Tech*, *Metro Business Systems*, *Brightline Supplies*) using transparent weighted scoring (45% Price, 25% Delivery, 20% Rating, 10% Compliance) with bounded retries, safe `FAILED` recovery, and exclusion of inactive/incomplete quotes.
5. **Human Approval & PDF Purchase Order**: Enforces backend role checks (`REQUESTER`, `PROCUREMENT_MANAGER`, `ADMIN`) and generates watermarked **ReportLab** PDF Purchase Orders only after authorized approval (max 1 PO per request).
6. **Immutable Audit Trail**: Append-only audit log recording every submission, extraction, policy check, vendor failure, retry, approval decision, and PO generation.

---

## Project Structure

```text
ProcureFlow-AI/
├── backend/
│   ├── app/
│   │   ├── api/v1/routes.py
│   │   ├── core/{config.py,database.py,security.py}
│   │   ├── models/models.py
│   │   ├── schemas/schemas.py
│   │   ├── services/
│   │   │   ├── approval_service.py
│   │   │   ├── audit_service.py
│   │   │   ├── document_service.py
│   │   │   ├── duplicate_service.py
│   │   │   ├── gemini_service.py
│   │   │   ├── metrics_service.py
│   │   │   ├── po_service.py
│   │   │   ├── policy_service.py
│   │   │   ├── seed_service.py
│   │   │   ├── settings_service.py
│   │   │   └── vendor_service.py
│   │   ├── workflow/engine.py
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/{components,context,layouts,pages,services,types,utils}
│   ├── tests/
│   ├── package.json
│   ├── vercel.json
│   └── .env.example
├── database/migrations/001_initial_schema.sql
├── sample_data/
├── scripts/seed.py
├── render.yaml
└── README.md
```

---

## Local Setup & Run Instructions

### 1. Backend (FastAPI + SQLite)
```bash
cd backend
cp .env.example .env        # Optional: set GEMINI_API_KEY for live Gemini extraction
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API docs (Swagger): `http://localhost:8000/docs`

### 2. Seed Hackathon Demo Scenarios (Optional)
```bash
python scripts/seed.py
```
Or click **"Load 6 Demo Scenarios"** directly in the Dashboard UI.

### 3. Frontend (React + Vite + TypeScript + Tailwind)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Running Tests

### Backend (22 Pytest Integration Tests)
```bash
cd backend
pytest -v
```

### Frontend (TypeScript Check, Vite Build & Unit Tests)
```bash
cd frontend
npm run build
node --test tests/formatters.test.mjs
```

---

## Free-Tier Deployment Guide (Supabase + Render + Vercel)

1. **Database (Supabase PostgreSQL)**:
   - Create a free Supabase project and copy the **Transaction/Session Pooler URI** (`postgresql://postgres:...@db.<ref>.supabase.co:5432/postgres`).
   - Optionally apply `database/migrations/001_initial_schema.sql` (or let SQLAlchemy `Base.metadata.create_all` create tables on startup).
2. **Backend (Render)**:
   - Push the repository to GitHub and connect it to Render using `render.yaml` (`rootDir: backend`, `startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
   - Set environment variables: `DATABASE_URL`, `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-2.0-flash`, `CORS_ORIGINS=https://your-vercel-app.vercel.app`.
3. **Frontend (Vercel)**:
   - Import the repo in Vercel with **Root Directory** set to `frontend`.
   - Set environment variable `VITE_API_BASE_URL=https://your-render-backend.onrender.com/api/v1`.
   - `frontend/vercel.json` handles SPA client-side routing automatically.

---

## 3-Minute Hackathon Demo Script

- **0:00 – 0:30 | Problem & Dashboard Overview**: Open **Dashboard**. Point out live database-backed KPIs, monthly spend, vendor scores, and clearly labeled estimated time saved vs the 4.5h manual baseline.
- **0:30 – 1:10 | Document AI Extraction & Guardrails**: Go to **New Request**, upload `sample_data/sample_purchase_request_incomplete.txt`. Show how missing financial fields are flagged cleanly rather than hallucinated, and route to `NEEDS_INFO`. Then supply the missing price/budget on **Request Details** and resume the workflow.
- **1:10 – 1:55 | Transparent Vendor Scoring & Failure Recovery**: Open **Settings & Demo** and trigger **Scenario E: Vendor API Timeout & Recovery**. Inspect the **Request Details** audit trail showing `VENDOR_FAILURE` -> bounded `RETRY_ATTEMPTED` -> safe recovery, plus the multi-factor vendor comparison table (showing why cheapest isn't blindly selected).
- **1:55 – 2:35 | Policy Enforcement & Role-Based Human Approval**: Show **Scenario B (Budget Exceeded)** and **Scenario D (Duplicate Request)** flags. Switch the top-bar demo role to `REQUESTER` and try approving in **Approval Inbox** -> blocked (`403`). Switch to `ADMIN`, approve a clean request, and show automatic **Purchase Order** creation.
- **2:35 – 3:00 | Watermarked PDF & Audit Trail**: Download the generated ReportLab PO PDF (`SIMULATED — NOT A REAL PURCHASE ORDER` watermark) and open **Audit Logs** to show the immutable compliance trail.
