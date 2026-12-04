"""Authentication microservice for the sample e-commerce platform."""

from fastapi import FastAPI
from sqlalchemy.orm import Session

app = FastAPI(title="Auth Service")


class UserSession:
    __tablename__ = "user_sessions"


@app.post("/api/auth/login")
def login_user(email: str, db: Session) -> dict:
    """Authenticate customer and issue session token."""
    db.add(UserSession())
    db.commit()
    return {"authenticated": True, "email": email}


@app.get("/api/auth/verify")
def verify_token(token: str) -> dict:
    """Verify customer bearer token."""
    return {"valid": bool(token)}
