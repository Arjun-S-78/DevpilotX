"""Deterministic blast-radius prediction for controlled failure simulation scenarios."""

from dataclasses import dataclass, field
from typing import Any

import networkx as nx

from analysis_engine.graph.models import ArchitectureGraphResult


@dataclass(slots=True)
class FailurePredictionResult:
    """Static graph prediction and explicit assumptions for a failure scenario."""

    scenario_type: str
    target_service: str
    predicted_impacted_services: list[str] = field(default_factory=list)
    predicted_impacted_endpoints: list[str] = field(default_factory=list)
    predicted_impacted_journeys: list[dict[str, Any]] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    evidence_method: str = "STATIC_INFERRED"


def predict_failure_blast_radius(
    *,
    scenario_type: str,
    target_service: str,
    graph_result: ArchitectureGraphResult,
    journeys: list[dict[str, Any]],
    latency_ms: int | None = None,
    timeout_seconds: int = 15,
) -> FailurePredictionResult:
    """Traverse upstream dependents in the NetworkX graph to predict failure propagation."""
    nx_graph = nx.DiGraph()
    node_by_id = {n.node_id: n for n in graph_result.nodes}
    for node in graph_result.nodes:
        nx_graph.add_node(node.node_id)
    for edge in graph_result.edges:
        nx_graph.add_edge(edge.source_id, edge.target_id, relationship_type=edge.relationship_type)

    target_lower = target_service.strip().lower()
    seed_nodes = {
        n.node_id
        for n in graph_result.nodes
        if (n.service_key and n.service_key.lower() == target_lower)
        or target_lower in n.label.lower()
    }
    if scenario_type == "database_unavailable":
        seed_nodes.update(
            n.node_id
            for n in graph_result.nodes
            if n.node_type == "database" and (target_lower in n.label.lower() or target_lower == "database")
        )

    impacted_nodes: set[str] = set(seed_nodes)
    for seed in seed_nodes:
        if seed in nx_graph:
            # Ancestors depend on the failing target (directly or transitively)
            impacted_nodes.update(nx.ancestors(nx_graph, seed))
            # Owned endpoints / modules of the failing target are also unavailable
            if node_by_id.get(seed) and node_by_id[seed].node_type == "service":
                for edge in graph_result.edges:
                    if edge.source_id == seed and edge.relationship_type in {"EXPOSES", "CONTAINS"}:
                        impacted_nodes.add(edge.target_id)

    impacted_services = sorted(
        {
            str(node_by_id[nid].service_key)
            for nid in impacted_nodes
            if nid in node_by_id
            and node_by_id[nid].service_key
            and not str(node_by_id[nid].service_key).startswith("external:")
        }
    )
    impacted_endpoints = sorted(
        {
            node_by_id[nid].label
            for nid in impacted_nodes
            if nid in node_by_id and node_by_id[nid].node_type == "endpoint"
        }
    )

    impacted_journeys: list[dict[str, Any]] = []
    for journey in journeys:
        hit_steps = []
        for step in journey.get("steps", []):
            step_svc = str(step.get("service_key") or "").lower()
            step_ep = str(step.get("expected_endpoint") or "")
            if (step_svc and step_svc in {s.lower() for s in impacted_services}) or any(
                step_ep and step_ep in ep_label for ep_label in impacted_endpoints
            ):
                hit_steps.append(step["name"])
        if hit_steps:
            impacted_journeys.append(
                {
                    "journey_id": journey["id"],
                    "name": journey["name"],
                    "criticality": journey["criticality"],
                    "impacted_steps": hit_steps,
                }
            )

    assumptions = [
        "Static prediction assumes synchronous dependency propagation without circuit-breaker or cached fallback.",
        "Actual runtime resilience (retries, fallbacks, timeouts) can only be confirmed via isolated container observation.",
    ]
    if scenario_type == "network_latency" and latency_ms is not None:
        assumptions.append(
            f"Injected latency of {latency_ms}ms may trigger cascading timeouts if client timeouts are <= {timeout_seconds}s."
        )
    elif scenario_type == "database_unavailable":
        assumptions.append("Assumes services with READS_WRITES_DB edges fail writes/queries without read replicas.")

    return FailurePredictionResult(
        scenario_type=scenario_type,
        target_service=target_service,
        predicted_impacted_services=impacted_services,
        predicted_impacted_endpoints=impacted_endpoints,
        predicted_impacted_journeys=impacted_journeys,
        assumptions=assumptions,
    )
