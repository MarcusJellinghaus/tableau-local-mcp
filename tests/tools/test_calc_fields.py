"""Tests for the tools that add and remove calculated fields."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import COPIES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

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

    assert reply.startswith("Successfully added calculated field"), reply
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


def _sales(path: Path) -> etree._Element:
    ds = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find("./datasources/datasource[@name='federated.sales']")
    )
    assert ds is not None
    return ds


def _add(run_tool: RunTool, path: Path, field_name: str) -> str:
    return run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        datasource_name="Sales",
        field_name=field_name,
        formula="[Amount] * 2",
    )


def _remove(run_tool: RunTool, path: Path, field_name: str) -> str:
    return run_tool(
        cf.tableau_remove_calculated_field,
        cf.RemoveCalculatedFieldInput,
        filepath=str(path),
        datasource_name="Sales",
        field_name=field_name,
    )


def test_list_calculated_fields_skips_copies(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(COPIES_TWB)
    reply = run_tool(
        cf.tableau_list_calculated_fields,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
    )

    assert "Profit Ratio" in reply, reply
    assert "Threshold" not in reply, reply
    assert "Goal" not in reply, reply


def test_add_refuses_name_of_column_without_caption(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(COPIES_TWB)

    with pytest.raises(ToolFailure, match="A field named 'Quantity' already exists"):
        _add(run_tool, path, "Quantity")


def test_add_refuses_a_control_character_in_the_formula(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """A regex "\\b" escaped once in JSON arrives as a backspace, which XML can't hold."""
    path = write_twb(_SALES_TWB)

    with pytest.raises(ToolFailure, match=r"\\u0008 at position 20"):
        run_tool(
            cf.tableau_add_calculated_field,
            cf.AddCalculatedFieldInput,
            filepath=str(path),
            field_name="Word",
            formula="REGEXP_MATCH([A], '\b')",
            datatype="boolean",
        )


def test_list_without_calculated_fields_is_a_normal_reply(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_SALES_TWB)
    reply = run_tool(
        cf.tableau_list_calculated_fields, DatasourceSelector, filepath=str(path)
    )

    assert reply == "No calculated fields found in datasource 'Sales'."


def test_own_field_with_the_name_of_a_copy(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    """Goal is only a copy in Sales: it can be added, removed and added again."""
    path = write_twb(COPIES_TWB)

    _add(run_tool, path, "Goal")
    reply = _remove(run_tool, path, "Goal")
    assert reply.startswith("Removed calculated field"), reply
    with pytest.raises(ToolFailure, match="Field 'Goal' not found"):
        _remove(run_tool, path, "Goal")
    _add(run_tool, path, "Goal")

    ds = _sales(path)
    assert (
        ds.find(
            "datasource-dependencies[@datasource='federated.targets']"
            "/column[@caption='Goal']"
        )
        is not None
    )
    assert len(ds.findall("column[@caption='Goal']")) == 1
    assert schema_errors(path) == []


def test_remove_own_field_shadowed_by_connection_column(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(COPIES_TWB)
    reply = _remove(run_tool, path, "Profit Ratio")

    assert reply.startswith("Removed calculated field"), reply
    ds = _sales(path)
    assert ds.find("column[@caption='Profit Ratio']") is None
    assert ds.find("connection//column[@name='Profit Ratio']") is not None


def test_remove_connection_only_column_is_not_a_calculated_field(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(COPIES_TWB)

    with pytest.raises(
        ToolFailure,
        match="^'Segment' is not a calculated field and cannot be removed.$",
    ):
        _remove(run_tool, path, "Segment")


def test_remove_column_without_caption_is_not_a_calculated_field(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(COPIES_TWB)

    with pytest.raises(
        ToolFailure,
        match="^'Quantity' is not a calculated field and cannot be removed.$",
    ):
        _remove(run_tool, path, "Quantity")
