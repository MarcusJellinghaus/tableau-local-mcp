"""MCP tools that create, modify, rename, remove and list dashboards."""

from lxml import etree
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import (
    _add_zone,
    _dashboard_size,
    _dashboard_zones,
    _find_dashboard,
)
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook, _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import _WORKBOOK_ORDER, _insert_in_order


class DashboardZoneInput(BaseModel):
    """Placement of one worksheet on the new dashboard."""

    worksheet_name: str = Field(..., description="Name of existing worksheet to place")
    x: int = Field(default=0, description="X position (0-100000 range, Tableau units)")
    y: int = Field(default=0, description="Y position (0-100000 range)")
    w: int = Field(default=100000, description="Width (0-100000 range)")
    h: int = Field(default=100000, description="Height (0-100000 range)")


class CreateDashboardInput(BaseModel):
    """Input for creating a dashboard."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    dashboard_name: str = Field(
        ..., description="Name for the new dashboard", min_length=1
    )
    width: int = Field(default=1200, description="Dashboard width in pixels")
    height: int = Field(default=900, description="Dashboard height in pixels")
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
)
async def tableau_create_dashboard(params: CreateDashboardInput) -> str:
    """Create a dashboard with worksheet zones.

    Returns:
        Markdown confirmation, or an error message.
    """
    layout = params.layout.lower()
    if layout not in ("vertical", "horizontal", "custom"):
        return "Error: layout must be 'vertical', 'horizontal' or 'custom'."
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()
        nsmap = {"user": "http://www.tableausoftware.com/xml/user"}

        # Check if dashboard name already exists
        for d in root.findall(".//dashboard"):
            if d.get("name") == params.dashboard_name:
                return f"Error: Dashboard '{params.dashboard_name}' already exists."

        # Validate worksheets exist
        existing_ws = {ws.get("name") for ws in root.findall(".//worksheet")}
        for wz in params.worksheets:
            if wz.worksheet_name not in existing_ws:
                available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
                return f"Error: Worksheet '{wz.worksheet_name}' not found. Available: {', '.join(available)}"

        dashboards_container = root.find("dashboards")
        if dashboards_container is None:
            dashboards_container = _insert_in_order(root, "dashboards", _WORKBOOK_ORDER)

        # Create dashboard element
        dash = etree.SubElement(dashboards_container, "dashboard", nsmap=nsmap)
        dash.set("name", params.dashboard_name)
        dash.set("enable-sort-zone-taborder", "true")

        # Layout options (title)
        if params.title and params.show_title:
            lo = etree.SubElement(dash, "layout-options")
            title_elem = etree.SubElement(lo, "title")
            ft = etree.SubElement(title_elem, "formatted-text")
            run = etree.SubElement(ft, "run")
            run.set("fontalignment", "0")
            run.text = params.title

        # Style
        etree.SubElement(dash, "style")

        # Size
        size = etree.SubElement(dash, "size")
        size.set("maxheight", str(params.height))
        size.set("maxwidth", str(params.width))
        size.set("minheight", str(params.height))
        size.set("minwidth", str(params.width))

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
            win.set("name", params.dashboard_name)

            # Add viewpoints (always required by DTD sequence)
            viewpoints = etree.SubElement(win, "viewpoints")
            if params.worksheets:
                for wz in params.worksheets:
                    vp = etree.SubElement(viewpoints, "viewpoint")
                    vp.set("name", wz.worksheet_name)

            # DTD requires: (viewpoints, active, device-preview, simple-id)
            active = etree.SubElement(win, "active")
            active.set("id", "-1")

            # device-preview
            etree.SubElement(win, "device-preview")

            # Simple ID (must be the VERY LAST child of window before the closing tag,
            # but currently Tableau places simple-id on the window element itself)
            import uuid

            simple_id = etree.SubElement(win, "simple-id")
            simple_id.set("uuid", "{" + str(uuid.uuid4()).upper() + "}")

        ws_list = ", ".join(wz.worksheet_name for wz in params.worksheets) or "none"
        _store_workbook(params.filepath, tree)
        return (
            f"✅ Created dashboard **{params.dashboard_name}**\n\n"
            f"**Size:** {params.width} × {params.height}\n"
            f"**Layout:** {layout}\n"
            f"**Worksheets:** {ws_list}\n"
            f"**Zones created:** {zone_id_counter - 2}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class ModifyDashboardInput(BaseModel):
    """Input for changing a dashboard's size, title or zones."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    dashboard_name: str = Field(..., description="Name of the dashboard")
    new_width: int | None = Field(
        default=None, description="New dashboard width in pixels"
    )
    new_height: int | None = Field(
        default=None, description="New dashboard height in pixels"
    )
    add_worksheet: str | None = Field(
        default=None, description="Worksheet name to add to the dashboard"
    )
    add_ws_x: int = Field(default=0, description="X position for added worksheet")
    add_ws_y: int = Field(default=0, description="Y position for added worksheet")
    add_ws_w: int = Field(default=100000, description="Width for added worksheet")
    add_ws_h: int = Field(default=50000, description="Height for added worksheet")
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
)
async def tableau_modify_dashboard(params: ModifyDashboardInput) -> str:
    """Resize a dashboard, add or remove a zone, or set its title.

    Returns:
        Markdown list of the changes, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        db = _find_dashboard(root, params.dashboard_name)
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        changes = []

        # Resize
        if params.new_width is not None:
            size = _dashboard_size(db)
            size.set("maxwidth", str(params.new_width))
            size.set("minwidth", str(params.new_width))
            changes.append(f"Width → {params.new_width}px")

        if params.new_height is not None:
            size = _dashboard_size(db)
            size.set("maxheight", str(params.new_height))
            size.set("minheight", str(params.new_height))
            changes.append(f"Height → {params.new_height}px")

        # Add worksheet
        if params.add_worksheet:
            # Verify worksheet exists
            ws_found = False
            for w in root.findall(".//worksheet"):
                if w.get("name") == params.add_worksheet:
                    ws_found = True
                    break
            if not ws_found:
                return f"Error: Worksheet '{params.add_worksheet}' not found."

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
            new_id = zone.get("id")
            changes.append(f"Added worksheet '{params.add_worksheet}' (zone {new_id})")

        # Remove zone: only the dashboard's own zones, not those of its devicelayouts
        if params.remove_zone_id:
            removed = False
            own_zones = db.find("zones")
            candidates = list(own_zones.iter("zone")) if own_zones is not None else []
            for zone in candidates:
                if zone.get("id") == params.remove_zone_id:
                    parent = zone.getparent()
                    if parent is not None:
                        parent.remove(zone)
                    removed = True
                    changes.append(f"Removed zone {params.remove_zone_id}")
                    break
            if not removed:
                return (
                    f"Error: Zone '{params.remove_zone_id}' not found "
                    f"in dashboard '{params.dashboard_name}'."
                )

        # Title
        if params.title is not None:
            title_elem = db.find("title")
            if title_elem is None:
                title_elem = etree.SubElement(db, "title")
            # Clear existing
            for child in list(title_elem):
                title_elem.remove(child)
            ft = etree.SubElement(title_elem, "formatted-text")
            run = etree.SubElement(ft, "run")
            run.set("fontname", "Tableau Semibold")
            run.set("fontsize", "18")
            run.text = params.title
            changes.append(f"Title → '{params.title}'")

        if not changes:
            return "No changes specified."

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Modified dashboard **{params.dashboard_name}**\n\n"
            + "\n".join(f"- {c}" for c in changes)
            + "\n\n"
            "**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class RenameDashboardInput(BaseModel):
    """Input for renaming a dashboard."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    old_name: str = Field(..., description="Current dashboard name")
    new_name: str = Field(..., description="New dashboard name")


@mcp.tool(
    name="tableau_rename_dashboard",
    description="Rename a dashboard and update all references (windows, actions).",
)
async def tableau_rename_dashboard(params: RenameDashboardInput) -> str:
    """Rename a dashboard and the windows and actions that refer to it.

    Returns:
        Markdown confirmation with the reference count, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        dashboards = root.findall(".//dashboard")
        target = next(
            (db for db in dashboards if db.get("name") == params.old_name), None
        )
        if target is None:
            return f"Error: Dashboard '{params.old_name}' not found."

        # Tableau treats names case-insensitively; the target itself is skipped
        # so renaming to its own name or a case variant of it stays allowed.
        for db in dashboards:
            if (
                db is not target
                and db.get("name", "").lower() == params.new_name.lower()
            ):
                return f"Error: A dashboard named '{params.new_name}' already exists."

        target.set("name", params.new_name)
        updated = 1

        # Update window reference
        for win in root.findall(".//window"):
            if win.get("name") == params.old_name:
                win.set("name", params.new_name)
                updated += 1

        # Update actions that reference this dashboard
        for action in root.findall(".//action"):
            for src in action.findall(".//source"):
                if src.get("dashboard") == params.old_name:
                    src.set("dashboard", params.new_name)
                    updated += 1
            for cmd in action.findall(".//command"):
                for p in cmd.findall("param"):
                    if p.get("name") == "target" and p.get("value") == params.old_name:
                        p.set("value", params.new_name)
                        updated += 1

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Renamed dashboard **{params.old_name}** → **{params.new_name}**\n\n"
            f"**Updated {updated} references.**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class RemoveDashboardInput(BaseModel):
    """Input for removing a dashboard."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    dashboard_name: str = Field(..., description="Name of the dashboard to remove")


@mcp.tool(
    name="tableau_remove_dashboard",
    description="Remove a dashboard from the workbook, including its window entry and device layouts.",
)
async def tableau_remove_dashboard(params: RemoveDashboardInput) -> str:
    """Remove a dashboard and its window entry.

    Returns:
        Markdown confirmation, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        # Remove dashboard element
        dashboards = root.find("dashboards")
        if dashboards is None:
            return "Error: No dashboards section in workbook."

        removed = False
        for db in dashboards.findall("dashboard"):
            if db.get("name") == params.dashboard_name:
                dashboards.remove(db)
                removed = True
                break

        if not removed:
            return f"Error: Dashboard '{params.dashboard_name}' not found."
        # The schema requires at least one dashboard in <dashboards>
        if len(dashboards) == 0:
            root.remove(dashboards)

        # Remove window entry
        windows = root.find("windows")
        if windows is not None:
            for win in windows.findall("window"):
                if win.get("name") == params.dashboard_name:
                    windows.remove(win)
                    break

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Removed dashboard **{params.dashboard_name}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class ListDashboardsInput(BaseModel):
    """Input for listing a workbook's dashboards."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )


@mcp.tool(
    name="tableau_list_dashboards",
    description="List all dashboards in a workbook with size and zone info.",
)
async def tableau_list_dashboards(params: ListDashboardsInput) -> str:
    """List the workbook's dashboards with size and zone counts.

    Returns:
        Markdown list of dashboards, or a message that there are none.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()

        dashboards = root.findall(".//dashboard")
        if not dashboards:
            return "No dashboards found."

        lines = [f"**Dashboards ({len(dashboards)}):**\n"]
        for db in dashboards:
            name = db.get("name", "?")
            size = db.find("size")
            w = size.get("maxwidth", "?") if size is not None else "?"
            h = size.get("maxheight", "?") if size is not None else "?"
            own_zones = db.find("zones")
            zones = list(own_zones.iter("zone")) if own_zones is not None else []
            ws_zones = [z for z in zones if z.get("name") and not z.get("type-v2")]
            lines.append(
                f"- **{name}** ({w}×{h}, {len(ws_zones)} worksheet zones, {len(zones)} total zones)"
            )

        return "\n".join(lines)
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
