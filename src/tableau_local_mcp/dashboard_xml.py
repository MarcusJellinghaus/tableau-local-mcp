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
