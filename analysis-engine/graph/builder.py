"""NetworkX architecture dependency graph builder with deterministic source evidence."""

from pathlib import PurePosixPath
import re
from urllib.parse import urlparse

import networkx as nx
import yaml

from analysis_engine.graph.models import (
    ArchitectureGraphResult,
    DiscoveredService,
    GraphEdge,
    GraphInputEndpoint,
    GraphInputFile,
    GraphInputSymbol,
    GraphNode,
)

_TEMPLATE_VAR_RE = re.compile(r"\{[^}]+\}")
_URL_PATH_RE = re.compile(r"(/api/[^\s\"'<>]+|/[^\s\"'<>]+)")


def _normalize_service_key(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", raw.strip().lower()).strip("-")
    return cleaned or "core-service"


def _extract_compose_service_roots(files: list[GraphInputFile]) -> dict[str, str]:
    """Extract mapping of relative directory prefix -> compose service name if docker-compose exists."""
    prefix_to_service: dict[str, str] = {}
    for file_item in files:
        name_lower = PurePosixPath(file_item.file_path).name.lower()
        if not (name_lower.startswith("docker-compose") and name_lower.endswith((".yml", ".yaml"))):
            continue
        if not file_item.content_text:
            continue
        try:
            parsed = yaml.safe_load(file_item.content_text)
        except yaml.YAMLError:
            continue
        if not isinstance(parsed, dict) or not isinstance(parsed.get("services"), dict):
            continue
        for svc_name, svc_cfg in parsed["services"].items():
            if not isinstance(svc_cfg, dict):
                continue
            build_cfg = svc_cfg.get("build")
            context_dir = None
            if isinstance(build_cfg, str):
                context_dir = build_cfg
            elif isinstance(build_cfg, dict) and isinstance(build_cfg.get("context"), str):
                context_dir = build_cfg["context"]
            if context_dir:
                normalized = context_dir.lstrip("./").rstrip("/")
                if normalized and normalized != ".":
                    prefix_to_service[normalized] = _normalize_service_key(str(svc_name))
    return prefix_to_service


def _infer_service_for_file(
    file_item: GraphInputFile,
    compose_roots: dict[str, str],
) -> tuple[str, str, str]:
    """Return (service_key, service_name, root_path) for a repository file."""
    posix = file_item.file_path.strip("/")
    parts = PurePosixPath(posix).parts

    for root_prefix, svc_key in compose_roots.items():
        if posix == root_prefix or posix.startswith(f"{root_prefix}/"):
            return svc_key, svc_key, root_prefix

    if len(parts) >= 2 and parts[0].lower() in {"services", "microservices", "apps"}:
        svc_key = _normalize_service_key(parts[1])
        return svc_key, parts[1], f"{parts[0]}/{parts[1]}"

    if len(parts) >= 1 and (parts[0].lower().endswith("_service") or parts[0].lower().endswith("-service")):
        svc_key = _normalize_service_key(parts[0])
        return svc_key, parts[0], parts[0]

    repo_key = _normalize_service_key(file_item.repository_name)
    return repo_key, file_item.repository_name, ""


def _extract_http_path_from_target(target: str) -> str | None:
    """Normalize an HTTP client target URL or f-string into a route path like /api/orders/create."""
    if not target:
        return None
    cleaned = target.strip().strip("\"'")
    if cleaned.startswith(("http://", "https://")):
        parsed = urlparse(cleaned)
        return parsed.path or "/"
    stripped = _TEMPLATE_VAR_RE.sub("", cleaned)
    match = _URL_PATH_RE.search(stripped)
    if match:
        path = match.group(1)
        return path.split("?")[0]
    return None


def _paths_match(call_path: str, endpoint_path: str) -> tuple[bool, float]:
    """Compare a normalized HTTP call path against a FastAPI route template."""
    norm_call = "/" + call_path.strip("/")
    norm_ep = "/" + endpoint_path.strip("/")
    if norm_call == norm_ep:
        return True, 0.95

    call_parts = norm_call.split("/")
    ep_parts = norm_ep.split("/")
    if len(call_parts) != len(ep_parts):
        return False, 0.0

    for c_part, e_part in zip(call_parts, ep_parts):
        if e_part.startswith("{") and e_part.endswith("}"):
            continue
        if c_part != e_part:
            return False, 0.0
    return True, 0.85


def _resolve_import_to_module(module_name: str, known_module_paths: dict[str, str]) -> str | None:
    """Resolve a dotted Python import path to a known repository file path."""
    if not module_name:
        return None
    candidate = module_name.replace(".", "/")
    if f"{candidate}.py" in known_module_paths:
        return f"{candidate}.py"
    if f"{candidate}/__init__.py" in known_module_paths:
        return f"{candidate}/__init__.py"
    return None


def build_architecture_graph(
    *,
    files: list[GraphInputFile],
    symbols: list[GraphInputSymbol],
    endpoints: list[GraphInputEndpoint],
) -> ArchitectureGraphResult:
    """Build a NetworkX MultiDiGraph connecting services, modules, functions, endpoints, and DB tables."""
    compose_roots = _extract_compose_service_roots(files)

    services_map: dict[str, DiscoveredService] = {}
    nodes_map: dict[str, GraphNode] = {}
    edges_list: list[GraphEdge] = []
    seen_edges: set[tuple[str, str, str, str | None, int | None]] = set()

    file_to_service: dict[tuple[str, str], str] = {}
    known_module_by_repo: dict[str, dict[str, str]] = {}
    table_by_class_and_repo: dict[tuple[str, str], str] = {}
    function_node_by_location: dict[tuple[str, str, str], str] = {}
    endpoint_records: list[tuple[str, GraphInputEndpoint, str]] = []
    unresolved_http_targets: list[dict[str, object]] = []

    def add_node(node: GraphNode) -> None:
        if node.node_id not in nodes_map:
            nodes_map[node.node_id] = node

    def add_edge(
        *,
        source_id: str,
        target_id: str,
        relationship_type: str,
        evidence_type: str = "STATIC_INFERRED",
        confidence: float = 1.0,
        file_path: str | None = None,
        line_number: int | None = None,
        metadata: dict | None = None,
    ) -> None:
        if source_id not in nodes_map or target_id not in nodes_map:
            return
        dedupe_key = (source_id, target_id, relationship_type, file_path, line_number)
        if dedupe_key in seen_edges:
            return
        seen_edges.add(dedupe_key)
        src = nodes_map[source_id]
        tgt = nodes_map[target_id]
        edge_id = f"edge:{len(edges_list) + 1}"
        edges_list.append(
            GraphEdge(
                edge_id=edge_id,
                source_id=source_id,
                target_id=target_id,
                source_label=src.label,
                target_label=tgt.label,
                source_type=src.node_type,
                target_type=tgt.node_type,
                relationship_type=relationship_type,
                evidence_type=evidence_type,
                confidence=confidence,
                file_path=file_path,
                line_number=line_number,
                metadata=metadata or {},
            )
        )

    # 1. Discover services and source modules
    for file_item in files:
        if file_item.language != "python":
            continue
        svc_key, svc_name, root_path = _infer_service_for_file(file_item, compose_roots)
        file_to_service[(file_item.repository_id, file_item.file_path)] = svc_key
        known_module_by_repo.setdefault(file_item.repository_id, {})[file_item.file_path] = file_item.file_path

        if svc_key not in services_map:
            services_map[svc_key] = DiscoveredService(
                key=svc_key,
                name=svc_name,
                service_type="api",
                repository_id=file_item.repository_id,
                root_path=root_path,
                entry_file=file_item.file_path,
                line_number=1,
            )
        svc_node_id = f"service:{svc_key}"
        add_node(
            GraphNode(
                node_id=svc_node_id,
                label=svc_name,
                node_type="service",
                service_key=svc_key,
                file_path=services_map[svc_key].entry_file,
                line_number=1,
                metadata={"root_path": root_path},
            )
        )

        mod_node_id = f"module:{file_item.repository_id}:{file_item.file_path}"
        add_node(
            GraphNode(
                node_id=mod_node_id,
                label=file_item.file_path,
                node_type="module",
                service_key=svc_key,
                file_path=file_item.file_path,
                line_number=1,
                metadata={"file_type": file_item.file_type},
            )
        )
        add_edge(
            source_id=svc_node_id,
            target_id=mod_node_id,
            relationship_type="CONTAINS",
            confidence=0.95,
            file_path=file_item.file_path,
            line_number=1,
        )

    # 2. Register endpoints and service/module -> endpoint edges
    for ep in endpoints:
        svc_key = file_to_service.get((ep.repository_id, ep.file_path))
        ep_node_id = f"endpoint:{ep.repository_id}:{ep.http_method}:{ep.path}"
        add_node(
            GraphNode(
                node_id=ep_node_id,
                label=f"{ep.http_method} {ep.path}",
                node_type="endpoint",
                service_key=svc_key,
                file_path=ep.file_path,
                line_number=ep.line_number,
                metadata={"handler_name": ep.handler_name, "http_method": ep.http_method, "path": ep.path},
            )
        )
        endpoint_records.append((ep_node_id, ep, svc_key or ""))
        mod_node_id = f"module:{ep.repository_id}:{ep.file_path}"
        add_edge(
            source_id=mod_node_id,
            target_id=ep_node_id,
            relationship_type="EXPOSES",
            evidence_type=ep.analysis_method,
            confidence=ep.confidence,
            file_path=ep.file_path,
            line_number=ep.line_number,
        )
        if svc_key:
            add_edge(
                source_id=f"service:{svc_key}",
                target_id=ep_node_id,
                relationship_type="EXPOSES",
                evidence_type=ep.analysis_method,
                confidence=ep.confidence,
                file_path=ep.file_path,
                line_number=ep.line_number,
            )

    # 3. Register functions and database tables from ORM classes
    for sym in symbols:
        svc_key = file_to_service.get((sym.repository_id, sym.file_path))
        mod_node_id = f"module:{sym.repository_id}:{sym.file_path}"

        if sym.symbol_type == "class":
            table_name = sym.metadata.get("table_name") if sym.metadata else None
            if table_name:
                table_str = str(table_name)
                table_by_class_and_repo[(sym.repository_id, sym.name)] = table_str
                db_node_id = f"database:{table_str}"
                add_node(
                    GraphNode(
                        node_id=db_node_id,
                        label=f"DB:{table_str}",
                        node_type="database",
                        service_key=svc_key,
                        file_path=sym.file_path,
                        line_number=sym.line_number,
                        metadata={"table_name": table_str, "model_class": sym.name},
                    )
                )
                add_edge(
                    source_id=mod_node_id,
                    target_id=db_node_id,
                    relationship_type="READS_WRITES_DB",
                    evidence_type=sym.analysis_method,
                    confidence=0.95,
                    file_path=sym.file_path,
                    line_number=sym.line_number,
                    metadata={"model": sym.name},
                )

        if sym.symbol_type in {"function", "async_function", "method"}:
            fn_node_id = f"function:{sym.repository_id}:{sym.qualified_name}:{sym.line_number}"
            add_node(
                GraphNode(
                    node_id=fn_node_id,
                    label=sym.name,
                    node_type="function",
                    service_key=svc_key,
                    file_path=sym.file_path,
                    line_number=sym.line_number,
                    metadata={"qualified_name": sym.qualified_name, "signature": sym.signature},
                )
            )
            function_node_by_location[(sym.repository_id, sym.file_path, sym.name)] = fn_node_id
            add_edge(
                source_id=mod_node_id,
                target_id=fn_node_id,
                relationship_type="CONTAINS",
                evidence_type=sym.analysis_method,
                confidence=sym.confidence,
                file_path=sym.file_path,
                line_number=sym.line_number,
            )

    # Link endpoint -> handler function
    for ep_node_id, ep, _svc_key in endpoint_records:
        handler_node_id = function_node_by_location.get((ep.repository_id, ep.file_path, ep.handler_name))
        if handler_node_id:
            add_edge(
                source_id=ep_node_id,
                target_id=handler_node_id,
                relationship_type="HANDLED_BY",
                evidence_type=ep.analysis_method,
                confidence=ep.confidence,
                file_path=ep.file_path,
                line_number=ep.line_number,
            )

    # 4. Resolve imports, DB usage, and HTTP calls
    for sym in symbols:
        svc_key = file_to_service.get((sym.repository_id, sym.file_path))
        mod_node_id = f"module:{sym.repository_id}:{sym.file_path}"

        if sym.symbol_type == "import":
            imported_mod = str((sym.metadata or {}).get("module") or "")
            resolved_path = _resolve_import_to_module(
                imported_mod,
                known_module_by_repo.get(sym.repository_id, {}),
            )
            if resolved_path and resolved_path != sym.file_path:
                target_mod_id = f"module:{sym.repository_id}:{resolved_path}"
                add_edge(
                    source_id=mod_node_id,
                    target_id=target_mod_id,
                    relationship_type="IMPORTS",
                    evidence_type=sym.analysis_method,
                    confidence=sym.confidence,
                    file_path=sym.file_path,
                    line_number=sym.line_number,
                    metadata={"import": imported_mod},
                )

        elif sym.symbol_type == "db_usage":
            caller_fn = (sym.metadata or {}).get("caller_function")
            source_id = (
                function_node_by_location.get((sym.repository_id, sym.file_path, str(caller_fn)))
                if caller_fn
                else None
            ) or mod_node_id

            target_expr = str((sym.metadata or {}).get("target") or "")
            table_name = None
            for (repo_id, class_name), tbl in table_by_class_and_repo.items():
                if repo_id == sym.repository_id and class_name in target_expr:
                    table_name = tbl
                    break
            if not table_name:
                table_name = f"{svc_key or 'app'}_database"

            db_node_id = f"database:{table_name}"
            add_node(
                GraphNode(
                    node_id=db_node_id,
                    label=f"DB:{table_name}",
                    node_type="database",
                    service_key=svc_key,
                    file_path=sym.file_path,
                    line_number=sym.line_number,
                    metadata={"table_name": table_name},
                )
            )
            add_edge(
                source_id=source_id,
                target_id=db_node_id,
                relationship_type="READS_WRITES_DB",
                evidence_type=sym.analysis_method,
                confidence=0.88 if table_name in table_by_class_and_repo.values() else 0.72,
                file_path=sym.file_path,
                line_number=sym.line_number,
                metadata={"operation": (sym.metadata or {}).get("operation"), "target": target_expr},
            )

        elif sym.symbol_type == "http_call":
            caller_fn = (sym.metadata or {}).get("caller_function")
            source_id = (
                function_node_by_location.get((sym.repository_id, sym.file_path, str(caller_fn)))
                if caller_fn
                else None
            ) or mod_node_id

            raw_target = str((sym.metadata or {}).get("target") or "")
            call_method = str((sym.metadata or {}).get("http_method") or "GET").upper()
            call_path = _extract_http_path_from_target(raw_target)

            matched_any = False
            if call_path:
                for ep_node_id, ep, target_svc_key in endpoint_records:
                    matched, path_conf = _paths_match(call_path, ep.path)
                    if not matched:
                        continue
                    method_matches = ep.http_method.upper() == call_method or call_method == "REQUEST"
                    edge_conf = path_conf if method_matches else round(path_conf * 0.85, 2)
                    add_edge(
                        source_id=source_id,
                        target_id=ep_node_id,
                        relationship_type="CALLS_HTTP",
                        evidence_type=sym.analysis_method,
                        confidence=edge_conf,
                        file_path=sym.file_path,
                        line_number=sym.line_number,
                        metadata={"http_method": call_method, "target": raw_target},
                    )
                    if svc_key and target_svc_key and svc_key != target_svc_key:
                        add_edge(
                            source_id=f"service:{svc_key}",
                            target_id=f"service:{target_svc_key}",
                            relationship_type="CALLS_SERVICE",
                            evidence_type=sym.analysis_method,
                            confidence=edge_conf,
                            file_path=sym.file_path,
                            line_number=sym.line_number,
                            metadata={"via_endpoint": ep.path, "http_method": call_method},
                        )
                    matched_any = True

            if not matched_any:
                unresolved_key = _normalize_service_key(raw_target or f"external-{sym.line_number}")
                ext_node_id = f"service:external:{unresolved_key}"
                ext_label = raw_target or "<dynamic-http-target>"
                add_node(
                    GraphNode(
                        node_id=ext_node_id,
                        label=ext_label,
                        node_type="service",
                        service_key=f"external:{unresolved_key}",
                        metadata={"external": True, "unresolved": True},
                    )
                )
                add_edge(
                    source_id=source_id,
                    target_id=ext_node_id,
                    relationship_type="CALLS_HTTP",
                    evidence_type=sym.analysis_method,
                    confidence=0.6,
                    file_path=sym.file_path,
                    line_number=sym.line_number,
                    metadata={"http_method": call_method, "target": raw_target, "unresolved": True},
                )
                unresolved_http_targets.append(
                    {
                        "target": ext_label,
                        "http_method": call_method,
                        "file_path": sym.file_path,
                        "line_number": sym.line_number,
                    }
                )

    # 5. Construct NetworkX MultiDiGraph and compute graph analytics
    nx_graph = nx.MultiDiGraph()
    for node_id, node in nodes_map.items():
        nx_graph.add_node(node_id, label=node.label, node_type=node.node_type, service_key=node.service_key)
    for edge in edges_list:
        nx_graph.add_edge(
            edge.source_id,
            edge.target_id,
            key=edge.edge_id,
            relationship_type=edge.relationship_type,
            confidence=edge.confidence,
        )

    degree_ranking = sorted(
        ((node_id, nx_graph.degree(node_id)) for node_id in nx_graph.nodes),
        key=lambda item: item[1],
        reverse=True,
    )
    top_hubs = [
        {
            "node_id": nid,
            "label": nodes_map[nid].label,
            "node_type": nodes_map[nid].node_type,
            "degree": deg,
        }
        for nid, deg in degree_ranking[:8]
        if deg > 0
    ]

    stats = {
        "total_services": len(services_map),
        "total_nodes": nx_graph.number_of_nodes(),
        "total_edges": nx_graph.number_of_edges(),
        "connected_components": nx.number_weakly_connected_components(nx_graph) if nx_graph.number_of_nodes() else 0,
        "unresolved_http_targets": unresolved_http_targets,
        "top_hubs": top_hubs,
    }

    return ArchitectureGraphResult(
        services=list(services_map.values()),
        nodes=list(nodes_map.values()),
        edges=edges_list,
        stats=stats,
    )
