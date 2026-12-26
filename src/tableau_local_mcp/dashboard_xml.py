"""Dashboard lookups, zone and size helpers, and the zone reader of the dashboard tools."""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.xml_helpers import _find_column_in_ds, _ref_matches_field
from tableau_local_mcp.xml_order import (
    _DASHBOARD_ORDER,
    _insert_in_order,
    _zone_kind,
)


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
    parameter name (``w``, ``add_ws_w``, ``worksheets[1].w``).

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
        One line per zone whose x + w or y + h is above 100000, followed by a blank
        line; "" when no zone reaches over an edge.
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
                f"Zone {zone.get('id')} reaches over the "
                + " and the ".join(parts)
                + "."
            )
    return "\n".join(lines) + "\n\n" if lines else ""


def _fixed_dimension(size: etree._Element, dim: str) -> int | None:
    """Read the current fixed value of ``dim`` ("width" or "height").

    Returns:
        The value when the size is fixed in that dimension (min equals max), else None.
    """
    if size.get("sizing-mode") in ("automatic", "range"):
        return None
    lo, hi = size.get("min" + dim), size.get("max" + dim)
    if hi is None or lo != hi or not hi.isdigit():
        return None
    return int(hi)


def _set_fixed_size(
    size: etree._Element, width: int | None, height: int | None
) -> tuple[int, int]:
    """Make the size fixed; a missing dimension keeps its current fixed value.

    Returns:
        The ``(width, height)`` written.

    Raises:
        ToolFailure: If a dimension is missing and the dashboard has no fixed value for it.
    """
    w = width if width is not None else _fixed_dimension(size, "width")
    h = height if height is not None else _fixed_dimension(size, "height")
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


def _add_viewpoint(root: etree._Element, dashboard_name: str, sheet: str) -> None:
    """Add ``<viewpoint name=sheet>`` to the dashboard's window, once.

    A dashboard without a window gets nothing; ``<viewpoints>`` is created as the
    window's first child when missing, as the schema orders it.
    """
    win = next(
        (
            w
            for w in root.findall("./windows/window")
            if w.get("class") == "dashboard" and w.get("name") == dashboard_name
        ),
        None,
    )
    if win is None:
        return
    vps = win.find("viewpoints")
    if vps is None:
        vps = etree.Element("viewpoints")
        win.insert(0, vps)
    if any(vp.get("name") == sheet for vp in vps.findall("viewpoint")):
        return
    etree.SubElement(vps, "viewpoint", name=sheet)


def _quick_filter_param(
    root: etree._Element, ws: etree._Element, field_name: str
) -> str:
    """Return the column of the worksheet's filter on field_name (internal name or caption).

    A quick filter must reference exactly the column the worksheet filters on, so
    its derivation (``none``, ``sum``, ``usr`` ...) and type (``nk``, ``ok``,
    ``qk``) are taken from that filter rather than guessed. The field is matched
    with ``_ref_matches_field`` in the datasource the filter's column names.

    Returns:
        The filter's ``column``, such as ``[federated.sales].[none:Region:nk]``.

    Raises:
        ToolFailure: If the worksheet doesn't filter on the field.
    """
    datasources = {
        ds.get("name"): ds for ds in root.findall("./datasources/datasource")
    }
    for filt in ws.findall("table/view/filter"):
        column = filt.get("column", "")
        ds = datasources.get(column.split("].[", 1)[0].removeprefix("["))
        if ds is not None and _ref_matches_field(ds, column, field_name):
            return column
    raise ToolFailure(
        f"Worksheet '{ws.get('name', '')}' has no filter on '{field_name}'."
        " Add one with tableau_add_worksheet_filter first."
    )


@dataclass(frozen=True)
class Zone:
    """One zone of a dashboard, with values as in the file.

    ``depth`` is 0 for a child of ``<zones>``; ``name`` is "" when the zone has none.
    """

    depth: int
    zone_id: str
    kind: str
    name: str
    x: str
    y: str
    w: str
    h: str
    hidden: bool


@dataclass(frozen=True)
class DashboardLayout:
    """What a dashboard or story holds, for the zone lines.

    ``zones`` are the dashboard's own zones in document order; ``device_layouts``
    holds ``(layout name, zone count)`` for each device layout that has zones.
    """

    name: str
    size: str
    is_pixels: bool
    is_story: bool
    zones: list[Zone]
    device_layouts: list[tuple[str, int]]


_TRUE = ("true", "1")
_LINE_BREAK = re.compile(r"Æ?\r?\n")


def _runs_text(parent: etree._Element | None) -> str:
    """Join the ``formatted-text/run`` texts of ``parent`` on one line.

    Returns:
        The text, line breaks (with Tableau's ``Æ`` before them) as one space and
        outer spaces stripped; "" when ``parent`` is None or has no runs.
    """
    if parent is None:
        return ""
    text = "".join(run.text or "" for run in parent.findall("formatted-text/run"))
    return _LINE_BREAK.sub(" ", text).strip()


def _field_caption(root: etree._Element, ref: str) -> str:
    """Name the field of a column reference such as ``[federated.x].[none:Region:nk]``.

    The column is looked up in the top-level datasource the reference names. A
    reference without a field name, such as ``[federated.x].[:Measure Names]``, is
    never looked up, since an empty name would match an unrelated column.

    Returns:
        The column's caption, else the field name; ``ref`` itself when the
        datasource or column isn't found.
    """
    ds_part, _, col_part = ref.partition("].[")
    ds_name = ds_part.lstrip("[")
    ds = next(
        (
            d
            for d in root.findall("./datasources/datasource")
            if d.get("name") == ds_name
        ),
        None,
    )
    parts = col_part.strip("[]").split(":")
    name = ":".join(parts[1:-1]) if len(parts) >= 3 else parts[0]
    col = _find_column_in_ds(ds, name) if ds is not None and name else None
    if col is None:
        return ref
    return col.get("caption") or name


def _zone_name(
    root: etree._Element, db: etree._Element, zone: etree._Element, kind: str
) -> str:
    """Name a zone for its zone line: its text, field, URL or sheet, by kind.

    Returns:
        The name, or "" when the zone has none.
    """
    if kind == "title":
        return _runs_text(db.find("layout-options/title"))
    if kind == "text":
        return _runs_text(zone)
    if kind == "filter":
        return (
            f"{_field_caption(root, zone.get('param', ''))} of {zone.get('name', '')}"
        )
    if kind == "parameter":
        return _field_caption(root, zone.get("param", ""))
    if kind in ("image", "web"):
        return zone.get("url") or zone.get("image-file-url") or zone.get("param") or ""
    return zone.get("name", "")


def _bound(lo: str | None, hi: str | None) -> str:
    """Describe one dimension of a dashboard size from its min and max.

    Returns:
        ``lo`` when both are equal, ``lo-hi``, ``lo+``, ``up to hi`` or ``any``.
    """
    if lo is not None and lo == hi:
        return lo
    if lo is not None and hi is not None:
        return f"{lo}-{hi}"
    if lo is not None:
        return f"{lo}+"
    if hi is not None:
        return f"up to {hi}"
    return "any"


def _size_text(size: etree._Element | None) -> str:
    """Describe a dashboard ``<size>`` in one word or ``width×height``.

    Returns:
        ``automatic``, ``1200×900`` for plain numbers, otherwise width and height
        with spaces around the ``×``, such as ``500-1000 × any``.
    """
    if size is None or size.get("sizing-mode") == "automatic":
        return "automatic"
    w = _bound(size.get("minwidth"), size.get("maxwidth"))
    h = _bound(size.get("minheight"), size.get("maxheight"))
    if w.isdigit() and h.isdigit():
        return f"{w}×{h}"
    return f"{w} × {h}"


def _read_dashboard(root: etree._Element, db: etree._Element) -> DashboardLayout:
    """Read a dashboard or story into plain data for the zone lines.

    Only the dashboard's own ``<zones>`` are read; zones of ``<devicelayouts>`` are
    only counted. Missing ids and positions are ``?``.

    Returns:
        The dashboard's layout.
    """
    zones: list[Zone] = []

    def walk(parent: etree._Element, depth: int) -> None:
        for zone in parent.findall("zone"):
            kind = _zone_kind(zone)
            zones.append(
                Zone(
                    depth=depth,
                    zone_id=zone.get("id", "?"),
                    kind=kind,
                    name=_zone_name(root, db, zone, kind),
                    x=zone.get("x", "?"),
                    y=zone.get("y", "?"),
                    w=zone.get("w", "?"),
                    h=zone.get("h", "?"),
                    hidden=zone.get("hidden") in _TRUE
                    or zone.get("hidden-by-user") in _TRUE,
                )
            )
            walk(zone, depth + 1)

    own = db.find("zones")
    if own is not None:
        walk(own, 0)
    device_layouts = []
    for dl in db.findall("devicelayouts/devicelayout"):
        dl_zones = dl.find("zones")
        count = len(list(dl_zones.iter("zone"))) if dl_zones is not None else 0
        if count:
            device_layouts.append((dl.get("name", ""), count))
    return DashboardLayout(
        name=db.get("name", ""),
        size=_size_text(db.find("size")),
        is_pixels=own is not None and own.get("is-pixels") in _TRUE,
        is_story=db.get("type") == "storyboard",
        zones=zones,
        device_layouts=device_layouts,
    )


def _dashboard_label(layout: DashboardLayout) -> str:
    """Name a dashboard for its header, with `` (story)`` after a story's name.

    Returns:
        The label.
    """
    return layout.name + (" (story)" if layout.is_story else "")


def _zone_line(zone: Zone) -> str:
    """Format one zone as ``id kind name x,y w×h``, indented two spaces per depth.

    Title and text zones show their text in double quotes; a title without text
    shows ``(dashboard name)``, since Tableau then shows the dashboard's name.

    Returns:
        The line, with ``hidden`` at its end for a hidden zone.
    """
    shown = zone.name
    if zone.kind in ("title", "text") and zone.name:
        shown = f'"{zone.name}"'
    elif zone.kind == "title":
        shown = "(dashboard name)"
    parts = (
        zone.zone_id,
        zone.kind,
        shown,
        f"{zone.x},{zone.y}",
        f"{zone.w}×{zone.h}",
        "hidden" if zone.hidden else "",
    )
    return "  " * zone.depth + " ".join(part for part in parts if part)


def _format_zone_block(layout: DashboardLayout) -> str:
    """Format a header plus one line per zone: id kind name x,y w×h, nested by two spaces.

    Returns:
        The lines joined with newlines, no trailing newline; the header alone for
        a dashboard without zones.
    """
    unit = "pixels" if layout.is_pixels else "100000 = full width/height"
    notes = "".join(
        f", also has a {name} layout ({count} zones, not shown)"
        for name, count in layout.device_layouts
    )
    header = (
        f"{_dashboard_label(layout)} {layout.size}{notes},"
        f" zones id kind name x,y w×h ({unit}):"
    )
    return "\n".join([header, *(_zone_line(zone) for zone in layout.zones)])


def _format_dashboard_overview(layout: DashboardLayout) -> str:
    """Format one line: name, size, number of zones and of worksheet zones.

    Returns:
        The line, such as ``Overview 1200×900, 31 zones, 12 sheets``.
    """
    sheets = sum(1 for zone in layout.zones if zone.kind == "worksheet")
    return (
        f"{_dashboard_label(layout)} {layout.size},"
        f" {len(layout.zones)} zones, {sheets} sheets"
    )
