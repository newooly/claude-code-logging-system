"""The database tables."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Cast,
    CheckConstraint,
    ColumnElement,
    DateTime,
    Identity,
    MetaData,
    Text,
    cast,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import UserDefinedType


# A type, not plain JSON with a cast in each query, because it protects every write and read. An
# insert that forgot its cast would store the payload as one JSON string, with no error.
class RawJSON(UserDefinedType[str]):
    """A `json` column written and read as text, so it comes back exactly as it arrived.

    SQLAlchemy's own JSON type parses the text and writes it out again, which changes it.
    """

    cache_ok = True

    def get_col_spec(self, **_: Any) -> str:  # noqa: ANN401
        """Name the Postgres type."""
        # Source: https://www.postgresql.org/docs/18/datatype-json.html#DATATYPE-JSON
        return "JSON"

    def column_expression(self, column: ColumnElement[Any]) -> Cast[str]:
        """Read the stored text instead of parsed JSON."""
        return cast(column, Text)


class Base(DeclarativeBase):
    """Names every constraint the same way."""

    # Source: https://alembic.sqlalchemy.org/en/latest/naming.html#tutorial-constraint-names
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class HookEventRaw(Base):
    """One row per hook payload. Events can arrive repeated or before what they refer to."""

    __tablename__ = "hook_event_raw"
    # Source: https://code.claude.com/docs/en/hooks#defer-a-tool-call-for-later
    # A deferred call sends PreToolUse twice, so a call and event may repeat.
    __table_args__ = {  # noqa: RUF012
        "comment": "One row per hook payload, exactly as received."
    }

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True, comment="Row number."
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        comment="Our clock when the payload arrived: hook input has no timestamp.",
    )
    hook_event_name: Mapped[str] = mapped_column(
        Text,
        comment="Hook: hook_event_name. "
        "Source: https://code.claude.com/docs/en/hooks#common-input-fields",
    )
    session_id: Mapped[str] = mapped_column(
        Text,
        comment="Hook: session_id. "
        "Source: https://code.claude.com/docs/en/hooks#common-input-fields",
    )
    tool_use_id: Mapped[str | None] = mapped_column(
        Text,
        comment="Hook: tool_use_id. Blank for an event that has none, such as Stop. "
        "Source: https://code.claude.com/docs/en/hooks#pretooluse-input",
    )
    payload: Mapped[str] = mapped_column(
        RawJSON,
        comment="The whole hook input, unchanged. "
        "Source: https://code.claude.com/docs/en/hooks#common-input-fields",
    )


class TelemetryRaw(Base):
    """One row per telemetry request."""

    __tablename__ = "telemetry_raw"
    __table_args__ = (
        # Source: https://opentelemetry.io/docs/specs/otlp/#otlphttp-request
        CheckConstraint("signal IN ('logs', 'metrics', 'traces')", name="signal"),
        {"comment": "One row per telemetry request, exactly as received."},
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True, comment="Row number."
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Our clock when the request arrived."
    )
    signal: Mapped[str] = mapped_column(
        Text,
        comment="Which address it was sent to: logs, metrics or traces. "
        "Source: https://opentelemetry.io/docs/specs/otlp/#otlphttp-request",
    )
    payload: Mapped[str] = mapped_column(
        RawJSON,
        comment="The whole request body, unchanged. "
        "Source: https://opentelemetry.io/docs/specs/otlp/#otlphttp-request",
    )
