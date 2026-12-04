"""Project management and dashboard overview service."""

import re
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.app.models.analysis_run import AnalysisRun
from backend.app.models.change_analysis import ChangeAnalysis
from backend.app.models.code_symbol import CodeSymbol
from backend.app.models.endpoint import Endpoint
from backend.app.models.journey import Journey
from backend.app.models.project import Project
from backend.app.models.repository import Repository
from backend.app.models.user import User
from backend.app.schemas.project import (
    AnalysisRunSummary,
    DashboardOverviewResponse,
    ProjectCreateRequest,
    ProjectDetailResponse,
    ProjectResponse,
    ProjectUpdateRequest,
)
from backend.app.schemas.repository import RepositoryResponse
from backend.app.services.audit_service import record_audit_log


def _slugify_project(name: str) -> str:
    """Create a URL-safe slug from a project name."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return cleaned or "project"


def _unique_project_slug(db: Session, organization_id: UUID, name: str) -> str:
    """Ensure project slug uniqueness within an organization."""
    base_slug = _slugify_project(name)
    exists = db.scalar(
        select(Project).where(
            Project.organization_id == organization_id,
            Project.slug == base_slug,
        )
    )
    if exists is None:
        return base_slug
    return f"{base_slug}-{uuid4().hex[:6]}"


def _to_project_response(project: Project, analysis_runs_count: int) -> ProjectResponse:
    """Serialize a Project ORM model into ProjectResponse."""
    return ProjectResponse(
        id=project.id,
        name=project.name,
        slug=project.slug,
        description=project.description,
        criticality=project.criticality,
        default_branch=project.default_branch,
        organization_id=project.organization_id,
        owner_id=project.owner_id,
        created_at=project.created_at,
        updated_at=project.updated_at,
        repositories=[RepositoryResponse.model_validate(repo) for repo in project.repositories],
        analysis_runs_count=analysis_runs_count,
    )


def create_project(db: Session, user: User, payload: ProjectCreateRequest) -> ProjectResponse:
    """Create a new project inside the user's organization."""
    project = Project(
        name=payload.name.strip(),
        slug=_unique_project_slug(db, user.organization_id, payload.name),
        description=payload.description.strip() if payload.description else None,
        criticality=payload.criticality,
        default_branch=payload.default_branch.strip(),
        organization_id=user.organization_id,
        owner_id=user.id,
    )
    db.add(project)
    db.flush()

    record_audit_log(
        db,
        action="project.create",
        resource_type="project",
        resource_id=project.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project.id,
        details={"name": project.name, "criticality": project.criticality},
    )
    db.commit()
    db.refresh(project)
    return _to_project_response(project, analysis_runs_count=0)


def list_projects(db: Session, user: User) -> list[ProjectResponse]:
    """List all projects belonging to the authenticated user's organization."""
    projects = db.scalars(
        select(Project)
        .options(selectinload(Project.repositories))
        .where(Project.organization_id == user.organization_id)
        .order_by(Project.created_at.desc())
    ).all()

    run_counts = dict(
        db.execute(
            select(AnalysisRun.project_id, func.count(AnalysisRun.id))
            .join(Project, Project.id == AnalysisRun.project_id)
            .where(Project.organization_id == user.organization_id)
            .group_by(AnalysisRun.project_id)
        ).all()
    )

    return [_to_project_response(project, int(run_counts.get(project.id, 0))) for project in projects]


def get_project_for_user(db: Session, user: User, project_id: UUID) -> Project:
    """Fetch a project and enforce organization scoping."""
    project = db.scalar(
        select(Project)
        .options(selectinload(Project.repositories), selectinload(Project.analysis_runs))
        .where(
            Project.id == project_id,
            Project.organization_id == user.organization_id,
        )
    )
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    return project


def get_project_detail(db: Session, user: User, project_id: UUID) -> ProjectDetailResponse:
    """Return detailed project info, repositories, and analysis run history."""
    project = get_project_for_user(db, user, project_id)
    sorted_runs = sorted(project.analysis_runs, key=lambda run: run.created_at, reverse=True)
    return ProjectDetailResponse(
        id=project.id,
        name=project.name,
        slug=project.slug,
        description=project.description,
        criticality=project.criticality,
        default_branch=project.default_branch,
        organization_id=project.organization_id,
        owner_id=project.owner_id,
        created_at=project.created_at,
        updated_at=project.updated_at,
        repositories=[RepositoryResponse.model_validate(repo) for repo in project.repositories],
        analysis_runs_count=len(sorted_runs),
        analysis_runs=[AnalysisRunSummary.model_validate(run) for run in sorted_runs[:20]],
    )


def update_project(db: Session, user: User, project_id: UUID, payload: ProjectUpdateRequest) -> ProjectResponse:
    """Update project configuration fields."""
    project = get_project_for_user(db, user, project_id)
    updates: dict[str, str | None] = {}

    if payload.name is not None:
        project.name = payload.name.strip()
        updates["name"] = project.name
    if payload.description is not None:
        project.description = payload.description.strip() or None
        updates["description"] = project.description
    if payload.criticality is not None:
        project.criticality = payload.criticality
        updates["criticality"] = project.criticality
    if payload.default_branch is not None:
        project.default_branch = payload.default_branch.strip()
        updates["default_branch"] = project.default_branch

    record_audit_log(
        db,
        action="project.update",
        resource_type="project",
        resource_id=project.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project.id,
        details={"updated_fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(project)
    return _to_project_response(project, analysis_runs_count=len(project.analysis_runs))


def delete_project(db: Session, user: User, project_id: UUID) -> None:
    """Delete a project if the user is an admin or the project owner."""
    project = get_project_for_user(db, user, project_id)
    if user.role != "admin" and project.owner_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace admins or the project owner can delete a project.",
        )

    record_audit_log(
        db,
        action="project.delete",
        resource_type="project",
        resource_id=project.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=None,
        details={"deleted_project_id": str(project.id), "name": project.name},
    )
    db.delete(project)
    db.commit()


def get_dashboard_overview(db: Session, user: User) -> DashboardOverviewResponse:
    """Compute real organization-level dashboard metrics from stored records."""
    org_id = user.organization_id

    total_projects = db.scalar(
        select(func.count(Project.id)).where(Project.organization_id == org_id)
    ) or 0

    repositories_connected = db.scalar(
        select(func.count(Repository.id))
        .join(Project, Project.id == Repository.project_id)
        .where(Project.organization_id == org_id)
    ) or 0

    repositories_analyzed = db.scalar(
        select(func.count(Repository.id))
        .join(Project, Project.id == Repository.project_id)
        .where(
            Project.organization_id == org_id,
            Repository.last_synced_at.is_not(None),
        )
    ) or 0

    active_analysis_runs = db.scalar(
        select(func.count(AnalysisRun.id))
        .join(Project, Project.id == AnalysisRun.project_id)
        .where(
            Project.organization_id == org_id,
            AnalysisRun.status.in_(("queued", "running")),
        )
    ) or 0

    recent_runs = db.scalars(
        select(AnalysisRun)
        .join(Project, Project.id == AnalysisRun.project_id)
        .where(Project.organization_id == org_id)
        .order_by(AnalysisRun.created_at.desc())
        .limit(10)
    ).all()

    symbol_components = db.scalar(
        select(func.count(CodeSymbol.id))
        .join(Project, Project.id == CodeSymbol.project_id)
        .where(
            Project.organization_id == org_id,
            CodeSymbol.symbol_type.in_(("function", "async_function", "method", "class")),
        )
    ) or 0

    endpoint_components = db.scalar(
        select(func.count(Endpoint.id))
        .join(Project, Project.id == Endpoint.project_id)
        .where(Project.organization_id == org_id)
    ) or 0

    affected_journeys = db.scalar(
        select(func.count(Journey.id))
        .join(Project, Project.id == Journey.project_id)
        .where(
            Project.organization_id == org_id,
            Journey.status.in_(("broken", "unmapped")),
        )
    ) or 0

    high_risk_changes = db.scalar(
        select(func.count(ChangeAnalysis.id))
        .join(Project, Project.id == ChangeAnalysis.project_id)
        .where(
            Project.organization_id == org_id,
            ChangeAnalysis.risk_category.in_(("high", "critical")),
        )
    ) or 0

    risk_rows = db.execute(
        select(ChangeAnalysis.risk_category, func.count(ChangeAnalysis.id))
        .join(Project, Project.id == ChangeAnalysis.project_id)
        .where(Project.organization_id == org_id)
        .group_by(ChangeAnalysis.risk_category)
    ).all()
    risk_distribution = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for cat, count in risk_rows:
        if cat in risk_distribution:
            risk_distribution[cat] = int(count)

    journey_rows = db.execute(
        select(Journey.status, func.count(Journey.id))
        .join(Project, Project.id == Journey.project_id)
        .where(Project.organization_id == org_id)
        .group_by(Journey.status)
    ).all()
    journey_status_counts = {"mapped": 0, "unmapped": 0, "broken": 0, "unverified": 0}
    for st, count in journey_rows:
        if st in journey_status_counts:
            journey_status_counts[st] = int(count)

    return DashboardOverviewResponse(
        total_projects=int(total_projects),
        repositories_connected=int(repositories_connected),
        repositories_analyzed=int(repositories_analyzed),
        architecture_components=int(symbol_components) + int(endpoint_components),
        active_analysis_runs=int(active_analysis_runs),
        high_risk_changes=int(high_risk_changes),
        affected_business_journeys=int(affected_journeys),
        risk_distribution=risk_distribution,
        journey_status_counts=journey_status_counts,
        recent_analyses=[AnalysisRunSummary.model_validate(run) for run in recent_runs],
    )
