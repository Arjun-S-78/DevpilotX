"""ImpactTwin business journey REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user, require_roles
from backend.app.models.user import User
from backend.app.schemas.journey import (
    JourneyApprovalRequest,
    JourneyCreateRequest,
    JourneyResponse,
    JourneySuggestRequest,
    JourneyValidationSummaryResponse,
)
from backend.app.services.journey_service import (
    create_journey,
    delete_journey,
    get_journey_for_user,
    list_journeys,
    review_suggested_journey,
    suggest_journey,
    validate_journey,
)

router = APIRouter()


@router.get("", response_model=list[JourneyResponse])
def get_journeys(
    project_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[JourneyResponse]:
    """List ImpactTwin business journeys in the user's organization."""
    return list_journeys(db, current_user, project_id=project_id)


@router.post("", response_model=JourneyResponse, status_code=status.HTTP_201_CREATED)
def create_business_journey(
    payload: JourneyCreateRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> JourneyResponse:
    """Define a business journey via UI or YAML and validate mappings against code."""
    return create_journey(db, current_user, payload)


@router.post("/suggest", response_model=JourneyResponse, status_code=status.HTTP_201_CREATED)
def suggest_business_journey(
    payload: JourneySuggestRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> JourneyResponse:
    """Generate an AI-suggested journey draft requiring human approval."""
    return suggest_journey(db, current_user, payload)


@router.get("/{journey_id}", response_model=JourneyResponse)
def get_business_journey(
    journey_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JourneyResponse:
    """Retrieve a single ImpactTwin journey and its mapped steps."""
    journey = get_journey_for_user(db, current_user, journey_id)
    return JourneyResponse.model_validate(journey)


@router.post("/{journey_id}/validate", response_model=JourneyValidationSummaryResponse)
def validate_business_journey(
    journey_id: UUID,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> JourneyValidationSummaryResponse:
    """Validate journey steps against current ingested code and dependency graph."""
    return validate_journey(db, current_user, journey_id)


@router.post("/{journey_id}/approve", response_model=JourneyResponse)
def approve_suggested_journey(
    journey_id: UUID,
    payload: JourneyApprovalRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> JourneyResponse:
    """Explicitly approve or reject an AI-suggested journey."""
    return review_suggested_journey(db, current_user, journey_id, payload)


@router.delete("/{journey_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_journey(
    journey_id: UUID,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an ImpactTwin journey."""
    delete_journey(db, current_user, journey_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
