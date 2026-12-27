"""Tests for tableau_list_custom_sql in tools/custom_sql.py."""

import re
from collections.abc import Callable
from pathlib import Path

import pytest

from tableau_local_mcp.reply_stop import STOP_CHARS
from tableau_local_mcp.tools.custom_sql import CustomSqlInput, tableau_list_custom_sql

_HIDDEN = "may hold passwords; show_initial_sql=true shows it"


def _workbook(*datasources: str) -> str:
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'><datasources>"
        + "".join(datasources)
        + "</datasources><worksheets /></workbook>\n"
    )


def _federated(named: str, relations: str = "", caption: str = "Sales") -> str:
    """A federated datasource with the named connections `named` and the XML `relations`."""
    return (
        f"<datasource caption='{caption}' name='federated.{caption.lower()}'>"
        f"<connection class='federated'><named-connections>{named}</named-connections>"
        f"{relations}</connection></datasource>"
    )


def _named(name: str, caption: str | None, attrs: str = "") -> str:
    caption_attr = f" caption='{caption}'" if caption is not None else ""
    return (
        f"<named-connection{caption_attr} name='{name}'>"
        f"<connection class='postgres' server='db' {attrs} /></named-connection>"
    )


def _query(name: str, sql: str, connection: str | None = "pg.1") -> str:
    conn_attr = f" connection='{connection}'" if connection is not None else ""
    return f"<relation{conn_attr} name='{name}' type='text'>{sql}</relation>"


def _list(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    xml: str,
    **fields: object,
) -> str:
    path = write_twb(xml)
    return run_tool(
        tableau_list_custom_sql, CustomSqlInput, filepath=str(path), **fields
    )


@pytest.mark.parametrize("attr", ["one-time-sql", "initial-sql"])
def test_initial_sql_hidden_by_default_and_shown_on_request(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str], attr: str
) -> None:
    xml = _workbook(_federated(_named("pg.1", "db1", f"{attr}='SET ROLE marker'")))

    reply = _list(write_twb, run_tool, xml)
    shown = _list(write_twb, run_tool, xml, show_initial_sql=True)

    assert reply == f"Sales:\nInitial SQL (db1): 15 characters, {_HIDDEN}", reply
    assert "marker" not in reply
    assert shown == "Sales:\nInitial SQL (db1):\n```sql\nSET ROLE marker\n```", shown


def test_initial_sql_listed_once_per_connection(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    named = _named("pg.1", "db1", "initial-sql='SET ROLE a'") + _named(
        "pg.2", None, "one-time-sql='SET ROLE bb'"
    )

    reply = _list(write_twb, run_tool, _workbook(_federated(named)))

    assert reply == (
        "Sales:\n"
        f"Initial SQL (db1): 10 characters, {_HIDDEN}\n"
        f"Initial SQL (pg.2): 11 characters, {_HIDDEN}"
    ), reply


def test_secret_caption_is_labelled_by_name(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    xml = _workbook(
        _federated(_named("pg.1", "Server=h;Pwd=marker", "initial-sql='SET ROLE a'"))
    )

    reply = _list(write_twb, run_tool, xml)

    assert reply == f"Sales:\nInitial SQL (pg.1): 10 characters, {_HIDDEN}", reply
    assert "marker" not in reply


def test_queries_listed_once_and_variants_apart(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    legacy = "_.fcp.ObjectModelEncapsulateLegacy.false...relation"
    sales = _federated(
        _named("pg.1", "db1") + _named("pg.2", "db2"),
        _query("Q", "SELECT 1")
        + _query("R", "SELECT 1")
        + _query("Q", "SELECT 2")
        + _query("Q", "SELECT 1", "pg.2")
        + f"<{legacy} connection='pg.2' name='Legacy' type='text'>SELECT 3</{legacy}>",
    ).replace(
        "</connection></datasource>",
        "</connection><object-graph><objects><object><properties>"
        + _query("Q", " SELECT 1 ")
        + _query("Legacy", "SELECT 3", "pg.2")
        + "</properties></object></objects></object-graph></datasource>",
    )
    other = _federated(_named("pg.1", "db1"), _query("Q", "SELECT 1"), "Other")

    reply = _list(write_twb, run_tool, _workbook(sales, other))

    assert reply == (
        "Sales:\n"
        "Q (db1):\n```sql\nSELECT 1\n```\n"
        "R (db1):\n```sql\nSELECT 1\n```\n"
        "Q (db1):\n```sql\nSELECT 2\n```\n"
        "Q (db2):\n```sql\nSELECT 1\n```\n"
        "Legacy (db2):\n```sql\nSELECT 3\n```\n"
        "\n"
        "Other:\n"
        "Q:\n```sql\nSELECT 1\n```"
    ), reply


def test_only_initial_sql_on_plain_connection(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    xml = _workbook(
        "<datasource caption='Sales' name='postgres.sales'>"
        "<connection class='postgres' one-time-sql='SET ROLE marker' />"
        "</datasource>"
    )

    reply = _list(write_twb, run_tool, xml)

    assert reply == f"Sales:\nInitial SQL: 15 characters, {_HIDDEN}", reply


def test_nothing_found(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    xml = _workbook(
        "<datasource hasconnection='false' inline='true' name='Parameters'>"
        "<column caption='Top N' datatype='integer' name='[Parameter 1]' "
        "role='measure' type='quantitative' value='10' /></datasource>",
        _federated(
            _named("pg.1", "db1", "one-time-sql='' initial-sql='  '"),
            "<relation connection='pg.1' name='Orders' table='[public].[orders]' "
            "type='table' /><relation connection='pg.1' name='Empty' type='text' />",
        ),
    )

    reply = _list(write_twb, run_tool, xml)

    assert reply == "No Custom SQL or Initial SQL found.", reply


def test_both_initial_sql_attributes_joined(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    attrs = "one-time-sql='SET ROLE a' initial-sql='SET ROLE b'"
    xml = _workbook(_federated(_named("pg.1", "db1", attrs)))

    reply = _list(write_twb, run_tool, xml)
    shown = _list(write_twb, run_tool, xml, show_initial_sql=True)

    assert reply == f"Sales:\nInitial SQL (db1): 21 characters, {_HIDDEN}", reply
    assert "```sql\nSET ROLE a\nSET ROLE b\n```" in shown, shown


def test_query_without_connection_attribute_has_no_brackets(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    xml = _workbook(
        _federated(
            _named("pg.1", "db1") + _named("pg.2", "db2"),
            _query("NoConn", "SELECT 1", None) + _query("WithConn", "SELECT 2"),
        )
    )

    reply = _list(write_twb, run_tool, xml)

    assert reply == (
        "Sales:\nNoConn:\n```sql\nSELECT 1\n```\nWithConn (db1):\n```sql\nSELECT 2\n```"
    ), reply


def test_long_reply_ends_after_a_complete_datasource(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    count = 40
    columns = ", ".join(f"col_{n}" for n in range(150))
    sql = " ".join(["SELECT", columns, "FROM", "t"])
    datasources = [
        _federated(_named("pg.1", "db1"), _query("Q", sql), f"Ds{n:02d}")
        for n in range(count)
    ]

    reply = _list(write_twb, run_tool, _workbook(*datasources))

    *sections, stop = reply.split("\n\n")
    match = re.fullmatch(r"(\d+) of (\d+) shown", stop)
    assert match, stop
    assert int(match[1]) == len(sections) < count, stop
    assert int(match[2]) == count, stop
    for n, section in enumerate(sections):
        assert section == f"Ds{n:02d}:\nQ:\n```sql\n{sql}\n```", section
    assert len(reply) <= STOP_CHARS, len(reply)
