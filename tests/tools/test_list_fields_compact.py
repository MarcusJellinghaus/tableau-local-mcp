"""Tests for the overview and the details of tableau_list_fields."""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from compact_workbook import EXTRA_FIELDS, build_compact_workbook
from pydantic import ValidationError

from tableau_local_mcp.reply_stop import STOP_CHARS
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import describe_workbook as dw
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
        workbook.tableau_list_fields,
        workbook.ListFieldsInput,
        filepath=str(path),
        **fields,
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
    reply = _list(run_tool, write_twb(_TWB), field_name="profit")

    assert reply.splitlines() == [
        "Sales: 1 of 6 fields match 'profit'",
        "Profit Ratio: internal [Calculation_1], calculated measure, real, format 0.0%",
        "formula: SUM([Amount])",
    ], reply


def test_format_with_a_comma_is_quoted_in_the_details(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), field_name="Amount")

    assert reply.splitlines()[1:] == [
        'Amount: internal [Amount], measure, real, format "#,##0"'
    ], reply


def test_a_search_shows_plain_and_calculated_fields(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _TWB.replace("caption='Profit Ratio'", "caption='Amount Ratio'")

    reply = _list(run_tool, write_twb(twb), field_name="Amount")

    assert reply.splitlines() == [
        "Sales: 2 of 6 fields match 'Amount'",
        'Amount: internal [Amount], measure, real, format "#,##0"',
        "Amount Ratio: internal [Calculation_1], calculated measure, real, format 0.0%",
        "formula: SUM([Amount])",
    ], reply


def test_details_match_the_internal_name(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), field_name="[Calculation_2]")

    assert reply.splitlines()[1:] == [
        "Sales Band: internal [Calculation_2], calculated dimension, string",
        'formula: IF [Amount] > 10 THEN "High" END',
    ], reply


def test_name_shows_each_match_and_nothing_else(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), field_name="Sales")

    assert reply.splitlines() == [
        "Sales: 2 of 6 fields match 'Sales'",
        "Sales Band: internal [Calculation_2], calculated dimension, string",
        'formula: IF [Amount] > 10 THEN "High" END',
        "Sales: internal [Sales], measure, real",
    ], reply
    for other in ("Region", "Order Date", "Profit Ratio"):
        assert other not in reply, reply


def test_no_match_is_a_normal_reply(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), field_name="Nope")

    assert reply == "No field in 'Sales' matches 'Nope'.", reply


def test_equal_captions_show_internal_names(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _TWB.replace("caption='Sales Band'", "caption='Profit Ratio'")

    overview = _list(run_tool, write_twb(twb))
    details = _list(run_tool, write_twb(twb), field_name="Profit Ratio")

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
        "formula: SUM([Amount])",
        "Profit Ratio [Calculation_2]: internal [Calculation_2], calculated "
        "dimension, string",
        'formula: IF [Amount] > 10 THEN "High" END',
    ], details


def test_name_with_comma_is_quoted(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _TWB.replace("caption='Region'", "caption='Region, Area'")

    overview = _list(run_tool, write_twb(twb))
    details = _list(run_tool, write_twb(twb), field_name="Area")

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
    match = re.fullmatch(r"(\d+) of (\d+) shown, filter by field_name", lines[-1])
    assert match, lines[-1]
    assert 0 < int(match[1]) < total, lines[-1]
    assert int(match[2]) == total, lines[-1]
    assert len(reply) <= STOP_CHARS, len(reply)
    # Smallest group first; the last group line ends with a whole name
    assert lines[2].endswith("(1): Region"), lines[2]
    assert re.search(r"Field Number \d+$", lines[-2]), lines[-2]


_SOURCED_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Profit' datatype='real' name='[Profit]' role='measure' type='quantitative' />
      <column caption='Profit Ratio' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Profit]) / SUM([Amount])' />
      </column>
      <column caption='Sales Band' datatype='string' name='[Calculation_2]' role='dimension' type='nominal'>
        <calculation class='tableau' formula='IF [Amount] &gt; 10 THEN "High" END' />
      </column>
      <column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' role='dimension' type='ordinal'>
        <calculation class='bin' decimals='0' formula='[Amount]' peg='0' size='500' />
      </column>
      <column caption='Region (group)' datatype='string' name='[Region (group)]' role='dimension' type='nominal'>
        <calculation class='categorical-bin' column='[Region]' new-bin='true'>
          <bin value='&quot;East&quot;'><value>&quot;East&quot;</value></bin>
        </calculation>
      </column>
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""


def test_overview_lists_bins_and_groups_with_their_sources(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_SOURCED_TWB))

    assert reply.splitlines() == [
        "Sales: 7 fields",
        "measures, real (2): Amount, Profit",
        "dimensions, string (1): Region",
        "calculated measures, real (1): Profit Ratio",
        "calculated dimensions, string (1): Sales Band",
        "bins (1): Amount (bin) (bin of Amount)",
        "groups (1): Region (group) (group of Region)",
    ], reply


def test_details_of_a_calculated_field_show_the_formula(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_SOURCED_TWB), field_name="profit ratio")

    assert reply.splitlines() == [
        "Sales: 1 of 7 fields match 'profit ratio'",
        "Profit Ratio: internal [Calculation_1], calculated measure, real",
        "formula: SUM([Profit]) / SUM([Amount])",
    ], reply


def test_details_of_a_bin_and_a_group(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_SOURCED_TWB), field_name="(")

    assert reply.splitlines() == [
        "Sales: 2 of 7 fields match '('",
        "Amount (bin): internal [Amount (bin)], calculated dimension, integer",
        "bin of Amount, size 500",
        "Region (group): internal [Region (group)], calculated dimension, string",
        "group of Region",
        "group East (1): East",
    ], reply


def test_bin_with_a_size_parameter_shows_it(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _SOURCED_TWB.replace(
        "size='500'", "size-parameter='[Parameters].[Parameter 1]'"
    )

    reply = _list(run_tool, write_twb(twb), field_name="Amount (bin)")

    assert reply.splitlines()[2:] == [
        "bin of Amount, size parameter [Parameters].[Parameter 1]"
    ], reply


def test_total_counts_the_calculated_fields_of_the_workbook_overview(
    tmp_path: Path, run_tool: Run
) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    listed = _list(run_tool, path, datasource_name="Sales")
    overview = run_tool(
        dw.tableau_describe_workbook, dw.DescribeWorkbookInput, filepath=str(path)
    )

    found = re.search(
        r"^Sales \(federated\.sales\): .*?(\d+) calculated fields$", overview, re.M
    )
    assert found, overview
    counted = sum(
        int(match[1])
        for line in listed.splitlines()
        if (match := re.match(r"(?:calculated [^(]+|bins |groups )\((\d+)\): ", line))
    )
    assert counted == int(found[1]), listed


def test_shown_names_work_as_input_of_modify_and_remove(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_SOURCED_TWB)
    details = _list(run_tool, path, field_name="Profit Ratio")
    internal = re.search(r"internal (\[[^\]]+\])", details)
    assert internal, details
    band = next(
        line
        for line in _list(run_tool, path).splitlines()
        if line.startswith("calculated dimensions, string")
    )
    caption = band.split(": ")[1]

    modified = run_tool(
        cf.tableau_modify_calculated_field,
        cf.ModifyCalculatedFieldInput,
        filepath=str(path),
        field_name=internal[1],
        new_formula="SUM([Profit])",
    )
    removed = run_tool(
        cf.tableau_remove_calculated_field,
        cf.RemoveCalculatedFieldInput,
        filepath=str(path),
        field_name=caption,
    )

    assert modified.startswith("Changed calculated field 'Profit Ratio'"), modified
    assert removed.startswith("Removed calculated field 'Sales Band'"), removed
    assert "Sales Band" not in _list(run_tool, path)


def test_formula_with_an_ambiguous_caption_keeps_the_internal_name(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _SOURCED_TWB.replace(
        "caption='Sales Band'", "caption='Profit Ratio'"
    ).replace(
        "formula='IF [Amount] &gt; 10 THEN \"High\" END'",
        "formula='[Calculation_1] * 2'",
    )

    reply = _list(run_tool, write_twb(twb), field_name="Calculation_2")

    assert reply.splitlines()[1:] == [
        "Profit Ratio [Calculation_2]: internal [Calculation_2], calculated "
        "dimension, string",
        "formula: [Calculation_1] * 2",
    ], reply


def test_equal_captions_of_bins_and_groups_show_internal_names(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _SOURCED_TWB.replace("caption='Amount (bin)'", "caption='Bucket'").replace(
        "caption='Region (group)'", "caption='Bucket'"
    )

    lines = _list(run_tool, write_twb(twb)).splitlines()

    assert "bins (1): Bucket [Amount (bin)] (bin of Amount)" in lines, lines
    assert "groups (1): Bucket [Region (group)] (group of Region)" in lines, lines


def test_name_is_not_an_input(write_twb: Callable[[str], Path], run_tool: Run) -> None:
    with pytest.raises(ValidationError, match="name"):
        _list(run_tool, write_twb(_TWB), name="Amount")
