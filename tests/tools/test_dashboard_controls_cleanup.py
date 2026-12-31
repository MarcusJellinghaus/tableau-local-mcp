"""A sheet's legends and filter cards leave the dashboard with its last zone.

Tableau never shows a legend or filter card whose sheet has no zone on the board, so
removing a sheet's last zone with tableau_remove_dashboard_item removes them too, the
reply names them. Only the board's own zones count and are touched; device layouts
and controls whose sheet was missing before the call stay.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from lxml import etree
from schema_cases.schema_case import BASE_TWB, _replace_once

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    RemoveDashboardItemInput,
    tableau_add_dashboard_item,
    tableau_remove_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_tree import (
    ModifyDashboardLayoutInput,
    tableau_modify_dashboard_layout,
)
from tableau_local_mcp.tools.encodings import AddEncodingInput, tableau_add_encoding
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]

_SHEET_1 = {"type": "worksheet", "worksheet_name": "Sheet 1"}
_SHEET_2 = {"type": "worksheet", "worksheet_name": "Sheet 2"}
_LEGEND_1 = {"type": "legend", "worksheet_name": "Sheet 1", "mark_property": "color"}
_SHEET_1_ZONE = "<zone h='94000' id='5' name='Sheet 1' w='100000' x='0' y='6000' />"
_CONTROL_KINDS = ("filter", "color", "size", "shape")


def _dash(path: Path) -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    found = root.find("./dashboards/dashboard[@name='Dash']")
    assert found is not None
    return found


def _controls(path: Path, where: str = "zones") -> list[tuple[str, str]]:
    """Return (sheet, type-v2) of every legend and filter zone under the board's where."""
    part = _dash(path).find(where)
    if part is None:
        return []
    return [
        (str(z.get("name")), str(z.get("type-v2")))
        for z in part.iter("zone")
        if z.get("type-v2") in _CONTROL_KINDS
    ]


def _sheet_zone_ids(path: Path, sheet: str) -> list[str]:
    zones = _dash(path).find("zones")
    assert zones is not None
    return [
        str(z.get("id"))
        for z in zones.iter("zone")
        if z.get("name") == sheet and z.get("type-v2") in (None, "visual")
    ]


def _build(run_tool: RunTool, path: Path, *children: dict[str, Any]) -> None:
    run_tool(
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="Dash",
        layout={"type": "vertical_container", "children": list(children)},
    )


def _remove(run_tool: RunTool, path: Path, zone_id: str) -> str:
    return run_tool(
        tableau_remove_dashboard_item,
        RemoveDashboardItemInput,
        filepath=str(path),
        dashboard_name="Dash",
        item_id=zone_id,
    )


def test_removing_the_only_zone_removes_legend_and_filter_card(
    write_twb: WriteTwb,
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Amount",
        filter_type="quantitative",
        mode="min",
        min_value="0",
    )
    _build(
        run_tool,
        path,
        _SHEET_1,
        _LEGEND_1,
        {"type": "filter", "worksheet_name": "Sheet 1", "field_name": "Amount"},
    )
    (zone_id,) = _sheet_zone_ids(path, "Sheet 1")

    reply = _remove(run_tool, path, zone_id)

    assert (
        "Also removed 1 legend and 1 filter card of 'Sheet 1', which left the"
        " dashboard." in reply
    )
    assert _controls(path) == []
    assert schema_errors(path) == []


def test_removing_a_container_removes_the_legend_outside_it(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _build(
        run_tool,
        path,
        {"type": "horizontal_container", "children": [_SHEET_1]},
        _LEGEND_1,
    )
    zones = _dash(path).find("zones")
    assert zones is not None
    horz = next(z for z in zones.iter("zone") if z.get("param") == "horz")

    reply = _remove(run_tool, path, str(horz.get("id")))

    assert "Also removed 1 legend of 'Sheet 1', which left the dashboard." in reply
    assert _controls(path) == []


def test_a_sheet_placed_twice_keeps_its_legend_until_its_last_zone_goes(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _build(run_tool, path, _SHEET_1, _SHEET_1, _LEGEND_1)
    first, second = _sheet_zone_ids(path, "Sheet 1")

    reply = _remove(run_tool, path, first)

    assert "Also removed" not in reply
    assert _controls(path) == [("Sheet 1", "color")]

    _remove(run_tool, path, second)

    assert _controls(path) == []


def test_adding_the_new_place_first_keeps_the_legend(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    """Moving a sheet: add its new zone, then remove the old one."""
    path = write_twb(BASE_TWB)
    _build(run_tool, path, _SHEET_1, _LEGEND_1)
    (old,) = _sheet_zone_ids(path, "Sheet 1")
    run_tool(
        tableau_add_dashboard_item,
        AddDashboardItemInput,
        filepath=str(path),
        dashboard_name="Dash",
        item_type="worksheet",
        worksheet_name="Sheet 1",
    )

    reply = _remove(run_tool, path, old)

    assert "Also removed" not in reply
    assert _controls(path) == [("Sheet 1", "color")]


def test_a_legend_whose_sheet_was_never_on_the_board_stays(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    orphan = (
        "<zone h='10000' id='9' name='Sheet 2' pane-specification-id='0'"
        " param='[federated.sales].[sum:Amount:qk]' type-v2='color'"
        " w='20000' x='0' y='0' />"
    )
    path = write_twb(
        _replace_once(
            BASE_TWB, _SHEET_1_ZONE, _SHEET_1_ZONE + "\n            " + orphan
        )
    )

    reply = _remove(run_tool, path, "4")

    assert "Also removed" not in reply
    assert _controls(path) == [("Sheet 2", "color")]


def test_a_legend_in_the_phone_layout_stays(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    phone = (
        "<size sizing-mode='vscroll' />\n"
        "          <zones>\n"
        "            <zone h='100000' id='20' type-v2='layout-basic' w='100000' x='0' y='0'>\n"
        "              <zone h='90000' id='21' name='Sheet 1' w='100000' x='0' y='0' />\n"
        "              <zone h='10000' id='22' name='Sheet 1' pane-specification-id='0'"
        " param='[federated.sales].[none:Region:nk]' type-v2='color'"
        " w='100000' x='0' y='90000' />\n"
        "            </zone>\n"
        "          </zones>"
    )
    path = write_twb(_replace_once(BASE_TWB, "<size sizing-mode='vscroll' />", phone))

    _remove(run_tool, path, "5")

    assert _controls(path, "devicelayouts") == [("Sheet 1", "color")]


def test_another_sheets_legend_on_the_same_board_stays(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        encoding_type="color",
        field_name="Amount",
    )
    _build(
        run_tool,
        path,
        _SHEET_1,
        _SHEET_2,
        _LEGEND_1,
        {"type": "legend", "worksheet_name": "Sheet 2", "mark_property": "color"},
    )
    (zone_id,) = _sheet_zone_ids(path, "Sheet 1")

    reply = _remove(run_tool, path, zone_id)

    assert "Also removed 1 legend of 'Sheet 1', which left the dashboard." in reply
    assert _controls(path) == [("Sheet 2", "color")]
