"""tableau_create_combo_chart: the dual-axis rows shelf and the checks of marks and colours."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    tableau_create_combo_chart,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

_ARGS: dict[str, Any] = {
    "worksheet_name": "Combo",
    "dimensions": ["Order Date"],
    "measure_1": "Amount",
    "measure_2": "Profit Ratio",
}


def _tree(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def test_rows_hold_both_measures_on_a_dual_axis(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_create_combo_chart, CreateComboChartInput, filepath=str(path), **_ARGS
    )
    assert not reply.startswith("Error"), reply

    rows = _tree(path).find(".//worksheet[@name='Combo']/table/rows")
    assert rows is not None
    assert rows.text == (
        "([federated.sales].[sum:Amount:qk] + [federated.sales].[usr:Calculation_1:qk])"
    )


@pytest.mark.parametrize(
    "bad",
    [{"measure_2_mark": "Sparkline"}, {"measure_1_color": "red"}],
    ids=["unknown_mark", "color_name"],
)
def test_invalid_mark_or_color_is_an_error_and_adds_no_sheet(
    write_twb: Callable[[str], Path], run_tool: RunTool, bad: dict[str, str]
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_create_combo_chart,
        CreateComboChartInput,
        filepath=str(path),
        **{**_ARGS, **bad},
    )

    assert reply.startswith("Error"), reply
    assert _tree(path).find(".//worksheet[@name='Combo']") is None
