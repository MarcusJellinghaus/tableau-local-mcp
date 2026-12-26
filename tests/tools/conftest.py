"""Fixtures shared by the tool tests."""

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest
from sheet_name_clash import CLASH_TWB, WINDOW_ORDERS

from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)


@pytest.fixture
def action_workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """A 26.3 workbook: Sheet 1 to Sheet 3 on dashboard "Dash", Sheet 4 not on it."""
    path = sheet_workbook(["Amount"], ["Region"])
    for name in ("Sheet 2", "Sheet 3", "Sheet 4"):
        params = CreateWorksheetInput.model_validate(
            {
                "filepath": str(path),
                "worksheet_name": name,
                "rows": ["Amount"],
                "cols": ["Region"],
            }
        )
        reply = asyncio.run(tableau_create_worksheet(params))
        assert "Created worksheet" in reply, reply
    dashboard = CreateDashboardInput.model_validate(
        {
            "filepath": str(path),
            "dashboard_name": "Dash",
            "worksheets": [
                {"worksheet_name": name} for name in ("Sheet 1", "Sheet 2", "Sheet 3")
            ],
        }
    )
    reply = asyncio.run(tableau_create_dashboard(dashboard))
    assert not reply.startswith("Error"), reply
    return path


@pytest.fixture
def dashboard_workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """A 26.3 workbook with Sheet 1 placed on dashboard "D"."""
    path = sheet_workbook(["Amount"], ["Region"])
    params = CreateDashboardInput.model_validate(
        {
            "filepath": str(path),
            "dashboard_name": "D",
            "worksheets": [{"worksheet_name": "Sheet 1"}],
        }
    )
    reply = asyncio.run(tableau_create_dashboard(params))
    assert not reply.startswith("Error"), reply
    return path


@pytest.fixture(params=list(WINDOW_ORDERS))
def clash_workbook(
    request: pytest.FixtureRequest, write_twb: Callable[[str], Path]
) -> Path:
    """CLASH_TWB with the two "Sheet 1" windows in either order."""
    windows = WINDOW_ORDERS[request.param]
    return write_twb(CLASH_TWB.replace("{sheet_1_windows}", windows))
