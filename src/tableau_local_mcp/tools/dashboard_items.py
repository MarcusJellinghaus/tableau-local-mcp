"""MCP tools that add, move, resize and remove dashboard items."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_fits import _add_viewpoint
from tableau_local_mcp.dashboard_sizing import (
    _in_flow,
    _remove_zones,
    _set_child_size,
    _sheets_in,
)
from tableau_local_mcp.dashboard_xml import (
    _SHEET_CONTROLS,
    _add_formatted_text,
    _check_color,
    _check_font,
    _check_zone,
    _edge_notes,
    _has_text,
    _has_title_zone,
    _ignored_note,
    _place_zone,
    _quick_filter_param,
    _refuse_off_board,
    _set_layout_title,
)
from tableau_local_mcp.legend_xml import _legend_attrs, _legend_type
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _count, _reply
from tableau_local_mcp.sheet_lookup import _dashboard_named, _worksheet_named
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import _apply_hidden_titles
from tableau_local_mcp.xml_helpers import _parameter_column
from tableau_local_mcp.xml_order import _zone_kind

_NONE: frozenset[str] = frozenset()
_FONTS = frozenset({"font_size", "font_color", "background_color"})
_BACKGROUND = frozenset({"background_color"})

# item type: (inputs it needs, inputs it may have besides)
_ITEM_INPUTS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "worksheet": (frozenset({"worksheet_name"}), _NONE),
    "text": (frozenset({"text"}), _FONTS),
    "title": (_NONE, _FONTS | {"text"}),
    "blank": (_NONE, _BACKGROUND),
    "image": (frozenset({"url"}), _BACKGROUND),
    "web": (frozenset({"url"}), _BACKGROUND),
    "horizontal_container": (_NONE, _NONE),
    "vertical_container": (_NONE, _NONE),
    "filter": (frozenset({"worksheet_name", "field_name"}), _NONE),
    "parameter": (frozenset({"parameter_name"}), _NONE),
    "legend": (frozenset({"worksheet_name", "mark_property"}), _NONE),
}

_OBJECT = (100_000, 10_000)
_CONTROL = (20_000, 50_000)
_CONTAINER = (80_000, 80_000)

# item type: default (w, h) on top of the layout
_DEFAULT_SIZES: dict[str, tuple[int, int]] = {
    "worksheet": (100_000, 50_000),
    "text": _OBJECT,
    "title": _OBJECT,
    "blank": _OBJECT,
    "image": _OBJECT,
    "web": _OBJECT,
    "horizontal_container": _CONTAINER,
    "vertical_container": _CONTAINER,
    "filter": _CONTROL,
    "parameter": _CONTROL,
    "legend": _CONTROL,
}

# Inputs that place the item, allowed with every item type
_PLACE_INPUTS = frozenset({"x", "y", "w", "h", "container_id"})
_ALWAYS = frozenset({"filepath", "dashboard_name", "item_type"})


def _names(inputs: list[str]) -> str:
    """Join input names: ``a``, ``a and b``, ``a, b and c``.

    Returns:
        The names, joined.
    """
    return (
        f"{', '.join(inputs[:-1])} and {inputs[-1]}" if len(inputs) > 1 else inputs[0]
    )


def _check_item_inputs(item_type: str, given: set[str]) -> None:
    """Refuse an item type's missing inputs, then the inputs it doesn't take.

    ``given`` holds the type inputs the call set, without the place inputs and the
    ones every call has.

    Raises:
        ToolFailure: If a needed input is missing or a given one isn't used by the
            item type; the message names them.
    """
    required, allowed = _ITEM_INPUTS[item_type]
    missing = sorted(required - given)
    if missing:
        raise ToolFailure(f"item_type '{item_type}' needs {_names(missing)}.")
    unused = sorted(given - required - allowed)
    if unused:
        them = "them" if len(unused) > 1 else "it"
        raise ToolFailure(
            f"item_type '{item_type}' takes no {_names(unused)}; omit {them}."
        )


class AddDashboardItemInput(BaseModel):
    """Input for adding one item to a dashboard."""

    model_config = ConfigDict(extra="forbid")

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    item_type: str = Field(
        ...,
        description=(
            "worksheet, text, title, blank, image, web, horizontal_container,"
            " vertical_container, filter, parameter or legend"
        ),
    )
    x: int | None = Field(default=None, description="X position, 0-100000")
    y: int | None = Field(default=None, description="Y position, 0-100000")
    w: int | None = Field(default=None, description="Width, 1-100000")
    h: int | None = Field(default=None, description="Height, 1-100000")
    container_id: str | None = Field(
        default=None,
        description="Id of a horizontal/vertical container: added last in it",
    )
    worksheet_name: str | None = Field(
        default=None, description="worksheet, filter, legend: the worksheet"
    )
    field_name: str | None = Field(
        default=None, description="filter: the field the worksheet filters on"
    )
    parameter_name: str | None = Field(
        default=None, description="parameter: the parameter"
    )
    mark_property: str | None = Field(
        default=None, description="legend: 'color', 'size' or 'shape'"
    )
    text: str | None = Field(
        default=None, description="text, title: the text (<b>, <i> allowed)"
    )
    url: str | None = Field(default=None, description="image, web: the URL")
    font_size: str | None = Field(
        default=None, description="text, title: font size in whole points, e.g. '12'"
    )
    font_color: str | None = Field(
        default=None, description="text, title: font color as #RRGGBB"
    )
    background_color: str | None = Field(
        default=None, description="text, title, blank, image, web: #RRGGBB"
    )


_LABELS = {
    "web": "web page",
    "horizontal_container": "horizontal container",
    "vertical_container": "vertical container",
    "filter": "filter card",
    "parameter": "parameter control",
}


def _item_attrs(
    root: etree._Element, db: etree._Element, kind: str, params: AddDashboardItemInput
) -> tuple[dict[str, str], str]:
    """Build the zone attributes of the item and its label for the reply.

    The worksheet, parameter and the sheet's filter or encoding are looked up
    first; a filter card or legend of a sheet that isn't on the dashboard is
    refused after that. Each refusal is the ``ToolFailure`` of the lookup.

    Returns:
        The zone attributes and the label, e.g. ``color legend``.
    """
    url = params.url or ""
    fixed: dict[str, dict[str, str]] = {
        "text": {"type-v2": "text", "is-centered": "false"},
        "title": {"type-v2": "title"},
        "blank": {"type-v2": "empty"},
        "image": {"type-v2": "bitmap", "param": url, "image-file-url": url},
        "web": {"type-v2": "web", "url": url},
        "horizontal_container": {
            "is-fixed": "false",
            "type-v2": "layout-flow",
            "param": "horz",
        },
        "vertical_container": {
            "is-fixed": "false",
            "type-v2": "layout-flow",
            "param": "vert",
        },
    }
    label = _LABELS.get(kind, kind)
    if kind in fixed:
        return fixed[kind], label
    if kind == "parameter":
        _, column = _parameter_column(root, params.parameter_name or "")
        return {
            "type-v2": "paramctrl",
            "param": f"[Parameters].{column.get('name')}",
        }, label
    ws = _worksheet_named(root, params.worksheet_name or "")
    sheet = ws.get("name", "")
    if kind == "worksheet":
        return {"name": sheet}, label
    if kind == "legend":
        mark_property = _legend_type(params.mark_property or "")
        attrs = _legend_attrs(ws, mark_property)
        label = f"{mark_property} legend"
    else:
        param = _quick_filter_param(root, ws, params.field_name or "")
        attrs = {"name": sheet, "type-v2": "filter", "param": param}
    _refuse_off_board(db, sheet)
    return attrs, label


def _check_values(kind: str, params: AddDashboardItemInput) -> None:
    """Refuse empty text or url, a second title, and colours or sizes out of range.

    Raises:
        ToolFailure: The message says which value is refused and why.
    """
    if kind == "text" and not _has_text(params.text or ""):
        raise ToolFailure(
            "item_type 'text' needs text; for an empty area use item_type 'blank'."
        )
    if kind in ("image", "web") and not params.url:
        raise ToolFailure(f"item_type '{kind}' needs url.")
    if params.background_color is not None:
        _check_color(params.background_color)
    _check_font(params.font_size, params.font_color)
    _check_zone(params.x, params.y, params.w, params.h)


def _fill_title(db: etree._Element, params: AddDashboardItemInput) -> None:
    """Set the dashboard title the new title zone shows.

    Without ``text`` a title set before the zone existed stays, restyled by the
    given font values; otherwise the text, or the dashboard's name, becomes it.
    """
    runs = db.findall("layout-options/title/formatted-text/run")
    if not params.text and any(r.text for r in runs):
        # Bold, italic and font name stay; the font values were checked before.
        for run in runs:
            if params.font_size is not None:
                run.set("fontsize", params.font_size)
            if params.font_color is not None:
                run.set("fontcolor", params.font_color)
    else:
        _set_layout_title(
            db,
            params.text or db.get("name", params.dashboard_name),
            params.font_size,
            params.font_color,
        )


@mcp.tool(
    name="tableau_add_dashboard_item",
    description=(
        "Add one item to a dashboard: a worksheet (worksheet_name), text (text),"
        " title, blank, image or web (url), horizontal_container,"
        " vertical_container, filter card (filter: worksheet_name, field_name),"
        " parameter control (parameter: parameter_name) or legend (worksheet_name,"
        " mark_property). On top at x/y/w/h, or last in container container_id,"
        " sized only by a given w/h along it. Default w x h: worksheet"
        " 100000 x 50000; text, title, blank, image, web 100000 x 10000;"
        " containers 80000 x 80000; filter, parameter, legend 20000 x 50000."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_add_dashboard_item(params: AddDashboardItemInput) -> str:
    """Add a worksheet, object, container, filter card, parameter control or legend.

    An input sent as null counts as left out. Each item type needs and allows the
    inputs of ``_ITEM_INPUTS``; any other is refused. Without ``container_id`` the
    zone lies on top of the layout at the given x/y/w/h, the rest from
    ``_DEFAULT_SIZES``; with it the zone goes to the end of that container, placed
    and sized by ``_place_zone`` with only the values given. A worksheet is also
    registered in the dashboard's window and keeps a hidden title hidden.

    Returns:
        One line with the new item's id, plus the notes of ``_place_zone``.

    Raises:
        ToolFailure: If the dashboard is not found, the item type is unknown, an
            input it needs is missing or one it doesn't take is given, a value is
            empty or out of range, the dashboard already has a title, a lookup of
            ``_item_attrs`` fails, or ``_place_zone`` refuses the container or finds
            no room in it; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _dashboard_named(root, params.dashboard_name)
    board = db.get("name", params.dashboard_name)
    kind = params.item_type.lower()
    if kind not in _ITEM_INPUTS:
        raise ToolFailure(
            f"Unknown item_type '{params.item_type}'. Use: {', '.join(_ITEM_INPUTS)}"
        )
    sent = {k for k in params.model_fields_set if getattr(params, k) is not None}
    _check_item_inputs(kind, sent - _ALWAYS - _PLACE_INPUTS)
    _check_values(kind, params)
    if kind == "title" and _has_title_zone(db):
        raise ToolFailure(
            f"Dashboard '{board}' already has a title;"
            " change its text with tableau_modify_dashboard."
        )
    attrs, label = _item_attrs(root, db, kind, params)

    w, h = _DEFAULT_SIZES[kind]
    box = (
        params.x if params.x is not None else 0,
        params.y if params.y is not None else 0,
        params.w if params.w is not None else w,
        params.h if params.h is not None else h,
    )
    zone, notes = _place_zone(
        root, db, attrs, box, params.container_id, sent & {"x", "y", "w", "h"}
    )

    if kind == "worksheet":
        _apply_hidden_titles(root, [zone])
        _add_viewpoint(root, board, attrs["name"])
    elif kind == "text":
        _add_formatted_text(
            zone, params.text or "", params.font_size, params.font_color
        )
    elif kind == "title":
        _fill_title(db, params)
    if params.background_color is not None:
        style = etree.SubElement(zone, "zone-style")
        etree.SubElement(
            style,
            "format",
            attr="background-color",
            value=params.background_color,
        )

    _store_workbook(params.filepath, tree)
    return _reply(f"Added {label} item {zone.get('id')} to '{board}'.", *notes)


class ModifyDashboardItemInput(BaseModel):
    """Input for moving or resizing one item of a dashboard."""

    model_config = ConfigDict(extra="forbid")

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    item_id: str | None = Field(
        default=None,
        description="Id of the item, as tableau_describe_workbook shows it",
    )
    item_name: str | None = Field(
        default=None,
        description="Or (not both): the name of the item, e.g. its worksheet",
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
    name="tableau_modify_dashboard_item",
    description=(
        "Move and resize one item of a dashboard, given by its id or name. In a"
        " horz/vert container only the value along it counts (w in a row, h in a"
        " column) and becomes a fixed pixel size; the siblings share the rest. It"
        " changes no text, link or colour of an item. The whole layout is replaced"
        " with tableau_modify_dashboard_layout."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_modify_dashboard_item(params: ModifyDashboardItemInput) -> str:
    """Move or resize a dashboard item found by ID or name.

    A name finds the zone showing that worksheet first (not its filter cards or
    legends), else the first zone with the name. In a ``horz`` or ``vert``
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
    tree = _parse_workbook_for_edit(params.filepath)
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
                f"Item {item_id} is in a {direction} container: only {axis} counts"
                " there."
            )
        notes.append(_ignored_note([key for key in given if key != axis], direction))
        notes += _set_child_size(root, db, target, given[axis])
    notes.append(_edge_notes([target]))

    _store_workbook(params.filepath, tree)
    return _reply(f"Changed item {item_id} on '{board}'.", *notes)


class RemoveDashboardItemInput(BaseModel):
    """Input for removing one item from a dashboard."""

    model_config = ConfigDict(extra="forbid")

    filepath: WorkbookPath
    dashboard_name: str = Field(..., description="Name of the dashboard")
    item_id: str = Field(
        ...,
        min_length=1,
        description="Id of the item, as tableau_describe_workbook shows it",
    )


def _controls_note(controls: list[etree._Element]) -> str:
    """Name the legends and filter cards removed with their sheets.

    Returns:
        The note, or ``""`` when there are none.
    """
    if not controls:
        return ""
    legends = sum(1 for z in controls if _zone_kind(z) != "filter")
    counts = (
        _count(legends, "legend"),
        _count(len(controls) - legends, "filter card"),
    )
    sheets = dict.fromkeys(f"'{z.get('name')}'" for z in controls)
    return (
        f"Also removed {' and '.join(c for c in counts if c)}"
        f" of {', '.join(sheets)}, which left the dashboard."
    )


@mcp.tool(
    name="tableau_remove_dashboard_item",
    description=(
        "Remove one item from a dashboard by its id. Removing a container removes"
        " what is inside. When a worksheet's last zone goes, its legends and filter"
        " cards on that dashboard go too. To move a sheet, add the new place with"
        " tableau_add_dashboard_item first, then remove the old one."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_remove_dashboard_item(params: RemoveDashboardItemInput) -> str:
    """Remove an item, its content and the controls of the sheets that leave.

    Only the dashboard's own zones count, not those of its device layouts.

    Returns:
        One line: the removed item with the number of items inside it, the legends
        and filter cards removed with it, and the notes on repaired containers.

    Raises:
        ToolFailure: If the dashboard or the item is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    db = _dashboard_named(root, params.dashboard_name)
    board = db.get("name", params.dashboard_name)
    own_zones = db.find("zones")
    target = (
        None
        if own_zones is None
        else next(
            (z for z in own_zones.iter("zone") if z.get("id") == params.item_id), None
        )
    )
    if own_zones is None or target is None:
        raise ToolFailure(f"Item '{params.item_id}' not found on dashboard '{board}'.")

    before = set(_sheets_in(own_zones))
    inside = _count(len(list(target.iter("zone"))) - 1, "item")
    with_inside = f" and {inside} inside it" if inside else ""
    notes = _remove_zones([target])
    # Tableau never shows a legend or filter card whose sheet left the board
    lost = before - set(_sheets_in(own_zones))
    controls = [
        z
        for z in own_zones.iter("zone")
        if z.get("name") in lost and _zone_kind(z) in _SHEET_CONTROLS
    ]
    notes += _remove_zones(controls)

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Removed item {params.item_id}{with_inside} from '{board}'.",
        _controls_note(controls),
        *dict.fromkeys(notes),
    )
