"""Sizes of the children of dashboard containers, as Tableau respects them.

Tableau ignores ``w``/``h`` inside a ``layout-flow`` container. Only
``layout-strategy-id='distribute-evenly'`` on the container or
``is-fixed='true' fixed-size='<px>'`` on a child set a size there; a free child
fills the rest only if its sheets can stretch (a fit in the dashboard's
viewpoint). The planner here decides, per container, which of these to write.
"""

import math
import re
from dataclasses import dataclass
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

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


def _is_free(direction: str, child: Child) -> bool:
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
        if child is not None and _is_free(direction, child):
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
    free = [i for i in visible if _is_free(direction, children[i])]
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
            elif rest > 0:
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
