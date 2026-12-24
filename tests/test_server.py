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
