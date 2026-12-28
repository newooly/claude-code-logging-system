"""Connects to the logger's Postgres database."""

import os

from sqlalchemy import URL, Engine, create_engine

DATABASE = "cclog"

OWNER = "cclog"
COLLECTOR = "cclog_collector"
REPORTS = "cclog_reports"


def engine(user: str, database: str = DATABASE) -> Engine:
    """Sign in as one database user."""
    url = URL.create(
        "postgresql+psycopg",
        username=user,
        password=os.environ[f"{user.upper()}_PASSWORD"],
        host=os.environ.get("CCLOG_POSTGRES_HOST", "127.0.0.1"),
        port=int(os.environ["CCLOG_POSTGRES_PORT"]),
        database=database,
    )
    # Keeps stored values out of SQLAlchemy's part of an error. Postgres's part can still quote
    # them, so never log the whole error.
    return create_engine(
        url,
        hide_parameters=True,
        # Gives up sooner than the 10 seconds a telemetry export waits by default, so the sender
        # still gets the collector's answer
        # Source: https://opentelemetry.io/docs/specs/otel/protocol/exporter/#configuration-options
        connect_args={"connect_timeout": 5},
        # Replaces a connection that broke when Postgres restarted
        pool_pre_ping=True,
    )
