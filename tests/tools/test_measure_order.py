"""Tests for the order of measure_filter in tableau_create_worksheet."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]

_DS = "[federated.r]."
_AMOUNT = f"{_DS}[sum:Amount:qk]"
_NET = f"{_DS}[sum:Calculation_1:qk]"
_MEASURE_NAMES = f"{_DS}[:Measure Names]"
_MANIFEST = "document-format-change-manifest"

_OLD_SORT = (
    "<sort class='alphabetic' column='[federated.r].[none:Region:nk]'"
    " direction='ASC' />"
)

_WORKBOOK = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <datasources>
    <datasource caption='Shop' inline='true' name='federated.r' version='18.1'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Net Amount' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 0.9' />
      </column>
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Shop' name='federated.r' />
          </datasources>
          <datasource-dependencies datasource='federated.r' />
          OLD_SORT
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


def _write(write_twb: Callable[[str], Path], old_sort: str = "") -> Path:
    return write_twb(_WORKBOOK.replace("OLD_SORT", old_sort))


def _create(run_tool: RunTool, path: Path, measures: list[str]) -> str:
    return run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Grid",
        rows=["Region"],
        measure_filter=measures,
    )


def _root(path: Path) -> etree._Element:
    return _parse_workbook(str(path)).getroot()


def _view(path: Path) -> etree._Element:
    view = _root(path).find("worksheets/worksheet[@name='Grid']/table/view")
    assert view is not None
    return view


def _members(path: Path) -> list[str]:
    return [
        str(g.get("member"))
        for g in _view(path).findall("filter/groupfilter/groupfilter")
    ]


def _buckets(path: Path) -> list[str]:
    return [str(b.text) for b in _view(path).findall("manual-sort/dictionary/bucket")]


def test_members_and_buckets_keep_the_given_order(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _write(write_twb)
    reply = _create(run_tool, path, ["Net Amount", "Amount"])

    assert reply == "Created worksheet 'Grid'."
    assert _members(path) == [f'"{_NET}"', f'"{_AMOUNT}"']
    assert _buckets(path) == [f'"{_NET}"', f'"{_AMOUNT}"']
    view = _view(path)
    filt = view.find(f"filter[@column='{_MEASURE_NAMES}']")
    assert filt is not None
    sort = filt.getnext()
    assert sort is not None
    assert sort.tag == "manual-sort"
    assert sort.get("column") == _MEASURE_NAMES
    assert sort.get("direction") == "ASC"
    manifest = _root(path).find(_MANIFEST)
    assert manifest is not None
    assert [child.tag for child in manifest] == ["SortTagCleanup"]


@pytest.mark.parametrize(
    "measures", [["Amount", "Amount"], ["Amount", "sum:Amount:qk"]]
)
def test_duplicates_are_written_once(
    write_twb: Callable[[str], Path], run_tool: RunTool, measures: list[str]
) -> None:
    path = _write(write_twb)
    _create(run_tool, path, measures)

    assert _members(path) == [f'"{_AMOUNT}"']
    assert _buckets(path) == [f'"{_AMOUNT}"']


def test_dimension_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _write(write_twb)
    before = etree.tostring(_root(path))

    with pytest.raises(
        ToolFailure, match="^'Region' is a dimension; measure_filter takes measures.$"
    ):
        _create(run_tool, path, ["Amount", "Region"])

    assert etree.tostring(_root(path)) == before


def test_old_sorts_in_the_workbook_are_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """Tableau opens one sort format per workbook, so the new sort can't join old ones."""
    path = _write(write_twb, _OLD_SORT)
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure) as excinfo:
        _create(run_tool, path, ["Amount"])

    assert str(excinfo.value) == (
        "This workbook already has sorts in the old format, and Tableau opens only"
        " one format per workbook.\n"
        "Old sorts on sheets 'Sheet 1': remove them with tableau_remove_sort and remove_all=true first."
    )
    assert etree.tostring(_root(path)) == before
