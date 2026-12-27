"""Container sizes Tableau respects, as the dashboard tools write them."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.checks.findings import problems
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]

_EVEN = ("distribute-evenly", None, None)
_NONE = (None, None, None)


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _zones(path: Path, dashboard: str = "C") -> list[etree._Element]:
    zones = _root(path).find(f"./dashboards/dashboard[@name='{dashboard}']/zones")
    assert zones is not None
    return list(zones.iter("zone"))


def _sizing(zone: etree._Element) -> tuple[str | None, ...]:
    return tuple(zone.get(k) for k in ("layout-strategy-id", "is-fixed", "fixed-size"))


def _kinds(zones: list[etree._Element]) -> list[str | None]:
    return [z.get("param") or z.get("type-v2") or z.get("name") for z in zones]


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


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path], run_tool: RunTool) -> Path:
    """A 26.3 workbook with Sheet 1 and Sheet 2, on no dashboard yet."""
    path = sheet_workbook(["Amount"], ["Region"])
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        rows=["Amount"],
        cols=["Region"],
    )
    return path


def _create(
    path: Path, run_tool: RunTool, layout: str, sheets: list[str], show_title: bool
) -> str:
    return run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="C",
        worksheets=[{"worksheet_name": s} for s in sheets],
        layout=layout,
        show_title=show_title,
    )


def test_vertical_with_title_puts_the_sheets_in_an_even_column(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    reply = _create(workbook, run_tool, "vertical", ["Sheet 1", "Sheet 2"], True)
    basic, column, title, inner, one, two = _zones(workbook)
    assert _kinds([basic, column, title, inner, one, two]) == [
        "layout-basic",
        "vert",
        "title",
        "vert",
        "Sheet 1",
        "Sheet 2",
    ]
    assert _sizing(column) == _sizing(title) == _NONE
    assert _sizing(inner) == _EVEN
    assert _sizing(one) == _sizing(two) == _NONE
    # the title keeps its height; the column below it fills the rest
    assert int(title.get("h", "")) + int(inner.get("h", "")) == 100000
    assert inner.get("y") == title.get("h")
    assert abs(int(one.get("h", "")) - int(two.get("h", ""))) <= 1
    assert _zoom(workbook, "Sheet 1") == _zoom(workbook, "Sheet 2") == "fit-height"
    assert "Zone 5 holds zones 6–7 one above the other, shared evenly." in reply
    assert "Fit on this dashboard: 'Sheet 1' Fit Height, 'Sheet 2' Fit Height." in (
        reply
    )
    _clean(workbook, schema_errors)


def test_vertical_with_title_and_one_sheet_lets_the_sheet_fill_the_rest(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, "vertical", ["Sheet 1"], True)
    basic, column, title, one = _zones(workbook)
    assert _kinds([basic, column, title, one]) == [
        "layout-basic",
        "vert",
        "title",
        "Sheet 1",
    ]
    assert _sizing(column) == _sizing(title) == _sizing(one) == _NONE
    assert _zoom(workbook, "Sheet 1") == "fit-height"
    _clean(workbook, schema_errors)


def test_horizontal_with_title_puts_the_sheets_in_an_even_row(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], True)
    basic, column, title, row, one, two = _zones(workbook)
    assert _kinds([basic, column, title, row, one, two]) == [
        "layout-basic",
        "vert",
        "title",
        "horz",
        "Sheet 1",
        "Sheet 2",
    ]
    assert _sizing(column) == _sizing(title) == _NONE
    assert _sizing(row) == _EVEN
    assert (one.get("w"), two.get("w")) == ("50000", "50000")
    assert one.get("h") == two.get("h") == row.get("h")
    assert _zoom(workbook, "Sheet 1") == _zoom(workbook, "Sheet 2") == "fit-height"
    _clean(workbook, schema_errors)


@pytest.mark.parametrize(
    ("layout", "flow", "share"),
    [("vertical", "vert", "h"), ("horizontal", "horz", "w")],
)
def test_without_title_the_sheets_share_an_even_container(
    workbook: Path,
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    layout: str,
    flow: str,
    share: str,
) -> None:
    reply = _create(workbook, run_tool, layout, ["Sheet 1", "Sheet 2"], False)
    basic, container, one, two = _zones(workbook)
    assert _kinds([basic, container]) == ["layout-basic", flow]
    assert _sizing(container) == _EVEN
    assert _sizing(one) == _sizing(two) == _NONE
    assert (one.get(share), two.get(share)) == ("50000", "50000")
    assert _zoom(workbook, "Sheet 1") is None
    assert "Fit on this dashboard" not in reply
    _clean(workbook, schema_errors)
