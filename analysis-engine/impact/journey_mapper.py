"""Deterministic ImpactTwin YAML parser and journey-to-code mapper."""

import yaml

from analysis_engine.graph.models import GraphEdge
from analysis_engine.impact.models import (
    JourneyEndpointCandidate,
    JourneyStepInput,
    JourneyStepMappingResult,
    JourneyValidationResult,
    ParsedJourneyYaml,
)

VALID_CRITICALITIES = {"low", "medium", "high", "critical"}


def parse_journey_yaml(yaml_text: str) -> ParsedJourneyYaml:
    """Parse and validate a business journey YAML specification."""
    try:
        raw = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid journey YAML: {exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError("Journey YAML must be a mapping containing a 'journey' root object.")

    journey_obj = raw.get("journey") if isinstance(raw.get("journey"), dict) else raw
    name = journey_obj.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Journey YAML must define a non-empty 'name'.")

    criticality = str(journey_obj.get("criticality", "medium")).strip().lower()
    if criticality not in VALID_CRITICALITIES:
        raise ValueError(f"Invalid criticality '{criticality}'. Must be one of {sorted(VALID_CRITICALITIES)}.")

    description = journey_obj.get("description")
    raw_steps = journey_obj.get("steps")
    if not isinstance(raw_steps, list) or len(raw_steps) == 0:
        raise ValueError("Journey YAML must define a non-empty 'steps' list.")

    steps: list[JourneyStepInput] = []
    for idx, step in enumerate(raw_steps, start=1):
        if not isinstance(step, dict):
            raise ValueError(f"Step {idx} must be a YAML mapping.")
        step_name = step.get("name")
        endpoint = step.get("endpoint")
        if not isinstance(step_name, str) or not step_name.strip():
            raise ValueError(f"Step {idx} must define a non-empty 'name'.")
        if not isinstance(endpoint, str) or not endpoint.strip():
            raise ValueError(f"Step {idx} ('{step_name}') must define an 'endpoint'.")
        method = step.get("method") or step.get("http_method")
        steps.append(
            JourneyStepInput(
                step_order=idx,
                name=step_name.strip(),
                expected_endpoint=endpoint.strip(),
                expected_http_method=str(method).strip().upper() if method else None,
                expected_service=str(step["service"]).strip() if step.get("service") else None,
            )
        )

    return ParsedJourneyYaml(
        name=name.strip(),
        criticality=criticality,
        description=str(description).strip() if description else None,
        steps=steps,
    )


def _normalize_path(path: str) -> str:
    cleaned = path.strip().split("?")[0]
    if not cleaned.startswith("/"):
        cleaned = "/" + cleaned
    return cleaned.rstrip("/") or "/"


def _match_endpoint_path(expected: str, candidate: str) -> tuple[bool, float]:
    norm_exp = _normalize_path(expected)
    norm_cand = _normalize_path(candidate)
    if norm_exp == norm_cand:
        return True, 1.0

    exp_parts = norm_exp.split("/")
    cand_parts = norm_cand.split("/")
    if len(exp_parts) != len(cand_parts):
        return False, 0.0

    for ep_seg, cand_seg in zip(exp_parts, cand_parts):
        if cand_seg.startswith("{") and cand_seg.endswith("}"):
            continue
        if ep_seg.startswith("{") and ep_seg.endswith("}"):
            continue
        if ep_seg != cand_seg:
            return False, 0.0
    return True, 0.85


def validate_journey_steps(
    *,
    steps: list[JourneyStepInput],
    endpoints: list[JourneyEndpointCandidate],
    graph_edges: list[GraphEdge],
    approval_status: str = "approved",
) -> JourneyValidationResult:
    """Map journey steps to verified endpoint/symbol evidence and check downstream dependencies."""
    results: list[JourneyStepMappingResult] = []

    for step in steps:
        if approval_status != "approved":
            # AI-suggested or unapproved steps can never be represented as verified facts
            results.append(
                JourneyStepMappingResult(
                    step_order=step.step_order,
                    name=step.name,
                    expected_endpoint=step.expected_endpoint,
                    expected_http_method=step.expected_http_method,
                    mapping_status="UNVERIFIED",
                    evidence_method="AI_SUGGESTED",
                    confidence=0.4,
                    details={
                        "reason": "Awaiting explicit human approval before static verification.",
                        "approval_status": approval_status,
                    },
                )
            )
            continue

        matches: list[tuple[JourneyEndpointCandidate, float]] = []
        for ep in endpoints:
            matched, path_conf = _match_endpoint_path(step.expected_endpoint, ep.path)
            if not matched:
                continue
            if step.expected_http_method and ep.http_method.upper() != step.expected_http_method.upper():
                continue
            if step.expected_service and ep.service_key and ep.service_key != step.expected_service:
                continue
            matches.append((ep, round(min(path_conf, ep.confidence), 2)))

        if not matches:
            # Check if endpoint exists under a different HTTP method to distinguish UNVERIFIED vs UNMAPPED
            wrong_method_matches = [
                ep
                for ep in endpoints
                if _match_endpoint_path(step.expected_endpoint, ep.path)[0]
            ]
            if wrong_method_matches:
                cand = wrong_method_matches[0]
                results.append(
                    JourneyStepMappingResult(
                        step_order=step.step_order,
                        name=step.name,
                        expected_endpoint=step.expected_endpoint,
                        expected_http_method=step.expected_http_method,
                        mapping_status="UNVERIFIED",
                        endpoint_id=cand.endpoint_id,
                        symbol_id=cand.symbol_id,
                        service_key=cand.service_key,
                        file_path=cand.file_path,
                        line_number=cand.line_number,
                        evidence_method="STATIC_INFERRED",
                        confidence=0.5,
                        details={
                            "reason": (
                                f"Path '{cand.path}' exists for {cand.http_method}, "
                                f"but step expects {step.expected_http_method}."
                            )
                        },
                    )
                )
            else:
                results.append(
                    JourneyStepMappingResult(
                        step_order=step.step_order,
                        name=step.name,
                        expected_endpoint=step.expected_endpoint,
                        expected_http_method=step.expected_http_method,
                        mapping_status="UNMAPPED",
                        evidence_method="STATIC_INFERRED",
                        confidence=0.0,
                        details={
                            "reason": f"No endpoint matching '{step.expected_endpoint}' was found in ingested repositories."
                        },
                    )
                )
            continue

        # Sort highest confidence match first
        matches.sort(key=lambda item: item[1], reverse=True)
        chosen, confidence = matches[0]

        # Inspect downstream edges connected to this endpoint or its handler/service
        downstream_edges = [
            edge
            for edge in graph_edges
            if (
                (edge.file_path == chosen.file_path and edge.source_label == chosen.handler_name)
                or (
                    edge.source_type == "endpoint"
                    and chosen.path in edge.source_label
                )
            )
        ]

        broken_deps = [
            {
                "target": edge.target_label,
                "relationship": edge.relationship_type,
                "file_path": edge.file_path,
                "line_number": edge.line_number,
                "reason": "Downstream HTTP target could not be resolved to any ingested service endpoint.",
            }
            for edge in downstream_edges
            if edge.metadata.get("unresolved") is True
        ]

        if chosen.has_parse_errors:
            status = "BROKEN"
            reason = f"Source file '{chosen.file_path}' has syntax parse errors."
            confidence = min(confidence, 0.5)
        elif broken_deps:
            status = "BROKEN"
            reason = (
                f"Handler '{chosen.handler_name}' calls unresolved downstream dependency "
                f"'{broken_deps[0]['target']}'."
            )
        elif confidence < 0.75:
            status = "UNVERIFIED"
            reason = "Matched via low-confidence path inference."
        else:
            status = "MAPPED"
            reason = f"Verified against {chosen.http_method} {chosen.path} ({chosen.handler_name})."

        results.append(
            JourneyStepMappingResult(
                step_order=step.step_order,
                name=step.name,
                expected_endpoint=step.expected_endpoint,
                expected_http_method=step.expected_http_method or chosen.http_method,
                mapping_status=status,
                endpoint_id=chosen.endpoint_id,
                symbol_id=chosen.symbol_id,
                service_key=chosen.service_key,
                file_path=chosen.file_path,
                line_number=chosen.line_number,
                evidence_method="STATIC_INFERRED",
                confidence=confidence,
                details={
                    "reason": reason,
                    "handler_name": chosen.handler_name,
                    "matched_path": chosen.path,
                    "matched_method": chosen.http_method,
                    "downstream_dependencies": [
                        {
                            "target": edge.target_label,
                            "relationship": edge.relationship_type,
                            "file_path": edge.file_path,
                            "line_number": edge.line_number,
                            "unresolved": bool(edge.metadata.get("unresolved")),
                        }
                        for edge in downstream_edges
                    ],
                    "broken_dependencies": broken_deps,
                },
            )
        )

    mapped_count = sum(1 for r in results if r.mapping_status == "MAPPED")
    unmapped_count = sum(1 for r in results if r.mapping_status == "UNMAPPED")
    broken_count = sum(1 for r in results if r.mapping_status == "BROKEN")
    unverified_count = sum(1 for r in results if r.mapping_status == "UNVERIFIED")

    if broken_count > 0:
        overall = "broken"
    elif unmapped_count > 0:
        overall = "unmapped"
    elif unverified_count > 0:
        overall = "unverified"
    else:
        overall = "mapped"

    return JourneyValidationResult(
        overall_status=overall,
        mapped_count=mapped_count,
        unmapped_count=unmapped_count,
        broken_count=broken_count,
        unverified_count=unverified_count,
        step_results=results,
    )
