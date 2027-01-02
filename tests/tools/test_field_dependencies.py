"""Tests for the tool that lists where a field, parameter or set is used."""

import html
from collections.abc import Callable
from pathlib import Path

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB, COPIES_TWB

from tableau_local_mcp.tools import (
    actions,
    field_dependencies,
    filters_worksheet,
    groups_bins,
    mark_properties,
    sorts,
)

_DS = "federated.region_data"
_X = "federated.x"


def _run(run_tool: Callable[..., str], path: Path, field: str, **extra: str) -> str:
    return run_tool(
        field_dependencies.list_field_dependencies,
        field_dependencies.ListFieldDependenciesInput,
        file_path=str(path),
        field_name=field,
        **extra,
    )


def _twb(sort_xml: str) -> str:
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
          {sort_xml}
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _formula(caption: str, name: str, formula: str) -> str:
    return (
        f"<column caption='{caption}' datatype='real' name='[{name}]' role='measure' "
        "type='quantitative'><calculation class='tableau' "
        f"formula='{html.escape(formula)}' /></column>"
    )


def _sheet(
    name: str, rows: str = "", view: str = "", table: str = "", ds: str = _X
) -> str:
    return (
        f"<worksheet name='{name}'><table><view><datasources>"
        f"<datasource name='{ds}' /></datasources>{view}</view>{table}"
        f"<rows>{rows}</rows></table></worksheet>"
    )


def _book(ds: str = "", sheets: str = "", params: str = "", other: str = "") -> str:
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters'>{params}</datasource>
    <datasource caption='demo' name='{_X}'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      {ds}
    </datasource>
    {other}
  </datasources>
  <worksheets>{sheets}</worksheets>
</workbook>
"""


def _net_filter(instance: str) -> str:
    return (
        f"<filter class='quantitative' column='[{_X}].[{instance}]' "
        "included-values='in-range' />"
    )


_NET_FORMAT = (
    "<style><style-rule element='cell'><format attr='text-format' "
    f"field='[{_X}].[sum:Calculation_Net:qk]' value='n#,##0' /></style-rule></style>"
)

_MV_DEPS = (
    f"<datasource-dependencies datasource='{_X}'>"
    "<column-instance column='[Calculation_Net]' derivation='None' "
    "name='[none:Calculation_Net:qk]' pivot='key' type='quantitative' />"
    "</datasource-dependencies>"
)

_MV_PANES = (
    f"<panes><pane><encodings><text column='[{_X}].[Multiple Values]' />"
    "</encodings></pane></panes>"
)

# The issue's example: Net on rows and in a filter of P and Q, through Measure Values
# on MV, in the formula Net2, which sheet N2 shows
_NET_BOOK = _book(
    ds=_formula("Net", "Calculation_Net", "[Amount] * 0.8")
    + _formula("Net2", "Calculation_Net2", "[Calculation_Net] - 1")
    + "<default-sorts><manual-sort column='[Calculation_Net]' direction='ASC' />"
    "</default-sorts>",
    sheets=_sheet(
        "P",
        f"[{_X}].[sum:Calculation_Net:qk]",
        view=_net_filter("sum:Calculation_Net:qk"),
        table=_NET_FORMAT,
    )
    + _sheet(
        "Q",
        f"[{_X}].[sum:Calculation_Net:qk]",
        view=_net_filter("sum:Calculation_Net:qk"),
    )
    + _sheet("MV", view=_MV_DEPS, table=_MV_PANES)
    + _sheet("N2", f"[{_X}].[sum:Calculation_Net2:qk]"),
)


def test_sample_amount_is_used_through_measure_values(
    sample: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    reply = _run(run_tool, sample(), "Amount")

    assert "Measure Values (sum) (1 sheet): Sheet 1" in reply.split("\n"), reply


# Other uses of SUM(Amount) on Sheet 1 of the sample: (tool, input model, kwargs, place)
_AMOUNT_USES = [
    pytest.param(
        sorts.add_sort,
        sorts.AddSortInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Product",
            "sort_type": "field",
            "sort_by_field": "Amount",
            "direction": "DESC",
        },
        "sort",
        id="sort",
    ),
    pytest.param(
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Amount",
            "filter_type": "quantitative",
            "mode": "min",
            "min_value": "100",
        },
        "filter",
        id="range_filter",
    ),
    pytest.param(
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {
            "worksheet_name": "Sheet 1",
            "mark_property": "color",
            "field_name": "Amount",
            "aggregation": "sum",
        },
        "color",
        id="colour",
    ),
]


@pytest.mark.parametrize(("tool", "model", "kwargs", "place"), _AMOUNT_USES)
def test_sample_amount_is_used_by_measure_values_and_its_other_place(
    sample: Callable[..., Path],
    run_tool: Callable[..., str],
    tool: Callable[..., object],
    model: type,
    kwargs: dict[str, str],
    place: str,
) -> None:
    path = sample()
    run_tool(tool, model, file_path=str(path), **kwargs)

    reply = _run(run_tool, path, "Amount")

    assert f"Measure Values (sum), {place} (1 sheet): Sheet 1" in reply.split("\n"), (
        reply
    )


def test_reply_groups_sheets_by_places(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _run(run_tool, write_twb(_NET_BOOK), "Net")

    assert reply == (
        "Net [Calculation_Net] in demo: used in 6 places\n"
        "rows, filter (2 sheets): P, Q\n"
        "Measure Values (as is) (1 sheet): MV\n"
        "formulas: Net2\n"
        "Also reached through formulas: sheet N2 (Net2)\n"
        "Also stored for it: default sort, number format on P"
    )


def test_name_inside_another_name_is_no_use(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    book = _book(
        ds=_formula("Order", "Calculation_Order", "1")
        + "<column caption='Order Date' datatype='date' name='[Order Date]' "
        "role='dimension' type='ordinal' />"
        + _formula("Weekday", "Calculation_Day", "DATENAME('weekday', [Order Date])"),
        sheets=_sheet("S", f"[{_X}].[none:Calculation_Day:nk]"),
    )
    reply = _run(run_tool, write_twb(book), "Order")

    assert reply == "No use found for Order [Calculation_Order] in demo."


@pytest.mark.parametrize(
    ("plain", "bracketed"),
    [("Region", "[Region]"), ("Parameter 1", "[Parameter 1]")],
)
def test_bracketed_name_finds_the_same_uses(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    plain: str,
    bracketed: str,
) -> None:
    book = _book(
        params="<column caption='Threshold' datatype='integer' name='[Parameter 1]' "
        "param-domain-type='any' role='measure' type='quantitative' value='10'>"
        "<calculation class='tableau' formula='10' /></column>",
        ds=_formula("Big", "Calculation_Big", "[Amount] > [Parameters].[Parameter 1]"),
        sheets=_sheet("S", f"[{_X}].[none:Region:nk]"),
    )
    path = write_twb(book)

    reply = _run(run_tool, path, plain)

    assert "used in 1 place" in reply.split("\n")[0], reply
    assert _run(run_tool, path, bracketed) == reply


def test_unknown_field_names_similar_fields(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_book())

    with pytest.raises(
        ToolFailure,
        match=r"^Unknown field 'Regoin'\. Similar fields: Region\. "
        r"list_fields, list_parameters and list_sets show the names\.$",
    ):
        _run(run_tool, path, "Regoin")


def _two_datasources() -> str:
    other = (
        "<datasource caption='Other' name='federated.y'>"
        "<column caption='Region' datatype='string' name='[Region]' role='dimension' "
        "type='nominal' /></datasource>"
    )
    sheets = _sheet("S", f"[{_X}].[none:Region:nk]") + _sheet(
        "T", "[federated.y].[none:Region:nk]", ds="federated.y"
    )
    return _book(sheets=sheets, other=other)


def test_same_name_in_two_datasources_gives_two_blocks(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _run(run_tool, write_twb(_two_datasources()), "Region")

    assert reply == (
        "Region [Region] in demo: used in 1 place\n"
        "rows (1 sheet): S\n"
        "\n"
        "Region [Region] in Other: used in 1 place\n"
        "rows (1 sheet): T"
    )


@pytest.mark.parametrize("datasource", ["Other", "federated.y", "OTHER"])
def test_data_source_name_keeps_one_block(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str], datasource: str
) -> None:
    path = write_twb(_two_datasources())

    reply = _run(run_tool, path, "Region", data_source_name=datasource)

    assert reply == "Region [Region] in Other: used in 1 place\nrows (1 sheet): T"


def test_unknown_datasource_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_two_datasources())

    with pytest.raises(
        ToolFailure,
        match=r"^Datasource 'Nope' not found\. Available: Parameters, demo, Other$",
    ):
        _run(run_tool, path, "Region", data_source_name="Nope")


def test_two_fields_with_one_caption_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    book = _book(
        ds=_formula("Dup", "Calculation_A", "1") + _formula("Dup", "Calculation_B", "2")
    )

    with pytest.raises(ToolFailure, match=r"\[Calculation_A\], \[Calculation_B\]"):
        _run(run_tool, write_twb(book), "Dup")


def test_field_and_parameter_with_one_name_give_two_blocks(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    book = _book(
        params="<column caption='Region' datatype='string' name='[Parameter 2]' "
        "param-domain-type='any' role='dimension' type='nominal' value='&quot;East&quot;'>"
        "<calculation class='tableau' formula='&quot;East&quot;' /></column>",
        sheets=_sheet("S", f"[{_X}].[none:Region:nk]"),
    )

    reply = _run(run_tool, write_twb(book), "Region")

    assert reply == (
        "No use found for Parameter Region [Parameter 2] in Parameters.\n"
        "\n"
        "Region [Region] in demo: used in 1 place\n"
        "rows (1 sheet): S"
    )


def test_field_and_set_with_one_name_give_two_blocks(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    book = _book(
        ds="<group caption='Region' name='[Region]' name-style='unqualified' "
        "user:ui-builder='filter-group'>"
        "<groupfilter function='member' level='[Region]' member='&quot;East&quot;' />"
        "</group>",
        sheets=_sheet("S", f"[{_X}].[io:Region:nk]")
        + _sheet("F", f"[{_X}].[none:Region:nk]"),
    )

    reply = _run(run_tool, write_twb(book), "Region")

    assert reply == (
        "Region [Region] in demo: used in 2 places\n"
        "rows (1 sheet): F\n"
        "sets: Region\n"
        "Also reached through formulas: sheet S (Region)\n"
        "\n"
        "Set Region [Region] in demo: used in 1 place\n"
        "rows (1 sheet): S"
    )


def test_unused_field_lists_what_is_stored_and_organised(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    book = _book(
        ds="<column caption='Spare' datatype='real' name='[Spare]' role='measure' "
        "type='quantitative' />"
        "<default-sorts><manual-sort column='[Spare]' direction='ASC' /></default-sorts>"
        "<folder name='Money' role='measures'>"
        "<folder-item name='[Spare]' type='field' /></folder>"
        "<drill-paths><drill-path name='Geo'><field>[Spare]</field></drill-path>"
        "</drill-paths>"
    )

    reply = _run(run_tool, write_twb(book), "Spare")

    assert reply == (
        "No use found for Spare [Spare] in demo.\n"
        "Also stored for it: default sort\n"
        "Organised in: folder Money, hierarchy Geo"
    )


def test_indirect_line_leaves_out_sheets_listed_as_direct(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    book = _book(
        ds=_formula("Net", "Calculation_Net", "[Amount] * 0.8"),
        sheets=_sheet(
            "S", f"([{_X}].[sum:Amount:qk] / [{_X}].[sum:Calculation_Net:qk])"
        )
        + _sheet("T", f"[{_X}].[sum:Calculation_Net:qk]"),
    )

    reply = _run(run_tool, write_twb(book), "Amount")

    assert "Also reached through formulas: sheet T (Net)" in reply.split("\n"), reply


@pytest.mark.parametrize(
    ("sort_xml", "field_name"),
    [
        (
            f"<computed-sort column='[{_DS}].[none:Region:nk]' direction='DESC'"
            f" using='[{_DS}].[sum:Amount:qk]' />",
            "Amount",
        ),
        (
            f"<manual-sort column='[{_DS}].[none:Region:nk]' direction='ASC'>"
            "<dictionary><bucket>&quot;East&quot;</bucket></dictionary>"
            "</manual-sort>",
            "Region",
        ),
    ],
    ids=["computed-sort-using", "manual-sort-column"],
)
def test_lists_sort_usage_for_schema_sort_forms(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    sort_xml: str,
    field_name: str,
) -> None:
    reply = _run(run_tool, write_twb(_twb(sort_xml)), field_name)

    assert "sort (1 sheet): Sheet 1" in reply.split("\n"), reply


@pytest.mark.parametrize(
    ("encoding_xml", "usage"),
    [
        (f"<text column='[{_DS}].[sum:Amount:qk]' />", "label"),
        (f"<lod column='[{_DS}].[sum:Amount:qk]' />", "detail"),
    ],
    ids=["text", "lod"],
)
def test_lists_label_and_detail_encodings(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    encoding_xml: str,
    usage: str,
) -> None:
    pane = f"</view><panes><pane><encodings>{encoding_xml}</encodings></pane></panes>"
    path = write_twb(_twb("").replace("</view>", pane, 1))

    reply = _run(run_tool, path, "Amount")

    assert f"{usage} (1 sheet): Sheet 1" in reply.split("\n"), reply


def test_lists_action_whose_link_names_the_field_percent_encoded(
    action_workbook: Path, run_tool: Callable[..., str]
) -> None:
    run_tool(
        actions.add_action,
        actions.AddActionInput,
        file_path=str(action_workbook),
        dashboard_name="Dash",
        action_name="Region to Date",
        action_type="filter",
        source_worksheets=["Sheet 1"],
        target_worksheets=["Sheet 2"],
        field_mappings={"Region": "Order Date"},
    )

    reply = _run(run_tool, action_workbook, "Order Date")

    lines = reply.split("\n")
    assert any(line.endswith("(1 action): Region to Date") for line in lines), reply


def test_lists_group_of_the_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        groups_bins.add_group,
        groups_bins.AddGroupInput,
        file_path=str(path),
        field_name="Region",
        group_name="Areas",
        groups={"North": ["East"]},
    )

    reply = _run(run_tool, path, "Region")

    assert "groups: Areas" in reply.split("\n"), reply


def test_copied_formula_is_listed_under_its_owner_only(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _run(run_tool, write_twb(COPIES_TWB), "Target")

    assert reply == "Target [Target] in Targets: used in 1 place\nformulas: Goal"


def test_missing_workbook_is_an_error(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    with pytest.raises(ToolFailure, match="^File not found: "):
        _run(run_tool, tmp_path / "missing.twb", "Region")
