"""Receives Claude Code's hook events and telemetry, and stores each one exactly as it arrived."""

import hmac
import json
import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from functools import cache
from threading import Event, Thread
from typing import Annotated, Any, Literal, NamedTuple

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exception_handlers import http_exception_handler
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Engine, Insert, insert
from sqlalchemy.exc import DataError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from cclog.api_files import keep_copying
from cclog.db import COLLECTOR, engine
from cclog.models import HookEventRaw, TelemetryRaw

log = logging.getLogger(__name__)


@asynccontextmanager
async def copy_files(_: FastAPI) -> AsyncGenerator[None]:
    """Copy the request and response files for as long as the app runs."""
    stop = Event()
    copying = Thread(target=keep_copying, args=(stop,))
    copying.start()
    yield
    stop.set()
    copying.join()


def check_token(sent: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]) -> None:
    """Refuse a request without the token, so no other program can add records."""
    if not hmac.compare_digest(sent.credentials.encode(), os.environ["CCLOG_TOKEN"].encode()):
        raise HTTPException(401)


app = FastAPI(
    lifespan=copy_files,
    dependencies=[Depends(check_token)],
    openapi_url=None,
)


class Received(NamedTuple):
    """One request body: its exact text, what it says, and when it arrived."""

    text: str
    content: dict[str, Any]
    at: datetime


async def receive(request: Request) -> Received:
    """Read the body. Refuse anything but a JSON object."""
    body = await request.body()
    at = datetime.now(UTC)
    try:
        text = body.decode()
        content = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise HTTPException(400, "The body is not JSON") from error
    if not isinstance(content, dict):
        raise HTTPException(400, "The body is not a JSON object")
    return Received(text, content, at)


@cache
def database() -> Engine:
    """Connect as the user that can only add rows."""
    return engine(COLLECTOR)


Body = Annotated[Received, Depends(receive)]
Database = Annotated[Engine, Depends(database)]


def store(database: Engine, row: Insert) -> None:
    """Save one row. `inline` because the collector may not read the new row's id back."""
    with database.begin() as connection:
        connection.execute(row.inline())


# Starlette's class also covers a wrong address, which FastAPI's own doesn't.
@app.exception_handler(StarletteHTTPException)
async def refused(request: Request, error: StarletteHTTPException) -> Response:
    """Log every refusal, such as a wrong token, so lost events leave a trace."""
    log.warning("%s refused: %s", request.url.path, error.status_code)
    return await http_exception_handler(request, error)


@app.exception_handler(SQLAlchemyError)
def not_stored(request: Request, error: SQLAlchemyError) -> Response:
    """Log what failed, never the whole error: Postgres's part can quote the payload."""
    code = getattr(getattr(error, "orig", None), "sqlstate", None)
    log.error("%s not stored: %s, Postgres code %s", request.url.path, type(error).__name__, code)
    # Source: https://opentelemetry.io/docs/specs/otlp/#retryable-response-codes
    # Claude Code sends telemetry again after 503, but not after 400 or 500.
    return Response(status_code=400 if isinstance(error, DataError) else 503)


@app.post("/hook")
def hook(body: Body, database: Database) -> Response:
    """Store one hook event. The empty reply never influences Claude Code."""
    # Source: https://code.claude.com/docs/en/hooks#common-input-fields
    name, session_id = body.content.get("hook_event_name"), body.content.get("session_id")
    if not (isinstance(name, str) and isinstance(session_id, str)):
        raise HTTPException(400, "hook_event_name or session_id is missing")
    row = insert(HookEventRaw).values(
        received_at=body.at,
        hook_event_name=name,
        session_id=session_id,
        # Source: https://code.claude.com/docs/en/hooks#pretooluse-input
        tool_use_id=body.content.get("tool_use_id"),
        payload=body.text,
    )
    store(database, row)
    # Source: https://code.claude.com/docs/en/hooks#http-response-handling
    return Response()


# Source: https://opentelemetry.io/docs/specs/otlp/#otlphttp-request
@app.post("/v1/{signal}")
def telemetry(
    signal: Literal["logs", "metrics", "traces"], body: Body, database: Database
) -> dict[str, Any]:
    """Store one telemetry request. An empty object means everything was stored."""
    row = insert(TelemetryRaw).values(received_at=body.at, signal=signal, payload=body.text)
    store(database, row)
    # Source: https://opentelemetry.io/docs/specs/otlp/#full-success-1
    return {}
