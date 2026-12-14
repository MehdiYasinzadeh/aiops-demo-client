#!/usr/bin/env python3
"""Send the errors of a corpus (see extract_errors.py) to the orchestrator, one by one, over OTLP/HTTP.

    python3 scripts/replay_errors.py log-corpus/app.jsonl --service app-modelA [--limit 50] [--delay 0.2]
    python3 scripts/replay_errors.py log-corpus/app.jsonl --service app-dup --limit 1 --repeat 20

Use a new --service name per test run: an incident that already has an analysis is not analysed again.
The API key, if the orchestrator has one, is read from AIOPS_API_KEY. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.request
from itertools import islice

ERROR_LEVELS = {"ERROR", "FATAL", "SEVERE"}


def log_record(event: dict) -> dict:
    attributes = {"thread.name": event.get("thread"), "logger.name": event.get("logger"),
                  "exception.stacktrace": "\n".join(event.get("stack_trace") or [])}
    return {
        "severityText": event["level"],
        "body": {"stringValue": event["message"]},
        "attributes": [{"key": k, "value": {"stringValue": v}} for k, v in attributes.items() if v],
    }


def payload(service: str, events: list) -> bytes:
    return json.dumps({"resourceLogs": [{
        "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": service}}]},
        "scopeLogs": [{"logRecords": [log_record(e) for e in events]}],
    }]}).encode()


def with_context(record: dict, sent: set) -> list:
    """The error preceded by its not-yet-sent non-error context (errors are sent by their own records)."""
    events = []
    for event in record.get("context_before", []):
        key = (event.get("line"), event["timestamp"], event["message"])
        if event["level"] not in ERROR_LEVELS and key not in sent:
            sent.add(key)
            events.append(event)
    events.append(record)
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("corpus")
    parser.add_argument("--service", required=True)
    parser.add_argument("--url", default="http://localhost:8080/v1/logs")
    parser.add_argument("--limit", type=int, help="send only the first N errors")
    parser.add_argument("--repeat", type=int, default=1, help="send each error this many times in a row")
    parser.add_argument("--delay", type=float, default=0.1, help="seconds between requests")
    args = parser.parse_args()

    headers = {"Content-Type": "application/json"}
    if os.environ.get("AIOPS_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['AIOPS_API_KEY']}"

    sent_context: set = set()
    errors = 0
    with open(args.corpus, encoding="utf-8") as corpus:
        for line in islice(corpus, args.limit):
            record = json.loads(line)
            events = with_context(record, sent_context)
            for attempt in range(args.repeat):
                body = payload(args.service, events if attempt == 0 else [record])
                urllib.request.urlopen(urllib.request.Request(args.url, body, headers), timeout=30).close()
                errors += 1
                time.sleep(args.delay)
    print(f"sent {errors} errors as service '{args.service}'")


if __name__ == "__main__":
    main()
