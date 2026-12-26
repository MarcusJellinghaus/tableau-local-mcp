"""tableau_query_hyper refuses SQL that could reach files other than the queried one."""

from collections.abc import Callable
from pathlib import Path

import pytest

from tableau_local_mcp.tools.hyper import HyperQueryInput, tableau_query_hyper

READ_CSV = "('{csv}', COLUMNS => DESCRIPTOR(a text, b text), FORMAT => 'csv')"
COPY_TO = "COPY (SELECT 1 AS a) TO '{dir}/c.csv' WITH (FORMAT => 'csv')"
NOT_SELECT = "SELECT or WITH"
EXTERNAL = "'external'"
ESCAPE = "Unicode escape"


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
