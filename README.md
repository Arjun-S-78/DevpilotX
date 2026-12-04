# DevPilot X

> **Know what your code change will break, before it ships.**

DevPilot X is an AI-assisted, evidence-first Software Engineering Intelligence Platform that analyzes repositories, builds dependency graphs, maps **ImpactTwin** business journeys to verified code evidence, and predicts the impact of code changes before deployment.

## Architecture Overview

DevPilot X is structured as a modular monolith:

- `frontend/` — React + TypeScript + Vite + Tailwind CSS developer platform
- `backend/` — FastAPI + Pydantic + SQLAlchemy 2 + Alembic + PostgreSQL (`psycopg`)
- `analysis-engine/` — Pure-Python static analysis, NetworkX graph, and ImpactTwin engine (Phases 2–5)
- `infrastructure/` — Docker, Compose, and isolated execution scripts (Phases 6–8)

## Current Milestone Status

### Phase 1 — Foundation (Completed)
- Typed runtime settings (`backend/app/core/config.py`) via `pydantic-settings`
- SQLAlchemy 2.0 relational models with UUID primary keys, foreign keys, indexes, and constraints:
  - `organizations`, `users`, `projects`, `repositories`, `analysis_runs`, `audit_logs`
- Alembic database migrations (`backend/alembic.ini`, `backend/migrations/`)
- Secure `bcrypt` password hashing, JWT authentication, RBAC guards, secret redaction, and audit logging
- Versioned `/api/v1/` REST endpoints:
  - `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`
  - `GET/POST /api/v1/projects`, `GET/PATCH/DELETE /api/v1/projects/{project_id}`
  - `POST /api/v1/repositories/connect`, `GET /api/v1/repositories/project/{project_id}`
  - `GET /api/v1/dashboard/overview`
- Frontend application with dark/light theme, Login, Registration, live Dashboard Overview, Projects, Project Details (read-only repository connection), and Settings

### Phase 2 — Repository Intelligence (Completed)
- Pure-Python `analysis-engine` (`analysis-engine/pyproject.toml`) with:
  - Safe repository discovery & file classification (`analysis-engine/parser/classifier.py`)
  - Python AST parser + Tree-sitter syntax-recovery fallback (`analysis-engine/parser/python_ast_parser.py`) extracting functions, async functions, methods, classes, imports, FastAPI endpoints (`APIRouter` prefix-aware), `requests`/`httpx` HTTP calls, and SQLAlchemy DB usage with `file_path`, `line_number`, and `STATIC_INFERRED` evidence
  - Read-only Git/local repository ingestion (`analysis-engine/parser/git_ingestor.py`) via `GitPython`
- Relational models & Alembic migration `3962b3045ae9`: `source_files`, `code_symbols`, `endpoints`
- REST endpoints:
  - `POST /api/v1/repositories/{repository_id}/ingest`
  - `GET /api/v1/repositories/{repository_id}/files`, `GET /api/v1/repositories/{repository_id}/files/{file_id}`
  - `GET /api/v1/repositories/{repository_id}/endpoints`
  - `GET /api/v1/symbols`, `GET /api/v1/symbols/{symbol_id}` (with source snippet context)
- Searchable **Repository Explorer** frontend page (`frontend/src/pages/RepositoryExplorerPage.tsx`) and live **Run Ingestion** action on Project Details

### Phase 3 — Architecture Intelligence (Completed)
- NetworkX dependency graph builder (`analysis-engine/graph/builder.py`) inferring services (directory conventions & `docker-compose.yml`), modules, functions, FastAPI endpoints, database tables, and cross-service HTTP calls (`CALLS_SERVICE`, `CALLS_HTTP`, `EXPOSES`, `READS_WRITES_DB`, `IMPORTS`, `CONTAINS`) with `STATIC_INFERRED` evidence, confidence, file path, and line numbers
- Relational models & Alembic migration `67099e40c134`: `services`, `dependencies`
- REST endpoints (`backend/app/api/v1/graph.py`): `GET /api/v1/graph`, `GET /api/v1/graph/{project_id}`, `POST /api/v1/graph/{project_id}/build` (plus automatic rebuild on repository ingestion)
- Interactive React Flow **Architecture Map** (`frontend/src/pages/ArchitectureMapPage.tsx`) with zoom, pan, minimap, node/service/relationship filters, and dependency evidence inspector

### Phase 4 — ImpactTwin (Completed)
- Deterministic YAML business journey parser & code mapper (`analysis-engine/impact/journey_mapper.py`) distinguishing `MAPPED`, `UNMAPPED`, `BROKEN`, and `UNVERIFIED` steps based on verified endpoint, symbol, parse-error, and downstream dependency evidence
- Relational models & Alembic migration `f263dff631d2`: `journeys`, `journey_steps`
- Optional AI provider abstraction (`backend/app/services/ai_service.py`) generating `AI_SUGGESTED` candidate journeys that require explicit human approval before verification
- REST endpoints (`backend/app/api/v1/journeys.py`): `GET/POST /api/v1/journeys`, `POST /api/v1/journeys/suggest`, `GET/DELETE /api/v1/journeys/{journey_id}`, `POST /api/v1/journeys/{journey_id}/validate`, `POST /api/v1/journeys/{journey_id}/approve`
- Interactive **ImpactTwin** page (`frontend/src/pages/ImpactTwinPage.tsx`) with YAML + UI builders, React Flow journey-to-code digital twin graph, human approval controls, and step evidence inspector

### Phase 5 — Change Impact Analysis (Completed)
- Deterministic Git diff/commit/branch analyzer (`analysis-engine/impact/change_analyzer.py`) matching modified line hunks to symbols and APIs, traversing the NetworkX dependency graph to downstream/upstream services & ImpactTwin business journeys, detecting missing test coverage, and computing an explainable 0–100 weighted risk score (25% API surface, 20% dependent consumers, 25% journey criticality, 20% test gap, 10% historical failure — normalized when unavailable)
- Relational models & Alembic migration `6a78f905a243`: `change_analyses`, `findings`
- REST endpoints (`backend/app/api/v1/analysis.py`): `GET/POST /api/v1/analysis`, `GET /api/v1/analysis/{analysis_id}`, `GET /api/v1/analysis/{analysis_id}/findings`
- **Change Impact Analysis** page (`frontend/src/pages/ChangeImpactPage.tsx`) with Recharts risk factor breakdown, affected journeys, verification test recommendations, and evidence-backed findings

### Phase 6 — API Contract Intelligence (Completed)
- OpenAPI 3.x YAML/JSON ingestion, `$ref` schema resolution, and breaking-change comparison engine (`analysis-engine/impact/contract_analyzer.py`) distinguishing breaking changes (removed endpoints, changed HTTP methods, removed/added required fields, field type changes, incompatible responses) from compatibility concerns
- Consumer mapping across the NetworkX architecture graph and ImpactTwin journeys + isolated timeout-bounded contract verification checks (`TEST_VERIFIED` evidence)
- Relational model & Alembic migration `7f4d8a22bd77`: `contract_tests`
- REST endpoints (`backend/app/api/v1/contracts.py`): `GET/POST /api/v1/contracts`, `POST /api/v1/contracts/compare`, `GET/POST /api/v1/contracts/tests`
- **API Contract Intelligence** page (`frontend/src/pages/ContractsPage.tsx`)

### Phase 7 — Failure Simulator & Reporting (Completed)
- Failure blast-radius predictor (`analysis-engine/impact/failure_simulator.py`) traversing NetworkX upstream consumers and ImpactTwin journeys with explicit assumptions
- Relational model & Alembic migration `9d0d7e1f01f2`: `simulation_runs`
- Approval-gated Failure Simulator REST APIs (`backend/app/api/v1/simulations.py`): `GET/POST /api/v1/simulations`, `GET /api/v1/simulations/{simulation_id}`, `POST /api/v1/simulations/{simulation_id}/execute` — strictly limited to `isolated_sandbox` targets, enforcing CPU/memory/timeout limits and separating static predictions from observed container runs
- 10-section Reporting engine (`backend/app/api/v1/reports.py`): `GET /api/v1/reports`, `GET /api/v1/reports/{report_id}`, `GET /api/v1/reports/{report_id}/download?format=markdown|json`
- **Failure Simulator** (`frontend/src/pages/FailureSimulatorPage.tsx`) and **Reports** (`frontend/src/pages/ReportsPage.tsx`) frontend pages

### Phase 8 — Final Product, E-Commerce Sample & Evaluation (Completed)
- 6-service sample e-commerce application (`samples/ecommerce-platform/`) with `auth`, `product`, `inventory`, `payment`, `order`, `notification`, `journey_checkout.yaml`, and OpenAPI v1/v2 contract specs
- 20-scenario scripted evaluation benchmark (`analysis-engine/tests/test_ecommerce_benchmark.py`) achieving `0.9744` precision, `1.0000` recall, `20/20` ImpactTwin journey hit rate, `1.0` contract accuracy, and `0.34 ms` average scenario execution time
- Docker & Nginx deployment configuration (`docker-compose.yml`, `infrastructure/docker/backend.Dockerfile`, `infrastructure/docker/frontend.Dockerfile`, `infrastructure/docker/nginx.conf`)
- Optimized Vite production chunking (`frontend/vite.config.ts`) and Playwright E2E test suite (`frontend/e2e/devpilot.spec.ts`)
- Full technical documentation in `docs/architecture.md`, `docs/deployment.md`, and `docs/benchmark_and_limitations.md`

## Local Setup & Running

### 1. Environment Configuration
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
By default, `.env.example` uses a local SQLite database (`sqlite:///./devpilot_dev.db`) so you can run immediately without a PostgreSQL server, and includes a commented `postgresql+psycopg://` connection string for PostgreSQL.

### 2. Backend (using existing `.venv`)
```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .\analysis-engine
.\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
.\.venv\Scripts\uvicorn.exe backend.app.main:app --reload --port 8000
```

### 3. Frontend
```powershell
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run dev
```
Open `http://localhost:5173`. Vite proxies `/api` and `/health` requests to `http://127.0.0.1:8000`.

### 4. Running Tests
```powershell
.\.venv\Scripts\python.exe -m pytest analysis-engine\tests -v
.\.venv\Scripts\python.exe -m pytest backend\tests -v
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run test:e2e
```

### 5. Documentation
- [Architecture Overview](docs/architecture.md)
- [Deployment & Operations](docs/deployment.md)
- [20-Scenario Benchmark & Honest Limitations](docs/benchmark_and_limitations.md)
"# DevpilotX" 
