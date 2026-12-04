"""Change Impact Analysis orchestration service."""

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from analysis_engine.impact.change_analyzer import (
    EndpointRecord,
    JourneyRecord,
    SymbolRecord,
    analyze_change_impact,
    extract_git_diff_from_repo,
)
from backend.app.models.analysis_run import AnalysisRun
from backend.app.models.change_analysis import ChangeAnalysis
from backend.app.models.code_symbol import CodeSymbol
from backend.app.models.endpoint import Endpoint
from backend.app.models.finding import Finding
from backend.app.models.journey import Journey
from backend.app.models.project import Project
from backend.app.models.source_file import SourceFile
from backend.app.models.user import User
from backend.app.schemas.analysis import (
    ChangeAnalysisCreateRequest,
    ChangeAnalysisDetailResponse,
    ChangeAnalysisResponse,
    FindingResponse,
)
from backend.app.services.ai_service import AIProvider
from backend.app.services.audit_service import record_audit_log
from backend.app.services.graph_service import _compute_graph_for_project
from backend.app.services.ingestion_service import REPOS_WORKSPACE_DIR, get_repository_for_user
from backend.app.services.project_service import get_project_for_user


def _resolve_diff_text(db: Session, user: User, payload: ChangeAnalysisCreateRequest) -> str:
    if payload.diff_text and payload.diff_text.strip():
        return payload.diff_text

    if not payload.repository_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide diff_text or select a repository.",
        )

    repo = get_repository_for_user(db, user, payload.repository_id)
    if repo.project_id != payload.project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repository does not belong to the selected project.",
        )

    repo_dir = Path(repo.local_path) if repo.provider == "local" and repo.local_path else (REPOS_WORKSPACE_DIR / str(repo.id))
    if not repo_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repository snapshot not found locally. Run repository ingestion first or paste a unified diff.",
        )

    try:
        return extract_git_diff_from_repo(
            repo_dir,
            analysis_type=payload.analysis_type,
            base_ref=payload.base_ref,
            head_ref=payload.head_ref,
            commit_sha=payload.commit_sha,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


def run_change_impact_analysis(
    db: Session,
    user: User,
    payload: ChangeAnalysisCreateRequest,
) -> ChangeAnalysisDetailResponse:
    """Execute deterministic change impact analysis and persist results + findings."""
    project = get_project_for_user(db, user, payload.project_id)
    diff_text = _resolve_diff_text(db, user, payload)

    run = AnalysisRun(
        project_id=project.id,
        repository_id=payload.repository_id,
        triggered_by_id=user.id,
        run_type="change_impact",
        status="running",
        commit_sha=payload.commit_sha,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()

    graph_result = _compute_graph_for_project(db, project.id)
    db_symbols = db.scalars(select(CodeSymbol).where(CodeSymbol.project_id == project.id)).all()
    db_endpoints = db.scalars(select(Endpoint).where(Endpoint.project_id == project.id)).all()
    db_files = db.scalars(select(SourceFile).where(SourceFile.project_id == project.id)).all()
    db_journeys = db.scalars(
        select(Journey)
        .options(selectinload(Journey.steps))
        .where(Journey.project_id == project.id, Journey.approval_status == "approved")
    ).all()

    symbol_records = [
        SymbolRecord(
            symbol_id=str(s.id),
            name=s.name,
            qualified_name=s.qualified_name,
            symbol_type=s.symbol_type,
            file_path=s.file_path,
            line_number=s.line_number,
            end_line_number=s.end_line_number,
        )
        for s in db_symbols
    ]
    endpoint_records = [
        EndpointRecord(
            endpoint_id=str(ep.id),
            http_method=ep.http_method,
            path=ep.path,
            handler_name=ep.handler_name,
            file_path=ep.file_path,
            line_number=ep.line_number,
            end_line_number=ep.end_line_number,
        )
        for ep in db_endpoints
    ]
    journey_records = [
        JourneyRecord(
            journey_id=str(j.id),
            name=j.name,
            criticality=j.criticality,
            steps=[
                {
                    "step_id": str(st.id),
                    "name": st.name,
                    "expected_endpoint": st.expected_endpoint,
                    "endpoint_id": str(st.endpoint_id) if st.endpoint_id else None,
                    "file_path": st.file_path,
                    "line_number": st.line_number,
                    "service_key": st.service_key,
                }
                for st in j.steps
            ],
        )
        for j in db_journeys
    ]
    test_file_paths = [sf.file_path for sf in db_files if sf.file_type == "test"]

    result = analyze_change_impact(
        diff_text=diff_text,
        graph_result=graph_result,
        symbols=symbol_records,
        endpoints=endpoint_records,
        journeys=journey_records,
        test_file_paths=test_file_paths,
        historical_failure_rate=None,
    )

    ai_summary = None
    if payload.include_ai_summary:
        ai_summary = AIProvider().explain_change_impact(
            risk_score=result.risk_score,
            risk_category=result.risk_category,
            modified_files=result.modified_files,
            affected_services=result.affected_services,
            affected_journeys=result.affected_journeys,
            missing_tests=result.missing_tests,
        )

    risk_factors_json = [
        {
            "name": rf.name,
            "weight": rf.weight,
            "available": rf.available,
            "raw_score": rf.raw_score,
            "normalized_weight": rf.normalized_weight,
            "weighted_contribution": rf.weighted_contribution,
            "explanation": rf.explanation,
        }
        for rf in result.risk_factors
    ]

    analysis = ChangeAnalysis(
        project_id=project.id,
        repository_id=payload.repository_id,
        analysis_run_id=run.id,
        created_by_id=user.id,
        title=payload.title.strip(),
        analysis_type=payload.analysis_type,
        base_ref=payload.base_ref,
        head_ref=payload.head_ref,
        commit_sha=payload.commit_sha,
        diff_excerpt=diff_text[:10000],
        risk_score=result.risk_score,
        risk_category=result.risk_category,
        confidence=result.confidence,
        modified_files=result.modified_files,
        changed_symbols=result.changed_symbols,
        affected_apis=result.affected_apis,
        affected_services=result.affected_services,
        affected_journeys=result.affected_journeys,
        missing_tests=result.missing_tests,
        unresolved_dependencies=result.unresolved_dependencies,
        recommended_tests=result.recommended_tests,
        risk_factors=risk_factors_json,
        ai_summary=ai_summary,
    )
    db.add(analysis)
    db.flush()

    for f in result.findings:
        db.add(
            Finding(
                project_id=project.id,
                change_analysis_id=analysis.id,
                title=f.title[:255],
                description=f.description,
                severity=f.severity,
                category=f.category,
                evidence_source=f.evidence_source,
                file_path=f.file_path,
                line_number=f.line_number,
                confidence=f.confidence,
                analysis_method=f.analysis_method,
                verification_status=f.verification_status,
                metadata_json=f.metadata,
            )
        )

    now = datetime.now(timezone.utc)
    run.status = "completed"
    run.completed_at = now
    run.summary_json = {
        "risk_score": result.risk_score,
        "risk_category": result.risk_category,
        "modified_files": len(result.modified_files),
        "affected_journeys": len(result.affected_journeys),
        "findings_count": len(result.findings),
    }

    record_audit_log(
        db,
        action="analysis.change_impact",
        resource_type="change_analysis",
        resource_id=analysis.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project.id,
        details={
            "analysis_type": analysis.analysis_type,
            "risk_score": analysis.risk_score,
            "risk_category": analysis.risk_category,
        },
    )
    db.commit()
    return get_change_analysis_detail(db, user, analysis.id)


def list_change_analyses(db: Session, user: User, project_id: UUID | None = None) -> list[ChangeAnalysisResponse]:
    """List Change Impact Analyses scoped to the user's organization."""
    stmt = (
        select(ChangeAnalysis)
        .join(Project, Project.id == ChangeAnalysis.project_id)
        .where(Project.organization_id == user.organization_id)
    )
    if project_id:
        get_project_for_user(db, user, project_id)
        stmt = stmt.where(ChangeAnalysis.project_id == project_id)

    rows = db.scalars(stmt.order_by(ChangeAnalysis.created_at.desc())).all()
    return [ChangeAnalysisResponse.model_validate(row) for row in rows]


def get_change_analysis_detail(db: Session, user: User, analysis_id: UUID) -> ChangeAnalysisDetailResponse:
    """Fetch a Change Impact Analysis along with its findings."""
    analysis = db.scalar(
        select(ChangeAnalysis)
        .options(selectinload(ChangeAnalysis.findings))
        .join(Project, Project.id == ChangeAnalysis.project_id)
        .where(ChangeAnalysis.id == analysis_id, Project.organization_id == user.organization_id)
    )
    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Change analysis not found.")
    return ChangeAnalysisDetailResponse.model_validate(analysis)


def list_analysis_findings(db: Session, user: User, analysis_id: UUID) -> list[FindingResponse]:
    """Return evidence-backed findings for a Change Impact Analysis."""
    detail = get_change_analysis_detail(db, user, analysis_id)
    return detail.findings
