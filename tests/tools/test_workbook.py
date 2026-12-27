"""Tests for the tools in tools/workbook.py."""

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel
from schema_cases.schema_case import COPIES_TWB

from tableau_local_mcp.checks.package import package_changes
from tableau_local_mcp.checks.run import check_file
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import calc_fields, formatting
from tableau_local_mcp.tools import workbook as wb
from tableau_local_mcp.workbook_io import _parse_workbook

_SAMPLE = Path(__file__).parents[1] / "sample_workbooks" / "basic" / "demo.twbx"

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

# Every secret or user folder in it holds the text "marker"; no reply may show it.
_SECRET_CONNECTION = (
    "<connection class='federated'><named-connections>"
    "<named-connection caption='Orders' name='textscan.1'>"
    "<connection class='textscan' username='marker' password='marker' "
    "token='marker' oauth-config-id='marker' odbc-connect-string-extras='marker' "
    "one-time-sql='marker' directory='marker' schema='marker' warehouse='marker' "
    "filename='C:\\Users\\marker\\a.csv' />"
    "</named-connection></named-connections></connection>"
)


def test_edit_and_save_under_an_upper_case_extension(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    """`.TWBX` passes the input models and the type check, and is saved as a zip."""
    path = tmp_path / "UPPER.TWBX"
    original = tmp_path / "original.twbx"
    shutil.copy(_SAMPLE, path)
    shutil.copy(_SAMPLE, original)

    run_tool(
        calc_fields.tableau_add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        filepath="UPPER.TWBX",
        field_name="Double",
        formula="[Amount] * 2",
    )
    reply = run_tool(
        wb.tableau_save_workbook, wb.SaveWorkbookInput, filepath="UPPER.TWBX"
    )

    assert reply.startswith("Workbook saved"), reply
    assert check_file(path) == []
    assert package_changes(path, original) == []


def _amount_details(run_tool: Callable[..., str], path: Path) -> str:
    reply = run_tool(
        wb.tableau_list_fields,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
        name="Amount",
    )
    return next(line for line in reply.splitlines() if line.startswith("Amount:"))


def test_list_fields_shows_the_format_written_by_format_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    run_tool(
        formatting.tableau_format_field,
        formatting.FormatFieldInput,
        filepath=str(path),
        datasource_name="Sales",
        field_name="Amount",
        format_string="$#,##0",
    )

    details = _amount_details(run_tool, path)

    assert details.endswith(', format "$#,##0"'), details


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

    details = _amount_details(run_tool, path)

    assert details.endswith(", format 0.0%"), details


def test_list_fields_skips_copies_and_keeps_connection_columns(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(COPIES_TWB)

    reply = run_tool(
        wb.tableau_list_fields,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
    )

    assert reply.splitlines() == [
        "Sales: 8 fields",
        "measures, real (3): Amount, Units, Profit Ratio [Profit Ratio]",
        "dimensions, string (2): Region, Segment",
        "dimensions, date (1): Order Date",
        "calculated measures, real (1): Profit Ratio [Calculation_1]",
        "measures, integer (1): Quantity",
    ], reply
    assert "Threshold" not in reply, reply
    assert "Goal" not in reply, reply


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

    with pytest.raises(ToolFailure, match="several connections: Orders, excel.2"):
        run_tool(
            wb.tableau_modify_connection,
            wb.ModifyConnectionInput,
            filepath=str(path),
            datasource_name="Sales",
            filename="c.csv",
        )

    assert etree.tostring(_parse_workbook(str(path))) == before


def test_modify_connection_refusal_hides_secret_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    federated = (
        "<connection class='federated'><named-connections>"
        "<named-connection caption='Server=h;Pwd=marker' name='textscan.1'>"
        "<connection class='textscan' filename='a.csv' /></named-connection>"
        "<named-connection name='excel.2'>"
        "<connection class='excel-direct' filename='b.xlsx' /></named-connection>"
        "</named-connections></connection>"
    )
    twb = _TWB.replace("<connection class='federated' />", federated)
    assert federated in twb
    path = write_twb(twb)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(
        ToolFailure, match="several connections: textscan.1, excel.2"
    ) as failure:
        run_tool(
            wb.tableau_modify_connection,
            wb.ModifyConnectionInput,
            filepath=str(path),
            datasource_name="Sales",
            filename="c.csv",
        )

    assert "marker" not in str(failure.value), failure.value
    assert etree.tostring(_parse_workbook(str(path))) == before


def test_modify_connection_without_changes_is_a_failure(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match="No changes specified"):
        run_tool(
            wb.tableau_modify_connection,
            wb.ModifyConnectionInput,
            filepath=str(path),
            datasource_name="Sales",
        )

    assert etree.tostring(_parse_workbook(str(path))) == before


@pytest.mark.parametrize(
    ("tool", "model", "fields"),
    [
        (wb.tableau_list_fields, DatasourceSelector, {}),
        (wb.tableau_modify_connection, wb.ModifyConnectionInput, {"server": "s"}),
        (
            wb.tableau_set_datasource_caption,
            wb.SetDatasourceCaptionInput,
            {"new_caption": "X"},
        ),
    ],
)
def test_unknown_datasource_is_a_failure(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    tool: Callable[..., Any],
    model: type[BaseModel],
    fields: dict[str, str],
) -> None:
    path = write_twb(_TWB)

    with pytest.raises(ToolFailure, match="'Nope' not found"):
        run_tool(tool, model, filepath=str(path), datasource_name="Nope", **fields)


def _modify(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    connection: str,
    **changes: str,
) -> str:
    twb = _TWB.replace("<connection class='federated' />", connection)
    assert connection in twb
    path = write_twb(twb)
    return run_tool(
        wb.tableau_modify_connection,
        wb.ModifyConnectionInput,
        filepath=str(path),
        datasource_name="Sales",
        **changes,
    )


def test_modify_connection_reply_hides_user_name_and_folders(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _modify(
        write_twb,
        run_tool,
        _SECRET_CONNECTION,
        username="marker2",
        filename="D:\\marker2\\b.csv",
    )

    assert reply == (
        "Modified connection of 'Sales': username changed, filename 'a.csv' → 'b.csv'."
    ), reply
    assert "marker" not in reply, reply


def test_modify_connection_path_that_cuts_to_nothing_is_only_named(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    connection = "<connection class='textscan' filename='C:\\Users\\folder\\' />"

    reply = _modify(write_twb, run_tool, connection, filename="b.csv")

    assert reply == "Modified connection of 'Sales': filename changed.", reply


def test_modify_connection_empty_old_value_is_not_set(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    connection = "<connection class='postgres' server='db' port='' />"

    reply = _modify(write_twb, run_tool, connection, port="5432")

    assert reply == "Modified connection of 'Sales': port (not set) → '5432'.", reply


def test_modify_connection_reply_hides_embedded_secrets(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    connection = (
        "<connection class='postgres' server='postgresql://u:oldmarker@olddb' />"
    )
    twb = _TWB.replace("<connection class='federated' />", connection)
    assert connection in twb
    path = write_twb(twb)

    reply = run_tool(
        wb.tableau_modify_connection,
        wb.ModifyConnectionInput,
        filepath=str(path),
        datasource_name="Sales",
        server="postgresql://u:marker@host",
    )

    assert reply == "Modified connection of 'Sales': server 'olddb' → 'host'.", reply
    assert "marker" not in reply, reply
    saved = _parse_workbook(str(path)).find(".//datasource[@name='federated.sales']")
    assert saved is not None
    conn = saved.find("connection")
    assert conn is not None
    assert conn.get("server") == "postgresql://u:marker@host"
