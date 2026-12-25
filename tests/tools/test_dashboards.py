"""tableau_rename_dashboard: a name another dashboard already has is refused."""

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    RenameDashboardInput,
    tableau_create_dashboard,
    tableau_rename_dashboard,
)
from tableau_local_mcp.workbook_io import _check_path


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 placed on two dashboards, A and B."""
    path = sheet_workbook(["Amount"], ["Region"])
    for name in ("A", "B"):
        params = CreateDashboardInput.model_validate(
            {
                "filepath": str(path),
                "dashboard_name": name,
                "worksheets": [{"worksheet_name": "Sheet 1"}],
            }
        )
        reply = asyncio.run(tableau_create_dashboard(params))
        assert not reply.startswith("Error")
    return path


def _rename(path: Path, old_name: str, new_name: str) -> str:
    params = RenameDashboardInput(
        filepath=str(path), old_name=old_name, new_name=new_name
    )
    reply: str = asyncio.run(tableau_rename_dashboard(params))
    return reply


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _names(path: Path) -> list[str | None]:
    return [db.get("name") for db in _root(path).findall(".//dashboard")]


def test_name_of_other_dashboard_is_refused(workbook: Path) -> None:
    before = etree.tostring(_root(workbook))
    reply = _rename(workbook, "A", "b")
    assert reply == "Error: A dashboard named 'b' already exists."
    assert _names(workbook) == ["A", "B"]
    assert etree.tostring(_root(workbook)) == before


def test_own_name_is_allowed(workbook: Path) -> None:
    reply = _rename(workbook, "A", "A")
    assert reply.startswith("✅ Renamed dashboard **A** → **A**")
    assert _names(workbook) == ["A", "B"]
