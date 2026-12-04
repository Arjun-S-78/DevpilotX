"""Architecture Intelligence service orchestrating NetworkX graph construction and persistence."""

from collections import defaultdict
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from analysis_engine.graph.builder import build_architecture_graph
from analysis_engine.graph.models import (
    ArchitectureGraphResult,
    GraphInputEndpoint,
    GraphInputFile,
    GraphInputSymbol,
)
from backend.app.models.code_symbol import CodeSymbol
from backend.app.models.dependency import Dependency
from backend.app.models.endpoint import Endpoint
from backend.app.models.project import Project
from backend.app.models.repository import Repository
from backend.app.models.service import Service
from backend.app.models.source_file import SourceFile
from backend.app.models.user import User
from backend.app.schemas.graph import (
    ArchitectureGraphResponse,
    GraphEdgeResponse,
    GraphNodeResponse,
    ProjectGraphSummary,
    ServiceResponse,
)
from backend.app.services.audit_service import record_audit_log
from backend.app.services.project_service import get_project_for_user

_COLUMN_X = {
    "service": 60.0,
    "module": 360.0,
    "endpoint": 680.0,
    "function": 1000.0,
    "database": 1320.0,
}


def _compute_graph_for_project(db: Session, project_id: UUID) -> ArchitectureGraphResult:
    repos = {
        repo.id: repo.name
        for repo in db.scalars(select(Repository).where(Repository.project_id == project_id)).all()
    }
    source_files = db.scalars(select(SourceFile).where(SourceFile.project_id == project_id)).all()
    symbols = db.scalars(select(CodeSymbol).where(CodeSymbol.project_id == project_id)).all()
    endpoints = db.scalars(select(Endpoint).where(Endpoint.project_id == project_id)).all()

    input_files = [
        GraphInputFile(
            repository_id=str(sf.repository_id),
            repository_name=repos.get(sf.repository_id, "repository"),
            file_path=sf.file_path,
            language=sf.language,
            file_type=sf.file_type,
            content_text=sf.content_text,
        )
        for sf in source_files
    ]
    input_symbols = [
        GraphInputSymbol(
            repository_id=str(sym.repository_id),
            file_path=sym.file_path,
            name=sym.name,
            qualified_name=sym.qualified_name,
            symbol_type=sym.symbol_type,
            line_number=sym.line_number,
            signature=sym.signature,
            metadata=sym.metadata_json or {},
            analysis_method=sym.analysis_method,
            confidence=sym.confidence,
        )
        for sym in symbols
    ]
    input_endpoints = [
        GraphInputEndpoint(
            repository_id=str(ep.repository_id),
            file_path=ep.file_path,
            http_method=ep.http_method,
            path=ep.path,
            handler_name=ep.handler_name,
            line_number=ep.line_number,
            analysis_method=ep.analysis_method,
            confidence=ep.confidence,
        )
        for ep in endpoints
    ]

    return build_architecture_graph(
        files=input_files,
        symbols=input_symbols,
        endpoints=input_endpoints,
    )


def rebuild_project_graph(
    db: Session,
    project_id: UUID,
    *,
    user: User | None = None,
    commit: bool = True,
) -> ArchitectureGraphResult:
    """Recompute the NetworkX architecture graph and persist services and dependencies."""
    graph_result = _compute_graph_for_project(db, project_id)

    db.execute(delete(Dependency).where(Dependency.project_id == project_id))
    db.execute(delete(Service).where(Service.project_id == project_id))
    db.flush()

    for svc in graph_result.services:
        repo_uuid = UUID(svc.repository_id) if svc.repository_id else None
        db.add(
            Service(
                project_id=project_id,
                repository_id=repo_uuid,
                service_key=svc.key,
                name=svc.name,
                service_type=svc.service_type,
                root_path=svc.root_path,
                entry_file=svc.entry_file,
                line_number=svc.line_number,
                metadata_json=svc.metadata,
                evidence_type=svc.evidence_type,
                confidence=svc.confidence,
            )
        )

    for edge in graph_result.edges:
        db.add(
            Dependency(
                project_id=project_id,
                source_node_id=edge.source_id,
                target_node_id=edge.target_id,
                source_label=edge.source_label[:255],
                target_label=edge.target_label[:255],
                source_type=edge.source_type,
                target_type=edge.target_type,
                relationship_type=edge.relationship_type,
                evidence_type=edge.evidence_type,
                confidence=edge.confidence,
                file_path=edge.file_path,
                line_number=edge.line_number,
                metadata_json=edge.metadata,
            )
        )

    if user is not None:
        record_audit_log(
            db,
            action="architecture.graph_build",
            resource_type="project",
            resource_id=project_id,
            user_id=user.id,
            organization_id=user.organization_id,
            project_id=project_id,
            details={
                "total_services": len(graph_result.services),
                "total_nodes": len(graph_result.nodes),
                "total_edges": len(graph_result.edges),
            },
        )

    if commit:
        db.commit()
    return graph_result


def _assign_layered_positions(nodes: list[GraphNodeResponse]) -> None:
    """Assign deterministic layered coordinates per node type for React Flow."""
    row_counters: dict[str, int] = defaultdict(int)
    for node in nodes:
        col_x = _COLUMN_X.get(node.node_type, 680.0)
        row_idx = row_counters[node.node_type]
        row_counters[node.node_type] += 1
        node.position_x = col_x
        node.position_y = 60.0 + row_idx * 105.0


def get_project_graph(
    db: Session,
    user: User,
    project_id: UUID,
    *,
    node_types: list[str] | None = None,
    service_key: str | None = None,
    relationship_type: str | None = None,
    search: str | None = None,
) -> ArchitectureGraphResponse:
    """Return the filtered interactive architecture graph for a project."""
    project = get_project_for_user(db, user, project_id)
    graph_result = _compute_graph_for_project(db, project.id)

    persisted_services = db.scalars(
        select(Service).where(Service.project_id == project.id).order_by(Service.name.asc())
    ).all()
    if not persisted_services and graph_result.services:
        rebuild_project_graph(db, project.id, user=None, commit=True)
        persisted_services = db.scalars(
            select(Service).where(Service.project_id == project.id).order_by(Service.name.asc())
        ).all()

    allowed_types = {t.strip() for t in (node_types or []) if t.strip()}
    search_lower = search.strip().lower() if search else ""

    filtered_nodes: list[GraphNodeResponse] = []
    for node in graph_result.nodes:
        if allowed_types and node.node_type not in allowed_types:
            continue
        if service_key and node.service_key != service_key and node.node_type != "database":
            continue
        if search_lower and search_lower not in node.label.lower() and search_lower not in (node.file_path or "").lower():
            continue
        filtered_nodes.append(
            GraphNodeResponse(
                node_id=node.node_id,
                label=node.label,
                node_type=node.node_type,
                service_key=node.service_key,
                file_path=node.file_path,
                line_number=node.line_number,
                metadata=node.metadata,
            )
        )

    visible_node_ids = {node.node_id for node in filtered_nodes}
    filtered_edges: list[GraphEdgeResponse] = []
    for edge in graph_result.edges:
        if edge.source_id not in visible_node_ids or edge.target_id not in visible_node_ids:
            continue
        if relationship_type and edge.relationship_type != relationship_type:
            continue
        filtered_edges.append(
            GraphEdgeResponse(
                edge_id=edge.edge_id,
                source_id=edge.source_id,
                target_id=edge.target_id,
                source_label=edge.source_label,
                target_label=edge.target_label,
                source_type=edge.source_type,
                target_type=edge.target_type,
                relationship_type=edge.relationship_type,
                evidence_type=edge.evidence_type,
                confidence=edge.confidence,
                file_path=edge.file_path,
                line_number=edge.line_number,
                metadata=edge.metadata,
            )
        )

    _assign_layered_positions(filtered_nodes)

    return ArchitectureGraphResponse(
        project_id=project.id,
        services=[ServiceResponse.model_validate(svc) for svc in persisted_services],
        nodes=filtered_nodes,
        edges=filtered_edges,
        stats=graph_result.stats,
    )


def list_org_graph_summaries(db: Session, user: User) -> list[ProjectGraphSummary]:
    """Summarize service and dependency counts per project in the user's organization."""
    projects = db.scalars(
        select(Project)
        .where(Project.organization_id == user.organization_id)
        .order_by(Project.created_at.desc())
    ).all()

    service_counts = dict(
        db.execute(
            select(Service.project_id, func.count(Service.id))
            .join(Project, Project.id == Service.project_id)
            .where(Project.organization_id == user.organization_id)
            .group_by(Service.project_id)
        ).all()
    )
    dep_counts = dict(
        db.execute(
            select(Dependency.project_id, func.count(Dependency.id))
            .join(Project, Project.id == Dependency.project_id)
            .where(Project.organization_id == user.organization_id)
            .group_by(Dependency.project_id)
        ).all()
    )

    return [
        ProjectGraphSummary(
            project_id=p.id,
            project_name=p.name,
            services_count=int(service_counts.get(p.id, 0)),
            dependencies_count=int(dep_counts.get(p.id, 0)),
        )
        for p in projects
    ]
