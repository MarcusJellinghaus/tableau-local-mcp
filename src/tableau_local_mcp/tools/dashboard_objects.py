"""MCP tools that add objects, filter cards and containers to dashboards."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import (
    _add_formatted_text,
    _check_color,
    _check_font,
    _check_zone,
    _find_dashboard,
    _has_text,
    _has_title_zone,
    _place_zone,
    _quick_filter_param,
    _refuse_off_board,
    _set_layout_title,
)
from tableau_local_mcp.legend_xml import _legend_attrs, _legend_type
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import _parameter_column


class AddDashboardObjectInput(BaseModel):
    """Input for adding a non-worksheet object to a dashboard."""

    model_config = ConfigDict(extra="forbid")

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    object_type: str = Field(
        ..., description="Object type: 'text', 'blank', 'image', 'web', 'title'"
    )
    text_content: str | None = Field(
        default=None,
        description="For 'text'/'title': the text (<b>, <i> allowed)",
    )
    url: str | None = Field(default=None, description="For 'web'/'image': the URL")
    x: int = Field(default=0, description="X position, 0-100000")
    y: int = Field(default=0, description="Y position, 0-100000")
    w: int = Field(default=100000, description="Width, 1-100000")
    h: int = Field(default=10000, description="Height, 1-100000")
    parent_zone_id: str | None = Field(
        default=None, description="Id of a horz/vert container to place it in"
    )
    background_color: str | None = Field(
        default=None, description="Background color (hex)"
    )
    font_size: str | None = Field(
        default=None, description="Font size in whole points, e.g. '12'"
    )
    font_color: str | None = Field(default=None, description="Font color as #RRGGBB")


@mcp.tool(
    name="tableau_add_dashboard_object",
    description=(
        "Add a text box, title, blank spacer, image or web page to a dashboard. On"
        " top at x/y/w/h, or last in container parent_zone_id, sized only by a given"
        " w/h along it."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_add_dashboard_object(params: AddDashboardObjectInput) -> str:
    """Add a text, title, blank, image or web zone to a dashboard.

    With ``parent_zone_id`` the zone goes to the end of that container, placed and
    sized by ``_place_zone``.

    Returns:
        One line with the new zone's id, plus the notes of ``_place_zone``.

    Raises:
        ToolFailure: If the dashboard is not found, the object type is unknown or
            lacks its url, a text object has no text or another object has text, the
            dashboard already has a title, or ``_place_zone`` refuses the parent or
            finds no room in it; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _find_dashboard(root, params.dashboard_name)
    if db is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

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

    zone, notes = _place_zone(
        root,
        db,
        attrs_by_type[obj_type],
        (params.x, params.y, params.w, params.h),
        params.parent_zone_id,
        params.model_fields_set & {"x", "y", "w", "h"},
    )
    new_id = zone.get("id")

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
        *notes,
    )


class AddDashboardFilterInput(BaseModel):
    """Input for adding a quick filter card to a dashboard."""

    model_config = ConfigDict(extra="forbid")

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    worksheet_name: str | None = Field(
        default=None, description="Worksheet on the dashboard with the filter or legend"
    )
    field_name: str | None = Field(
        default=None,
        description="Field to show as a quick filter, e.g. 'Region'",
    )
    parameter_name: str | None = Field(
        default=None, description="Or a parameter, alone"
    )
    legend_type: str | None = Field(
        default=None,
        description="Or with worksheet_name: 'color', 'size' or 'shape' legend; in a row give w",
    )
    x: int = Field(default=0, description="X position, 0-100000")
    y: int = Field(default=0, description="Y position, 0-100000")
    w: int = Field(default=20000, description="Width, 1-100000")
    h: int = Field(default=50000, description="Height, 1-100000")
    parent_zone_id: str | None = Field(
        default=None,
        description="Id of a horz/vert container: added last, sized by w/h along it",
    )


@mcp.tool(
    name="tableau_add_dashboard_filter",
    description=(
        "Add a quick filter card, a parameter control or a sheet's legend to a dashboard."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_add_dashboard_filter(params: AddDashboardFilterInput) -> str:
    """Add a quick filter, parameter control or legend zone to a dashboard.

    ``worksheet_name`` with ``field_name`` adds the filter card of that worksheet
    filter; ``worksheet_name`` with ``legend_type`` adds the sheet's colour, size or
    shape legend; ``parameter_name`` alone adds a ``paramctrl`` zone for the
    parameter. The same control may be added more than once. With
    ``parent_zone_id`` the zone goes to the end of that container, placed and sized
    by ``_place_zone``.

    Returns:
        One line with the new zone's id, plus the notes of ``_place_zone``.

    Raises:
        ToolFailure: If not exactly one of the three forms is given, the legend type
            is unknown, the dashboard, worksheet, parameter or the sheet's encoding
            of the legend is not found, the worksheet isn't on the dashboard, or
            ``_place_zone`` refuses the parent or finds no room in it; the message
            says why.
    """
    sheet, field, name = params.worksheet_name, params.field_name, params.parameter_name
    legend = params.legend_type
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _find_dashboard(root, params.dashboard_name)
    if db is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

    if name is not None and sheet is None and field is None and legend is None:
        _, column = _parameter_column(root, name)
        attrs = {"type-v2": "paramctrl", "param": f"[Parameters].{column.get('name')}"}
        label = "parameter control"
    elif name is None and sheet is not None and (field is None) != (legend is None):
        ws = next(
            (w for w in root.findall(".//worksheet") if w.get("name") == sheet), None
        )
        if ws is None:
            raise ToolFailure(f"Worksheet '{sheet}' not found.")
        if legend is not None:
            legend_type = _legend_type(legend)
            attrs, label = _legend_attrs(ws, legend_type), f"{legend_type} legend"
        else:
            param = _quick_filter_param(root, ws, field or "")
            attrs = {"name": sheet, "type-v2": "filter", "param": param}
            label = "filter"
        _refuse_off_board(db, sheet)
    else:
        raise ToolFailure(
            "Give parameter_name alone, or worksheet_name with field_name"
            " or with legend_type."
        )
    _check_zone(params.x, params.y, params.w, params.h)

    zone, notes = _place_zone(
        root,
        db,
        attrs,
        (params.x, params.y, params.w, params.h),
        params.parent_zone_id,
        params.model_fields_set & {"x", "y", "w", "h"},
    )
    new_id = zone.get("id")

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Added {label} zone {new_id} to '{db.get('name', params.dashboard_name)}'.",
        *notes,
    )


class AddDashboardContainerInput(BaseModel):
    """Input for adding a layout container to a dashboard."""

    model_config = ConfigDict(extra="forbid")

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    container_type: str = Field(
        ..., description="Container type: 'horizontal' or 'vertical'"
    )
    x: int = Field(default=0, description="X position, 0-100000")
    y: int = Field(default=0, description="Y position, 0-100000")
    w: int = Field(default=80000, description="Width, 1-100000")
    h: int = Field(default=80000, description="Height, 1-100000")
    parent_zone_id: str | None = Field(
        default=None,
        description="Id of a horz/vert container: added last, sized by w/h along it",
    )


@mcp.tool(
    name="tableau_add_dashboard_container",
    description="Add a horizontal or vertical layout container to a dashboard.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_add_dashboard_container(params: AddDashboardContainerInput) -> str:
    """Add a horizontal or vertical layout container zone to a dashboard.

    With ``parent_zone_id`` the zone goes to the end of that container, placed and
    sized by ``_place_zone``.

    Returns:
        One line with the new zone's id, plus the notes of ``_place_zone``.

    Raises:
        ToolFailure: If the dashboard is not found, the container type is unknown,
            or ``_place_zone`` refuses the parent or finds no room in it; the
            message says why.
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

    zone, notes = _place_zone(
        root,
        db,
        {
            "is-fixed": "false",
            "type-v2": "layout-flow",
            "param": "horz" if ct == "horizontal" else "vert",
        },
        (params.x, params.y, params.w, params.h),
        params.parent_zone_id,
        params.model_fields_set & {"x", "y", "w", "h"},
    )
    new_id = zone.get("id")

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Added container zone {new_id} to '{db.get('name', params.dashboard_name)}'.",
        *notes,
    )
