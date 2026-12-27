"""The Hyper tools reply in plain lines: one per table, column or row."""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from tableauhyperapi import (
    NOT_NULLABLE,
    Connection,
    CreateMode,
    Inserter,
    SqlType,
    TableDefinition,
    TableName,
)

from tableau_local_mcp import hyper_engine, state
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
TWO_EXTRACTS_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='federated.orders'>
      <connection class='hyper' dbname='Data/Extracts/a.hyper' />
    </datasource>
    <datasource caption='People' name='federated.people'>
      <connection class='hyper' dbname='Data/Extracts/b.hyper' />
    </datasource>
  </datasources>
</workbook>
"""
TABLE_LINE = re.compile(r'^"(?P<schema>[^"]+)"\."(?P<table>[^"]+)": ')


def _list(run_tool: Callable[..., str], path: Path) -> str:
    return run_tool(tableau_list_hyper_tables, HyperFileInput, filepath=str(path))


def test_list_one_line_per_table(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    reply = _list(run_tool, credit_limit_hyper)

    assert reply == (
        '"public"."t": 1 columns, 50 rows\nColumns: tableau_describe_hyper_table'
    )


def test_listed_name_is_accepted_by_describe(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    """The schema and table of a line can be passed to tableau_describe_hyper_table."""
    line = _list(run_tool, credit_limit_hyper).splitlines()[0]
    match = TABLE_LINE.match(line)
    assert match, line

    reply = run_tool(
        tableau_describe_hyper_table,
        HyperTableInput,
        filepath=str(credit_limit_hyper),
        schema_name=match["schema"],
        table_name=match["table"],
    )

    assert '"public"."t"' in reply, reply


def test_list_several_extracts_one_heading_each(
    tmp_path: Path,
    make_hyper: Callable[..., Path],
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    """Each heading holds the extract_name to pass; an empty extract says so."""
    orders = make_hyper("a.hyper", "Orders", "Amount", [1, 2, 3])
    empty = make_hyper("b.hyper", None)
    path = make_twbx(
        tmp_path / "two.twbx",
        {A: orders.read_bytes(), B: empty.read_bytes()},
        twb=TWO_EXTRACTS_TWB,
    )

    assert _list(run_tool, path).splitlines() == [
        f"Extract '{A}' (Orders):",
        '  "Extract"."Orders": 1 columns, 3 rows',
        f"Extract '{B}' (People):",
        "  no tables",
        "Columns: tableau_describe_hyper_table",
    ]


def test_list_sql_hint_only_when_queries_enabled(
    credit_limit_hyper: Path,
    monkeypatch: pytest.MonkeyPatch,
    run_tool: Callable[..., str],
) -> None:
    assert "tableau_query_hyper" not in _list(run_tool, credit_limit_hyper)

    monkeypatch.setattr(state.context, "allow_sql_queries", True)

    last = _list(run_tool, credit_limit_hyper).splitlines()[-1]
    assert last == "Columns: tableau_describe_hyper_table; SQL: tableau_query_hyper"


def test_list_large_row_count_has_separators(
    make_hyper: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = make_hyper("big.hyper", "Extract", "Value", range(1234))

    lines = _list(run_tool, path).splitlines()

    assert lines[0] == '"Extract"."Extract": 1 columns, 1,234 rows'


def _describe(run_tool: Callable[..., str], path: Path, **fields: str) -> str:
    return run_tool(
        tableau_describe_hyper_table, HyperTableInput, filepath=str(path), **fields
    )


def _text_hyper(path: Path, rows: list[tuple[str | None, int]]) -> Path:
    """Write "Extract"."Extract" with a nullable TEXT "Name" and a NOT NULL INTEGER "Id"."""
    table = TableDefinition(
        TableName("Extract", "Extract"),
        [
            TableDefinition.Column("Name", SqlType.text()),
            TableDefinition.Column("Id", SqlType.int(), NOT_NULLABLE),
        ],
    )
    with (
        hyper_engine._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(path), CreateMode.CREATE) as connection,
    ):
        connection.catalog.create_schema("Extract")
        connection.catalog.create_table(table)
        with Inserter(connection, table) as inserter:
            inserter.add_rows(rows)
            inserter.execute()
    return path


def test_describe_one_line_per_column(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    reply = _describe(run_tool, credit_limit_hyper, schema_name="public")

    assert reply.splitlines() == [
        '"public"."t": 50 rows, 1 columns',
        "Credit Limit: INT, nullable",
        "samples (first 3 rows):",
        "Credit Limit",
        "1",
        "2",
        "3",
    ]


def test_describe_samples_pipe_separated(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = _text_hyper(tmp_path / "text.hyper", [("Ann", 1), (None, 2)])

    lines = _describe(run_tool, path).splitlines()

    assert lines == [
        '"Extract"."Extract": 2 rows, 2 columns',
        "Name: TEXT, nullable",
        "Id: INT, not null",
        "samples (first 3 rows):",
        "Name | Id",
        "Ann | 1",
        "NULL | 2",
    ]


def test_describe_long_cell_is_cut_and_said(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    long_text = "x" * 41
    path = _text_hyper(tmp_path / "long.hyper", [(long_text, 1)])

    lines = _describe(run_tool, path).splitlines()

    assert f"{'x' * 40}… | 1" in lines, lines
    assert lines[-1] == "cells longer than 40 characters are cut, marked with …"


def test_describe_without_long_cells_has_no_cut_line(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = _text_hyper(tmp_path / "short.hyper", [("x" * 40, 1)])

    reply = _describe(run_tool, path)

    assert f"{'x' * 40} | 1" in reply.splitlines(), reply
    assert "…" not in reply
    assert "cut" not in reply


def test_describe_sql_hint_only_when_queries_enabled(
    credit_limit_hyper: Path,
    monkeypatch: pytest.MonkeyPatch,
    run_tool: Callable[..., str],
) -> None:
    assert "tableau_query_hyper" not in _describe(
        run_tool, credit_limit_hyper, schema_name="public"
    )

    monkeypatch.setattr(state.context, "allow_sql_queries", True)

    reply = _describe(run_tool, credit_limit_hyper, schema_name="public")
    assert reply.splitlines()[-1] == 'SQL: tableau_query_hyper, FROM "public"."t"'


def _query(run_tool: Callable[..., str], path: Path, sql: str, **fields: int) -> str:
    return run_tool(
        tableau_query_hyper, HyperQueryInput, filepath=str(path), sql=sql, **fields
    )


def test_query_rows_pipe_separated_without_sql(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    sql = 'SELECT "Credit Limit", \'abc\' AS label FROM "public"."t" ORDER BY 1 LIMIT 2'

    reply = _query(run_tool, credit_limit_hyper, sql)

    assert reply.splitlines() == [
        "Credit Limit | label",
        "1 | abc",
        "2 | abc",
        "2 rows",
    ]


def test_query_float_not_rounded(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    reply = _query(
        run_tool, credit_limit_hyper, "SELECT CAST(1 AS DOUBLE PRECISION) / 3 AS ratio"
    )

    assert reply.splitlines() == ["ratio", "0.3333333333333333", "1 rows"]


def test_query_long_text_cell_is_cut_and_said(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    reply = _query(run_tool, credit_limit_hyper, f"SELECT '{'x' * 51}' AS t")

    lines = reply.splitlines()
    assert lines[1] == f"{'x' * 50}…", lines
    assert lines[-1] == "cells longer than 50 characters are cut, marked with …"


def test_query_text_of_50_characters_is_whole(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    reply = _query(run_tool, credit_limit_hyper, f"SELECT '{'x' * 50}' AS t")

    assert reply.splitlines() == ["t", "x" * 50, "1 rows"]


def test_query_text_with_line_break_and_pipe_stays_one_cell(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    reply = _query(run_tool, credit_limit_hyper, "SELECT 'a\nb | c' AS t, 1 AS n")

    assert reply.splitlines() == ["t | n", "a\\nb \\| c | 1", "1 rows"], reply


def test_query_limit_reached_is_said(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    reply = _query(
        run_tool, credit_limit_hyper, 'SELECT "Credit Limit" FROM "public"."t"', limit=3
    )

    assert reply.splitlines()[-1] == (
        "3 rows, limited to 3; for more, aggregate or page with LIMIT/OFFSET"
    )
