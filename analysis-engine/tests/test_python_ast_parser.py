"""Unit tests for deterministic Python AST + Tree-sitter static parser."""

from analysis_engine.parser.python_ast_parser import parse_python_source


SAMPLE_PAYMENT_SERVICE = '''
from fastapi import APIRouter, Depends
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/payment")


class PaymentRecord:
    __tablename__ = "payments"

    def mark_paid(self, tx_id: str) -> None:
        self.tx_id = tx_id


@router.post("/process")
async def process_payment(order_id: str, db: Session) -> dict:
    """Process a customer checkout payment."""
    existing = db.scalars(select(PaymentRecord)).first()
    resp = httpx.post(f"{ORDER_URL}/api/orders/confirm", json={"order_id": order_id})
    db.commit()
    return {"status": resp.status_code, "existing": bool(existing)}
'''


def test_python_ast_extracts_symbols_endpoints_http_and_db() -> None:
    symbols, endpoints, errors = parse_python_source(SAMPLE_PAYMENT_SERVICE, "app/services/payment.py")
    assert errors == []

    by_type = {}
    for sym in symbols:
        by_type.setdefault(sym.symbol_type, []).append(sym)

    assert any(s.name == "PaymentRecord" and s.metadata.get("table_name") == "payments" for s in by_type["class"])
    assert any(s.name == "mark_paid" for s in by_type["method"])
    assert any(s.name == "process_payment" and s.line_number == 18 for s in by_type["async_function"])
    assert any("httpx" in s.name or "/api/orders/confirm" in s.name for s in by_type["http_call"])
    assert any("commit" in s.name or "select" in s.name for s in by_type["db_usage"])

    assert len(endpoints) == 1
    ep = endpoints[0]
    assert ep.http_method == "POST"
    assert ep.path == "/api/payment/process"
    assert ep.handler_name == "process_payment"
    assert ep.line_number == 18
    assert ep.analysis_method == "STATIC_INFERRED"


def test_tree_sitter_fallback_on_syntax_error() -> None:
    broken_source = """
class CheckoutBroken:
    pass

def valid_before_error():
    return 1

def broken_func(
    return 2
"""
    symbols, endpoints, errors = parse_python_source(broken_source, "app/broken.py")
    assert len(errors) == 1
    assert endpoints == []
    assert any(s.name == "CheckoutBroken" and s.confidence == 0.7 for s in symbols)
    assert any(s.name == "valid_before_error" and s.metadata.get("recovered_with") == "tree-sitter" for s in symbols)
