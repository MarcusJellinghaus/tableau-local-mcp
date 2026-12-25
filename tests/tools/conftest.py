"""Fixtures shared by the tool tests."""

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest

from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)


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
