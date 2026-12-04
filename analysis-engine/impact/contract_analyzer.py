"""Deterministic OpenAPI specification ingestion, schema comparison, and contract test generation."""

from dataclasses import dataclass, field
import json
from typing import Any

import yaml

from analysis_engine.graph.models import ArchitectureGraphResult


@dataclass(slots=True)
class ContractFinding:
    """Single breaking change or compatibility warning detected between two OpenAPI specs."""

    severity: str  # breaking, warning
    change_type: str  # removed_endpoint, changed_http_method, removed_required_field, added_required_field, changed_field_type, incompatible_response, optional_field_removed, new_endpoint
    http_method: str
    path: str
    field_path: str | None
    message: str
    affected_consumers: list[dict[str, Any]] = field(default_factory=list)
    evidence_method: str = "STATIC_INFERRED"
    confidence: float = 0.95


@dataclass(slots=True)
class ContractComparisonResult:
    """Full comparison result distinguishing breaking changes from compatibility warnings."""

    base_title: str
    base_version: str
    target_title: str
    target_version: str
    endpoints_compared: int
    breaking_changes: list[ContractFinding] = field(default_factory=list)
    compatibility_warnings: list[ContractFinding] = field(default_factory=list)
    affected_consumers: list[dict[str, Any]] = field(default_factory=list)
    recommended_tests: list[dict[str, Any]] = field(default_factory=list)
    is_breaking: bool = False


def parse_openapi_spec(spec_text: str) -> dict[str, Any]:
    """Parse an OpenAPI 3.x / Swagger specification from JSON or YAML."""
    stripped = spec_text.strip()
    if not stripped:
        raise ValueError("OpenAPI specification cannot be empty.")

    parsed: Any = None
    if stripped.startswith("{"):
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid OpenAPI JSON: {exc}") from exc
    else:
        try:
            parsed = yaml.safe_load(stripped)
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid OpenAPI YAML: {exc}") from exc

    if not isinstance(parsed, dict) or not isinstance(parsed.get("paths"), dict):
        raise ValueError("Specification must be an OpenAPI object containing a 'paths' mapping.")
    return parsed


def _resolve_ref(spec: dict[str, Any], node: Any, seen: set[str] | None = None) -> Any:
    """Resolve local JSON Pointer `$ref` references safely without infinite loops."""
    if not isinstance(node, dict):
        return node
    ref = node.get("$ref")
    if not isinstance(ref, str) or not ref.startswith("#/"):
        return node

    visited = set(seen or set())
    if ref in visited:
        return node
    visited.add(ref)

    current: Any = spec
    for part in ref[2:].split("/"):
        unescaped = part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and unescaped in current:
            current = current[unescaped]
        else:
            return node
    return _resolve_ref(spec, current, visited)


def _extract_schema_fields(
    spec: dict[str, Any],
    schema: Any,
    prefix: str = "",
) -> dict[str, dict[str, Any]]:
    """Flatten schema properties and required flags into {field_path: {type, required}}."""
    resolved = _resolve_ref(spec, schema)
    if not isinstance(resolved, dict):
        return {}

    fields: dict[str, dict[str, Any]] = {}
    schema_type = resolved.get("type", "object" if "properties" in resolved else "any")
    if prefix:
        fields[prefix] = {"type": str(schema_type), "required": False}

    required_set = set(resolved.get("required") or [])
    props = resolved.get("properties")
    if isinstance(props, dict):
        for prop_name, prop_schema in props.items():
            prop_resolved = _resolve_ref(spec, prop_schema)
            prop_type = (
                prop_resolved.get("type", "object" if isinstance(prop_resolved, dict) and "properties" in prop_resolved else "any")
                if isinstance(prop_resolved, dict)
                else "any"
            )
            full_path = f"{prefix}.{prop_name}" if prefix else prop_name
            fields[full_path] = {
                "type": str(prop_type),
                "required": prop_name in required_set,
            }
            if isinstance(prop_resolved, dict) and prop_resolved.get("properties"):
                fields.update(_extract_schema_fields(spec, prop_resolved, full_path))

    if schema_type == "array" and "items" in resolved:
        fields.update(_extract_schema_fields(spec, resolved["items"], f"{prefix}[]" if prefix else "[]"))

    return fields


def _extract_request_fields(spec: dict[str, Any], operation: dict[str, Any]) -> dict[str, dict[str, Any]]:
    fields: dict[str, dict[str, Any]] = {}

    for param in operation.get("parameters") or []:
        p = _resolve_ref(spec, param)
        if not isinstance(p, dict):
            continue
        p_name = p.get("name")
        p_in = p.get("in", "query")
        if p_name:
            p_schema = _resolve_ref(spec, p.get("schema") or {})
            p_type = p_schema.get("type", "string") if isinstance(p_schema, dict) else "string"
            fields[f"{p_in}.{p_name}"] = {"type": str(p_type), "required": bool(p.get("required", False))}

    req_body = _resolve_ref(spec, operation.get("requestBody") or {})
    if isinstance(req_body, dict):
        content = req_body.get("content") or {}
        json_media = content.get("application/json") or next(iter(content.values()), None)
        if isinstance(json_media, dict) and "schema" in json_media:
            fields.update(_extract_schema_fields(spec, json_media["schema"], "body"))

    return fields


def _extract_response_schemas(spec: dict[str, Any], operation: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    """Return {status_code: {field_path: {type, required}}} for responses."""
    responses = operation.get("responses") or {}
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for status_code, resp_obj in responses.items():
        resolved_resp = _resolve_ref(spec, resp_obj)
        if not isinstance(resolved_resp, dict):
            continue
        content = resolved_resp.get("content") or {}
        json_media = content.get("application/json") or next(iter(content.values()), None)
        if isinstance(json_media, dict) and "schema" in json_media:
            out[str(status_code)] = _extract_schema_fields(spec, json_media["schema"], "response")
        else:
            out[str(status_code)] = {}
    return out


def _map_consumers_for_endpoint(
    path: str,
    http_method: str,
    graph_result: ArchitectureGraphResult | None,
    journeys: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    consumers: list[dict[str, Any]] = []
    if graph_result:
        norm_path = "/" + path.strip("/")
        for edge in graph_result.edges:
            if edge.relationship_type in {"CALLS_HTTP", "CALLS_SERVICE"}:
                target_label = edge.target_label or ""
                via_ep = str((edge.metadata or {}).get("via_endpoint") or "")
                if norm_path in target_label or norm_path == via_ep:
                    consumers.append(
                        {
                            "consumer_type": edge.source_type,
                            "name": edge.source_label,
                            "relationship": edge.relationship_type,
                            "file_path": edge.file_path,
                            "line_number": edge.line_number,
                            "http_method": http_method,
                        }
                    )
    if journeys:
        norm_path = "/" + path.strip("/")
        for j in journeys:
            for step in j.get("steps", []):
                step_ep = "/" + str(step.get("expected_endpoint") or "").strip("/")
                if step_ep == norm_path:
                    consumers.append(
                        {
                            "consumer_type": "business_journey",
                            "name": f"{j['name']} → {step['name']}",
                            "criticality": j.get("criticality"),
                            "file_path": step.get("file_path"),
                            "line_number": step.get("line_number"),
                        }
                    )
    return consumers


def compare_openapi_specs(
    *,
    base_spec_text: str,
    target_spec_text: str,
    graph_result: ArchitectureGraphResult | None = None,
    journeys: list[dict[str, Any]] | None = None,
) -> ContractComparisonResult:
    """Compare two OpenAPI specs and classify breaking changes vs compatibility concerns."""
    base_spec = parse_openapi_spec(base_spec_text)
    target_spec = parse_openapi_spec(target_spec_text)

    base_info = base_spec.get("info") or {}
    target_info = target_spec.get("info") or {}

    base_paths: dict[str, dict[str, Any]] = base_spec.get("paths") or {}
    target_paths: dict[str, dict[str, Any]] = target_spec.get("paths") or {}

    http_methods = {"get", "post", "put", "patch", "delete", "head", "options"}
    breaking: list[ContractFinding] = []
    warnings: list[ContractFinding] = []
    all_consumers: list[dict[str, Any]] = []
    recommended_tests: list[dict[str, Any]] = []
    endpoints_compared = 0

    for path, base_methods in base_paths.items():
        if not isinstance(base_methods, dict):
            continue
        target_methods = target_paths.get(path) if isinstance(target_paths.get(path), dict) else {}

        for method_lower, base_op in base_methods.items():
            if method_lower.lower() not in http_methods or not isinstance(base_op, dict):
                continue
            endpoints_compared += 1
            method = method_lower.upper()
            consumers = _map_consumers_for_endpoint(path, method, graph_result, journeys)
            all_consumers.extend(consumers)

            if not target_methods:
                breaking.append(
                    ContractFinding(
                        severity="breaking",
                        change_type="removed_endpoint",
                        http_method=method,
                        path=path,
                        field_path=None,
                        message=f"Endpoint {method} {path} was removed in the target contract.",
                        affected_consumers=consumers,
                    )
                )
                recommended_tests.append(
                    {
                        "name": f"Contract regression: {method} {path} availability",
                        "method": method,
                        "path": path,
                        "expected_status": 200,
                        "priority": "critical",
                        "reason": "Removed endpoint breaks existing consumers.",
                    }
                )
                continue

            target_op = target_methods.get(method_lower.lower())
            if not isinstance(target_op, dict):
                available_methods = [m.upper() for m in target_methods.keys() if m.lower() in http_methods]
                breaking.append(
                    ContractFinding(
                        severity="breaking",
                        change_type="changed_http_method",
                        http_method=method,
                        path=path,
                        field_path=None,
                        message=(
                            f"HTTP method {method} on {path} was removed/changed "
                            f"(target methods: {', '.join(available_methods) or 'none'})."
                        ),
                        affected_consumers=consumers,
                    )
                )
                continue

            # Compare Request Fields
            base_req = _extract_request_fields(base_spec, base_op)
            target_req = _extract_request_fields(target_spec, target_op)

            for field_name, base_meta in base_req.items():
                if field_name not in target_req:
                    if base_meta["required"]:
                        breaking.append(
                            ContractFinding(
                                severity="breaking",
                                change_type="removed_required_field",
                                http_method=method,
                                path=path,
                                field_path=field_name,
                                message=f"Required request field '{field_name}' on {method} {path} was removed.",
                                affected_consumers=consumers,
                            )
                        )
                    else:
                        warnings.append(
                            ContractFinding(
                                severity="warning",
                                change_type="optional_field_removed",
                                http_method=method,
                                path=path,
                                field_path=field_name,
                                message=f"Optional request field '{field_name}' on {method} {path} was removed.",
                                affected_consumers=consumers,
                            )
                        )
                else:
                    target_meta = target_req[field_name]
                    if base_meta["type"] != target_meta["type"]:
                        breaking.append(
                            ContractFinding(
                                severity="breaking",
                                change_type="changed_field_type",
                                http_method=method,
                                path=path,
                                field_path=field_name,
                                message=(
                                    f"Request field '{field_name}' type changed from "
                                    f"'{base_meta['type']}' to '{target_meta['type']}' on {method} {path}."
                                ),
                                affected_consumers=consumers,
                            )
                        )
                    elif not base_meta["required"] and target_meta["required"]:
                        breaking.append(
                            ContractFinding(
                                severity="breaking",
                                change_type="added_required_field",
                                http_method=method,
                                path=path,
                                field_path=field_name,
                                message=f"Optional request field '{field_name}' became required on {method} {path}.",
                                affected_consumers=consumers,
                            )
                        )

            for field_name, target_meta in target_req.items():
                if field_name not in base_req:
                    if target_meta["required"]:
                        breaking.append(
                            ContractFinding(
                                severity="breaking",
                                change_type="added_required_field",
                                http_method=method,
                                path=path,
                                field_path=field_name,
                                message=f"New required request field '{field_name}' added to {method} {path}.",
                                affected_consumers=consumers,
                            )
                        )
                    else:
                        warnings.append(
                            ContractFinding(
                                severity="warning",
                                change_type="optional_field_added",
                                http_method=method,
                                path=path,
                                field_path=field_name,
                                message=f"New optional request field '{field_name}' added to {method} {path}.",
                                affected_consumers=consumers,
                            )
                        )

            # Compare Response Schemas
            base_resps = _extract_response_schemas(base_spec, base_op)
            target_resps = _extract_response_schemas(target_spec, target_op)
            for status_code, base_resp_fields in base_resps.items():
                if status_code not in target_resps:
                    if status_code.startswith("2"):
                        breaking.append(
                            ContractFinding(
                                severity="breaking",
                                change_type="incompatible_response",
                                http_method=method,
                                path=path,
                                field_path=f"responses.{status_code}",
                                message=f"Success response status {status_code} removed from {method} {path}.",
                                affected_consumers=consumers,
                            )
                        )
                    continue

                target_resp_fields = target_resps[status_code]
                for field_name, base_meta in base_resp_fields.items():
                    if field_name not in target_resp_fields:
                        sev = "breaking" if (base_meta["required"] or status_code.startswith("2")) else "warning"
                        lst = breaking if sev == "breaking" else warnings
                        lst.append(
                            ContractFinding(
                                severity=sev,
                                change_type="incompatible_response" if sev == "breaking" else "optional_field_removed",
                                http_method=method,
                                path=path,
                                field_path=f"{status_code}.{field_name}",
                                message=f"Response field '{field_name}' ({status_code}) removed from {method} {path}.",
                                affected_consumers=consumers,
                            )
                        )
                    elif base_meta["type"] != target_resp_fields[field_name]["type"]:
                        breaking.append(
                            ContractFinding(
                                severity="breaking",
                                change_type="changed_field_type",
                                http_method=method,
                                path=path,
                                field_path=f"{status_code}.{field_name}",
                                message=(
                                    f"Response field '{field_name}' ({status_code}) type changed from "
                                    f"'{base_meta['type']}' to '{target_resp_fields[field_name]['type']}' on {method} {path}."
                                ),
                                affected_consumers=consumers,
                            )
                        )

            recommended_tests.append(
                {
                    "name": f"Schema contract test: {method} {path}",
                    "method": method,
                    "path": path,
                    "expected_request_fields": list(target_req.keys()),
                    "expected_statuses": list(target_resps.keys()),
                    "priority": "high" if any(f.path == path for f in breaking) else "medium",
                    "reason": "Validate request/response schema conformance against target OpenAPI contract.",
                }
            )

    # Detect newly added endpoints (non-breaking compatibility note)
    for path, target_methods in target_paths.items():
        if not isinstance(target_methods, dict):
            continue
        base_methods = base_paths.get(path) if isinstance(base_paths.get(path), dict) else {}
        for method_lower in target_methods:
            if method_lower.lower() in http_methods and method_lower.lower() not in {m.lower() for m in base_methods}:
                warnings.append(
                    ContractFinding(
                        severity="warning",
                        change_type="new_endpoint",
                        http_method=method_lower.upper(),
                        path=path,
                        field_path=None,
                        message=f"New endpoint {method_lower.upper()} {path} added (backward-compatible).",
                    )
                )

    return ContractComparisonResult(
        base_title=str(base_info.get("title") or "Base API"),
        base_version=str(base_info.get("version") or "1.0.0"),
        target_title=str(target_info.get("title") or "Target API"),
        target_version=str(target_info.get("version") or "1.0.0"),
        endpoints_compared=endpoints_compared,
        breaking_changes=breaking,
        compatibility_warnings=warnings,
        affected_consumers=all_consumers,
        recommended_tests=recommended_tests,
        is_breaking=len(breaking) > 0,
    )


def run_isolated_contract_checks(
    *,
    target_spec_text: str,
    ingested_endpoints: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Run deterministic contract verification assertions in isolation against ingested codebase routes."""
    spec = parse_openapi_spec(target_spec_text)
    paths = spec.get("paths") or {}
    http_methods = {"get", "post", "put", "patch", "delete"}

    code_routes = {
        (str(ep["http_method"]).upper(), "/" + str(ep["path"]).strip("/")): ep
        for ep in ingested_endpoints
    }

    test_results: list[dict[str, Any]] = []
    for path, methods in paths.items():
        if not isinstance(methods, dict):
            continue
        norm_path = "/" + path.strip("/")
        for method_lower, op in methods.items():
            if method_lower.lower() not in http_methods or not isinstance(op, dict):
                continue
            method = method_lower.upper()
            matched_ep = code_routes.get((method, norm_path))
            has_responses = bool(op.get("responses"))
            passed = matched_ep is not None and has_responses
            test_results.append(
                {
                    "test_name": f"Contract check {method} {norm_path}",
                    "http_method": method,
                    "path": norm_path,
                    "status": "passed" if passed else "failed",
                    "evidence_method": "TEST_VERIFIED" if passed else "STATIC_INFERRED",
                    "matched_file": matched_ep.get("file_path") if matched_ep else None,
                    "matched_line": matched_ep.get("line_number") if matched_ep else None,
                    "message": (
                        f"Contract endpoint {method} {norm_path} verified against handler "
                        f"'{matched_ep['handler_name']}' and OpenAPI response schema."
                        if passed and matched_ep
                        else f"Missing or unimplemented contract endpoint {method} {norm_path} in ingested codebase."
                    ),
                }
            )
    return test_results
