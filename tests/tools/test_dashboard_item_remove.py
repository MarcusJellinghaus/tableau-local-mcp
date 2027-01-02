"""remove_dashboard_item: one item, with what is inside and its sheet's controls.

A container goes with its content. When a worksheet's last zone goes, its legends and
filter cards on that dashboard go too.
"""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_items import (
    RemoveDashboardItemInput,
    remove_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_layout import (
    ModifyDashboardLayoutInput,
    modify_dashboard_layout,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    add_worksheet_filter,
)
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import _zone_kind

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]
SchemaErrors = Callable[[Path], list[str]]

_SHEET_1 = {"type": "worksheet", "worksheet_name": "Sheet 1"}
_SHEET_2 = {"type": "worksheet", "worksheet_name": "Sheet 2"}
_LEGEND_1 = {"type": "legend", "worksheet_name": "Sheet 1", "mark_property": "color"}


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _zones(path: Path, where: str = "zones") -> list[etree._Element]:
    part = _root(path).find(f"./dashboards/dashboard[@name='Dash']/{where}")
    assert part is not None
    return list(part.iter("zone"))


def _ids(path: Path, **attrs: str) -> list[str]:
    """Return the ids of the board's zones that carry all of attrs."""
    return [
        str(z.get("id"))
        for z in _zones(path)
        if all(z.get(key.replace("_", "-")) == value for key, value in attrs.items())
    ]


def _sheet_ids(path: Path, sheet: str) -> list[str]:
    """Return the ids of the board's worksheet zones of sheet."""
    return [
        str(z.get("id"))
        for z in _zones(path)
        if z.get("name") == sheet and _zone_kind(z) == "worksheet"
    ]


def _build(run_tool: RunTool, path: Path, *children: dict[str, Any]) -> None:
    run_tool(
        modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        file_path=str(path),
        dashboard_name="Dash",
        layout={"type": "vertical_container", "children": list(children)},
    )


def _remove(
    run_tool: RunTool, path: Path, item_id: str, dashboard: str = "Dash"
) -> str:
    return run_tool(
        remove_dashboard_item,
        RemoveDashboardItemInput,
        file_path=str(path),
        dashboard_name=dashboard,
        item_id=item_id,
    )


def test_a_single_item_is_removed(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)

    reply = _remove(run_tool, path, "4", dashboard="dash")

    assert reply == "Removed item 4 from 'Dash'."
    assert _ids(path, id="4") == []
    assert _ids(path, name="Sheet 1") == ["5"]
    assert schema_errors(path) == []


def test_a_container_goes_with_its_content_and_the_count_is_named(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)

    reply = _remove(run_tool, path, "3")

    assert reply == "Removed item 3 and 2 items inside it from 'Dash'."
    assert [z.get("id") for z in _zones(path)] == ["2"]
    assert schema_errors(path) == []


def test_the_last_zone_of_a_sheet_takes_its_legends_and_filter_cards(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        add_worksheet_filter,
        AddWorksheetFilterInput,
        file_path=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        values=["East"],
    )
    _build(
        run_tool,
        path,
        _SHEET_1,
        _LEGEND_1,
        {"type": "filter", "worksheet_name": "Sheet 1", "field_name": "Region"},
        _SHEET_2,
    )
    (sheet,) = _sheet_ids(path, "Sheet 1")

    reply = _remove(run_tool, path, sheet)

    assert reply.startswith(
        f"Removed item {sheet} from 'Dash'. Also removed 1 legend and 1 filter"
        " card of 'Sheet 1', which left the dashboard."
    ), reply
    assert _ids(path, name="Sheet 1") == []
    assert len(_ids(path, name="Sheet 2")) == 1
    assert schema_errors(path) == []


def test_a_container_holding_the_last_zone_takes_the_controls_outside_it(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)
    _build(
        run_tool,
        path,
        {"type": "horizontal_container", "children": [_SHEET_1]},
        _LEGEND_1,
    )
    (row,) = _ids(path, param="horz")

    reply = _remove(run_tool, path, row)

    assert (
        f"Removed item {row} and 1 item inside it from 'Dash'. Also removed 1"
        " legend of 'Sheet 1', which left the dashboard." in reply
    ), reply
    assert _ids(path, name="Sheet 1") == []
    assert schema_errors(path) == []


def test_a_sheet_with_a_second_zone_keeps_its_controls(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _build(run_tool, path, _SHEET_1, _SHEET_1, _LEGEND_1)
    first, _ = _sheet_ids(path, "Sheet 1")

    reply = _remove(run_tool, path, first)

    assert "Also removed" not in reply
    assert len(_ids(path, name="Sheet 1", type_v2="color")) == 1


@pytest.mark.parametrize("item_id", ["99", "999"], ids=["phone_only", "unknown"])
def test_an_id_that_is_no_item_of_the_board_is_refused(
    write_twb: WriteTwb, run_tool: RunTool, item_id: str
) -> None:
    path = write_twb(BASE_TWB)
    _remove(run_tool, path, "4")
    layout = _root(path).find("./dashboards/dashboard/devicelayouts/devicelayout")
    assert layout is not None
    zones = etree.SubElement(layout, "zones")
    etree.SubElement(zones, "zone", {"id": "99", "x": "0", "y": "0"})
    before = etree.tostring(_root(path))

    message = (
        f"Item '{item_id}' not found on dashboard 'Dash'."
        " describe_workbook with sheet_name shows the items and their ids."
    )
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        _remove(run_tool, path, item_id)

    assert etree.tostring(_root(path)) == before


def test_a_missing_dashboard_lists_the_dashboards(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(
        ToolFailure, match=r"^Dashboard 'Nope' not found\. Available: Dash$"
    ):
        _remove(run_tool, path, "4", dashboard="Nope")


@pytest.mark.parametrize(
    "fields",
    [{"item_id": ""}, {"item_id": "4", "remove_zone_id": "4"}],
    ids=["empty_id", "old_input_name"],
)
def test_empty_and_unknown_inputs_are_refused(fields: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        RemoveDashboardItemInput.model_validate(
            {"file_path": "a.twb", "dashboard_name": "Dash", **fields}
        )
