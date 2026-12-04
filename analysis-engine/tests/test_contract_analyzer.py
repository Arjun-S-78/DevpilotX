"""Unit tests for OpenAPI contract comparison and breaking-change classification."""

from analysis_engine.impact.contract_analyzer import compare_openapi_specs


BASE_SPEC = """
openapi: 3.0.3
info:
  title: Checkout API
  version: 1.0.0
paths:
  /api/payment/process:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/PaymentRequest"
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema:
                type: object
                required: [transaction_id]
                properties:
                  transaction_id: { type: string }
  /api/orders/create:
    post:
      responses:
        "200":
          description: Created
  /api/legacy/ping:
    get:
      responses:
        "200":
          description: Pong
components:
  schemas:
    PaymentRequest:
      type: object
      required: [order_id, amount]
      properties:
        order_id: { type: string }
        amount: { type: number }
        note: { type: string }
"""

TARGET_SPEC = """
openapi: 3.0.3
info:
  title: Checkout API
  version: 2.0.0
paths:
  /api/payment/process:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [order_id, currency]
              properties:
                order_id: { type: integer }
                currency: { type: string }
                metadata: { type: string }
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  status: { type: string }
  /api/orders/create:
    put:
      responses:
        "200":
          description: Replaced
  /api/v2/health:
    get:
      responses:
        "200":
          description: Healthy
"""


def test_compare_openapi_specs_detects_all_breaking_categories_and_warnings() -> None:
    result = compare_openapi_specs(base_spec_text=BASE_SPEC, target_spec_text=TARGET_SPEC)

    assert result.is_breaking is True
    breaking_types = {f.change_type for f in result.breaking_changes}
    assert "removed_endpoint" in breaking_types  # /api/legacy/ping removed
    assert "changed_http_method" in breaking_types  # /api/orders/create POST -> PUT
    assert "removed_required_field" in breaking_types  # body.amount removed
    assert "added_required_field" in breaking_types  # body.currency added as required
    assert "changed_field_type" in breaking_types  # body.order_id string -> integer
    assert "incompatible_response" in breaking_types  # response.transaction_id removed

    warning_types = {f.change_type for f in result.compatibility_warnings}
    assert "optional_field_removed" in warning_types  # body.note removed
    assert "optional_field_added" in warning_types  # body.metadata added
    assert "new_endpoint" in warning_types  # /api/v2/health added
