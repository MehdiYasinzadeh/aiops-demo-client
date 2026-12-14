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

## Error corpus from real logs

`scripts/extract_errors.py` (Python 3.9+, standard library only) pulls every `ERROR`/`FATAL` event with its stack trace and the 20 preceding events out of a Spring/Logback log file, one JSON object per line:

```bash
python3 scripts/extract_errors.py /path/to/app.log          # -> log-corpus/app.jsonl
python3 -m unittest discover -s scripts                     # tests
```

`log-corpus/` holds real log data and is git-ignored; never commit it.

Replay a corpus into the orchestrator, one error per request (use a new `--service` name per run):

```bash
python3 scripts/replay_errors.py log-corpus/app.jsonl --service app-run1
python3 scripts/replay_errors.py log-corpus/app.jsonl --service app-dup --limit 1 --repeat 20   # counter check
```

This is a demo tool, not a library; do not point it at a production orchestrator.
