"""Product catalog microservice for the sample e-commerce platform."""

from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.orm import Session

app = FastAPI(title="Product Service")


class ProductItem:
    __tablename__ = "products"


@app.get("/api/products/{product_id}")
def get_product(product_id: str, db: Session) -> dict:
    """Fetch product catalog metadata."""
    db.scalars(select(ProductItem)).first()
    return {"product_id": product_id, "price": 49.99}


@app.get("/api/products")
def list_products(db: Session) -> dict:
    """List available catalog products."""
    db.scalars(select(ProductItem)).all()
    return {"items": []}
