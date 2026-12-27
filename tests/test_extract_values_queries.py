"""The values of an extract column (`_values_reply`), on Hyper files built in the test."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure
from tableauhyperapi import Connection, CreateMode, HyperProcess, TableName

from tableau_local_mcp import hyper_engine
from tableau_local_mcp.extract_values import _values_reply

TABLE = TableName("Extract", "Extract")
CUT_NOTE = "values longer than 100 characters are cut, marked with …"
NULL_NOTE = "some rows have no value (NULL)"

# (column definitions, VALUES list or "" for none) -> open connection on a new file
MakeTable = Callable[[str, str], Connection]


@pytest.fixture(scope="module")
def hyper() -> Iterator[HyperProcess]:
    with hyper_engine._get_hyper_process() as process:
        yield process


@pytest.fixture
def make_table(hyper: HyperProcess, tmp_path: Path) -> Iterator[MakeTable]:
    """Create ``"Extract"."Extract"`` with the given columns and rows in a new file."""
    opened: list[Connection] = []

    def make(columns: str, values: str) -> Connection:
        path = tmp_path / f"t{len(opened)}.hyper"
        conn = Connection(hyper.endpoint, str(path), CreateMode.CREATE)
        opened.append(conn)
        conn.execute_command('CREATE SCHEMA "Extract"')
        conn.execute_command(f"CREATE TABLE {TABLE} ({columns})")
        if values:
            conn.execute_command(
                f"INSERT INTO {TABLE} VALUES {values}"  # noqa: S608  # test rows, written in the test
            )
        return conn

    yield make
    for conn in opened:
        conn.close()


def _rows(*values: str) -> str:
    return ", ".join(f"({v})" for v in values)


def _text_rows(counts: dict[str, int]) -> str:
    """One row per count of each text value."""
    return _rows(*(f"'{v}'" for v, n in counts.items() for _ in range(n)))


def _reply(
    conn: Connection,
    column: str = "Region",
    page: int = 1,
    search: str | None = None,
) -> list[str]:
    return _values_reply(conn, column, TABLE, column, page, search).split("\n")


def test_more_than_a_page_shows_20_then_the_rest(make_table: MakeTable) -> None:
    # v01 has 25 rows, v25 has 1: the order is v01 .. v25
    counts = {f"v{i:02}": 26 - i for i in range(1, 26)}
    conn = make_table('"Region" TEXT', _text_rows(counts))

    first = _reply(conn)
    second = _reply(conn, page=2)

    assert first[0] == "Region: values 1-20 of 25, most rows first; next: page 2"
    assert first[1:] == [f"v{i:02}" for i in range(1, 21)]
    assert second == [
        "Region: values 21-25 of 25, most rows first",
        *(f"v{i:02}" for i in range(21, 26)),
    ]


def test_equal_frequencies_over_two_pages_hold_every_value_once(
    make_table: MakeTable,
) -> None:
    values = [f"w{i:02}" for i in range(30, 0, -1)]
    conn = make_table('"Region" TEXT', _text_rows(dict.fromkeys(values, 2)))

    shown = _reply(conn)[1:] + _reply(conn, page=2)[1:]

    assert shown == sorted(values)


def test_fewer_values_have_no_next_page(make_table: MakeTable) -> None:
    conn = make_table('"Region" TEXT', _text_rows({"East": 1, "West": 3}))

    assert _reply(conn) == ["Region: values 1-2 of 2, most rows first", "West", "East"]


@pytest.mark.parametrize(
    ("column", "values", "expected"),
    [
        (
            "DATE",
            "DATE '2025-12-30', DATE '2025-01-14', DATE '2025-01-14'",
            "2025-01-14 to 2025-12-30, 2 different values",
        ),
        (
            "TIME",
            "TIME '08:30:05', TIME '17:00:00'",
            "08:30:05 to 17:00:00, 2 different values",
        ),
        (
            "TIMESTAMP",
            "TIMESTAMP '2025-01-14 08:30:05'",
            "2025-01-14 08:30:05 to 2025-01-14 08:30:05, 1 different value",
        ),
        ("INTEGER", "1234567, -3, 12", "-3 to 1234567, 3 different values"),
        ("NUMERIC(10,2)", "12.50, 0.25", "0.25 to 12.5, 2 different values"),
        (
            "DOUBLE PRECISION",
            "1.5, CAST('NaN' AS DOUBLE PRECISION), 3",
            "1.5 to nan, 3 different values",
        ),
    ],
    ids=["date", "time", "timestamp", "integer", "numeric", "nan-is-largest"],
)
def test_range_column_shows_smallest_and_largest(
    make_table: MakeTable, column: str, values: str, expected: str
) -> None:
    conn = make_table(f'"Order Date" {column}', _rows(*values.split(", ")))

    assert _reply(conn, "Order Date") == [f"Order Date: {expected}"]


@pytest.mark.parametrize("column", ["TEXT", "INTEGER", "BOOL"])
def test_empty_table_has_no_values(make_table: MakeTable, column: str) -> None:
    conn = make_table(f'"Region" {column}', "")

    assert _reply(conn) == ["Region: no values"]


@pytest.mark.parametrize("column", ["TEXT", "DATE"])
def test_all_null_column_has_no_values(make_table: MakeTable, column: str) -> None:
    conn = make_table(f'"Region" {column}', "(NULL), (NULL)")

    assert _reply(conn) == ["Region: no values", NULL_NOTE]


def test_null_is_not_counted_and_empty_text_is_a_value(make_table: MakeTable) -> None:
    conn = make_table('"Region" TEXT', "('East'), (''), (''), (NULL), (NULL), (NULL)")

    assert _reply(conn) == [
        "Region: values 1-2 of 2, most rows first",
        '""',
        "East",
        NULL_NOTE,
    ]


def test_range_column_with_nulls_gets_the_note(make_table: MakeTable) -> None:
    conn = make_table('"Sales" INTEGER', "(1), (NULL), (5)")

    assert _reply(conn, "Sales") == ["Sales: 1 to 5, 2 different values", NULL_NOTE]


REGIONS = {"Northeast": 5, "East": 1, "West": 4, "Eastern Cape": 3, "South": 2}


def test_search_finds_values_containing_the_text(make_table: MakeTable) -> None:
    conn = make_table('"Region" TEXT', _text_rows(REGIONS) + ", (NULL)")

    assert _reply(conn, search="as") == [
        'Region: matches 1-3 of 3 for "as", most rows first',
        "Northeast",
        "Eastern Cape",
        "East",
    ]


def test_rare_exact_match_comes_first_in_any_letter_case(
    make_table: MakeTable,
) -> None:
    conn = make_table('"Region" TEXT', _text_rows(REGIONS))

    assert _reply(conn, search="EAST")[1:] == ["East", "Northeast", "Eastern Cape"]


def test_search_without_match_says_so(make_table: MakeTable) -> None:
    conn = make_table('"Region" TEXT', _text_rows(REGIONS))

    assert _reply(conn, search="xyz") == ['Region: no value contains "xyz"']


@pytest.mark.parametrize("search", ["%", "_", "a%b", "'"])
def test_like_wildcards_and_quotes_are_plain_characters(
    make_table: MakeTable, search: str
) -> None:
    conn = make_table('"Region" TEXT', "('100%'), ('a_b'), ('a%b'), ('abc'), ('it''s')")

    expected = {"%": ["100%", "a%b"], "_": ["a_b"], "a%b": ["a%b"], "'": ["it's"]}
    assert _reply(conn, search=search)[1:] == expected[search]


@pytest.mark.parametrize(
    ("search", "value"),
    [("äpfel", "ÄPFEL"), ("ЖУК", "жук")],
    ids=["umlaut", "cyrillic"],
)
def test_search_ignores_case_beyond_ascii(
    make_table: MakeTable, search: str, value: str
) -> None:
    conn = make_table('"Region" TEXT', f"('{value}'), ('other')")

    assert _reply(conn, search=search)[1:] == [value]


def test_search_with_page_2(make_table: MakeTable) -> None:
    counts = {f"east{i:02}": 1 for i in range(1, 26)} | {"West": 9}
    conn = make_table('"Region" TEXT', _text_rows(counts) + ", (NULL)")

    reply = _reply(conn, page=2, search="EAST")

    assert reply == [
        'Region: matches 21-25 of 25 for "EAST", most rows first',
        *(f"east{i:02}" for i in range(21, 26)),
    ]


def test_page_past_the_end_is_not_a_missing_match(make_table: MakeTable) -> None:
    counts = {f"east{i:02}": 1 for i in range(1, 38)}
    conn = make_table('"Region" TEXT', _text_rows(counts))

    assert _reply(conn, page=9, search="east") == [
        'Region: page 9 is past the end; 37 matches for "east", 2 pages'
    ]
    assert _reply(conn, page=9) == [
        "Region: page 9 is past the end; 37 values, 2 pages"
    ]
    assert _reply(conn, page=3, search="east01") == [
        'Region: page 3 is past the end; 1 match for "east01", 1 page'
    ]


def test_yes_no_column_lists_true_and_false_and_pages(make_table: MakeTable) -> None:
    conn = make_table('"Shipped" BOOL', "(true), (false), (false), (NULL)")

    assert _reply(conn, "Shipped") == [
        "Shipped: values 1-2 of 2, most rows first",
        "false",
        "true",
        NULL_NOTE,
    ]
    assert _reply(conn, "Shipped", page=2) == [
        "Shipped: page 2 is past the end; 2 values, 1 page",
        NULL_NOTE,
    ]


def test_search_on_yes_no_column_is_refused(make_table: MakeTable) -> None:
    conn = make_table('"Shipped" BOOL', "(true)")

    with pytest.raises(ToolFailure, match=r"^'Shipped' is a yes/no field: search "):
        _reply(conn, "Shipped", search="t")


@pytest.mark.parametrize(
    ("page", "search", "refused"), [(2, None, "page"), (1, "1", "search")]
)
def test_page_and_search_on_range_column_are_refused(
    make_table: MakeTable, page: int, search: str | None, refused: str
) -> None:
    conn = make_table('"Sales" INTEGER', "(1)")

    with pytest.raises(ToolFailure) as raised:
        _reply(conn, "Sales", page=page, search=search)

    message = str(raised.value)
    assert message.startswith("'Sales' is a number or date field: "), message
    assert f"{refused} applies to text" in message, message


@pytest.mark.parametrize("column", ["CHAR(5)", "VARCHAR(10)"])
def test_char_and_varchar_are_handled_like_text(
    make_table: MakeTable, column: str
) -> None:
    conn = make_table(f'"Region" {column}', "('East'), ('West'), ('West')")

    reply = _reply(conn, search="e")

    assert reply[0] == 'Region: matches 1-2 of 2 for "e", most rows first'
    assert [line.rstrip() for line in reply[1:]] == ["West", "East"]


@pytest.mark.parametrize("column", ["BYTES", "INTERVAL", "JSON"])
def test_other_types_are_refused_by_name(make_table: MakeTable, column: str) -> None:
    conn = make_table(f'"Blob" {column}', "")

    with pytest.raises(ToolFailure) as raised:
        _reply(conn, "Blob")

    assert str(raised.value).startswith(
        f"The values of a {column} column can't be shown"
    )


def test_case_insensitive_collation_gives_one_stable_spelling(
    make_table: MakeTable,
) -> None:
    conn = make_table(
        '"Region" TEXT COLLATE "en_US_ci"',
        "('east'), ('East'), ('EAST'), ('West')",
    )

    replies = [_reply(conn), _reply(conn), _reply(conn, search="east")]

    assert replies[0] == ["Region: values 1-2 of 2, most rows first", "EAST", "West"]
    assert replies[1] == replies[0]
    assert replies[2][1:] == ["EAST"]


@pytest.mark.parametrize("column", ["b", "g", "n", "s", "v"])
def test_column_named_like_a_query_alias(make_table: MakeTable, column: str) -> None:
    conn = make_table(f'"{column}" TEXT', "('East'), ('West'), ('West')")

    assert _reply(conn, column, search="e")[1:] == ["West", "East"]


def test_long_value_is_cut_with_the_note(make_table: MakeTable) -> None:
    long = "x" * 101
    exact = "y" * 100
    conn = make_table('"Region" TEXT', f"('{long}'), ('{exact}'), ('{exact}')")

    assert _reply(conn) == [
        "Region: values 1-2 of 2, most rows first",
        exact,
        "x" * 100 + "…",
        CUT_NOTE,
    ]
    assert _reply(conn, search="x")[-1] == CUT_NOTE


def test_line_breaks_are_escaped_and_pipe_stays(make_table: MakeTable) -> None:
    conn = make_table('"Region" TEXT', "(E'two\\nlines'), (E'cr\\r'), ('a|b'), ('a|b')")

    reply = _reply(conn)

    assert reply == [
        "Region: values 1-3 of 3, most rows first",
        "a|b",
        "cr\\r",
        "two\\nlines",
    ]
    assert CUT_NOTE not in reply


def test_missing_column_is_refused(make_table: MakeTable) -> None:
    conn = make_table('"Region" TEXT', "")

    with pytest.raises(ToolFailure, match="has no column 'Sales'"):
        _reply(conn, "Sales")
