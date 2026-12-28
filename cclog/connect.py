"""Set up cclog and connect this Mac's Claude Code to it.

    uv run --locked python -m cclog.connect

Fills the blank secrets in `.env`, starts Postgres and the collector, then adds the hooks and
telemetry settings to `~/.claude/settings.json`, after backing it up. The token stays out of that
file, in private files beside it. Prints no secrets.
It is safe to run again.
"""

import json
import os
import secrets
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
SECRET_NAMES = (
    "CCLOG_PASSWORD",
    "CCLOG_COLLECTOR_PASSWORD",
    "CCLOG_REPORTS_PASSWORD",
    "CCLOG_TOKEN",
)

# Source: https://code.claude.com/docs/en/hooks#hook-events
# WorktreeCreate and WorktreeRemove are left out: a hook on either one takes over the git work
# that Claude Code would do itself.
HOOK_EVENTS = [
    "SessionStart",
    "Setup",
    "InstructionsLoaded",
    "UserPromptSubmit",
    "UserPromptExpansion",
    "PreSkillShellCommand",
    "MessageDisplay",
    "PreToolUse",
    "PermissionRequest",
    "PostToolUse",
    "PostToolUseFailure",
    "PostToolBatch",
    "PermissionDenied",
    "Notification",
    "SubagentStart",
    "SubagentStop",
    "TaskCreated",
    "TaskCompleted",
    "Stop",
    "StopFailure",
    "Interrupt",
    "TeammateIdle",
    "ConfigChange",
    "CwdChanged",
    "DirectoryAdded",
    "FileChanged",
    "PreCompact",
    "PostCompact",
    "PreModelSwitch",
    "PostModelSwitch",
    "SessionEnd",
    "Elicitation",
    "ElicitationResult",
]
# Long enough for a server on this computer, short enough not to hold up a session. Only curl has
# this limit: a hook that Claude Code itself cancels can block a model switch.
# Source: https://code.claude.com/docs/en/hooks#premodelswitch-timeouts-and-other-exit-codes
CURL_TIMEOUT_SECONDS = 2


def complete_env(text: str, example: str) -> str:
    """Add the lines `.env` lacks, and fill blank secrets. Values already set are kept."""
    lines = text.splitlines()
    present = {line.partition("=")[0] for line in lines}
    lines += [
        line
        for line in example.splitlines()
        if line.startswith("CCLOG_") and line.partition("=")[0] not in present
    ]
    for number, line in enumerate(lines):
        name, _, value = line.partition("=")
        if name in SECRET_NAMES and not value.strip():
            lines[number] = f"{name}={secrets.token_hex(24)}"
    return "\n".join(lines) + "\n"


def read_env(text: str) -> dict[str, str]:
    """Read `NAME=value` lines, without comments or surrounding quotes."""
    pairs = (line.partition("=") for line in text.splitlines() if not line.startswith("#"))
    return {name: value.strip().strip("\"'") for name, separator, value in pairs if separator}


def telemetry(url: str, files: Path) -> dict[str, str]:
    """Build the variables that switch on logs, metrics, traces and API files."""
    # Source: https://code.claude.com/docs/en/monitoring-usage#common-configuration-variables
    return {
        "CLAUDE_CODE_ENABLE_TELEMETRY": "1",
        "CLAUDE_CODE_ENHANCED_TELEMETRY_BETA": "1",
        "OTEL_LOGS_EXPORTER": "otlp",
        "OTEL_METRICS_EXPORTER": "otlp",
        "OTEL_TRACES_EXPORTER": "otlp",
        "OTEL_EXPORTER_OTLP_PROTOCOL": "http/json",
        "OTEL_EXPORTER_OTLP_ENDPOINT": url,
        # Empty, so no token stays here or comes from the shell: otelHeadersHelper sends it
        # Source: https://code.claude.com/docs/en/settings-reference#how-env-values-interact-with-your-shell
        "OTEL_EXPORTER_OTLP_HEADERS": "",
        "OTEL_LOG_USER_PROMPTS": "1",
        "OTEL_LOG_TOOL_DETAILS": "1",
        "OTEL_LOG_TOOL_CONTENT": "1",
        "OTEL_LOG_RAW_API_BODIES": f"file:{files}",
    }


def merge(settings: dict[str, Any], url: str, folder: Path) -> dict[str, Any]:
    """Return the settings with cclog added. Other hooks and variables are kept."""
    current = settings.get("env", {})
    wanted = telemetry(url, folder / "api")
    # Telemetry already sent here is ours to update. Anything else belongs to the user
    if current.get("OTEL_EXPORTER_OTLP_ENDPOINT") != url:
        clash = sorted(name for name in wanted if current.get(name, wanted[name]) != wanted[name])
        if clash:
            raise ValueError(f"these are already set differently: {', '.join(clash)}")
    # Claude Code runs this to get the telemetry's token, so the token isn't in the settings
    # Source: https://code.claude.com/docs/en/settings-reference#otelheadershelper
    helper = f"cat '{folder / 'otel-headers.json'}'"
    if settings.get("otelHeadersHelper", helper) != helper:
        raise ValueError("otelHeadersHelper is already set differently")
    address = f"{url}/hook"
    # curl reads the token from a private file, so it isn't in the settings or the process list
    # Source: https://curl.se/docs/manpage.html#-H
    # Always 1 on failure: curl can exit with 2, which tells Claude Code to block the action
    # Source: https://code.claude.com/docs/en/hooks#exit-code-2
    command = (
        f"curl -sf -m {CURL_TIMEOUT_SECONDS} -o /dev/null -H @'{folder / 'auth-header'}' "
        f"-H 'Content-Type: application/json' --data-binary @- {address} || exit 1"
    )
    hooks = dict(settings.get("hooks", {}))
    for event in HOOK_EVENTS:
        others = [group for group in hooks.get(event, []) if address not in json.dumps(group)]
        hooks[event] = [*others, {"hooks": [{"type": "command", "command": command}]}]
    env = {**current, **wanted}
    return {**settings, "env": env, "hooks": hooks, "otelHeadersHelper": helper}


def write_private(path: Path, text: str) -> None:
    """Replace a file in one step, readable only by this account."""
    part = path.with_name(f"{path.name}.part")
    part.touch(mode=0o600)
    part.chmod(0o600)
    part.write_text(text, encoding="utf-8")
    os.replace(part, path)


def set_up(repo: Path, claude: Path, *, start: bool = True) -> Path | None:
    """Set everything up. Return the backup of the old settings, if there were any."""
    env_file = repo / ".env"
    text = env_file.read_text(encoding="utf-8") if env_file.exists() else ""
    text = complete_env(text, (repo / ".env.example").read_text(encoding="utf-8"))
    write_private(env_file, text)
    env = read_env(text)
    url = f"http://127.0.0.1:{env['CCLOG_COLLECTOR_PORT']}"

    folder = claude / "cclog"
    for part in (folder, folder / "api", folder / "copy"):
        part.mkdir(mode=0o700, parents=True, exist_ok=True)
    (folder / ".gitignore").write_text("*\n", encoding="utf-8")

    # Read and merge first, so settings that can't be changed stop everything before it starts
    settings_file = claude / "settings.json"
    exists = settings_file.exists()
    settings = json.loads(settings_file.read_text(encoding="utf-8")) if exists else {}
    merged = merge(settings, url, folder)

    if start:
        command = ["docker", "compose", "up", "--build", "--detach", "--wait"]
        subprocess.run(command, cwd=repo, check=True)  # noqa: S603

    bearer = f"Bearer {env['CCLOG_TOKEN']}"
    write_private(folder / "auth-header", f"Authorization: {bearer}\n")
    write_private(folder / "otel-headers.json", json.dumps({"Authorization": bearer}) + "\n")
    backup = None
    if exists:
        backup = folder / f"settings.backup-{datetime.now():%Y%m%d-%H%M%S-%f}.json"
        shutil.copy(settings_file, backup)
        backup.chmod(0o600)
    write_private(settings_file, json.dumps(merged, indent=2) + "\n")
    return backup


def main() -> int:
    """Set up cclog for this account's Claude Code, and say what to do next."""
    try:
        # compose.yaml mounts the folders under ~/.claude, so that is the one to use
        backup = set_up(REPO, Path.home() / ".claude")
    except (ValueError, subprocess.CalledProcessError, FileNotFoundError) as error:
        print(f"Claude Code's settings were not changed: {error}", file=sys.stderr)
        return 1
    if backup:
        print(f"Your old settings are in {backup}")
    print("Connected. Restart Claude Code to start recording.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
