"""Hyper starts (retries, log folder) and the server's temp folder for logs and extracts."""

import asyncio
import atexit
import os
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from tableauhyperapi import HyperException
from tableauhyperapi.hyperexception import ContextId

from tableau_local_mcp import hyper_engine, state
from tableau_local_mcp.tools.hyper import HyperFileInput, tableau_list_hyper_tables
from tableau_local_mcp.workbook_io import _check_path


class _FlakyHyperProcess:
    """Stands in for HyperProcess: the first `failures` starts raise HyperException."""

    failures = 0
    starts: list[dict[str, str]] = []

    def __init__(self, telemetry: Any, parameters: dict[str, str]) -> None:
        del telemetry  # HyperProcess's signature; unused by the stand-in
        type(self).starts.append(parameters)
        if len(type(self).starts) <= type(self).failures:
            raise HyperException(ContextId(0), f"start {len(type(self).starts)} failed")
        self.parameters = parameters


@pytest.fixture
def flaky(monkeypatch: pytest.MonkeyPatch) -> type[_FlakyHyperProcess]:
    _FlakyHyperProcess.starts = []
    monkeypatch.setattr(hyper_engine, "HyperProcess", _FlakyHyperProcess)
    return _FlakyHyperProcess


def test_start_that_fails_once_is_retried(flaky: type[_FlakyHyperProcess]) -> None:
    flaky.failures = 1

    process = hyper_engine._get_hyper_process({"external_file_blacklist": "*"})

    assert isinstance(process, _FlakyHyperProcess)
    assert len(flaky.starts) == 2
    assert flaky.starts[0] == flaky.starts[1]
    assert process.parameters["external_file_blacklist"] == "*"
    assert "log_dir" in process.parameters


def test_last_failure_propagates(flaky: type[_FlakyHyperProcess]) -> None:
    flaky.failures = hyper_engine._HYPER_START_ATTEMPTS

    with pytest.raises(HyperException) as raised:
        hyper_engine._get_hyper_process()

    assert len(flaky.starts) == hyper_engine._HYPER_START_ATTEMPTS
    assert raised.value.main_message == (
        f"start {hyper_engine._HYPER_START_ATTEMPTS} failed"
    )


@pytest.fixture
def server_temp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty folder as the system temp dir, and no server temp folder created yet."""
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    monkeypatch.setattr(hyper_engine, "_temp_dir", None)
    return temp


def _write_twbx(path: Path, hyper: Path) -> Path:
    """Write a .twbx with `hyper` as Data/Extracts/rich.hyper; the Hyper tools never read its .twb."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("rich.twb", "<workbook />")
        archive.write(hyper, "Data/Extracts/rich.hyper")
    return path


def _list_tables(path: Path) -> str:
    reply: str = asyncio.run(
        tableau_list_hyper_tables(HyperFileInput(filepath=str(path)))
    )
    return reply


def _extract_of(path: Path) -> Path:
    return Path(state.context.hyper_extracts[_check_path(str(path))][0])


def test_temp_folder_is_deleted_on_exit(
    rich_twbx_path: Path, server_temp: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    callbacks: list[tuple[Callable[..., object], tuple[Any, ...], dict[str, Any]]] = []

    def _register(func: Callable[..., object], *args: Any, **kwargs: Any) -> None:
        callbacks.append((func, args, kwargs))

    monkeypatch.setattr(atexit, "register", _register)

    reply = _list_tables(rich_twbx_path)

    assert "50 rows" in reply
    folders = list(server_temp.iterdir())
    assert len(folders) == 1
    assert (folders[0] / "logs").is_dir()
    assert len(list(folders[0].iterdir())) == 2  # logs and the extract's subfolder
    extract = _extract_of(rich_twbx_path)
    assert extract.is_file()
    assert extract.is_relative_to(folders[0])
    assert len(callbacks) == 1

    for func, args, kwargs in callbacks:
        func(*args, **kwargs)

    assert not list(server_temp.iterdir())


def test_replaced_extract_is_deleted(
    rich_twbx_path: Path, session_credit_hyper: Path, server_temp: Path
) -> None:
    del server_temp  # used for its setup only
    _list_tables(rich_twbx_path)
    first = _extract_of(rich_twbx_path)

    _write_twbx(rich_twbx_path, session_credit_hyper)
    stat = rich_twbx_path.stat()
    os.utime(rich_twbx_path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))
    _list_tables(rich_twbx_path)
    second = _extract_of(rich_twbx_path)

    assert second != first
    assert not first.exists()
    assert second.is_file()


def test_extracts_of_two_workbooks_get_own_folders(
    tmp_path: Path, session_credit_hyper: Path, server_temp: Path
) -> None:
    del server_temp  # used for its setup only
    first = _write_twbx(tmp_path / "a" / "rich.twbx", session_credit_hyper)
    second = _write_twbx(tmp_path / "b" / "rich.twbx", session_credit_hyper)

    first_extract = Path(hyper_engine._resolve_hyper_path(str(first)))
    second_extract = Path(hyper_engine._resolve_hyper_path(str(second)))

    assert first_extract != second_extract
    assert first_extract.is_file()
    assert second_extract.is_file()
