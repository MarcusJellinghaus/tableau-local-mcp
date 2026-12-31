"""Worksheet filter tools: failures raise ToolFailure and leave the workbook as it was."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools import filters_worksheet as fw
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

_TWO_DS_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='First' name='federated.a'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
    <datasource caption='Second' name='federated.b'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasource-dependencies datasource='federated.a' />
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""

_AVAILABLE = re.escape("Available: First (federated.a), Second (federated.b)")


def _cached(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


@pytest.mark.parametrize(
    ("datasource", "match"),
    [
        (
            None,
            rf"^Multiple datasources\. Please specify datasource_name\. {_AVAILABLE}$",
        ),
        ("Nope", rf"^Datasource not found\. {_AVAILABLE}$"),
    ],
    ids=["several_unnamed", "unknown_name"],
)
def test_add_datasource_choice_failure_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    datasource: str | None,
    match: str,
) -> None:
    path = write_twb(_TWO_DS_TWB)
    before = etree.tostring(_parse_workbook(str(path)))
    args: dict[str, Any] = {"field_name": "Region", "values": ["East"]}
    if datasource is not None:
        args["datasource_name"] = datasource

    with pytest.raises(ToolFailure, match=match):
        run_tool(
            fw.tableau_add_worksheet_filter,
            fw.AddWorksheetFilterInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            **args,
        )

    assert _cached(path) == before


def test_add_to_unknown_worksheet_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWO_DS_TWB)

    with pytest.raises(
        ToolFailure, match="^Worksheet 'Nope' not found. Available: Sheet 1$"
    ):
        run_tool(
            fw.tableau_add_worksheet_filter,
            fw.AddWorksheetFilterInput,
            filepath=str(path),
            worksheet_name="Nope",
            field_name="Region",
            values=["East"],
        )


def test_remove_without_any_filter_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWO_DS_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match=r"^No matching filters found\.$"):
        run_tool(
            fw.tableau_remove_worksheet_filter,
            fw.RemoveWorksheetFilterInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            remove_all=True,
        )

    assert _cached(path) == before


@pytest.mark.parametrize(
    ("tool", "model", "extra"),
    [
        (fw.tableau_remove_worksheet_filter, fw.RemoveWorksheetFilterInput, {}),
        (
            fw.tableau_add_relative_date_filter,
            fw.AddRelativeDateFilterInput,
            {
                "field_name": "Order Date",
                "period_type": "months",
                "range_type": "current",
            },
        ),
    ],
    ids=["remove", "relative_date"],
)
def test_unknown_worksheet_is_an_error(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    tool: Callable[..., Any],
    model: type,
    extra: dict[str, Any],
) -> None:
    path = write_twb(_TWO_DS_TWB)

    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Nope' not found\. Available: Sheet 1$"
    ):
        run_tool(tool, model, filepath=str(path), worksheet_name="Nope", **extra)
