"""Structured dataclasses returned by the static code analysis engine."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ExtractedSymbol:
    """Represents a deterministic symbol or behavioral call site extracted from source."""

    name: str
    qualified_name: str
    symbol_type: str  # function, async_function, method, class, import, http_call, db_usage, router_mount
    file_path: str
    line_number: int
    end_line_number: int | None = None
    signature: str | None = None
    docstring: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    analysis_method: str = "STATIC_INFERRED"
    confidence: float = 1.0


@dataclass(slots=True)
class ExtractedEndpoint:
    """Represents a FastAPI / Starlette HTTP endpoint detected via AST."""

    http_method: str
    path: str
    handler_name: str
    file_path: str
    line_number: int
    end_line_number: int | None = None
    router_prefix: str = ""
    decorators: list[str] = field(default_factory=list)
    analysis_method: str = "STATIC_INFERRED"
    confidence: float = 1.0


@dataclass(slots=True)
class ParsedSourceFile:
    """Represents a classified source file and its extracted static evidence."""

    file_path: str
    language: str
    file_type: str  # source, test, config, spec, documentation, other
    line_count: int
    size_bytes: int
    content_hash: str
    content_text: str | None
    symbols: list[ExtractedSymbol] = field(default_factory=list)
    endpoints: list[ExtractedEndpoint] = field(default_factory=list)
    parse_errors: list[str] = field(default_factory=list)


@dataclass(slots=True)
class IngestionSummary:
    """Complete result of ingesting and parsing a repository snapshot."""

    root_path: str
    commit_sha: str | None
    files_scanned: int
    files_parsed: int
    total_symbols: int
    total_endpoints: int
    files: list[ParsedSourceFile] = field(default_factory=list)
