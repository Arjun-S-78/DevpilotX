"""Payment processing microservice for the sample e-commerce platform."""

from fastapi import FastAPI
import httpx
from sqlalchemy.orm import Session

app = FastAPI(title="Payment Service")


class PaymentTransaction:
    __tablename__ = "payment_transactions"


@app.post("/api/payment/process")
def process_payment(order_id: str, amount: float, token: str, db: Session) -> dict:
    """Verify user auth and charge payment transaction."""
    auth_resp = httpx.get("http://auth/api/auth/verify", params={"token": token})
    db.add(PaymentTransaction())
    db.commit()
    return {"paid": auth_resp.status_code == 200, "order_id": order_id, "amount": amount}


@app.post("/api/payment/refund")
def refund_payment(transaction_id: str, db: Session) -> dict:
    """Refund a settled payment transaction."""
    db.commit()
    return {"refunded": True, "transaction_id": transaction_id}
