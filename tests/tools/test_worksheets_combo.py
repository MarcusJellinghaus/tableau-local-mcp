"""tableau_create_combo_chart: the dual-axis rows shelf and the checks of marks and colours."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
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
    assert reply.startswith("Successfully created combo chart"), reply

    rows = _tree(path).find(".//worksheet[@name='Combo']/table/rows")
    assert rows is not None
    assert rows.text == (
        "([federated.sales].[sum:Amount:qk] + [federated.sales].[usr:Calculation_1:qk])"
    )


@pytest.mark.parametrize(
    ("bad", "match"),
    [
        ({"measure_2_mark": "Sparkline"}, "^Invalid mark type 'Sparkline'"),
        ({"measure_1_color": "red"}, "red"),
    ],
    ids=["unknown_mark", "color_name"],
)
def test_invalid_mark_or_color_is_an_error_and_adds_no_sheet(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    bad: dict[str, str],
    match: str,
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(ToolFailure, match=match):
        run_tool(
            tableau_create_combo_chart,
            CreateComboChartInput,
            filepath=str(path),
            **{**_ARGS, **bad},
        )

    assert _tree(path).find(".//worksheet[@name='Combo']") is None


@pytest.mark.parametrize(
    ("bad", "match"),
    [
        ({"dimensions": ["Nope"]}, "^Dimension field 'Nope' could not be resolved"),
        ({"measure_1": "Nope"}, "^Measure 'Nope' could not be resolved"),
        ({"measure_2": "Nope"}, "^Measure 'Nope' could not be resolved"),
    ],
    ids=["dimension", "measure_1", "measure_2"],
)
def test_unknown_field_is_an_error_and_adds_no_sheet(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    bad: dict[str, Any],
    match: str,
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(ToolFailure, match=match):
        run_tool(
            tableau_create_combo_chart,
            CreateComboChartInput,
            filepath=str(path),
            **{**_ARGS, **bad},
        )

    assert _tree(path).find(".//worksheet[@name='Combo']") is None
