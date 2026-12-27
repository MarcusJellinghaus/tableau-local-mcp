"""Tests for the overview and the details of tableau_list_fields."""

import re
from collections.abc import Callable
from pathlib import Path

from compact_workbook import EXTRA_FIELDS, build_compact_workbook

from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.reply_stop import STOP_CHARS
from tableau_local_mcp.tools import workbook

Run = Callable[..., str]

_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' default-format='*#,##0' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
      <column caption='Profit Ratio' datatype='real' default-format='*0.0%' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Amount])' />
      </column>
      <column caption='Sales Band' datatype='string' name='[Calculation_2]' role='dimension' type='nominal'>
        <calculation class='tableau' formula='IF [Amount] &gt; 10 THEN "High" END' />
      </column>
      <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
    </datasource>
  </datasources>
</workbook>
"""


def _list(run_tool: Run, path: Path, **fields: str) -> str:
    return run_tool(
        workbook.tableau_list_fields, DatasourceSelector, filepath=str(path), **fields
    )


def test_overview_names_every_field_in_groups(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB))

    assert reply.splitlines() == [
        "Sales: 6 fields",
        'number formats: "#,##0" (1), 0.0% (1)',
        "measures, real (2): Amount, Sales",
        "dimensions, string (1): Region",
        "dimensions, date (1): Order Date",
        "calculated measures, real (1): Profit Ratio",
        "calculated dimensions, string (1): Sales Band",
    ], reply


def test_overview_without_formats_has_no_format_line(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _TWB.replace(" default-format='*#,##0'", "").replace(
        " default-format='*0.0%'", ""
    )

    reply = _list(run_tool, write_twb(twb))

    assert "number formats" not in reply, reply


def test_details_of_one_field_are_complete(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), name="profit")

    assert reply.splitlines() == [
        "Sales: 1 of 6 fields match 'profit'",
        "Profit Ratio: internal [Calculation_1], calculated measure, real, format 0.0%",
    ], reply


def test_format_with_a_comma_is_quoted_in_the_details(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), name="Amount")

    assert reply.splitlines()[1:] == [
        'Amount: internal [Amount], measure, real, format "#,##0"'
    ], reply


def test_details_match_the_internal_name(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), name="[Calculation_2]")

    assert reply.splitlines()[1:] == [
        "Sales Band: internal [Calculation_2], calculated dimension, string"
    ], reply


def test_name_shows_each_match_and_nothing_else(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), name="Sales")

    assert reply.splitlines() == [
        "Sales: 2 of 6 fields match 'Sales'",
        "Sales Band: internal [Calculation_2], calculated dimension, string",
        "Sales: internal [Sales], measure, real",
    ], reply
    for other in ("Amount", "Region", "Order Date", "Profit Ratio"):
        assert other not in reply, reply


def test_no_match_is_a_normal_reply(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), name="Nope")

    assert reply == "No field in 'Sales' matches 'Nope'.", reply


def test_equal_captions_show_internal_names(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _TWB.replace("caption='Sales Band'", "caption='Profit Ratio'")

    overview = _list(run_tool, write_twb(twb))
    details = _list(run_tool, write_twb(twb), name="Profit Ratio")

    assert (
        "calculated dimensions, string (1): Profit Ratio [Calculation_2]"
        in overview.splitlines()
    ), overview
    assert (
        "calculated measures, real (1): Profit Ratio [Calculation_1]"
        in overview.splitlines()
    ), overview
    assert details.splitlines()[1:] == [
        "Profit Ratio [Calculation_1]: internal [Calculation_1], calculated measure, "
        "real, format 0.0%",
        "Profit Ratio [Calculation_2]: internal [Calculation_2], calculated "
        "dimension, string",
    ], details


def test_name_with_comma_is_quoted(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _TWB.replace("caption='Region'", "caption='Region, Area'")

    overview = _list(run_tool, write_twb(twb))
    details = _list(run_tool, write_twb(twb), name="Area")

    assert 'dimensions, string (1): "Region, Area"' in overview.splitlines(), overview
    assert details.splitlines()[1:] == [
        '"Region, Area": internal [Region], dimension, string'
    ], details


def test_many_fields_end_after_a_complete_name(tmp_path: Path, run_tool: Run) -> None:
    calcs = 40
    total = 2003
    path = build_compact_workbook(
        tmp_path / "many.twb",
        fields=total - calcs - EXTRA_FIELDS,
        calcs=calcs,
        sheets=0,
    )

    reply = _list(run_tool, path, datasource_name="Sales")

    lines = reply.splitlines()
    assert lines[0] == f"Sales: {total} fields", lines[0]
    match = re.fullmatch(r"(\d+) of (\d+) shown, filter by name", lines[-1])
    assert match, lines[-1]
    assert 0 < int(match[1]) < total, lines[-1]
    assert int(match[2]) == total, lines[-1]
    assert len(reply) <= STOP_CHARS, len(reply)
    # Smallest group first; the last group line ends with a whole name
    assert lines[2].endswith("(1): Region"), lines[2]
    assert re.search(r"Field Number \d+$", lines[-2]), lines[-2]
