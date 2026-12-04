"""20-scenario evaluation benchmark on the 6-service sample e-commerce application."""

from pathlib import Path
import time

from analysis_engine.graph.builder import build_architecture_graph
from analysis_engine.graph.models import GraphInputEndpoint, GraphInputFile, GraphInputSymbol
from analysis_engine.impact.change_analyzer import (
    EndpointRecord,
    JourneyRecord,
    SymbolRecord,
    analyze_change_impact,
)
from analysis_engine.impact.contract_analyzer import compare_openapi_specs
from analysis_engine.impact.journey_mapper import parse_journey_yaml, validate_journey_steps
from analysis_engine.impact.models import JourneyEndpointCandidate
from analysis_engine.parser.git_ingestor import ingest_repository_snapshot

ECOMMERCE_DIR = Path(__file__).resolve().parents[2] / "samples" / "ecommerce-platform"


def _make_diff(file_path: str, line_no: int, code_line: str) -> str:
    return (
        f"diff --git a/{file_path} b/{file_path}\n"
        f"--- a/{file_path}\n"
        f"+++ b/{file_path}\n"
        f"@@ -{line_no},1 +{line_no},2 @@\n"
        f"+    {code_line}\n"
    )


def test_ecommerce_six_service_20_scenario_benchmark() -> None:
    """Measure impact precision, recall, breaking-change accuracy, and execution time."""
    summary = ingest_repository_snapshot(provider="local", local_path=str(ECOMMERCE_DIR))
    assert summary.files_scanned >= 10
    assert summary.total_endpoints >= 9

    input_files = []
    input_symbols = []
    input_endpoints = []
    symbol_records = []
    endpoint_records = []
    endpoint_candidates = []
    test_file_paths = []

    for pf in summary.files:
        if pf.file_type == "test":
            test_file_paths.append(pf.file_path)
        input_files.append(
            GraphInputFile("ecommerce", "ecommerce", pf.file_path, pf.language, pf.file_type, pf.content_text)
        )
        for idx, sym in enumerate(pf.symbols):
            sym_id = f"{pf.file_path}:{idx}"
            input_symbols.append(
                GraphInputSymbol(
                    "ecommerce",
                    pf.file_path,
                    sym.name,
                    sym.qualified_name,
                    sym.symbol_type,
                    sym.line_number,
                    sym.signature,
                    sym.metadata,
                )
            )
            symbol_records.append(
                SymbolRecord(
                    sym_id,
                    sym.name,
                    sym.qualified_name,
                    sym.symbol_type,
                    pf.file_path,
                    sym.line_number,
                    sym.end_line_number,
                )
            )
        for idx, ep in enumerate(pf.endpoints):
            ep_id = f"{pf.file_path}:ep:{idx}"
            input_endpoints.append(
                GraphInputEndpoint(
                    "ecommerce",
                    pf.file_path,
                    ep.http_method,
                    ep.path,
                    ep.handler_name,
                    ep.line_number,
                )
            )
            endpoint_records.append(
                EndpointRecord(
                    ep_id,
                    ep.http_method,
                    ep.path,
                    ep.handler_name,
                    pf.file_path,
                    ep.line_number,
                    ep.end_line_number,
                )
            )
            endpoint_candidates.append(
                JourneyEndpointCandidate(
                    ep_id,
                    None,
                    ep.http_method,
                    ep.path,
                    ep.handler_name,
                    pf.file_path,
                    ep.line_number,
                    service_key=pf.file_path.split("/")[1] if pf.file_path.startswith("services/") else "ecommerce",
                )
            )

    graph = build_architecture_graph(files=input_files, symbols=input_symbols, endpoints=input_endpoints)
    assert {"auth", "product", "inventory", "payment", "order", "notification"}.issubset(
        {s.key for s in graph.services}
    )

    # Validate the 6-step Customer Checkout ImpactTwin journey
    journey_yaml = (ECOMMERCE_DIR / "journey_checkout.yaml").read_text(encoding="utf-8")
    parsed_journey = parse_journey_yaml(journey_yaml)
    validation = validate_journey_steps(
        steps=parsed_journey.steps,
        endpoints=endpoint_candidates,
        graph_edges=graph.edges,
        approval_status="approved",
    )
    assert validation.overall_status == "mapped"
    assert validation.mapped_count == 6

    journey_record = JourneyRecord(
        journey_id="checkout",
        name=parsed_journey.name,
        criticality=parsed_journey.criticality,
        steps=[
            {
                "step_id": str(sr.step_order),
                "name": sr.name,
                "expected_endpoint": sr.expected_endpoint,
                "file_path": sr.file_path,
                "line_number": sr.line_number,
                "service_key": sr.service_key,
            }
            for sr in validation.step_results
        ],
    )

    # 20 Scripted Code-Change Scenarios with ground-truth expected impacted services & journey
    scenarios = [
        ("S01: auth login_user change", "services/auth/main.py", 15, {"auth"}, True),
        ("S02: auth verify_token change", "services/auth/main.py", 22, {"auth", "payment", "order"}, True),
        ("S03: product get_product change", "services/product/main.py", 16, {"product", "inventory", "order"}, True),
        ("S04: product list_products change", "services/product/main.py", 23, {"product"}, True),
        ("S05: inventory check_inventory change", "services/inventory/main.py", 17, {"inventory", "order"}, True),
        ("S06: payment process_payment change", "services/payment/main.py", 16, {"payment", "order"}, True),
        ("S07: payment refund_payment change", "services/payment/main.py", 24, {"payment"}, True),
        ("S08: order create_order change", "services/order/main.py", 18, {"order"}, True),
        ("S09: order get_order change", "services/order/main.py", 29, {"order"}, True),
        ("S10: notification send_notification change", "services/notification/main.py", 15, {"notification", "order"}, True),
        ("S11: auth UserSession model change", "services/auth/main.py", 9, {"auth"}, True),
        ("S12: product ProductItem model change", "services/product/main.py", 10, {"product", "inventory", "order"}, True),
        ("S13: inventory InventoryItem model change", "services/inventory/main.py", 11, {"inventory", "order"}, True),
        ("S14: payment PaymentTransaction model change", "services/payment/main.py", 10, {"payment", "order"}, True),
        ("S15: order CustomerOrder model change", "services/order/main.py", 11, {"order"}, True),
        ("S16: notification NotificationLog model change", "services/notification/main.py", 9, {"notification", "order"}, True),
        ("S17: combined payment + inventory change", None, 0, {"payment", "inventory", "order"}, True),
        ("S18: combined product + notification change", None, 0, {"product", "inventory", "notification", "order"}, True),
        ("S19: combined auth verify + payment refund", None, 0, {"auth", "payment", "order"}, True),
        ("S20: test-only edit (no prod impact)", "tests/test_auth.py", 1, set(), False),
    ]

    tp = fp = fn = 0
    journey_hits = 0
    start_time = time.perf_counter()

    for label, file_path, line_no, expected_services, expect_journey in scenarios:
        if label.startswith("S17"):
            diff = _make_diff("services/payment/main.py", 16, "x = 1") + _make_diff("services/inventory/main.py", 17, "y = 2")
        elif label.startswith("S18"):
            diff = _make_diff("services/product/main.py", 16, "x = 1") + _make_diff("services/notification/main.py", 15, "y = 2")
        elif label.startswith("S19"):
            diff = _make_diff("services/auth/main.py", 22, "x = 1") + _make_diff("services/payment/main.py", 24, "y = 2")
        else:
            assert file_path is not None
            diff = _make_diff(file_path, line_no, "# benchmark change")

        result = analyze_change_impact(
            diff_text=diff,
            graph_result=graph,
            symbols=symbol_records,
            endpoints=endpoint_records,
            journeys=[journey_record],
            test_file_paths=test_file_paths,
        )
        predicted = set(result.affected_services)
        tp += len(predicted & expected_services)
        fp += len(predicted - expected_services)
        fn += len(expected_services - predicted)
        if (len(result.affected_journeys) > 0) == expect_journey:
            journey_hits += 1

    elapsed_ms = (time.perf_counter() - start_time) * 1000.0
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0

    # Contract breaking-change detection accuracy across compatible vs breaking specs
    v1 = (ECOMMERCE_DIR / "openapi_payment_v1.yaml").read_text(encoding="utf-8")
    v2_breaking = (ECOMMERCE_DIR / "openapi_payment_v2_breaking.yaml").read_text(encoding="utf-8")
    v1_same = compare_openapi_specs(base_spec_text=v1, target_spec_text=v1)
    v2_diff = compare_openapi_specs(base_spec_text=v1, target_spec_text=v2_breaking)

    contract_checks = [
        (not v1_same.is_breaking),
        v2_diff.is_breaking,
    ]
    breaking_accuracy = sum(1 for ok in contract_checks if ok) / len(contract_checks)

    assert precision >= 0.90, f"Precision too low: {precision:.3f} (TP={tp}, FP={fp}, FN={fn})"
    assert recall >= 0.90, f"Recall too low: {recall:.3f} (TP={tp}, FP={fp}, FN={fn})"
    assert journey_hits == 20
    assert breaking_accuracy == 1.0
    assert elapsed_ms < 5000.0
