"""Tests for apply_to of tableau_add_worksheet_filter: single rows or the total per mark."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]

_DS = "[federated.r]."
_ROWS = f"{_DS}[none:Amount:qk]"
_TOTAL = f"{_DS}[sum:Amount:qk]"

_WORKBOOK = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <datasources>
    <datasource caption='Shop' inline='true' name='federated.r' version='18.1'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Quantity' datatype='integer' name='[Quantity]' role='dimension' type='quantitative' />
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
      <column caption='Net Amount' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 0.9' />
      </column>
      <column caption='Profit Ratio' datatype='real' name='[Calculation_2]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Amount]) / 2' />
      </column>
      <column caption='Rank' datatype='integer' name='[Calculation_3]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='INDEX()' />
      </column>
      <column caption='Label' datatype='string' name='[Calculation_4]' role='measure' type='nominal'>
        <calculation class='tableau' formula='[Region] + &quot;!&quot;' />
      </column>
      <column caption='Area' datatype='string' name='[Region (group)]' role='dimension' type='nominal'>
        <calculation class='categorical-bin' column='[Region]' new-bin='true'>
          <bin default-name='false' value='&quot;East&quot;'><value>&quot;East&quot;</value></bin>
        </calculation>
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


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    """The workbook with one empty sheet."""
    return write_twb(_WORKBOOK)


def _add(run_tool: RunTool, path: Path, field: str, **fields: object) -> str:
    args: dict[str, object] = {
        "filepath": str(path),
        "worksheet_name": "Sheet 1",
        "field_name": field,
        "filter_type": "quantitative",
        "mode": "min",
        "min_value": "500",
    }
    args.update(fields)
    return run_tool(tableau_add_worksheet_filter, AddWorksheetFilterInput, **args)


def _view(path: Path) -> etree._Element:
    view = _parse_workbook(str(path)).getroot().find(".//worksheet/table/view")
    assert view is not None
    return view


def _filters(path: Path) -> list[str]:
    return [f.get("column", "") for f in _view(path).findall("filter")]


def test_rows_filters_single_rows(run_tool: RunTool, path: Path) -> None:
    reply = _add(run_tool, path, "Amount", apply_to="rows")
    assert _filters(path) == [_ROWS]
    instance = _view(path).find(
        "datasource-dependencies/column-instance[@name='[none:Amount:qk]']"
    )
    assert instance is not None
    assert instance.get("derivation") == "None"
    assert reply == "Added filter none:Amount:qk on 'Sheet 1'. It filters single rows."


def test_rows_is_case_insensitive(run_tool: RunTool, path: Path) -> None:
    _add(run_tool, path, "Amount", apply_to="ROWS")
    assert _filters(path) == [_ROWS]


def test_default_filters_the_total(run_tool: RunTool, path: Path) -> None:
    reply = _add(run_tool, path, "Amount")
    assert _filters(path) == [_TOTAL]
    assert reply == (
        "Added filter sum:Amount:qk on 'Sheet 1'. It filters the total per mark."
    )


def test_none_prefix_without_apply_to_filters_rows(
    run_tool: RunTool, path: Path
) -> None:
    reply = _add(run_tool, path, "none:Amount:qk")
    assert _filters(path) == [_ROWS]
    assert "It filters single rows." in reply


@pytest.mark.parametrize(
    ("field", "fields", "message"),
    [
        ("Profit Ratio", {}, "'Profit Ratio' is already aggregated"),
        ("Rank", {}, "'Rank' is already aggregated"),
        ("Label", {}, "'Label' is not a number"),
        ("sum:Amount:qk", {}, "'sum:Amount:qk' has a prefix"),
        ("none:Amount:qk", {}, "none:<field>:qk alone already filters single rows"),
        (
            "Region",
            {"filter_type": "categorical", "mode": "include", "min_value": None},
            "not used by categorical filters",
        ),
    ],
)
def test_rows_refused(
    run_tool: RunTool,
    path: Path,
    field: str,
    fields: dict[str, object],
    message: str,
) -> None:
    with pytest.raises(ToolFailure, match=message):
        _add(run_tool, path, field, apply_to="rows", **fields)
    assert _filters(path) == []


def test_unknown_apply_to_refused(run_tool: RunTool, path: Path) -> None:
    with pytest.raises(
        ToolFailure, match="Unknown apply_to 'marks'. Use 'total' or 'rows'."
    ):
        _add(run_tool, path, "Amount", apply_to="marks")
    assert _filters(path) == []


@pytest.mark.parametrize("field", ["Order Date", "Quantity", "Area"])
def test_rows_on_a_dimension_changes_nothing(
    run_tool: RunTool, tmp_path: Path, field: str
) -> None:
    plain_path, rows_path = tmp_path / "plain.twb", tmp_path / "rows.twb"
    plain_path.write_text(_WORKBOOK, encoding="utf-8")
    rows_path.write_text(_WORKBOOK, encoding="utf-8")
    plain = _add(run_tool, plain_path, field)
    reply = _add(run_tool, rows_path, field, apply_to="rows")
    assert _filters(rows_path) == _filters(plain_path)
    assert reply == plain
    assert "It filters" not in reply


def test_total_on_aggregated_calculation(run_tool: RunTool, path: Path) -> None:
    reply = _add(run_tool, path, "Profit Ratio")
    assert _filters(path) == [f"{_DS}[usr:Calculation_2:qk]"]
    assert "It filters the total per mark." in reply
    assert "stays" not in reply


def test_row_filter_after_total_filter(run_tool: RunTool, path: Path) -> None:
    _add(run_tool, path, "Amount")
    reply = _add(run_tool, path, "Amount", apply_to="rows")
    assert _filters(path) == [_TOTAL, _ROWS]
    assert reply == (
        "Added filter none:Amount:qk on 'Sheet 1'. It filters single rows. "
        "The filter sum:Amount:qk on the total stays."
    )


def test_total_filter_after_row_filter(run_tool: RunTool, path: Path) -> None:
    _add(run_tool, path, "Amount", apply_to="rows")
    reply = _add(run_tool, path, "Amount")
    assert _filters(path) == [_ROWS, _TOTAL]
    assert reply == (
        "Added filter sum:Amount:qk on 'Sheet 1'. It filters the total per mark. "
        "The filter none:Amount:qk on single rows stays."
    )


def test_rows_on_row_level_calculation(run_tool: RunTool, path: Path) -> None:
    reply = _add(run_tool, path, "Net Amount", apply_to="rows")
    assert _filters(path) == [f"{_DS}[none:Calculation_1:qk]"]
    assert reply == (
        "Added filter none:Calculation_1:qk on 'Sheet 1'. It filters single rows."
    )
