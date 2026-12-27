"""The command `tableau-local-mcp describe <file>`: Markdown on stdout, exit 0 or 2."""

import os
import subprocess  # nosec B404  # runs the command itself, see _run
import sys
import zipfile
from pathlib import Path

import pytest
from check_samples import SAMPLE, replace_once, sample_xml, write_sample

from tableau_local_mcp.__main__ import main
from tableau_local_mcp.describe.command import run

EMOJI = "demo \U0001f4ca"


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


def test_sample_twbx_exits_0_with_markdown(capsys: pytest.CaptureFixture[str]) -> None:
    assert run([str(SAMPLE)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith("# demo.twbx\n\nSaved by Tableau 2026.3.3")
    assert "## Datasource demo\n" in captured.out


def test_twb_exits_0_with_markdown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "plain.twb"
    path.write_text(sample_xml(), encoding="utf-8")
    assert run([str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith("# plain.twb\n")
    assert "- Region: dimension, string\n" in captured.out


def test_main_dispatches_describe(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["describe", str(SAMPLE)])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.startswith("# demo.twbx\n")


def _no_zip(path: Path) -> None:
    path.write_bytes(b"no zip")


def _no_twb(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("Data/demo.csv", "a,b\n")


@pytest.mark.parametrize(
    ("name", "make", "message"),
    [
        ("missing.twbx", None, "no such file"),
        ("folder", Path.mkdir, "is a folder"),
        ("data.csv", lambda p: p.write_text("a,b\n"), "is not a .twb or .twbx"),
    ],
)
def test_refused_path_exits_2(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    name: str,
    make: object,
    message: str,
) -> None:
    path = tmp_path / name
    if callable(make):
        make(path)
    assert run([str(path)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.splitlines() == [f"{path}: {message}"]


@pytest.mark.parametrize(
    ("name", "make"),
    [
        ("broken.twb", lambda p: p.write_text("<workbook><unclosed></workbook>")),
        ("broken.twbx", _no_zip),
        ("empty.twbx", _no_twb),
    ],
)
def test_unreadable_file_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, make: object
) -> None:
    path = tmp_path / name
    assert callable(make)
    make(path)
    assert run([str(path)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    (line,) = captured.err.splitlines()
    assert line.startswith(f"Could not read '{path}': ")


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        ([], "the following arguments are required: file"),
        (["a.twb", "b.twb"], "unrecognized arguments: b.twb"),
    ],
)
def test_usage_error_exits_2_with_one_line(
    capsys: pytest.CaptureFixture[str], argv: list[str], message: str
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        run(argv)
    assert exit_info.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.splitlines() == [f"tableau-local-mcp describe: {message}"]


def test_output_is_utf8_with_lf(tmp_path: Path) -> None:
    xml = replace_once(
        sample_xml(),
        "<datasource caption='demo' inline='true'",
        f"<datasource caption='{EMOJI}' inline='true'",
    )
    path = write_sample(tmp_path / "emoji.twbx", xml)
    result = _run("-m", "tableau_local_mcp", "describe", str(path))
    assert result.returncode == 0, result.stderr
    assert result.stderr == b""
    assert f"## Datasource {EMOJI}\n".encode() in result.stdout
    assert b"\r" not in result.stdout


def test_describe_loads_neither_server_nor_hyper_api() -> None:
    modules = (
        "tableau_local_mcp.server",
        "tableau_local_mcp.app",
        "tableau_local_mcp.tools",
        "tableauhyperapi",
    )
    script = (
        "import sys\n"
        "from tableau_local_mcp.describe.command import run\n"
        f"assert run([{str(SAMPLE)!r}]) == 0\n"
        f"loaded = [m for m in {modules!r} if m in sys.modules]\n"
        "print('loaded:', loaded, file=sys.stderr)\n"
    )
    result = _run("-c", script)
    assert result.returncode == 0, result.stderr
    assert result.stderr.decode("utf-8").strip() == "loaded: []"
