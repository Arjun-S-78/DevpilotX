"""Dashboard overview REST endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.user import User
from backend.app.schemas.project import DashboardOverviewResponse
from backend.app.services.project_service import get_dashboard_overview

router = APIRouter()


@router.get("/overview", response_model=DashboardOverviewResponse)
def read_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardOverviewResponse:
    """Return real database-backed platform overview metrics."""
    return get_dashboard_overview(db, current_user)
