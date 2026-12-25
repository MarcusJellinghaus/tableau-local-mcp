"""Tool lookups by name with nameless worksheets and names containing an apostrophe."""

import asyncio
from pathlib import Path
from typing import Any

import pytest

from tableau_local_mcp.tools import (
    annotations,
    dashboard_layout,
    dashboards,
    worksheets_create,
    worksheets_manage,
    worksheets_modify,
)

WORKBOOK = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'><table /></worksheet>
    <worksheet name="O'Brien"><table /></worksheet>
    <worksheet />
  </worksheets>
  <dashboards>
    <dashboard name="Bob's View" />
  </dashboards>
</workbook>
"""


@pytest.fixture
def workbook_path(tmp_path: Path) -> Path:
    """tmp_path / "names.twb" holding WORKBOOK."""
    path = tmp_path / "names.twb"
    path.write_text(WORKBOOK, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "tool, model, args, missing",
    [
        pytest.param(
            worksheets_create.tableau_duplicate_worksheet,
            worksheets_create.DuplicateWorksheetInput,
            {"source_worksheet": "Nope", "new_name": "Copy"},
            "Nope",
            id="duplicate",
        ),
        pytest.param(
            worksheets_modify.tableau_modify_worksheet,
            worksheets_modify.ModifyWorksheetInput,
            {"worksheet_name": "Nope"},
            "Nope",
            id="modify",
        ),
        pytest.param(
            worksheets_manage.tableau_remove_worksheet,
            worksheets_manage.RemoveWorksheetInput,
            {"worksheet_name": "Nope"},
            "Nope",
            id="remove",
        ),
        pytest.param(
            dashboards.tableau_create_dashboard,
            dashboards.CreateDashboardInput,
            {"dashboard_name": "New", "worksheets": [{"worksheet_name": "Nope"}]},
            "Nope",
            id="dashboard",
        ),
        pytest.param(
            dashboards.tableau_create_dashboard,
            dashboards.CreateDashboardInput,
            {"dashboard_name": "New", "worksheets": [{"worksheet_name": "?"}]},
            "?",
            id="dashboard-question-mark",
        ),
    ],
)
def test_not_found_lists_nameless_worksheet(
    workbook_path: Path, tool: Any, model: Any, args: dict[str, Any], missing: str
) -> None:
    result = asyncio.run(tool(model(filepath=str(workbook_path), **args)))
    assert result.startswith(f"Error: Worksheet '{missing}' not found.")
    assert "Available: Sheet 1, O'Brien, ?" in result


@pytest.mark.parametrize(
    "tool, model, args, expected",
    [
        pytest.param(
            annotations.tableau_add_totals,
            annotations.AddTotalsInput,
            {"worksheet_name": "O'Brien", "row_totals": True},
            "Successfully added Grand Totals to 'O'Brien'.",
            id="totals",
        ),
        pytest.param(
            annotations.tableau_add_totals,
            annotations.AddTotalsInput,
            {"worksheet_name": "Nobody's"},
            "Error: Worksheet 'Nobody's' not found.",
            id="totals-unknown",
        ),
        pytest.param(
            dashboard_layout.tableau_build_layout_tree,
            dashboard_layout.BuildLayoutTreeInput,
            {
                "dashboard_name": "Bob's View",
                "layout_tree": {
                    "type": "vert",
                    "children": [{"type": "worksheet", "name": "Sheet 1"}],
                },
            },
            "Successfully built layout tree for dashboard 'Bob's View'.",
            id="layout",
        ),
        pytest.param(
            dashboard_layout.tableau_build_layout_tree,
            dashboard_layout.BuildLayoutTreeInput,
            {"dashboard_name": "Nobody's", "layout_tree": {"type": "vert"}},
            "Error: Dashboard 'Nobody's' not found.",
            id="layout-unknown",
        ),
    ],
)
def test_name_with_apostrophe(
    workbook_path: Path, tool: Any, model: Any, args: dict[str, Any], expected: str
) -> None:
    result = asyncio.run(tool(model(filepath=str(workbook_path), **args)))
    assert result.startswith(expected)
