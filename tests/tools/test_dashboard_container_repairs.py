"""Removing a zone or worksheet repairs the container sizes Tableau respects."""

import copy
from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import dashboard_sizing, state
from tableau_local_mcp.checks.findings import problems
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.dashboard_items import (
    RemoveDashboardItemInput,
    tableau_remove_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_layout import (
    SetDashboardLayoutInput,
    tableau_set_dashboard_layout,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.tools.worksheets_manage import (
    RemoveWorksheetInput,
    tableau_remove_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]

_NONE = (None, None, None)


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _zones(path: Path, dashboard: str = "C") -> list[etree._Element]:
    zones = _root(path).find(f"./dashboards/dashboard[@name='{dashboard}']/zones")
    assert zones is not None
    return list(zones.iter("zone"))


def _sizing(zone: etree._Element) -> tuple[str | None, ...]:
    return tuple(zone.get(k) for k in ("layout-strategy-id", "is-fixed", "fixed-size"))


def _zoom(path: Path, sheet: str, dashboard: str = "C") -> str | None:
    vp = _root(path).find(
        f"./windows/window[@class='dashboard'][@name='{dashboard}']"
        f"/viewpoints/viewpoint[@name='{sheet}']"
    )
    assert vp is not None
    zoom = vp.find("zoom")
    return None if zoom is None else zoom.get("type")


def _clean(path: Path, schema_errors: SchemaErrors) -> None:
    assert schema_errors(path) == []
    assert problems(check_root(_root(path))) == []


def _add_sheet(path: Path, run_tool: RunTool, name: str) -> None:
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name=name,
        rows=["Amount"],
        cols=["Region"],
    )


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path], run_tool: RunTool) -> Path:
    """A 26.3 workbook with Sheet 1 and Sheet 2, on no dashboard yet."""
    path = sheet_workbook(["Amount"], ["Region"])
    _add_sheet(path, run_tool, "Sheet 2")
    return path


def _create(path: Path, run_tool: RunTool, sheets: list[str]) -> None:
    run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="C",
        worksheets=[{"worksheet_name": s} for s in sheets],
        layout="horizontal",
        show_title=False,
    )


def _set_layout(path: Path, run_tool: RunTool, sheet: str, w: int) -> None:
    run_tool(
        tableau_set_dashboard_layout,
        SetDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="C",
        zone_name=sheet,
        w=w,
    )


def test_removing_the_free_zone_lets_the_fixed_sheet_fill_the_row(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, ["Sheet 1", "Sheet 2"])
    _set_layout(workbook, run_tool, "Sheet 1", w=25000)
    two = _zones(workbook)[3]
    reply = run_tool(
        tableau_remove_dashboard_item,
        RemoveDashboardItemInput,
        filepath=str(workbook),
        dashboard_name="C",
        item_id=two.get("id"),
    )
    _, row, one = _zones(workbook)
    assert _sizing(row) == _sizing(one) == _NONE
    assert _zoom(workbook, "Sheet 1") == "fit-width"
    assert reply == (
        f"Removed item {two.get('id')} from 'C'."
        " Fit on dashboard 'C': 'Sheet 1' Fit Width."
    )
    _clean(workbook, schema_errors)


def test_removing_a_fixed_zone_repairs_nothing(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, ["Sheet 1", "Sheet 2"])
    _set_layout(workbook, run_tool, "Sheet 1", w=25000)
    one = _zones(workbook)[2]
    run_tool(
        tableau_remove_dashboard_item,
        RemoveDashboardItemInput,
        filepath=str(workbook),
        dashboard_name="C",
        item_id=one.get("id"),
    )
    _, row, two = _zones(workbook)
    assert _sizing(row) == _sizing(two) == _NONE
    assert _zoom(workbook, "Sheet 2") == "fit-width"
    _clean(workbook, schema_errors)


def test_removing_a_worksheet_repairs_each_container_once_also_on_the_phone(
    workbook: Path,
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _add_sheet(workbook, run_tool, "Sheet 3")
    _create(workbook, run_tool, ["Sheet 1", "Sheet 2", "Sheet 3"])
    _set_layout(workbook, run_tool, "Sheet 1", w=20000)
    db = _root(workbook).find("./dashboards/dashboard[@name='C']")
    assert db is not None
    _, row, _, _, three = _zones(workbook)
    twice = copy.deepcopy(three)
    twice.set("id", "99")
    row.append(twice)
    phone = db.find("./devicelayouts/devicelayout[@name='Phone']")
    zones = db.find("zones")
    assert phone is not None and zones is not None
    phone.append(copy.deepcopy(zones))
    repaired: list[etree._Element] = []
    repair = dashboard_sizing._repair_container

    def counted(container: etree._Element) -> str:
        repaired.append(container)
        return repair(container)

    monkeypatch.setattr(dashboard_sizing, "_repair_container", counted)
    reply = run_tool(
        tableau_remove_worksheet,
        RemoveWorksheetInput,
        filepath=str(workbook),
        worksheet_name="Sheet 3",
    )
    # The phone's repair finds the fit already set: the reply names it once
    assert reply.endswith(" Fit on dashboard 'C': 'Sheet 2' Fit Width.")
    assert reply.count("Fit on dashboard") == 1
    assert [z.get("param") for z in repaired] == ["horz", "horz"]
    assert repaired[0].getparent() is not repaired[1].getparent()
    db = _root(workbook).find("./dashboards/dashboard[@name='C']")
    assert db is not None
    rows = [z for z in db.iter("zone") if z.get("param") == "horz"]
    assert len(rows) == 2
    for row in rows:
        one, two = row.findall("zone")
        assert _sizing(one) == (None, "true", "240")
        assert _sizing(two) == _NONE
    assert _zoom(workbook, "Sheet 2") == "fit-width"
    _clean(workbook, schema_errors)


def test_removing_a_worksheet_names_each_repaired_dashboard(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    for board in ("C", "D"):
        run_tool(
            tableau_create_dashboard,
            CreateDashboardInput,
            filepath=str(workbook),
            dashboard_name=board,
            worksheets=[{"worksheet_name": "Sheet 1"}, {"worksheet_name": "Sheet 2"}],
            layout="horizontal",
            show_title=False,
        )
        run_tool(
            tableau_set_dashboard_layout,
            SetDashboardLayoutInput,
            filepath=str(workbook),
            dashboard_name=board,
            zone_name="Sheet 1",
            w=25000,
        )
    reply = run_tool(
        tableau_remove_worksheet,
        RemoveWorksheetInput,
        filepath=str(workbook),
        worksheet_name="Sheet 2",
    )
    # The same sheet gets the same fit on both: each dashboard's note survives
    assert "Fit on dashboard 'C': 'Sheet 1' Fit Width." in reply
    assert "Fit on dashboard 'D': 'Sheet 1' Fit Width." in reply
    for board in ("C", "D"):
        assert _zoom(workbook, "Sheet 1", board) == "fit-width"
        _, row, one = _zones(workbook, board)
        assert _sizing(row) == _sizing(one) == _NONE
    _clean(workbook, schema_errors)
