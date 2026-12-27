"""Prepared workbooks of the describe tests, built in tmp_path through the server's tools.

Nothing here is committed: every workbook is a copy of the dummy-data sample.
"""

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from llm_test_setups import SAMPLE, _edit

from tableau_local_mcp.tools.actions import AddActionInput, tableau_add_action
from tableau_local_mcp.tools.dashboard_layout import (
    AddDashboardFilterInput,
    AddDashboardObjectInput,
    tableau_add_dashboard_filter,
    tableau_add_dashboard_object,
)
from tableau_local_mcp.tools.dashboard_tree import (
    BuildLayoutTreeInput,
    tableau_build_layout_tree,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)

RunTool = Callable[..., str]

# The nested layout of the prepared dashboard: two sheets side by side above a text,
# below the room left for the title zone
LAYOUT_TREE: dict[str, Any] = {
    "type": "vert",
    "y": 10000,
    "h": 90000,
    "children": [
        {
            "type": "horz",
            "children": [
                {"type": "worksheet", "name": "Regions"},
                {"type": "worksheet", "name": "Products"},
            ],
        },
        {"type": "text", "text": "Preliminary numbers"},
    ],
}


def copy_sample(tmp_path: Path) -> Path:
    """Copy the sample .twbx into tmp_path as a 26.3 workbook.

    Returns:
        The path of the copy.
    """
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    _edit(path, ("version='18.1'", "version='26.3'"))
    return path


def _ok(reply: str, start: str) -> None:
    assert reply.startswith(start), reply


def build_dashboard_sample(tmp_path: Path, run_tool: RunTool) -> Path:
    """Build dashboard "Overview" with nested containers, a filter card and a filter action.

    Worksheets "Regions" (Region × Amount, bars, colour Product, filter Region) and
    "Products" (Product × Amount) sit side by side above a text zone, below the
    title "Sales 2025"; a filter card for Region of Regions is added, and a click on
    Regions filters Products.

    Returns:
        The path of the prepared workbook, in memory only.
    """
    path = copy_sample(tmp_path)
    filepath = str(path)
    _ok(
        run_tool(
            tableau_create_worksheet,
            CreateWorksheetInput,
            filepath=filepath,
            worksheet_name="Regions",
            rows=["Region"],
            cols=["Amount"],
            mark_type="Bar",
            color="Product",
        ),
        "Created worksheet",
    )
    _ok(
        run_tool(
            tableau_create_worksheet,
            CreateWorksheetInput,
            filepath=filepath,
            worksheet_name="Products",
            rows=["Product"],
            cols=["Amount"],
        ),
        "Created worksheet",
    )
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=filepath,
        worksheet_name="Regions",
        field_name="Region",
        mode="all",
    )
    _ok(
        run_tool(
            tableau_create_dashboard,
            CreateDashboardInput,
            filepath=filepath,
            dashboard_name="Overview",
            width=1000,
            height=800,
            title="Sales 2025",
            worksheets=[{"worksheet_name": "Regions"}, {"worksheet_name": "Products"}],
        ),
        "Created dashboard",
    )
    run_tool(
        tableau_build_layout_tree,
        BuildLayoutTreeInput,
        filepath=filepath,
        dashboard_name="Overview",
        layout_tree=LAYOUT_TREE,
    )
    _ok(
        run_tool(
            tableau_add_dashboard_object,
            AddDashboardObjectInput,
            filepath=filepath,
            dashboard_name="Overview",
            object_type="title",
            text_content="Sales 2025",
        ),
        "Added title zone",
    )
    run_tool(
        tableau_add_dashboard_filter,
        AddDashboardFilterInput,
        filepath=filepath,
        dashboard_name="Overview",
        worksheet_name="Regions",
        field_name="Region",
        x=80000,
        y=10000,
        w=20000,
        h=20000,
    )
    run_tool(
        tableau_add_action,
        AddActionInput,
        filepath=filepath,
        dashboard_name="Overview",
        action_name="Filter Products",
        action_type="filter",
        source_worksheets=["Regions"],
        target_worksheets=["Products"],
    )
    return path
