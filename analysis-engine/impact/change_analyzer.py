"""Deterministic Git diff extractor, dependency traversal, and explainable risk scorer."""

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any

from git import GitCommandError, InvalidGitRepositoryError, Repo
import networkx as nx

from analysis_engine.graph.models import ArchitectureGraphResult

_DIFF_FILE_RE = re.compile(r"^\+\+\+\s+(?:b/)?(.+)$")
_HUNK_RE = re.compile(r"^@@\s+-\d+(?:,\d+)?\s+\+(\d+)(?:,(\d+))?\s+@@")


@dataclass(slots=True)
class DiffFileChange:
    """Modified file and changed line ranges parsed from a unified Git diff."""

    file_path: str
    changed_line_ranges: list[tuple[int, int]] = field(default_factory=list)


@dataclass(slots=True)
class SymbolRecord:
    """Lightweight symbol input for diff-to-symbol matching."""

    symbol_id: str
    name: str
    qualified_name: str
    symbol_type: str
    file_path: str
    line_number: int
    end_line_number: int | None


@dataclass(slots=True)
class EndpointRecord:
    """Lightweight endpoint input for impact matching."""

    endpoint_id: str
    http_method: str
    path: str
    handler_name: str
    file_path: str
    line_number: int
    end_line_number: int | None


@dataclass(slots=True)
class JourneyRecord:
    """Lightweight ImpactTwin journey input for business impact traversal."""

    journey_id: str
    name: str
    criticality: str
    steps: list[dict[str, Any]]  # {step_id, name, expected_endpoint, endpoint_id, file_path, service_key}


@dataclass(slots=True)
class ImpactFindingItem:
    """Evidence-backed impact finding produced by deterministic static analysis."""

    title: str
    description: str
    severity: str  # low, medium, high, critical
    category: str  # changed_symbol, affected_api, affected_service, affected_journey, missing_test, unresolved_dependency
    evidence_source: str
    file_path: str | None
    line_number: int | None
    confidence: float
    analysis_method: str = "STATIC_INFERRED"
    verification_status: str = "inferred"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RiskFactorBreakdown:
    """Transparent component of the explainable 0-100 risk score."""

    name: str
    weight: float
    available: bool
    raw_score: float | None
    normalized_weight: float
    weighted_contribution: float
    explanation: str


@dataclass(slots=True)
class ChangeImpactResult:
    """Complete deterministic output of a Change Impact Analysis run."""

    modified_files: list[str]
    changed_symbols: list[dict[str, Any]]
    affected_apis: list[dict[str, Any]]
    affected_services: list[str]
    affected_journeys: list[dict[str, Any]]
    missing_tests: list[dict[str, Any]]
    unresolved_dependencies: list[dict[str, Any]]
    recommended_tests: list[dict[str, Any]]
    risk_score: float
    risk_category: str
    confidence: float
    risk_factors: list[RiskFactorBreakdown]
    findings: list[ImpactFindingItem]


def parse_unified_diff(diff_text: str) -> list[DiffFileChange]:
    """Parse a unified git diff into modified file paths and added/changed line intervals."""
    changes: dict[str, DiffFileChange] = {}
    current_file: str | None = None

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            parts = line.split()
            if len(parts) >= 4:
                b_path = parts[3]
                if b_path.startswith("b/"):
                    b_path = b_path[2:]
                current_file = b_path
                changes.setdefault(current_file, DiffFileChange(file_path=current_file))
            continue

        file_match = _DIFF_FILE_RE.match(line)
        if file_match:
            candidate = file_match.group(1).strip()
            if candidate != "/dev/null":
                current_file = candidate
                changes.setdefault(current_file, DiffFileChange(file_path=current_file))
            continue

        hunk_match = _HUNK_RE.match(line)
        if hunk_match and current_file:
            start = int(hunk_match.group(1))
            count = int(hunk_match.group(2) or "1")
            end = start + max(count, 1) - 1
            changes[current_file].changed_line_ranges.append((start, end))

    return list(changes.values())


def extract_git_diff_from_repo(
    repo_path: Path,
    *,
    analysis_type: str,
    base_ref: str | None = None,
    head_ref: str | None = None,
    commit_sha: str | None = None,
) -> str:
    """Read unified diff from a local Git repository in read-only mode."""
    try:
        repo = Repo(repo_path)
    except InvalidGitRepositoryError as exc:
        raise ValueError(f"Directory is not a Git repository: {repo_path}") from exc

    try:
        if analysis_type == "commit":
            target = commit_sha or "HEAD"
            commit = repo.commit(target)
            if commit.parents:
                return repo.git.diff(commit.parents[0].hexsha, commit.hexsha, unified=0)
            return repo.git.show(commit.hexsha, format="", unified=0)

        if analysis_type in {"branch_compare", "pull_request"}:
            if not base_ref or not head_ref:
                raise ValueError("base_ref and head_ref are required for branch or PR comparison.")
            return repo.git.diff(f"{base_ref}..{head_ref}", unified=0)

        return repo.git.diff("HEAD", unified=0)
    except GitCommandError as exc:
        raise ValueError(f"Git diff error: {exc}") from exc


def _ranges_overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return a_start <= b_end and b_start <= a_end


def _risk_category_for_score(score: float) -> str:
    if score >= 75.0:
        return "critical"
    if score >= 50.0:
        return "high"
    if score >= 25.0:
        return "medium"
    return "low"


def analyze_change_impact(
    *,
    diff_text: str,
    graph_result: ArchitectureGraphResult,
    symbols: list[SymbolRecord],
    endpoints: list[EndpointRecord],
    journeys: list[JourneyRecord],
    test_file_paths: list[str],
    historical_failure_rate: float | None = None,
) -> ChangeImpactResult:
    """Execute 10-step deterministic change impact analysis and explainable risk scoring."""
    parsed_changes = parse_unified_diff(diff_text)
    modified_files = [c.file_path for c in parsed_changes]
    modified_set = set(modified_files)
    ranges_by_file = {c.file_path: c.changed_line_ranges for c in parsed_changes}

    findings: list[ImpactFindingItem] = []

    # 1 & 2. Match modified files & hunks to changed functions and classes
    changed_symbols: list[dict[str, Any]] = []
    for sym in symbols:
        if sym.file_path not in modified_set:
            continue
        if sym.symbol_type not in {"function", "async_function", "method", "class"}:
            continue
        hunk_ranges = ranges_by_file.get(sym.file_path, [])
        sym_end = sym.end_line_number or sym.line_number
        matched_by_line = (
            any(_ranges_overlap(sym.line_number, sym_end, r_start, r_end) for r_start, r_end in hunk_ranges)
            if hunk_ranges
            else True
        )
        if matched_by_line:
            changed_symbols.append(
                {
                    "symbol_id": sym.symbol_id,
                    "name": sym.name,
                    "qualified_name": sym.qualified_name,
                    "symbol_type": sym.symbol_type,
                    "file_path": sym.file_path,
                    "line_number": sym.line_number,
                }
            )
            findings.append(
                ImpactFindingItem(
                    title=f"Modified {sym.symbol_type}: {sym.name}",
                    description=f"{sym.symbol_type} '{sym.qualified_name}' overlaps changed diff lines.",
                    severity="medium",
                    category="changed_symbol",
                    evidence_source="git_diff + python_ast",
                    file_path=sym.file_path,
                    line_number=sym.line_number,
                    confidence=0.95 if hunk_ranges else 0.75,
                )
            )

    # 3. Identify directly affected APIs
    directly_affected_eps: dict[str, EndpointRecord] = {}
    changed_fn_names = {(s["file_path"], s["name"]) for s in changed_symbols}
    for ep in endpoints:
        if ep.file_path not in modified_set:
            continue
        hunk_ranges = ranges_by_file.get(ep.file_path, [])
        ep_end = ep.end_line_number or ep.line_number
        overlaps = (
            any(_ranges_overlap(ep.line_number, ep_end, r_start, r_end) for r_start, r_end in hunk_ranges)
            if hunk_ranges
            else True
        )
        if overlaps or (ep.file_path, ep.handler_name) in changed_fn_names or not changed_symbols:
            directly_affected_eps[ep.endpoint_id] = ep

    # 4. Build NetworkX dependency subgraph (excluding CONTAINS/EXPOSES ownership edges) for precise consumer traversal
    dep_graph = nx.DiGraph()
    node_by_id = {n.node_id: n for n in graph_result.nodes}
    for node in graph_result.nodes:
        dep_graph.add_node(node.node_id)
    for edge in graph_result.edges:
        if edge.relationship_type in {"CALLS_HTTP", "CALLS_SERVICE", "HANDLED_BY", "IMPORTS", "READS_WRITES_DB"}:
            dep_graph.add_edge(edge.source_id, edge.target_id, relationship_type=edge.relationship_type)

    seed_node_ids: set[str] = set()
    if changed_symbols:
        changed_qual_names = {s["qualified_name"] for s in changed_symbols}
        changed_ep_labels = {f"{ep.http_method} {ep.path}" for ep in directly_affected_eps.values()}
        for node in graph_result.nodes:
            if node.file_path not in modified_set:
                continue
            if node.node_type == "function" and node.metadata.get("qualified_name") in changed_qual_names:
                seed_node_ids.add(node.node_id)
            elif node.node_type == "endpoint" and node.label in changed_ep_labels:
                seed_node_ids.add(node.node_id)
            elif node.node_type == "database" and any(s["symbol_type"] == "class" for s in changed_symbols):
                seed_node_ids.add(node.node_id)
    if not seed_node_ids:
        for node in graph_result.nodes:
            if node.file_path in modified_set:
                seed_node_ids.add(node.node_id)

    # Upstream consumers (ancestors in dependency graph)
    upstream_nodes: set[str] = set()
    for seed in seed_node_ids:
        if seed in dep_graph:
            upstream_nodes.update(nx.ancestors(dep_graph, seed))

    impacted_node_ids = seed_node_ids | upstream_nodes

    # Include upstream/downstream API endpoints discovered via graph traversal
    affected_apis: list[dict[str, Any]] = []
    seen_ep_keys: set[tuple[str, str]] = set()
    for ep in directly_affected_eps.values():
        seen_ep_keys.add((ep.http_method, ep.path))
        affected_apis.append(
            {
                "endpoint_id": ep.endpoint_id,
                "http_method": ep.http_method,
                "path": ep.path,
                "handler_name": ep.handler_name,
                "file_path": ep.file_path,
                "line_number": ep.line_number,
                "impact_type": "direct",
            }
        )
        findings.append(
            ImpactFindingItem(
                title=f"Directly affected API: {ep.http_method} {ep.path}",
                description=f"Endpoint handler '{ep.handler_name}' is located in modified file '{ep.file_path}'.",
                severity="high",
                category="affected_api",
                evidence_source="fastapi_ast + git_diff",
                file_path=ep.file_path,
                line_number=ep.line_number,
                confidence=0.95,
            )
        )

    for node_id in impacted_node_ids:
        node = node_by_id.get(node_id)
        if not node or node.node_type != "endpoint":
            continue
        method = str(node.metadata.get("http_method") or "")
        path = str(node.metadata.get("path") or "")
        if (method, path) in seen_ep_keys or not path:
            continue
        seen_ep_keys.add((method, path))
        affected_apis.append(
            {
                "endpoint_id": None,
                "http_method": method,
                "path": path,
                "handler_name": node.metadata.get("handler_name"),
                "file_path": node.file_path,
                "line_number": node.line_number,
                "impact_type": "transitive",
            }
        )

    # 5. Affected services (exclude external unresolved placeholders from internal services list)
    affected_services_set: set[str] = set()
    for node_id in impacted_node_ids:
        node = node_by_id.get(node_id)
        if node and node.service_key and not str(node.service_key).startswith("external:"):
            affected_services_set.add(node.service_key)
    affected_services = sorted(affected_services_set)

    # Count distinct dependent consumer services/modules calling into modified files
    consumer_services = {
        node_by_id[nid].service_key
        for nid in upstream_nodes
        if nid in node_by_id and node_by_id[nid].service_key and not str(node_by_id[nid].service_key).startswith("external:")
    } - {
        node_by_id[nid].service_key
        for nid in seed_node_ids
        if nid in node_by_id and node_by_id[nid].service_key
    }

    for edge in graph_result.edges:
        if edge.relationship_type == "CALLS_SERVICE" and edge.target_id in seed_node_ids:
            findings.append(
                ImpactFindingItem(
                    title=f"Dependent service consumer: {edge.source_label} → {edge.target_label}",
                    description=f"Service '{edge.source_label}' depends on modified service '{edge.target_label}'.",
                    severity="high",
                    category="affected_service",
                    evidence_source="networkx_dependency_graph",
                    file_path=edge.file_path,
                    line_number=edge.line_number,
                    confidence=edge.confidence,
                )
            )

    # 6. Identify affected ImpactTwin business journeys and steps
    affected_api_paths = {api["path"] for api in affected_apis}
    affected_journeys: list[dict[str, Any]] = []
    max_journey_criticality_score = 0.0
    crit_weights = {"low": 25.0, "medium": 50.0, "high": 75.0, "critical": 100.0}

    for journey in journeys:
        hit_steps = []
        for step in journey.steps:
            step_ep = step.get("expected_endpoint")
            step_file = step.get("file_path")
            step_svc = step.get("service_key")
            if (
                (step_file and step_file in modified_set)
                or (step_ep and step_ep in affected_api_paths)
                or (step_svc and step_svc in affected_services_set)
            ):
                hit_steps.append(
                    {
                        "name": step.get("name"),
                        "expected_endpoint": step_ep,
                        "service_key": step_svc,
                        "file_path": step_file,
                        "line_number": step.get("line_number"),
                    }
                )
        if hit_steps:
            affected_journeys.append(
                {
                    "journey_id": journey.journey_id,
                    "name": journey.name,
                    "criticality": journey.criticality,
                    "affected_steps": hit_steps,
                }
            )
            max_journey_criticality_score = max(
                max_journey_criticality_score,
                crit_weights.get(journey.criticality, 50.0),
            )
            findings.append(
                ImpactFindingItem(
                    title=f"Business journey impacted: {journey.name} ({journey.criticality})",
                    description=(
                        f"{len(hit_steps)} step(s) impacted: "
                        + ", ".join(str(s["name"]) for s in hit_steps)
                    ),
                    severity="critical" if journey.criticality == "critical" else "high",
                    category="affected_journey",
                    evidence_source="impact_twin_mapping",
                    file_path=hit_steps[0].get("file_path"),
                    line_number=hit_steps[0].get("line_number"),
                    confidence=0.92,
                    metadata={"affected_steps": hit_steps},
                )
            )

    # 7. Detect missing or untouched tests for modified source files
    missing_tests: list[dict[str, Any]] = []
    recommended_tests: list[dict[str, Any]] = []
    test_paths_lower = [tp.lower() for tp in test_file_paths]

    for mod_file in modified_files:
        if not mod_file.endswith(".py"):
            continue
        if "test" in mod_file.lower():
            continue
        path_obj = Path(mod_file)
        stem = path_obj.stem.lower()
        if stem in {"main", "app", "routes", "views", "__init__"} and len(path_obj.parts) >= 2:
            match_token = path_obj.parts[-2].lower()
        else:
            match_token = stem
        matching_tests = [tp for tp, tp_low in zip(test_file_paths, test_paths_lower) if match_token in tp_low]
        if not matching_tests:
            missing_tests.append(
                {
                    "file_path": mod_file,
                    "reason": f"No dedicated test file matching '{match_token}' found in repository.",
                }
            )
            findings.append(
                ImpactFindingItem(
                    title=f"Missing test coverage for {mod_file}",
                    description=f"Modified source file '{mod_file}' has no matching test file in the repository.",
                    severity="high",
                    category="missing_test",
                    evidence_source="repository_file_classification",
                    file_path=mod_file,
                    line_number=None,
                    confidence=0.85,
                )
            )
            recommended_tests.append(
                {
                    "action": f"Create unit & API tests for {mod_file}",
                    "priority": "high",
                    "reason": "No matching test suite detected for modified code.",
                }
            )
        else:
            untouched_tests = [t for t in matching_tests if t not in modified_set]
            for test_path in untouched_tests:
                recommended_tests.append(
                    {
                        "action": f"Run {test_path}",
                        "priority": "high",
                        "reason": f"Covers modified module '{mod_file}'.",
                    }
                )

    for j in affected_journeys:
        recommended_tests.append(
            {
                "action": f"Run end-to-end verification for journey '{j['name']}'",
                "priority": "critical" if j["criticality"] == "critical" else "high",
                "reason": f"Impacts {len(j['affected_steps'])} journey step(s).",
            }
        )

    # Unresolved dependencies from graph
    unresolved_dependencies = [
        item
        for item in graph_result.stats.get("unresolved_http_targets", [])
        if item.get("file_path") in modified_set or not modified_set
    ]
    for item in unresolved_dependencies:
        findings.append(
            ImpactFindingItem(
                title=f"Unresolved external dependency: {item.get('target')}",
                description="HTTP call target could not be matched to any ingested service endpoint.",
                severity="medium",
                category="unresolved_dependency",
                evidence_source="networkx_dependency_graph",
                file_path=item.get("file_path"),
                line_number=item.get("line_number"),
                confidence=0.6,
            )
        )

    # 9. Explainable Risk Scoring (25 / 20 / 25 / 20 / 10, normalized when unavailable)
    api_raw = min(100.0, len(affected_apis) * 25.0)
    consumers_raw = min(100.0, (len(consumer_services) + len(affected_services) - 1 if affected_services else 0) * 25.0)
    consumers_raw = max(0.0, consumers_raw)
    journey_raw = max_journey_criticality_score
    py_modified_count = sum(1 for f in modified_files if f.endswith(".py") and "test" not in f.lower())
    test_gap_raw = (
        min(100.0, (len(missing_tests) / py_modified_count) * 100.0)
        if py_modified_count > 0
        else 0.0
    )

    factor_specs = [
        (
            "API Surface Impact",
            0.25,
            True,
            api_raw,
            f"{len(affected_apis)} affected API endpoint(s) ({len(directly_affected_eps)} direct).",
        ),
        (
            "Dependent Consumers",
            0.20,
            True,
            consumers_raw,
            f"{len(consumer_services)} upstream consumer service(s); {len(affected_services)} total service(s) in blast radius.",
        ),
        (
            "Business Journey Criticality",
            0.25,
            len(journeys) > 0,
            journey_raw if journeys else None,
            (
                f"{len(affected_journeys)} ImpactTwin journey(s) affected."
                if journeys
                else "No ImpactTwin journeys defined yet (weight normalized across available factors)."
            ),
        ),
        (
            "Test Coverage Gap",
            0.20,
            py_modified_count > 0,
            test_gap_raw if py_modified_count > 0 else None,
            (
                f"{len(missing_tests)} of {py_modified_count} modified Python module(s) lack matching test files."
                if py_modified_count > 0
                else "No Python source files modified."
            ),
        ),
        (
            "Historical Failure Data",
            0.10,
            historical_failure_rate is not None,
            min(100.0, max(0.0, historical_failure_rate * 100.0)) if historical_failure_rate is not None else None,
            (
                f"Observed historical failure rate: {round((historical_failure_rate or 0) * 100, 1)}%."
                if historical_failure_rate is not None
                else "No historical failure dataset available (never fabricated; weight normalized)."
            ),
        ),
    ]

    available_weight_sum = sum(w for _n, w, avail, _r, _e in factor_specs if avail)
    factors: list[RiskFactorBreakdown] = []
    total_score = 0.0
    for name, weight, avail, raw, explanation in factor_specs:
        norm_weight = (weight / available_weight_sum) if (avail and available_weight_sum > 0) else 0.0
        contribution = ((raw or 0.0) * norm_weight) if avail else 0.0
        total_score += contribution
        factors.append(
            RiskFactorBreakdown(
                name=name,
                weight=weight,
                available=avail,
                raw_score=round(raw, 2) if raw is not None else None,
                normalized_weight=round(norm_weight, 4),
                weighted_contribution=round(contribution, 2),
                explanation=explanation,
            )
        )

    risk_score = round(min(100.0, max(0.0, total_score)), 2)
    risk_category = _risk_category_for_score(risk_score)
    overall_confidence = round(
        min(0.95, 0.55 + (0.15 if changed_symbols else 0.0) + (0.15 if endpoints else 0.0) + (0.10 if journeys else 0.0)),
        2,
    )

    return ChangeImpactResult(
        modified_files=modified_files,
        changed_symbols=changed_symbols,
        affected_apis=affected_apis,
        affected_services=affected_services,
        affected_journeys=affected_journeys,
        missing_tests=missing_tests,
        unresolved_dependencies=unresolved_dependencies,
        recommended_tests=recommended_tests,
        risk_score=risk_score,
        risk_category=risk_category,
        confidence=overall_confidence,
        risk_factors=factors,
        findings=findings,
    )
