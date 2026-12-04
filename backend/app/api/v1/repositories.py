"""Repository connection REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user, require_roles
from backend.app.models.user import User
from backend.app.schemas.code import (
    EndpointResponse,
    RepositoryIngestResponse,
    SourceFileDetailResponse,
    SourceFileResponse,
)
from backend.app.schemas.repository import RepositoryConnectRequest, RepositoryResponse
from backend.app.services.ingestion_service import ingest_repository
from backend.app.services.repository_service import (
    connect_repository,
    delete_repository,
    list_repositories_for_project,
)
from backend.app.services.symbol_service import (
    get_repository_file_detail,
    list_repository_endpoints,
    list_repository_files,
)

router = APIRouter()


@router.post("/connect", response_model=RepositoryResponse, status_code=status.HTTP_201_CREATED)
def connect_repo(
    payload: RepositoryConnectRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> RepositoryResponse:
    """Connect a read-only GitHub, Git, or local repository to a project."""
    return connect_repository(db, current_user, payload)


@router.get("/project/{project_id}", response_model=list[RepositoryResponse])
def list_project_repos(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RepositoryResponse]:
    """List repositories connected to a specific project."""
    return list_repositories_for_project(db, current_user, project_id)


@router.delete("/{repository_id}", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_repository(
    repository_id: UUID,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> Response:
    """Remove a connected repository and rebuild project architecture."""
    delete_repository(db, current_user, repository_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{repository_id}/ingest", response_model=RepositoryIngestResponse)
def trigger_repository_ingestion(
    repository_id: UUID,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> RepositoryIngestResponse:
    """Ingest and statically analyze a connected repository in read-only mode."""
    return ingest_repository(db, current_user, repository_id)


@router.get("/{repository_id}/files", response_model=list[SourceFileResponse])
def get_repository_files(
    repository_id: UUID,
    language: str | None = Query(default=None),
    q: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SourceFileResponse]:
    """List discovered and classified files for an ingested repository."""
    return list_repository_files(db, current_user, repository_id, language=language, q=q)


@router.get("/{repository_id}/files/{file_id}", response_model=SourceFileDetailResponse)
def get_repository_file(
    repository_id: UUID,
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SourceFileDetailResponse:
    """Retrieve a specific source file's content for code inspection."""
    return get_repository_file_detail(db, current_user, repository_id, file_id)


@router.get("/{repository_id}/endpoints", response_model=list[EndpointResponse])
def get_repository_endpoints(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EndpointResponse]:
    """List FastAPI / Starlette endpoints extracted from a repository."""
    return list_repository_endpoints(db, current_user, repository_id)
