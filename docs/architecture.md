# DevPilot X Architecture

## Modular Monolith Design

DevPilot X separates presentation, HTTP orchestration, persistence, and deterministic static analysis into clear boundaries:

```
frontend/ (React 19 + TypeScript + Tailwind + React Flow + Recharts)
   │  REST (/api/v1/*) via Axios + JWT Bearer Auth
   ▼
backend/ (FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic + PostgreSQL)
   ├── api/v1/      → Versioned HTTP route handlers & RBAC guards
   ├── core/        → Settings, database engine, bcrypt/JWT security, secret redaction
   ├── models/      → 14 relational tables with UUID PKs, FKs, indexes, constraints
   ├── schemas/     → Strict request/response validation contracts
   └── services/    → Orchestration, audit logging, optional AI abstraction
          │
          ▼
analysis-engine/ (Pure Python, framework-agnostic)
   ├── parser/      → Safe file classification, Python AST + Tree-sitter fallback, GitPython
   ├── graph/       → NetworkX MultiDiGraph builder with line-level evidence
   └── impact/      → ImpactTwin YAML/code mapper, diff risk scorer, OpenAPI comparator, failure predictor
```

## Evidence & Trust System

Every extracted symbol, architecture edge, ImpactTwin step, and impact finding records:
- `analysis_method` / `evidence_type`: `STATIC_INFERRED`, `TEST_VERIFIED`, or `AI_SUGGESTED`
- `confidence`: deterministic score in `[0.0, 1.0]`
- `file_path` and `line_number` where available
- `verification_status` / `approval_status`

AI suggestions are strictly optional (`AI_PROVIDER=none` by default), never alter deterministic risk scores, and require explicit human approval before becoming active ImpactTwin workflows.

## Relational Schema Summary

- Identity & Audit: `organizations`, `users`, `audit_logs`
- Projects & Ingestion: `projects`, `repositories`, `analysis_runs`, `source_files`, `code_symbols`, `endpoints`
- Architecture & ImpactTwin: `services`, `dependencies`, `journeys`, `journey_steps`
- Intelligence & Reliability: `change_analyses`, `findings`, `contract_tests`, `simulation_runs`
