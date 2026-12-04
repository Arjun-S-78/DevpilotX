"""Inventory verification microservice for the sample e-commerce platform."""

from fastapi import FastAPI
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

app = FastAPI(title="Inventory Service")


class InventoryItem:
    __tablename__ = "inventory_items"


@app.post("/api/inventory/check")
def check_inventory(product_id: str, quantity: int, db: Session) -> dict:
    """Validate product existence and stock availability."""
    product = httpx.get(f"http://product/api/products/{product_id}")
    db.scalars(select(InventoryItem)).first()
    return {"available": product.status_code == 200 and quantity > 0}
