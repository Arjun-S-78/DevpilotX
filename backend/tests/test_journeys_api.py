"""Integration tests for ImpactTwin journeys, YAML validation, and AI approval gate."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.tests.conftest import register_and_get_headers


def _create_checkout_repo(repo_dir: Path) -> None:
    for svc, code in {
        "auth": '''from fastapi import FastAPI
app = FastAPI()

@app.post("/api/auth/login")
def login():
    return {"ok": True}
''',
        "payment": '''from fastapi import FastAPI
import httpx
app = FastAPI()

@app.post("/api/payment/process")
def process_payment():
    httpx.post("http://order-service/api/orders/create")
    return {"paid": True}
''',
        "order": '''from fastapi import FastAPI
app = FastAPI()

@app.post("/api/orders/create")
def create_order():
    return {"created": True}
''',
    }.items():
        svc_dir = repo_dir / "services" / svc
        svc_dir.mkdir(parents=True)
        (svc_dir / "main.py").write_text(code, encoding="utf-8")


def test_impact_twin_yaml_validation_and_ai_approval_gate(client: TestClient, tmp_path: Path) -> None:
    repo_dir = tmp_path / "checkout-repo"
    _create_checkout_repo(repo_dir)

    headers, _ = register_and_get_headers(client, email="twin@example.com")
    project = client.post("/api/v1/projects", headers=headers, json={"name": "Checkout Platform"}).json()
    repo = client.post(
        "/api/v1/repositories/connect",
        headers=headers,
        json={"project_id": project["id"], "name": "checkout", "provider": "local", "local_path": str(repo_dir)},
    ).json()
    assert client.post(f"/api/v1/repositories/{repo['id']}/ingest", headers=headers).status_code == 200

    # 1. Create YAML journey containing 3 mapped steps + 1 unmapped step
    yaml_payload = """
journey:
  name: Customer Checkout
  criticality: critical
  steps:
    - name: Authentication
      endpoint: /api/auth/login
    - name: Payment
      endpoint: /api/payment/process
    - name: Order Creation
      endpoint: /api/orders/create
    - name: Notification
      endpoint: /api/notifications/send
"""
    create_res = client.post(
        "/api/v1/journeys",
        headers=headers,
        json={"project_id": project["id"], "yaml_content": yaml_payload},
    )
    assert create_res.status_code == 201, create_res.text
    journey = create_res.json()
    assert journey["status"] == "unmapped"
    step_statuses = {s["name"]: s["mapping_status"] for s in journey["steps"]}
    assert step_statuses["Authentication"] == "MAPPED"
    assert step_statuses["Payment"] == "MAPPED"
    assert step_statuses["Order Creation"] == "MAPPED"
    assert step_statuses["Notification"] == "UNMAPPED"

    # Dashboard reflects 1 affected business journey
    dash = client.get("/api/v1/dashboard/overview", headers=headers).json()
    assert dash["affected_business_journeys"] == 1

    # Re-validate endpoint works
    val_res = client.post(f"/api/v1/journeys/{journey['id']}/validate", headers=headers)
    assert val_res.status_code == 200
    assert val_res.json()["mapped_count"] == 3
    assert val_res.json()["unmapped_count"] == 1

    # 2. AI suggestion must start pending_approval + UNVERIFIED, never auto-verified
    suggest_res = client.post(
        "/api/v1/journeys/suggest",
        headers=headers,
        json={"project_id": project["id"], "focus_hint": "Checkout flow"},
    )
    assert suggest_res.status_code == 201, suggest_res.text
    suggested = suggest_res.json()
    assert suggested["is_ai_suggested"] is True
    assert suggested["approval_status"] == "pending_approval"
    assert suggested["evidence_method"] == "AI_SUGGESTED"
    assert all(s["mapping_status"] == "UNVERIFIED" for s in suggested["steps"])

    # Human approves AI suggestion -> deterministic verification maps steps cleanly
    approve_res = client.post(
        f"/api/v1/journeys/{suggested['id']}/approve",
        headers=headers,
        json={"decision": "approve"},
    )
    assert approve_res.status_code == 200
    approved = approve_res.json()
    assert approved["approval_status"] == "approved"
    assert approved["status"] == "mapped"
    assert all(s["mapping_status"] == "MAPPED" for s in approved["steps"])
