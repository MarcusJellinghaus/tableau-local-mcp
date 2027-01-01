"""Zone reader and formatter: the zone lines of the dashboard and analysis tools."""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from lxml import etree

from tableau_local_mcp.xml_helpers import _field_caption
from tableau_local_mcp.xml_order import _zone_kind


@dataclass(frozen=True)
class Zone:
    """One zone of a dashboard, with values as in the file.

    ``depth`` is 0 for a child of ``<zones>``; ``name`` is "" when the zone has none.
    ``even`` is True for a container with ``layout-strategy-id='distribute-evenly'``;
    ``fixed`` is the zone's ``fixed-size`` in pixels, "" when it isn't fixed or sits
    in an even container, where Tableau ignores it.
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
    even: bool = False
    fixed: str = ""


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


def _image_address(address: str) -> dict[str, str]:
    """Build the zone attributes with which an image shows the picture at an address.

    Tableau loads ``image-file-url`` from the web only: with a file path there the
    image stays empty, so a path goes into ``param`` alone.

    Returns:
        ``param``, and for a web address also ``image-file-url``.
    """
    attrs = {"param": address}
    if address.strip().lower().startswith(("http://", "https://")):
        attrs["image-file-url"] = address
    return attrs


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
    if kind == "image":
        # An image's url is its click link, not the picture
        return zone.get("image-file-url") or zone.get("param") or ""
    if kind == "web":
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

    def walk(parent: etree._Element, depth: int, parent_even: bool) -> None:
        for zone in parent.findall("zone"):
            kind = _zone_kind(zone)
            even = zone.get("layout-strategy-id") == "distribute-evenly"
            size = zone.get("fixed-size", "")
            fixed = zone.get("is-fixed") in _TRUE and size.isdigit() and not parent_even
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
                    even=even,
                    fixed=size if fixed else "",
                )
            )
            walk(zone, depth + 1, even)

    own = db.find("zones")
    if own is not None:
        walk(own, 0, False)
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

    After ``w×h`` come ``even`` for a container that sizes its children evenly and
    ``fixed <n>px`` for a zone of a fixed pixel size.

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
        "even" if zone.even else "",
        f"fixed {zone.fixed}px" if zone.fixed else "",
        "hidden" if zone.hidden else "",
    )
    return "  " * zone.depth + " ".join(part for part in parts if part)


def _format_zone_block(
    layout: DashboardLayout, fits: Mapping[str, str] | None = None
) -> str:
    """Format a header plus one line per zone: id kind name x,y w×h, nested by two spaces.

    ``fits`` maps a sheet to its fit on this dashboard, which ends the line of the
    sheet's worksheet zone.

    Returns:
        The lines joined with newlines, no trailing newline; the header alone for
        a dashboard without zones.
    """
    unit = "pixels" if layout.is_pixels else "100000 = full width/height"
    notes = "".join(
        f", also has a {name} layout ({count} items, not shown)"
        for name, count in layout.device_layouts
    )
    header = (
        f"{_dashboard_label(layout)} {layout.size}{notes},"
        f" items id kind name x,y w×h ({unit}):"
    )
    lines = [header]
    for zone in layout.zones:
        fit = (fits or {}).get(zone.name) if zone.kind == "worksheet" else None
        lines.append(f"{_zone_line(zone)} {fit}" if fit else _zone_line(zone))
    return "\n".join(lines)
