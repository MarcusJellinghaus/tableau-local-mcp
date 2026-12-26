"""Tests of tableau_save_workbook: the save replaces the workbook atomically, or leaves it as it was."""

import asyncio
import os
import shutil
import stat
import sys
import tempfile
import time
import zipfile
from datetime import datetime, tzinfo
from pathlib import Path
from typing import Self

import pydantic
import pytest
from conftest import MINIMAL_TWB
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state, twb_writer, workbook_io
from tableau_local_mcp.models_common import DatasourceSelector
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


def _list_fields(path: Path) -> str:
    result: str = asyncio.run(
        workbook.tableau_list_fields(DatasourceSelector(filepath=str(path)))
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


def _entry_metadata(path: Path) -> tuple[bytes, list[tuple[object, ...]]]:
    """The archive comment, and per entry: name, date_time, compress_type, external_attr, comment."""
    with zipfile.ZipFile(path) as archive:
        return archive.comment, [
            (
                info.filename,
                info.date_time,
                info.compress_type,
                info.external_attr,
                info.comment,
            )
            for info in archive.infolist()
        ]


def test_twbx_save_keeps_entry_metadata_and_comment(tmp_path: Path) -> None:
    path = tmp_path / "sales.twbx"
    twb_info = zipfile.ZipInfo("sales.twb", date_time=(2020, 1, 2, 3, 4, 6))
    twb_info.compress_type = zipfile.ZIP_DEFLATED
    twb_info.external_attr = 0o100640 << 16
    twb_info.comment = b"the workbook"
    other_info = zipfile.ZipInfo("Image/logo.txt", date_time=(2019, 5, 6, 7, 8, 10))
    other_info.compress_type = zipfile.ZIP_STORED
    other_info.comment = b"an image"
    with zipfile.ZipFile(path, "w") as archive:
        archive.comment = b"archive comment"
        archive.writestr(twb_info, MINIMAL_TWB)
        archive.writestr(other_info, "keep me")
    before = _entry_metadata(path)
    _add_field(path, "Double", "[Amount] * 2")

    assert _save(path).startswith("Workbook saved")
    assert _entry_metadata(path) == before
    assert _disk_formulas(path) == ["[Amount] * 2"]


def test_same_content_gives_same_twbx_bytes(
    tmp_path: Path, twbx_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copy_path = tmp_path / "copy.twbx"
    shutil.copyfile(twbx_path, copy_path)
    _add_field(twbx_path, "Double", "[Amount] * 2")
    _add_field(copy_path, "Double", "[Amount] * 2")
    assert _save(twbx_path).startswith("Workbook saved")
    real_localtime = time.localtime

    def _localtime_one_hour_later(secs: float | None = None) -> time.struct_time:
        return real_localtime((time.time() if secs is None else secs) + 3600)

    # zipfile stamps an entry it builds from a file with time.localtime of its mtime.
    monkeypatch.setattr(time, "localtime", _localtime_one_hour_later)

    assert _save(copy_path).startswith("Workbook saved")
    assert copy_path.read_bytes() == twbx_path.read_bytes()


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
        ("twb_path", "temp"),
        ("twbx_path", "temp"),
        ("twb_path", "fsync"),
        ("twbx_path", "fsync"),
        ("twbx_path", "build"),
        ("twb_path", "backup"),
        ("twbx_path", "backup"),
        ("twb_path", "content"),
        ("twbx_path", "content"),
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
    _add_field(path, "Double", "[Amount] * 2")

    if trigger == "temp":

        def _fail_mkstemp(*_args: object, **_kwargs: object) -> tuple[int, str]:
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(tempfile, "mkstemp", _fail_mkstemp)
    elif trigger == "build":

        def _fail_writestr(*_args: object, **_kwargs: object) -> None:
            raise OSError("write failed")

        monkeypatch.setattr(zipfile.ZipFile, "writestr", _fail_writestr)
    elif trigger == "fsync":

        def _fail_fsync(_fd: int) -> None:
            raise OSError("fsync failed")

        monkeypatch.setattr(os, "fsync", _fail_fsync)
    elif trigger == "backup":

        def _fail_copy(_src: str, dst: str) -> str:
            Path(dst).write_bytes(b"partial")
            raise OSError("disk full")

        monkeypatch.setattr(shutil, "copy2", _fail_copy)
    elif trigger == "content":
        real_serialize = twb_writer.serialize

        def _changed_serialize(tree: etree._ElementTree, newline: str) -> bytes:
            return real_serialize(tree, newline).replace(
                b"[Amount] * 2", b"[Amount] * 3"
            )

        monkeypatch.setattr(twb_writer, "serialize", _changed_serialize)

    expected = "nothing was written" if trigger == "content" else "Could not write"
    with pytest.raises(ToolFailure, match=expected) as info:
        _save(path)
    assert "edits are still in memory" in str(info.value)
    assert path.read_bytes() == original
    assert not list(tmp_path.glob("*.bak"))
    assert [p.name for p in tmp_path.iterdir()] == [path.name]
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

    with pytest.raises(ToolFailure, match="Could not write") as info:
        _save(workbook_path)

    assert "Access is denied" in str(info.value)
    assert "close any program that has it open" in str(info.value)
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

    with pytest.raises(ToolFailure, match="changed on disk"):
        _save(workbook_path)

    assert workbook_path.read_bytes() == changed
    assert not list(tmp_path.glob("*.bak"))
    assert not _temp_files(tmp_path)
    assert _check_path(str(workbook_path)) not in state.context.workbooks


def test_read_only_target_is_refused(tmp_path: Path, workbook_path: Path) -> None:
    original = workbook_path.read_bytes()
    _add_field(workbook_path, "Double", "[Amount] * 2")
    os.chmod(workbook_path, stat.S_IREAD)
    try:
        with pytest.raises(ToolFailure, match="read-only"):
            _save(workbook_path)
    finally:
        os.chmod(workbook_path, stat.S_IREAD | stat.S_IWRITE)

    assert workbook_path.read_bytes() == original
    assert not list(tmp_path.glob("*.bak"))
    assert not _temp_files(tmp_path)
    assert _cached_formulas(workbook_path) == ["[Amount] * 2"]


def test_save_without_changes_writes_nothing(
    tmp_path: Path, workbook_path: Path
) -> None:
    assert "Amount" in _list_fields(workbook_path)
    original = workbook_path.read_bytes()
    mtime_ns = workbook_path.stat().st_mtime_ns

    reply = _save(workbook_path)

    assert reply.startswith("No changes"), reply
    assert workbook_path.read_bytes() == original
    assert workbook_path.stat().st_mtime_ns == mtime_ns
    assert [p.name for p in tmp_path.iterdir()] == [workbook_path.name]


def test_save_without_changes_on_read_only_file_is_not_an_error(
    workbook_path: Path,
) -> None:
    assert "Amount" in _list_fields(workbook_path)
    os.chmod(workbook_path, stat.S_IREAD)
    try:
        reply = _save(workbook_path)
    finally:
        os.chmod(workbook_path, stat.S_IREAD | stat.S_IWRITE)

    assert reply.startswith("No changes"), reply


def test_save_without_read_is_still_an_error(workbook_path: Path) -> None:
    with pytest.raises(ToolFailure, match="No modifications"):
        _save(workbook_path)


def test_changed_on_disk_wins_over_no_changes(
    tmp_path: Path, workbook_path: Path
) -> None:
    assert "Amount" in _list_fields(workbook_path)
    changed = workbook_path.read_bytes() + b" "
    workbook_path.write_bytes(changed)

    with pytest.raises(ToolFailure, match="changed on disk"):
        _save(workbook_path)

    assert workbook_path.read_bytes() == changed
    assert [p.name for p in tmp_path.iterdir()] == [workbook_path.name]


@pytest.mark.parametrize("damage", ["no_zip", "no_twb_entry"])
def test_twbx_damaged_on_disk_with_same_stamp_is_reported_as_unreadable(
    tmp_path: Path, twbx_path: Path, monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    """A .twbx damaged after the read, its stamp unchanged, passes the disk check; reading it then fails."""
    _add_field(twbx_path, "Double", "[Amount] * 2")
    key = _check_path(str(twbx_path))
    if damage == "no_zip":
        stored_mtime_ns = state.context.disk_state[key][0][0]
        atime_ns = twbx_path.stat().st_atime_ns
        twbx_path.write_bytes(b"x" * twbx_path.stat().st_size)
        os.utime(twbx_path, ns=(atime_ns, stored_mtime_ns))
    else:

        def _no_twb_entry(_archive: zipfile.ZipFile) -> str:
            raise zipfile.BadZipFile("it holds no .twb file")

        monkeypatch.setattr(workbook_io, "_twb_entry_name", _no_twb_entry)
    on_disk = twbx_path.read_bytes()

    # Saved by its name relative to the project folder: the message keeps that spelling.
    with pytest.raises(ToolFailure, match="Could not read") as info:
        _save(Path(twbx_path.name))

    assert str(info.value).startswith(f"Could not read '{twbx_path.name}': ")
    assert key not in str(info.value)
    assert twbx_path.read_bytes() == on_disk
    assert [p.name for p in tmp_path.iterdir()] == [twbx_path.name]
    assert _cached_formulas(twbx_path) == ["[Amount] * 2"]


@pytest.mark.parametrize("error", [RuntimeError, RecursionError, NotImplementedError])
def test_bug_while_writing_is_no_unreadable_failure(
    tmp_path: Path,
    twbx_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    error: type[Exception],
) -> None:
    """Only reads of the source archive become "Could not read"; a bug in writing propagates."""
    _add_field(twbx_path, "Double", "[Amount] * 2")
    on_disk = twbx_path.read_bytes()

    def _broken_fsync(_fd: int) -> None:
        raise error("bug")

    monkeypatch.setattr(os, "fsync", _broken_fsync)

    with pytest.raises(error):
        _save(twbx_path)

    assert twbx_path.read_bytes() == on_disk
    assert [p.name for p in tmp_path.iterdir()] == [twbx_path.name]
    assert _cached_formulas(twbx_path) == ["[Amount] * 2"]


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
