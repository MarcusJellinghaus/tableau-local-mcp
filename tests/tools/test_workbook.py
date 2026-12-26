"""Tests for the tool that summarises a workbook's structure."""

from collections.abc import Callable
from pathlib import Path

from lxml import etree

from tableau_local_mcp.models_common import DatasourceSelector, ReadWorkbookInput
from tableau_local_mcp.tools import formatting
from tableau_local_mcp.tools import workbook as wb
from tableau_local_mcp.workbook_io import _parse_workbook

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


def _amount_row(reply: str) -> str:
    return next(line for line in reply.splitlines() if "| Amount |" in line)


def test_list_fields_shows_the_format_written_by_format_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(
        formatting.tableau_format_field,
        formatting.FormatFieldInput,
        filepath=str(path),
        datasource_name="Sales",
        field_name="Amount",
        format_string="$#,##0",
    )
    assert not reply.startswith("Error"), reply

    reply = run_tool(
        wb.tableau_list_fields,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
    )

    assert _amount_row(reply).endswith("| `$#,##0` |"), reply


def test_list_fields_reads_the_format_child_of_older_workbooks(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    old_column = (
        "<column caption='Amount' datatype='real' name='[Amount]' role='measure' "
        "type='quantitative'><format attr='format-string' value='0.0%' /></column>"
    )
    twb = _TWB.replace(
        "<column caption='Amount' datatype='real' name='[Amount]' role='measure' "
        "type='quantitative' />",
        old_column,
    )
    assert old_column in twb
    path = write_twb(twb)

    reply = run_tool(
        wb.tableau_list_fields,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
    )

    assert _amount_row(reply).endswith("| `0.0%` |"), reply


def test_modify_connection_refuses_several_named_connections(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    federated = (
        "<connection class='federated'><named-connections>"
        "<named-connection caption='Orders' name='textscan.1'>"
        "<connection class='textscan' filename='a.csv' /></named-connection>"
        "<named-connection name='excel.2'>"
        "<connection class='excel-direct' filename='b.xlsx' /></named-connection>"
        "</named-connections></connection>"
    )
    twb = _TWB.replace("<connection class='federated' />", federated)
    assert federated in twb
    path = write_twb(twb)
    before = etree.tostring(_parse_workbook(str(path)))

    reply = run_tool(
        wb.tableau_modify_connection,
        wb.ModifyConnectionInput,
        filepath=str(path),
        datasource_name="Sales",
        filename="c.csv",
    )

    assert reply.startswith("Error"), reply
    assert "Orders, excel.2" in reply, reply
    assert etree.tostring(_parse_workbook(str(path))) == before
