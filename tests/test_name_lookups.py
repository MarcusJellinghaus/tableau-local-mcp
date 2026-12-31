"""Tool lookups by name with nameless worksheets and names containing an apostrophe."""

import asyncio
import re
from pathlib import Path
from typing import Any

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.tools import (
    annotations,
    dashboard_tree,
    dashboards,
    worksheets_create,
    worksheets_manage,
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
            worksheets_manage.tableau_modify_worksheet,
            worksheets_manage.ModifyWorksheetInput,
            {"worksheet_name": "Nope", "mark_type": "Bar"},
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
    params = model(filepath=str(workbook_path), **args)
    not_found = re.escape(f"Worksheet '{missing}' not found.")

    with pytest.raises(ToolFailure, match=f"^{not_found}") as caught:
        asyncio.run(tool(params))
    assert "Available: Sheet 1, O'Brien, ?" in str(caught.value)


@pytest.mark.parametrize(
    "tool, model, args, expected, fails",
    [
        pytest.param(
            annotations.tableau_add_totals,
            annotations.AddTotalsInput,
            {"worksheet_name": "O'Brien", "row_totals": True},
            "Grand totals on 'O'Brien': rows on.",
            False,
            id="totals",
        ),
        pytest.param(
            annotations.tableau_add_totals,
            annotations.AddTotalsInput,
            {"worksheet_name": "Nobody's", "row_totals": True},
            "Worksheet 'Nobody's' not found.",
            True,
            id="totals-unknown",
        ),
        pytest.param(
            dashboard_tree.tableau_modify_dashboard_layout,
            dashboard_tree.ModifyDashboardLayoutInput,
            {
                "dashboard_name": "Bob's View",
                "layout": {
                    "type": "vertical_container",
                    "children": [{"type": "worksheet", "worksheet_name": "Sheet 1"}],
                },
            },
            "Built layout of 'Bob's View'.",
            False,
            id="layout",
        ),
        pytest.param(
            dashboard_tree.tableau_modify_dashboard_layout,
            dashboard_tree.ModifyDashboardLayoutInput,
            {"dashboard_name": "Nobody's", "layout": {"type": "vertical_container"}},
            "Dashboard 'Nobody's' not found.",
            True,
            id="layout-unknown",
        ),
    ],
)
def test_name_with_apostrophe(
    workbook_path: Path,
    tool: Any,
    model: Any,
    args: dict[str, Any],
    expected: str,
    fails: bool,
) -> None:
    params = model(filepath=str(workbook_path), **args)

    if fails:
        with pytest.raises(ToolFailure, match=f"^{re.escape(expected)}"):
            asyncio.run(tool(params))
    else:
        assert asyncio.run(tool(params)).startswith(expected)
