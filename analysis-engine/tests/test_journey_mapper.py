"""Unit tests for ImpactTwin YAML parsing and journey-to-code mapping statuses."""

import pytest

from analysis_engine.graph.models import GraphEdge
from analysis_engine.impact.journey_mapper import parse_journey_yaml, validate_journey_steps
from analysis_engine.impact.models import JourneyEndpointCandidate, JourneyStepInput


def test_parse_journey_yaml_valid_and_invalid() -> None:
    yaml_text = """
journey:
  name: Customer Checkout
  criticality: critical
  steps:
    - name: Authentication
      endpoint: /api/auth/login
    - name: Payment
      endpoint: /api/payment/process
      method: POST
"""
    parsed = parse_journey_yaml(yaml_text)
    assert parsed.name == "Customer Checkout"
    assert parsed.criticality == "critical"
    assert len(parsed.steps) == 2
    assert parsed.steps[1].expected_http_method == "POST"

    with pytest.raises(ValueError):
        parse_journey_yaml("journey:\n  name: Missing Steps\n")


def test_validate_journey_steps_distinguishes_all_four_statuses() -> None:
    endpoints = [
        JourneyEndpointCandidate(
            endpoint_id="ep-auth",
            symbol_id="sym-auth",
            http_method="POST",
            path="/api/auth/login",
            handler_name="login_user",
            file_path="services/auth/main.py",
            line_number=12,
            service_key="auth",
        ),
        JourneyEndpointCandidate(
            endpoint_id="ep-pay",
            symbol_id="sym-pay",
            http_method="POST",
            path="/api/payment/process",
            handler_name="process_payment",
            file_path="services/payment/main.py",
            line_number=20,
            service_key="payment",
        ),
        JourneyEndpointCandidate(
            endpoint_id="ep-inv",
            symbol_id="sym-inv",
            http_method="GET",
            path="/api/inventory/check",
            handler_name="check_inventory",
            file_path="services/inventory/main.py",
            line_number=10,
            service_key="inventory",
        ),
    ]
    graph_edges = [
        GraphEdge(
            edge_id="e1",
            source_id="fn:pay",
            target_id="service:external:missing",
            source_label="process_payment",
            target_label="http://missing-gateway/charge",
            source_type="function",
            target_type="service",
            relationship_type="CALLS_HTTP",
            file_path="services/payment/main.py",
            line_number=24,
            metadata={"unresolved": True},
        )
    ]

    steps = [
        JourneyStepInput(1, "Authentication", "/api/auth/login", "POST"),
        JourneyStepInput(2, "Inventory", "/api/inventory/check", "POST"),  # Wrong HTTP method -> UNVERIFIED
        JourneyStepInput(3, "Payment", "/api/payment/process", "POST"),  # Broken downstream HTTP -> BROKEN
        JourneyStepInput(4, "Notification", "/api/notify/send", "POST"),  # Missing endpoint -> UNMAPPED
    ]

    result = validate_journey_steps(
        steps=steps,
        endpoints=endpoints,
        graph_edges=graph_edges,
        approval_status="approved",
    )

    statuses = {s.name: s.mapping_status for s in result.step_results}
    assert statuses["Authentication"] == "MAPPED"
    assert statuses["Inventory"] == "UNVERIFIED"
    assert statuses["Payment"] == "BROKEN"
    assert statuses["Notification"] == "UNMAPPED"
    assert result.overall_status == "broken"
