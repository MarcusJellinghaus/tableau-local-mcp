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
from tableau_local_mcp.tools.dashboard_item_modify import (
    ModifyDashboardItemInput,
    modify_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    add_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_layout import (
    ModifyDashboardLayoutInput,
    modify_dashboard_layout,
)
from tableau_local_mcp.tools.dashboards import (
    ModifyDashboardInput,
    RemoveDashboardInput,
    modify_dashboard,
    remove_dashboard,
)
from tableau_local_mcp.workbook_io import _check_path


def _xml(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def test_modify_item_without_changes_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = _xml(dashboard_workbook)
    message = (
        r"^No changes specified\. Give x, y, w, h, text, url, font_size, font_color"
        r" or background_color\.$"
    )
    with pytest.raises(ToolFailure, match=message):
        run_tool(
            modify_dashboard_item,
            ModifyDashboardItemInput,
            file_path=str(dashboard_workbook),
            dashboard_name="D",
            item_name="Sheet 1",
        )
    assert _xml(dashboard_workbook) == before


@pytest.mark.parametrize(
    "selector",
    [{"item_id": "2", "item_name": "Sheet 1"}, {}],
    ids=["id_and_name", "neither"],
)
def test_modify_item_needs_exactly_one_selector(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    selector: dict[str, str],
) -> None:
    before = _xml(dashboard_workbook)
    with pytest.raises(ToolFailure, match=r"^Give either item_id or item_name\.$"):
        run_tool(
            modify_dashboard_item,
            ModifyDashboardItemInput,
            file_path=str(dashboard_workbook),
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
            add_dashboard_item,
            AddDashboardItemInput,
            file_path=str(dashboard_workbook),
            dashboard_name="Nope",
            **fields,
        )
    assert _xml(dashboard_workbook) == before


MISSING_DASHBOARD: list[Any] = [
    pytest.param(
        modify_dashboard,
        ModifyDashboardInput,
        {"dashboard_name": "Nope", "width": 800},
        id="size",
    ),
    pytest.param(
        modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        {"dashboard_name": "Nope", "layout": {}},
        id="modify_dashboard_layout",
    ),
    pytest.param(
        modify_dashboard,
        ModifyDashboardInput,
        {"dashboard_name": "Nope", "title": "T"},
        id="title",
    ),
    pytest.param(
        modify_dashboard,
        ModifyDashboardInput,
        {"dashboard_name": "Nope", "new_name": "X"},
        id="rename",
    ),
    pytest.param(
        remove_dashboard,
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
    # modify_dashboard also lists the dashboards that exist
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}"):
        run_tool(tool, model, file_path=str(dashboard_workbook), **fields)
    assert _xml(dashboard_workbook) == before
