# DevPilot X Deployment & Operations Guide

## Option 1: Docker Compose (Recommended for Production / PostgreSQL)

1. Copy `.env.example` to `.env` and set a strong `SECRET_KEY` and PostgreSQL credentials:
   ```bash
   cp .env.example .env
   ```
2. Build and start PostgreSQL, FastAPI backend (with automatic Alembic migrations), and Nginx-served React frontend:
   ```bash
   docker compose up --build -d
   ```
3. Verify services:
   - Frontend: `http://localhost:5173`
   - Backend Health: `http://localhost:8000/health`
   - OpenAPI Docs: `http://localhost:8000/docs`

## Option 2: Local Development (Windows / Linux)

### Backend
```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .\analysis-engine
.\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
.\.venv\Scripts\uvicorn.exe backend.app.main:app --reload --port 8000
```

### Frontend
```powershell
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run dev
```

## Security Checklist
- Never commit `.env` or secrets to Git.
- Always replace default `SECRET_KEY` before production deployment.
- Keep `AI_PROVIDER=none` unless explicitly providing a scoped API key via environment variables.
- Failure Simulator targets are restricted to `isolated_sandbox`; production URLs and environments are rejected at schema validation and database check-constraint levels.
