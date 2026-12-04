"""Integration tests for OpenAPI contract ingestion, comparison, consumer mapping, and isolated test runs."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.tests.conftest import register_and_get_headers


def test_contracts_compare_consumer_mapping_and_isolated_execution(client: TestClient, tmp_path: Path) -> None:
    repo_dir = tmp_path / "contract-repo"
    pay_dir = repo_dir / "services" / "payment"
    order_dir = repo_dir / "services" / "order"
    pay_dir.mkdir(parents=True)
    order_dir.mkdir(parents=True)

    (pay_dir / "main.py").write_text(
        '''from fastapi import FastAPI
app = FastAPI()

@app.post("/api/payment/process")
def process_payment():
    return {"ok": True}
''',
        encoding="utf-8",
    )
    (order_dir / "main.py").write_text(
        '''from fastapi import FastAPI
import httpx
app = FastAPI()

@app.post("/api/orders/create")
def create_order():
    httpx.post("http://payment/api/payment/process")
    return {"ok": True}
''',
        encoding="utf-8",
    )

    headers, _ = register_and_get_headers(client, email="contracts@example.com")
    project = client.post("/api/v1/projects", headers=headers, json={"name": "Contracts Lab"}).json()
    repo = client.post(
        "/api/v1/repositories/connect",
        headers=headers,
        json={"project_id": project["id"], "name": "contracts-repo", "provider": "local", "local_path": str(repo_dir)},
    ).json()
    assert client.post(f"/api/v1/repositories/{repo['id']}/ingest", headers=headers).status_code == 200

    base_spec = """
openapi: 3.0.3
info: { title: Payment API, version: 1.0.0 }
paths:
  /api/payment/process:
    post:
      requestBody:
        content:
          application/json:
            schema:
              type: object
              required: [order_id]
              properties:
                order_id: { type: string }
      responses:
        "200": { description: OK }
"""
    target_spec_breaking = """
openapi: 3.0.3
info: { title: Payment API, version: 2.0.0 }
paths:
  /api/payment/process:
    post:
      requestBody:
        content:
          application/json:
            schema:
              type: object
              required: [order_id]
              properties:
                order_id: { type: integer }
      responses:
        "200": { description: OK }
"""

    compare_res = client.post(
        "/api/v1/contracts/compare",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "Payment v1 vs v2",
            "service_name": "payment",
            "base_spec_text": base_spec,
            "target_spec_text": target_spec_breaking,
        },
    )
    assert compare_res.status_code == 201, compare_res.text
    contract = compare_res.json()
    assert contract["is_breaking"] is True
    assert contract["status"] == "breaking"
    assert len(contract["breaking_changes"]) == 1
    assert any(c["name"] == "create_order" for c in (contract["affected_consumers"] or []))

    # Execute isolated contract checks against ingested codebase routes
    test_res = client.post(
        "/api/v1/contracts/tests",
        headers=headers,
        json={"contract_id": contract["id"], "timeout_seconds": 10},
    )
    assert test_res.status_code == 200, test_res.text
    executed = test_res.json()
    assert executed["status"] == "passed"
    assert executed["evidence_method"] == "TEST_VERIFIED"
    assert executed["execution_results"][0]["status"] == "passed"
