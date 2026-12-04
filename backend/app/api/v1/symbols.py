"""Searchable code symbol explorer REST endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_user
from backend.app.models.user import User
from backend.app.schemas.code import CodeSymbolDetailResponse, CodeSymbolResponse
from backend.app.services.symbol_service import get_symbol_detail, search_symbols

router = APIRouter()


@router.get("", response_model=list[CodeSymbolResponse])
def list_symbols(
    project_id: UUID | None = Query(default=None),
    repository_id: UUID | None = Query(default=None),
    symbol_type: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CodeSymbolResponse]:
    """Search extracted functions, classes, imports, HTTP calls, and DB usage."""
    return search_symbols(
        db,
        current_user,
        project_id=project_id,
        repository_id=repository_id,
        symbol_type=symbol_type,
        q=q,
        limit=limit,
    )


@router.get("/{symbol_id}", response_model=CodeSymbolDetailResponse)
def read_symbol_detail(
    symbol_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CodeSymbolDetailResponse:
    """Return symbol metadata and surrounding source lines as evidence."""
    return get_symbol_detail(db, current_user, symbol_id)
