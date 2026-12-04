# Evaluation Benchmark & Honest Limitations

## 6-Service Sample E-Commerce Evaluation

DevPilot X includes a 6-service sample e-commerce repository (`samples/ecommerce-platform/`) covering:
1. `auth` (`/api/auth/login`, `/api/auth/verify`)
2. `product` (`/api/products/{product_id}`, `/api/products`)
3. `inventory` (`/api/inventory/check`)
4. `payment` (`/api/payment/process`, `/api/payment/refund`)
5. `order` (`/api/orders/create`, `/api/orders/{order_id}`)
6. `notification` (`/api/notifications/send`)

Plus a 6-step `Customer Checkout` ImpactTwin journey (`samples/ecommerce-platform/journey_checkout.yaml`) and OpenAPI v1/v2 contract fixtures.

### Measured Benchmark Results (20 Scripted Change Scenarios)

Evaluated via `analysis-engine/tests/test_ecommerce_benchmark.py`:

| Metric | Observed Result |
| --- | --- |
| Impact Prediction Precision | **0.9744** (`TP=38, FP=1, FN=0`) |
| Impact Prediction Recall | **1.0000** (`TP=38, FP=1, FN=0`) |
| ImpactTwin Journey Hit Rate | **20 / 20 (100%)** |
| OpenAPI Breaking-Change Accuracy | **1.0000 (100%)** |
| Total Execution Time (20 scenarios) | **6.75 ms** (`0.34 ms / scenario`) |

## Honest Limitations

1. **Dynamic HTTP Target Construction**: Calls constructed via complex runtime string builders, external config maps, or service-mesh discovery cannot be statically resolved to an internal endpoint and are surfaced as unresolved external targets rather than guessed.
2. **Asynchronous Event Brokers**: Pub/sub buses (Kafka, RabbitMQ, Celery) are not yet traced as `CALLS_SERVICE` edges; currently synchronous HTTP (`requests`, `httpx`), Python module imports, and SQLAlchemy DB interactions are mapped.
3. **Historical Failure Data**: Until CI/CD or incident telemetry is connected, the 10% historical failure weight in risk scoring is marked unavailable (`None`) and normalized across the remaining 90% of factors—never fabricated.
4. **Failure Simulator Execution**: Container failure injection requires Docker CLI/daemon access and a Compose manifest. When Docker is unavailable on the host, DevPilot X reports `skipped_no_docker` and keeps static predictions strictly separated from observed runtime behavior.
5. **Single-Language Deep AST**: Deep semantic symbol, FastAPI, HTTP client, and SQLAlchemy extraction targets Python repositories; non-Python files are classified and indexed by size/hash/type.
