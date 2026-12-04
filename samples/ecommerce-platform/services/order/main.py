"""Order orchestration microservice coordinating checkout steps."""

from fastapi import FastAPI
import httpx
import requests
from sqlalchemy.orm import Session

app = FastAPI(title="Order Service")


class CustomerOrder:
    __tablename__ = "orders"


@app.post("/api/orders/create")
def create_order(product_id: str, amount: float, token: str, db: Session) -> dict:
    """Orchestrate auth, inventory, payment, order persistence, and notification."""
    httpx.get("http://auth/api/auth/verify", params={"token": token})
    httpx.post("http://inventory/api/inventory/check", json={"product_id": product_id, "quantity": 1})
    httpx.post("http://payment/api/payment/process", json={"order_id": "ord-1", "amount": amount, "token": token})
    db.add(CustomerOrder())
    db.commit()
    requests.post("http://notification/api/notifications/send", json={"order_id": "ord-1"})
    return {"order_id": "ord-1", "status": "confirmed"}


@app.get("/api/orders/{order_id}")
def get_order(order_id: str, db: Session) -> dict:
    """Retrieve order status."""
    db.query(CustomerOrder)
    return {"order_id": order_id, "status": "confirmed"}
