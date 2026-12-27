"""MCP tools that place, size and arrange zones on dashboards."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_sizing import _in_flow, _resize_note, _set_child_size
from tableau_local_mcp.dashboard_xml import (
    _add_formatted_text,
    _add_zone,
    _check_color,
    _check_dashboard_size,
    _check_font,
    _check_zone,
    _dashboard_size,
    _dashboard_zones,
    _edge_notes,
    _find_dashboard,
    _has_text,
    _has_title_zone,
    _quick_filter_param,
    _set_fixed_size,
    _set_layout_title,
)
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_order import _zone_kind


class AddDashboardObjectInput(BaseModel):
    """Input for adding a non-worksheet object to a dashboard."""

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    object_type: str = Field(
        ..., description="Object type: 'text', 'blank', 'image', 'web', 'title'"
    )
    text_content: str | None = Field(
        default=None,
        description="For 'text'/'title': the text content (supports <b>, <i> tags)",
    )
    url: str | None = Field(default=None, description="For 'web'/'image': the URL")
    x: int = Field(default=0, description="X position, 0-100000")
    y: int = Field(default=0, description="Y position, 0-100000")
    w: int = Field(default=100000, description="Width, 1-100000")
    h: int = Field(default=10000, description="Height, 1-100000")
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
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_add_dashboard_object(params: AddDashboardObjectInput) -> str:
    """Add a text, title, blank, image or web zone to a dashboard.

    Returns:
        One line with the new zone's id, plus a note on a zone over the edge.

    Raises:
        ToolFailure: If the dashboard is not found, the object type is unknown or
            lacks its url, a text object has no text or another object has text, or
            the dashboard already has a title; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _find_dashboard(root, params.dashboard_name)
    if db is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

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
        raise ToolFailure(
            f"Unknown object type '{obj_type}'. Use: text, title, blank, image, web"
        )
    if obj_type in ("image", "web") and not params.url:
        raise ToolFailure(f"object_type '{obj_type}' needs url.")
    text = params.text_content or ""
    if obj_type == "text" and not _has_text(text):
        raise ToolFailure(
            "object_type 'text' needs text_content;"
            " for an empty area use object_type 'blank'."
        )
    if obj_type in ("blank", "image", "web") and _has_text(text):
        raise ToolFailure(
            f"object_type '{obj_type}' takes no text_content;"
            " use object_type 'text' for text."
        )
    if obj_type == "title" and _has_title_zone(db):
        raise ToolFailure(
            f"Dashboard '{params.dashboard_name}' already has a title;"
            " change its text with tableau_modify_dashboard."
        )
    if params.background_color is not None:
        _check_color(params.background_color)
    _check_font(params.font_size, params.font_color)
    _check_zone(params.x, params.y, params.w, params.h)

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
    notes = _edge_notes([zone])

    if obj_type == "text":
        _add_formatted_text(zone, text, params.font_size, params.font_color)
    elif obj_type == "title":
        runs = db.findall("layout-options/title/formatted-text/run")
        if not params.text_content and any(r.text for r in runs):
            # The title text set before the zone existed is what the zone shows;
            # bold, italic and font name stay, the font values were checked above.
            for run in runs:
                if params.font_size is not None:
                    run.set("fontsize", params.font_size)
                if params.font_color is not None:
                    run.set("fontcolor", params.font_color)
        else:
            _set_layout_title(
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
    return _reply(
        f"Added {obj_type} zone {new_id} to '{db.get('name', params.dashboard_name)}'.",
        notes,
    )


class AddDashboardFilterInput(BaseModel):
    """Input for adding a quick filter card to a dashboard."""

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    worksheet_name: str = Field(..., description="Worksheet that contains the filter")
    field_name: str = Field(
        ...,
        description="Field name to show as quick filter (e.g., 'Region', 'Category')",
    )
    x: int = Field(default=0, description="X position, 0-100000")
    y: int = Field(default=0, description="Y position, 0-100000")
    w: int = Field(default=20000, description="Width, 1-100000")
    h: int = Field(default=50000, description="Height, 1-100000")


@mcp.tool(
    name="tableau_add_dashboard_filter",
    description="Add a quick filter card to a dashboard, exposing a worksheet filter as an interactive control.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_add_dashboard_filter(params: AddDashboardFilterInput) -> str:
    """Add a quick filter zone for a worksheet field to a dashboard.

    Returns:
        One line with the new zone's id, plus a note on a zone over the edge.

    Raises:
        ToolFailure: If the dashboard or worksheet is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _find_dashboard(root, params.dashboard_name)
    if db is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

    ws = None
    for w in root.findall(".//worksheet"):
        if w.get("name") == params.worksheet_name:
            ws = w
            break
    if ws is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' not found.")

    param = _quick_filter_param(root, ws, params.field_name)
    _check_zone(params.x, params.y, params.w, params.h)

    zones = _dashboard_zones(db)
    zone = _add_zone(
        zones,
        zones,
        params.x,
        params.y,
        params.w,
        params.h,
        {"name": params.worksheet_name, "type-v2": "filter", "param": param},
    )
    new_id = zone.get("id")
    notes = _edge_notes([zone])

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Added filter zone {new_id} to '{db.get('name', params.dashboard_name)}'.",
        notes,
    )


class AddDashboardContainerInput(BaseModel):
    """Input for adding a layout container to a dashboard."""

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    container_type: str = Field(
        ..., description="Container type: 'horizontal' or 'vertical'"
    )
    x: int = Field(default=0, description="X position, 0-100000")
    y: int = Field(default=0, description="Y position, 0-100000")
    w: int = Field(default=80000, description="Width, 1-100000")
    h: int = Field(default=80000, description="Height, 1-100000")


@mcp.tool(
    name="tableau_add_dashboard_container",
    description="Add a horizontal or vertical layout container to a dashboard for organizing worksheet zones.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_add_dashboard_container(params: AddDashboardContainerInput) -> str:
    """Add a horizontal or vertical layout container zone to a dashboard.

    Returns:
        One line with the new zone's id, plus a note on a zone over the edge.

    Raises:
        ToolFailure: If the dashboard is not found or the container type is unknown;
            the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _find_dashboard(root, params.dashboard_name)
    if db is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

    ct = params.container_type.lower()
    if ct not in ("horizontal", "vertical"):
        raise ToolFailure("container_type must be 'horizontal' or 'vertical'.")
    _check_zone(params.x, params.y, params.w, params.h)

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
    notes = _edge_notes([zone])

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Added container zone {new_id} to '{db.get('name', params.dashboard_name)}'.",
        notes,
    )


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
