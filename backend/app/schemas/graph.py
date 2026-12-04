"""Pydantic schemas for Architecture Intelligence graph, services, and dependency edges."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ServiceResponse(BaseModel):
    """Discovered service node persisted in PostgreSQL."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    repository_id: UUID | None
    service_key: str
    name: str
    service_type: str
    root_path: str
    entry_file: str | None
    line_number: int
    evidence_type: str
    confidence: float


class GraphNodeResponse(BaseModel):
    """Architecture node serialized for React Flow visualization."""

    node_id: str
    label: str
    node_type: str
    service_key: str | None = None
    file_path: str | None = None
    line_number: int | None = None
    metadata: dict[str, Any] = {}
    position_x: float = 0.0
    position_y: float = 0.0


class GraphEdgeResponse(BaseModel):
    """Architecture dependency edge carrying source evidence."""

    edge_id: str
    source_id: str
    target_id: str
    source_label: str
    target_label: str
    source_type: str
    target_type: str
    relationship_type: str
    evidence_type: str
    confidence: float
    file_path: str | None = None
    line_number: int | None = None
    metadata: dict[str, Any] = {}


class ArchitectureGraphResponse(BaseModel):
    """Complete interactive architecture graph payload for a project."""

    project_id: UUID
    services: list[ServiceResponse]
    nodes: list[GraphNodeResponse]
    edges: list[GraphEdgeResponse]
    stats: dict[str, Any]


class ProjectGraphSummary(BaseModel):
    """High-level architecture summary per project for GET /api/v1/graph."""

    project_id: UUID
    project_name: str
    services_count: int
    dependencies_count: int
