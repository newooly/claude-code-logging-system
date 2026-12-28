"""Gives the tests their own database, `test-cclog`. They never open the real one."""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection

from cclog.db import COLLECTOR, OWNER, REPORTS, engine

DATABASE = "test-cclog"


@pytest.fixture(scope="session")
def database() -> str:
    """Build the test database from nothing, with the real migrations."""
    server = engine(OWNER, "postgres").execution_options(isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{DATABASE}" WITH (FORCE)')
        connection.exec_driver_sql(f'CREATE DATABASE "{DATABASE}"')
    config = Config("alembic.ini")
    with engine(OWNER, DATABASE).begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    return DATABASE


@pytest.fixture
def collector(database: str) -> Iterator[Connection]:
    """Connect as the collector. Each statement is saved at once."""
    with engine(COLLECTOR, database).connect() as connection:
        yield connection.execution_options(isolation_level="AUTOCOMMIT")


@pytest.fixture
def reports(database: str) -> Iterator[Connection]:
    """Connect as the reports user. Each statement is saved at once."""
    with engine(REPORTS, database).connect() as connection:
        yield connection.execution_options(isolation_level="AUTOCOMMIT")
