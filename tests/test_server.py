"""Smoke tests of the server: tool registration, and read / modify / save round trips.

The tools are async; each test drives them with asyncio.run, so no pytest plugin is needed.
"""

import asyncio
import os
import subprocess  # nosec B404  # runs the server itself, see _run_server
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from tableauhyperapi import Connection, CreateMode

from tableau_local_mcp import app, hyper_engine, models_common, server, state  # noqa: F401
from tableau_local_mcp.tools import calc_fields, workbook
from tableau_local_mcp.tools import extracts as extract_tools
from tableau_local_mcp.workbook_io import _check_path

EXPECTED_TOOL_COUNT = 69
QUERY_TOOL = "query_extract"
DELETE_SQL = 'WITH x AS (SELECT 1) DELETE FROM "public"."t" WHERE "Credit Limit" > 10'
COUNT_SQL = 'SELECT COUNT(*) FROM "public"."t"'
PROFIT_COLUMN = (
    b"<column caption='Profit' datatype='real' name='[Profit]' role='measure'"
    b" type='quantitative' />"
)


def _external_write(path: Path, data: bytes) -> None:
    """Replace the file as another program would, with an mtime clearly later than before."""
    old = path.stat()
    path.write_bytes(data)
    os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns + 1_000_000_000))


def _write_keeping_mtime(path: Path, data: bytes) -> None:
    """Replace the file, then set its mtime back: only the size tells the change."""
    old = path.stat()
    path.write_bytes(data)
    os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))


def _write_ten_row_hyper(path: Path) -> None:
    """Write a .hyper with table "public"."t" whose column "Credit Limit" holds 1 to 10."""
    with (
        hyper_engine._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(path), CreateMode.CREATE) as connection,
    ):
        connection.execute_command('CREATE TABLE "public"."t" ("Credit Limit" INTEGER)')
        connection.execute_command(
            'INSERT INTO "public"."t" SELECT generate_series(1, 10)'
        )


def _with_profit(xml: bytes) -> bytes:
    return xml.replace(b"</datasource>", PROFIT_COLUMN + b"</datasource>")


def _list_fields(path: Path) -> str:
    result: str = asyncio.run(
        workbook.list_fields(workbook.ListFieldsInput(file_path=str(path)))
    )
    return result


def _formulas(xml: bytes) -> list[str | None]:
    root = etree.fromstring(xml)
    return [calc.get("formula") for calc in root.iter("calculation")]


def _add_double(path: Path) -> str:
    result: str = asyncio.run(
        calc_fields.add_calculated_field(
            calc_fields.AddCalculatedFieldInput(
                file_path=str(path), field_name="Double", formula="[Amount] * 2"
            )
        )
    )
    return result


def _save(path: Path) -> str:
    result: str = asyncio.run(
        workbook.save_workbook(workbook.SaveWorkbookInput(file_path=str(path)))
    )
    return result


def _query(path: Path, sql: str, limit: int = 100) -> str:
    result: str = asyncio.run(
        extract_tools.query_extract(
            extract_tools.QueryExtractInput(file_path=str(path), sql=sql, limit=limit)
        )
    )
    return result


def _tool_names() -> list[str]:
    return [tool.name for tool in asyncio.run(app.mcp.list_tools())]


def _run_server(project_dir: Path, *extra_args: str) -> str:
    """Start the server in a subprocess with stdin closed, so it exits at once; return stderr."""
    result = subprocess.run(  # noqa: S603  # nosec B603  # fixed command, no untrusted input
        [
            sys.executable,
            "-m",
            "tableau_local_mcp",
            "--project-dir",
            str(project_dir),
            *extra_args,
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        # A wide console keeps Rich from wrapping the start line.
        env={**os.environ, "COLUMNS": "200"},
    )
    return result.stderr


def test_all_tools_are_registered_with_description() -> None:
    tools = asyncio.run(app.mcp.list_tools())
    assert len(tools) == EXPECTED_TOOL_COUNT
    assert all(tool.description for tool in tools)
    assert QUERY_TOOL not in [tool.name for tool in tools]
    assert not [tool.name for tool in tools if QUERY_TOOL in (tool.description or "")]


def test_all_tools_are_registered_with_description_with_sql_queries() -> None:
    extract_tools.enable_query_tool()
    tools = asyncio.run(app.mcp.list_tools())
    assert len(tools) == EXPECTED_TOOL_COUNT + 1
    assert QUERY_TOOL in [tool.name for tool in tools]
    assert all(tool.description for tool in tools)


def test_tool_names_have_no_prefix_and_equal_the_function_name() -> None:
    extract_tools.enable_query_tool()
    tools = app.mcp._tool_manager.list_tools()
    assert not [tool.name for tool in tools if tool.name.startswith("tableau_")]
    assert not [tool.name for tool in tools if tool.name != tool.fn.__name__]


def test_list_fields(twb_path: Path) -> None:
    result = asyncio.run(
        workbook.list_fields(workbook.ListFieldsInput(file_path=str(twb_path)))
    )
    assert "Amount" in result
    assert "Region" in result


def test_missing_file_is_a_tool_failure(tmp_path: Path) -> None:
    with pytest.raises(ToolFailure, match="File not found"):
        _list_fields(tmp_path / "missing.twb")


def test_read_sees_external_change(twb_path: Path) -> None:
    assert "Profit" not in _list_fields(twb_path)
    _external_write(twb_path, _with_profit(twb_path.read_bytes()))
    assert "Profit" in _list_fields(twb_path)


def test_read_sees_size_change_with_same_mtime(twb_path: Path) -> None:
    old_mtime_ns = twb_path.stat().st_mtime_ns
    assert "Profit" not in _list_fields(twb_path)
    _write_keeping_mtime(twb_path, _with_profit(twb_path.read_bytes()))
    assert twb_path.stat().st_mtime_ns == old_mtime_ns
    assert "Profit" in _list_fields(twb_path)


def test_external_change_with_unsaved_edits(twb_path: Path) -> None:
    _add_double(twb_path)
    changed = _with_profit(twb_path.read_bytes())
    _external_write(twb_path, changed)
    result = _list_fields(twb_path)
    assert "Double" in result
    assert "Profit" not in result

    with pytest.raises(ToolFailure, match="changed on disk"):
        _save(twb_path)
    assert twb_path.read_bytes() == changed
    assert list(twb_path.parent.glob("*.bak")) == []

    result = _list_fields(twb_path)
    assert "Profit" in result
    assert "Double" not in result


def test_save_after_read_only_refuses_on_external_change(twb_path: Path) -> None:
    _list_fields(twb_path)
    changed = _with_profit(twb_path.read_bytes())
    _external_write(twb_path, changed)
    with pytest.raises(ToolFailure, match="changed on disk"):
        _save(twb_path)
    assert twb_path.read_bytes() == changed
    assert list(twb_path.parent.glob("*.bak")) == []


def test_read_after_file_removed_reports_not_found(twb_path: Path) -> None:
    _list_fields(twb_path)
    twb_path.unlink()
    with pytest.raises(ToolFailure, match="File not found"):
        _list_fields(twb_path)
    assert _check_path(str(twb_path)) not in state.context.workbooks


def test_file_removed_with_unsaved_edits(twb_path: Path) -> None:
    _list_fields(twb_path)
    _add_double(twb_path)
    twb_path.unlink()
    assert "Double" in _list_fields(twb_path)

    with pytest.raises(ToolFailure, match="was removed"):
        _save(twb_path)
    assert not twb_path.exists()
    assert list(twb_path.parent.glob("*.bak")) == []


def test_change_reaches_disk_only_on_save(twb_path: Path) -> None:
    original = twb_path.read_bytes()

    _add_double(twb_path)
    assert twb_path.read_bytes() == original

    _save(twb_path)
    assert _formulas(twb_path.read_bytes()) == ["[Amount] * 2"]
    backups = list(twb_path.parent.glob("*.bak"))
    assert [backup.read_bytes() for backup in backups] == [original]


def test_twbx_save_keeps_other_archive_entries(twbx_path: Path) -> None:
    _add_double(twbx_path)
    _save(twbx_path)
    with zipfile.ZipFile(twbx_path) as archive:
        assert archive.read("Image/logo.txt") == b"keep me"
        assert _formulas(archive.read("sales.twb")) == ["[Amount] * 2"]


def test_query_extract(tmp_path: Path) -> None:
    path = tmp_path / "data.hyper"
    with (
        hyper_engine._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(path), CreateMode.CREATE) as connection,
    ):
        connection.execute_command('CREATE TABLE "public"."t" ("n" INTEGER)')
        connection.execute_command('INSERT INTO "public"."t" VALUES (41), (1)')

    result = asyncio.run(
        extract_tools.query_extract(
            extract_tools.QueryExtractInput(
                file_path=str(path), sql='SELECT SUM("n") FROM "public"."t"'
            )
        )
    )
    assert "42" in result


def test_query_extract_does_not_change_the_hyper_file(credit_limit_hyper: Path) -> None:
    original = credit_limit_hyper.read_bytes()
    assert _query(credit_limit_hyper, DELETE_SQL) == "Query returned 0 rows."
    assert credit_limit_hyper.read_bytes() == original
    with (
        hyper_engine._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(credit_limit_hyper)) as connection,
    ):
        assert connection.execute_scalar_query(COUNT_SQL) == 50


def test_query_extract_does_not_change_the_twbx_extract(
    credit_limit_hyper: Path, tmp_path: Path
) -> None:
    twbx = tmp_path / "credit.twbx"
    with zipfile.ZipFile(twbx, "w") as archive:
        archive.write(credit_limit_hyper, "Data/Extracts/credit.hyper")
    assert _query(twbx, DELETE_SQL) == "Query returned 0 rows."
    assert "50" in _query(twbx, COUNT_SQL).splitlines()


def test_query_extract_sees_changed_twbx_extract(
    credit_limit_hyper: Path, tmp_path: Path
) -> None:
    twbx = tmp_path / "credit.twbx"
    with zipfile.ZipFile(twbx, "w") as archive:
        archive.write(credit_limit_hyper, "Data/Extracts/credit.hyper")
    assert "50" in _query(twbx, COUNT_SQL).splitlines()

    small = tmp_path / "small.hyper"
    _write_ten_row_hyper(small)
    new_twbx = tmp_path / "new.twbx"
    with zipfile.ZipFile(new_twbx, "w") as archive:
        archive.write(small, "Data/Extracts/credit.hyper")
    _external_write(twbx, new_twbx.read_bytes())

    assert "10" in _query(twbx, COUNT_SQL).splitlines()


def test_query_extract_sees_size_change_with_same_mtime(
    credit_limit_hyper: Path, tmp_path: Path
) -> None:
    twbx = tmp_path / "credit.twbx"
    with zipfile.ZipFile(twbx, "w") as archive:
        archive.write(credit_limit_hyper, "Data/Extracts/credit.hyper")
    assert "50" in _query(twbx, COUNT_SQL).splitlines()
    old = twbx.stat()

    small = tmp_path / "small.hyper"
    _write_ten_row_hyper(small)
    new_twbx = tmp_path / "new.twbx"
    with zipfile.ZipFile(new_twbx, "w") as archive:
        archive.write(small, "Data/Extracts/credit.hyper")
        # Hyper allocates in blocks: fewer rows need not change the size, this entry does.
        archive.writestr("pad.txt", "x" * 1000)
    _write_keeping_mtime(twbx, new_twbx.read_bytes())
    assert new_twbx.stat().st_size != old.st_size
    assert twbx.stat().st_mtime_ns == old.st_mtime_ns

    assert "10" in _query(twbx, COUNT_SQL).splitlines()


def test_query_extract_limit_applies_when_sql_mentions_limit(
    credit_limit_hyper: Path,
) -> None:
    result = _query(
        credit_limit_hyper, 'SELECT "Credit Limit" FROM "public"."t"', limit=5
    )
    assert (
        "5 rows, limited to 5; for more, aggregate or page with LIMIT/OFFSET"
        in result.splitlines()
    )


def test_main_without_project_dir_exits(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        server.main([])
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "--project-dir" in captured.err


def test_main_with_missing_project_dir_exits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        server.main(["--project-dir", str(tmp_path / "missing")])
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "must be an existing folder" in captured.err


def test_main_with_invalid_log_level_exits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        server.main(["--project-dir", str(tmp_path), "--log-level", "verbose"])
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "--log-level" in captured.err


def test_main_with_unopenable_log_file_exits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        server.main(["--project-dir", str(tmp_path), "--log-file", str(tmp_path)])
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "--log-file" in captured.err


def test_main_with_missing_project_dir_creates_no_log_file(tmp_path: Path) -> None:
    log_file = tmp_path / "x.log"
    with pytest.raises(SystemExit):
        server.main(
            [
                "--project-dir",
                str(tmp_path / "missing"),
                "--log-file",
                str(log_file),
            ]
        )
    assert not log_file.exists()


def test_main_stores_resolved_project_dir_and_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(app.mcp, "run", lambda **kwargs: calls.append(kwargs))
    (tmp_path / "proj").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(state.context, "project_dir", None)

    server.main(["--project-dir", "./proj"])

    assert state.context.project_dir == (tmp_path / "proj").resolve()
    assert calls == [{"transport": "stdio"}]
    assert QUERY_TOOL not in _tool_names()
    assert not state.context.allow_sql_queries


def test_main_with_allow_sql_queries_registers_query_tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(app.mcp, "run", lambda **kwargs: calls.append(kwargs))

    server.main(["--project-dir", str(tmp_path), "--allow-sql-queries"])

    assert calls == [{"transport": "stdio"}]
    assert QUERY_TOOL in _tool_names()
    assert state.context.allow_sql_queries


def test_server_logs_each_record_once_to_stderr(tmp_path: Path) -> None:
    assert _run_server(tmp_path).count("Starting tableau-local-mcp") == 1


def test_server_with_log_file_logs_nothing_to_stderr(tmp_path: Path) -> None:
    log_file = tmp_path / "server.log"
    assert "Starting tableau-local-mcp" not in _run_server(
        tmp_path, "--log-file", str(log_file)
    )
    assert "Starting tableau-local-mcp" in log_file.read_text(encoding="utf-8")
