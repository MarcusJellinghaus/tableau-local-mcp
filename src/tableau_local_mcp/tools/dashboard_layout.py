"""MCP tools that move and resize dashboard zones and set the dashboard size."""

from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_sizing import _in_flow, _resize_note, _set_child_size
from tableau_local_mcp.dashboard_xml import (
    _check_dashboard_size,
    _check_zone,
    _dashboard_size,
    _edge_notes,
    _find_dashboard,
    _set_fixed_size,
)
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_order import _zone_kind


class SetDashboardLayoutInput(BaseModel):
    """Input for moving or resizing a dashboard zone."""

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    zone_id: str | None = Field(
        default=None,
        description="Zone ID to reposition/resize. Get from tableau_describe_workbook.",
    )
    zone_name: str | None = Field(
        default=None,
        description="Or (not both): worksheet/object name to find the zone",
    )
    x: int | None = Field(default=None, description="New X, 0-100000")
    y: int | None = Field(default=None, description="New Y, 0-100000")
    w: int | None = Field(
        default=None,
        description="New width, 1-100000; in a horz container a fixed pixel width",
    )
    h: int | None = Field(
        default=None,
        description="New height, 1-100000; in a vert container a fixed pixel height",
    )


@mcp.tool(
    name="tableau_set_dashboard_layout",
    description=(
        "Reposition or resize a zone in a dashboard. Specify zone by ID or worksheet"
        " name. In a horz/vert container only the value along it counts (w in a"
        " row, h in a column) and becomes a fixed pixel size; the siblings share"
        " the rest."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_dashboard_layout(params: SetDashboardLayoutInput) -> str:
    """Move or resize a dashboard zone found by ID or name.

    A name finds the zone showing that worksheet first (not its filter cards or
    legends), else the first zone with the name. In a ``horz`` or ``vert``
    container only ``w`` or ``h`` counts: it becomes a fixed pixel size, and the
    siblings share the rest.

    Returns:
        One line with the changed zone's id, plus notes on values without effect,
        the sizes and fits written in a container, and a zone over the edge.

    Raises:
        ToolFailure: If the dashboard or zone is not found, not exactly one of zone_id
            and zone_name is given, no change is given, a zone in a container lacks
            the value along it, or its size overflows a fixed-size dashboard; the
            message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _find_dashboard(root, params.dashboard_name)
    if db is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

    if (params.zone_id is None) == (params.zone_name is None):
        raise ToolFailure("Give either zone_id or zone_name.")
    _check_zone(params.x, params.y, params.w, params.h)
    key, identifier = (
        ("id", params.zone_id)
        if params.zone_id is not None
        else ("name", params.zone_name)
    )

    # Only the dashboard's own zones, not those of its devicelayouts
    zones = db.find("zones")
    dashboard_zones = list(zones.iter("zone")) if zones is not None else []
    matches = [z for z in dashboard_zones if z.get(key) == identifier]
    if key == "name":
        # Stable: the first zone showing the sheet, else the first zone with the name
        matches.sort(key=lambda z: _zone_kind(z) != "worksheet")
    target_zone = matches[0] if matches else None

    if target_zone is None:
        avail = [(z.get("id", "?"), z.get("name", "")) for z in dashboard_zones]
        avail_str = ", ".join(f"id={a[0]} name={a[1]}" for a in avail[:15])
        raise ToolFailure(f"Zone '{identifier}' not found.\nAvailable: {avail_str}")

    given = {
        k: v
        for k, v in zip("xywh", (params.x, params.y, params.w, params.h), strict=True)
        if v is not None
    }
    if not given:
        raise ToolFailure("No layout changes specified.")
    zone_id = target_zone.get("id", identifier)
    direction = _in_flow(target_zone)
    notes: list[str] = []
    if direction is None:
        for key, value in given.items():
            target_zone.set(key, str(value))
    else:
        # Tableau sizes a child of a container only along the container
        axis = "w" if direction == "horz" else "h"
        if axis not in given:
            raise ToolFailure(
                f"Zone {zone_id} is in a {direction} container: only {axis} counts"
                " there."
            )
        ignored = [key for key in given if key != axis]
        if ignored:
            names = ", ".join(ignored[:-1]) + " and " if len(ignored) > 1 else ""
            verb = "has" if len(ignored) == 1 else "have"
            notes.append(
                f"{names}{ignored[-1]} {verb} no effect in a {direction} container."
            )
        notes += _set_child_size(root, db, target_zone, given[axis])
    notes.append(_edge_notes([target_zone]))

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Changed zone {zone_id} on '{db.get('name', params.dashboard_name)}'.",
        *notes,
    )


class SetDashboardDeviceInput(BaseModel):
    """Input for setting a dashboard's size mode."""

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    size_type: str = Field(default="fixed", description="'fixed', 'automatic', 'range'")
    width: int | None = Field(
        default=None, description="Width in pixels, 1-2147483647 (fixed)"
    )
    height: int | None = Field(
        default=None, description="Height in pixels, 1-2147483647 (fixed)"
    )
    min_width: int | None = Field(
        default=None, description="Min width, 1-2147483647 (range)"
    )
    max_width: int | None = Field(
        default=None, description="Max width, 1-2147483647 (range)"
    )
    min_height: int | None = Field(
        default=None, description="Min height, 1-2147483647 (range)"
    )
    max_height: int | None = Field(
        default=None, description="Max height, 1-2147483647 (range)"
    )


@mcp.tool(
    name="tableau_set_dashboard_size",
    description="Set the dashboard size mode: fixed (specific pixels), automatic (fits window), or range (min/max bounds).",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_dashboard_size(params: SetDashboardDeviceInput) -> str:
    """Set a dashboard's size mode to fixed, automatic or range.

    Returns:
        One line with the resulting size mode; a fixed size with both sides, since a
        side not given keeps its value. A range has exactly the bounds given, so its
        reply lists none.

    Raises:
        ToolFailure: If the dashboard is not found, the size type is unknown, or a
            range has no bound, half a minimum or maximum (a width without its
            height, or the reverse) or a minimum above its maximum; the message
            says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _find_dashboard(root, params.dashboard_name)
    if db is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

    size = _dashboard_size(db)

    st = params.size_type.lower()
    if st == "fixed":
        _check_dashboard_size("width", params.width)
        _check_dashboard_size("height", params.height)
        w, h = _set_fixed_size(size, params.width, params.height)
        desc = f"fixed {w}×{h}"
    elif st == "automatic":
        # Remove fixed constraints
        for attr in ["maxheight", "maxwidth", "minheight", "minwidth"]:
            if attr in size.attrib:
                del size.attrib[attr]
        size.set("sizing-mode", "automatic")
        desc = "automatic"
    elif st == "range":
        _check_dashboard_size("min_width", params.min_width)
        _check_dashboard_size("max_width", params.max_width)
        _check_dashboard_size("min_height", params.min_height)
        _check_dashboard_size("max_height", params.max_height)
        bounds = {
            "minwidth": params.min_width,
            "maxwidth": params.max_width,
            "minheight": params.min_height,
            "maxheight": params.max_height,
        }
        given = {k: v for k, v in bounds.items() if v is not None}
        if not given:
            raise ToolFailure(
                "range needs at least one of min_width, max_width,"
                " min_height, max_height."
            )
        # Half a bound makes Tableau fail to show the dashboard.
        for a, b in (("min_width", "min_height"), ("max_width", "max_height")):
            pair = [n for n in (a, b) if getattr(params, n) is not None]
            if len(pair) == 1:
                missing = b if pair == [a] else a
                raise ToolFailure(
                    f"range needs {a} and {b} together; {missing} is missing."
                )
        for lo, hi in (("minwidth", "maxwidth"), ("minheight", "maxheight")):
            if lo in given and hi in given and given[lo] > given[hi]:
                raise ToolFailure(f"{lo} must not exceed {hi}.")
        # Bounds not given are dropped so no old fixed or range value lingers.
        for key in bounds:
            if key in size.attrib:
                del size.attrib[key]
        for key, value in given.items():
            size.set(key, str(value))
        size.set("sizing-mode", "range")
        desc = "range"
    else:
        raise ToolFailure("size_type must be 'fixed', 'automatic', or 'range'.")

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Set size of '{db.get('name', params.dashboard_name)}' to {desc}.",
        _resize_note(db),
    )
