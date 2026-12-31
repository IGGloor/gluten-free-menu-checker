"""Logging setup: one JSON object per line in production, readable text locally.

Log calls put their data in `extra=` fields instead of the message, so they can be searched:

    logger.info("Served from the cache", extra={"event": "cache_hit", "menu_url": menu_url})

prints (as JSON) {"timestamp": ..., "level": "INFO", "logger": "forkcast", "message": "Served from the cache",
"request_id": "3f2a...", "event": "cache_hit", "menu_url": "https://..."}

LOG_FORMAT picks the format: "json" or "text". The default is JSON on Vercel and AWS Lambda, text elsewhere.
LOG_LEVEL sets the level (default INFO).
"""

import json
import logging
import os
import sys
from contextvars import ContextVar
from datetime import datetime, timezone

# The current request's id, set by the request middleware in main.py, so every log line of one
# request can be found together.
request_id: ContextVar[str | None] = ContextVar("request_id", default=None)

# Attributes every LogRecord has. Anything else on a record came from `extra=`.
_STANDARD_ATTRS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


class RequestIdFilter(logging.Filter):
    """Adds the current request's id to each record (None outside a request)."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        entry.update({key: value for key, value in vars(record).items() if key not in _STANDARD_ATTRS})
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


class TextFormatter(logging.Formatter):
    """The old local format, with any extra fields appended as key=value."""

    def __init__(self) -> None:
        super().__init__("%(levelname)s:     %(name)s: %(message)s")

    def formatMessage(self, record: logging.LogRecord) -> str:  # runs before any traceback is added
        text = super().formatMessage(record)
        extras = {
            key: value
            for key, value in vars(record).items()
            if key not in _STANDARD_ATTRS and key != "request_id" and value is not None
        }
        if extras:
            text += "  " + " ".join(f"{key}={value!r}" for key, value in extras.items())
        return text


def setup_logging() -> None:
    on_platform = os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME")
    log_format = os.getenv("LOG_FORMAT", "json" if on_platform else "text").lower()

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(JsonFormatter() if log_format == "json" else TextFormatter())
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(), handlers=[handler], force=True)
