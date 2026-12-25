"""Dashboard lookups and zone and size helpers shared by the dashboard tools."""

import re

from lxml import etree

from tableau_local_mcp.xml_helpers import _DASHBOARD_ORDER, _insert_in_order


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
        ValueError: If a dimension is missing and the dashboard has no fixed value for it.
    """
    w = width if width is not None else _fixed_dimension(size, "width")
    h = height if height is not None else _fixed_dimension(size, "height")
    if w is None or h is None:
        raise ValueError(
            "The dashboard has no fixed size to keep; give both width and height."
        )
    size.set("minwidth", str(w))
    size.set("maxwidth", str(w))
    size.set("minheight", str(h))
    size.set("maxheight", str(h))
    size.set("sizing-mode", "fixed")
    return w, h


_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
_STYLE_TAG = re.compile(r"(</?[bi]>)")


def _check_color(value: str) -> str:
    """Check that ``value`` is a ``#RRGGBB`` colour.

    Returns:
        ``value`` unchanged.

    Raises:
        ValueError: If ``value`` is not ``#RRGGBB``.
    """
    if not _COLOR.fullmatch(value):
        raise ValueError(f"Color '{value}' must be #RRGGBB, such as '#FF0000'.")
    return value


def _add_formatted_text(
    parent: etree._Element,
    text: str,
    font_size: str | None = None,
    font_color: str | None = None,
) -> etree._Element:
    """Append ``<formatted-text>`` with one ``<run>`` per ``<b>``/``<i>`` segment.

    ``<b>`` and ``<i>`` tags become ``bold="true"`` / ``italic="true"`` on the runs
    they enclose; they never appear in the run text.

    Returns:
        The new ``<formatted-text>`` element.

    Raises:
        ValueError: If font_size is not a whole number above 0 or font_color is not
            #RRGGBB.
    """
    if font_size is not None and not (font_size.isdigit() and int(font_size) > 0):
        raise ValueError(
            f"Font size '{font_size}' must be a whole number of points, such as '12'."
        )
    if font_color is not None:
        _check_color(font_color)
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
        if font_size is not None:
            run.set("fontsize", font_size)
        if font_color is not None:
            run.set("fontcolor", font_color)
        run.text = part
    return ft


def _set_dashboard_title(
    db: etree._Element,
    text: str,
    font_size: str | None = None,
    font_color: str | None = None,
) -> None:
    """Write the title to ``layout-options/title``, the dashboard's first child.

    The schema has no ``<title>`` directly under ``<dashboard>``; a stray one is
    removed so the dashboard keeps a single title. ``_add_formatted_text`` checks
    the font size and colour.
    """
    for stray in db.findall("title"):
        db.remove(stray)
    lo = db.find("layout-options")
    if lo is None:
        lo = _insert_in_order(db, "layout-options", _DASHBOARD_ORDER)
    old = lo.find("title")
    if old is not None:
        lo.remove(old)
    title = etree.Element("title")
    lo.insert(0, title)
    _add_formatted_text(title, text, font_size, font_color)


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


_FILTER_COLUMN = re.compile(r"\[(.+)\]\.\[[^:\]]+:(.+):[^:\]]+\]")


def _column_caption(root: etree._Element, ds_name: str, internal: str) -> str | None:
    """Read the caption of column ``[internal]`` in datasource ``ds_name``.

    Returns:
        The caption, or None when the datasource or column is missing or has none.
    """
    for ds in root.findall("./datasources/datasource"):
        if ds.get("name") != ds_name:
            continue
        for col in ds.iter("column"):
            if col.get("name") == f"[{internal}]" and col.get("caption") is not None:
                return col.get("caption")
    return None


def _quick_filter_param(
    root: etree._Element, ws: etree._Element, field_name: str
) -> str:
    """Return the column of the worksheet's filter on field_name (internal name or caption).

    A quick filter must reference exactly the column the worksheet filters on, so
    its derivation (``none``, ``sum``, ``usr`` ...) and type (``nk``, ``ok``,
    ``qk``) are taken from that filter rather than guessed.

    Returns:
        The filter's ``column``, such as ``[federated.sales].[none:Region:nk]``.

    Raises:
        ValueError: If the worksheet doesn't filter on the field.
    """
    for filt in ws.findall("table/view/filter"):
        column = filt.get("column", "")
        match = _FILTER_COLUMN.fullmatch(column)
        if not match:
            continue
        ds_name, internal = match.groups()
        if (
            internal == field_name
            or _column_caption(root, ds_name, internal) == field_name
        ):
            return column
    raise ValueError(
        f"Worksheet '{ws.get('name', '')}' has no filter on '{field_name}'."
        " Add one with tableau_add_worksheet_filter first."
    )
