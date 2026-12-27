"""Container sizes Tableau respects, as the dashboard tools write them."""

import copy
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import dashboard_sizing, state
from tableau_local_mcp.checks.findings import problems
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.dashboard_layout import (
    SetDashboardDeviceInput,
    SetDashboardLayoutInput,
    tableau_set_dashboard_layout,
    tableau_set_dashboard_size,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    ModifyDashboardInput,
    tableau_create_dashboard,
    tableau_modify_dashboard,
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


def _set_layout(path: Path, run_tool: RunTool, sheet: str, **box: int) -> str:
    return run_tool(
        tableau_set_dashboard_layout,
        SetDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="C",
        zone_name=sheet,
        **box,
    )


def _box(zone: etree._Element) -> tuple[str | None, ...]:
    return tuple(zone.get(k) for k in ("x", "y", "w", "h"))


def _xml(path: Path) -> bytes:
    return etree.tostring(_root(path))


def _add_sheet(path: Path, run_tool: RunTool, name: str) -> None:
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name=name,
        rows=["Amount"],
        cols=["Region"],
    )


def test_width_in_an_even_row_fixes_the_child_and_frees_the_other(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    reply = _set_layout(workbook, run_tool, "Sheet 1", w=25000)
    _, row, one, two = _zones(workbook)
    assert _sizing(row) == _NONE
    assert _sizing(one) == (None, "true", "300")
    assert _sizing(two) == _NONE
    assert _box(one) == ("0", "0", "25000", "100000")
    assert _box(two) == ("25000", "0", "75000", "100000")
    assert _zoom(workbook, "Sheet 2") == "fit-width"
    assert _zoom(workbook, "Sheet 1") is None
    assert reply == (
        "Changed zone 4 on 'C'. Fit on this dashboard: 'Sheet 2' Fit Width."
    )
    _clean(workbook, schema_errors)


def test_three_children_keep_the_last_other_sheet_free(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _add_sheet(workbook, run_tool, "Sheet 3")
    sheets = ["Sheet 1", "Sheet 2", "Sheet 3"]
    _create(workbook, run_tool, "horizontal", sheets, False)
    _set_layout(workbook, run_tool, "Sheet 1", w=20000)
    _, row, one, two, three = _zones(workbook)
    assert _sizing(row) == _NONE
    assert _sizing(one) == (None, "true", "240")
    assert _sizing(two) == (None, "true", "480")
    assert _sizing(three) == _NONE
    assert [z.get("w") for z in (one, two, three)] == ["20000", "40000", "40000"]
    assert _zoom(workbook, "Sheet 3") == "fit-width"
    assert _zoom(workbook, "Sheet 2") is None
    _clean(workbook, schema_errors)


def test_legacy_container_is_treated_as_even(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    _, row, one, two = _zones(workbook)
    # as tableau_add_dashboard_container writes it, with is-fixed='false' children
    del row.attrib["layout-strategy-id"]
    for zone in (row, one, two):
        zone.set("is-fixed", "false")
    _set_layout(workbook, run_tool, "Sheet 2", w=25000)
    _, row, one, two = _zones(workbook)
    assert row.get("layout-strategy-id") is None
    assert _sizing(one) == _NONE
    assert _sizing(two) == (None, "true", "300")
    assert one.get("w") == "75000"
    assert _zoom(workbook, "Sheet 1") == "fit-width"
    _clean(workbook, schema_errors)


def test_fixed_siblings_keep_their_pixels(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _add_sheet(workbook, run_tool, "Sheet 3")
    sheets = ["Sheet 1", "Sheet 2", "Sheet 3"]
    _create(workbook, run_tool, "horizontal", sheets, False)
    _set_layout(workbook, run_tool, "Sheet 1", w=20000)
    reply = _set_layout(workbook, run_tool, "Sheet 3", w=10000)
    _, _, one, two, three = _zones(workbook)
    assert _sizing(one) == (None, "true", "240")
    assert _sizing(two) == (None, "true", "480")
    assert _sizing(three) == (None, "true", "120")
    assert [z.get("w") for z in (one, two, three)] == ["20000", "40000", "10000"]
    assert "360 px of the container's 1200 px stay empty." in reply
    _clean(workbook, schema_errors)


def test_only_free_child_is_fixed_and_the_rest_stays_empty(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, "vertical", ["Sheet 1"], True)
    reply = _set_layout(workbook, run_tool, "Sheet 1", h=50000)
    _, column, title, one = _zones(workbook)
    assert _sizing(column) == _sizing(title) == _NONE
    assert _sizing(one) == (None, "true", "450")
    assert one.get("h") == "50000"
    assert "450 px of the container's 900 px stay empty." in reply
    _clean(workbook, schema_errors)


def test_value_across_the_container_alone_is_refused(
    workbook: Path, run_tool: RunTool
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    before = _xml(workbook)
    message = "Zone 4 is in a horz container: only w counts there."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _set_layout(workbook, run_tool, "Sheet 1", x=100)
    assert _xml(workbook) == before


@pytest.mark.parametrize(
    ("box", "note"),
    [
        ({"x": 10, "h": 50000}, "x has no effect in a vert container."),
        (
            {"x": 10, "y": 20, "w": 30, "h": 50000},
            "x, y and w have no effect in a vert container.",
        ),
    ],
)
def test_values_across_a_column_get_a_note(
    workbook: Path,
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    box: dict[str, int],
    note: str,
) -> None:
    _create(workbook, run_tool, "vertical", ["Sheet 1", "Sheet 2"], False)
    reply = _set_layout(workbook, run_tool, "Sheet 1", **box)
    _, column, one, two = _zones(workbook)
    assert note in reply
    assert _sizing(column) == _NONE
    assert _sizing(one) == (None, "true", "450")
    assert _box(one) == ("0", "0", "100000", "50000")
    assert _sizing(two) == _NONE
    assert _zoom(workbook, "Sheet 2") == "fit-height"
    _clean(workbook, schema_errors)


def test_size_filling_a_fixed_row_is_refused(workbook: Path, run_tool: RunTool) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    before = _xml(workbook)
    with pytest.raises(ToolFailure, match="fill all 1200 px: no room for a child"):
        _set_layout(workbook, run_tool, "Sheet 1", w=100000)
    assert _xml(workbook) == before


def test_automatic_dashboard_notes_the_reference_size(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    size = _root(workbook).find("./dashboards/dashboard[@name='C']/size")
    assert size is not None
    size.attrib.clear()
    size.set("sizing-mode", "automatic")
    reply = _set_layout(workbook, run_tool, "Sheet 1", w=25000)
    assert _sizing(_zones(workbook)[2]) == (None, "true", "300")
    assert (
        "Pixels computed for 1200×900, the default size, since the dashboard gives"
        " none." in reply
    )
    _clean(workbook, schema_errors)


def _float(path: Path, run_tool: RunTool) -> None:
    run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="C",
        worksheets=[{"worksheet_name": "Sheet 1"}],
        layout="custom",
    )


def _pixel_zones(path: Path, run_tool: RunTool) -> None:
    _create(path, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    zones = _root(path).find("./dashboards/dashboard[@name='C']/zones")
    assert zones is not None
    zones.set("is-pixels", "true")


@pytest.mark.parametrize("setup", [_float, _pixel_zones], ids=["floating", "pixels"])
def test_zone_outside_a_flow_takes_the_values_as_given(
    workbook: Path,
    run_tool: RunTool,
    setup: Callable[[Path, RunTool], None],
) -> None:
    setup(workbook, run_tool)
    box: dict[str, Any] = {"x": 100, "y": 200, "w": 9000, "h": 8000}
    reply = _set_layout(workbook, run_tool, "Sheet 1", **box)
    zone = next(z for z in _zones(workbook) if z.get("name") == "Sheet 1")
    assert _box(zone) == ("100", "200", "9000", "8000")
    assert _sizing(zone) == _NONE
    assert reply == f"Changed zone {zone.get('id')} on 'C'."


_KEEP = "1 zone keeps its fixed size in pixels."


def _resize(path: Path, run_tool: RunTool) -> str:
    return run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="C",
        new_width=800,
        new_height=600,
    )


def test_resize_with_a_fixed_child_notes_that_its_pixels_stay(
    workbook: Path, run_tool: RunTool
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    _set_layout(workbook, run_tool, "Sheet 1", w=25000)
    reply = _resize(workbook, run_tool)
    assert reply == f"Modified dashboard 'C'. Size fixed 800×600. {_KEEP}"
    assert _sizing(_zones(workbook)[2]) == (None, "true", "300")


def test_resize_without_fixed_children_has_no_note(
    workbook: Path, run_tool: RunTool
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    reply = _resize(workbook, run_tool)
    assert reply == "Modified dashboard 'C'. Size fixed 800×600."


def test_title_change_alone_has_no_resize_note(
    workbook: Path, run_tool: RunTool
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    _set_layout(workbook, run_tool, "Sheet 1", w=25000)
    reply = run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(workbook),
        dashboard_name="C",
        title="",
    )
    assert "fixed size in pixels" not in reply


@pytest.mark.parametrize(
    ("size_type", "desc"),
    [("automatic", "automatic"), ("fixed", "fixed 800×600")],
)
def test_set_size_with_a_fixed_child_notes_that_its_pixels_stay(
    workbook: Path, run_tool: RunTool, size_type: str, desc: str
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    _set_layout(workbook, run_tool, "Sheet 1", w=25000)
    reply = run_tool(
        tableau_set_dashboard_size,
        SetDashboardDeviceInput,
        filepath=str(workbook),
        dashboard_name="C",
        size_type=size_type,
        width=800,
        height=600,
    )
    assert reply == f"Set size of 'C' to {desc}. {_KEEP}"


def test_set_size_without_fixed_children_has_no_note(
    workbook: Path, run_tool: RunTool
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    reply = run_tool(
        tableau_set_dashboard_size,
        SetDashboardDeviceInput,
        filepath=str(workbook),
        dashboard_name="C",
        size_type="automatic",
    )
    assert reply == "Set size of 'C' to automatic."


def test_removing_the_free_zone_lets_the_fixed_sheet_fill_the_row(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    _set_layout(workbook, run_tool, "Sheet 1", w=25000)
    two = _zones(workbook)[3]
    reply = run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(workbook),
        dashboard_name="C",
        remove_zone_id=two.get("id"),
    )
    _, row, one = _zones(workbook)
    assert _sizing(row) == _sizing(one) == _NONE
    assert _zoom(workbook, "Sheet 1") == "fit-width"
    assert reply == (
        "Modified dashboard 'C'. Fit on dashboard 'C': 'Sheet 1' Fit Width."
    )
    _clean(workbook, schema_errors)


def test_removing_a_fixed_zone_repairs_nothing(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2"], False)
    _set_layout(workbook, run_tool, "Sheet 1", w=25000)
    one = _zones(workbook)[2]
    run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(workbook),
        dashboard_name="C",
        remove_zone_id=one.get("id"),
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
    _create(workbook, run_tool, "horizontal", ["Sheet 1", "Sheet 2", "Sheet 3"], False)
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
