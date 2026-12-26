"""Hidden titles and given texts of the title, dashboard and layout tools."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_tree import (
    BuildLayoutTreeInput,
    tableau_build_layout_tree,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    ModifyDashboardInput,
    tableau_create_dashboard,
    tableau_modify_dashboard,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    DuplicateWorksheetInput,
    tableau_create_worksheet,
    tableau_duplicate_worksheet,
)
from tableau_local_mcp.tools.worksheets_manage import (
    SetWorksheetTitleInput,
    tableau_set_worksheet_title,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _zones(path: Path, dashboard: str) -> list[etree._Element]:
    """All zones in the <zones> of the dashboard, from the cached workbook."""
    dash = next(d for d in _root(path).iter("dashboard") if d.get("name") == dashboard)
    zones = dash.find("zones")
    assert zones is not None
    return list(zones.iter("zone"))


def _sheet_zones(path: Path, dashboard: str, sheet: str) -> list[etree._Element]:
    """The zones of the dashboard showing the sheet itself (no type-v2)."""
    return [
        z
        for z in _zones(path, dashboard)
        if z.get("name") == sheet and z.get("type-v2") is None
    ]


def _hide(path: Path, run_tool: RunTool, sheet: str = "Sheet 1") -> None:
    reply = run_tool(
        tableau_set_worksheet_title,
        SetWorksheetTitleInput,
        filepath=str(path),
        worksheet_name=sheet,
        title_text="",
        hide_title=True,
    )
    assert reply.startswith("✅"), reply


def _place(
    path: Path,
    run_tool: RunTool,
    sheet: str = "Sheet 1",
    dashboard: str = "New",
    layout: str = "vertical",
) -> None:
    reply = run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name=dashboard,
        layout=layout,
        worksheets=[{"worksheet_name": sheet}],
    )
    assert reply.startswith("✅"), reply


@pytest.mark.parametrize("layout", ["vertical", "horizontal", "custom"])
def test_create_dashboard_keeps_a_hidden_title_hidden(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    layout: str,
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _hide(path, run_tool)
    _place(path, run_tool, layout=layout)
    [zone] = _sheet_zones(path, "New", "Sheet 1")
    assert zone.get("show-title") == "false"
    assert schema_errors(path) == []


def test_create_dashboard_leaves_a_shown_title_alone(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _place(path, run_tool)
    [zone] = _sheet_zones(path, "New", "Sheet 1")
    assert zone.get("show-title") is None


def test_modify_dashboard_hides_the_title_of_the_new_zone_only(
    dashboard_workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = dashboard_workbook
    _hide(path, run_tool)
    [existing] = _sheet_zones(path, "D", "Sheet 1")
    del existing.attrib["show-title"]

    reply = run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        add_worksheet="Sheet 1",
    )
    assert reply.startswith("✅"), reply
    new_id = reply.split("(zone ")[1].split(")")[0]
    new = next(z for z in _zones(path, "D") if z.get("id") == new_id)
    assert new.get("show-title") == "false"
    assert existing.get("show-title") is None
    assert schema_errors(path) == []


def test_layout_tree_hides_the_sheet_zone_not_the_filter_card(
    dashboard_workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = dashboard_workbook
    reply = run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        filter_type="categorical",
        mode="all",
    )
    assert reply.startswith("✅"), reply
    _hide(path, run_tool)

    reply = run_tool(
        tableau_build_layout_tree,
        BuildLayoutTreeInput,
        filepath=str(path),
        dashboard_name="D",
        layout_tree={
            "type": "vert",
            "children": [
                {"type": "worksheet", "name": "Sheet 1"},
                {"type": "filter", "worksheet": "Sheet 1", "field": "Region"},
            ],
        },
    )
    assert reply.startswith("Successfully"), reply
    [sheet] = _sheet_zones(path, "D", "Sheet 1")
    [card] = [z for z in _zones(path, "D") if z.get("type-v2") == "filter"]
    assert sheet.get("show-title") == "false"
    assert card.get("show-title") is None
    assert schema_errors(path) == []


def test_a_duplicate_of_a_hidden_sheet_is_placed_hidden(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _hide(path, run_tool)
    reply = run_tool(
        tableau_duplicate_worksheet,
        DuplicateWorksheetInput,
        filepath=str(path),
        source_worksheet="Sheet 1",
        new_name="Copy",
    )
    assert not reply.startswith("Error"), reply
    _place(path, run_tool, sheet="Copy")
    [zone] = _sheet_zones(path, "New", "Copy")
    assert zone.get("show-title") == "false"


def test_a_sheet_name_with_an_apostrophe_is_placed_hidden(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Bob's",
        rows=["Amount"],
        cols=["Region"],
    )
    assert "Created worksheet" in reply, reply
    _hide(path, run_tool, sheet="Bob's")
    _place(path, run_tool, sheet="Bob's")
    [zone] = _sheet_zones(path, "New", "Bob's")
    assert zone.get("show-title") == "false"


def test_a_window_without_cards_does_not_count_as_hidden(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    win = next(
        w
        for w in _root(path).iter("window")
        if w.get("class") == "worksheet" and w.get("name") == "Sheet 1"
    )
    cards = win.find("cards")
    assert cards is not None
    win.remove(cards)
    _place(path, run_tool, dashboard="First")
    [zone] = _sheet_zones(path, "First", "Sheet 1")
    assert zone.get("show-title") is None

    reply = run_tool(
        tableau_set_worksheet_title,
        SetWorksheetTitleInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        title_text="Back",
        hide_title=False,
    )
    assert reply.startswith("✅"), reply
    _place(path, run_tool, dashboard="Second")
    [zone] = _sheet_zones(path, "Second", "Sheet 1")
    assert zone.get("show-title") is None
