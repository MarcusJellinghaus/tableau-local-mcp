"""Tests for the tools that add and remove calculated fields."""

from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp import state
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.workbook_io import _check_path

_SALES_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <layout dim-ordering='alphabetic' />
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""


def test_calculated_field_goes_after_last_column_before_layout(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_SALES_TWB)
    reply = run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Double",
        formula="[Amount] * 2",
    )

    assert not reply.startswith("Error"), reply
    ds = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find("./datasources/datasource")
    )
    assert ds is not None
    assert [(child.tag, child.get("caption")) for child in ds] == [
        ("column", "Amount"),
        ("column", "Double"),
        ("layout", None),
    ]
