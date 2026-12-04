"""Unit tests for NetworkX architecture dependency graph builder."""

from analysis_engine.graph.builder import build_architecture_graph
from analysis_engine.graph.models import GraphInputEndpoint, GraphInputFile, GraphInputSymbol


def test_build_architecture_graph_connects_services_endpoints_and_databases() -> None:
    files = [
        GraphInputFile(
            repository_id="repo-1",
            repository_name="ecommerce",
            file_path="services/payment/app.py",
            language="python",
            file_type="source",
        ),
        GraphInputFile(
            repository_id="repo-1",
            repository_name="ecommerce",
            file_path="services/order/app.py",
            language="python",
            file_type="source",
        ),
    ]
    endpoints = [
        GraphInputEndpoint(
            repository_id="repo-1",
            file_path="services/payment/app.py",
            http_method="POST",
            path="/api/payment/process",
            handler_name="process_payment",
            line_number=15,
        ),
        GraphInputEndpoint(
            repository_id="repo-1",
            file_path="services/order/app.py",
            http_method="POST",
            path="/api/orders/create",
            handler_name="create_order",
            line_number=20,
        ),
    ]
    symbols = [
        GraphInputSymbol(
            repository_id="repo-1",
            file_path="services/payment/app.py",
            name="process_payment",
            qualified_name="services.payment.app.process_payment",
            symbol_type="function",
            line_number=15,
        ),
        GraphInputSymbol(
            repository_id="repo-1",
            file_path="services/payment/app.py",
            name="HTTP POST http://order/api/orders/create",
            qualified_name="services.payment.app.process_payment.http.POST.18",
            symbol_type="http_call",
            line_number=18,
            metadata={
                "http_method": "POST",
                "target": "http://order/api/orders/create",
                "caller_function": "process_payment",
            },
        ),
        GraphInputSymbol(
            repository_id="repo-1",
            file_path="services/order/app.py",
            name="Order",
            qualified_name="services.order.app.Order",
            symbol_type="class",
            line_number=8,
            metadata={"table_name": "orders"},
        ),
        GraphInputSymbol(
            repository_id="repo-1",
            file_path="services/order/app.py",
            name="create_order",
            qualified_name="services.order.app.create_order",
            symbol_type="function",
            line_number=20,
        ),
        GraphInputSymbol(
            repository_id="repo-1",
            file_path="services/order/app.py",
            name="DB add(Order)",
            qualified_name="services.order.app.create_order.db.add.22",
            symbol_type="db_usage",
            line_number=22,
            metadata={"operation": "add", "target": "Order", "caller_function": "create_order"},
        ),
    ]

    result = build_architecture_graph(files=files, symbols=symbols, endpoints=endpoints)

    service_keys = {svc.key for svc in result.services}
    assert {"payment", "order"}.issubset(service_keys)

    edge_types = {(e.source_id, e.target_id, e.relationship_type, e.line_number) for e in result.edges}
    assert ("service:payment", "service:order", "CALLS_SERVICE", 18) in edge_types
    assert (
        "function:repo-1:services.payment.app.process_payment:15",
        "endpoint:repo-1:POST:/api/orders/create",
        "CALLS_HTTP",
        18,
    ) in edge_types
    assert (
        "function:repo-1:services.order.app.create_order:20",
        "database:orders",
        "READS_WRITES_DB",
        22,
    ) in edge_types
    assert result.stats["total_services"] == 2
    assert result.stats["total_edges"] >= 6
