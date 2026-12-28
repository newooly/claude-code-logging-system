"""The raw tables keep every payload exactly: the collector adds rows, and reports read them."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import Connection, insert, inspect, select, text
from sqlalchemy.dialects.postgresql import JSON

from cclog.models import Base, HookEventRaw, TelemetryRaw

NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
TABLES = ["hook_event_raw", "telemetry_raw"]
# What Postgres holds, whatever the model does to it on the way in and out
STORED = text("payload::text")


def add(collector: Connection, table: type[Base], **values: str | datetime | None) -> None:
    """Store one row. `inline` because the collector may not read the new row's id back."""
    collector.execute(insert(table).inline().values(received_at=NOW, **values))


def add_event(
    collector: Connection,
    payload: str = "{}",
    name: str = "PreToolUse",
    tool_use_id: str | None = None,
    session_id: str | None = None,
) -> str:
    """Store one hook event, in a new session unless one is given. Return the session's id."""
    session_id = session_id or str(uuid4())
    add(
        collector,
        HookEventRaw,
        hook_event_name=name,
        session_id=session_id,
        tool_use_id=tool_use_id,
        payload=payload,
    )
    return session_id


@pytest.mark.parametrize("user", ["collector", "reports"])
def test_tests_use_their_own_database(user: str, request: pytest.FixtureRequest) -> None:
    """A test can't touch real data."""
    connection = request.getfixturevalue(user)
    assert connection.scalar(text("SELECT current_database()")) == "test-cclog"


def test_payload_comes_back_character_for_character(
    collector: Connection, reports: Connection
) -> None:
    """Parsing and rewriting the JSON would change its spacing and numbers."""
    payload = '{ "hook_event_name":"PreToolUse",\n  "tool_input": {"timeout": 1.0, "limit": 1e5} }'
    session_id = add_event(collector, payload)
    row = select(STORED, HookEventRaw.payload).where(HookEventRaw.session_id == session_id)
    assert reports.execute(row).one() == (payload, payload)


@pytest.mark.parametrize("table", TABLES)
def test_payload_type_is_json(reports: Connection, table: str) -> None:
    """Postgres rewrites `jsonb`, but not `json`."""
    columns = {column["name"]: column["type"] for column in inspect(reports).get_columns(table)}
    assert type(columns["payload"]) is JSON


def test_event_is_stored_before_what_it_points_to(
    collector: Connection, reports: Connection
) -> None:
    """No other row has to exist first."""
    session_id = add_event(collector, name="PostToolUse", tool_use_id="toolu_never_seen")
    stored = select(HookEventRaw.hook_event_name).where(HookEventRaw.session_id == session_id)
    assert reports.scalars(stored).all() == ["PostToolUse"]


def test_one_call_can_send_the_same_event_twice(collector: Connection, reports: Connection) -> None:
    """A deferred call sends PreToolUse again when it continues."""
    call = f"toolu_{uuid4()}"
    session_id = add_event(collector, tool_use_id=call)
    add_event(collector, tool_use_id=call, session_id=session_id)
    stored = select(HookEventRaw.id).where(HookEventRaw.tool_use_id == call)
    assert len(reports.scalars(stored).all()) == 2


@pytest.mark.parametrize("signal", ["logs", "metrics", "traces"])
def test_telemetry_is_stored_as_received(
    collector: Connection, reports: Connection, signal: str
) -> None:
    """Each kind of telemetry is stored unchanged."""
    payload = f'{{ "request" : "{uuid4()}" }}'
    add(collector, TelemetryRaw, signal=signal, payload=payload)
    rows = select(STORED, TelemetryRaw.payload).where(TelemetryRaw.signal == signal)
    assert (payload, payload) in reports.execute(rows).all()
