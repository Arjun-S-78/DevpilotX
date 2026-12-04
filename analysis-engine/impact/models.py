"""Dataclasses for ImpactTwin business journey definitions and mapping evidence."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class JourneyStepInput:
    """Normalized definition of a single business journey step."""

    step_order: int
    name: str
    expected_endpoint: str
    expected_http_method: str | None = None
    expected_service: str | None = None


@dataclass(slots=True)
class ParsedJourneyYaml:
    """Validated business journey parsed from YAML."""

    name: str
    criticality: str
    description: str | None
    steps: list[JourneyStepInput]


@dataclass(slots=True)
class JourneyEndpointCandidate:
    """Ingested endpoint record supplied to the journey mapper."""

    endpoint_id: str
    symbol_id: str | None
    http_method: str
    path: str
    handler_name: str
    file_path: str
    line_number: int
    service_key: str | None = None
    has_parse_errors: bool = False
    confidence: float = 1.0


@dataclass(slots=True)
class JourneyStepMappingResult:
    """Evidence-backed mapping result for a single business journey step."""

    step_order: int
    name: str
    expected_endpoint: str
    expected_http_method: str | None
    mapping_status: str  # MAPPED, UNMAPPED, BROKEN, UNVERIFIED
    endpoint_id: str | None = None
    symbol_id: str | None = None
    service_key: str | None = None
    file_path: str | None = None
    line_number: int | None = None
    evidence_method: str = "STATIC_INFERRED"
    confidence: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class JourneyValidationResult:
    """Overall ImpactTwin mapping and dependency health result for a journey."""

    overall_status: str  # mapped, unmapped, broken, unverified
    mapped_count: int
    unmapped_count: int
    broken_count: int
    unverified_count: int
    step_results: list[JourneyStepMappingResult] = field(default_factory=list)
