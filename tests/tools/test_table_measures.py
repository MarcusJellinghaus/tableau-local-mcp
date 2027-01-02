"""Tests for measure_values in modify_shelves: the measures of a table."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError

from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    modify_shelves,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    create_worksheet,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]

_DS = "[federated.r]."
_AMOUNT = f"{_DS}[sum:Amount:qk]"
_NET = f"{_DS}[sum:Calculation_1:qk]"
_PROFIT = f"{_DS}[sum:Profit:qk]"
_MEASURE_NAMES = f"{_DS}[:Measure Names]"
_USER_NS = "{http://www.tableausoftware.com/xml/user}"

_PLAN = """
    <datasource caption='Plan' inline='true' name='federated.p' version='18.1'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Target' datatype='string' name='[Target]' role='dimension' type='nominal' />
      <column caption='Budget' datatype='real' name='[Budget]' role='measure' type='quantitative' />
      <column caption='Cost' datatype='real' name='[Cost]' role='measure' type='quantitative' />
      <column caption='Profit' datatype='real' name='[Profit]' role='measure' type='quantitative' />
      <column caption='Units' datatype='real' name='[Units]' role='measure' type='quantitative' />
      <column caption='Week' datatype='real' name='[Week]' role='measure' type='quantitative' />
    </datasource>"""

_WORKBOOK = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <datasources>
    <datasource caption='Shop' inline='true' name='federated.r' version='18.1'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Profit' datatype='real' name='[Profit]' role='measure' type='quantitative' />
      <column caption='Secret' datatype='real' hidden='true' name='[Secret]' role='measure' type='quantitative' />
      <column caption='Net Amount' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 0.9' />
      </column>
    </datasource>PLAN
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Shop' name='federated.r' />
          </datasources>
          <datasource-dependencies datasource='federated.r' />
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane><view><breakdown value='auto' /></view><mark class='Automatic' /></pane>
        </panes>
        <rows />
        <cols />
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _grid(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    measures: list[str],
    plan: bool = False,
) -> Path:
    """Write the workbook and create the table 'Grid' with measure_values."""
    path = write_twb(_WORKBOOK.replace("PLAN", _PLAN if plan else ""))
    run_tool(
        create_worksheet,
        CreateWorksheetInput,
        file_path=str(path),
        worksheet_name="Grid",
        rows=["Region"],
        measure_values=measures,
        data_source_name="Shop",
    )
    return path


def _modify(run_tool: RunTool, path: Path, **fields: object) -> str:
    return run_tool(
        modify_shelves,
        ModifyShelvesInput,
        file_path=str(path),
        worksheet_name="Grid",
        **fields,
    )


def _root(path: Path) -> etree._Element:
    return _parse_workbook(str(path)).getroot()


def _view(path: Path) -> etree._Element:
    view = _root(path).find("worksheets/worksheet[@name='Grid']/table/view")
    assert view is not None
    return view


def _filter(path: Path) -> etree._Element:
    filt = _view(path).find(f"filter[@column='{_MEASURE_NAMES}']")
    assert filt is not None
    return filt


def _members(path: Path) -> list[str]:
    return [
        str(g.get("member"))
        for g in _filter(path).iter("groupfilter")
        if g.get("function") == "member"
    ]


def _buckets(path: Path) -> list[str]:
    return [str(b.text) for b in _view(path).findall("manual-sort/dictionary/bucket")]


def _quoted(*refs: str) -> list[str]:
    return [f'"{ref}"' for ref in refs]


def test_new_list_replaces_members_and_sort(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _grid(write_twb, run_tool, ["Amount", "Profit"])
    filt = _filter(path)
    filt.set("filter-group", "2")
    slices = etree.SubElement(_view(path), "slices")
    etree.SubElement(slices, "column").text = _MEASURE_NAMES

    reply = _modify(run_tool, path, measure_values=["Net Amount", "Amount"])

    assert reply == (
        "Modified shelves of 'Grid'. Measures added: SUM(Net Amount)."
        " Removed: SUM(Profit)."
    )
    assert _members(path) == _quoted(_NET, _AMOUNT)
    assert _buckets(path) == _quoted(_NET, _AMOUNT)
    view = _view(path)
    assert len(view.findall("manual-sort")) == 1
    sort = _filter(path).getnext()
    assert sort is not None
    assert sort.tag == "manual-sort"
    assert sort.get("column") == _MEASURE_NAMES
    filt = _filter(path)
    assert filt.get("filter-group") == "2"
    assert filt.get("class") == "categorical"
    union = filt.find("groupfilter")
    assert union is not None
    assert union.get("function") == "union"
    assert union.get(f"{_USER_NS}op") == "manual"
    assert view.findtext("slices/column") == _MEASURE_NAMES


def test_only_removed_measures_are_named(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _grid(write_twb, run_tool, ["Amount", "Profit"])

    reply = _modify(run_tool, path, measure_values=["Amount"])

    assert reply == "Modified shelves of 'Grid'. Removed: SUM(Profit)."
    assert _members(path) == _quoted(_AMOUNT)


def test_order_only_is_named(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _grid(write_twb, run_tool, ["Amount", "Net Amount"])

    reply = _modify(run_tool, path, measure_values=["Net Amount", "Amount"])

    assert reply == (
        "Modified shelves of 'Grid'. Only the order of the measures changed:"
        " SUM(Net Amount), SUM(Amount)."
    )
    assert _buckets(path) == _quoted(_NET, _AMOUNT)


def test_same_list_is_unchanged(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _grid(write_twb, run_tool, ["Amount", "Net Amount"])
    before = etree.tostring(_root(path))

    reply = _modify(run_tool, path, measure_values=["Amount", "Net Amount"])

    assert reply == "No change: the shelves of 'Grid' already look like this."
    assert etree.tostring(_root(path)) == before
    assert _members(path) == _quoted(_AMOUNT, _NET)
    assert _buckets(path) == _quoted(_AMOUNT, _NET)


@pytest.mark.parametrize(
    ("measures", "note"),
    [
        (["Amount", "Net Amount"], "The measures are unchanged."),
        (
            ["Net Amount", "Amount"],
            "Only the order of the measures changed: SUM(Net Amount), SUM(Amount).",
        ),
    ],
)
def test_without_manual_sort_the_old_order_is_alphabetical(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    measures: list[str],
    note: str,
) -> None:
    """Without a manual sort Tableau shows the measures alphabetically, not as listed."""
    path = _grid(write_twb, run_tool, ["Net Amount", "Amount"])
    view = _view(path)
    for sort in view.findall("manual-sort"):
        view.remove(sort)

    reply = _modify(run_tool, path, measure_values=measures)

    assert reply == f"Modified shelves of 'Grid'. {note}"


@pytest.mark.parametrize(
    ("measures", "note"),
    [
        (["Net Amount", "Amount"], "The measures are unchanged."),
        (
            ["Amount", "Net Amount"],
            "Only the order of the measures changed: SUM(Amount), SUM(Net Amount).",
        ),
    ],
)
def test_manual_sort_sets_the_old_order(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    measures: list[str],
    note: str,
) -> None:
    """The buckets of the manual sort, not the filter's members, give the old order."""
    path = _grid(write_twb, run_tool, ["Amount", "Net Amount"])
    buckets = _view(path).findall("manual-sort/dictionary/bucket")
    buckets[0].text, buckets[1].text = buckets[1].text, buckets[0].text

    reply = _modify(run_tool, path, measure_values=measures)

    assert reply == f"Modified shelves of 'Grid'. {note}"


def test_new_measure_gets_its_dependencies(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _grid(write_twb, run_tool, ["Amount"])

    _modify(run_tool, path, measure_values=["Amount", "Profit"])

    deps = _view(path).find("datasource-dependencies[@datasource='federated.r']")
    assert deps is not None
    assert deps.find("column[@name='[Profit]']") is not None
    instance = deps.find("column-instance[@name='[sum:Profit:qk]']")
    assert instance is not None
    assert instance.get("derivation") == "Sum"


def test_except_form_is_replaced(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _grid(write_twb, run_tool, ["Amount"])
    filt = _filter(path)
    for child in list(filt):
        filt.remove(child)
    except_gf = etree.SubElement(filt, "groupfilter", function="except")
    etree.SubElement(
        except_gf, "groupfilter", function="level-members", level="[:Measure Names]"
    )
    etree.SubElement(
        except_gf,
        "groupfilter",
        function="member",
        level="[:Measure Names]",
        member=f'"{_PROFIT}"',
    )

    reply = _modify(run_tool, path, measure_values=["Amount", "Net Amount"])

    assert reply == (
        "Modified shelves of 'Grid'. Measures now: SUM(Amount), SUM(Net Amount)."
    )
    filt = _filter(path)
    assert [g.get("function") for g in filt] == ["union"]
    assert _members(path) == _quoted(_AMOUNT, _NET)


def test_duplicates_are_written_once(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _grid(write_twb, run_tool, ["Amount"])

    _modify(
        run_tool, path, measure_values=["Profit", "sum:Profit:qk", "Amount", "Profit"]
    )

    assert _members(path) == _quoted(_PROFIT, _AMOUNT)
    assert _buckets(path) == _quoted(_PROFIT, _AMOUNT)


@pytest.mark.parametrize(
    ("measures", "message"),
    [
        ([], "measure_values needs at least one measure."),
        (
            ["Amount", "Region"],
            "'Region' is a dimension; measure_values takes measures.",
        ),
        (
            ["Amount", "Nope"],
            "Field 'Nope' not found in datasource. list_fields shows the names.",
        ),
        (
            ["Secret"],
            "'Secret' is hidden, and a sheet can't use a hidden field. Unhide it"
            " first with modify_field (hidden=false).",
        ),
    ],
)
def test_refused_list_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    measures: list[str],
    message: str,
) -> None:
    path = _grid(write_twb, run_tool, ["Amount"])
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure) as caught:
        _modify(run_tool, path, columns=[], measure_values=measures)

    assert str(caught.value) == message
    assert etree.tostring(_root(path)) == before


def test_sheet_without_measure_names_filter_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _grid(write_twb, run_tool, ["Amount"])
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure) as caught:
        run_tool(
            modify_shelves,
            ModifyShelvesInput,
            file_path=str(path),
            worksheet_name="Sheet 1",
            measure_values=["Amount"],
        )

    assert str(caught.value) == (
        "'Sheet 1' has no Measure Names filter. Build the sheet with"
        " create_worksheet and measure_values."
    )
    assert etree.tostring(_root(path)) == before


def _grid_with_plan(write_twb: Callable[[str], Path], run_tool: RunTool) -> Path:
    """The table 'Grid' of Shop, with a field of Plan, the larger datasource, on Rows."""
    path = _grid(write_twb, run_tool, ["Amount"], plan=True)
    _modify(run_tool, path, add_rows=["Target"], data_source_name="Plan")
    return path


@pytest.mark.parametrize("given", [None, "Shop", "federated.r"])
def test_members_come_from_the_filter_datasource(
    write_twb: Callable[[str], Path], run_tool: RunTool, given: str | None
) -> None:
    path = _grid_with_plan(write_twb, run_tool)

    _modify(
        run_tool,
        path,
        measure_values=["Profit", "Amount"],
        **({"data_source_name": given} if given else {}),
    )

    assert _members(path) == _quoted(_PROFIT, _AMOUNT)
    assert _buckets(path) == _quoted(_PROFIT, _AMOUNT)


def test_other_datasource_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _grid_with_plan(write_twb, run_tool)
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure) as caught:
        _modify(run_tool, path, measure_values=["Profit"], data_source_name="Plan")

    assert str(caught.value) == (
        "measure_values uses datasource 'Shop' of the Measure Names filter, not 'Plan'."
    )
    assert etree.tostring(_root(path)) == before


@pytest.mark.parametrize("name", ["measure_filter", "measure_filters"])
def test_unknown_input_is_refused(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValidationError, match=name):
        ModifyShelvesInput.model_validate(
            {
                "file_path": str(tmp_path / "wb.twb"),
                "worksheet_name": "Grid",
                name: ["Amount"],
            }
        )
