"""API Contract Intelligence REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user, require_roles
from backend.app.models.user import User
from backend.app.schemas.contract import (
    ContractCompareRequest,
    ContractIngestRequest,
    ContractRunTestRequest,
    ContractTestResponse,
)
from backend.app.services.contract_service import (
    compare_contracts,
    execute_contract_tests,
    ingest_contract_spec,
    list_contracts,
)

router = APIRouter()


@router.get("", response_model=list[ContractTestResponse])
def get_contracts(
    project_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ContractTestResponse]:
    """List stored OpenAPI contracts and comparison records."""
    return list_contracts(db, current_user, project_id=project_id)


@router.post("", response_model=ContractTestResponse, status_code=status.HTTP_201_CREATED)
def create_contract(
    payload: ContractIngestRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> ContractTestResponse:
    """Ingest an OpenAPI YAML or JSON contract specification."""
    return ingest_contract_spec(db, current_user, payload)


@router.post("/compare", response_model=ContractTestResponse, status_code=status.HTTP_201_CREATED)
def compare_contract_specs(
    payload: ContractCompareRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> ContractTestResponse:
    """Compare base vs target OpenAPI specs to detect breaking changes and map consumers."""
    return compare_contracts(db, current_user, payload)


@router.get("/tests", response_model=list[ContractTestResponse])
def get_contract_tests(
    project_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ContractTestResponse]:
    """List contract test suites and execution results."""
    return list_contracts(db, current_user, project_id=project_id)


@router.post("/tests", response_model=ContractTestResponse)
def run_contract_tests(
    payload: ContractRunTestRequest,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
) -> ContractTestResponse:
    """Run isolated contract verification tests with timeout protection."""
    return execute_contract_tests(db, current_user, payload)
