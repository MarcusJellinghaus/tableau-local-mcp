"""Dashboard lookups and zone and size helpers shared by the dashboard tools."""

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
