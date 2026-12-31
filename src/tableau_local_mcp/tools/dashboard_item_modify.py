"""MCP tool that changes one dashboard item."""

from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_sizing import _in_flow, _set_child_size
from tableau_local_mcp.dashboard_xml import (
    _CONTAINER_TYPES,
    _check_zone,
    _edge_notes,
    _ignored_note,
)
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.sheet_lookup import _dashboard_named
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_order import _zone_kind


class ModifyDashboardItemInput(ToolInput):
    """Input for moving or resizing one item of a dashboard."""

    file_path: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    item_id: str | None = Field(
        default=None,
        description="Id of the item, as describe_workbook shows it",
    )
    item_name: str | None = Field(
        default=None,
        description="Or (not both): the name of the item, e.g. its worksheet",
    )
    x: int | None = Field(default=None, description="New X, 0-100000")
    y: int | None = Field(default=None, description="New Y, 0-100000")
    w: int | None = Field(
        default=None,
        description=(
            "New width, 1-100000; in a horizontal_container a fixed pixel width"
        ),
    )
    h: int | None = Field(
        default=None,
        description=(
            "New height, 1-100000; in a vertical_container a fixed pixel height"
        ),
    )


@mcp.tool(
    description=(
        "Move and resize one item of a dashboard, given by its id or name. In a"
        " horizontal_container or vertical_container only the value along it"
        " counts (w in a row, h in a column) and becomes a fixed pixel size; the"
        " siblings share the rest. It changes no text, link or colour of an item."
        " The whole layout is replaced with modify_dashboard_layout."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def modify_dashboard_item(params: ModifyDashboardItemInput) -> str:
    """Move or resize a dashboard item found by ID or name.

    A name finds the item showing that worksheet first (not its filter cards or
    legends), else the first item with the name. In a ``horz`` or ``vert``
    container only ``w`` or ``h`` counts: it becomes a fixed pixel size, and the
    siblings share the rest.

    Returns:
        One line with the changed item's id, plus notes on values without effect,
        the sizes and fits written in a container, and an item over the edge.

    Raises:
        ToolFailure: If the dashboard or item is not found, not exactly one of item_id
            and item_name is given, no change is given, an item in a container lacks
            the value along it, or its size overflows a fixed-size dashboard; the
            message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()

    db = _dashboard_named(root, params.dashboard_name)
    board = db.get("name", params.dashboard_name)

    if (params.item_id is None) == (params.item_name is None):
        raise ToolFailure("Give either item_id or item_name.")
    _check_zone(params.x, params.y, params.w, params.h)
    key, identifier = (
        ("id", params.item_id)
        if params.item_id is not None
        else ("name", params.item_name)
    )

    # Only the dashboard's own zones, not those of its devicelayouts
    zones = db.find("zones")
    dashboard_zones = list(zones.iter("zone")) if zones is not None else []
    matches = [z for z in dashboard_zones if z.get(key) == identifier]
    if key == "name":
        # Stable: the first zone showing the sheet, else the first zone with the name
        matches.sort(key=lambda z: _zone_kind(z) != "worksheet")
    target = matches[0] if matches else None

    if target is None:
        avail = [(z.get("id", "?"), z.get("name", "")) for z in dashboard_zones]
        avail_str = ", ".join(f"id={a[0]} name={a[1]}" for a in avail[:15])
        raise ToolFailure(
            f"Item '{identifier}' not found on dashboard '{board}'."
            f"\nAvailable: {avail_str}"
        )

    given = {
        k: v
        for k, v in zip("xywh", (params.x, params.y, params.w, params.h), strict=True)
        if v is not None
    }
    if not given:
        raise ToolFailure("No layout changes specified.")
    item_id = target.get("id", identifier)
    direction = _in_flow(target)
    notes: list[str] = []
    if direction is None:
        for key, value in given.items():
            target.set(key, str(value))
    else:
        # Tableau sizes a child of a container only along the container
        axis = "w" if direction == "horz" else "h"
        if axis not in given:
            raise ToolFailure(
                f"Item {item_id} is in a {_CONTAINER_TYPES[direction]}: only {axis}"
                " counts there."
            )
        notes.append(_ignored_note([key for key in given if key != axis], direction))
        notes += _set_child_size(root, db, target, given[axis])
    notes.append(_edge_notes([target]))

    _store_workbook(params.file_path, tree)
    return _reply(f"Changed item {item_id} on '{board}'.", *notes)
