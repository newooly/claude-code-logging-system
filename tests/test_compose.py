"""Compose runs exact images, open to this machine only, with passwords from the environment."""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

PORTS = {"CCLOG_POSTGRES_PORT": "25432", "CCLOG_COLLECTOR_PORT": "24318"}
# Invented, so a failing test never prints the real ones
PASSWORDS = {
    "CCLOG_PASSWORD": "owner-test",
    "CCLOG_COLLECTOR_PASSWORD": "collector-test",
    "CCLOG_REPORTS_PASSWORD": "reports-test",
    "CCLOG_TOKEN": "token-test",
}


@pytest.fixture(scope="module")
def compose() -> dict[str, Any]:
    """Read compose.yaml as Docker does, with other ports set."""
    done = subprocess.run(
        ["docker", "compose", "config", "--format", "json"],  # noqa: S607
        env=os.environ | PORTS | PASSWORDS,
        capture_output=True,
        check=True,
        text=True,
    )
    return json.loads(done.stdout)


def test_image_is_pinned_by_digest(compose: dict[str, Any]) -> None:
    """A tag alone can change."""
    image = compose["services"]["postgres"]["image"]
    assert re.fullmatch(r"postgres:18\.7@sha256:[0-9a-f]{64}", image)


def test_every_port_is_open_to_this_machine_only(compose: dict[str, Any]) -> None:
    """Without an address, Docker opens the port to the network."""
    ports = [port for service in compose["services"].values() for port in service.get("ports", [])]
    published = {(port["host_ip"], port["published"]) for port in ports}
    assert published == {("127.0.0.1", port) for port in PORTS.values()}


def test_data_is_kept_in_a_named_volume(compose: dict[str, Any]) -> None:
    """The data outlives the container."""
    volume = compose["services"]["postgres"]["volumes"][0]
    assert (volume["type"], volume["target"]) == ("volume", "/var/lib/postgresql")
    assert volume["source"] in compose["volumes"]


def test_health_check_waits_for_the_real_server(compose: dict[str, Any]) -> None:
    """The first start's temporary server has no TCP."""
    check = compose["services"]["postgres"]["healthcheck"]["test"]
    assert check[:3] == ["CMD", "pg_isready", "--host=127.0.0.1"]


def test_each_container_gets_only_the_passwords_it_uses(compose: dict[str, Any]) -> None:
    """The collector never needs the reports user's password."""
    services = compose["services"]
    given = {name: set(services[name]["environment"]) & set(PASSWORDS) for name in services}
    assert given["collector"] == set(PASSWORDS) - {"CCLOG_REPORTS_PASSWORD"}
    assert given["postgres"] == {"CCLOG_COLLECTOR_PASSWORD", "CCLOG_REPORTS_PASSWORD"}
    assert services["postgres"]["environment"]["POSTGRES_PASSWORD"] == PASSWORDS["CCLOG_PASSWORD"]


def test_postgres_creates_the_users_on_its_first_start(compose: dict[str, Any]) -> None:
    """Its image runs every file in this folder, with its variables."""
    postgres = compose["services"]["postgres"]
    script = postgres["volumes"][1]
    assert script["target"] == "/docker-entrypoint-initdb.d/create_users.sql"
    assert Path(script["source"]).is_file()


def test_migrations_wait_for_postgres(compose: dict[str, Any]) -> None:
    """They would fail against a server that is still starting."""
    needs = compose["services"]["collector"]["depends_on"]
    assert needs["postgres"]["condition"] == "service_healthy"


def test_collector_has_no_system_privileges(compose: dict[str, Any]) -> None:
    """It needs none, so a break-in gains none."""
    collector = compose["services"]["collector"]
    assert collector["cap_drop"] == ["ALL"]
    assert collector["security_opt"] == ["no-new-privileges:true"]


def test_our_image_is_pinned_and_does_not_run_as_root() -> None:
    """Every base image has a digest, and the last user is not an administrator."""
    steps = Path("Dockerfile").read_text(encoding="utf-8").splitlines()
    bases = [step for step in steps if step.startswith("FROM ")]
    assert len(bases) == 2
    assert all(re.search(r"@sha256:[0-9a-f]{64}( AS \w+)?$", base) for base in bases)
    assert [step for step in steps if step.startswith("USER ")][-1] == "USER nobody"
