"""Unit tests for Failure Simulator static blast-radius prediction and assumptions."""

from analysis_engine.graph.builder import build_architecture_graph
from analysis_engine.graph.models import GraphInputEndpoint, GraphInputFile, GraphInputSymbol
from analysis_engine.impact.failure_simulator import predict_failure_blast_radius


def test_predict_failure_blast_radius_identifies_upstream_services_and_journeys() -> None:
    files = [
        GraphInputFile("r1", "shop", "services/checkout/main.py", "python", "source"),
        GraphInputFile("r1", "shop", "services/payment/main.py", "python", "source"),
    ]
    endpoints = [
        GraphInputEndpoint("r1", "services/checkout/main.py", "POST", "/api/checkout", "checkout", 6),
        GraphInputEndpoint("r1", "services/payment/main.py", "POST", "/api/payment/process", "process_payment", 8),
    ]
    symbols = [
        GraphInputSymbol("r1", "services/checkout/main.py", "checkout", "services.checkout.main.checkout", "function", 6),
        GraphInputSymbol(
            "r1",
            "services/checkout/main.py",
            "HTTP POST http://payment/api/payment/process",
            "services.checkout.main.checkout.http.POST.8",
            "http_call",
            8,
            metadata={"http_method": "POST", "target": "http://payment/api/payment/process", "caller_function": "checkout"},
        ),
        GraphInputSymbol("r1", "services/payment/main.py", "process_payment", "services.payment.main.process_payment", "function", 8),
    ]
    graph = build_architecture_graph(files=files, symbols=symbols, endpoints=endpoints)

    prediction = predict_failure_blast_radius(
        scenario_type="service_unavailable",
        target_service="payment",
        graph_result=graph,
        journeys=[
            {
                "id": "j1",
                "name": "Customer Checkout",
                "criticality": "critical",
                "steps": [{"name": "Payment", "expected_endpoint": "/api/payment/process", "service_key": "payment"}],
            }
        ],
    )

    assert {"payment", "checkout"}.issubset(set(prediction.predicted_impacted_services))
    assert len(prediction.predicted_impacted_journeys) == 1
    assert prediction.evidence_method == "STATIC_INFERRED"
    assert len(prediction.assumptions) >= 2
