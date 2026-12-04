"""Unit tests for Git diff parsing, dependency traversal, and explainable risk scoring."""

from analysis_engine.graph.builder import build_architecture_graph
from analysis_engine.graph.models import GraphInputEndpoint, GraphInputFile, GraphInputSymbol
from analysis_engine.impact.change_analyzer import (
    EndpointRecord,
    JourneyRecord,
    SymbolRecord,
    analyze_change_impact,
    parse_unified_diff,
)


def test_parse_unified_diff_extracts_files_and_hunks() -> None:
    diff = """diff --git a/services/payment/main.py b/services/payment/main.py
--- a/services/payment/main.py
+++ b/services/payment/main.py
@@ -10,2 +10,3 @@
 def process_payment():
+    validate()
     return True
"""
    parsed = parse_unified_diff(diff)
    assert len(parsed) == 1
    assert parsed[0].file_path == "services/payment/main.py"
    assert parsed[0].changed_line_ranges == [(10, 12)]


def test_analyze_change_impact_computes_normalized_risk_and_journeys() -> None:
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

    diff = """diff --git a/services/payment/main.py b/services/payment/main.py
--- a/services/payment/main.py
+++ b/services/payment/main.py
@@ -8,2 +8,3 @@
 def process_payment():
+    charge()
     return {"ok": True}
"""

    result = analyze_change_impact(
        diff_text=diff,
        graph_result=graph,
        symbols=[
            SymbolRecord("s1", "process_payment", "services.payment.main.process_payment", "function", "services/payment/main.py", 8, 12),
        ],
        endpoints=[
            EndpointRecord("e1", "POST", "/api/payment/process", "process_payment", "services/payment/main.py", 8, 12),
        ],
        journeys=[
            JourneyRecord(
                journey_id="j1",
                name="Customer Checkout",
                criticality="critical",
                steps=[
                    {
                        "step_id": "st1",
                        "name": "Payment",
                        "expected_endpoint": "/api/payment/process",
                        "file_path": "services/payment/main.py",
                        "line_number": 8,
                        "service_key": "payment",
                    }
                ],
            )
        ],
        test_file_paths=[],
        historical_failure_rate=None,
    )

    assert "services/payment/main.py" in result.modified_files
    assert any(s["name"] == "process_payment" for s in result.changed_symbols)
    assert {"payment", "checkout"}.issubset(set(result.affected_services))
    assert len(result.affected_journeys) == 1
    assert result.affected_journeys[0]["name"] == "Customer Checkout"
    assert len(result.missing_tests) == 1
    assert 0.0 <= result.risk_score <= 100.0
    assert result.risk_category in {"high", "critical"}

    hist_factor = next(f for f in result.risk_factors if f.name == "Historical Failure Data")
    assert hist_factor.available is False
    assert hist_factor.raw_score is None
    assert hist_factor.normalized_weight == 0.0
    assert abs(sum(f.normalized_weight for f in result.risk_factors) - 1.0) < 0.01
