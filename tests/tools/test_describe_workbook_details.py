"""tableau_describe_workbook with a name: worksheet details and dashboard zones."""

from collections.abc import Callable
from pathlib import Path

import pytest
from describe_samples import build_dashboard_sample
from mcp_coder_utils.tool_wrapper import ToolFailure
from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp.tools.annotations import (
    AddReferenceLineInput,
    RemoveReferenceLineInput,
    tableau_add_reference_line,
    tableau_remove_reference_line,
)
from tableau_local_mcp.tools.dashboard_objects import (
    AddDashboardObjectInput,
    tableau_add_dashboard_object,
)
from tableau_local_mcp.tools.describe_workbook import (
    DescribeWorkbookInput,
    tableau_describe_workbook,
)
from tableau_local_mcp.tools.worksheets_modify import (
    ReorderShelvesInput,
    tableau_reorder_shelves,
)

IMAGE_URL = "https://example.com/logo.png"
WEB_URL = "https://example.com/page"

_DS = "federated.a"

_DEPS = f"""
          <datasource-dependencies datasource='{_DS}'>
            <column-instance column='[Sales]' derivation='Sum' name='[sum:Sales:qk]' pivot='key' type='quantitative' />
            <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
            <column-instance column='[Category]' derivation='None' name='[none:Category:nk]' pivot='key' type='nominal' />
          </datasource-dependencies>"""


def _sheet(name: str, rows: str, cols: str, view: str = "") -> str:
    return f"""
    <worksheet name='{name}'>
      <table>
        <view>
          <datasources><datasource caption='Orders' name='{_DS}' /></datasources>{_DEPS}{view}
        </view>
        <rows>{rows}</rows>
        <cols>{cols}</cols>
      </table>
    </worksheet>"""


_REGION = f"[{_DS}].[none:Region:nk]"
_CATEGORY_FILTER = f"<filter class='categorical' column='[{_DS}].[none:Category:nk]' />"

_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <actions>
    <action caption='Filter' name='[Action1]'>
      <activation auto-clear='true' type='on-select' />
      <source dashboard='D' type='sheet' worksheet='Sheet 1' />
      <command command='tsc:tsl-filter'><param name='target' value='D' /></command>
    </action>
    <action caption='Highlight' name='[Action2]'>
      <activation type='on-hover' />
      <source dashboard='D' type='sheet' worksheet='Sheet 1' />
      <command command='tsc:brush'><param name='target' value='D' /></command>
    </action>
  </actions>
  <worksheets>{_sheet("Sheet 1", _REGION, f"[{_DS}].[sum:Sales:qk]", _CATEGORY_FILTER)}{
    _sheet("Sheet 2", "", _REGION)
}
  </worksheets>
  <dashboards>
    <dashboard name='D'>
      <size maxheight='900' maxwidth='1200' minheight='900' minwidth='1200' />
      <zones>
        <zone h='100000' id='3' name='Sheet 1' type-v2='visual' w='100000' x='0' y='0' />
      </zones>
    </dashboard>
    <dashboard name='Story 1' type='storyboard'>
      <zones>
        <zone h='100000' id='1' type-v2='flipboard' w='100000' x='0' y='0'>
          <flipboard active-id='1'>
            <story-points>
              <story-point captured-sheet='Sheet 1' id='1'>
                <worksheet name='Story Sheet' />
                <dashboard name='Story Dash' />
              </story-point>
            </story-points>
          </flipboard>
        </zone>
      </zones>
    </dashboard>
  </dashboards>
</workbook>
"""

_D_BLOCK = (
    "D 1200×900, zones id kind name x,y w×h (100000 = full width/height):\n"
    "3 worksheet Sheet 1 0,0 100000×100000\n"
    "actions:\n"
    "  click on Sheet 1 filters Sheet 1\n"
    "  hover on Sheet 1 highlights Sheet 1"
)


def _describe(run_tool: Callable[..., str], path: Path, name: str) -> str:
    return run_tool(
        tableau_describe_workbook, DescribeWorkbookInput, filepath=str(path), name=name
    )


def _lines(run_tool: Callable[..., str], path: Path, name: str) -> list[str]:
    return _describe(run_tool, path, name).split("\n")


def _value(reply: str, label: str) -> str:
    """Return the value of the ``label: value`` line of a detail block."""
    return next(
        line.split(": ", 1)[1]
        for line in reply.splitlines()
        if line.startswith(f"{label}: ")
    )


def test_overview_puts_the_actions_on_their_dashboard_line(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = run_tool(
        tableau_describe_workbook, DescribeWorkbookInput, filepath=str(write_twb(_TWB))
    )

    assert reply == "\n".join(
        [
            "File format 18.1",
            "Orders (federated.a): no connection",
            "",
            "Dashboard D, 1200×900: Sheet 1; click on Sheet 1 filters Sheet 1;"
            " hover on Sheet 1 highlights Sheet 1",
            "Story Story 1, automatic: Sheet 1",
            "",
            "Sheet 1: Region × SUM(Sales); automatic; filters Category",
            "Sheet 2: Region; automatic",
            "",
            "3 fields",
        ]
    ), reply
    assert "Story Sheet" not in reply
    assert "Story Dash" not in reply


def test_details_of_the_prepared_dashboard(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = build_dashboard_sample(tmp_path, run_tool)

    reply = _describe(run_tool, path, "Overview")

    assert reply.splitlines() == [
        "Overview 1000×800, zones id kind name x,y w×h (100000 = full width/height):",
        "1 vert 0,10000 100000×90000",
        "  2 horz 0,10000 100000×83750 even",
        "    3 worksheet Regions 0,10000 50000×83750",
        "    4 worksheet Products 50000,10000 50000×83750",
        '  5 text "Preliminary numbers" 0,93750 100000×6250',
        '6 title "Sales 2025" 0,0 100000×10000',
        "7 filter Region of Regions 80000,10000 20000×20000",
        "actions:",
        "  click on Regions filters Products",
    ], reply


def test_dashboard_name_gives_the_zone_block_and_actions(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _describe(run_tool, write_twb(_TWB), "D")

    assert reply == _D_BLOCK, reply


def test_a_sheet_and_a_dashboard_of_one_name_are_both_shown(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = _TWB.replace("<dashboard name='D'>", "<dashboard name='Sheet 2'>")

    reply = _describe(run_tool, write_twb(twb), "Sheet 2")

    details, zones = reply.split("\n\n")
    assert details.splitlines() == [
        "Sheet 2 (datasource Orders)",
        "columns: none:Region:nk",
        "marks: automatic",
    ], reply
    assert zones.splitlines()[:2] == [
        "Sheet 2 1200×900, zones id kind name x,y w×h (100000 = full width/height):",
        "3 worksheet Sheet 1 0,0 100000×100000",
    ], reply
    assert "Story" not in reply


def test_a_name_matches_without_case_and_outer_spaces(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _describe(run_tool, write_twb(_TWB), "  d ")

    assert reply == _D_BLOCK, reply


def test_shared_filters_name_the_other_sheets(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    shared = _CATEGORY_FILTER.replace("<filter ", "<filter filter-group='3' ")
    alone = f"<filter class='categorical' column='{_REGION}' filter-group='4' />"
    sales = f"[{_DS}].[sum:Sales:qk]"
    twb = _TWB.replace(
        _sheet("Sheet 1", _REGION, sales, _CATEGORY_FILTER),
        _sheet("Sheet 1", _REGION, sales, shared + alone),
    ).replace(_sheet("Sheet 2", "", _REGION), _sheet("Sheet 2", "", _REGION, shared))
    assert twb.count("filter-group='3'") == 2
    path = write_twb(twb)

    first = _lines(run_tool, path, "Sheet 1")
    second = _lines(run_tool, path, "Sheet 2")

    assert first[-1] == "shared filters: Category with Sheet 2", first
    assert second[-1] == "shared filters: Category with Sheet 1", second


def test_unknown_name_fails_and_names_the_sheets(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    with pytest.raises(ToolFailure) as caught:
        _describe(run_tool, write_twb(_TWB), "Nope")

    assert str(caught.value) == (
        "'Nope' is no worksheet, dashboard or story."
        " Worksheets: Sheet 1, Sheet 2; dashboards: D, Story 1"
    )


def test_unknown_name_without_dashboards_says_none(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = _TWB.split("  <dashboards>")[0] + "</workbook>\n"

    with pytest.raises(ToolFailure, match="dashboards: none$"):
        _describe(run_tool, write_twb(twb), "Nope")


def test_worksheet_details_give_short_form_and_reference_line_id(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    added = run_tool(
        tableau_add_reference_line,
        AddReferenceLineInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        axis_field="Amount",
    )
    assert added.startswith("Added refline"), added

    lines = _lines(run_tool, path, "Sheet 1")

    assert lines[0].startswith("Sheet 1 (datasource "), lines
    assert "rows: none:Region:nk" in lines
    assert "columns: sum:Amount:qk" in lines
    assert (
        "reference lines: refline0 on sum:Amount:qk, label automatic, value average"
        in lines
    )
    assert not any(line.startswith(("#", "**", "-")) for line in lines), lines


def test_details_of_a_blended_sheet_name_both_datasources(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _describe(run_tool, write_twb(TWO_DATASOURCES_TWB), "Blend")

    assert reply.splitlines()[0] == "Blend (datasources Sales, Plan)", reply


def test_rows_value_works_in_reorder_shelves(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    before = _describe(run_tool, path, "Sheet 1")

    moved = run_tool(
        tableau_reorder_shelves,
        ReorderShelvesInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        rows=[_value(before, "columns")],
        cols=[_value(before, "rows")],
    )

    assert moved.startswith("Reordered shelves"), moved
    after = _describe(run_tool, path, "Sheet 1")
    assert _value(after, "rows") == _value(before, "columns"), after
    assert _value(after, "columns") == _value(before, "rows"), after


def test_long_forms_work_in_reorder_shelves(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    table_calc = f"[{_DS}].[pcto:sum:Amount:qk]"
    twb = TWO_DATASOURCES_TWB.replace(
        f"<rows>[{_DS}].[sum:Amount:qk]</rows>", f"<rows>{table_calc}</rows>", 1
    )
    path = write_twb(twb)
    sheet_rows = _value(_describe(run_tool, path, "Sheet 1"), "rows")
    blend_rows = _value(_describe(run_tool, path, "Blend"), "rows")
    assert sheet_rows == table_calc
    other = blend_rows.strip("()").split(" / ")[1]
    assert other == "[federated.b].[sum:Amount:qk]", blend_rows

    for sheet, field in (("Sheet 1", sheet_rows), ("Blend", other)):
        moved = run_tool(
            tableau_reorder_shelves,
            ReorderShelvesInput,
            filepath=str(path),
            worksheet_name=sheet,
            cols=[field],
        )
        assert moved.startswith("Reordered shelves"), moved
        after = _describe(run_tool, path, sheet)
        assert _value(after, "columns") == field, after


def test_reference_line_id_removes_the_line(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    for formula in ("average", "median"):
        run_tool(
            tableau_add_reference_line,
            AddReferenceLineInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            axis_field="Amount",
            formula=formula,
        )
    before = _value(_describe(run_tool, path, "Sheet 1"), "reference lines")
    second = before.split("; ")[1].split(" ", 1)[0]

    removed = run_tool(
        tableau_remove_reference_line,
        RemoveReferenceLineInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        refline_id=second,
    )

    assert removed.startswith("Removed 1 reference line"), removed
    after = _value(_describe(run_tool, path, "Sheet 1"), "reference lines")
    assert after == before.split("; ")[0], after


def test_image_and_web_zones_show_their_urls(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    for object_type, url in (("image", IMAGE_URL), ("web", WEB_URL)):
        run_tool(
            tableau_add_dashboard_object,
            AddDashboardObjectInput,
            filepath=str(dashboard_workbook),
            dashboard_name="D",
            object_type=object_type,
            url=url,
        )

    reply = _describe(run_tool, dashboard_workbook, "D")

    assert f" image {IMAGE_URL} " in reply, reply
    assert f" web {WEB_URL} " in reply, reply
