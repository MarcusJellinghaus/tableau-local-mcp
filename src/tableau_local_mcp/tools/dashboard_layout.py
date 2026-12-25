"""MCP tools that place, size and arrange zones on dashboards."""

import os
from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import _find_column_in_ds, _find_ws_datasource


class AddDashboardObjectInput(BaseModel):
    """Input for adding a non-worksheet object to a dashboard."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    dashboard_name: str = Field(..., description="Name of the dashboard")
    object_type: str = Field(
        ..., description="Object type: 'text', 'blank', 'image', 'web', 'title'"
    )
    text_content: str | None = Field(
        default=None,
        description="For 'text'/'title': the text content (supports <b>, <i> tags)",
    )
    url: str | None = Field(default=None, description="For 'web'/'image': the URL")
    x: int = Field(default=0, description="X position (Tableau units, 0-100000)")
    y: int = Field(default=0, description="Y position")
    w: int = Field(default=100000, description="Width")
    h: int = Field(default=10000, description="Height")
    background_color: str | None = Field(
        default=None, description="Background color (hex)"
    )
    font_size: str | None = Field(default=None, description="Font size for text")
    font_color: str | None = Field(
        default=None, description="Font color (hex) for text"
    )


@mcp.tool(
    name="tableau_add_dashboard_object",
    description=(
        "Add a non-worksheet object to a dashboard: text box, title, blank spacer, "
        "image, or web page. Objects are positioned with x/y/w/h coordinates."
    ),
)
async def tableau_add_dashboard_object(params: AddDashboardObjectInput) -> str:
    """Add a text, title, blank, image or web zone to a dashboard.

    Returns:
        Markdown confirmation with the new zone ID, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        # Find dashboard
        db = None
        for d in root.findall(".//dashboard"):
            if d.get("name") == params.dashboard_name:
                db = d
                break
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        # Find the zones container
        zones = db.find(".//zones")
        if zones is None:
            zones = etree.SubElement(db, "zones")

        # Generate new zone ID
        existing_ids = [
            int(z.get("id", "0"))
            for z in zones.findall(".//zone")
            if z.get("id", "").isdigit()
        ]
        new_id = str(max(existing_ids) + 1) if existing_ids else "100"

        obj_type = params.object_type.lower()

        # Create zone element
        zone = etree.SubElement(zones, "zone")
        zone.set("id", new_id)
        zone.set("x", str(params.x))
        zone.set("y", str(params.y))
        zone.set("w", str(params.w))
        zone.set("h", str(params.h))

        if obj_type == "text":
            zone.set("type", "text")
            zone.set("is-centered", "false")
            if params.text_content:
                ft = etree.SubElement(zone, "formatted-text")
                run = etree.SubElement(ft, "run")
                if params.font_size:
                    run.set("fontsize", params.font_size)
                if params.font_color:
                    run.set("fontcolor", params.font_color)
                run.text = params.text_content

        elif obj_type == "title":
            zone.set("type", "title")
            if params.text_content:
                ft = etree.SubElement(zone, "formatted-text")
                run = etree.SubElement(ft, "run")
                run.set("fontname", "Tableau Semibold")
                run.set("fontsize", params.font_size or "18")
                if params.font_color:
                    run.set("fontcolor", params.font_color)
                run.text = params.text_content

        elif obj_type == "blank":
            zone.set("type", "empty")

        elif obj_type == "image":
            zone.set("type", "bitmap")
            if params.url:
                zone.set("image", params.url)

        elif obj_type == "web":
            zone.set("type", "web")
            if params.url:
                zone.set("url", params.url)

        else:
            return f"Error: Unknown object type '{obj_type}'. Use: text, title, blank, image, web"

        if params.background_color:
            zone.set("background-color", params.background_color)

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Added **{obj_type}** object to dashboard **{params.dashboard_name}**\n\n"
            f"**Zone ID:** {new_id}\n"
            f"**Position:** ({params.x}, {params.y}) {params.w}×{params.h}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class AddDashboardFilterInput(BaseModel):
    """Input for adding a quick filter card to a dashboard."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    dashboard_name: str = Field(..., description="Name of the dashboard")
    worksheet_name: str = Field(..., description="Worksheet that contains the filter")
    field_name: str = Field(
        ...,
        description="Field name to show as quick filter (e.g., 'Region', 'Category')",
    )
    x: int = Field(default=0, description="X position for the filter card")
    y: int = Field(default=0, description="Y position")
    w: int = Field(default=20000, description="Width")
    h: int = Field(default=50000, description="Height")


@mcp.tool(
    name="tableau_add_dashboard_filter",
    description="Add a quick filter card to a dashboard, exposing a worksheet filter as an interactive control.",
)
async def tableau_add_dashboard_filter(params: AddDashboardFilterInput) -> str:
    """Add a quick filter zone for a worksheet field to a dashboard.

    Returns:
        Markdown confirmation with the new zone ID, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        db = None
        for d in root.findall(".//dashboard"):
            if d.get("name") == params.dashboard_name:
                db = d
                break
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        # Resolve field reference
        ds, ds_name = _find_ws_datasource(root, ws)
        col = _find_column_in_ds(ds, params.field_name)
        if col is None:
            return f"Error: Field '{params.field_name}' not found."
        col_name = col.get("name", "").strip("[]")
        qualified = f"[{ds_name}].[none:{col_name}:nk]"

        # Add filter zone to dashboard
        zones = db.find(".//zones")
        if zones is None:
            zones = etree.SubElement(db, "zones")

        existing_ids = [
            int(z.get("id", "0"))
            for z in zones.findall(".//zone")
            if z.get("id", "").isdigit()
        ]
        new_id = str(max(existing_ids) + 1) if existing_ids else "100"

        zone = etree.SubElement(zones, "zone")
        zone.set("h", str(params.h))
        zone.set("id", new_id)
        zone.set("name", params.worksheet_name)
        zone.set("type-v2", "filter")
        zone.set("w", str(params.w))
        zone.set("x", str(params.x))
        zone.set("y", str(params.y))
        zone.set("param", qualified)

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Added quick filter **{params.field_name}** to dashboard **{params.dashboard_name}**\n\n"
            f"**Source:** {params.worksheet_name}\n"
            f"**Zone ID:** {new_id}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class AddDashboardContainerInput(BaseModel):
    """Input for adding a layout container to a dashboard."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    dashboard_name: str = Field(..., description="Name of the dashboard")
    container_type: str = Field(
        ..., description="Container type: 'horizontal' or 'vertical'"
    )
    x: int = Field(default=0, description="X position")
    y: int = Field(default=0, description="Y position")
    w: int = Field(default=80000, description="Width")
    h: int = Field(default=80000, description="Height")


@mcp.tool(
    name="tableau_add_dashboard_container",
    description="Add a horizontal or vertical layout container to a dashboard for organizing worksheet zones.",
)
async def tableau_add_dashboard_container(params: AddDashboardContainerInput) -> str:
    """Add a horizontal or vertical layout container zone to a dashboard.

    Returns:
        Markdown confirmation with the new zone ID, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        db = None
        for d in root.findall(".//dashboard"):
            if d.get("name") == params.dashboard_name:
                db = d
                break
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        ct = params.container_type.lower()
        if ct not in ("horizontal", "vertical"):
            return "Error: container_type must be 'horizontal' or 'vertical'."

        zones = db.find(".//zones")
        if zones is None:
            zones = etree.SubElement(db, "zones")

        existing_ids = [
            int(z.get("id", "0"))
            for z in zones.findall(".//zone")
            if z.get("id", "").isdigit()
        ]
        new_id = str(max(existing_ids) + 1) if existing_ids else "100"

        zone = etree.SubElement(zones, "zone")
        zone.set("h", str(params.h))
        zone.set("id", new_id)
        zone.set("is-fixed", "false")
        zone.set("type-v2", "layout-flow")
        zone.set("w", str(params.w))
        zone.set("x", str(params.x))
        zone.set("y", str(params.y))

        if ct == "horizontal":
            zone.set("layoutDirection", "horizontal")
        else:
            zone.set("layoutDirection", "vertical")

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Added **{ct}** container to **{params.dashboard_name}**\n\n"
            f"**Zone ID:** {new_id} (use to add child zones)\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetDashboardLayoutInput(BaseModel):
    """Input for moving or resizing a dashboard zone."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    dashboard_name: str = Field(..., description="Name of the dashboard")
    zone_id: str | None = Field(
        default=None,
        description="Zone ID to reposition/resize. Get from tableau_analyze_visuals.",
    )
    zone_name: str | None = Field(
        default=None, description="Or: worksheet/object name to find the zone"
    )
    x: int | None = Field(default=None, description="New X position")
    y: int | None = Field(default=None, description="New Y position")
    w: int | None = Field(default=None, description="New width")
    h: int | None = Field(default=None, description="New height")


@mcp.tool(
    name="tableau_set_dashboard_layout",
    description="Reposition or resize a zone in a dashboard. Specify zone by ID or worksheet name.",
)
async def tableau_set_dashboard_layout(params: SetDashboardLayoutInput) -> str:
    """Move or resize a dashboard zone found by ID or name.

    Returns:
        Markdown list of the changes, a no-change notice, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        db = None
        for d in root.findall(".//dashboard"):
            if d.get("name") == params.dashboard_name:
                db = d
                break
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        # Find the target zone
        target_zone = None
        for zone in db.findall(".//zone"):
            if params.zone_id and zone.get("id") == params.zone_id:
                target_zone = zone
                break
            if params.zone_name and zone.get("name") == params.zone_name:
                target_zone = zone
                break

        if target_zone is None:
            identifier = params.zone_id or params.zone_name
            avail = [
                (z.get("id", "?"), z.get("name", "")) for z in db.findall(".//zone")
            ]
            avail_str = ", ".join(f"id={a[0]} name={a[1]}" for a in avail[:15])
            return f"Error: Zone '{identifier}' not found.\nAvailable: {avail_str}"

        changes = []
        if params.x is not None:
            target_zone.set("x", str(params.x))
            changes.append(f"X → {params.x}")
        if params.y is not None:
            target_zone.set("y", str(params.y))
            changes.append(f"Y → {params.y}")
        if params.w is not None:
            target_zone.set("w", str(params.w))
            changes.append(f"W → {params.w}")
        if params.h is not None:
            target_zone.set("h", str(params.h))
            changes.append(f"H → {params.h}")

        if not changes:
            return "No layout changes specified."

        zone_label = params.zone_id or params.zone_name
        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Updated layout for zone **{zone_label}** in **{params.dashboard_name}**\n\n"
            + "\n".join(f"- {c}" for c in changes)
            + "\n\n"
            "**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetDashboardDeviceInput(BaseModel):
    """Input for setting a dashboard's size mode."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    dashboard_name: str = Field(..., description="Name of the dashboard")
    size_type: str = Field(default="fixed", description="'fixed', 'automatic', 'range'")
    width: int | None = Field(default=None, description="Width in pixels (for fixed)")
    height: int | None = Field(default=None, description="Height in pixels (for fixed)")
    min_width: int | None = Field(default=None, description="Min width (for range)")
    max_width: int | None = Field(default=None, description="Max width (for range)")
    min_height: int | None = Field(default=None, description="Min height (for range)")
    max_height: int | None = Field(default=None, description="Max height (for range)")


@mcp.tool(
    name="tableau_set_dashboard_size",
    description="Set the dashboard size mode: fixed (specific pixels), automatic (fits window), or range (min/max bounds).",
)
async def tableau_set_dashboard_size(params: SetDashboardDeviceInput) -> str:
    """Set a dashboard's size mode to fixed, automatic or range.

    Returns:
        Markdown confirmation with the new size, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        db = None
        for d in root.findall(".//dashboard"):
            if d.get("name") == params.dashboard_name:
                db = d
                break
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        size = db.find("size")
        if size is None:
            size = etree.SubElement(db, "size")

        st = params.size_type.lower()
        if st == "fixed":
            w = params.width or 1000
            h = params.height or 800
            size.set("maxheight", str(h))
            size.set("maxwidth", str(w))
            size.set("minheight", str(h))
            size.set("minwidth", str(w))
            desc = f"Fixed {w}×{h}"
        elif st == "automatic":
            # Remove fixed constraints
            for attr in ["maxheight", "maxwidth", "minheight", "minwidth"]:
                if attr in size.attrib:
                    del size.attrib[attr]
            size.set("sizing-mode", "automatic")
            desc = "Automatic"
        elif st == "range":
            if params.min_width:
                size.set("minwidth", str(params.min_width))
            if params.max_width:
                size.set("maxwidth", str(params.max_width))
            if params.min_height:
                size.set("minheight", str(params.min_height))
            if params.max_height:
                size.set("maxheight", str(params.max_height))
            size.set("sizing-mode", "range")
            desc = f"Range {params.min_width or '?'}–{params.max_width or '?'} × {params.min_height or '?'}–{params.max_height or '?'}"
        else:
            return "Error: size_type must be 'fixed', 'automatic', or 'range'."

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Set dashboard size on **{params.dashboard_name}** → **{desc}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class BuildLayoutTreeInput(BaseModel):
    """Input for building a hierarchical dashboard layout tree."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    dashboard_name: str = Field(
        ..., description="Name of the dashboard to rebuild", min_length=1
    )
    layout_tree: dict[Any, Any] = Field(
        ...,
        description=(
            "A dictionary representing the root container. "
            "Example: {'type': 'vert', 'children': [{'type': 'worksheet', 'name': 'Sales'}, {'type': 'filter', 'name': 'Region'}]}"
        ),
    )


@mcp.tool(
    name="tableau_build_layout_tree",
    annotations=ToolAnnotations(
        title="Build Hierarchical Layout Tree", readOnlyHint=False
    ),
)
async def tableau_build_layout_tree(params: BuildLayoutTreeInput) -> str:
    """Rebuild a dashboard's layout using a hierarchical tree structure.

    Replaces the entire <zones> structure of an existing dashboard with
    a nested tree of 'vert' and 'horz' containers, worksheets, and filters.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        dash = None
        for d in root.findall(".//dashboard"):
            if d.get("name") == params.dashboard_name:
                dash = d
                break
        if dash is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        old_zones = dash.find("zones")
        if old_zones is not None:
            dash.remove(old_zones)

        zones = etree.SubElement(dash, "zones")
        next_id = [1000]  # Start high to avoid conflicts

        def _build_zone(
            node: dict[str, Any], parent: etree._Element, next_id_ref: list[int]
        ) -> None:
            zone_type = node.get("type", "vert")
            z = etree.SubElement(parent, "zone")
            z.set("id", str(next_id_ref[0]))
            next_id_ref[0] += 1

            # Width/Height optionally
            if "w" in node:
                z.set("w", str(node["w"]))
            if "h" in node:
                z.set("h", str(node["h"]))
            if "x" in node:
                z.set("x", str(node["x"]))
            if "y" in node:
                z.set("y", str(node["y"]))

            if zone_type in ("vert", "horz"):
                z.set("type-v2", "layout-flow")
                z.set("param", zone_type)
                for child in node.get("children", []):
                    _build_zone(child, z, next_id_ref)
            elif zone_type == "worksheet":
                z.set("type-v2", "layout-basic")
                if "name" in node:
                    z.set("name", node["name"])
            elif zone_type == "filter":
                z.set("type-v2", "filter")
                if "worksheet" in node:
                    z.set("name", node["worksheet"])
                if "field" in node:
                    z.set("param", f"[none:{node['field']}:nk]")
            elif zone_type == "text":
                z.set("type-v2", "text")
                fmt = etree.SubElement(z, "formatted-text")
                run = etree.SubElement(fmt, "run")
                run.text = node.get("text", "")
            else:
                z.set("type-v2", "empty")

        # Tree root should normally be a layout-flow
        _build_zone(params.layout_tree, zones, next_id)

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"Successfully built layout tree for dashboard '{params.dashboard_name}'.\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error building layout tree: {type(e).__name__}: {e}"
