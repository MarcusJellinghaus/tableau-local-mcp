"""MCP tools that create, modify and remove dashboards."""

from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.action_xml import (
    _remove_dashboard_actions,
    _rename_dashboard_refs,
)
from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_build import Built, _build_layout
from tableau_local_mcp.dashboard_fits import _add_viewpoint, _apply_fits
from tableau_local_mcp.dashboard_layout_xml import _format_zone_block, _read_dashboard
from tableau_local_mcp.dashboard_sizing import _resize_note
from tableau_local_mcp.dashboard_xml import (
    _check_dashboard_size,
    _check_zone,
    _dashboard_size,
    _edge_notes,
    _has_title_zone,
    _remove_layout_title,
    _set_fixed_size,
    _set_layout_title,
)
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _also, _count, _reply
from tableau_local_mcp.sheet_lookup import _dashboard_named
from tableau_local_mcp.sheet_refs import _remove_thumbnails, _rename_thumbnails
from tableau_local_mcp.workbook_io import (
    _parse_workbook_for_edit,
    _store_workbook,
    _tree_hash,
)
from tableau_local_mcp.worksheet_xml import _apply_hidden_titles
from tableau_local_mcp.xml_helpers import _check_sheet_name
from tableau_local_mcp.xml_order import (
    _SHEET_IDS,
    _WINDOW_IDS,
    _WORKBOOK_ORDER,
    _add_simple_id,
    _insert_in_order,
)


class DashboardZoneInput(BaseModel):
    """Placement of one worksheet on the new dashboard."""

    worksheet_name: str = Field(..., description="Name of existing worksheet to place")
    x: int = Field(default=0, description="X position, 0-100000")
    y: int = Field(default=0, description="Y position, 0-100000")
    w: int = Field(default=100000, description="Width, 1-100000")
    h: int = Field(default=100000, description="Height, 1-100000")


class CreateDashboardInput(BaseModel):
    """Input for creating a dashboard."""

    filepath: WorkbookPath
    dashboard_name: str = Field(
        ..., description="Name for the new dashboard", min_length=1
    )
    width: int = Field(default=1200, description="Width in pixels, 1-2147483647")
    height: int = Field(default=900, description="Height in pixels, 1-2147483647")
    worksheets: list[DashboardZoneInput] = Field(
        default=[],
        description="List of worksheets to place on dashboard with positions",
    )
    layout: str = Field(
        default="vertical",
        description="Auto-layout mode, one word (the node tree is tableau_modify_dashboard_layout's): 'vertical' (stack top-to-bottom), 'horizontal' (side-by-side), 'custom' (use x/y/w/h from each zone)",
    )
    title: str | None = Field(default=None, description="Dashboard title text")
    show_title: bool = Field(default=True, description="Show the dashboard title")


def _create_tree(layout: str, sheets: list[str], show_title: bool) -> dict[str, Any]:
    """Describe a vertical or horizontal dashboard as a layout tree for the builder.

    The title sits in a column above the sheets, where it keeps its own height;
    the sheets then share the rest evenly.

    Returns:
        The root node: a vertical or horizontal container of the sheets, under a
        vertical container with the title when ``show_title`` is true.
    """
    leaves = [{"type": "worksheet", "worksheet_name": n} for n in sheets]
    flow = f"{layout}_container"
    if not show_title:
        return {"type": flow, "children": leaves}
    if layout == "vertical":
        return {"type": flow, "children": [{"type": "title"}, *leaves]}
    return {
        "type": "vertical_container",
        "children": [{"type": "title"}, {"type": flow, "children": leaves}],
    }


@mcp.tool(
    name="tableau_create_dashboard",
    description=(
        "Create a new dashboard with worksheet placements. "
        "Supports vertical stacking, horizontal side-by-side, or custom positioning. "
        "Worksheets must already exist in the workbook."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_create_dashboard(params: CreateDashboardInput) -> str:
    """Create a dashboard with worksheet zones.

    Returns:
        A confirmation line, the zone lines of the new dashboard (as
        tableau_describe_workbook shows them), then a line of notes, if any.

    Raises:
        ToolFailure: If the layout is unknown or a worksheet is not found; the message
            says why.
    """
    layout = params.layout.lower()
    if layout not in ("vertical", "horizontal", "custom"):
        raise ToolFailure("layout must be 'vertical', 'horizontal' or 'custom'.")
    _check_dashboard_size("width", params.width)
    _check_dashboard_size("height", params.height)
    if layout == "custom":
        for i, wz in enumerate(params.worksheets):
            _check_zone(wz.x, wz.y, wz.w, wz.h, prefix=f"worksheets[{i}].")
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    nsmap = {"user": "http://www.tableausoftware.com/xml/user"}

    name = _check_sheet_name(root, params.dashboard_name)

    # Validate worksheets exist
    existing_ws = {ws.get("name") for ws in root.findall(".//worksheet")}
    for wz in params.worksheets:
        if wz.worksheet_name not in existing_ws:
            available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
            raise ToolFailure(
                f"Worksheet '{wz.worksheet_name}' not found. "
                f"Available: {', '.join(available)}"
            )

    dashboards_container = root.find("dashboards")
    if dashboards_container is None:
        dashboards_container = _insert_in_order(root, "dashboards", _WORKBOOK_ORDER)

    # Create dashboard element
    dash = etree.SubElement(dashboards_container, "dashboard", nsmap=nsmap)
    dash.set("name", name)

    # Layout options (title)
    if params.title:
        _set_layout_title(dash, params.title)

    # Style
    etree.SubElement(dash, "style")

    # Size
    _set_fixed_size(etree.SubElement(dash, "size"), params.width, params.height)

    # Empty datasources and datasource dependencies required by the DTD
    etree.SubElement(dash, "datasources")

    # Build zone hierarchy
    zones = etree.SubElement(dash, "zones")

    # Root zone (always id=2, type-v2=layout-basic, covers full area)
    zone_id_counter = 2
    root_zone = etree.SubElement(zones, "zone")
    root_zone.set("h", "100000")
    root_zone.set("id", str(zone_id_counter))
    root_zone.set("type-v2", "layout-basic")
    root_zone.set("w", "100000")
    root_zone.set("x", "0")
    root_zone.set("y", "0")
    zone_id_counter += 1

    built = Built()
    if not params.worksheets:
        # Empty dashboard with just title zone
        if params.show_title:
            title_zone = etree.SubElement(root_zone, "zone")
            title_zone.set("h", "8000")
            title_zone.set("id", str(zone_id_counter))
            title_zone.set("type-v2", "title")
            title_zone.set("w", "100000")
            title_zone.set("x", "0")
            title_zone.set("y", "0")
            zone_id_counter += 1
    elif layout in ("vertical", "horizontal"):
        sheets = [wz.worksheet_name for wz in params.worksheets]
        built = _build_layout(
            root,
            dash,
            _create_tree(layout, sheets, params.show_title),
            root_zone,
        )
    else:  # custom
        # Title zone
        if params.show_title:
            title_zone = etree.SubElement(root_zone, "zone")
            title_zone.set("h", "6000")
            title_zone.set("id", str(zone_id_counter))
            title_zone.set("type-v2", "title")
            title_zone.set("w", "100000")
            title_zone.set("x", "0")
            title_zone.set("y", "0")
            zone_id_counter += 1

        # Place each worksheet at custom position
        for wz in params.worksheets:
            ws_zone = etree.SubElement(root_zone, "zone")
            ws_zone.set("h", str(wz.h))
            ws_zone.set("id", str(zone_id_counter))
            ws_zone.set("name", wz.worksheet_name)
            ws_zone.set("w", str(wz.w))
            ws_zone.set("x", str(wz.x))
            ws_zone.set("y", str(wz.y))
            zone_id_counter += 1

    # Add device layouts (optional but standard)
    device_layouts = etree.SubElement(dash, "devicelayouts")
    phone = etree.SubElement(device_layouts, "devicelayout")
    phone.set("name", "Phone")
    phone_size = etree.SubElement(phone, "size")
    phone_size.set("sizing-mode", "vscroll")

    _add_simple_id(root, dash, _SHEET_IDS)

    # Create dashboard window
    windows = root.find(".//windows")
    if windows is not None:
        win = etree.SubElement(windows, "window")
        win.set("class", "dashboard")
        win.set("name", name)

        # Add viewpoints (always required by DTD sequence)
        etree.SubElement(win, "viewpoints")
        for wz in params.worksheets:
            _add_viewpoint(root, name, wz.worksheet_name)

        # DTD requires: (viewpoints, active, device-preview, simple-id)
        active = etree.SubElement(win, "active")
        active.set("id", "-1")

        # device-preview
        etree.SubElement(win, "device-preview")

        _add_simple_id(root, win, _WINDOW_IDS)

    fit_note = _apply_fits(root, name, built.fits)
    _apply_hidden_titles(root, zones.iter("zone"))
    title_note = (
        "Title set, but not shown (show_title=false)."
        if params.title and not params.show_title
        else ""
    )
    notes = _reply(
        "", *built.notes, fit_note, title_note, _edge_notes(zones.iter("zone"))
    )
    zone_block = _format_zone_block(_read_dashboard(root, dash))
    _store_workbook(params.filepath, tree)
    head = _reply(f"Created dashboard '{name}'.")
    return "\n".join(part for part in (head, zone_block, notes) if part)


_TITLE_NOT_SHOWN = (
    "Title set, but not shown: the dashboard has no title zone. Add one with"
    ' tableau_add_dashboard_item (item_type "title"), with container_id to'
    " place it in a container."
)


_SIZE_TYPES = ("fixed", "automatic", "range")
# Range input → <size> attribute
_BOUNDS = {
    "min_width": "minwidth",
    "max_width": "maxwidth",
    "min_height": "minheight",
    "max_height": "maxheight",
}


class ModifyDashboardInput(BaseModel):
    """Input for changing a dashboard's name, title and size."""

    # No str_strip_whitespace: sheet names keep their outer spaces; WorkbookPath strips the path.
    model_config = ConfigDict(extra="forbid")
    filepath: WorkbookPath
    dashboard_name: str = Field(
        ..., description="Name of the dashboard to modify", min_length=1
    )
    new_name: str | None = Field(
        default=None,
        description="New name; window, preview and actions follow",
        min_length=1,
        max_length=200,
    )
    title: str | None = Field(
        default=None,
        description="Title text; '' deletes the dashboard's own title",
    )
    size_type: str | None = Field(
        default=None,
        description=(
            "Size mode: 'fixed', 'automatic' or 'range'. Left out: fixed with width"
            " or height, range with a min_* or max_* input"
        ),
    )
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


def _given_bounds(params: ModifyDashboardInput) -> dict[str, int]:
    """The range inputs the call gives.

    Returns:
        Input name → value, in the order of ``_BOUNDS``.
    """
    values = {
        "min_width": params.min_width,
        "max_width": params.max_width,
        "min_height": params.min_height,
        "max_height": params.max_height,
    }
    return {name: value for name, value in values.items() if value is not None}


def _size_type(params: ModifyDashboardInput) -> str | None:
    """The size mode the call asks for, with the size inputs checked against it.

    Without ``size_type``, ``width`` or ``height`` mean fixed and a minimum or
    maximum means range. An input counts as given only when its value is not None.

    Returns:
        ``fixed``, ``automatic`` or ``range``; None when the call leaves the size.

    Raises:
        ToolFailure: If ``size_type`` is unknown, or an input doesn't fit the mode.
    """
    fixed = params.width is not None or params.height is not None
    bounds = list(_given_bounds(params))
    if params.size_type is None:
        kind = "fixed" if fixed else "range" if bounds else None
    else:
        kind = params.size_type.lower()
        if kind not in _SIZE_TYPES:
            raise ToolFailure("size_type must be 'fixed', 'automatic' or 'range'.")
    if fixed and kind != "fixed":
        raise ToolFailure(f"width and height are for a fixed size, not {kind}.")
    if bounds and kind != "range":
        raise ToolFailure(f"{bounds[0]} is for a range size, not {kind}.")
    return kind


def _apply_range(size: etree._Element, params: ModifyDashboardInput) -> None:
    """Write a range size; bounds left out keep their value on a range dashboard.

    Raises:
        ToolFailure: If a bound is out of range, no bound results, a minimum or
            maximum is half (a width without its height, or the reverse) or a
            minimum is above its maximum.
    """
    given = _given_bounds(params)
    for name, value in given.items():
        _check_dashboard_size(name, value)
    bounds: dict[str, int] = {}
    if size.get("sizing-mode") == "range":
        bounds = {
            key: int(old)
            for key in _BOUNDS.values()
            if (old := size.get(key, "")).isdigit()
        }
    bounds |= {_BOUNDS[name]: value for name, value in given.items()}
    if not bounds:
        raise ToolFailure(f"range needs at least one of {', '.join(_BOUNDS)}.")
    # Half a bound makes Tableau fail to show the dashboard.
    for a, b in (("min_width", "min_height"), ("max_width", "max_height")):
        missing = [name for name in (a, b) if _BOUNDS[name] not in bounds]
        if len(missing) == 1:
            raise ToolFailure(
                f"range needs {a} and {b} together; {missing[0]} is missing."
            )
    for lo, hi in (("minwidth", "maxwidth"), ("minheight", "maxheight")):
        if lo in bounds and hi in bounds and bounds[lo] > bounds[hi]:
            raise ToolFailure(f"{lo} must not exceed {hi}.")
    # Set in place, so an equal range leaves the XML as it is. Bounds not in the
    # range are dropped so no old fixed value lingers.
    for key in _BOUNDS.values():
        if key in bounds:
            size.set(key, str(bounds[key]))
        elif key in size.attrib:
            del size.attrib[key]
    size.set("sizing-mode", "range")


def _apply_size(db: etree._Element, params: ModifyDashboardInput, kind: str) -> str:
    """Write the dashboard's size in the mode ``kind``.

    The size checks and ``_apply_range`` refuse bad values with their ToolFailure.

    Returns:
        The reply sentence; a fixed size with both sides, since a side not given
        keeps its value.
    """
    size = _dashboard_size(db)
    if kind == "fixed":
        _check_dashboard_size("width", params.width)
        _check_dashboard_size("height", params.height)
        width, height = _set_fixed_size(size, params.width, params.height)
        return f"Size fixed {width}×{height}."
    if kind == "range":
        _apply_range(size, params)
    else:
        for key in _BOUNDS.values():
            if key in size.attrib:
                del size.attrib[key]
        size.set("sizing-mode", "automatic")
    return f"Size {kind}."


def _rename_board(root: etree._Element, db: etree._Element, new_name: str) -> str:
    """Rename the dashboard with its window, preview image and actions.

    Returns:
        The note naming what was updated besides the dashboard.
    """
    old = db.get("name", "")
    # While the dashboard still has its old name: a worksheet of that name
    # keeps the old previews
    preview = _rename_thumbnails(root, old, new_name)
    db.set("name", new_name)

    # A worksheet may share the name; its window has class "worksheet".
    window = False
    for win in root.findall(".//window"):
        if win.get("class") == "dashboard" and win.get("name") == old:
            win.set("name", new_name)
            window = True

    actions = _rename_dashboard_refs(root, old, new_name)

    items = ["window" if window else "", "preview image" if preview else ""]
    return _also("updated", [*items, _count(actions, "action")])


@mcp.tool(
    name="tableau_modify_dashboard",
    description=(
        "Change a dashboard's name, title or size (fixed, automatic or range)."
        " Only the inputs given change."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_modify_dashboard(params: ModifyDashboardInput) -> str:
    """Change a dashboard's size, title and name, in that order.

    Returns:
        ``Modified dashboard '<name>'.`` (``'<old>' → '<new>'`` after a rename) with
        the resulting size and notes, or ``No change:`` when the workbook would stay
        the same; nothing is stored then.

    Raises:
        ToolFailure: If no change is given, the dashboard is not found, the new name
            is taken, or the size inputs don't fit together; the message says why.
    """
    changes = params.model_dump(exclude={"filepath", "dashboard_name"})
    if all(value is None for value in changes.values()):
        raise ToolFailure(
            "No changes specified. Provide new_name, title, size_type, width, height"
            " or a min_* or max_* input."
        )
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _dashboard_named(root, params.dashboard_name)
    name = db.get("name", "")
    kind = _size_type(params)
    new_name = name
    if params.new_name is not None:
        # The dashboard is skipped, so a case variant of its own name stays allowed.
        new_name = _check_sheet_name(root, params.new_name, own=db)

    before = _tree_hash(tree)
    notes: list[str] = []
    if kind is not None:
        notes += [_apply_size(db, params, kind), _resize_note(db)]
    if params.title is not None and not params.title.strip():
        _remove_layout_title(db)
    elif params.title is not None:
        _set_layout_title(db, params.title)
        if not _has_title_zone(db):
            notes.append(_TITLE_NOT_SHOWN)
    head = f"Modified dashboard '{name}'."
    # Last: the steps above name the dashboard by its old name
    if new_name != name:
        notes.append(_rename_board(root, db, new_name))
        head = f"Modified dashboard '{name}' → '{new_name}'."

    if _tree_hash(tree) == before:
        return _reply(f"No change: dashboard '{name}' already looks like this.")
    _store_workbook(params.filepath, tree)
    return _reply(head, *notes)


class RemoveDashboardInput(BaseModel):
    """Input for removing a dashboard."""

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard to remove")


@mcp.tool(
    name="tableau_remove_dashboard",
    description=(
        "Remove a dashboard with its window, device layouts, preview image"
        " and the actions that name it."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_remove_dashboard(params: RemoveDashboardInput) -> str:
    """Remove a dashboard with its window, preview image and actions.

    Returns:
        One line naming what was removed besides the dashboard.

    Raises:
        ToolFailure: If the dashboard is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    # Remove dashboard element
    dashboards = root.find("dashboards")
    if dashboards is None:
        raise ToolFailure("No dashboards section in workbook.")

    removed = False
    for db in dashboards.findall("dashboard"):
        if db.get("name") == params.dashboard_name:
            dashboards.remove(db)
            removed = True
            break

    if not removed:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")
    # The schema requires at least one dashboard in <dashboards>
    if len(dashboards) == 0:
        root.remove(dashboards)

    # A worksheet may share the name; its window has class "worksheet".
    window = False
    windows = root.find("windows")
    if windows is not None:
        for win in windows.findall("window"):
            if (
                win.get("class") == "dashboard"
                and win.get("name") == params.dashboard_name
            ):
                windows.remove(win)
                window = True
                break

    actions = _remove_dashboard_actions(root, params.dashboard_name)
    preview = bool(_remove_thumbnails(root, [params.dashboard_name]))

    _store_workbook(params.filepath, tree)
    items = ["window" if window else "", _count(actions, "action")]
    return _reply(
        f"Removed dashboard '{params.dashboard_name}'.",
        _also("removed", [*items, "preview image" if preview else ""]),
    )
