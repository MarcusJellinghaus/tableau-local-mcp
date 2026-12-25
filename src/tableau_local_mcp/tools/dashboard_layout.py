"""MCP tools that place, size and arrange zones on dashboards."""

from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import (
    _add_formatted_text,
    _add_zone,
    _check_color,
    _dashboard_size,
    _dashboard_zones,
    _find_dashboard,
    _set_dashboard_title,
    _set_fixed_size,
)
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
    font_size: str | None = Field(
        default=None, description="Font size in points, a whole number such as '12'"
    )
    font_color: str | None = Field(default=None, description="Font color as #RRGGBB")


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

        db = _find_dashboard(root, params.dashboard_name)
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        zones = _dashboard_zones(db)
        obj_type = params.object_type.lower()
        url = params.url or ""
        attrs_by_type = {
            "text": {"type-v2": "text", "is-centered": "false"},
            "title": {"type-v2": "title"},
            "blank": {"type-v2": "empty"},
            "image": {"type-v2": "bitmap", "param": url, "image-file-url": url},
            "web": {"type-v2": "web", "url": url},
        }
        if obj_type not in attrs_by_type:
            return f"Error: Unknown object type '{obj_type}'. Use: text, title, blank, image, web"
        if obj_type in ("image", "web") and not params.url:
            return f"Error: object_type '{obj_type}' needs url."
        if obj_type == "title" and any(
            z.get("type-v2") == "title" for z in zones.iter("zone")
        ):
            return (
                f"Error: Dashboard '{params.dashboard_name}' already has a title;"
                " change its text with tableau_modify_dashboard."
            )
        if params.background_color is not None:
            _check_color(params.background_color)

        zone = _add_zone(
            zones,
            zones,
            params.x,
            params.y,
            params.w,
            params.h,
            attrs_by_type[obj_type],
        )
        new_id = zone.get("id")

        if obj_type == "text" and params.text_content:
            _add_formatted_text(
                zone, params.text_content, params.font_size, params.font_color
            )
        elif obj_type == "title":
            _set_dashboard_title(
                db,
                params.text_content or params.dashboard_name,
                params.font_size,
                params.font_color,
            )

        if params.background_color is not None:
            style = etree.SubElement(zone, "zone-style")
            etree.SubElement(
                style,
                "format",
                attr="background-color",
                value=params.background_color,
            )

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Added **{obj_type}** object to dashboard **{params.dashboard_name}**\n\n"
            f"**Zone ID:** {new_id}\n"
            f"**Position:** ({params.x}, {params.y}) {params.w}×{params.h}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except ValueError as e:
        return f"Error: {e}"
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

        db = _find_dashboard(root, params.dashboard_name)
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

        zones = _dashboard_zones(db)
        zone = _add_zone(
            zones,
            zones,
            params.x,
            params.y,
            params.w,
            params.h,
            {"name": params.worksheet_name, "type-v2": "filter", "param": qualified},
        )
        new_id = zone.get("id")

        _store_workbook(params.filepath, tree)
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

        db = _find_dashboard(root, params.dashboard_name)
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        ct = params.container_type.lower()
        if ct not in ("horizontal", "vertical"):
            return "Error: container_type must be 'horizontal' or 'vertical'."

        zones = _dashboard_zones(db)
        zone = _add_zone(
            zones,
            zones,
            params.x,
            params.y,
            params.w,
            params.h,
            {
                "is-fixed": "false",
                "type-v2": "layout-flow",
                "param": "horz" if ct == "horizontal" else "vert",
            },
        )
        new_id = zone.get("id")

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Added **{ct}** container to **{params.dashboard_name}**\n\n"
            f"**Zone ID:** {new_id}\n\n"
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
        default=None,
        description="Or (not both): worksheet/object name to find the zone",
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

        db = _find_dashboard(root, params.dashboard_name)
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        if (params.zone_id is None) == (params.zone_name is None):
            return "Error: Give either zone_id or zone_name."
        key, identifier = (
            ("id", params.zone_id)
            if params.zone_id is not None
            else ("name", params.zone_name)
        )

        # Only the dashboard's own zones, not those of its devicelayouts
        zones = db.find("zones")
        dashboard_zones = list(zones.iter("zone")) if zones is not None else []
        target_zone = next(
            (z for z in dashboard_zones if z.get(key) == identifier), None
        )

        if target_zone is None:
            avail = [(z.get("id", "?"), z.get("name", "")) for z in dashboard_zones]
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

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Updated layout for zone **{identifier}** in **{params.dashboard_name}**\n\n"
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

        db = _find_dashboard(root, params.dashboard_name)
        if db is None:
            return f"Error: Dashboard '{params.dashboard_name}' not found."

        size = _dashboard_size(db)

        st = params.size_type.lower()
        if st == "fixed":
            w, h = _set_fixed_size(size, params.width, params.height)
            desc = f"Fixed {w}×{h}"
        elif st == "automatic":
            # Remove fixed constraints
            for attr in ["maxheight", "maxwidth", "minheight", "minwidth"]:
                if attr in size.attrib:
                    del size.attrib[attr]
            size.set("sizing-mode", "automatic")
            desc = "Automatic"
        elif st == "range":
            bounds = {
                "minwidth": params.min_width,
                "maxwidth": params.max_width,
                "minheight": params.min_height,
                "maxheight": params.max_height,
            }
            given = {k: v for k, v in bounds.items() if v is not None}
            if not given:
                return (
                    "Error: range needs at least one of min_width, max_width,"
                    " min_height, max_height."
                )
            for lo, hi in (("minwidth", "maxwidth"), ("minheight", "maxheight")):
                if lo in given and hi in given and given[lo] > given[hi]:
                    return f"Error: {lo} must not exceed {hi}."
            # Bounds not given are dropped so no old fixed or range value lingers.
            for key in bounds:
                if key in size.attrib:
                    del size.attrib[key]
            for key, value in given.items():
                size.set(key, str(value))
            size.set("sizing-mode", "range")
            desc = "Range " + ", ".join(f"{k} {v}" for k, v in given.items())
        else:
            return "Error: size_type must be 'fixed', 'automatic', or 'range'."

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Set dashboard size on **{params.dashboard_name}** → **{desc}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except ValueError as e:
        return f"Error: {e}"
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

        _store_workbook(params.filepath, tree)
        return (
            f"Successfully built layout tree for dashboard '{params.dashboard_name}'.\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error building layout tree: {type(e).__name__}: {e}"
