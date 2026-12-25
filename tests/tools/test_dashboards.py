"""Dashboard tools: schema-valid placement of <dashboards>, removal and renaming."""

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    RemoveDashboardInput,
    RenameDashboardInput,
    tableau_create_dashboard,
    tableau_remove_dashboard,
    tableau_rename_dashboard,
)
from tableau_local_mcp.workbook_io import _check_path


def _create(path: Path, name: str) -> None:
    params = CreateDashboardInput.model_validate(
        {
            "filepath": str(path),
            "dashboard_name": name,
            "worksheets": [{"worksheet_name": "Sheet 1"}],
        }
    )
    reply = asyncio.run(tableau_create_dashboard(params))
    assert not reply.startswith("Error"), reply


def _remove(path: Path, name: str) -> str:
    params = RemoveDashboardInput(filepath=str(path), dashboard_name=name)
    reply: str = asyncio.run(tableau_remove_dashboard(params))
    return reply


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 placed on two dashboards, A and B."""
    path = sheet_workbook(["Amount"], ["Region"])
    for name in ("A", "B"):
        _create(path, name)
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


def test_new_dashboards_element_comes_before_windows(
    sheet_workbook: Callable[..., Path], schema_errors: Callable[[Path], list[str]]
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _create(path, "D")
    tags = [child.tag for child in _root(path)]
    assert tags[tags.index("dashboards") + 1] == "windows"
    assert schema_errors(path) == []


def test_removing_last_dashboard_removes_dashboards_element(
    sheet_workbook: Callable[..., Path], schema_errors: Callable[[Path], list[str]]
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _create(path, "D")
    assert _remove(path, "D").startswith("✅")
    assert _root(path).find("dashboards") is None
    assert schema_errors(path) == []


def test_removing_one_of_two_dashboards_keeps_dashboards_element(
    workbook: Path,
) -> None:
    assert _remove(workbook, "A").startswith("✅")
    assert _root(workbook).find("dashboards") is not None
    assert _names(workbook) == ["B"]
