"""ImpactTwin business journey service: creation, YAML parsing, validation, and human approval."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from analysis_engine.impact.journey_mapper import parse_journey_yaml, validate_journey_steps
from analysis_engine.impact.models import JourneyEndpointCandidate, JourneyStepInput
from backend.app.models.code_symbol import CodeSymbol
from backend.app.models.endpoint import Endpoint
from backend.app.models.journey import Journey
from backend.app.models.journey_step import JourneyStep
from backend.app.models.source_file import SourceFile
from backend.app.models.user import User
from backend.app.schemas.journey import (
    JourneyApprovalRequest,
    JourneyCreateRequest,
    JourneyResponse,
    JourneySuggestRequest,
    JourneyValidationSummaryResponse,
)
from backend.app.services.ai_service import AIProvider
from backend.app.services.audit_service import record_audit_log
from backend.app.services.graph_service import _compute_graph_for_project
from backend.app.services.project_service import get_project_for_user


def _build_endpoint_candidates(db: Session, project_id: UUID) -> list[JourneyEndpointCandidate]:
    graph_result = _compute_graph_for_project(db, project_id)
    service_by_file = {
        node.file_path: node.service_key
        for node in graph_result.nodes
        if node.node_type == "module" and node.file_path
    }
    parse_error_files = {
        sf.id
        for sf in db.scalars(select(SourceFile).where(SourceFile.project_id == project_id)).all()
        if sf.parse_errors
    }
    symbol_conf_map = {
        sym.id: sym.confidence
        for sym in db.scalars(select(CodeSymbol).where(CodeSymbol.project_id == project_id)).all()
    }
    endpoints = db.scalars(select(Endpoint).where(Endpoint.project_id == project_id)).all()

    candidates: list[JourneyEndpointCandidate] = []
    for ep in endpoints:
        conf = ep.confidence
        if ep.symbol_id and ep.symbol_id in symbol_conf_map:
            conf = min(conf, symbol_conf_map[ep.symbol_id])
        candidates.append(
            JourneyEndpointCandidate(
                endpoint_id=str(ep.id),
                symbol_id=str(ep.symbol_id) if ep.symbol_id else None,
                http_method=ep.http_method,
                path=ep.path,
                handler_name=ep.handler_name,
                file_path=ep.file_path,
                line_number=ep.line_number,
                service_key=service_by_file.get(ep.file_path),
                has_parse_errors=ep.source_file_id in parse_error_files,
                confidence=conf,
            )
        )
    return candidates


def _run_validation_for_journey(db: Session, journey: Journey) -> JourneyValidationSummaryResponse:
    graph_result = _compute_graph_for_project(db, journey.project_id)
    candidates = _build_endpoint_candidates(db, journey.project_id)

    step_inputs = [
        JourneyStepInput(
            step_order=step.step_order,
            name=step.name,
            expected_endpoint=step.expected_endpoint,
            expected_http_method=step.expected_http_method,
            expected_service=step.expected_service,
        )
        for step in sorted(journey.steps, key=lambda s: s.step_order)
    ]

    validation = validate_journey_steps(
        steps=step_inputs,
        endpoints=candidates,
        graph_edges=graph_result.edges,
        approval_status=journey.approval_status,
    )

    step_by_order = {step.step_order: step for step in journey.steps}
    for res in validation.step_results:
        step_row = step_by_order.get(res.step_order)
        if step_row is None:
            continue
        step_row.mapping_status = res.mapping_status
        step_row.endpoint_id = UUID(res.endpoint_id) if res.endpoint_id else None
        step_row.symbol_id = UUID(res.symbol_id) if res.symbol_id else None
        step_row.service_key = res.service_key
        step_row.file_path = res.file_path
        step_row.line_number = res.line_number
        step_row.evidence_method = res.evidence_method
        step_row.confidence = res.confidence
        step_row.evidence_details = res.details

    journey.status = validation.overall_status
    journey.last_validated_at = datetime.now(timezone.utc)
    if journey.approval_status == "approved":
        journey.evidence_method = "STATIC_INFERRED"

    db.flush()
    return JourneyValidationSummaryResponse(
        journey=JourneyResponse.model_validate(journey),
        mapped_count=validation.mapped_count,
        unmapped_count=validation.unmapped_count,
        broken_count=validation.broken_count,
        unverified_count=validation.unverified_count,
    )


def create_journey(db: Session, user: User, payload: JourneyCreateRequest) -> JourneyResponse:
    """Create a business journey from YAML or UI inputs and immediately validate its mappings."""
    project = get_project_for_user(db, user, payload.project_id)

    if payload.yaml_content and payload.yaml_content.strip():
        try:
            parsed = parse_journey_yaml(payload.yaml_content)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        journey_name = parsed.name
        criticality = parsed.criticality
        description = parsed.description or payload.description
        definition_source = "yaml"
        step_inputs = parsed.steps
    else:
        journey_name = (payload.name or "").strip()
        criticality = payload.criticality
        description = payload.description.strip() if payload.description else None
        definition_source = "ui"
        step_inputs = [
            JourneyStepInput(
                step_order=idx,
                name=step.name.strip(),
                expected_endpoint=step.endpoint.strip(),
                expected_http_method=step.http_method.strip().upper() if step.http_method else None,
                expected_service=step.service.strip() if step.service else None,
            )
            for idx, step in enumerate(payload.steps or [], start=1)
        ]

    journey = Journey(
        project_id=project.id,
        created_by_id=user.id,
        name=journey_name,
        description=description,
        criticality=criticality,
        definition_source=definition_source,
        yaml_content=payload.yaml_content,
        status="unverified",
        is_ai_suggested=False,
        approval_status="approved",
        approved_by_id=user.id,
        approved_at=datetime.now(timezone.utc),
        evidence_method="STATIC_INFERRED",
    )
    db.add(journey)
    db.flush()

    for step in step_inputs:
        db.add(
            JourneyStep(
                journey_id=journey.id,
                project_id=project.id,
                step_order=step.step_order,
                name=step.name,
                expected_endpoint=step.expected_endpoint,
                expected_http_method=step.expected_http_method,
                expected_service=step.expected_service,
                mapping_status="UNVERIFIED",
                evidence_method="STATIC_INFERRED",
                confidence=0.0,
            )
        )
    db.flush()
    db.refresh(journey)

    _run_validation_for_journey(db, journey)
    record_audit_log(
        db,
        action="journey.create",
        resource_type="journey",
        resource_id=journey.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project.id,
        details={"name": journey.name, "source": definition_source, "status": journey.status},
    )
    db.commit()
    db.refresh(journey)
    return JourneyResponse.model_validate(journey)


def list_journeys(db: Session, user: User, project_id: UUID | None = None) -> list[JourneyResponse]:
    """List ImpactTwin journeys scoped to the user's organization."""
    from backend.app.models.project import Project

    stmt = (
        select(Journey)
        .options(selectinload(Journey.steps))
        .join(Project, Project.id == Journey.project_id)
        .where(Project.organization_id == user.organization_id)
    )
    if project_id:
        get_project_for_user(db, user, project_id)
        stmt = stmt.where(Journey.project_id == project_id)
    rows = db.scalars(stmt.order_by(Journey.created_at.desc())).all()
    return [JourneyResponse.model_validate(row) for row in rows]


def get_journey_for_user(db: Session, user: User, journey_id: UUID) -> Journey:
    """Fetch a single journey and enforce organization ownership."""
    from backend.app.models.project import Project

    journey = db.scalar(
        select(Journey)
        .options(selectinload(Journey.steps))
        .join(Project, Project.id == Journey.project_id)
        .where(Journey.id == journey_id, Project.organization_id == user.organization_id)
    )
    if journey is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Journey not found.")
    return journey


def validate_journey(db: Session, user: User, journey_id: UUID) -> JourneyValidationSummaryResponse:
    """Validate all steps of a journey against current static code and graph evidence."""
    journey = get_journey_for_user(db, user, journey_id)
    summary = _run_validation_for_journey(db, journey)
    record_audit_log(
        db,
        action="journey.validate",
        resource_type="journey",
        resource_id=journey.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=journey.project_id,
        details={"status": journey.status, "mapped": summary.mapped_count, "broken": summary.broken_count},
    )
    db.commit()
    db.refresh(journey)
    summary.journey = JourneyResponse.model_validate(journey)
    return summary


def suggest_journey(db: Session, user: User, payload: JourneySuggestRequest) -> JourneyResponse:
    """Generate an AI-suggested candidate journey requiring explicit human approval."""
    project = get_project_for_user(db, user, payload.project_id)
    candidates = _build_endpoint_candidates(db, project.id)
    if not candidates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ingest at least one repository with endpoints before generating journey suggestions.",
        )

    graph_result = _compute_graph_for_project(db, project.id)
    service_edges = [
        {"source": e.source_label, "target": e.target_label, "type": e.relationship_type}
        for e in graph_result.edges
        if e.relationship_type in {"CALLS_SERVICE", "CALLS_HTTP"}
    ]
    endpoint_dicts = [
        {
            "http_method": c.http_method,
            "path": c.path,
            "handler_name": c.handler_name,
            "service_key": c.service_key,
        }
        for c in candidates
    ]

    draft = AIProvider().suggest_journey_from_architecture(
        project_name=project.name,
        endpoints=endpoint_dicts,
        service_edges=service_edges,
        focus_hint=payload.focus_hint,
    )
    if draft is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unable to synthesize a journey suggestion.")

    journey = Journey(
        project_id=project.id,
        created_by_id=user.id,
        name=draft.name,
        description=draft.description,
        criticality=draft.criticality if draft.criticality in {"low", "medium", "high", "critical"} else "high",
        definition_source="ai_suggested",
        status="unverified",
        is_ai_suggested=True,
        approval_status="pending_approval",
        evidence_method="AI_SUGGESTED",
    )
    db.add(journey)
    db.flush()

    for idx, step in enumerate(draft.steps, start=1):
        db.add(
            JourneyStep(
                journey_id=journey.id,
                project_id=project.id,
                step_order=idx,
                name=str(step["name"]),
                expected_endpoint=str(step["endpoint"]),
                expected_http_method=step.get("http_method"),
                expected_service=step.get("service"),
                mapping_status="UNVERIFIED",
                evidence_method="AI_SUGGESTED",
                confidence=0.4,
                evidence_details={
                    "reason": "AI-suggested draft awaiting human approval.",
                    "provider": draft.provider_used,
                },
            )
        )

    record_audit_log(
        db,
        action="journey.ai_suggest",
        resource_type="journey",
        resource_id=journey.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project.id,
        details={"provider": draft.provider_used, "approval_status": "pending_approval"},
    )
    db.commit()
    db.refresh(journey)
    return JourneyResponse.model_validate(journey)


def review_suggested_journey(
    db: Session,
    user: User,
    journey_id: UUID,
    payload: JourneyApprovalRequest,
) -> JourneyResponse:
    """Explicitly approve or reject an AI-suggested journey before deterministic verification."""
    journey = get_journey_for_user(db, user, journey_id)

    if payload.decision == "approve":
        journey.approval_status = "approved"
        journey.approved_by_id = user.id
        journey.approved_at = datetime.now(timezone.utc)
        _run_validation_for_journey(db, journey)
    else:
        journey.approval_status = "rejected"
        journey.approved_by_id = user.id
        journey.approved_at = datetime.now(timezone.utc)
        journey.status = "unverified"

    record_audit_log(
        db,
        action=f"journey.{payload.decision}",
        resource_type="journey",
        resource_id=journey.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=journey.project_id,
        details={"approval_status": journey.approval_status, "status": journey.status},
    )
    db.commit()
    db.refresh(journey)
    return JourneyResponse.model_validate(journey)


def delete_journey(db: Session, user: User, journey_id: UUID) -> None:
    """Delete an ImpactTwin journey."""
    journey = get_journey_for_user(db, user, journey_id)
    record_audit_log(
        db,
        action="journey.delete",
        resource_type="journey",
        resource_id=journey.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=journey.project_id,
        details={"name": journey.name},
    )
    db.delete(journey)
    db.commit()
