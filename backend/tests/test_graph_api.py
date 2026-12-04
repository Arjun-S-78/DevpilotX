"""Integration tests for Architecture Intelligence graph building and filtering APIs."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.tests.conftest import register_and_get_headers


def _create_multi_service_repo(repo_dir: Path) -> None:
    payment_dir = repo_dir / "services" / "payment"
    order_dir = repo_dir / "services" / "order"
    payment_dir.mkdir(parents=True)
    order_dir.mkdir(parents=True)

    (payment_dir / "main.py").write_text(
        '''from fastapi import FastAPI
import httpx

app = FastAPI()


@app.post("/api/payment/process")
def process_payment(order_id: str) -> dict:
    httpx.post("http://order-service/api/orders/create", json={"order_id": order_id})
    return {"paid": True}
''',
        encoding="utf-8",
    )

    (order_dir / "main.py").write_text(
        '''from fastapi import FastAPI
from sqlalchemy.orm import Session

app = FastAPI()


class OrderModel:
    __tablename__ = "orders"


@app.post("/api/orders/create")
def create_order(db: Session) -> dict:
    db.add(OrderModel())
    db.commit()
    return {"created": True}
''',
        encoding="utf-8",
    )


def test_graph_auto_built_on_ingest_and_filterable(client: TestClient, tmp_path: Path) -> None:
    repo_dir = tmp_path / "microservices"
    _create_multi_service_repo(repo_dir)

    headers, _ = register_and_get_headers(client, email="arch@example.com")
    other_headers, _ = register_and_get_headers(client, email="other-arch@example.com", organization_name="Other")

    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Multi-Service E-Commerce"},
    ).json()

    repo = client.post(
        "/api/v1/repositories/connect",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "microservices",
            "provider": "local",
            "local_path": str(repo_dir),
        },
    ).json()

    ingest_res = client.post(f"/api/v1/repositories/{repo['id']}/ingest", headers=headers)
    assert ingest_res.status_code == 200

    # Summary endpoint lists project service & dependency counts
    summaries = client.get("/api/v1/graph", headers=headers)
    assert summaries.status_code == 200
    assert summaries.json()[0]["services_count"] == 2
    assert summaries.json()[0]["dependencies_count"] >= 4

    # Project graph endpoint returns services, nodes, edges with evidence
    graph_res = client.get(f"/api/v1/graph/{project['id']}", headers=headers)
    assert graph_res.status_code == 200
    graph = graph_res.json()
    assert {svc["service_key"] for svc in graph["services"]} == {"payment", "order"}

    call_service_edges = [e for e in graph["edges"] if e["relationship_type"] == "CALLS_SERVICE"]
    assert len(call_service_edges) == 1
    assert call_service_edges[0]["source_label"] == "payment"
    assert call_service_edges[0]["target_label"] == "order"
    assert call_service_edges[0]["evidence_type"] == "STATIC_INFERRED"
    assert call_service_edges[0]["file_path"] == "services/payment/main.py"
    assert call_service_edges[0]["line_number"] == 9

    # Filter by relationship_type and service_key
    filtered = client.get(
        f"/api/v1/graph/{project['id']}",
        headers=headers,
        params={"node_types": "service,endpoint", "relationship_type": "EXPOSES", "service_key": "payment"},
    )
    assert filtered.status_code == 200
    assert all(e["relationship_type"] == "EXPOSES" for e in filtered.json()["edges"])

    # Manual rebuild works
    rebuild_res = client.post(f"/api/v1/graph/{project['id']}/build", headers=headers)
    assert rebuild_res.status_code == 200

    # Cross-org blocked
    assert client.get(f"/api/v1/graph/{project['id']}", headers=other_headers).status_code == 404
