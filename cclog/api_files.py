"""Copies the request and response files Claude Code writes, once each one is complete."""

import json
import logging
import time
from pathlib import Path
from threading import Event

log = logging.getLogger(__name__)

# Where compose.yaml puts the two folders
ORIGINALS = Path("/files/api")
COPIES = Path("/files/copy")

# A copy appears soon after its file, without scanning all the time. A file still being written
# isn't valid JSON yet, so it is only reported after a minute
SECONDS_BETWEEN_SCANS = 5
SECONDS_BEFORE_REPORT = 60


def is_json(content: bytes) -> bool:
    """Tell a complete file from one that is still being written."""
    try:
        json.loads(content)
    except (ValueError, RecursionError):
        return False
    return True


def report(file: Path, reported: set[str]) -> None:
    """Log a file's name, once, when it has stayed invalid for a minute."""
    unchanged = time.time() - file.stat().st_mtime
    if unchanged > SECONDS_BEFORE_REPORT and file.name not in reported:
        log.warning("Not copied, because it is not valid JSON: %s", file.name)
        reported.add(file.name)


def copy_new(originals: Path, copies: Path, reported: set[str]) -> None:
    """Copy every complete file that has no copy yet, and the new lines of the index."""
    done = {copy.name for copy in copies.iterdir()}
    for file in originals.glob("*.json"):
        if file.name in done:
            continue
        content = file.read_bytes()
        if is_json(content):
            # Renamed once it is whole, so a stop never leaves half a copy
            part = copies / f"{file.name}.part"
            part.write_bytes(content)
            part.rename(copies / file.name)
        else:
            report(file, reported)
    # Source: https://code.claude.com/docs/en/monitoring-usage#api-response-body-event
    index = originals / "index.jsonl"
    if index.exists():
        copy_new_lines(index, copies / index.name, reported)


def copy_new_lines(index: Path, copy: Path, reported: set[str]) -> None:
    """Continue the copy from where it ends, up to the last complete line."""
    with index.open("rb") as lines, copy.open("ab") as copied:
        if copied.tell() > index.stat().st_size and index.name not in reported:
            log.warning("Not copied, because it is shorter than its copy: %s", index.name)
            reported.add(index.name)
        lines.seek(copied.tell())
        for line in lines:
            if not line.endswith(b"\n"):
                report(index, reported)
                break
            copied.write(line)


def keep_copying(stop: Event) -> None:
    """Scan until told to stop. Log a failure once, and retry: receiving events matters more."""
    reported: set[str] = set()
    failing = False
    while not stop.wait(SECONDS_BETWEEN_SCANS):
        try:
            copy_new(ORIGINALS, COPIES, reported)
            failing = False
        except OSError as error:
            if not failing:
                log.error("Copying failed, and will be retried: %s", error)
            failing = True
