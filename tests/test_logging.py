"""Tests for the structured (JSON) logging and the request-logging middleware."""

import json
import logging
import sys

from fastapi.testclient import TestClient

from app import main
from app.menu_reader import MenuFetchError
from app.logging_config import JsonFormatter, RequestIdFilter, TextFormatter, request_id

client = TestClient(main.app)


def make_record(msg="Served from the cache", level=logging.INFO, exc_info=None, **extra):
    record = logging.getLogger("forkcast").makeRecord(
        "forkcast", level, __file__, 1, msg, (), exc_info, extra=extra
    )
    RequestIdFilter().filter(record)
    return record


def test_json_formatter_outputs_one_json_object_with_extra_fields():
    record = make_record(event="cache_hit", menu_url="https://example.com/menu")

    line = JsonFormatter().format(record)

    assert "\n" not in line
    entry = json.loads(line)
    assert entry["level"] == "INFO"
    assert entry["logger"] == "forkcast"
    assert entry["message"] == "Served from the cache"
    assert entry["event"] == "cache_hit"
    assert entry["menu_url"] == "https://example.com/menu"
    assert entry["timestamp"].endswith("+00:00")
    # Standard LogRecord attributes aren't repeated in the output.
    assert "lineno" not in entry and "args" not in entry


def test_json_formatter_includes_the_exception():
    try:
        raise ValueError("database is down")
    except ValueError:
        record = make_record("Cache lookup failed", logging.ERROR, exc_info=sys.exc_info())

    entry = json.loads(JsonFormatter().format(record))

    assert "ValueError: database is down" in entry["exception"]


def test_json_formatter_handles_values_json_cannot_encode():
    entry = json.loads(JsonFormatter().format(make_record(preferences={"vegan"})))

    assert entry["preferences"] == "{'vegan'}"


def test_request_id_is_added_inside_a_request():
    token = request_id.set("abc123")
    try:
        entry = json.loads(JsonFormatter().format(make_record()))
    finally:
        request_id.reset(token)

    assert entry["request_id"] == "abc123"


def test_text_formatter_appends_extra_fields():
    line = TextFormatter().format(make_record(event="cache_hit", dish_count=3))

    assert line.startswith("INFO:     forkcast: Served from the cache")
    assert "event='cache_hit'" in line and "dish_count=3" in line
    assert "request_id" not in line


def test_each_request_is_logged_with_an_id(caplog):
    with caplog.at_level(logging.INFO, logger="forkcast"):
        response = client.get("/")

    request_logs = [r for r in caplog.records if getattr(r, "event", None) == "request"]
    assert len(request_logs) == 1
    log = request_logs[0]
    assert (log.method, log.path, log.status) == ("GET", "/", 200)
    assert isinstance(log.duration_ms, int)
    assert response.headers["X-Request-ID"]


def test_log_lines_during_a_request_share_its_id(caplog, monkeypatch):
    async def failing_fetch(url):
        raise MenuFetchError("HTTP 404")

    monkeypatch.setattr(main, "fetch_menu_text", failing_fetch)
    with caplog.at_level(logging.INFO, logger="forkcast"):
        response = client.post("/analyze", data={"menu_url": "https://example.com/menu", "preferences": ["vegan"]})

    assert response.status_code == 502
    records = [r for r in caplog.records if r.name == "forkcast"]
    assert [r.event for r in records] == ["menu_fetch_failed", "request"]
    assert records[0].menu_url == "https://example.com/menu"
    assert {r.request_id for r in records} == {response.headers["X-Request-ID"]}


def test_health_checks_are_not_logged(caplog):
    with caplog.at_level(logging.INFO, logger="forkcast"):
        client.get("/healthz")

    assert not [r for r in caplog.records if getattr(r, "event", None) == "request"]
