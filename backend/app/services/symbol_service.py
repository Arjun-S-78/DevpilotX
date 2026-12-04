"""Query services for searchable code explorer, symbols, source files, and endpoints."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.models.code_symbol import CodeSymbol
from backend.app.models.endpoint import Endpoint
from backend.app.models.project import Project
from backend.app.models.source_file import SourceFile
from backend.app.models.user import User
from backend.app.schemas.code import (
    CodeLine,
    CodeSymbolDetailResponse,
    CodeSymbolResponse,
    EndpointResponse,
    SourceFileDetailResponse,
    SourceFileResponse,
)
from backend.app.services.ingestion_service import get_repository_for_user


def list_repository_files(
    db: Session,
    user: User,
    repository_id: UUID,
    *,
    language: str | None = None,
    q: str | None = None,
) -> list[SourceFileResponse]:
    """List classified source files for a repository."""
    repo = get_repository_for_user(db, user, repository_id)
    stmt = select(SourceFile).where(SourceFile.repository_id == repo.id)
    if language:
        stmt = stmt.where(SourceFile.language == language)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(SourceFile.file_path.ilike(pattern))
    files = db.scalars(stmt.order_by(SourceFile.file_path.asc())).all()
    return [SourceFileResponse.model_validate(item) for item in files]


def get_repository_file_detail(
    db: Session,
    user: User,
    repository_id: UUID,
    file_id: UUID,
) -> SourceFileDetailResponse:
    """Fetch a single source file including its indexed source code."""
    repo = get_repository_for_user(db, user, repository_id)
    source_file = db.scalar(
        select(SourceFile).where(
            SourceFile.id == file_id,
            SourceFile.repository_id == repo.id,
        )
    )
    if source_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source file not found.")
    return SourceFileDetailResponse.model_validate(source_file)


def list_repository_endpoints(
    db: Session,
    user: User,
    repository_id: UUID,
) -> list[EndpointResponse]:
    """List FastAPI / Starlette endpoints extracted from a repository."""
    repo = get_repository_for_user(db, user, repository_id)
    endpoints = db.scalars(
        select(Endpoint)
        .where(Endpoint.repository_id == repo.id)
        .order_by(Endpoint.path.asc(), Endpoint.http_method.asc())
    ).all()
    return [EndpointResponse.model_validate(ep) for ep in endpoints]


def search_symbols(
    db: Session,
    user: User,
    *,
    project_id: UUID | None = None,
    repository_id: UUID | None = None,
    symbol_type: str | None = None,
    q: str | None = None,
    limit: int = 100,
) -> list[CodeSymbolResponse]:
    """Search extracted symbols across the user's organization with optional filters."""
    stmt = (
        select(CodeSymbol)
        .join(Project, Project.id == CodeSymbol.project_id)
        .where(Project.organization_id == user.organization_id)
    )
    if project_id:
        stmt = stmt.where(CodeSymbol.project_id == project_id)
    if repository_id:
        stmt = stmt.where(CodeSymbol.repository_id == repository_id)
    if symbol_type:
        stmt = stmt.where(CodeSymbol.symbol_type == symbol_type)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                CodeSymbol.name.ilike(pattern),
                CodeSymbol.qualified_name.ilike(pattern),
                CodeSymbol.file_path.ilike(pattern),
                CodeSymbol.signature.ilike(pattern),
            )
        )

    rows = db.scalars(
        stmt.order_by(CodeSymbol.file_path.asc(), CodeSymbol.line_number.asc()).limit(min(limit, 250))
    ).all()
    return [CodeSymbolResponse.model_validate(row) for row in rows]


def get_symbol_detail(db: Session, user: User, symbol_id: UUID) -> CodeSymbolDetailResponse:
    """Fetch a symbol along with numbered source lines surrounding its definition."""
    symbol = db.scalar(
        select(CodeSymbol)
        .join(Project, Project.id == CodeSymbol.project_id)
        .where(
            CodeSymbol.id == symbol_id,
            Project.organization_id == user.organization_id,
        )
    )
    if symbol is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symbol not found.")

    source_file = db.get(SourceFile, symbol.source_file_id)
    snippet: list[CodeLine] = []
    if source_file and source_file.content_text:
        lines = source_file.content_text.splitlines()
        start_line = max(1, symbol.line_number - 6)
        end_line = min(len(lines), (symbol.end_line_number or symbol.line_number) + 8)
        for line_no in range(start_line, end_line + 1):
            snippet.append(
                CodeLine(
                    line_number=line_no,
                    text=lines[line_no - 1],
                    is_target=(line_no == symbol.line_number),
                )
            )

    base = CodeSymbolResponse.model_validate(symbol)
    return CodeSymbolDetailResponse(**base.model_dump(), snippet=snippet)
