"""The dashboard zones of a sheet: the sheet itself, its filter cards and legends.

Filter cards and legends carry the sheet's name too. Title and layout tools change
only the zone showing the sheet itself.
"""

import copy
from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_layout import (
    SetDashboardLayoutInput,
    tableau_set_dashboard_layout,
)
from tableau_local_mcp.tools.dashboard_objects import (
    AddDashboardFilterInput,
    tableau_add_dashboard_filter,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_manage import (
    SetWorksheetTitleInput,
    tableau_set_worksheet_title,
)
from tableau_local_mcp.tools.worksheets_modify import (
    ModifyWorksheetInput,
    tableau_modify_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]

_PREFIXED_KIND = "_.fcp.SetMembershipControl.true...type-v2"
_DEVICE_ZONES = "./dashboards/dashboard[@name='D']/devicelayouts"


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _zone(path: Path, zone_id: str) -> etree._Element:
    """The zone with this id in the <zones> of dashboard D, from the cached workbook."""
    zones = _root(path).find("./dashboards/dashboard[@name='D']/zones")
    assert zones is not None
    return next(z for z in zones.iter("zone") if z.get("id") == zone_id)


def _attrs(zone: etree._Element) -> dict[str, str]:
    return {str(key): str(value) for key, value in zone.attrib.items()}


def _device_zone(path: Path, zone_id: str) -> etree._Element:
    """The zone with this id in the device layouts of dashboard D."""
    layouts = _root(path).find(_DEVICE_ZONES)
    assert layouts is not None
    return next(z for z in layouts.iter("zone") if z.get("id") == zone_id)


@pytest.fixture
def card_workbook(dashboard_workbook: Path, run_tool: RunTool) -> tuple[Path, str, str]:
    """Dashboard "D" with Sheet 1 and a Region filter card of Sheet 1.

    Returns:
        (path, sheet zone id, card zone id).
    """
    return _add_card(dashboard_workbook, run_tool)


@pytest.fixture
def floating_card_workbook(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> tuple[Path, str, str]:
    """Dashboard "D" with Sheet 1 floating, outside any container, and a Region card.

    Returns:
        (path, sheet zone id, card zone id).
    """
    path = sheet_workbook(["Amount"], ["Region"])
    run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        worksheets=[{"worksheet_name": "Sheet 1"}],
        layout="custom",
    )
    return _add_card(path, run_tool)


def _add_card(path: Path, run_tool: RunTool) -> tuple[Path, str, str]:
    """Add a Region filter card of Sheet 1 to dashboard D.

    Returns:
        (path, sheet zone id, card zone id).
    """
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        filter_type="categorical",
        mode="all",
    )
    reply = run_tool(
        tableau_add_dashboard_filter,
        AddDashboardFilterInput,
        filepath=str(path),
        dashboard_name="D",
        worksheet_name="Sheet 1",
        field_name="Region",
    )
    card_id = reply.split(" zone ")[1].split(" ")[0]
    zones = _root(path).find("./dashboards/dashboard[@name='D']/zones")
    assert zones is not None
    sheet_id = next(
        str(z.get("id"))
        for z in zones.iter("zone")
        if z.get("name") == "Sheet 1" and z.get("type-v2") is None
    )
    return path, sheet_id, card_id


def _apply_variant(path: Path, sheet_id: str, card_id: str, variant: str) -> None:
    """Rewrite the cached sheet zone or card as the variant describes."""
    card = _zone(path, card_id)
    if variant == "type":
        del card.attrib["type-v2"]
        card.set("type", "filter")
    elif variant == "prefixed":
        del card.attrib["type-v2"]
        card.set(_PREFIXED_KIND, "filter")
    elif variant == "legend":
        card.set("type-v2", "color")
    elif variant == "visual":
        _zone(path, sheet_id).set("type-v2", "visual")


def _set_a_title(path: Path, run_tool: RunTool, set_title: str) -> None:
    if set_title == "set_worksheet_title":
        run_tool(
            tableau_set_worksheet_title,
            SetWorksheetTitleInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            title_text="Back",
        )
    else:
        run_tool(
            tableau_modify_worksheet,
            ModifyWorksheetInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            title="Back",
        )


def _hide_the_title(path: Path, run_tool: RunTool) -> None:
    run_tool(
        tableau_set_worksheet_title,
        SetWorksheetTitleInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        title_text="",
        hide_title=True,
    )


@pytest.mark.parametrize("set_title", ["set_worksheet_title", "modify_worksheet"])
@pytest.mark.parametrize("variant", ["filter", "type", "prefixed", "legend", "visual"])
def test_title_changes_only_the_sheet_zone(
    card_workbook: tuple[Path, str, str],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    variant: str,
    set_title: str,
) -> None:
    path, sheet_id, card_id = card_workbook
    _apply_variant(path, sheet_id, card_id, variant)
    card_before = _attrs(_zone(path, card_id))

    _hide_the_title(path, run_tool)
    assert _zone(path, sheet_id).get("show-title") == "false"
    assert _attrs(_zone(path, card_id)) == card_before

    _zone(path, card_id).set("show-title", "false")
    card_before = _attrs(_zone(path, card_id))
    _set_a_title(path, run_tool, set_title)
    assert _zone(path, sheet_id).get("show-title") is None
    assert _attrs(_zone(path, card_id)) == card_before
    assert schema_errors(path) == []


@pytest.mark.parametrize("set_title", ["set_worksheet_title", "modify_worksheet"])
def test_title_reaches_the_device_layout_zone(
    card_workbook: tuple[Path, str, str],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    set_title: str,
) -> None:
    path, sheet_id, _ = card_workbook
    root = _root(path)
    phone = root.find(f"{_DEVICE_ZONES}/devicelayout[@name='Phone']")
    assert phone is not None
    device_id = str(max(int(str(z.get("id"))) for z in root.iter("zone")) + 1)
    device_zone = copy.deepcopy(_zone(path, sheet_id))
    device_zone.set("id", device_id)
    etree.SubElement(phone, "zones").append(device_zone)

    _hide_the_title(path, run_tool)
    assert _device_zone(path, device_id).get("show-title") == "false"

    _set_a_title(path, run_tool, set_title)
    assert _device_zone(path, device_id).get("show-title") is None
    assert schema_errors(path) == []


_BOUNDS = ("x", "y", "w", "h")


def _bounds(zone: etree._Element) -> dict[str, str | None]:
    return {key: zone.get(key) for key in _BOUNDS}


def _add_second_card(path: Path, run_tool: RunTool) -> str:
    """Add another Region card of Sheet 1 to dashboard D; return its zone id."""
    reply = run_tool(
        tableau_add_dashboard_filter,
        AddDashboardFilterInput,
        filepath=str(path),
        dashboard_name="D",
        worksheet_name="Sheet 1",
        field_name="Region",
    )
    return reply.split(" zone ")[1].split(" ")[0]


@pytest.mark.parametrize("sheet_zone", ["kept", "removed"])
def test_zone_name_moves_the_sheet_zone_first(
    floating_card_workbook: tuple[Path, str, str], run_tool: RunTool, sheet_zone: str
) -> None:
    path, sheet_id, card_id = floating_card_workbook
    if sheet_zone == "kept":
        _zone(path, sheet_id).addprevious(_zone(path, card_id))
        moved_id, kept_ids = sheet_id, [card_id]
    else:
        second_id = _add_second_card(path, run_tool)
        sheet = _zone(path, sheet_id)
        parent = sheet.getparent()
        assert parent is not None
        parent.remove(sheet)
        moved_id, kept_ids = card_id, [second_id]
    kept_before = {zone_id: _bounds(_zone(path, zone_id)) for zone_id in kept_ids}

    reply = run_tool(
        tableau_set_dashboard_layout,
        SetDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="D",
        zone_name="Sheet 1",
        x=1000,
        y=2000,
        w=30000,
        h=40000,
    )
    assert reply == f"Changed zone {moved_id} on 'D'.", reply
    assert _bounds(_zone(path, moved_id)) == {
        "x": "1000",
        "y": "2000",
        "w": "30000",
        "h": "40000",
    }
    assert {zone_id: _bounds(_zone(path, zone_id)) for zone_id in kept_ids} == (
        kept_before
    )
