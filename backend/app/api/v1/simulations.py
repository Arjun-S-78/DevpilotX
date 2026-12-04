"""Failure Simulator REST endpoints with explicit approval gate."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user, require_roles
from backend.app.models.user import User
from backend.app.schemas.simulation import (
    SimulationCreateRequest,
    SimulationExecuteRequest,
    SimulationRunResponse,
)
from backend.app.services.simulation_service import (
    create_simulation_plan,
    execute_simulation,
    get_simulation_for_user,
    list_simulations,
)

router = APIRouter()


@router.get("", response_model=list[SimulationRunResponse])
def get_simulations(
    project_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SimulationRunResponse]:
    """List controlled failure simulations for the workspace."""
    return list_simulations(db, current_user, project_id=project_id)


@router.post("", response_model=SimulationRunResponse, status_code=status.HTTP_201_CREATED)
def plan_simulation(
    payload: SimulationCreateRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> SimulationRunResponse:
    """Create a failure simulation plan with static blast-radius predictions (awaiting approval)."""
    return create_simulation_plan(db, current_user, payload)


@router.get("/{simulation_id}", response_model=SimulationRunResponse)
def get_simulation(
    simulation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SimulationRunResponse:
    """Retrieve a single simulation run."""
    sim = get_simulation_for_user(db, current_user, simulation_id)
    return SimulationRunResponse.model_validate(sim)


@router.post("/{simulation_id}/execute", response_model=SimulationRunResponse)
def run_simulation(
    simulation_id: UUID,
    payload: SimulationExecuteRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> SimulationRunResponse:
    """Approve/reject and execute an isolated failure simulation."""
    return execute_simulation(db, current_user, simulation_id, payload)
