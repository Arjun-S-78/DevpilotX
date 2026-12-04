"""Change Impact Analysis REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user, require_roles
from backend.app.models.user import User
from backend.app.schemas.analysis import (
    ChangeAnalysisCreateRequest,
    ChangeAnalysisDetailResponse,
    ChangeAnalysisResponse,
    FindingResponse,
)
from backend.app.services.analysis_service import (
    get_change_analysis_detail,
    list_analysis_findings,
    list_change_analyses,
    run_change_impact_analysis,
)

router = APIRouter()


@router.get("", response_model=list[ChangeAnalysisResponse])
def get_analyses(
    project_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChangeAnalysisResponse]:
    """List Change Impact Analysis runs in the user's organization."""
    return list_change_analyses(db, current_user, project_id=project_id)


@router.post("", response_model=ChangeAnalysisDetailResponse, status_code=status.HTTP_201_CREATED)
def create_analysis(
    payload: ChangeAnalysisCreateRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> ChangeAnalysisDetailResponse:
    """Analyze a Git commit, branch comparison, PR, or unified diff for downstream impact."""
    return run_change_impact_analysis(db, current_user, payload)


@router.get("/{analysis_id}", response_model=ChangeAnalysisDetailResponse)
def get_analysis(
    analysis_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChangeAnalysisDetailResponse:
    """Retrieve full Change Impact report including risk factors and findings."""
    return get_change_analysis_detail(db, current_user, analysis_id)


@router.get("/{analysis_id}/findings", response_model=list[FindingResponse])
def get_analysis_findings(
    analysis_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FindingResponse]:
    """List evidence-backed findings for a Change Impact Analysis."""
    return list_analysis_findings(db, current_user, analysis_id)
