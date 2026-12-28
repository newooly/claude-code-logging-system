"""The collector stores what Claude Code sends, exactly as sent, and never influences it."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, select, text

from cclog import collector as service
from cclog.db import COLLECTOR, engine
from cclog.models import HookEventRaw, TelemetryRaw

# What Postgres holds, whatever the model does to it on the way out
STORED = text("payload::text")


@pytest.fixture
def client(database: str, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Send requests with the token to a collector that uses the test database."""
    test_engine = engine(COLLECTOR, database)
    monkeypatch.setitem(service.app.dependency_overrides, service.database, lambda: test_engine)
    return TestClient(service.app, headers={"Authorization": f"Bearer {os.environ['CCLOG_TOKEN']}"})


def test_hook_event_is_stored_and_the_reply_is_empty(
    client: TestClient, reports: Connection
) -> None:
    """An empty success tells Claude Code to carry on, with no decision."""
    session_id = str(uuid4())
    reply = client.post("/hook", json={"session_id": session_id, "hook_event_name": "Stop"})
    assert (reply.status_code, reply.content) == (200, b"")
    stored = select(HookEventRaw.hook_event_name).where(HookEventRaw.session_id == session_id)
    assert reports.scalars(stored).all() == ["Stop"]


def test_hook_text_is_stored_as_sent(client: TestClient, reports: Connection) -> None:
    """Parsing and rewriting the JSON would change its spacing, numbers and accents."""
    call = f"toolu_{uuid4()}"
    sent = (
        f'{{ "session_id":"s",  "hook_event_name": "PreToolUse",\n "tool_use_id":"{call}",'
        ' "tool_input": {"command": "echo café", "timeout": 1.0, "limit": 1e5} }'
    )
    client.post("/hook", content=sent.encode())
    stored = select(STORED).select_from(HookEventRaw).where(HookEventRaw.tool_use_id == call)
    assert reports.scalars(stored).all() == [sent]


@pytest.mark.parametrize(
    ("signal", "first_key"),
    [("logs", "resourceLogs"), ("metrics", "resourceMetrics"), ("traces", "resourceSpans")],
)
def test_telemetry_is_stored_as_sent(
    client: TestClient, reports: Connection, signal: str, first_key: str
) -> None:
    """Each kind of telemetry is stored whole, and the reply says nothing was rejected."""
    sent = f'{{ "{first_key}": [ {{"schemaUrl": "{uuid4()}"}} ] }}'
    reply = client.post(f"/v1/{signal}", content=sent.encode())
    assert (reply.status_code, reply.json()) == (200, {})
    assert reply.headers["content-type"] == "application/json"
    rows = select(STORED).select_from(TelemetryRaw).where(TelemetryRaw.signal == signal)
    assert reports.scalars(rows).all().count(sent) == 1
