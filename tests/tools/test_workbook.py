"""Tests for the tool that summarises a workbook's structure."""

from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp.models_common import ReadWorkbookInput
from tableau_local_mcp.tools import workbook as wb

_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
      <column caption='Top N' datatype='integer' name='[Parameter 1]' param-domain-type='any' role='measure' type='quantitative' value='10'>
        <calculation class='tableau' formula='10' />
      </column>
    </datasource>
    <datasource caption='Sales' name='federated.sales'>
      <connection class='federated' />
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Double' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 2' />
      </column>
      <column caption='Triple' datatype='real' name='[Calculation_2]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 3' />
      </column>
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Sales' name='federated.sales' />
          </datasources>
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _structure(write_twb: Callable[[str], Path], run_tool: Callable[..., str]) -> str:
    path = write_twb(_TWB)
    return run_tool(
        wb.tableau_read_workbook_structure, ReadWorkbookInput, filepath=str(path)
    )


def test_worksheet_datasource_references_are_not_counted(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _structure(write_twb, run_tool)

    assert "## Datasources (2)" in reply, reply


def test_calculated_fields_are_counted_except_for_parameters(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _structure(write_twb, run_tool)

    assert reply.count("Calculated fields:") == 1, reply
    assert "Calculated fields: 2" in reply, reply
