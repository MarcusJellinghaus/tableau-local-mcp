"""Smoke tests of the server: tool registration, and read / modify / save round trips.

The tools are async; each test drives them with asyncio.run, so no pytest plugin is needed.
"""

import asyncio
import zipfile
from pathlib import Path

from lxml import etree
from tableauhyperapi import Connection, CreateMode

import server

EXPECTED_TOOL_COUNT = 80
DELETE_SQL = 'DELETE FROM "public"."t" WHERE "Credit Limit" > 10'
COUNT_SQL = 'SELECT COUNT(*) FROM "public"."t"'


def _formulas(xml: bytes) -> list[str | None]:
    root = etree.fromstring(xml)
    return [calc.get("formula") for calc in root.iter("calculation")]


def _add_double(path: Path) -> str:
    result: str = asyncio.run(
        server.tableau_add_calculated_field(
            server.AddCalculatedFieldInput(
                filepath=str(path), field_name="Double", formula="[Amount] * 2"
            )
        )
    )
    return result


def _save(path: Path) -> str:
    result: str = asyncio.run(
        server.tableau_save_workbook(server.SaveWorkbookInput(filepath=str(path)))
    )
    return result


def _query(path: Path, sql: str, limit: int = 100) -> str:
    result: str = asyncio.run(
        server.tableau_query_hyper(
            server.HyperQueryInput(filepath=str(path), sql=sql, limit=limit)
        )
    )
    return result


def test_all_tools_are_registered_with_prefix_and_description() -> None:
    tools = asyncio.run(server.mcp.list_tools())
    assert len(tools) == EXPECTED_TOOL_COUNT
    assert all(tool.name.startswith("tableau_") for tool in tools)
    assert all(tool.description for tool in tools)


def test_list_fields(twb_path: Path) -> None:
    result = asyncio.run(
        server.tableau_list_fields(server.DatasourceSelector(filepath=str(twb_path)))
    )
    assert "Amount" in result
    assert "Region" in result


def test_missing_file_is_reported_as_text(tmp_path: Path) -> None:
    result = asyncio.run(
        server.tableau_list_fields(
            server.DatasourceSelector(filepath=str(tmp_path / "missing.twb"))
        )
    )
    assert "Error" in result


def test_change_reaches_disk_only_on_save(twb_path: Path) -> None:
    original = twb_path.read_bytes()

    assert "Successfully added" in _add_double(twb_path)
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


def test_query_hyper(tmp_path: Path) -> None:
    path = tmp_path / "data.hyper"
    with (
        server._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(path), CreateMode.CREATE) as connection,
    ):
        connection.execute_command('CREATE TABLE "public"."t" ("n" INTEGER)')
        connection.execute_command('INSERT INTO "public"."t" VALUES (41), (1)')

    result = asyncio.run(
        server.tableau_query_hyper(
            server.HyperQueryInput(
                filepath=str(path), sql='SELECT SUM("n") FROM "public"."t"'
            )
        )
    )
    assert "42" in result


def test_query_hyper_does_not_change_the_hyper_file(credit_limit_hyper: Path) -> None:
    original = credit_limit_hyper.read_bytes()
    assert _query(credit_limit_hyper, DELETE_SQL) == "Query returned 0 rows."
    assert credit_limit_hyper.read_bytes() == original
    with (
        server._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(credit_limit_hyper)) as connection,
    ):
        assert connection.execute_scalar_query(COUNT_SQL) == 50


def test_query_hyper_does_not_change_the_twbx_extract(
    credit_limit_hyper: Path, tmp_path: Path
) -> None:
    twbx = tmp_path / "credit.twbx"
    with zipfile.ZipFile(twbx, "w") as archive:
        archive.write(credit_limit_hyper, "Data/Extracts/credit.hyper")
    _query(twbx, DELETE_SQL)
    assert "| 50 |" in _query(twbx, COUNT_SQL)


def test_query_hyper_limit_applies_when_sql_mentions_limit(credit_limit_hyper: Path) -> None:
    result = _query(credit_limit_hyper, 'SELECT "Credit Limit" FROM "public"."t"', limit=5)
    assert "**Rows returned:** 5" in result.splitlines()
