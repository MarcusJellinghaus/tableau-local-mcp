"""A range size takes each bound, minimum and maximum, with width and height or not at all.

Half a bound (a width without its height, or the reverse) makes Tableau fail to show the
dashboard, so the tool refuses it before the workbook changes.
"""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_layout import (
    SetDashboardDeviceInput,
    tableau_set_dashboard_size,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
MIN = {"min_width": 800, "min_height": 600}
MAX = {"max_width": 1600, "max_height": 1200}


def _xml(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def _size(path: Path) -> dict[str, str]:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    size = root.find("./dashboards/dashboard[@name='D']/size")
    assert size is not None
    return {str(key): str(value) for key, value in size.attrib.items()}


def _resize(path: Path, run_tool: RunTool, **bounds: int) -> str:
    return run_tool(
        tableau_set_dashboard_size,
        SetDashboardDeviceInput,
        filepath=str(path),
        dashboard_name="D",
        size_type="range",
        **bounds,
    )


@pytest.mark.parametrize(
    ("bounds", "pair", "missing"),
    [
        ({"min_width": 800}, "min", "min_height"),
        ({"max_width": 1600}, "max", "max_height"),
        ({"min_width": 800, "max_width": 1600}, "min", "min_height"),
        ({"min_width": 800, "max_height": 1200}, "min", "min_height"),
        ({**MIN, "max_width": 1600}, "max", "max_height"),
        ({"min_height": 600}, "min", "min_width"),
        ({"max_height": 1200}, "max", "max_width"),
    ],
    ids=[
        "min_width",
        "max_width",
        "both_widths",
        "min_width_max_height",
        "min_pair_max_width",
        "min_height",
        "max_height",
    ],
)
def test_half_a_bound_is_refused(
    dashboard_workbook: Path,
    run_tool: RunTool,
    bounds: dict[str, int],
    pair: str,
    missing: str,
) -> None:
    before = _xml(dashboard_workbook)

    message = (
        f"range needs {pair}_width and {pair}_height together; {missing} is missing."
    )
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        _resize(dashboard_workbook, run_tool, **bounds)

    assert _xml(dashboard_workbook) == before


@pytest.mark.parametrize(
    ("bounds", "written"),
    [
        (MIN, {"minwidth": "800", "minheight": "600"}),
        (MAX, {"maxwidth": "1600", "maxheight": "1200"}),
        (
            {**MIN, **MAX},
            {
                "minwidth": "800",
                "minheight": "600",
                "maxwidth": "1600",
                "maxheight": "1200",
            },
        ),
    ],
    ids=["min_pair", "max_pair", "all_four"],
)
def test_complete_bounds_are_written(
    dashboard_workbook: Path,
    run_tool: RunTool,
    bounds: dict[str, int],
    written: dict[str, str],
) -> None:
    _resize(dashboard_workbook, run_tool, **bounds)

    assert _size(dashboard_workbook) == {"sizing-mode": "range", **written}
