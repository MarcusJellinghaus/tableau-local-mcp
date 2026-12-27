"""Tests for the overview and the details of tableau_list_calculated_fields."""

import re
from collections.abc import Callable
from pathlib import Path

from compact_workbook import build_compact_workbook

from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.reply_stop import STOP_CHARS
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import describe_workbook as dw

Run = Callable[..., str]

_TWB = """<?xml version='1.0' encoding='utf-8'?>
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


def _list(run_tool: Run, path: Path, **fields: str) -> str:
    return run_tool(
        cf.tableau_list_calculated_fields,
        DatasourceSelector,
        filepath=str(path),
        **fields,
    )


def test_overview_names_every_field_bin_and_group(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB))

    assert reply.splitlines() == [
        "Sales: 4 calculated fields",
        "calculated fields (2): Profit Ratio, Sales Band",
        "bins (1): Amount (bin) (bin of Amount)",
        "groups (1): Region (group) (group of Region)",
    ], reply


def test_total_equals_the_workbook_overview(tmp_path: Path, run_tool: Run) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    listed = _list(run_tool, path, datasource_name="Sales")
    overview = run_tool(
        dw.tableau_describe_workbook, dw.DescribeWorkbookInput, filepath=str(path)
    )

    found = re.search(
        r"^Sales \(federated\.sales\): .*?(\d+) calculated fields$", overview, re.M
    )
    assert found, overview
    assert listed.splitlines()[0] == f"Sales: {found[1]} calculated fields", listed


def test_details_show_caption_internal_name_type_and_full_formula(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), name="profit ratio")

    assert reply.splitlines() == [
        "Sales: 1 of 4 calculated fields match 'profit ratio'",
        "Profit Ratio: internal [Calculation_1], real",
        "formula: SUM([Profit]) / SUM([Amount])",
    ], reply


def test_details_of_a_bin_and_a_group(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), name="(")

    assert reply.splitlines() == [
        "Sales: 2 of 4 calculated fields match '('",
        "Amount (bin): internal [Amount (bin)], integer, bin of Amount, size 500",
        "Region (group): internal [Region (group)], string, group of Region",
        "group East (1): East",
    ], reply


def test_bin_with_a_size_parameter_shows_it(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _TWB.replace("size='500'", "size-parameter='[Parameters].[Parameter 1]'")

    reply = _list(run_tool, write_twb(twb), name="Amount (bin)")

    assert reply.splitlines()[1:] == [
        "Amount (bin): internal [Amount (bin)], integer, bin of Amount, "
        "size parameter [Parameters].[Parameter 1]"
    ], reply


def test_shown_names_work_as_input_of_modify_and_remove(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_TWB)
    details = _list(run_tool, path, name="Profit Ratio")
    internal = re.search(r"internal (\[[^\]]+\])", details)
    assert internal, details
    caption = _list(run_tool, path).splitlines()[1].split(": ")[1].split(", ")[1]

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
    assert (
        _list(run_tool, path).splitlines()[1] == "calculated fields (1): Profit Ratio"
    )


def test_formula_with_an_ambiguous_caption_keeps_the_internal_name(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = _TWB.replace("caption='Sales Band'", "caption='Profit Ratio'").replace(
        "formula='IF [Amount] &gt; 10 THEN \"High\" END'",
        "formula='[Calculation_1] * 2'",
    )

    reply = _list(run_tool, write_twb(twb), name="Calculation_2")

    assert reply.splitlines()[1:] == [
        "Profit Ratio [Calculation_2]: internal [Calculation_2], string",
        "formula: [Calculation_1] * 2",
    ], reply


def test_equal_captions_show_internal_names(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    twb = (
        _TWB.replace("caption='Sales Band'", "caption='Profit Ratio'")
        .replace("caption='Amount (bin)'", "caption='Bucket'")
        .replace("caption='Region (group)'", "caption='Bucket'")
    )

    reply = _list(run_tool, write_twb(twb))

    assert reply.splitlines()[1:] == [
        "calculated fields (2): Profit Ratio [Calculation_1], "
        "Profit Ratio [Calculation_2]",
        "bins (1): Bucket [Amount (bin)] (bin of Amount)",
        "groups (1): Bucket [Region (group)] (group of Region)",
    ], reply


def test_name_matches_several_fields_and_nothing_else(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), name="[calculation")

    assert reply.splitlines() == [
        "Sales: 2 of 4 calculated fields match '[calculation'",
        "Profit Ratio: internal [Calculation_1], real",
        "formula: SUM([Profit]) / SUM([Amount])",
        "Sales Band: internal [Calculation_2], string",
        'formula: IF [Amount] > 10 THEN "High" END',
    ], reply


def test_no_match_is_a_normal_reply(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(_TWB), name="Nope")

    assert reply == "No calculated field in 'Sales' matches 'Nope'.", reply


def test_many_fields_end_after_a_complete_name(tmp_path: Path, run_tool: Run) -> None:
    calcs = 3000
    total = calcs + 2
    path = build_compact_workbook(
        tmp_path / "many.twb", fields=3, calcs=calcs, sheets=0
    )

    reply = _list(run_tool, path, datasource_name="Sales")

    lines = reply.splitlines()
    assert lines[0] == f"Sales: {total} calculated fields", lines[0]
    match = re.fullmatch(r"(\d+) of (\d+) shown, filter by name", lines[-1])
    assert match, lines[-1]
    assert 0 < int(match[1]) < total, lines[-1]
    assert int(match[2]) == total, lines[-1]
    assert len(reply) <= STOP_CHARS, len(reply)
    # Smallest groups first; the last list line ends with a whole name
    assert lines[1] == "bins (1): Amount (bin) (bin of Amount)", lines[1]
    assert lines[2] == "groups (1): Region (group) (group of Region)", lines[2]
    assert re.search(r"Calc \d+$", lines[-2]), lines[-2]
