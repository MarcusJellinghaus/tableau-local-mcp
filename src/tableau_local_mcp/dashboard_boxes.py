"""The ``x/y/w/h`` shares of dashboard zones, and moving a zone with its descendants.

Tableau stores a zone's ``x/y/w/h`` as shares of the whole dashboard (``100000``
covers it), also for zones in nested containers.
"""

import math

from lxml import etree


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
