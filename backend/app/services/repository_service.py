"""Repository connection service (read-only metadata and secret redaction)."""

from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.security import redact_secrets
from backend.app.models.repository import Repository
from backend.app.models.user import User
from backend.app.schemas.repository import RepositoryConnectRequest, RepositoryResponse
from backend.app.services.audit_service import record_audit_log
from backend.app.services.project_service import get_project_for_user


def connect_repository(db: Session, user: User, payload: RepositoryConnectRequest) -> RepositoryResponse:
    """Register a read-only repository connection on a project."""
    project = get_project_for_user(db, user, payload.project_id)

    sanitized_url = redact_secrets(payload.repo_url.strip()) if payload.repo_url else None
    cleaned_local_path = payload.local_path.strip() if payload.local_path else None

    connection_status = "connected"
    status_message = "Read-only repository connection registered. Ready for ingestion."

    if payload.provider == "local" and cleaned_local_path:
        target = Path(cleaned_local_path)
        if not target.exists() or not target.is_dir():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The specified local repository directory does not exist.",
            )
        status_message = "Local directory verified in read-only mode."

    repository = Repository(
        project_id=project.id,
        name=payload.name.strip(),
        provider=payload.provider,
        repo_url=sanitized_url,
        local_path=cleaned_local_path,
        default_branch=payload.default_branch.strip(),
        access_mode="read_only",
        connection_status=connection_status,
        status_message=status_message,
    )
    db.add(repository)
    db.flush()

    record_audit_log(
        db,
        action="repository.connect",
        resource_type="repository",
        resource_id=repository.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project.id,
        details={
            "provider": repository.provider,
            "name": repository.name,
            "access_mode": repository.access_mode,
        },
    )
    db.commit()
    db.refresh(repository)
    return RepositoryResponse.model_validate(repository)


def list_repositories_for_project(db: Session, user: User, project_id: UUID) -> list[RepositoryResponse]:
    """List repositories attached to a project."""
    project = get_project_for_user(db, user, project_id)
    repos = db.scalars(
        select(Repository)
        .where(Repository.project_id == project.id)
        .order_by(Repository.created_at.desc())
    ).all()
    return [RepositoryResponse.model_validate(repo) for repo in repos]


def delete_repository(db: Session, user: User, repository_id: UUID) -> None:
    """Disconnect a repository and refresh the project's architecture graph."""
    from backend.app.services.graph_service import rebuild_project_graph
    from backend.app.services.ingestion_service import get_repository_for_user

    repo = get_repository_for_user(db, user, repository_id)
    project_id = repo.project_id
    record_audit_log(
        db,
        action="repository.disconnect",
        resource_type="repository",
        resource_id=repo.id,
        user_id=user.id,
        organization_id=user.organization_id,
        project_id=project_id,
        details={"name": repo.name},
    )
    db.delete(repo)
    db.flush()
    rebuild_project_graph(db, project_id, user=None, commit=False)
    db.commit()
