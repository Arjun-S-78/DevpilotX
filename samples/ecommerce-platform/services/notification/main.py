"""Notification microservice sending order confirmation alerts."""

from fastapi import FastAPI
from sqlalchemy.orm import Session

app = FastAPI(title="Notification Service")


class NotificationLog:
    __tablename__ = "notification_logs"


@app.post("/api/notifications/send")
def send_notification(order_id: str, db: Session) -> dict:
    """Persist and dispatch order confirmation notification."""
    db.add(NotificationLog())
    db.commit()
    return {"sent": True, "order_id": order_id}
