# NiyamSetu

FSSAI registration and licence readiness guidance for a fictional small food manufacturer (EY Techathon 7.0, Challenge III).

> **Guidance only, not an approval.** NiyamSetu never submits to government, never claims approval, and uses synthetic data only. See [docs/PROJECT_RULES.md](docs/PROJECT_RULES.md).

## Phase 1 Foundation

This repository currently contains the Phase 1 skeleton:

- `docs/PROJECT_RULES.md` — non-negotiable project rules
- `backend/` — FastAPI app exposing `GET /health` with pytest smoke test
- `frontend/` — React + Vite + TypeScript + Tailwind UI displaying API health status with Vitest component tests
- `docker-compose.yml` — starts both services bound to `127.0.0.1`

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend health check: `http://localhost:8000/health`

## Run Locally (without Docker)

### Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Run Tests

### Backend

```bash
cd backend
pytest
```

### Frontend

```bash
cd frontend
npm test
```
