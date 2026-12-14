#!/usr/bin/env python3
"""Extract ERROR events (with stack trace and preceding events) from a Spring/Logback log file.

    python3 scripts/extract_errors.py <file.log> [-o log-corpus] [--context 20]

Writes <output-dir>/<file-name>.jsonl, one JSON object per ERROR/FATAL event:

    {"id", "source", "line", "timestamp", "level", "thread", "logger", "message",
     "stack_trace": [...], "context_before": [event, ...]}

The output holds real log data: keep it out of git (log-corpus/ is ignored). Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, deque
from pathlib import Path
from typing import Iterable, Iterator

# "2026-10-07 07:41:14 ERROR [Class:12] - msg", "[2023-12-31 11:25:42] ERROR [thread]: msg",
# "2026-09-13 10:00:46.925 DEBUG [Class$2:370] : msg"
HEADER = re.compile(
    r"^\[?(?P<timestamp>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?)\]?\s+"
    r"(?P<level>TRACE|DEBUG|INFO|WARN|WARNING|ERROR|FATAL|SEVERE)\b\s*"
    r"(?:\[(?P<tag>[^\]]*)\])?\s*(?:[-:](?=\s|$))?\s*(?P<message>.*)$"
)
LOGGER_TAG = re.compile(r"^[\w.$]+:\d+$")
CAUSED_BY = re.compile(r"^\s*Caused by:\s*(.*)$")
EXCEPTION = re.compile(r"[\w$.]*[\w$](?:Exception|Error|Throwable)\b")
FRAME = re.compile(r"^\s*at\s+([\w$.<>]+)\.([\w$<>]+)\(")
FRAMEWORK = ("java.", "javax.", "jakarta.", "jdk.", "sun.", "com.sun.", "org.springframework.",
             "org.hibernate.", "org.apache.", "com.zaxxer.", "org.aspectj.", "oracle.", "org.jboss.")
ERROR_LEVELS = {"ERROR", "FATAL", "SEVERE"}
CONTEXT_TRACE_LINES = 3


def parse_events(lines: Iterable[str]) -> Iterator[dict]:
    """Groups lines into events: a header line plus every following line that is not a header."""
    event = None
    for number, raw in enumerate(lines, start=1):
        line = raw.rstrip("\r\n")
        header = HEADER.match(line)
        if header:
            if event:
                yield finish(event)
            tag = header["tag"] or ""
            is_logger = bool(LOGGER_TAG.match(tag))
            event = {
                "line": number,
                "timestamp": header["timestamp"],
                "level": header["level"],
                "thread": "" if is_logger else tag,
                "logger": tag if is_logger else "",
                "message": header["message"].strip(),
                "stack_trace": [],
            }
        elif event and line.strip():
            event["stack_trace"].append(line)
    if event:
        yield finish(event)


def finish(event: dict) -> dict:
    # "ERROR [X:2030] -" with the real message on the next line.
    if not event["message"] and event["stack_trace"]:
        event["message"] = event["stack_trace"].pop(0).strip()
    return event


def as_context(event: dict) -> dict:
    """A preceding event, with its trace cut to the first lines and the "Caused by" headers."""
    trace = event["stack_trace"]
    short = trace[:CONTEXT_TRACE_LINES] + [t for t in trace[CONTEXT_TRACE_LINES:] if CAUSED_BY.match(t)]
    return {**event, "stack_trace": short}


def signature(event: dict) -> str:
    """Rough version of the orchestrator's signature (RootException@Class.method), for counting only."""
    cause = first = location = None
    for line in [event["message"], *event["stack_trace"]]:
        caused = CAUSED_BY.match(line)
        frame = FRAME.match(line)
        if caused:
            found = EXCEPTION.search(caused[1])
            cause = found[0] if found else cause
        elif frame:
            if location is None and not frame[1].startswith(FRAMEWORK):
                location = f"{frame[1].rsplit('.', 1)[-1]}.{frame[2]}"
        elif first is None:
            found = EXCEPTION.search(line)
            first = found[0] if found else None
    exception = (cause or first or "ErrorLog").rsplit(".", 1)[-1]
    fallback = event["logger"].split(":")[0] or (event["message"].split() or ["unknown"])[0]
    return f"{exception}@{location or fallback}"


def extract(lines: Iterable[str], source: str, context: int = 20) -> Iterator[dict]:
    previous: deque = deque(maxlen=context)
    index = 0
    for event in parse_events(lines):
        if event["level"] in ERROR_LEVELS:
            index += 1
            yield {"id": f"{source}-{index}", "source": source, **event, "context_before": list(previous)}
        previous.append(as_context(event))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("log_file", type=Path)
    parser.add_argument("-o", "--output-dir", type=Path, default=Path(__file__).resolve().parent.parent / "log-corpus")
    parser.add_argument("--context", type=int, default=20, help="preceding events kept per error (default 20)")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    out = args.output_dir / f"{args.log_file.stem}.jsonl"
    signatures: Counter = Counter()
    context_levels: Counter = Counter()
    with args.log_file.open(encoding="utf-8", errors="replace") as source, out.open("w", encoding="utf-8") as target:
        for record in extract(source, args.log_file.stem, max(0, args.context)):
            signatures[signature(record)] += 1
            context_levels.update(e["level"] for e in record["context_before"])
            target.write(json.dumps(record, ensure_ascii=False) + "\n")

    total = sum(signatures.values())
    print(f"errors: {total}")
    print(f"distinct errors (approx.): {len(signatures)}")
    print(f"ten most frequent cover: {sum(n for _, n in signatures.most_common(10))} of {total}")
    print(f"levels in context: {dict(context_levels)}")
    print(f"written: {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
