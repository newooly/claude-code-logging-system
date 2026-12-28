"""Runs the migrations on the logger's database, or on a connection the caller gives."""

from alembic import context
from sqlalchemy import Connection

from cclog.db import OWNER, engine
from cclog.models import Base


def migrate(connection: Connection) -> None:
    """Run the migrations in one transaction."""
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


given = context.config.attributes.get("connection")
if given:
    migrate(given)
else:
    with engine(OWNER).connect() as own:
        migrate(own)
