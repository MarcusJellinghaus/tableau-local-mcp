"""MCP tools that create, modify, rename, remove and list dashboards."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, Field

from tableau_local_mcp.action_xml import (
    _remove_dashboard_actions,
    _rename_dashboard_refs,
)
from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_layout_xml import (
    _format_dashboard_overview,
    _format_zone_block,
    _read_dashboard,
)
from tableau_local_mcp.dashboard_xml import (
    _add_viewpoint,
    _add_zone,
    _check_dashboard_size,
    _check_zone,
    _dashboard_size,
    _dashboard_zones,
    _edge_notes,
    _find_dashboard,
    _has_title_zone,
    _set_fixed_size,
    _set_layout_title,
)
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _also, _count, _reply
from tableau_local_mcp.reply_stop import _fit
from tableau_local_mcp.sheet_refs import _remove_thumbnails, _rename_thumbnails
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.worksheet_xml import _apply_hidden_titles
from tableau_local_mcp.xml_helpers import _check_sheet_name
from tableau_local_mcp.xml_order import _WORKBOOK_ORDER, _insert_in_order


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
        description="Auto-layout mode: 'vertical' (stack top-to-bottom), 'horizontal' (side-by-side), 'custom' (use x/y/w/h from each zone)",
    )
    title: str | None = Field(default=None, description="Dashboard title text")
    show_title: bool = Field(default=True, description="Show the dashboard title")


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
        tableau_analyze_visuals shows them), then a line of notes, if any.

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
    else:
        # Create flow container based on layout
        if layout in ("vertical", "horizontal"):
            flow_zone = etree.SubElement(root_zone, "zone")
            flow_zone.set("h", "100000")
            flow_zone.set("id", str(zone_id_counter))
            flow_dir = "vert" if layout == "vertical" else "horz"
            flow_zone.set("param", flow_dir)
            flow_zone.set("type-v2", "layout-flow")
            flow_zone.set("w", "100000")
            flow_zone.set("x", "0")
            flow_zone.set("y", "0")
            zone_id_counter += 1

            # Title zone at top
            if params.show_title:
                title_zone = etree.SubElement(flow_zone, "zone")
                title_zone.set("h", "6000")
                title_zone.set("id", str(zone_id_counter))
                title_zone.set("type-v2", "title")
                title_zone.set("w", "100000")
                title_zone.set("x", "0")
                title_zone.set("y", "0")
                zone_id_counter += 1

            # Auto-calculate positions
            n = len(params.worksheets)
            for i, wz in enumerate(params.worksheets):
                ws_zone = etree.SubElement(flow_zone, "zone")

                if layout == "vertical":
                    zone_h = (94000 if params.show_title else 100000) // n
                    ws_zone.set("h", str(zone_h))
                    ws_zone.set("w", "100000")
                    ws_zone.set("x", "0")
                    ws_zone.set(
                        "y", str(i * zone_h + (6000 if params.show_title else 0))
                    )
                else:
                    zone_w = 100000 // n
                    ws_zone.set("h", "94000" if params.show_title else "100000")
                    ws_zone.set("w", str(zone_w))
                    ws_zone.set("x", str(i * zone_w))
                    ws_zone.set("y", "6000" if params.show_title else "0")

                ws_zone.set("id", str(zone_id_counter))
                ws_zone.set("name", wz.worksheet_name)
                zone_id_counter += 1

        elif layout == "custom":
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

    # Dashboard Simple ID
    import uuid

    dash_sid = etree.SubElement(dash, "simple-id")
    dash_sid.set("uuid", "{" + str(uuid.uuid4()).upper() + "}")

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

        # Simple ID (must be the VERY LAST child of window before the closing tag,
        # but currently Tableau places simple-id on the window element itself)
        simple_id = etree.SubElement(win, "simple-id")
        simple_id.set("uuid", "{" + str(uuid.uuid4()).upper() + "}")

    _apply_hidden_titles(root, zones.iter("zone"))
    title_note = (
        "Title set, but not shown (show_title=false)."
        if params.title and not params.show_title
        else ""
    )
    notes = _reply("", title_note, _edge_notes(zones.iter("zone")))
    zone_block = _format_zone_block(_read_dashboard(root, dash))
    _store_workbook(params.filepath, tree)
    head = _reply(f"Created dashboard '{name}'.")
    return "\n".join(part for part in (head, zone_block, notes) if part)


_TITLE_NOT_SHOWN = (
    "Title set, but not shown: the dashboard has no title zone. Add one with"
    ' tableau_add_dashboard_object (object_type "title") and give x/y/w/h where'
    " there is room."
)


class ModifyDashboardInput(BaseModel):
    """Input for changing a dashboard's size, title or zones."""

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    new_width: int | None = Field(
        default=None, description="New fixed width in pixels, 1-2147483647"
    )
    new_height: int | None = Field(
        default=None, description="New fixed height in pixels, 1-2147483647"
    )
    add_worksheet: str | None = Field(
        default=None, description="Worksheet name to add to the dashboard"
    )
    add_ws_x: int = Field(default=0, description="X of added worksheet, 0-100000")
    add_ws_y: int = Field(default=0, description="Y of added worksheet, 0-100000")
    add_ws_w: int = Field(
        default=100000, description="Width of added worksheet, 1-100000"
    )
    add_ws_h: int = Field(
        default=50000, description="Height of added worksheet, 1-100000"
    )
    remove_zone_id: str | None = Field(
        default=None, description="Zone ID to remove from dashboard"
    )
    title: str | None = Field(default=None, description="Set dashboard title text")


@mcp.tool(
    name="tableau_modify_dashboard",
    description=(
        "Modify an existing dashboard: resize, add/remove worksheet zones, "
        "set title. Use zone IDs from tableau_analyze_visuals."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=False),
)
async def tableau_modify_dashboard(params: ModifyDashboardInput) -> str:
    """Resize a dashboard, add or remove a zone, or set its title.

    Returns:
        One line: the new zone's id, a removed container's inner zones, the
        resulting size, and notes on the title and on a zone over the edge.

    Raises:
        ToolFailure: If the dashboard, worksheet or zone is not found, or no change is
            given; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _find_dashboard(root, params.dashboard_name)
    if db is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

    changed = False
    added = removed_note = size_note = title_note = edge_note = ""

    # Resize: a new size is always fixed
    if params.new_width is not None or params.new_height is not None:
        _check_dashboard_size("new_width", params.new_width)
        _check_dashboard_size("new_height", params.new_height)
        width, height = _set_fixed_size(
            _dashboard_size(db), params.new_width, params.new_height
        )
        size_note = f"Size fixed {width}×{height}."
        changed = True

    # Add worksheet
    if params.add_worksheet:
        # Verify worksheet exists
        ws_found = False
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.add_worksheet:
                ws_found = True
                break
        if not ws_found:
            raise ToolFailure(f"Worksheet '{params.add_worksheet}' not found.")

        _check_zone(
            params.add_ws_x,
            params.add_ws_y,
            params.add_ws_w,
            params.add_ws_h,
            prefix="add_ws_",
        )
        zones = _dashboard_zones(db)
        zone = _add_zone(
            zones,
            zones,
            params.add_ws_x,
            params.add_ws_y,
            params.add_ws_w,
            params.add_ws_h,
            {"name": params.add_worksheet},
        )
        _apply_hidden_titles(root, [zone])
        edge_note = _edge_notes([zone])
        _add_viewpoint(root, params.dashboard_name, params.add_worksheet)
        added = f"Added zone {zone.get('id')}."
        changed = True

    # Remove zone: only the dashboard's own zones, not those of its devicelayouts
    if params.remove_zone_id:
        own_zones = db.find("zones")
        candidates = list(own_zones.iter("zone")) if own_zones is not None else []
        target = next(
            (z for z in candidates if z.get("id") == params.remove_zone_id), None
        )
        if target is None:
            raise ToolFailure(
                f"Zone '{params.remove_zone_id}' not found "
                f"in dashboard '{params.dashboard_name}'."
            )
        inside = _count(len(list(target.iter("zone"))) - 1, "zone")
        if inside:
            removed_note = (
                f"Removed zone {params.remove_zone_id} and {inside} inside it."
            )
        if (parent := target.getparent()) is not None:
            parent.remove(target)
        changed = True

    # Title
    if params.title is not None:
        _set_layout_title(db, params.title)
        if params.title and not _has_title_zone(db):
            title_note = _TITLE_NOT_SHOWN
        changed = True

    if not changed:
        raise ToolFailure("No changes specified.")

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Modified dashboard '{db.get('name', params.dashboard_name)}'.",
        added,
        removed_note,
        size_note,
        title_note,
        edge_note,
    )


class RenameDashboardInput(BaseModel):
    """Input for renaming a dashboard."""

    filepath: WorkbookPath
    old_name: str = Field(..., description="Current dashboard name")
    new_name: str = Field(..., description="New dashboard name")


@mcp.tool(
    name="tableau_rename_dashboard",
    description="Rename a dashboard and update its window, preview image and actions.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_rename_dashboard(params: RenameDashboardInput) -> str:
    """Rename a dashboard and its window, preview image and actions.

    Returns:
        One line naming what was updated besides the dashboard, or ``No change:``
        when the dashboard already has the new name.

    Raises:
        ToolFailure: If the dashboard is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    target = _find_dashboard(root, params.old_name)
    if target is None:
        raise ToolFailure(f"Dashboard '{params.old_name}' not found.")
    old = params.old_name

    # The target is skipped, so a case variant of its own name stays allowed.
    new_name = _check_sheet_name(root, params.new_name, own=target)

    if new_name == old:
        return _reply(f"No change: dashboard '{old}' already has this name.")

    # While the dashboard still has its old name: a worksheet of that name
    # keeps the old previews
    preview = _rename_thumbnails(root, old, new_name)
    target.set("name", new_name)

    # A worksheet may share the name; its window has class "worksheet".
    window = False
    for win in root.findall(".//window"):
        if win.get("class") == "dashboard" and win.get("name") == old:
            win.set("name", new_name)
            window = True

    actions = _rename_dashboard_refs(root, old, new_name)

    _store_workbook(params.filepath, tree)
    items = ["window" if window else "", "preview image" if preview else ""]
    return _reply(
        f"Renamed dashboard '{old}' → '{new_name}'.",
        _also("updated", [*items, _count(actions, "action")]),
    )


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


class ListDashboardsInput(BaseModel):
    """Input for listing a workbook's dashboards."""

    filepath: WorkbookPath


@mcp.tool(
    name="tableau_list_dashboards",
    description=(
        "List the dashboards and stories, one line each: name, size, number of zones"
        " and of worksheet zones."
    ),
    annotations=tool_labels(read_only=True, destructive=False, idempotent=True),
)
async def tableau_list_dashboards(params: ListDashboardsInput) -> str:
    """List the dashboards and stories with their size and zone counts.

    Only the direct children of ``<dashboards>`` are listed: a story holds nested
    copies.

    Returns:
        A count line, then one line per dashboard, ending in ``N of M shown`` when
        the stopping point is reached.
    """
    root = _parse_workbook(params.filepath).getroot()

    dashboards = root.findall("./dashboards/dashboard")
    if not dashboards:
        return "No dashboards found."

    return _fit(
        [_format_dashboard_overview(_read_dashboard(root, db)) for db in dashboards],
        head=f"{len(dashboards)} dashboards",
    )
