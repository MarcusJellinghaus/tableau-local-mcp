"""tableau_query_hyper refuses SQL that could reach files other than the queried one.

The query reply takes its header names from the query result, not from the SQL text.
Its cells show numbers unrounded and without thousands separators, booleans as true / false.
A Hyper process that fails to start raises a failure instead of returning results.
The other Hyper tools name tableau_query_hyper in their replies only while it is registered.
"""

import asyncio
import shutil
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure
from tableauhyperapi import Connection, TableName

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
    with pytest.raises(ToolFailure, match="^Query refused: ") as raised:
        run_tool(
            tableau_query_hyper,
            HyperQueryInput,
            filepath=str(tmp_path / "data.hyper"),
            sql=query,
        )
    assert fragment in str(raised.value), raised.value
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
    with pytest.raises(ToolFailure) as raised:
        run_tool(
            tableau_query_hyper,
            HyperQueryInput,
            filepath=str(credit_limit_hyper),
            sql=query,
        )
    reply = str(raised.value)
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
    assert reply.splitlines()[1] == "100000", reply


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (2025, ("2025", False)),
        (1234567, ("1234567", False)),
        (2025.0, ("2025.0", False)),
        (1 / 3, ("0.3333333333333333", False)),
        (Decimal("0.333333"), ("0.333333", False)),
        (True, ("true", False)),
        (False, ("false", False)),
        (None, ("NULL", False)),
        ("x" * 50, ("x" * 50, False)),
        ("x" * 60, ("x" * 50 + "…", True)),
    ],
)
def test_format_cell(value: object, expected: tuple[str, bool]) -> None:
    """Numbers have no thousands separators and are not rounded; only long text is cut."""
    assert _format_cell(value) == expected


@pytest.mark.parametrize(
    ("sql", "header"),
    [
        (
            'WITH t AS (SELECT "Region", SUM("Amount") AS total FROM {table} '
            'GROUP BY "Region") SELECT "Region" AS r, total AS s FROM t',
            "r | s",
        ),
        (
            'WITH t AS (SELECT "Region", "Amount" FROM {table}) SELECT COUNT(*) AS n FROM t',
            "n",
        ),
        (
            'SELECT EXTRACT(YEAR FROM "Order Date") AS yr, SUM("Amount") AS total '
            "FROM {table} GROUP BY 1",
            "yr | total",
        ),
        (
            'SELECT "Region" AS from_region, "Amount" AS a FROM {table}',
            "from_region | a",
        ),
        ('SELECT DISTINCT "Region", "Product" FROM {table}', "Region | Product"),
        ('SELECT "Region" r, "Amount" amt FROM {table}', "r | amt"),
        ("SELECT * FROM {table}", "Order Date | Region | Product | Amount"),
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
    assert reply.splitlines()[0] == header, reply


def test_failed_hyper_start_raises(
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
    with pytest.raises(ToolFailure) as raised:
        run_tool(
            tableau_query_hyper,
            HyperQueryInput,
            filepath=str(credit_limit_hyper),
            sql="SELECT 42 AS answer",
        )
    reply = str(raised.value)
    assert reply.startswith("Hyper failed to start: "), reply
    assert "could not read" not in reply, reply
    assert "42" not in reply.splitlines(), reply


def test_query_without_rows_is_a_normal_reply(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    reply = run_tool(
        tableau_query_hyper,
        HyperQueryInput,
        filepath=str(credit_limit_hyper),
        sql='SELECT * FROM "public"."t" WHERE "Credit Limit" > 1000',
    )
    assert reply == "Query returned 0 rows."


@pytest.mark.parametrize(
    ("sql", "start", "hint"),
    [
        ('SELECT * FROM "public"."nope"', "The query on", "tableau_list_hyper"),
        ("SELECT 1 FROM WHERE", "SQL Syntax Error: The query on", "double-quoted"),
    ],
    ids=["missing_table", "syntax_error"],
)
def test_query_failure_keeps_hint_and_hides_temp_copy(
    sql: str,
    start: str,
    hint: str,
    credit_limit_hyper: Path,
    run_tool: Callable[..., str],
) -> None:
    """An SQL error names the file, but does not claim that the file can't be read."""
    with pytest.raises(ToolFailure) as raised:
        run_tool(
            tableau_query_hyper,
            HyperQueryInput,
            filepath="credit.hyper",
            sql=sql,
        )
    message = str(raised.value)
    assert message.startswith(f"{start} 'credit.hyper' failed: "), message
    assert "could not read" not in message.lower(), message
    assert "**Hint:** " in message, message
    assert hint in message, message
    assert str(credit_limit_hyper) not in message, message


def test_query_copy_failure_hides_temp_folder(
    credit_limit_hyper: Path,
    monkeypatch: pytest.MonkeyPatch,
    run_tool: Callable[..., str],
) -> None:
    """An OSError while copying the extract is a failure naming the given file only."""
    targets: list[str] = []

    def _fail_copy(_src: str, dst: str) -> str:
        targets.append(dst)
        raise OSError(28, "No space left on device", dst)

    monkeypatch.setattr(shutil, "copy", _fail_copy)
    with pytest.raises(ToolFailure) as raised:
        run_tool(
            tableau_query_hyper,
            HyperQueryInput,
            filepath="credit.hyper",
            sql="SELECT 42 AS answer",
        )
    message = str(raised.value)
    assert message == (
        "Could not prepare 'credit.hyper' for the query: No space left on device"
    ), message
    assert targets, "the copy was not reached"
    assert targets[0] not in message, message
    assert str(credit_limit_hyper) not in message, message


def _describe(run_tool: Callable[..., str], path: Path, **fields: str) -> str:
    return run_tool(
        tableau_describe_hyper_table, HyperTableInput, filepath=str(path), **fields
    )


def test_describe_schema_without_tables(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    with pytest.raises(ToolFailure, match="^No tables found in schema 'Extract'.$"):
        _describe(run_tool, credit_limit_hyper)


def test_describe_several_tables_without_name(
    make_hyper: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = make_hyper("two.hyper", "Orders", "Amount", [1])
    _add_table(path, "People")

    with pytest.raises(ToolFailure, match="^Multiple tables found") as raised:
        _describe(run_tool, path)
    message = str(raised.value)
    assert "Please specify table_name. Available: " in message, message
    assert '"Extract"."Orders"' in message, message
    assert '"Extract"."People"' in message, message


def test_describe_unknown_table(
    credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    with pytest.raises(ToolFailure) as raised:
        _describe(run_tool, credit_limit_hyper, schema_name="public", table_name="x")
    assert str(raised.value) == (
        "Table 'x' not found in schema 'public'. Available: \"public\".\"t\""
    )


def _add_table(path: Path, table: str) -> None:
    """Add an empty table "Extract".<table> with one INTEGER column to the file."""
    with (
        hyper_engine._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(path)) as connection,
    ):
        connection.execute_command(
            f'CREATE TABLE {TableName("Extract", table)} ("Value" INTEGER)'
        )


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
    assert all("tableau_query_hyper" not in reply for reply in before), before

    hyper_tools.enable_query_tool()

    after = replies()
    assert all("tableau_query_hyper" in reply for reply in after), after


def test_list_tables_accepts_an_upper_case_extension(
    tmp_path: Path, session_credit_hyper: Path
) -> None:
    shutil.copy(session_credit_hyper, tmp_path / "CREDIT.HYPER")

    reply = asyncio.run(
        tableau_list_hyper_tables(
            HyperFileInput.model_validate({"filepath": "CREDIT.HYPER"})
        )
    )

    assert '"public"."t": 1 columns, 50 rows' in reply.splitlines(), reply
