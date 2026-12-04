"""Architecture Intelligence REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user, require_roles
from backend.app.models.user import User
from backend.app.schemas.graph import ArchitectureGraphResponse, ProjectGraphSummary
from backend.app.services.graph_service import (
    get_project_graph,
    list_org_graph_summaries,
    rebuild_project_graph,
)
from backend.app.services.project_service import get_project_for_user

router = APIRouter()


@router.get("", response_model=list[ProjectGraphSummary])
def list_architecture_graphs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectGraphSummary]:
    """List discovered service and dependency counts for every project in the workspace."""
    return list_org_graph_summaries(db, current_user)


@router.get("/{project_id}", response_model=ArchitectureGraphResponse)
def read_project_graph(
    project_id: UUID,
    node_types: str | None = Query(default=None, description="Comma-separated node types filter"),
    service_key: str | None = Query(default=None),
    relationship_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ArchitectureGraphResponse:
    """Return the interactive NetworkX architecture graph with relationship evidence."""
    parsed_types = [t.strip() for t in node_types.split(",") if t.strip()] if node_types else None
    return get_project_graph(
        db,
        current_user,
        project_id,
        node_types=parsed_types,
        service_key=service_key,
        relationship_type=relationship_type,
        search=search,
    )


@router.post("/{project_id}/build", response_model=ArchitectureGraphResponse)
def build_project_graph(
    project_id: UUID,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> ArchitectureGraphResponse:
    """Rebuild and persist the NetworkX dependency graph from ingested repository evidence."""
    project = get_project_for_user(db, current_user, project_id)
    rebuild_project_graph(db, project.id, user=current_user, commit=True)
    return get_project_graph(db, current_user, project.id)
