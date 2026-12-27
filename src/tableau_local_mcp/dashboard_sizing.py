"""Sizes of the children of dashboard containers, as Tableau respects them.

Tableau ignores ``w``/``h`` inside a ``layout-flow`` container. Only
``layout-strategy-id='distribute-evenly'`` on the container or
``is-fixed='true' fixed-size='<px>'`` on a child set a size there; a free child
fills the rest only if its sheets can stretch (a fit in the dashboard's
viewpoint). The planner here decides, per container, which of these to write.
"""

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.dashboard_fits import _apply_fits
from tableau_local_mcp.replies import _count
from tableau_local_mcp.xml_order import _zone_kind

_TEXT_LIKE = ("text", "title", "filter")
_CONTENT_PX = 50  # nominal height of a content child, only for its w/h share
_FALLBACK = (1200, 900)  # reference size when the dashboard gives none

_PX = re.compile(r"(\d+)px")
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)%")
_PERCENT_SLACK = 2  # percentages this close to 100 fill the container


@dataclass(frozen=True)
class Size:
    """A size along a container's direction: ``'200px'`` or ``'20%'``."""

    value: float
    unit: str  # "px" or "%"


@dataclass(frozen=True)
class Child:
    """What the planner needs to know about one child of a container."""

    kind: str  # node type or _zone_kind word: worksheet, filter, text, horz, vert...
    size: Size | None
    has_sheet: bool  # the child is or contains a worksheet zone
    hidden: bool = False


@dataclass(frozen=True)
class Plan:
    """The sizes to write for the children of one container."""

    even: bool
    fixed: list[int | None]  # fixed-size per child; None = no is-fixed
    extents: list[float]  # pixels per child along the direction, for the w/h shares
    kept_free: int | None  # index of the child that fills the rest
    fit: bool  # the kept free child's sheets need the fit of this direction
    notes: list[str]


@dataclass(frozen=True)
class RefSize:
    """The pixel size every computed value of a dashboard refers to."""

    width: int
    height: int
    exact: bool  # the dashboard size is fixed
    note: str  # "" when exact, else which size the pixels were computed for


def _parse_size(value: Any, path: str) -> Size:
    """Read a child's ``size``: ``'<n>px'`` (whole number) or ``'<n>%'``, above 0.

    Returns:
        The size.

    Raises:
        ToolFailure: For any other value, a plain number included.
    """
    if isinstance(value, str):
        text = value.strip()
        px = _PX.fullmatch(text)
        if px and int(px.group(1)) > 0:
            return Size(int(px.group(1)), "px")
        percent = _PERCENT.fullmatch(text)
        if percent and float(percent.group(1)) > 0:
            return Size(float(percent.group(1)), "%")
    raise ToolFailure(
        f"{path}.size is {value!r}; use '<n>px' or '<n>%', such as '200px' or '20%'."
    )


def _is_content(direction: str, child: Child) -> bool:
    """Tell an unsized headline, title or filter in a column: it keeps its height.

    Returns:
        True for such a child.
    """
    return direction == "vert" and child.kind in _TEXT_LIKE and child.size is None


def _is_free_child(direction: str, child: Child) -> bool:
    return not child.hidden and child.size is None and not _is_content(direction, child)


def _free_runs(direction: str, children: list[Child]) -> list[range]:
    """Find adjacent free children that go into an inner even container.

    Returns:
        The runs of two or more adjacent free children; none when the container
        will be even (no child has a size and none is content).
    """
    visible = [c for c in children if not c.hidden]
    if not any(c.size is not None or _is_content(direction, c) for c in visible):
        return []
    runs: list[range] = []
    start: int | None = None
    for i, child in enumerate([*children, None]):
        if child is not None and _is_free_child(direction, child):
            if start is None:
                start = i
            continue
        if start is not None and i - start >= 2:
            runs.append(range(start, i))
        start = None
    return runs


def _px(value: float) -> str:
    return f"{round(value)} px"


def _overflow(total: float, length: float, exact: bool) -> str:
    """Refuse sizes larger than the container, or word the note.

    Returns:
        The note, when the dashboard size isn't fixed.

    Raises:
        ToolFailure: On a fixed-size dashboard.
    """
    text = f"The sizes add up to {_px(total)}, more than the container's {_px(length)}"
    if exact:
        raise ToolFailure(text + "; make them smaller or leave a child without a size.")
    return text + "; Tableau may cut children off when the dashboard is that small."


def _plan(direction: str, children: list[Child], length: float, exact: bool) -> Plan:
    """Decide even, fixed pixels, the free child and its fit for one container.

    ``length`` is the container's size in pixels along ``direction``. Content
    children count as 0 px for fixed sizes and as ``_CONTENT_PX`` for their share.
    Sizes overflowing the container are refused by ``_overflow`` when ``exact``
    is true, else noted.

    Returns:
        The plan.
    """
    count = len(children)
    visible = [i for i, c in enumerate(children) if not c.hidden]
    content = [i for i in visible if _is_content(direction, children[i])]
    sized = [i for i in visible if children[i].size is not None]
    free = [i for i in visible if _is_free_child(direction, children[i])]
    fixed: list[int | None] = [None] * count
    extents = [0.0] * count
    notes: list[str] = []
    if not sized and not content:
        for i in visible:
            extents[i] = length / len(visible)
        return Plan(True, fixed, extents, None, False, notes)

    sizes = {i: s for i in sized if (s := children[i].size) is not None}
    px: dict[int, int] = {}
    converted: dict[int, str] = {}
    for i, size in sizes.items():
        if size.unit == "px":
            px[i] = round(size.value)
        else:
            px[i] = round(size.value * length / 100)
            converted[i] = f"{size.value:g}% = {px[i]} px"
    total = sum(px.values())
    rest = length - total
    computed = False
    kept: int | None = None

    if not free:
        if (
            sizes
            and all(s.unit == "%" for s in sizes.values())
            and abs(sum(s.value for s in sizes.values()) - 100) <= _PERCENT_SLACK
        ):
            kept = max(sizes, key=lambda i: px[i])
            del converted[kept]
        else:
            if rest < 0:
                notes.append(_overflow(total, length, exact))
            elif rest > 0 and sizes:  # content alone takes its own height
                notes.append(
                    f"{_px(rest)} of the container's {_px(length)} stay empty."
                )
            if content and rest <= 0:
                notes.append(
                    "The pixel sizes already fill the column; the headline or filter "
                    "without a size takes its height from them."
                )
    else:
        if rest <= 0:
            notes.append(_overflow(total, length, exact))
        share = max(1, round(max(rest, 0) / len(free)))
        sheets = [i for i in free if children[i].has_sheet]
        if sheets:
            kept = sheets[-1]
        elif not exact:
            notes.append(
                "The children without a size are fixed at their share, since none "
                "holds a sheet; that part doesn't grow with the window."
            )
        for i in free:
            if i != kept:
                px[i] = share
                computed = True

    for i, value in px.items():
        if i != kept:
            fixed[i] = value
            extents[i] = value
    for i in content:
        extents[i] = _CONTENT_PX
    if kept is not None:
        others = sum(value for i, value in px.items() if i != kept)
        extents[kept] = max(1.0, length - others - _CONTENT_PX * len(content))
    # every visible child but the kept one is fixed or content
    fit = kept is not None and len(visible) > 1
    if converted:
        notes.append(
            "Percentages converted to pixels: " + ", ".join(converted.values()) + "."
        )
    if content and (computed or converted):
        notes.append(
            "The sizes are approximate: a headline or filter without a size counts "
            "as 0 px, so the last chart may be smaller."
        )
    total_extent = sum(extents)
    if total_extent > length:
        scale = length / total_extent
        extents = [
            max(1.0, extent * scale) if i in visible else 0.0
            for i, extent in enumerate(extents)
        ]
    return Plan(False, fixed, extents, kept, fit, notes)


def _fixed_value(size: etree._Element, dim: str) -> int | None:
    if size.get("sizing-mode") in ("automatic", "range"):
        return None
    lo, hi = size.get("min" + dim), size.get("max" + dim)
    if hi is None or lo != hi or not hi.isdigit():
        return None
    return int(hi)


def _bound(size: etree._Element, key: str) -> int | None:
    value = size.get(key)
    if value is None or not value.isdigit() or int(value) <= 0:
        return None
    return int(value)


_SOURCES = {
    "fixed": "the dashboard's fixed size",
    "minimum": "the dashboard's minimum size",
    "maximum": "the dashboard's maximum size",
    "default": "the default size, since the dashboard gives none",
}


def _dimension(size: etree._Element | None, dim: str, fallback: int) -> tuple[int, str]:
    if size is None:
        return fallback, "default"
    fixed = _fixed_value(size, dim)
    if fixed is not None:
        return fixed, "fixed"
    for key, source in (("min" + dim, "minimum"), ("max" + dim, "maximum")):
        value = _bound(size, key)
        if value is not None:
            return value, source
    return fallback, "default"


def _reference_size(size: etree._Element | None) -> RefSize:
    """Pick the pixel size computed values refer to: fixed, else minimum, maximum, default.

    Each dimension is read on its own, so half a minimum falls back per dimension.

    Returns:
        The reference size; exact only when both dimensions are fixed.
    """
    width, w_source = _dimension(size, "width", _FALLBACK[0])
    height, h_source = _dimension(size, "height", _FALLBACK[1])
    if w_source == h_source == "fixed":
        return RefSize(width, height, True, "")
    if w_source == h_source:
        note = f"Pixels computed for {width}×{height}, {_SOURCES[w_source]}."
    else:
        note = (
            f"Pixels computed for {width}×{height}: the width from "
            f"{_SOURCES[w_source]}, the height from {_SOURCES[h_source]}."
        )
    return RefSize(width, height, False, note)


def _child_boxes(
    box: tuple[int, int, int, int],
    direction: str,
    extents: list[float],
    length: float,
) -> list[tuple[int, int, int, int]]:
    """Place the children's ``x/y/w/h`` shares inside the container's box.

    Shares are of the whole dashboard, as Tableau stores them, also in nested
    containers. Along ``direction`` the children follow each other by extent;
    the other direction copies the container's box.

    Returns:
        One ``(x, y, w, h)`` per child, each length at least 1.
    """
    x, y, w, h = box
    start, box_len = (x, w) if direction == "horz" else (y, h)
    cumulative = [0.0]
    for extent in extents:
        cumulative.append(cumulative[-1] + extent)
    edges = [start + math.floor(box_len * c / length + 1e-9) for c in cumulative]
    boxes = []
    for i in range(len(extents)):
        pos, size = edges[i], max(1, edges[i + 1] - edges[i])
        boxes.append((pos, y, size, h) if direction == "horz" else (x, pos, w, size))
    return boxes


_TRUE = ("true", "1")
_EVEN = "distribute-evenly"


def _is_hidden(zone: etree._Element) -> bool:
    return zone.get("hidden") in _TRUE or zone.get("hidden-by-user") in _TRUE


def _drop(zone: etree._Element, *keys: str) -> None:
    for key in keys:
        if key in zone.attrib:
            del zone.attrib[key]


def _clear_fixed(zone: etree._Element) -> None:
    _drop(zone, "is-fixed", "fixed-size")


def _write_sizes(
    container: etree._Element, plan: Plan, children: list[etree._Element]
) -> None:
    """Write a plan's sizes: ``distribute-evenly`` on the container or fixed pixels.

    Attributes the plan doesn't call for are removed, so an earlier state never
    stays behind. Hidden children are left as they are.
    """
    if plan.even:
        container.set("layout-strategy-id", _EVEN)
    else:
        _drop(container, "layout-strategy-id")
    for child, fixed in zip(children, plan.fixed, strict=True):
        if _is_hidden(child):
            continue
        if plan.even or fixed is None:
            _clear_fixed(child)
        else:
            child.set("is-fixed", "true")
            child.set("fixed-size", str(fixed))


def _digits(zone: etree._Element) -> tuple[int, int, int, int] | None:
    values = [zone.get(k, "") for k in ("x", "y", "w", "h")]
    if not all(v.isdigit() for v in values):
        return None
    x, y, w, h = (int(v) for v in values)
    return x, y, w, h


def _scale(value: int, old_start: int, old_len: int, start: int, length: int) -> int:
    if old_len <= 0:
        return start
    return start + round((value - old_start) * length / old_len)


def _move_zone(zone: etree._Element, box: tuple[int, int, int, int]) -> None:
    """Give a zone a new ``x/y/w/h`` and scale its descendants along with it.

    Each descendant's digit ``x/y/w/h`` is mapped linearly from the zone's old box
    to the new one; values that aren't digits stay as they are.
    """
    old = _digits(zone)
    x, y, w, h = box
    if old is not None:
        ox, oy, ow, oh = old
        for inner in zone.iterdescendants("zone"):
            values = {k: inner.get(k, "") for k in ("x", "y", "w", "h")}
            if values["x"].isdigit():
                inner.set("x", str(_scale(int(values["x"]), ox, ow, x, w)))
            if values["y"].isdigit():
                inner.set("y", str(_scale(int(values["y"]), oy, oh, y, h)))
            if values["w"].isdigit():
                inner.set("w", str(_scale(int(values["w"]), 0, ow, 0, w)))
            if values["h"].isdigit():
                inner.set("h", str(_scale(int(values["h"]), 0, oh, 0, h)))
    for key, value in zip(("x", "y", "w", "h"), box, strict=True):
        zone.set(key, str(value))


def _sheets_in(zone: etree._Element) -> list[str]:
    """List the worksheets a zone shows, itself included.

    Filter cards and legends carry their sheet's name too; only zones of kind
    ``worksheet`` count.

    Returns:
        Each sheet name once, in document order.
    """
    names: list[str] = []
    for inner in zone.iter("zone"):
        name = inner.get("name")
        if name and _zone_kind(inner) == "worksheet" and name not in names:
            names.append(name)
    return names


_DIMENSION = {"horz": "width", "vert": "height"}
_WHOLE = 100000  # a zone share covering the whole dashboard


def _in_flow(zone: etree._Element) -> str | None:
    """Tell whether Tableau sizes a zone by its container's flow.

    Zones under ``<zones is-pixels='true'>`` keep their own values.

    Returns:
        ``"horz"`` or ``"vert"``, the direction of the zone's container; None when
        the zone isn't the child of a flow container.
    """
    parent = zone.getparent()
    if parent is None or parent.tag != "zone":
        return None
    direction = _zone_kind(parent)
    if direction not in _DIMENSION:
        return None
    if any(zones.get("is-pixels") in _TRUE for zones in zone.iterancestors("zones")):
        return None
    return direction


def _fixed_px(zone: etree._Element) -> int | None:
    value = zone.get("fixed-size", "")
    if zone.get("is-fixed") in _TRUE and value.isdigit():
        return int(value)
    return None


def _set_child_size(
    root: etree._Element, db: etree._Element, zone: etree._Element, share: int
) -> list[str]:
    """Fix a child of a flow container at ``share`` along the container's direction.

    ``share`` is a ``w`` or ``h`` share of the whole dashboard, converted to pixels
    of the reference size. In an even container, and in one with neither
    ``distribute-evenly`` nor a fixed child, the siblings become free children;
    fixed siblings of other containers keep their pixels. The last free sibling
    holding a sheet fills the rest, the other free ones are fixed at their share.
    No container is created. Sizes overflowing a fixed-size dashboard fail with
    the ``ToolFailure`` of ``_plan`` before anything is written.

    Returns:
        The notes for the reply: the planner's, the reference size's and the fit's.
    """
    container = zone.getparent()
    direction = _in_flow(zone)
    if container is None or direction is None:
        return []
    ref = _reference_size(db.find("size"))
    dim = ref.width if direction == "horz" else ref.height
    box = _digits(container) or (0, 0, _WHOLE, _WHOLE)
    length = max(1.0, (box[2] if direction == "horz" else box[3]) * dim / _WHOLE)
    children = container.findall("zone")
    even = container.get("layout-strategy-id") == _EVEN or not any(
        _fixed_px(child) is not None for child in children if not _is_hidden(child)
    )
    specs = []
    for child in children:
        size: Size | None = None
        if child is zone:
            size = Size(max(1, round(share * dim / _WHOLE)), "px")
        elif not even and (px := _fixed_px(child)) is not None:
            size = Size(px, "px")
        specs.append(
            Child(_zone_kind(child), size, bool(_sheets_in(child)), _is_hidden(child))
        )
    plan = _plan(direction, specs, length, ref.exact)
    _write_sizes(container, plan, children)
    boxes = _child_boxes(box, direction, plan.extents, length)
    for child, child_box in zip(children, boxes, strict=True):
        if not _is_hidden(child):
            _move_zone(child, child_box)
    notes = [*plan.notes, ref.note]
    if plan.fit and plan.kept_free is not None:
        needs = {
            sheet: {_DIMENSION[direction]}
            for sheet in _sheets_in(children[plan.kept_free])
        }
        notes.append(_apply_fits(root, db.get("name", ""), needs))
    return [note for note in notes if note]


def _is_free(zone: etree._Element) -> bool:
    """Tell a child that fills the rest of a flow container: visible, not fixed, not content.

    Returns:
        False also outside a flow and in an even container.
    """
    direction, container = _in_flow(zone), zone.getparent()
    if (
        direction is None
        or container is None
        or container.get("layout-strategy-id") == _EVEN
    ):
        return False
    if _is_hidden(zone) or zone.get("is-fixed") in _TRUE:
        return False
    return not _is_content(direction, Child(_zone_kind(zone), None, False))


def _repair_container(container: etree._Element) -> None:
    """Let the last child with a sheet fill a flow container that has no free child left.

    Its ``is-fixed``/``fixed-size`` are cleared and its sheets get the fit of the
    container's direction, also without siblings. Even containers, those under
    ``<zones is-pixels='true'>``, those with a free child and those without a sheet
    stay as they are.
    """
    direction = _zone_kind(container)
    if (
        direction not in _DIMENSION
        or container.get("layout-strategy-id") == _EVEN
        or any(z.get("is-pixels") in _TRUE for z in container.iterancestors("zones"))
    ):
        return
    children = [child for child in container.findall("zone") if not _is_hidden(child)]
    if any(_is_free(child) for child in children):
        return
    keep = next((child for child in reversed(children) if _sheets_in(child)), None)
    db = next(container.iterancestors("dashboard"), None)
    if keep is None or db is None:
        return
    _clear_fixed(keep)
    needs = {sheet: {_DIMENSION[direction]} for sheet in _sheets_in(keep)}
    _apply_fits(container.getroottree().getroot(), db.get("name", ""), needs)


def _remove_zones(zones: Iterable[etree._Element]) -> None:
    """Remove zones, then repair each container that lost a free child, once.

    Whether a zone was free is decided before any zone goes, so several zones of
    one container are judged on the container as it was.
    """
    targets = list(zones)
    lost_free: dict[etree._Element, bool] = {}
    for zone in targets:
        if (parent := zone.getparent()) is not None:
            lost_free[parent] = lost_free.get(parent, False) or _is_free(zone)
    for zone in targets:
        if (parent := zone.getparent()) is not None:
            parent.remove(zone)
    for container, lost in lost_free.items():
        if lost:
            _repair_container(container)


def _resize_note(db: etree._Element) -> str:
    """Name the zones a new dashboard size leaves at their pixels.

    Counts the fixed zones of the dashboard and of its device layouts: Tableau keeps
    their ``fixed-size`` when the dashboard grows or shrinks.

    Returns:
        ``"<n> zones keep their fixed size in pixels."``; ``""`` without a fixed zone.
    """
    n = sum(1 for zone in db.iter("zone") if _fixed_px(zone) is not None)
    if n == 0:
        return ""
    verb = "keeps its" if n == 1 else "keep their"
    return f"{_count(n, 'zone')} {verb} fixed size in pixels."
