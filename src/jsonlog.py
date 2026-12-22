"""Tiny JSON logger: every log line is ONE JSON object.

CloudWatch Logs Insights auto-discovers fields in JSON log lines, so
queries like `stats pct(duration_ms, 95) by event` just work.

Usage:
    from jsonlog import log, ms_since
    log("claude_call_end", request_id=rid, duration_ms=ms_since(t0), stop_reason="end_turn")
"""
import json
import logging
import sys
import time
from datetime import datetime, timezone

_logger = logging.getLogger("app")
_logger.setLevel(logging.INFO)
# Lambda's root handler prefixes every line with "[INFO] <time> <id>",
# which would break "one JSON object per line". Use our own handler instead.
_logger.propagate = False
if not _logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(_handler)

# Tests set this to a list; every log call is then also appended as {"event", "level", **fields}.
# One switch for every module, because each module does `from jsonlog import log`.
capture = None


def log(event, level="INFO", **fields):
    """Write one JSON log line: {"ts", "level", "event", **fields}."""
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "level": level,
        "event": event,
        **fields,
    }
    _logger.log(getattr(logging, level, logging.INFO), json.dumps(record, default=str))
    if capture is not None:
        capture.append({"event": event, "level": level, **fields})


def ms_since(t0):
    """Milliseconds since t0 (a time.perf_counter() value), 1 decimal."""
    return round((time.perf_counter() - t0) * 1000, 1)
