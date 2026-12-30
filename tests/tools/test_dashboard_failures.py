"""Dashboard calls that change nothing, lack a selector or miss a dashboard: ToolFailure.

Kept apart from ``test_dashboard_layout.py`` to keep that file under the 600-line limit.
"""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    tableau_add_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_layout import (
    SetDashboardDeviceInput,
    SetDashboardLayoutInput,
    tableau_set_dashboard_layout,
    tableau_set_dashboard_size,
)
from tableau_local_mcp.tools.dashboard_tree import (
    BuildLayoutTreeInput,
    tableau_build_layout_tree,
)
from tableau_local_mcp.tools.dashboards import (
    ModifyDashboardInput,
    RemoveDashboardInput,
    RenameDashboardInput,
    tableau_modify_dashboard,
    tableau_remove_dashboard,
    tableau_rename_dashboard,
)
from tableau_local_mcp.workbook_io import _check_path


def _xml(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def test_set_layout_without_changes_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = _xml(dashboard_workbook)
    with pytest.raises(ToolFailure, match=r"^No layout changes specified\.$"):
        run_tool(
            tableau_set_dashboard_layout,
            SetDashboardLayoutInput,
            filepath=str(dashboard_workbook),
            dashboard_name="D",
            zone_name="Sheet 1",
        )
    assert _xml(dashboard_workbook) == before


@pytest.mark.parametrize(
    "selector",
    [{"zone_id": "2", "zone_name": "Sheet 1"}, {}],
    ids=["id_and_name", "neither"],
)
def test_set_layout_needs_exactly_one_selector(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    selector: dict[str, str],
) -> None:
    before = _xml(dashboard_workbook)
    with pytest.raises(ToolFailure, match=r"^Give either zone_id or zone_name\.$"):
        run_tool(
            tableau_set_dashboard_layout,
            SetDashboardLayoutInput,
            filepath=str(dashboard_workbook),
            dashboard_name="D",
            x=500,
            **selector,
        )
    assert _xml(dashboard_workbook) == before


@pytest.mark.parametrize(
    "fields",
    [
        pytest.param({"item_type": "blank"}, id="object"),
        pytest.param(
            {
                "item_type": "filter",
                "worksheet_name": "Sheet 1",
                "field_name": "Region",
            },
            id="filter",
        ),
        pytest.param({"item_type": "vertical_container"}, id="container"),
        pytest.param(
            {"item_type": "worksheet", "worksheet_name": "Sheet 1"}, id="worksheet"
        ),
    ],
)
def test_add_item_to_a_missing_dashboard_lists_the_dashboards(
    dashboard_workbook: Path, run_tool: Callable[..., str], fields: dict[str, Any]
) -> None:
    before = _xml(dashboard_workbook)
    with pytest.raises(
        ToolFailure, match=r"^Dashboard 'Nope' not found\. Available: D$"
    ):
        run_tool(
            tableau_add_dashboard_item,
            AddDashboardItemInput,
            filepath=str(dashboard_workbook),
            dashboard_name="Nope",
            **fields,
        )
    assert _xml(dashboard_workbook) == before


MISSING_DASHBOARD: list[Any] = [
    pytest.param(
        tableau_set_dashboard_layout,
        SetDashboardLayoutInput,
        {"dashboard_name": "Nope", "zone_id": "2", "x": 0},
        id="set_layout",
    ),
    pytest.param(
        tableau_set_dashboard_size,
        SetDashboardDeviceInput,
        {"dashboard_name": "Nope"},
        id="set_size",
    ),
    pytest.param(
        tableau_build_layout_tree,
        BuildLayoutTreeInput,
        {"dashboard_name": "Nope", "layout_tree": {}},
        id="build_layout_tree",
    ),
    pytest.param(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        {"dashboard_name": "Nope", "title": "T"},
        id="modify",
    ),
    pytest.param(
        tableau_rename_dashboard,
        RenameDashboardInput,
        {"old_name": "Nope", "new_name": "X"},
        id="rename",
    ),
    pytest.param(
        tableau_remove_dashboard,
        RemoveDashboardInput,
        {"dashboard_name": "Nope"},
        id="remove",
    ),
]


@pytest.mark.parametrize(("tool", "model", "fields"), MISSING_DASHBOARD)
def test_missing_dashboard_is_an_error(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    tool: Any,
    model: type[BaseModel],
    fields: dict[str, Any],
) -> None:
    before = _xml(dashboard_workbook)
    message = "Dashboard 'Nope' not found."
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        run_tool(tool, model, filepath=str(dashboard_workbook), **fields)
    assert _xml(dashboard_workbook) == before
