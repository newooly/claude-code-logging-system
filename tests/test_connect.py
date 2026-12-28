"""Tests for the setup script. They work in a temporary folder and start nothing."""

import json
from pathlib import Path

import pytest

from cclog.connect import HOOK_EVENTS, complete_env, merge, read_env, set_up

URL = "http://127.0.0.1:1"
EXAMPLE = "# a comment\nCCLOG_PASSWORD=\nCCLOG_TOKEN=\nCCLOG_COLLECTOR_PORT=1\n"


def test_env_keeps_set_values_and_fills_the_rest() -> None:
    """Keep values already set, fill blank secrets and add missing lines."""
    env = read_env(complete_env("CCLOG_PASSWORD=invented\n", EXAMPLE))
    assert env["CCLOG_PASSWORD"] == "invented"  # noqa: S105
    assert env["CCLOG_TOKEN"]
    assert env["CCLOG_COLLECTOR_PORT"] == "1"


def test_merge_keeps_other_settings_and_adds_nothing_twice(tmp_path: Path) -> None:
    """Keep the user's own settings, and replace cclog's on a second run."""
    other = {"hooks": [{"type": "command", "command": "true"}]}
    before = {"theme": "x", "env": {"A": "1"}, "hooks": {"Stop": [other]}}
    once = merge(before, URL, "first-token", tmp_path)
    twice = merge(once, URL, "new", tmp_path)
    assert twice["theme"] == "x"
    assert twice["env"]["A"] == "1"
    assert twice["env"]["OTEL_EXPORTER_OTLP_HEADERS"] == "Authorization=Bearer new"
    assert set(twice["hooks"]) == set(HOOK_EVENTS)
    assert twice["hooks"]["Stop"][0] == other
    assert len(twice["hooks"]["Stop"]) == 2
    assert "first-token" not in json.dumps(twice)


def test_merge_refuses_telemetry_that_goes_elsewhere(tmp_path: Path) -> None:
    """Refuse to redirect telemetry that already goes somewhere else."""
    settings = {"env": {"OTEL_EXPORTER_OTLP_ENDPOINT": "http://example.invalid"}}
    with pytest.raises(ValueError, match="OTEL_EXPORTER_OTLP_ENDPOINT"):
        merge(settings, URL, "token", tmp_path)


def test_set_up_backs_up_and_keeps_files_private(tmp_path: Path) -> None:
    """Back up the old settings, and let only this account read the secrets."""
    repo, claude = tmp_path / "repo", tmp_path / "claude"
    repo.mkdir()
    claude.mkdir()
    (repo / ".env.example").write_text(EXAMPLE)
    (claude / "settings.json").write_text('{"theme": "x"}')
    backup = set_up(repo, claude, start=False)
    assert backup is not None
    assert backup.read_text() == '{"theme": "x"}'
    for path in (repo / ".env", claude / "settings.json", claude / "cclog" / "auth-header", backup):
        assert path.stat().st_mode & 0o777 == 0o600
