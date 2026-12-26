"""tableau_query_hyper refuses SQL that could reach files other than the queried one.

The other Hyper tools name tableau_query_hyper in their replies only while it is registered.
The query reply takes its header names from the query result, not from the SQL text.
Its cells show numbers without thousands separators and booleans as true / false.
"""

import os
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from tableau_local_mcp import hyper_engine
from tableau_local_mcp.tools import hyper as hyper_tools
from tableau_local_mcp.tools.hyper import (
    HyperFileInput,
    HyperQueryInput,
    HyperTableInput,
    _format_cell,
    tableau_describe_hyper_table,
    tableau_list_hyper_tables,
    tableau_query_hyper,
)

READ_CSV = "('{csv}', COLUMNS => DESCRIPTOR(a text, b text), FORMAT => 'csv')"
COPY_TO = "COPY (SELECT 1 AS a) TO '{dir}/c.csv' WITH (FORMAT => 'csv')"
NOT_SELECT = "SELECT or WITH"
EXTERNAL = "'external'"
ESCAPE = "Unicode escape"
SAMPLE = Path(__file__).parents[1] / "sample_workbooks" / "basic" / "demo.twbx"
TABLE = '"Extract"."Extract"'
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


@pytest.fixture
def outside_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A folder outside the project folder holding data.csv."""
    path = tmp_path_factory.mktemp("outside")
    (path / "data.csv").write_text("a,b\nsecret,1\n", encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("sql", "fragment"),
    [
        # The statements that reached other files.
        ("SELECT * FROM external{read}", EXTERNAL),
        ("{copy}", NOT_SELECT),
        ('CREATE DATABASE "{dir}/d.hyper"', NOT_SELECT),
        ('ATTACH DATABASE "{dir}/d.hyper" AS o', NOT_SELECT),
        # Other spellings of external.
        ("WITH x AS (SELECT * FROM external{read}) SELECT * FROM x", EXTERNAL),
        ("SELECT * FROM (SELECT * FROM external{read}) s", EXTERNAL),
        ("SELECT * FROM external /* c */ {read}", EXTERNAL),
        ('SELECT * FROM "external"{read}', EXTERNAL),
        ("SELECT * FROM pg_catalog.external{read}", EXTERNAL),
        ('SELECT * FROM U&"\\0065xternal"{read}', ESCAPE),
        ('SELECT * FROM u&"\\0065xternal"{read}', ESCAPE),
        # Comments that hide a SELECT from a simpler first-keyword check.
        ("-- SELECT 1\n{copy}", NOT_SELECT),
        ("-- x\r{copy} /*\nSELECT 1 */", NOT_SELECT),
        ("-- x\N{LINE SEPARATOR}SELECT 1\n{copy}", NOT_SELECT),
        ("/* /* */ {copy} -- */ SELECT 1", NOT_SELECT),
        # Text ending in u& is refused too: the closing quote follows directly.
        ("SELECT 'EU&'", ESCAPE),
    ],
)
def test_refused(
    sql: str,
    fragment: str,
    outside_dir: Path,
    tmp_path: Path,
    run_tool: Callable[..., str],
) -> None:
    folder = outside_dir.as_posix()
    query = sql.format(
        read=READ_CSV.format(csv=f"{folder}/data.csv"),
        copy=COPY_TO.format(dir=folder),
        dir=folder,
    )
    reply = run_tool(
        tableau_query_hyper,
        HyperQueryInput,
        filepath=str(tmp_path / "data.hyper"),
        sql=query,
    )
    assert reply.startswith("Error: query refused"), reply
    assert fragment in reply, reply
    assert [p.name for p in outside_dir.iterdir()] == ["data.csv"]


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("SELECT 1 AS external_id", None),
        ("SELECT 'EU&UK'", None),
        ('-- note\nSELECT COUNT(*) FROM "public"."t"', None),
        ("/* note */ WITH x AS (SELECT 1) SELECT * FROM x", None),
        (
            'WITH x AS (SELECT 1) DELETE FROM "public"."t" WHERE "Credit Limit" > 10',
            "Query returned 0 rows.",
        ),
        (
            'WITH x AS (SELECT 1) INSERT INTO "public"."t" SELECT 99',
            "Query returned 0 rows.",
        ),
    ],
)
def test_accepted(
    sql: str,
    expected: str | None,
    credit_limit_hyper: Path,
    run_tool: Callable[..., str],
) -> None:
    reply = run_tool(
        tableau_query_hyper,
        HyperQueryInput,
        filepath=str(credit_limit_hyper),
        sql=sql,
    )
    assert not reply.startswith(("Error", "SQL Syntax Error")), reply
    if expected is not None:
        assert reply == expected


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM external{read}",
        'SELECT * FROM U&"\\0065xternal"{read}',
        "{copy}",
        "COPY \"public\".\"t\" FROM '{csv}' WITH (FORMAT => 'csv')",
        'CREATE DATABASE "{dir}/d.hyper"',
        'ATTACH DATABASE "{other}" AS o',
    ],
)
def test_engine_refuses_outside_files(
    sql: str,
    outside_dir: Path,
    credit_limit_hyper: Path,
    session_credit_hyper: Path,
    monkeypatch: pytest.MonkeyPatch,
    run_tool: Callable[..., str],
) -> None:
    """Hyper's own settings refuse outside files even when the text check lets the query through."""
    monkeypatch.setattr(hyper_tools, "_check_sql", lambda sql: None)
    folder = outside_dir.as_posix()
    csv = f"{folder}/data.csv"
    query = sql.format(
        read=READ_CSV.format(csv=csv),
        copy=COPY_TO.format(dir=folder),
        csv=csv,
        dir=folder,
        other=session_credit_hyper.as_posix(),
    )
    reply = run_tool(
        tableau_query_hyper,
        HyperQueryInput,
        filepath=str(credit_limit_hyper),
        sql=query,
    )
    assert "Error" in reply, reply
    assert "secret" not in reply, reply
    assert [p.name for p in outside_dir.iterdir()] == ["data.csv"]
    if sql.startswith('COPY "public"'):
        # data.csv does not fit table t, so only "inaccessible" shows Hyper refused the file.
        assert "inaccessible" in reply, reply


def test_large_sort_still_works(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    """A 100,000-row sort still runs under the file-access settings."""
    reply = run_tool(
        tableau_query_hyper,
        HyperQueryInput,
        filepath=str(credit_limit_hyper),
        sql="SELECT x FROM generate_series(1, 100000) AS s(x) ORDER BY x DESC",
        limit=1,
    )
    assert "| 100000 |" in reply, reply


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (2025, "2025"),
        (1234567, "1234567"),
        (2025.0, "2025.00"),
        (True, "true"),
        (False, "false"),
        (None, "NULL"),
        ("x" * 60, "x" * 50 + "..."),
    ],
)
def test_format_cell(value: object, expected: str) -> None:
    """Numbers have no thousands separators, so a year or an id reads as written."""
    assert _format_cell(value) == expected


@pytest.mark.parametrize(
    ("sql", "header"),
    [
        (
            'WITH t AS (SELECT "Region", SUM("Amount") AS total FROM {table} '
            'GROUP BY "Region") SELECT "Region" AS r, total AS s FROM t',
            "| r | s |",
        ),
        (
            'WITH t AS (SELECT "Region", "Amount" FROM {table}) SELECT COUNT(*) AS n FROM t',
            "| n |",
        ),
        (
            'SELECT EXTRACT(YEAR FROM "Order Date") AS yr, SUM("Amount") AS total '
            "FROM {table} GROUP BY 1",
            "| yr | total |",
        ),
        (
            'SELECT "Region" AS from_region, "Amount" AS a FROM {table}',
            "| from_region | a |",
        ),
        ('SELECT DISTINCT "Region", "Product" FROM {table}', "| Region | Product |"),
        ('SELECT "Region" r, "Amount" amt FROM {table}', "| r | amt |"),
        ("SELECT * FROM {table}", "| Order Date | Region | Product | Amount |"),
    ],
)
def test_header_names_come_from_the_result(
    sql: str, header: str, tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    """The header line holds the names Hyper reports for the result columns."""
    workbook = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, workbook)
    reply = run_tool(
        tableau_query_hyper,
        HyperQueryInput,
        filepath=str(workbook),
        sql=sql.format(table=TABLE),
    )
    assert header in reply.splitlines(), reply


def test_failed_hyper_start_returns_error(
    credit_limit_hyper: Path,
    monkeypatch: pytest.MonkeyPatch,
    run_tool: Callable[..., str],
) -> None:
    """When Hyper does not start with the settings, the query does not run."""
    real = hyper_engine._get_hyper_process
    monkeypatch.setattr(
        hyper_tools,
        "_get_hyper_process",
        lambda parameters=None: real({**(parameters or {}), "no_such_setting": "1"}),
    )
    reply = run_tool(
        tableau_query_hyper,
        HyperQueryInput,
        filepath=str(credit_limit_hyper),
        sql="SELECT 42 AS answer",
    )
    assert reply.startswith("Error"), reply
    assert "# Query Results" not in reply, reply
    assert "| 42 |" not in reply, reply


def test_hints_name_query_tool_only_when_enabled(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    """The list and describe replies point to tableau_query_hyper only while it is registered."""

    def replies() -> list[str]:
        return [
            run_tool(
                tableau_list_hyper_tables,
                HyperFileInput,
                filepath=str(credit_limit_hyper),
            ),
            run_tool(
                tableau_describe_hyper_table,
                HyperTableInput,
                filepath=str(credit_limit_hyper),
                schema_name="public",
            ),
        ]

    before = replies()
    assert not any(reply.startswith("Error") for reply in before), before
    assert all("tableau_query_hyper" not in reply for reply in before), before

    hyper_tools.enable_query_tool()

    after = replies()
    assert all("tableau_query_hyper" in reply for reply in after), after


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
    orders = make_hyper("a.hyper", "Orders", "Amount", [1, 2, 3])
    path = make_twbx(
        tmp_path / "two.twbx",
        {A: orders.read_bytes(), B: b"not a hyper file"},
        twb=LABELLED_TWB,
    )

    reply = _list(run_tool, path)

    assert reply.startswith("Error"), reply
    assert f"'{B}'" in reply, reply
    assert f"'{A}'" not in reply, reply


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

    def _unpack_then_touch(path: str, stamp: tuple[int, int], entry: str) -> str:
        unpacked = unpack(path, stamp, entry)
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
    names = f"'{A}' (Orders), '{B}' (People)"
    describe = _describe(run_tool, two_tables_twbx)
    query = _query(run_tool, two_tables_twbx, "SELECT 1 AS one")

    assert describe.startswith("Error describing table: ValueError:"), describe
    assert names in describe, describe
    assert query.startswith("Error executing query: ValueError:"), query
    assert names in query, query
    assert "**Hint:**" not in query, query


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
    describe = _describe(run_tool, path, extract_name="nope.hyper")
    query = _query(run_tool, path, "SELECT 1 AS one", extract_name="nope.hyper")

    for reply in (describe, query):
        assert reply.startswith("Error"), reply
        assert "'nope.hyper'" in reply, reply
        assert f"Available: {available}" in reply, reply


def test_extract_name_for_hyper_file_is_an_error(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    describe = _describe(
        run_tool, credit_limit_hyper, schema_name="public", extract_name=A
    )
    query = _query(run_tool, credit_limit_hyper, "SELECT 1 AS one", extract_name=A)

    for reply in (describe, query):
        assert reply.startswith("Error"), reply
        assert "extract_name applies only to a .twbx" in reply, reply


def test_one_extract_replies_unchanged(
    rich_twbx_path: Path, run_tool: Callable[..., str]
) -> None:
    """A single-extract .twbx works without extract_name, with no extract named in the reply."""
    assert _describe(run_tool, rich_twbx_path, schema_name="public") == DESCRIBE_REPLY
    assert (
        _query(run_tool, rich_twbx_path, 'SELECT COUNT(*) AS n FROM "public"."t"')
        == QUERY_REPLY
    )
