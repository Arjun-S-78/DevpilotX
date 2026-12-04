"""Structured dataclasses representing architecture services, nodes, and dependency edges."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class GraphInputFile:
    """Minimal source file input consumed by the graph builder."""

    repository_id: str
    repository_name: str
    file_path: str
    language: str
    file_type: str
    content_text: str | None = None


@dataclass(slots=True)
class GraphInputSymbol:
    """Minimal symbol input consumed by the graph builder."""

    repository_id: str
    file_path: str
    name: str
    qualified_name: str
    symbol_type: str
    line_number: int
    signature: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    analysis_method: str = "STATIC_INFERRED"
    confidence: float = 1.0


@dataclass(slots=True)
class GraphInputEndpoint:
    """Minimal endpoint input consumed by the graph builder."""

    repository_id: str
    file_path: str
    http_method: str
    path: str
    handler_name: str
    line_number: int
    analysis_method: str = "STATIC_INFERRED"
    confidence: float = 1.0


@dataclass(slots=True)
class DiscoveredService:
    """A logical or microservice unit inferred from repository structure or compose specs."""

    key: str
    name: str
    service_type: str  # api, library, external, database
    repository_id: str | None = None
    root_path: str = ""
    entry_file: str | None = None
    line_number: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)
    evidence_type: str = "STATIC_INFERRED"
    confidence: float = 1.0


@dataclass(slots=True)
class GraphNode:
    """Node in the NetworkX architecture dependency graph."""

    node_id: str
    label: str
    node_type: str  # service, module, function, endpoint, database
    service_key: str | None = None
    file_path: str | None = None
    line_number: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GraphEdge:
    """Directed relationship edge with source evidence metadata."""

    edge_id: str
    source_id: str
    target_id: str
    source_label: str
    target_label: str
    source_type: str
    target_type: str
    relationship_type: str  # CONTAINS, EXPOSES, IMPORTS, READS_WRITES_DB, CALLS_HTTP, CALLS_SERVICE
    evidence_type: str = "STATIC_INFERRED"
    confidence: float = 1.0
    file_path: str | None = None
    line_number: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ArchitectureGraphResult:
    """Full architecture discovery and NetworkX dependency graph output."""

    services: list[DiscoveredService] = field(default_factory=list)
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)
