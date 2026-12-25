"""Tests of tableau_save_workbook: the save replaces the workbook atomically, or leaves it as it was."""

import asyncio
import os
import shutil
import stat
import sys
import tempfile
import zipfile
from datetime import datetime, tzinfo
from pathlib import Path
from typing import Self

import pydantic
import pytest
from conftest import MINIMAL_TWB
from lxml import etree

from tableau_local_mcp import state, workbook_io
from tableau_local_mcp.tools import calc_fields, workbook
from tableau_local_mcp.workbook_io import _check_path


def _add_field(path: Path, name: str, formula: str) -> str:
    result: str = asyncio.run(
        calc_fields.tableau_add_calculated_field(
            calc_fields.AddCalculatedFieldInput(
                filepath=str(path), field_name=name, formula=formula
            )
        )
    )
    return result


def _save(path: Path, backup: bool = True) -> str:
    result: str = asyncio.run(
        workbook.tableau_save_workbook(
            workbook.SaveWorkbookInput(filepath=str(path), create_backup=backup)
        )
    )
    return result


def _formulas(xml: bytes) -> list[str | None]:
    root = etree.fromstring(xml)
    return [calc.get("formula") for calc in root.iter("calculation")]


def _cached_formulas(path: Path) -> list[str | None]:
    tree = state.context.workbooks[_check_path(str(path))]
    return [calc.get("formula") for calc in tree.getroot().iter("calculation")]


def _disk_formulas(path: Path) -> list[str | None]:
    if path.suffix.lower() == ".twbx":
        with zipfile.ZipFile(path) as archive:
            return _formulas(archive.read("sales.twb"))
    return _formulas(path.read_bytes())


def _temp_files(folder: Path) -> list[Path]:
    """The save's temp files (`~<name>.<random>.tmp`) left in `folder`."""
    return list(folder.glob("~*.tmp"))


@pytest.fixture(params=["twb_path", "twbx_path"])
def workbook_path(request: pytest.FixtureRequest) -> Path:
    """The minimal workbook, once as .twb and once as .twbx."""
    path: Path = request.getfixturevalue(request.param)
    return path


def test_twbx_save_keeps_every_twb_entry(tmp_path: Path) -> None:
    path = tmp_path / "multi.twbx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("a.twb", MINIMAL_TWB)
        archive.writestr("b.twb", MINIMAL_TWB)
    _add_field(path, "Double", "[Amount] * 2")

    assert _save(path).startswith("Workbook saved")
    with zipfile.ZipFile(path) as archive:
        assert archive.namelist() == ["a.twb", "b.twb"]
        assert _formulas(archive.read("a.twb")) == ["[Amount] * 2"]
        assert archive.read("b.twb") == MINIMAL_TWB.encode()


def test_twbx_save_without_backup_keeps_users_tmp_save_file(
    tmp_path: Path, twbx_path: Path
) -> None:
    own_file = tmp_path / "sales.twbx.tmp_save"
    own_file.write_bytes(b"mine")
    _add_field(twbx_path, "Double", "[Amount] * 2")

    assert _save(twbx_path, backup=False).startswith("Workbook saved")
    assert own_file.read_bytes() == b"mine"


@pytest.mark.parametrize(
    ("fixture", "trigger"),
    [
        ("twb_path", "fsync"),
        ("twbx_path", "fsync"),
        ("twbx_path", "build"),
        ("twb_path", "backup"),
        ("twbx_path", "backup"),
    ],
)
def test_failed_save_keeps_original_and_edits(
    request: pytest.FixtureRequest,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fixture: str,
    trigger: str,
) -> None:
    path: Path = request.getfixturevalue(fixture)
    original = path.read_bytes()
    # Edit first: reading a .twbx extracts it into tempfile's folder.
    _add_field(path, "Double", "[Amount] * 2")
    expected = [path.name]
    if trigger == "build":
        monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "no_such_dir"))
    else:
        temp = tmp_path / "temp"
        temp.mkdir()
        expected.append("temp")
        monkeypatch.setattr(tempfile, "tempdir", str(temp))

    if trigger == "fsync":

        def _fail_fsync(_fd: int) -> None:
            raise OSError("fsync failed")

        monkeypatch.setattr(os, "fsync", _fail_fsync)
    elif trigger == "backup":

        def _fail_copy(_src: str, dst: str) -> str:
            Path(dst).write_bytes(b"partial")
            raise OSError("disk full")

        monkeypatch.setattr(shutil, "copy2", _fail_copy)

    assert _save(path).startswith("Error")
    assert path.read_bytes() == original
    assert not list(tmp_path.glob("*.bak"))
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(expected)
    if trigger != "build":
        assert list((tmp_path / "temp").iterdir()) == []
    assert _cached_formulas(path) == ["[Amount] * 2"]


def test_failed_replace_deletes_only_its_own_backup(
    tmp_path: Path, workbook_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = workbook_path.read_bytes()
    earlier = tmp_path / f"{workbook_path.name}.20000101_000000.bak"
    earlier.write_bytes(b"earlier")
    _add_field(workbook_path, "Double", "[Amount] * 2")

    def _fail_replace(*_args: object, **_kwargs: object) -> None:
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(os, "replace", _fail_replace)

    reply = _save(workbook_path)

    assert reply.startswith("Error"), reply
    assert "another program" in reply
    assert "read-only" in reply
    assert workbook_path.read_bytes() == original
    assert list(tmp_path.glob("*.bak")) == [earlier]
    assert earlier.read_bytes() == b"earlier"
    assert not _temp_files(tmp_path)
    assert _cached_formulas(workbook_path) == ["[Amount] * 2"]

    monkeypatch.undo()

    assert _save(workbook_path).startswith("Workbook saved")
    assert _disk_formulas(workbook_path) == ["[Amount] * 2"]


def test_second_disk_check_refuses_change(
    tmp_path: Path, workbook_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _add_field(workbook_path, "Double", "[Amount] * 2")
    real_copymode = shutil.copymode

    def _copymode_then_change(src: str, dst: str) -> None:
        real_copymode(src, dst)
        with open(src, "ab") as f:
            f.write(b" ")

    monkeypatch.setattr(shutil, "copymode", _copymode_then_change)
    changed = workbook_path.read_bytes() + b" "

    reply = _save(workbook_path)

    assert "changed on disk" in reply, reply
    assert workbook_path.read_bytes() == changed
    assert not list(tmp_path.glob("*.bak"))
    assert not _temp_files(tmp_path)
    assert _check_path(str(workbook_path)) not in state.context.workbooks


def test_read_only_target_is_refused(tmp_path: Path, workbook_path: Path) -> None:
    original = workbook_path.read_bytes()
    _add_field(workbook_path, "Double", "[Amount] * 2")
    os.chmod(workbook_path, stat.S_IREAD)
    try:
        reply = _save(workbook_path)
    finally:
        os.chmod(workbook_path, stat.S_IREAD | stat.S_IWRITE)

    assert reply.startswith("Error"), reply
    assert "read-only" in reply
    assert workbook_path.read_bytes() == original
    assert not list(tmp_path.glob("*.bak"))
    assert not _temp_files(tmp_path)
    assert _cached_formulas(workbook_path) == ["[Amount] * 2"]


class _FixedDatetime(datetime):
    @classmethod
    def now(cls, tz: tzinfo | None = None) -> Self:
        return cls(2026, 1, 2, 3, 4, 5, tzinfo=tz)


def test_two_saves_within_one_second_keep_both_backups(
    tmp_path: Path, twb_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(workbook_io, "datetime", _FixedDatetime)
    original = twb_path.read_bytes()

    _add_field(twb_path, "Double", "[Amount] * 2")
    assert _save(twb_path).startswith("Workbook saved")
    after_first = twb_path.read_bytes()
    _add_field(twb_path, "Triple", "[Amount] * 3")
    assert _save(twb_path).startswith("Workbook saved")

    assert (tmp_path / "sales.twb.20260102_030405.bak").read_bytes() == original
    assert (tmp_path / "sales.twb.20260102_030405_1.bak").read_bytes() == after_first


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX file modes")
def test_file_mode_is_kept(workbook_path: Path) -> None:
    os.chmod(workbook_path, 0o640)
    _add_field(workbook_path, "Double", "[Amount] * 2")

    assert _save(workbook_path).startswith("Workbook saved")
    assert stat.S_IMODE(workbook_path.stat().st_mode) == 0o640


def test_output_path_is_rejected() -> None:
    with pytest.raises(pydantic.ValidationError):
        workbook.SaveWorkbookInput.model_validate(
            {"filepath": "sales.twb", "output_path": "other.twb"}
        )
