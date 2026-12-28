"""The collector copies Claude Code's request and response files, whole and unchanged."""

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cclog import api_files
from cclog.collector import app


@pytest.fixture
def folders(tmp_path: Path) -> tuple[Path, Path]:
    """Make an empty folder for the originals and one for the copies."""
    originals, copies = tmp_path / "api", tmp_path / "copy"
    originals.mkdir()
    copies.mkdir()
    return originals, copies


def contents(folder: Path) -> dict[str, bytes]:
    """Read every file in a folder."""
    return {file.name: file.read_bytes() for file in folder.iterdir()}


def test_copies_equal_the_originals(folders: tuple[Path, Path]) -> None:
    """The index gains a line for each response, so its copy has to grow with it."""
    originals, copies = folders
    for number in (1, 2):
        (originals / f"{number}.request.json").write_bytes(b'{ "messages":[],\n "n": 1.0 }')
        (originals / f"req_{number}.response.json").write_bytes(b'{"content": "caf\xc3\xa9"}')
        with (originals / "index.jsonl").open("ab") as index:
            index.write(b'{"request_id": "req_%d"}\n' % number)
        api_files.copy_new(originals, copies, set())
        assert contents(copies) == contents(originals)


def test_files_written_while_stopped_are_copied_after_the_start(
    folders: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Claude Code writes them whether or not the collector is running."""
    originals, copies = folders
    monkeypatch.setattr(api_files, "ORIGINALS", originals)
    monkeypatch.setattr(api_files, "COPIES", copies)
    monkeypatch.setattr(api_files, "SECONDS_BETWEEN_SCANS", 0.01)
    (originals / "1.request.json").write_bytes(b'{"messages": []}')
    with TestClient(app):
        deadline = time.monotonic() + 5
        while contents(copies) != contents(originals) and time.monotonic() < deadline:
            time.sleep(0.01)
    assert contents(copies) == contents(originals)
