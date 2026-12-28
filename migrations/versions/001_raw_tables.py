"""Raw tables: hook events and telemetry, stored as received."""

import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade() -> None:
    """Create both tables. The collector may only add rows, and reports may only read them."""
    op.create_table(
        "hook_event_raw",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
            comment="Row number.",
        ),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Our clock when the payload arrived: hook input has no timestamp.",
        ),
        sa.Column(
            "hook_event_name",
            sa.Text(),
            nullable=False,
            comment="Hook: hook_event_name. "
            "Source: https://code.claude.com/docs/en/hooks#common-input-fields",
        ),
        sa.Column(
            "session_id",
            sa.Text(),
            nullable=False,
            comment="Hook: session_id. "
            "Source: https://code.claude.com/docs/en/hooks#common-input-fields",
        ),
        sa.Column(
            "tool_use_id",
            sa.Text(),
            nullable=True,
            comment="Hook: tool_use_id. Blank for an event that has none, such as Stop. "
            "Source: https://code.claude.com/docs/en/hooks#pretooluse-input",
        ),
        sa.Column(
            "payload",
            sa.JSON(),
            nullable=False,
            comment="The whole hook input, unchanged. "
            "Source: https://code.claude.com/docs/en/hooks#common-input-fields",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_hook_event_raw")),
        comment="One row per hook payload, exactly as received.",
    )
    op.create_table(
        "telemetry_raw",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
            comment="Row number.",
        ),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Our clock when the request arrived.",
        ),
        sa.Column(
            "signal",
            sa.Text(),
            nullable=False,
            comment="Which address it was sent to: logs, metrics or traces. "
            "Source: https://opentelemetry.io/docs/specs/otlp/#otlphttp-request",
        ),
        sa.Column(
            "payload",
            sa.JSON(),
            nullable=False,
            comment="The whole request body, unchanged. "
            "Source: https://opentelemetry.io/docs/specs/otlp/#otlphttp-request",
        ),
        # Source: https://opentelemetry.io/docs/specs/otlp/#otlphttp-request
        sa.CheckConstraint(
            "signal IN ('logs', 'metrics', 'traces')", name=op.f("ck_telemetry_raw_signal")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_telemetry_raw")),
        comment="One row per telemetry request, exactly as received.",
    )
    # Least privilege: each user gets only the rights its job needs, so the collector can't
    # change or delete raw data.
    # Source: https://www.postgresql.org/docs/18/ddl-priv.html#DDL-PRIV
    # CCA: P3; cca-p 158-161
    op.execute("GRANT INSERT ON hook_event_raw, telemetry_raw TO cclog_collector")
    op.execute("GRANT SELECT ON hook_event_raw, telemetry_raw TO cclog_reports")


def downgrade() -> None:
    """Refuse: dropping these tables would delete raw data."""
    raise NotImplementedError("Migration 001 can't be undone: it holds the raw data")
