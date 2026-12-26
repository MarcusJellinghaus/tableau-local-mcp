"""The Hyper tools list, describe and query each of several extracts in one .twbx.

Listing groups the tables under one heading per extract file. Describing and querying
take extract_name to choose the file; without it, several extracts are an error that
names them. A .hyper or a single-extract .twbx keeps its replies unchanged.
"""

import os
from collections.abc import Callable
from pathlib import Path

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import hyper_engine
from tableau_local_mcp.tools import hyper as hyper_tools
from tableau_local_mcp.tools.hyper import (
    HyperFileInput,
    HyperQueryInput,
    HyperTableInput,
    tableau_describe_hyper_table,
    tableau_list_hyper_tables,
    tableau_query_hyper,
)

A = "Data/Extracts/a.hyper"
B = "Data/Extracts/b.hyper"
LABELLED_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='federated.orders'>
      <connection class='hyper' dbname='Data\\Extracts\\a.hyper' />
    </datasource>
    <datasource caption='People' name='federated.people'>
      <connection class='hyper' dbname='Data/Extracts/b.hyper' />
    </datasource>
  </datasources>
</workbook>
"""
CREDIT_REPLY = (
    "# Tables in '{name}'\n\n"
    '## Schema: `"public"`\n\n'
    '- **"t"** — 1 columns, 50 rows\n\n'
    "**Total:** 1 table(s)\n\n"
    "_Use `tableau_describe_hyper_table` to see columns._"
)
DESCRIBE_REPLY = (
    '# Table: `"public"."t"`\n\n'
    "**Rows:** 50\n\n"
    "| # | Column | Type | Nullable |\n"
    "|---|--------|------|----------|\n"
    '| 1 | "Credit Limit" | INT | Yes |\n\n'
    "## Sample Data (first 3 rows)\n\n"
    "| Credit Limit |\n"
    "|---|\n"
    "| 1 |\n"
    "| 2 |\n"
    "| 3 |"
)
QUERY_REPLY = (
    "# Query Results\n\n"
    "**Rows returned:** 1\n\n"
    "| n |\n"
    "|---|\n"
    "| 50 |\n\n"
    '**Query:** `SELECT COUNT(*) AS n FROM "public"."t"`'
)


def _list(run_tool: Callable[..., str], path: Path) -> str:
    return run_tool(tableau_list_hyper_tables, HyperFileInput, filepath=str(path))


@pytest.mark.parametrize("fixture", ["rich_twbx_path", "credit_limit_hyper"])
def test_list_one_extract_reply_unchanged(
    fixture: str, request: pytest.FixtureRequest, run_tool: Callable[..., str]
) -> None:
    """A .hyper or a single-extract .twbx lists its tables without a file heading."""
    path: Path = request.getfixturevalue(fixture)
    reply = _list(run_tool, path)
    assert reply == CREDIT_REPLY.format(name=path.name)
    assert "## Extract:" not in reply


def test_list_two_extracts_grouped_by_file(
    tmp_path: Path,
    make_hyper: Callable[..., Path],
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    orders = make_hyper("a.hyper", "Orders", "Amount", [1, 2, 3])
    people = make_hyper("b.hyper", "People", "Age", [40, 50])
    path = make_twbx(
        tmp_path / "two.twbx",
        {A: orders.read_bytes(), B: people.read_bytes()},
        twb=LABELLED_TWB,
    )

    lines = _list(run_tool, path).splitlines()

    assert lines.index(f"## Extract: '{A}' (Orders)") < lines.index(
        '- **"Orders"** — 1 columns, 3 rows'
    )
    assert lines.index('- **"Orders"** — 1 columns, 3 rows') < lines.index(
        f"## Extract: '{B}' (People)"
    )
    assert lines.index(f"## Extract: '{B}' (People)") < lines.index(
        '- **"People"** — 1 columns, 2 rows'
    )
    assert lines.count('## Schema: `"Extract"`') == 2
    assert "**Total:** 2 table(s)" in lines
    assert "_no tables_" not in lines


def test_list_extract_without_tables(
    tmp_path: Path,
    make_hyper: Callable[..., Path],
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    """An empty file says so under its heading; the total counts the other file."""
    orders = make_hyper("a.hyper", "Orders", "Amount", [1, 2, 3])
    empty = make_hyper("b.hyper", None)
    path = make_twbx(
        tmp_path / "two.twbx",
        {A: orders.read_bytes(), B: empty.read_bytes()},
        twb=LABELLED_TWB,
    )

    lines = _list(run_tool, path).splitlines()

    heading = lines.index(f"## Extract: '{B}' (People)")
    assert "_no tables_" in lines[heading:]
    assert "_no tables_" not in lines[:heading]
    assert "**Total:** 1 table(s)" in lines


def test_list_extracts_all_without_tables(
    tmp_path: Path,
    make_hyper: Callable[..., Path],
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    empty = make_hyper("empty.hyper", None).read_bytes()
    path = make_twbx(tmp_path / "two.twbx", {A: empty, B: empty})

    assert _list(run_tool, path) == "No tables found in this Hyper file."


def test_list_entry_that_is_not_hyper_is_named(
    tmp_path: Path,
    make_hyper: Callable[..., Path],
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    """The whole listing fails, naming the given file and the extract that can't be opened."""
    orders = make_hyper("a.hyper", "Orders", "Amount", [1, 2, 3])
    path = make_twbx(
        tmp_path / "two.twbx",
        {A: orders.read_bytes(), B: b"not a hyper file"},
        twb=LABELLED_TWB,
    )

    with pytest.raises(ToolFailure) as raised:
        _list(run_tool, path)

    message = str(raised.value)
    assert message.startswith(f"Hyper could not read '{path}', extract '{B}': "), (
        message
    )
    assert f"'{A}'" not in message, message
    assert hyper_engine._server_temp_dir() not in message, message


@pytest.mark.parametrize("twb", ["<workbook", None])
def test_list_headings_without_workbook_captions(
    twb: str | None,
    tmp_path: Path,
    make_hyper: Callable[..., Path],
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    """An unreadable or missing .twb leaves the headings without datasource captions."""
    orders = make_hyper("a.hyper", "Orders", "Amount", [1, 2, 3]).read_bytes()
    path = make_twbx(tmp_path / "two.twbx", {A: orders, B: orders}, twb=twb)

    lines = _list(run_tool, path).splitlines()

    assert f"## Extract: '{A}'" in lines, lines
    assert f"## Extract: '{B}'" in lines, lines
    assert "**Total:** 2 table(s)" in lines


def test_list_survives_workbook_change_mid_listing(
    two_tables_twbx: Path,
    monkeypatch: pytest.MonkeyPatch,
    run_tool: Callable[..., str],
) -> None:
    """A change on disk after the first entry is unpacked keeps that entry's extract."""
    unpack = hyper_engine._unpack

    def _unpack_then_touch(
        path: str, stamp: tuple[int, int], entry: str, given: str
    ) -> str:
        unpacked = unpack(path, stamp, entry, given)
        stat = two_tables_twbx.stat()
        os.utime(two_tables_twbx, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))
        return unpacked

    monkeypatch.setattr(hyper_tools, "_unpack", _unpack_then_touch)

    reply = _list(run_tool, two_tables_twbx)

    assert "**Total:** 2 table(s)" in reply.splitlines(), reply


def _describe(run_tool: Callable[..., str], path: Path, **fields: str) -> str:
    return run_tool(
        tableau_describe_hyper_table, HyperTableInput, filepath=str(path), **fields
    )


def _query(run_tool: Callable[..., str], path: Path, sql: str, **fields: str) -> str:
    return run_tool(
        tableau_query_hyper, HyperQueryInput, filepath=str(path), sql=sql, **fields
    )


@pytest.fixture
def two_tables_twbx(
    tmp_path: Path,
    make_hyper: Callable[..., Path],
    make_twbx: Callable[..., Path],
) -> Path:
    """two.twbx: extract A holds "Extract"."Orders"(Amount), B holds "Extract"."People"(Age)."""
    orders = make_hyper("a.hyper", "Orders", "Amount", [1, 2, 3])
    people = make_hyper("b.hyper", "People", "Age", [40, 50])
    return make_twbx(
        tmp_path / "two.twbx",
        {A: orders.read_bytes(), B: people.read_bytes()},
        twb=LABELLED_TWB,
    )


@pytest.mark.parametrize(
    ("entry", "table", "column"),
    [(A, '"Extract"."Orders"', '"Amount"'), (B, '"Extract"."People"', '"Age"')],
)
def test_describe_each_extract_by_name(
    entry: str,
    table: str,
    column: str,
    two_tables_twbx: Path,
    run_tool: Callable[..., str],
) -> None:
    reply = _describe(run_tool, two_tables_twbx, extract_name=entry)
    assert reply.startswith(f"# Table: `{table}`"), reply
    assert f"| 1 | {column} | INT | Yes |" in reply.splitlines(), reply


@pytest.mark.parametrize(
    ("entry", "sql", "expected"),
    [
        (A, 'SELECT SUM("Amount") AS s FROM "Extract"."Orders"', "| 6 |"),
        (B, 'SELECT SUM("Age") AS s FROM "Extract"."People"', "| 90 |"),
    ],
)
def test_query_each_extract_by_name(
    entry: str,
    sql: str,
    expected: str,
    two_tables_twbx: Path,
    run_tool: Callable[..., str],
) -> None:
    reply = _query(run_tool, two_tables_twbx, sql, extract_name=entry)
    assert expected in reply.splitlines(), reply


def test_several_extracts_without_name_list_them(
    two_tables_twbx: Path, run_tool: Callable[..., str]
) -> None:
    expected = (
        f"'two.twbx' holds 2 extracts; set extract_name to one of: "
        f"'{A}' (Orders), '{B}' (People)"
    )
    with pytest.raises(ToolFailure) as describe:
        _describe(run_tool, two_tables_twbx)
    with pytest.raises(ToolFailure) as query:
        _query(run_tool, two_tables_twbx, "SELECT 1 AS one")

    assert str(describe.value) == expected
    assert str(query.value) == expected


def test_same_table_in_both_extracts_reads_the_chosen_one(
    tmp_path: Path,
    make_hyper: Callable[..., Path],
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    """Both hold "Extract"."Extract"; each name reads its own rows."""
    first = make_hyper("a.hyper", "Extract", "Value", [1, 2, 3])
    second = make_hyper("b.hyper", "Extract", "Value", [10, 20])
    path = make_twbx(
        tmp_path / "two.twbx", {A: first.read_bytes(), B: second.read_bytes()}
    )
    sql = 'SELECT SUM("Value") AS s FROM "Extract"."Extract"'

    for entry, rows, total in [(A, "3", "6"), (B, "2", "30")]:
        describe = _describe(run_tool, path, extract_name=entry)
        assert f"**Rows:** {rows}" in describe.splitlines(), describe
        query = _query(run_tool, path, sql, extract_name=entry)
        assert f"| {total} |" in query.splitlines(), query


@pytest.mark.parametrize("fixture", ["two_tables_twbx", "rich_twbx_path"])
def test_unknown_extract_name_lists_available(
    fixture: str, request: pytest.FixtureRequest, run_tool: Callable[..., str]
) -> None:
    path: Path = request.getfixturevalue(fixture)
    available = (
        f"'{A}' (Orders), '{B}' (People)"
        if fixture == "two_tables_twbx"
        else "'Data/Extracts/rich.hyper'"
    )
    expected = f"No extract named 'nope.hyper' in '{path.name}'. Available: {available}"
    with pytest.raises(ToolFailure) as describe:
        _describe(run_tool, path, extract_name="nope.hyper")
    with pytest.raises(ToolFailure) as query:
        _query(run_tool, path, "SELECT 1 AS one", extract_name="nope.hyper")

    assert str(describe.value) == expected
    assert str(query.value) == expected


def test_extract_name_for_hyper_file_is_an_error(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    expected = "extract_name applies only to a .twbx; 'credit.hyper' is a .hyper file"
    with pytest.raises(ToolFailure) as describe:
        _describe(run_tool, credit_limit_hyper, schema_name="public", extract_name=A)
    with pytest.raises(ToolFailure) as query:
        _query(run_tool, credit_limit_hyper, "SELECT 1 AS one", extract_name=A)

    assert str(describe.value) == expected
    assert str(query.value) == expected


def test_one_extract_replies_unchanged(
    rich_twbx_path: Path, run_tool: Callable[..., str]
) -> None:
    """A single-extract .twbx works without extract_name, with no extract named in the reply."""
    assert _describe(run_tool, rich_twbx_path, schema_name="public") == DESCRIBE_REPLY
    assert (
        _query(run_tool, rich_twbx_path, 'SELECT COUNT(*) AS n FROM "public"."t"')
        == QUERY_REPLY
    )
