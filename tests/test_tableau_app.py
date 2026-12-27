"""tools/tableau_app.py: starts no Tableau, the processes are replaced."""

import importlib.util
import json
import os
from pathlib import Path
from types import ModuleType

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "tableau_app.py"


@pytest.fixture
def tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("tableau_app", _SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_open_refuses_while_tableau_runs(
    tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workbook = tmp_path / "demo.twbx"
    assert "no such file" in tool.open_workbook(workbook)
    workbook.touch()
    monkeypatch.setattr(tool, "running", lambda: ["12", "34"])
    assert "still running (process 12, 34)" in tool.open_workbook(workbook)


def test_open_starts_tableau_in_the_background(
    tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workbook = tmp_path / "demo.twbx"
    workbook.touch()
    app = tmp_path / "Tableau Public (Apple silicon).app"
    app.mkdir()
    commands: list[tuple[str, ...]] = []

    async def run(*command: str) -> tuple[int, str]:
        commands.append(command)
        return 0, ""

    monkeypatch.setattr(tool, "APPS_DIR", tmp_path)
    monkeypatch.setattr(tool, "running", list)
    monkeypatch.setattr(tool, "_run", run)
    assert tool.open_workbook(workbook) == ""
    assert commands == [
        ("/usr/bin/open", "-g", "-a", str(app), str(workbook.resolve()))
    ]


def test_missing_app_and_log_are_reported(tool: ModuleType, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no Tableau Public"):
        tool.find_app(tmp_path)
    with pytest.raises(FileNotFoundError, match="no log"):
        tool.newest_log(tmp_path)


def test_newest_log_is_the_one_written_last(tool: ModuleType, tmp_path: Path) -> None:
    for name, time in (("log.txt", 200), ("log_1.txt", 100)):
        (tmp_path / name).touch()
        os.utime(tmp_path / name, (time, time))
    assert tool.newest_log(tmp_path).name == "log.txt"


def test_log_entries_are_filtered(tool: ModuleType) -> None:
    entries = [
        {"ts": "1", "sev": "info", "k": "open", "v": {"file": "demo.twbx"}},
        {"ts": "2", "sev": "error", "k": "msg", "v": "x" * 1000},
    ]
    text = "\n".join(["not json", "[1]", *map(json.dumps, entries)])
    (error,) = tool.read_log(text, None)
    assert error.startswith("2 error msg: xxx")
    assert len(error) < 700
    assert tool.read_log(text, "DEMO") == ['1 info open: {"file": "demo.twbx"}']
