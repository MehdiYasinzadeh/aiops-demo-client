# aiops-demo-client

A small Spring Boot 4 app (Java 25) that **produces logs for the AIOps platform**: ordinary INFO lines plus three real, unrelated errors with real stack traces (an invalid SQL statement, a Hikari connection-pool timeout, a `NullPointerException`). It exports them with OpenTelemetry (OTLP/HTTP) to the [orchestrator](../aiops-orchestrator), so the whole pipeline can be demonstrated without a real application.

```bash
MANAGEMENT_OPENTELEMETRY_LOGGING_EXPORT_OTLP_HEADERS_AUTHORIZATION="Bearer change-me" ./mvnw spring-boot:run
curl -X POST localhost:8081/api/simulate-burst     # emits 10 normal + 3 error events
```

| Variable | Default | Purpose |
|---|---|---|
| `SERVER_PORT` | `8081` | HTTP port |
| `OTLP_LOGS_ENDPOINT` | `http://localhost:8080/v1/logs` | where logs are sent |
| `DEMO_AUTO_RUN` | `false` | emit a burst automatically at start |
| `MANAGEMENT_OPENTELEMETRY_LOGGING_EXPORT_OTLP_HEADERS_AUTHORIZATION` | none | `Bearer <key>`; must match the orchestrator's `AIOPS_API_KEY` |

The logs appear in Grafana as service `api-transmitter-demo` (unless `spring.application.name` is changed). The three errors become three separate incidents with an AI root cause each. They are emitted close together on one thread on purpose: that is the situation the orchestrator's input hygiene ([ADR 0006](../aiops-orchestrator/docs/adr/0006-rca-input-hygiene_EN.md)) has to handle.

This is a demo tool, not a library; do not point it at a production orchestrator.
