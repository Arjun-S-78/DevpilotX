"""Pydantic schemas for repository ingestion, source files, symbols, and endpoints."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class RepositoryIngestResponse(BaseModel):
    """Result summary returned after ingesting a repository snapshot."""

    analysis_run_id: UUID
    repository_id: UUID
    status: str
    commit_sha: str | None
    files_scanned: int
    files_parsed: int
    total_symbols: int
    total_endpoints: int


class SourceFileResponse(BaseModel):
    """Metadata for an indexed file in a repository."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    repository_id: UUID
    file_path: str
    language: str
    file_type: str
    line_count: int
    size_bytes: int
    content_hash: str
    parse_errors: list[str] | None = None
    updated_at: datetime


class SourceFileDetailResponse(SourceFileResponse):
    """Source file metadata paired with file text for the code explorer."""

    content_text: str | None = None


class CodeSymbolResponse(BaseModel):
    """Extracted symbol or call site with source location and evidence metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    repository_id: UUID
    source_file_id: UUID
    name: str
    qualified_name: str
    symbol_type: str
    file_path: str
    line_number: int
    end_line_number: int | None
    signature: str | None
    docstring: str | None
    metadata_json: dict[str, Any] | None = None
    analysis_method: str
    confidence: float
    verification_status: str


class CodeLine(BaseModel):
    """Single numbered source line for evidence inspection."""

    line_number: int
    text: str
    is_target: bool = False


class CodeSymbolDetailResponse(CodeSymbolResponse):
    """Detailed symbol view including surrounding source code lines as evidence."""

    snippet: list[CodeLine] = []


class EndpointResponse(BaseModel):
    """Detected FastAPI / Starlette endpoint with evidence metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    repository_id: UUID
    source_file_id: UUID
    symbol_id: UUID | None
    http_method: str
    path: str
    handler_name: str
    router_prefix: str
    file_path: str
    line_number: int
    end_line_number: int | None
    analysis_method: str
    confidence: float
