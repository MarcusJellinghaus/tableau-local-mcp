"""Tests for the tool that lists a workbook's filters."""

from collections.abc import Callable
from pathlib import Path

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.tools import filters

_DS = "federated.region_data"

_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
          <datasource-dependencies datasource='{_DS}' />
          <filter class='relative-date' column='[{_DS}].[none:Order Date:qk]' first-period='-2' include-future='true' include-null='false' last-period='0' period-type-v2='month' />
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def test_relative_date_filter_is_listed_with_its_stored_values(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)

    reply = run_tool(
        filters.tableau_list_filters,
        filters.ListFiltersInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
    )

    assert reply.splitlines() == [
        "Sheet 1: none:Order Date:qk (relative-date)",
        "relative date month, periods -2 to 0, include future true",
        "include nulls false",
    ], reply


def test_unknown_worksheet_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)

    with pytest.raises(
        ToolFailure, match="^Worksheet 'Nope' not found. Available: Sheet 1$"
    ):
        run_tool(
            filters.tableau_list_filters,
            filters.ListFiltersInput,
            filepath=str(path),
            worksheet_name="Nope",
        )
