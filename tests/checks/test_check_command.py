"""The command `tableau-local-mcp check <files>`: one line per finding, exit 0, 1 or 2."""

import os
import subprocess  # nosec B404  # runs the command itself, see _run
import sys
from pathlib import Path

import pytest
from check_samples import (
    DS,
    ROWS,
    SAMPLE,
    Damage,
    replace_once,
    sample_xml,
    write_sample,
)

from tableau_local_mcp.__main__ import main
from tableau_local_mcp.checks.command import run

EXTRACT_ON = "<extract count='-1' enabled='true'"
EXTRACT_OFF = "<extract count='-1' enabled='false'"
# Over libxml2's 10,000,000-character limit; built here, never committed
BIG = "x" * 10_000_001
UNDECLARED = (ROWS, f"<rows>[{DS}].[none:Region:nk]</rows>")
SHEET = "Sheet \U0001f4ca"


def _run(*args: str) -> subprocess.CompletedProcess[bytes]:
    """Run python with args, stdout a pipe, without an encoding forced from outside."""
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("PYTHONIOENCODING", "PYTHONUTF8")
    }
    return subprocess.run(  # noqa: S603  # nosec B603  # fixed command, no untrusted input
        [sys.executable, *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=120,
        check=False,
        env=env,
    )


def test_clean_sample_exits_0_silently(capsys: pytest.CaptureFixture[str]) -> None:
    assert run([str(SAMPLE)]) == 0
    assert capsys.readouterr() == ("", "")


def test_warnings_only_exit_0(
    damage: Damage, capsys: pytest.CaptureFixture[str]
) -> None:
    path = str(damage((EXTRACT_ON, EXTRACT_OFF)))
    assert run([path]) == 0
    assert capsys.readouterr().out.splitlines() == [
        f"{path}: warning: datasource 'demo': file demo.csv is not in the package"
    ]


def test_file_only_the_server_refuses_exits_0(
    damage: Damage, capsys: pytest.CaptureFixture[str]
) -> None:
    # A CDATA section over the limit: every libxml2 version refuses it
    thumbnail = "<thumbnail height='248' name='Sheet 1' width='288'>"
    path = str(damage((thumbnail, f"{thumbnail}<![CDATA[{BIG}]]>")))
    assert run([path]) == 0
    (out,) = capsys.readouterr().out.splitlines()
    assert out.startswith(f"{path}: warning: workbook: the server can't read this file")


def test_damaged_formula_exits_1_with_one_line_per_problem(
    damage: Damage, capsys: pytest.CaptureFixture[str]
) -> None:
    column = (
        "<column caption='A' datatype='real' name='[Calculation_A]' role='measure'"
        " type='quantitative'><calculation class='tableau' formula='SUM([Gone]) + [X]' />"
        "</column>"
    )
    path = damage(("<extract count", f"{column}<extract count"))
    given = os.path.relpath(path)
    assert run([given]) == 1
    assert capsys.readouterr().out.splitlines() == [
        f"{given}: problem: field 'A': uses unknown field [Gone]"
        " → tableau_modify_calculated_field",
        f"{given}: problem: field 'A': uses unknown field [X]"
        " → tableau_modify_calculated_field",
    ]


def test_broken_zip_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "broken.twbx"
    path.write_bytes(b"no zip")
    assert run([str(path)]) == 1
    (out,) = capsys.readouterr().out.splitlines()
    assert out.startswith(f"{path}: problem: ")


def test_bad_and_missing_file_exit_2_and_print_the_bad_one(
    damage: Damage, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = str(damage(UNDECLARED))
    missing = str(tmp_path / "missing.twbx")
    assert run([bad, missing]) == 2
    captured = capsys.readouterr()
    (out,) = captured.out.splitlines()
    assert out.startswith(f"{bad}: problem: worksheet 'Sheet 1': [none:Region:nk]")
    assert captured.err.splitlines() == [f"{missing}: no such file"]


def test_missing_first_then_clean_exit_2_and_check_the_second(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], damage: Damage
) -> None:
    missing = str(tmp_path / "missing.twb")
    warned = str(damage((EXTRACT_ON, EXTRACT_OFF)))
    assert run([missing, warned]) == 2
    captured = capsys.readouterr()
    assert captured.out.startswith(f"{warned}: warning: ")
    assert captured.err.startswith(f"{missing}: ")


@pytest.mark.parametrize(
    ("name", "message"),
    [("folder", "is a folder"), ("data.xlsx", "is not a .twb or .twbx")],
)
def test_folder_or_wrong_type_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, message: str
) -> None:
    path = tmp_path / name
    if name == "folder":
        path.mkdir()
    else:
        path.write_bytes(b"data")
    assert run([str(path)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.splitlines() == [f"{path}: {message}"]


def test_no_arguments_exit_2(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        run([])
    assert exit_info.value.code == 2
    assert "tableau-local-mcp check" in capsys.readouterr().err


def test_main_dispatches_check(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["check", str(SAMPLE)])
    assert exit_info.value.code == 0
    assert capsys.readouterr() == ("", "")


def test_main_without_arguments_needs_project_dir(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main([])
    assert exit_info.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "--project-dir" in captured.err


def test_emoji_sheet_is_printed_as_utf8(tmp_path: Path) -> None:
    xml = replace_once(sample_xml(), *UNDECLARED).replace("Sheet 1", SHEET)
    path = write_sample(tmp_path / "emoji.twbx", xml)
    result = _run("-m", "tableau_local_mcp", "check", str(path))
    assert result.returncode == 1, result.stderr
    assert result.stderr == b""
    assert f"worksheet '{SHEET}': [none:Region:nk]" in result.stdout.decode("utf-8")


def test_check_does_not_import_the_server() -> None:
    script = (
        "import sys\n"
        "from tableau_local_mcp.__main__ import main\n"
        "try:\n"
        f"    main(['check', {str(SAMPLE)!r}])\n"
        "except SystemExit:\n"
        "    pass\n"
        "print('tableau_local_mcp.server' in sys.modules)\n"
    )
    result = _run("-c", script)
    assert result.returncode == 0, result.stderr
    assert result.stdout.decode("utf-8").strip() == "False"
