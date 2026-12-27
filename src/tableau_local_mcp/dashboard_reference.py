"""The size of a dashboard in pixels, read from its ``<size>``.

Every pixel value computed for a dashboard's containers refers to one size: the
fixed size, else the minimum, the maximum or a default. Plain XML helpers: the
module imports nothing from the package.
"""

from dataclasses import dataclass

from lxml import etree

_FALLBACK = (1200, 900)  # reference size when the dashboard gives none


@dataclass(frozen=True)
class RefSize:
    """The pixel size every computed value of a dashboard refers to."""

    width: int
    height: int
    exact: bool  # the dashboard size is fixed
    note: str  # "" when exact, else which size the pixels were computed for


def _fixed_value(size: etree._Element, dim: str) -> int | None:
    """Read the fixed value of ``dim`` (``"width"`` or ``"height"``) of a ``<size>``.

    Returns:
        The value when the size is fixed in that dimension (min equals max), else None.
    """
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
