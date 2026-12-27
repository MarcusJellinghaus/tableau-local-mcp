"""The command `tableau-local-mcp fingerprint check|strip <files>`: exit 0, 1 or 2."""

import os
import shutil
import stat
from collections.abc import Callable
from pathlib import Path

import pytest
from check_samples import FINGERPRINT_ID, SAMPLE, Damage, fingerprint
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import workbook_io
from tableau_local_mcp.__main__ import main
from tableau_local_mcp.fingerprint_command import run
from tableau_local_mcp.twb_writer import _CONTENT_CHECK_MESSAGE
from tableau_local_mcp.workbook_io import find_fingerprints


def _missing(folder: Path) -> Path:
    return folder / "missing.twbx"


def _folder(folder: Path) -> Path:
    path = folder / "folder.twbx"
    path.mkdir()
    return path


def _text(folder: Path) -> Path:
    path = folder / "notes.txt"
    path.write_bytes(b"data")
    return path


def _bad_zip(folder: Path) -> Path:
    path = folder / "bad.twbx"
    path.write_bytes(b"not a zip")
    return path


def _bad_xml(folder: Path) -> Path:
    path = folder / "bad.twb"
    path.write_bytes(b"<workbook><unclosed></workbook>")
    return path


_BAD: dict[str, tuple[Callable[[Path], Path], str | None]] = {
    "missing": (_missing, "no such file"),
    "folder": (_folder, "is a folder"),
    "txt": (_text, "is not a .twb or .twbx"),
    "bad zip": (_bad_zip, None),
    "bad xml": (_bad_xml, None),
}


def test_check_clean_sample_exits_0_silently(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert run(["check", str(SAMPLE)]) == 0
    assert capsys.readouterr() == ("", "")


def test_check_fingerprint_exits_1_with_names_only(
    damage: Damage, capsys: pytest.CaptureFixture[str]
) -> None:
    path = str(damage(*fingerprint()))
    assert run(["check", path]) == 1
    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert len(lines) == 9
    assert all(line.startswith(f"{path}: ") for line in lines)
    assert FINGERPRINT_ID not in captured.out
    assert FINGERPRINT_ID not in captured.err


def test_strip_fingerprint_exits_0_and_check_is_clean(
    damage: Damage, capsys: pytest.CaptureFixture[str]
) -> None:
    path = str(damage(*fingerprint()))
    assert run(["strip", path]) == 0
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [f"{path}: removed 9 fingerprint entries"]
    assert captured.err == ""
    assert run(["check", path]) == 0
    assert capsys.readouterr() == ("", "")


def test_strip_clean_copy_exits_0_and_leaves_it_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "clean.twbx"
    shutil.copy2(SAMPLE, path)
    before = path.read_bytes()
    assert run(["strip", str(path)]) == 0
    assert capsys.readouterr() == ("", "")
    assert path.read_bytes() == before


@pytest.mark.parametrize("case", list(_BAD))
@pytest.mark.parametrize("command", ["check", "strip"])
def test_bad_file_exits_2_and_the_good_file_is_still_handled(
    damage: Damage,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    command: str,
    case: str,
) -> None:
    make, reason = _BAD[case]
    bad_folder = tmp_path / "bad"
    bad_folder.mkdir()
    bad = str(make(bad_folder))
    good = str(damage(*fingerprint()))

    assert run([command, bad, good]) == 2

    captured = capsys.readouterr()
    (err,) = captured.err.splitlines()
    if reason is None:
        assert err.startswith(f"{bad}: ")
        assert len(err) > len(f"{bad}: ")
    else:
        assert err == f"{bad}: {reason}"
    if command == "check":
        assert len(captured.out.splitlines()) == 9
    else:
        assert captured.out.splitlines() == [f"{good}: removed 9 fingerprint entries"]
        assert find_fingerprints(good) == []


def test_strip_read_only_file_exits_2(
    damage: Damage, capsys: pytest.CaptureFixture[str]
) -> None:
    path = damage(*fingerprint())
    before = path.read_bytes()
    os.chmod(path, stat.S_IREAD)
    try:
        assert run(["strip", str(path)]) == 2
    finally:
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.splitlines() == [f"{path}: the file is read-only"]
    assert path.read_bytes() == before


def test_strip_failed_content_check_names_no_edits(
    damage: Damage,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = damage(*fingerprint())
    before = path.read_bytes()

    def _fail(*_args: object) -> bytes:
        raise ToolFailure(_CONTENT_CHECK_MESSAGE)

    monkeypatch.setattr(workbook_io, "workbook_bytes", _fail)
    assert run(["strip", str(path)]) == 2

    captured = capsys.readouterr()
    assert captured.out == ""
    (err,) = captured.err.splitlines()
    assert err.startswith(f"{path}: ")
    assert "nothing was written" in err
    assert "edits" not in err
    assert "memory" not in err
    assert "saved" not in err
    assert path.read_bytes() == before


@pytest.mark.parametrize("argv", [[], ["nope", str(SAMPLE)], ["check"], ["strip"]])
def test_usage_error_exits_2(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        run(argv)
    assert exit_info.value.code == 2
    assert "tableau-local-mcp fingerprint" in capsys.readouterr().err


def test_main_dispatches_fingerprint(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["fingerprint", "check", str(SAMPLE)])
    assert exit_info.value.code == 0
    assert capsys.readouterr() == ("", "")
