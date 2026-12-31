"""Dashboard lookups and the zone, size, title, colour/font and filter helpers."""

import re
from collections.abc import Iterable

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.dashboard_reference import _fixed_value
from tableau_local_mcp.dashboard_sizing import (
    _DIMENSION,
    _EVEN,
    _TRUE,
    Child,
    _fixed_px,
    _is_content,
    _is_hidden,
    _remove_zones,
    _set_child_size,
    _sheets_in,
)
from tableau_local_mcp.field_refs import _field_matcher
from tableau_local_mcp.xml_helpers import _find_ws_datasource
from tableau_local_mcp.xml_order import _DASHBOARD_ORDER, _insert_in_order, _zone_kind


def _find_dashboard(root: etree._Element, name: str) -> etree._Element | None:
    """Find a dashboard of the workbook by name.

    Returns:
        The ``<dashboard>`` element, or None when no dashboard has that name.
    """
    for db in root.findall("./dashboards/dashboard"):
        if db.get("name") == name:
            return db
    return None


def _dashboard_zones(db: etree._Element) -> etree._Element:
    """Get or create the dashboard's own ``<zones>``, never one inside ``devicelayouts``.

    Returns:
        The ``<zones>`` child of ``db``, created in schema order when missing.
    """
    zones = db.find("zones")
    if zones is not None:
        return zones
    return _insert_in_order(db, "zones", _DASHBOARD_ORDER)


# Zone kinds that belong to a worksheet and show only beside it
_SHEET_CONTROLS = ("filter", "color-legend", "size-legend", "shape-legend")


def _refuse_off_board(db: etree._Element, sheet: str) -> None:
    """Refuse a legend or filter card of a sheet without a zone among the board's own zones.

    Tableau never shows a legend or filter card whose worksheet isn't on the same
    board. Hidden worksheet zones count; device layouts don't. Stories are boards too.

    Raises:
        ToolFailure: If no own zone of ``db`` shows ``sheet``.
    """
    zones = db.find("zones")
    if zones is None or sheet not in _sheets_in(zones):
        raise ToolFailure(
            f"Worksheet '{sheet}' isn't on '{db.get('name', '')}';"
            " place it on the dashboard first."
        )


def _has_title_zone(db: etree._Element) -> bool:
    """Tell whether the dashboard's own zones include a title zone.

    Hidden title zones count. Zones of phone and tablet layouts (``devicelayouts``)
    don't: they don't show the dashboard's title.

    Returns:
        True when a zone under the dashboard's own ``<zones>`` has ``type-v2="title"``.
    """
    zones = db.find("zones")
    return zones is not None and any(
        z.get("type-v2") == "title" for z in zones.iter("zone")
    )


def _dashboard_size(db: etree._Element) -> etree._Element:
    """Get or create the dashboard's own ``<size>``.

    Returns:
        The ``<size>`` child of ``db``, created in schema order when missing.
    """
    size = db.find("size")
    if size is not None:
        return size
    return _insert_in_order(db, "size", _DASHBOARD_ORDER)


def _add_zone(
    parent: etree._Element,
    zones: etree._Element,
    x: int,
    y: int,
    w: int,
    h: int,
    attrs: dict[str, str],
) -> etree._Element:
    """Append a ``<zone>`` to ``parent`` with the next id unused anywhere in ``zones``.

    Ids are unique across all zones of the dashboard, nested ones included.

    Returns:
        The new ``<zone>`` element.
    """
    ids = [
        int(z.get("id", "")) for z in zones.iter("zone") if z.get("id", "").isdigit()
    ]
    zone = etree.SubElement(parent, "zone")
    zone.set("id", str(max(ids, default=0) + 1))
    zone.set("x", str(x))
    zone.set("y", str(y))
    zone.set("w", str(w))
    zone.set("h", str(h))
    for key, value in attrs.items():
        zone.set(key, value)
    return zone


_ZONE_MAX = 100_000


def _check_zone(
    x: int | None, y: int | None, w: int | None, h: int | None, prefix: str = ""
) -> None:
    """Check zone values: x and y 0 to 100000, w and h 1 to 100000; None is skipped.

    The message names the value ``prefix`` + letter, so each caller reports its own
    parameter name (``w``, ``worksheets[1].w``).

    Raises:
        ToolFailure: For the first value outside its range.
    """
    for letter, value, low in (("x", x, 0), ("y", y, 0), ("w", w, 1), ("h", h, 1)):
        if value is not None and not low <= value <= _ZONE_MAX:
            raise ToolFailure(
                f"{prefix}{letter} is {value}; it must be {low} to {_ZONE_MAX}."
            )


_DASHBOARD_SIZE_MAX = 2_147_483_647


def _check_dashboard_size(name: str, value: int | None) -> None:
    """Check a dashboard width, height or range bound: 1 to 2147483647; skip None.

    Raises:
        ToolFailure: If ``value`` is outside the range; the message names ``name``.
    """
    if value is not None and not 1 <= value <= _DASHBOARD_SIZE_MAX:
        raise ToolFailure(f"{name} is {value}; it must be 1 to {_DASHBOARD_SIZE_MAX}.")


def _edge_notes(zones: Iterable[etree._Element]) -> str:
    """Describe the zones that reach over the right or bottom edge of the dashboard.

    A zone whose x, y, w or h is missing or not a digit string gets no note.

    Returns:
        One sentence per zone whose x + w or y + h is above 100000, joined with one
        space; "" when no zone reaches over an edge.
    """
    lines = []
    for zone in zones:
        values = [zone.get(k, "") for k in "xywh"]
        if not all(v.isdigit() for v in values):
            continue
        x, y, w, h = (int(v) for v in values)
        parts = []
        if x + w > _ZONE_MAX:
            parts.append(f"right edge (x + w = {x + w} > {_ZONE_MAX})")
        if y + h > _ZONE_MAX:
            parts.append(f"bottom edge (y + h = {y + h} > {_ZONE_MAX})")
        if parts:
            lines.append(
                f"Item {zone.get('id')} reaches over the "
                + " and the ".join(parts)
                + "."
            )
    return " ".join(lines)


# Direction of a flow zone -> the item type a caller knows it by
_CONTAINER_TYPES = {"horz": "horizontal_container", "vert": "vertical_container"}


def _ignored_note(ignored: list[str], direction: str) -> str:
    """Name the given values that Tableau ignores for a child of a flow container.

    ``modify_dashboard_item`` and ``_place_zone`` add it to their notes.

    Returns:
        ``"x and y have no effect in a vertical_container."``; ``""`` without keys.
    """
    if not ignored:
        return ""
    names = ", ".join(ignored[:-1]) + " and " if len(ignored) > 1 else ""
    verb = "has" if len(ignored) == 1 else "have"
    container = _CONTAINER_TYPES[direction]
    return f"{names}{ignored[-1]} {verb} no effect in a {container}."


def _keeps_height(direction: str, zone: etree._Element) -> bool:
    return _is_content(direction, Child(_zone_kind(zone), None, False))


def _flow_parent(db: etree._Element, parent_zone_id: str) -> etree._Element:
    """Find the ``horz``/``vert`` container of the dashboard's own zones by id.

    Returns:
        The container zone.

    Raises:
        ToolFailure: If no own zone has the id (also when only a device layout has
            it), the zone isn't a ``horz`` or ``vert`` container, or it lies under
            ``<zones is-pixels='true'>``.
    """
    zones = db.find("zones")
    own = list(zones.iter("zone")) if zones is not None else []
    parent = next((z for z in own if z.get("id") == parent_zone_id), None)
    if parent is None:
        if any(
            z.get("id") == parent_zone_id for z in db.iterfind("devicelayouts//zone")
        ):
            raise ToolFailure(
                f"Item {parent_zone_id} is only in a device layout;"
                " give an item of the dashboard itself."
            )
        raise ToolFailure(
            f"Item '{parent_zone_id}' not found on '{db.get('name', '')}'."
        )
    kind = _zone_kind(parent)
    if kind not in _DIMENSION:
        raise ToolFailure(
            f"Item {parent_zone_id} is a {kind}, not a horizontal_container or"
            " vertical_container."
        )
    if any(z.get("is-pixels") in _TRUE for z in parent.iterancestors("zones")):
        raise ToolFailure(
            f"Item {parent_zone_id} lies in a layout with pixel positions;"
            " give another container."
        )
    return parent


def _place_zone(
    root: etree._Element,
    db: etree._Element,
    attrs: dict[str, str],
    box: tuple[int, int, int, int],
    parent_zone_id: str | None,
    given: set[str],
) -> tuple[etree._Element, list[str]]:
    """Add a zone on top of the layout, or at the end of a horz/vert container.

    Without a parent the zone goes to the dashboard's own ``<zones>`` at ``box``.
    In a container only the size along it counts, and only when the caller gave
    it (``given`` holds the keys of ``x/y/w/h`` the caller set): it fixes the
    zone at that share. Without it the zone goes in without a size and is sized by
    ``_set_child_size``. A text, title, filter, parameter control or legend
    without a size in a column is never refused for a full container.

    Returns:
        The new zone and the notes for the reply.

    Raises:
        ToolFailure: If the parent is refused by ``_flow_parent``, or the container
            has no room left on a fixed-size dashboard.
    """
    zones = _dashboard_zones(db)
    if parent_zone_id is None:
        # The bare root container of an empty dashboard counts as a zone
        had_zone = next(zones.iter("zone"), None) is not None
        zone = _add_zone(zones, zones, *box, attrs)
        notes = [_edge_notes([zone])]
        if had_zone:
            notes.append(
                f"Item {zone.get('id')} lies on top of the layout"
                " and may cover other items."
            )
        return zone, notes
    parent = _flow_parent(db, parent_zone_id)
    direction = _zone_kind(parent)
    before = [child for child in parent.findall("zone") if not _is_hidden(child)]
    was_even = parent.get("layout-strategy-id") == _EVEN or not any(
        _fixed_px(child) is not None for child in before
    )
    free_sheet = any(
        _sheets_in(child) and not _keeps_height(direction, child) for child in before
    )
    zone = _add_zone(parent, zones, *box, attrs)
    axis = "w" if direction == "horz" else "h"
    share = box["xywh".index(axis)] if axis in given else None
    refuse = not (share is None and _keeps_height(direction, zone))
    try:
        notes = _set_child_size(root, db, zone, share, refuse)
    except ToolFailure:
        fix = "make a child smaller with modify_dashboard_item"
        if share is not None:
            fix += ", or give a smaller size"
        raise ToolFailure(
            f"Container {parent_zone_id} has no room left for the new item; {fix}."
        ) from None
    notes.insert(
        0, _ignored_note([k for k in "xywh" if k in given - {axis}], direction)
    )
    if _is_hidden(parent):
        notes.insert(1, f"Container {parent_zone_id} is hidden.")
    if (
        share is None
        and was_even
        and free_sheet
        and parent.get("layout-strategy-id") != _EVEN
    ):
        notes.append(
            f"Container {parent_zone_id} is no longer even: its children are fixed"
            " at their share and the last chart fills the rest."
        )
    if _fixed_px(zone) == 1:
        notes.append(
            f"Item {zone.get('id')} gets 1 px: the container is full,"
            " so it is practically invisible."
        )
    return zone, notes


def _set_fixed_size(
    size: etree._Element, width: int | None, height: int | None
) -> tuple[int, int]:
    """Make the size fixed; a missing dimension keeps its current fixed value.

    Returns:
        The ``(width, height)`` written.

    Raises:
        ToolFailure: If a dimension is missing and the dashboard has no fixed value for it.
    """
    w = width if width is not None else _fixed_value(size, "width")
    h = height if height is not None else _fixed_value(size, "height")
    if w is None or h is None:
        raise ToolFailure(
            "The dashboard has no fixed size to keep; give both width and height."
        )
    size.set("minwidth", str(w))
    size.set("maxwidth", str(w))
    size.set("minheight", str(h))
    size.set("maxheight", str(h))
    size.set("sizing-mode", "fixed")
    return w, h


_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
_COLOR_ALPHA = re.compile(r"#[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?")
_STYLE_TAG = re.compile(r"(</?[bi]>)")


def _check_color(value: str, alpha: bool = False) -> str:
    """Check that ``value`` is a ``#RRGGBB`` colour, or with ``alpha`` also ``#AARRGGBB``.

    Only tools that document ``#AARRGGBB`` pass ``alpha=True``.

    Returns:
        ``value`` unchanged.

    Raises:
        ToolFailure: If ``value`` is not ``#RRGGBB`` (with ``alpha``: nor ``#AARRGGBB``).
    """
    if alpha:
        if not _COLOR_ALPHA.fullmatch(value):
            raise ToolFailure(
                f"Color '{value}' must be #RRGGBB or #AARRGGBB, such as '#FF0000'."
            )
    elif not _COLOR.fullmatch(value):
        raise ToolFailure(f"Color '{value}' must be #RRGGBB, such as '#FF0000'.")
    return value


def _check_font(font_size: str | None, font_color: str | None) -> None:
    """Check the font size and colour of a text run; None means not given.

    Raises:
        ToolFailure: If font_size is not a whole number above 0 or font_color is not
            #RRGGBB.
    """
    if font_size is not None and not (font_size.isdigit() and int(font_size) > 0):
        raise ToolFailure(
            f"Font size '{font_size}' must be a whole number of points, such as '12'."
        )
    if font_color is not None:
        _check_color(font_color)


def _has_text(text: str) -> bool:
    """Tell whether text shows anything once <b>/<i> tags and whitespace are removed.

    Returns:
        True when visible characters remain, False otherwise.
    """
    return bool(_STYLE_TAG.sub("", text).strip())


def _add_formatted_text(
    parent: etree._Element,
    text: str,
    font_size: str | None = None,
    font_color: str | None = None,
    font_name: str | None = None,
) -> etree._Element:
    """Append ``<formatted-text>`` with one ``<run>`` per ``<b>``/``<i>`` segment.

    ``<b>`` and ``<i>`` tags become ``bold="true"`` / ``italic="true"`` on the runs
    they enclose; they never appear in the run text. ``_check_font`` checks the
    font size and colour first; ``font_name`` goes on every run as ``fontname``.

    Returns:
        The new ``<formatted-text>`` element.
    """
    _check_font(font_size, font_color)
    ft = etree.SubElement(parent, "formatted-text")
    bold = italic = False
    for part in _STYLE_TAG.split(text):
        if part in ("<b>", "</b>"):
            bold = part == "<b>"
            continue
        if part in ("<i>", "</i>"):
            italic = part == "<i>"
            continue
        if not part:
            continue
        run = etree.SubElement(ft, "run")
        if bold:
            run.set("bold", "true")
        if italic:
            run.set("italic", "true")
        if font_name:
            run.set("fontname", font_name)
        if font_size is not None:
            run.set("fontsize", font_size)
        if font_color is not None:
            run.set("fontcolor", font_color)
        run.text = part
    return ft


def _set_layout_title(
    parent: etree._Element,
    text: str,
    font_size: str | None = None,
    font_color: str | None = None,
    font_name: str | None = None,
) -> None:
    """Write <layout-options><title> as the first child of a dashboard or worksheet.

    ``<layout-options>`` comes first in the child order of both, so a missing one is
    inserted at index 0. The schema has no ``<title>`` directly under the parent; a
    stray one is removed so the sheet keeps a single title. ``_check_font`` runs
    before anything changes, so a bad font size or colour raises its ToolFailure
    with the parent left as it was.
    """
    _check_font(font_size, font_color)
    for stray in parent.findall("title"):
        parent.remove(stray)
    lo = parent.find("layout-options")
    if lo is None:
        lo = etree.Element("layout-options")
        parent.insert(0, lo)
    old = lo.find("title")
    if old is not None:
        lo.remove(old)
    title = etree.Element("title")
    lo.insert(0, title)
    _add_formatted_text(title, text, font_size, font_color, font_name)


def _remove_layout_title(parent: etree._Element) -> None:
    """Remove <layout-options><title>, and <layout-options> when it is left empty."""
    lo = parent.find("layout-options")
    if lo is None:
        return
    for title in lo.findall("title"):
        lo.remove(title)
    if len(lo) == 0:
        parent.remove(lo)


def _quick_filter_param(
    root: etree._Element, ws: etree._Element, field_name: str
) -> str:
    """Return the column of the worksheet's filter on field_name (internal name or caption).

    A quick filter must reference exactly the column the worksheet filters on, so
    its derivation (``none``, ``sum``, ``usr`` ...) and type (``nk``, ``ok``,
    ``qk``) are taken from that filter rather than guessed. The field is matched
    with ``_field_matcher``, the sheet's datasource being its own.

    Returns:
        The filter's ``column``, such as ``[federated.sales].[none:Region:nk]``.

    Raises:
        ToolFailure: If the field names an unknown datasource, or the worksheet
            doesn't filter on the field.
    """
    own, _ = _find_ws_datasource(root, ws)
    matches = _field_matcher(root, own, field_name)
    for filt in ws.findall("table/view/filter"):
        column = filt.get("column", "")
        if matches(column):
            return column
    raise ToolFailure(
        f"Worksheet '{ws.get('name', '')}' has no filter on '{field_name}'."
        " Add one with add_worksheet_filter first."
    )


_MAX_BOARDS = 10  # boards the reply names before "N more"


def _remove_board_zones(
    root: etree._Element, kind: str, column: str, name: str | None = None
) -> tuple[list[str], list[str]]:
    """Remove the zones of kind ``kind`` whose ``param`` is exactly ``column``.

    With ``name``, only the zones of that sheet go, so other sheets' filter cards
    on the same field stay. Every dashboard and story is searched, device layouts
    and nested containers included. A zone goes only when ``_zone_kind`` reads it
    as ``kind``, so other zones with the same ``param`` stay. Containers left
    empty stay as they are; one that lost its free child is repaired by
    ``_remove_zones``.

    Returns:
        One label per removed zone, in document order: ``"dashboard '<name>'"`` or
        ``"story '<name>'"``; and the repairs' notes for the reply.
    """
    labels = []
    removed = []
    for zone in list(root.iter("zone")):
        if (
            (name is not None and zone.get("name") != name)
            or zone.get("param") != column
            or _zone_kind(zone) != kind
        ):
            continue
        board = next(zone.iterancestors("dashboard"), None)
        parent = zone.getparent()
        if board is None or parent is None:
            continue
        story = "storyboard" in (board.get("type"), board.get("type-v2"))
        labels.append(f"{'story' if story else 'dashboard'} '{board.get('name', '')}'")
        removed.append(zone)
    return labels, _remove_zones(removed)


def _remove_filter_zones(
    root: etree._Element, worksheet: str, column: str
) -> tuple[list[str], list[str]]:
    """Remove ``worksheet``'s filter cards on ``column`` from every board.

    Returns:
        The labels and repair notes of ``_remove_board_zones``.
    """
    return _remove_board_zones(root, "filter", column, name=worksheet)


def _board_zones_note(labels: list[str], noun: str) -> str:
    """Name the boards whose zones were removed, for ``_also("removed", ...)``.

    Each board is named once, at most ``_MAX_BOARDS`` of them, then ``N more``;
    the count of labels decides between ``noun`` and its plural.

    Returns:
        ``"<noun>(s) from <boards>"``; ``""`` without labels.
    """
    if not labels:
        return ""
    boards = list(dict.fromkeys(labels))
    shown = boards[:_MAX_BOARDS]
    if len(boards) > _MAX_BOARDS:
        shown.append(f"{len(boards) - _MAX_BOARDS} more")
    plural = noun if len(labels) == 1 else f"{noun}s"
    return f"{plural} from {', '.join(shown)}"
