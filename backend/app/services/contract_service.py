"""API Contract Intelligence service: OpenAPI ingestion, breaking-change comparison, isolated testing."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from analysis_engine.impact.contract_analyzer import (
    compare_openapi_specs,
    parse_openapi_spec,
    run_isolated_contract_checks,
)
from backend.app.models.contract_test import ContractTest
from backend.app.models.endpoint import Endpoint
from backend.app.models.journey import Journey
from backend.app.models.project import Project
from backend.app.models.user import User
from backend.app.schemas.contract import (
    ContractCompareRequest,
    ContractIngestRequest,
    ContractRunTestRequest,
    ContractTestResponse,
)
from backend.app.services.audit_service import record_audit_log
from backend.app.services.graph_service import _compute_graph_for_project
from backend.app.services.project_service import get_project_for_user


def _detect_format(spec_text: str) -> str:
    return "json" if spec_text.strip().startswith("{") else "yaml"


def _load_journeys_for_consumer_map(db: Session, project_id: UUID) -> list[dict]:
    journeys = db.scalars(
        select(Journey)
        .options(selectinload(Journey.steps))
        .where(Journey.project_id == project_id, Journey.approval_status == "approved")
    ).all()
    return [
        {
            "name": j.name,
            "criticality": j.criticality,
            "steps": [
                {
                    "name": s.name,
                    "expected_endpoint": s.expected_endpoint,
                    "file_path": s.file_path,
                    "line_number": s.line_number,
                }
                for s in j.steps
            ],
        }
        for j in journeys
    ]


def ingest_contract_spec(db: Session, user: User, payload: ContractIngestRequest) -> ContractTestResponse:
    """Validate and store an OpenAPI YAML/JSON contract specification."""
    project = get_project_for_user(db, user, payload.project_id)
    try:
        parsed = parse_openapi_spec(payload.spec_text)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    info = parsed.get("info") or {}
    version = str(info.get("version") or "1.0.0")
    paths = parsed.get("paths") or {}

    recommended = []
    for path, methods in paths.items():
        if not isinstance(methods, dict):
            continue
        for m in methods:
            if m.lower() in {"get", "post", "put", "patch", "delete"}:
                recommended.append(
                    {
                        "name": f"Schema contract test: {m.upper()} {path}",
                        "method": m.upper(),
                        "path": path,
                        "priority": "medium",
                        "reason": "Verify route presence and response schema compliance.",
                    }
                )

    contract = ContractTest(
        project_id=project.id,
        created_by_id=user.id,
        name=payload.name.strip(),
        service_name=payload.service_name.strip() if payload.service_name else None,
        spec_format=_detect_format(payload.spec_text),
        target_version=version,
        target_spec_text=payload.spec_text,
        status="ingested",
        is_breaking=False,
        recommended_tests=recommended,
        evidence_method="STATIC_INFERRED",
    )
    db.add(contract)
    db.flush()

    record_audit_log(
        db,
        action="contract.ingest",
        resource_type="contract_test",
        resource_id=contract.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project.id,
        details={"name": contract.name, "version": version},
    )
    db.commit()
    db.refresh(contract)
    return ContractTestResponse.model_validate(contract)


def compare_contracts(db: Session, user: User, payload: ContractCompareRequest) -> ContractTestResponse:
    """Compare base vs target OpenAPI specs, detect breaking changes, and map consumers."""
    project = get_project_for_user(db, user, payload.project_id)
    graph_result = _compute_graph_for_project(db, project.id)
    journeys = _load_journeys_for_consumer_map(db, project.id)

    try:
        comp = compare_openapi_specs(
            base_spec_text=payload.base_spec_text,
            target_spec_text=payload.target_spec_text,
            graph_result=graph_result,
            journeys=journeys,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    breaking_json = [
        {
            "severity": f.severity,
            "change_type": f.change_type,
            "http_method": f.http_method,
            "path": f.path,
            "field_path": f.field_path,
            "message": f.message,
            "affected_consumers": f.affected_consumers,
            "evidence_method": f.evidence_method,
            "confidence": f.confidence,
        }
        for f in comp.breaking_changes
    ]
    warnings_json = [
        {
            "severity": f.severity,
            "change_type": f.change_type,
            "http_method": f.http_method,
            "path": f.path,
            "field_path": f.field_path,
            "message": f.message,
            "affected_consumers": f.affected_consumers,
            "evidence_method": f.evidence_method,
            "confidence": f.confidence,
        }
        for f in comp.compatibility_warnings
    ]

    contract = ContractTest(
        project_id=project.id,
        created_by_id=user.id,
        name=payload.name.strip(),
        service_name=payload.service_name.strip() if payload.service_name else None,
        spec_format=_detect_format(payload.target_spec_text),
        base_version=comp.base_version,
        target_version=comp.target_version,
        base_spec_text=payload.base_spec_text,
        target_spec_text=payload.target_spec_text,
        status="breaking" if comp.is_breaking else "compatible",
        is_breaking=comp.is_breaking,
        breaking_changes=breaking_json,
        compatibility_warnings=warnings_json,
        affected_consumers=comp.affected_consumers,
        recommended_tests=comp.recommended_tests,
        evidence_method="STATIC_INFERRED",
    )
    db.add(contract)
    db.flush()

    record_audit_log(
        db,
        action="contract.compare",
        resource_type="contract_test",
        resource_id=contract.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project.id,
        details={
            "is_breaking": comp.is_breaking,
            "breaking_count": len(breaking_json),
            "warnings_count": len(warnings_json),
        },
    )
    db.commit()
    db.refresh(contract)
    return ContractTestResponse.model_validate(contract)


def execute_contract_tests(db: Session, user: User, payload: ContractRunTestRequest) -> ContractTestResponse:
    """Execute contract verification checks in an isolated timeout-bounded worker."""
    contract = db.scalar(
        select(ContractTest)
        .join(Project, Project.id == ContractTest.project_id)
        .where(ContractTest.id == payload.contract_id, Project.organization_id == user.organization_id)
    )
    if contract is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contract test record not found.")

    endpoints = db.scalars(select(Endpoint).where(Endpoint.project_id == contract.project_id)).all()
    endpoint_dicts = [
        {
            "http_method": ep.http_method,
            "path": ep.path,
            "handler_name": ep.handler_name,
            "file_path": ep.file_path,
            "line_number": ep.line_number,
        }
        for ep in endpoints
    ]

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(
            run_isolated_contract_checks,
            target_spec_text=contract.target_spec_text,
            ingested_endpoints=endpoint_dicts,
        )
        try:
            results = future.result(timeout=payload.timeout_seconds)
        except FuturesTimeoutError as exc:
            raise HTTPException(
                status_code=status.HTTP_408_REQUEST_TIMEOUT,
                detail="Isolated contract test execution timed out.",
            ) from exc

    all_passed = bool(results) and all(r["status"] == "passed" for r in results)
    contract.execution_results = results
    contract.status = "passed" if all_passed else "failed"
    contract.evidence_method = "TEST_VERIFIED" if all_passed else "STATIC_INFERRED"
    contract.last_executed_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        action="contract.test_execute",
        resource_type="contract_test",
        resource_id=contract.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=contract.project_id,
        details={"status": contract.status, "checks_count": len(results)},
    )
    db.commit()
    db.refresh(contract)
    return ContractTestResponse.model_validate(contract)


def list_contracts(db: Session, user: User, project_id: UUID | None = None) -> list[ContractTestResponse]:
    """List OpenAPI contracts and comparisons scoped to the user's organization."""
    stmt = (
        select(ContractTest)
        .join(Project, Project.id == ContractTest.project_id)
        .where(Project.organization_id == user.organization_id)
    )
    if project_id:
        get_project_for_user(db, user, project_id)
        stmt = stmt.where(ContractTest.project_id == project_id)

    rows = db.scalars(stmt.order_by(ContractTest.created_at.desc())).all()
    return [ContractTestResponse.model_validate(row) for row in rows]
