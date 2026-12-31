"""MCP tool that changes one dashboard item."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_layout_xml import _LINE_BREAK
from tableau_local_mcp.dashboard_sizing import _in_flow, _set_child_size
from tableau_local_mcp.dashboard_xml import (
    _CONTAINER_TYPES,
    _add_formatted_text,
    _check_color,
    _check_font,
    _check_zone,
    _edge_notes,
    _has_text,
    _ignored_note,
    _set_layout_title,
)
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.sheet_lookup import _dashboard_named
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_order import _zone_kind

# zone kind -> the content inputs it takes; a kind not listed takes none
_CONTENT_INPUTS: dict[str, frozenset[str]] = {
    "text": frozenset({"background_color", "text", "font_size", "font_color"}),
    "title": frozenset({"background_color", "font_size", "font_color"}),
    "blank": frozenset({"background_color"}),
    "image": frozenset({"background_color", "url"}),
    "web": frozenset({"background_color", "url"}),
}


class ModifyDashboardItemInput(ToolInput):
    """Input for changing one item of a dashboard."""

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
    text: str | None = Field(
        default=None, description="text: the new text (<b>, <i> allowed)"
    )
    url: str | None = Field(default=None, description="image, web: the new URL")
    font_size: str | None = Field(
        default=None, description="text, title: font size in whole points, e.g. '12'"
    )
    font_color: str | None = Field(
        default=None, description="text, title: font color as #RRGGBB"
    )
    background_color: str | None = Field(
        default=None,
        description="text, title, blank, image, web: #RRGGBB; 'none' removes it",
    )


def _check_content(zone: etree._Element, changes: dict[str, str]) -> None:
    """Refuse content inputs the item's type doesn't take, then unusable values.

    Raises:
        ToolFailure: If an input doesn't fit the zone's kind, the text or url is
            empty, the font size or colour is unusable or the background colour is
            neither ``'none'`` nor ``#RRGGBB``.
    """
    kind = _zone_kind(zone)
    if kind == "title" and "text" in changes:
        raise ToolFailure(
            "The title's text is changed with modify_dashboard (title). That resets"
            " its font size and colour; set them again here."
        )
    unused = [n for n in changes if n not in _CONTENT_INPUTS.get(kind, frozenset())]
    if unused:
        # Containers are named as the item types the tools take
        label = _CONTAINER_TYPES.get(kind, kind)
        raise ToolFailure(
            f"Item {zone.get('id')} has the type '{label}'"
            f" and takes no {' or '.join(unused)}."
        )
    if "text" in changes and not _has_text(changes["text"]):
        raise ToolFailure(
            "text is empty; to delete the item use remove_dashboard_item."
        )
    _check_font(changes.get("font_size"), changes.get("font_color"))
    if "url" in changes and not changes["url"].strip():
        raise ToolFailure("url is empty; to delete the item use remove_dashboard_item.")
    color = changes.get("background_color")
    if color is not None and color != "none":
        _check_color(color)


def _set_background(zone: etree._Element, value: str) -> None:
    """Set the background colour of a zone, or remove it with ``'none'``.

    The other formats of the zone's style stay.
    """
    style = zone.find("zone-style")
    fmt = None if style is None else style.find("format[@attr='background-color']")
    if value == "none":
        if style is not None and fmt is not None:
            style.remove(fmt)
        return
    if fmt is None:
        if style is None:
            # The schema wants <zone-style> as the zone's last child
            style = etree.SubElement(zone, "zone-style")
        fmt = etree.SubElement(style, "format", attr="background-color")
    fmt.set("value", value)


def _set_url(zone: etree._Element, kind: str, url: str) -> None:
    """Write the address an image or web zone shows.

    An image's ``url`` attribute is its click link and stays.
    """
    for name in ("param", "image-file-url") if kind == "image" else ("url",):
        zone.set(name, url)


def _set_run_fonts(
    runs: list[etree._Element], font_size: str | None, font_color: str | None
) -> None:
    """Set the given font size and colour on every run; None leaves a setting."""
    for run in runs:
        if font_size is not None:
            run.set("fontsize", font_size)
        if font_color is not None:
            run.set("fontcolor", font_color)


def _replace_text(
    zone: etree._Element, text: str, font_size: str | None, font_color: str | None
) -> list[str]:
    """Write a new text that keeps the settings the whole old text shares.

    Line-break runs carry no font settings and don't count. A given font size or
    colour wins over the old one.

    Returns:
        The XML names of the settings only part of the old text had.
    """
    old_texts = zone.findall("formatted-text")
    old = [
        {str(k): str(v) for k, v in run.items()}
        for ft in old_texts
        for run in ft.findall("run")
        if _LINE_BREAK.sub("", run.text or "")
    ]
    shared = dict(set.intersection(*(set(a.items()) for a in old))) if old else {}
    new = _add_formatted_text(zone, text, font_size, font_color)
    for run in new.findall("run"):
        for name, value in shared.items():
            if name not in run.attrib:
                run.set(name, value)
    for ft in old_texts:
        zone.remove(ft)
    # The schema wants <formatted-text> as the zone's first child
    zone.insert(0, new)
    given = {
        name
        for name, value in (("fontsize", font_size), ("fontcolor", font_color))
        if value is not None
    }
    return sorted({name for a in old for name in a} - shared.keys() - given)


def _restyle_dashboard_title(
    db: etree._Element, font_size: str | None, font_color: str | None
) -> None:
    """Set the fonts of the dashboard's title, which its title item shows.

    A title without own text gets ``<Sheet Name>``, so it keeps showing the
    dashboard's name.
    """
    runs = db.findall("layout-options/title/formatted-text/run")
    if not any((run.text or "").strip() for run in runs):
        _set_layout_title(db, "<Sheet Name>", font_size, font_color)
        return
    _set_run_fonts(runs, font_size, font_color)


def _device_note(db: etree._Element, zone: etree._Element) -> str:
    """Name the device layouts holding their own copy of the item.

    A copy has the same id and kind.

    Returns:
        The note, or ``""`` when no device layout has a copy.
    """
    item_id, kind = zone.get("id"), _zone_kind(zone)
    names = [
        layout.get("name", "")
        for layout in db.findall("devicelayouts/devicelayout")
        if any(
            z.get("id") == item_id and _zone_kind(z) == kind
            for z in layout.iterfind("zones//zone")
        )
    ]
    if not names:
        return ""
    return (
        f"Not changed: the copy of item {item_id} in the {' and '.join(names)}"
        " device layout."
    )


@mcp.tool(
    description=(
        "Change one item of a dashboard, given by its id or name: move and resize"
        " it, set the text of a text item, the url of an image or web item, the"
        " font_size or font_color of a text or title item, or the background_color"
        " of a text, title, blank, image or web item. Inputs left out stay as they"
        " are. The title's text is changed with modify_dashboard."
        " In a horizontal_container or vertical_container only the value along it"
        " counts (w in a row, h in a column) and becomes a fixed pixel size; the"
        " siblings share the rest. The whole layout is replaced with"
        " modify_dashboard_layout."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def modify_dashboard_item(params: ModifyDashboardItemInput) -> str:
    """Move, resize or change a dashboard item found by ID or name.

    A name finds the item showing that worksheet first (not its filter cards or
    legends), else the first item with the name. In a ``horz`` or ``vert``
    container only ``w`` or ``h`` counts: it becomes a fixed pixel size, and the
    siblings share the rest. ``text``, ``url``, ``font_size``, ``font_color`` and
    ``background_color`` are written into the item where it is; ``_CONTENT_INPUTS``
    says which item types take them. A title's font is written on the dashboard's
    title; its text stays with ``modify_dashboard``. Inputs left out stay as they
    are. Device layouts are not changed.

    Returns:
        One line with the changed item's id, plus notes on values without effect,
        the sizes and fits written in a container, an item over the edge, text
        settings not kept and a copy of the item in a device layout.

    Raises:
        ToolFailure: If the dashboard or item is not found, not exactly one of item_id
            and item_name is given, no change is given, the item's type doesn't take
            a given input, a value is empty or out of range, an item being placed in
            a container lacks the value along it, or its size overflows a fixed-size
            dashboard; the message says why.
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
    changes = {
        name: value
        for name, value in (
            ("text", params.text),
            ("url", params.url),
            ("font_size", params.font_size),
            ("font_color", params.font_color),
            ("background_color", params.background_color),
        )
        if value is not None
    }
    if not given and not changes:
        raise ToolFailure(
            "No changes specified. Give x, y, w, h, text, url, font_size, font_color"
            " or background_color."
        )
    _check_content(target, changes)
    item_id = target.get("id", identifier)
    kind = _zone_kind(target)
    notes: list[str] = []
    if given:
        direction = _in_flow(target)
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
            notes.append(_ignored_note([k for k in given if k != axis], direction))
            notes += _set_child_size(root, db, target, given[axis])
        notes.append(_edge_notes([target]))
    if "url" in changes:
        _set_url(target, kind, changes["url"])
    if "background_color" in changes:
        _set_background(target, changes["background_color"])
    size, color = changes.get("font_size"), changes.get("font_color")
    if "text" in changes:
        dropped = _replace_text(target, changes["text"], size, color)
        if dropped:
            notes.append(
                "Not kept, because only part of the old text had it:"
                f" {', '.join(dropped)}."
            )
    elif size is not None or color is not None:
        if kind == "title":
            _restyle_dashboard_title(db, size, color)
        else:
            _set_run_fonts(target.findall("formatted-text/run"), size, color)
    # A title's text and font are shared with the device layouts
    if changes and (kind != "title" or "background_color" in changes):
        notes.append(_device_note(db, target))

    _store_workbook(params.file_path, tree)
    return _reply(f"Changed item {item_id} on '{board}'.", *notes)
