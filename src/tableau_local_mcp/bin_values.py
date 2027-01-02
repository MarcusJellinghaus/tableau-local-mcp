"""The values of a worksheet filter on a bin.

Tableau stores the number of a bin in a filter, while people see its start value:
``start = peg + number × size``. This module holds that formula, so that every tool
translates alike. It computes with fractions, as floats put 0.3 between the bins of
size 0.1.
"""

import re
from collections.abc import Callable
from decimal import Decimal, localcontext
from fractions import Fraction
from math import floor
from typing import NamedTuple

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_refs import _stored_parts
from tableau_local_mcp.xml_helpers import _field_caption

# A stored bin number
_WHOLE = re.compile(r"-?\d{1,30}", re.ASCII)

# The plain instance of a field; min:, cnt: or sum: of a bin are no bin numbers
_PLAIN = re.compile(r"\[none:(.+):[a-z]{2}(:\d+)?\]")

# Python's parsers also take 1_000, 1/2 and other digits, and a huge exponent is slow
_NUMBER = re.compile(
    r"-?(\d{1,30}(\.\d{0,30})?|\.\d{1,30})([eE][+-]?\d{1,2})?", re.ASCII
)

_NULL = "%null%"


class _Scale(NamedTuple):
    """Where the bins start and how wide they are."""

    size: Fraction
    peg: Fraction


def _number(text: str) -> Fraction | None:
    """Read a number exactly.

    Returns:
        The value; None for text that is no plain decimal or exponent number.
    """
    return Fraction(text) if _NUMBER.fullmatch(text) else None


def _scale(col: etree._Element) -> _Scale | None:
    """Read size and peg of a bin column; a missing peg counts as 0.

    Both are taken as the shortest decimal of their float, so that a stored
    ``0.10000000000000001`` counts as 0.1.

    Returns:
        The scale; None without a positive size or with a size or peg that is no number.
    """
    calc = col.find("calculation")
    if calc is None:
        return None
    read: list[Fraction] = []
    for text in (calc.get("size", ""), calc.get("peg", "0")):
        value = _number(text)
        if value is None:
            return None
        read.append(Fraction(repr(float(value))))
    size, peg = read
    return _Scale(size, peg) if size > 0 else None


def _shown_number(value: Fraction) -> str:
    """Write a number as a plain decimal, without exponent or trailing zeros.

    Returns:
        The text, e.g. ``500`` or ``0.25``.
    """
    with localcontext(prec=60):
        number = Decimal(value.numerator) / value.denominator
        return format(number.normalize(), "f")


def _plain_bin(ds: etree._Element, instance: str) -> etree._Element | None:
    """Find the bin column behind a plain instance such as ``[none:Size:ok]``.

    Returns:
        The datasource's ``<column>``; None for another derivation or a field that is
        no bin.
    """
    match = _PLAIN.fullmatch(instance)
    if match is None:
        return None
    name = f"[{match.group(1)}]"
    return next(
        (
            col
            for col in ds.findall("column")
            if col.get("name") == name
            and col.find("calculation[@class='bin']") is not None
        ),
        None,
    )


def _bin_number(value: str, scale: _Scale, label: str) -> str:
    """Give the number of the bin that starts at ``value``.

    Returns:
        The number as a plain integer.

    Raises:
        ToolFailure: If the value is no number or no start of a bin.
    """
    size, peg = scale
    bins = f"'{label}' (size {_shown_number(size)})"
    start = _number(value)
    if start is None:
        raise ToolFailure(
            f"'{value}' is not a number. A filter on the bin {bins} takes the start"
            f" values of its bins, e.g. {_shown_number(peg)},"
            f" {_shown_number(peg + size)}."
        )
    number = (start - peg) / size
    if number.denominator != 1:
        below = peg + floor(number) * size
        raise ToolFailure(
            f"'{value}' is no start of a bin of {bins}. Nearest:"
            f" {_shown_number(below)}, {_shown_number(below + size)}."
        )
    return str(number.numerator)


def _bin_filter_values(
    root: etree._Element,
    ds: etree._Element,
    instance: str,
    filter_type: str,
    values: list[str] | None,
) -> list[str] | None:
    """Turn the start values given for a filter on a bin into the stored bin numbers.

    ``instance`` is the filtered field's instance, e.g. ``[none:Size:ok]``; the bin's
    definition is taken from the datasource ``ds``. ``%null%`` stays as it is, and
    values that name the same bin become one.

    Returns:
        The values to store; ``values`` unchanged for a field that is no plain bin.

    Raises:
        ToolFailure: For a range filter on a bin, a bin sized by a parameter or
            without a usable size, and a value that is no start of a bin.
    """
    col = _plain_bin(ds, instance)
    calc = None if col is None else col.find("calculation")
    if col is None or calc is None:
        return values
    label = col.get("caption") or col.get("name", "").strip("[]")
    source = _field_caption(root, f"[{ds.get('name')}].{calc.get('formula')}")
    if filter_type == "quantitative":
        raise ToolFailure(
            f"'{label}' is a bin, which takes no range filter. Give the start values"
            " of its bins with filter_type='categorical', or filter the range of"
            f" '{source}' itself with apply_to='rows'."
        )
    if not values:
        return values
    parameter = calc.get("size-parameter")
    if parameter is not None:
        raise ToolFailure(
            f"'{label}' is sized by the parameter"
            f" '{_field_caption(root, parameter)}', so listed values would show other"
            f" bins when it changes. Use mode 'all', or a range filter on '{source}'"
            " with filter_type='quantitative' and apply_to='rows'."
        )
    scale = _scale(col)
    if scale is None:
        raise ToolFailure(
            f"'{label}' has no usable bin size, so its bins have no start values."
            " Set one with modify_field(bin_size=…)."
        )
    return list(
        dict.fromkeys(
            value if value == _NULL else _bin_number(value, scale, label)
            for value in values
        )
    )


def _bin_order(stored: str) -> tuple[int, int, str]:
    """Sort key of a stored member of a bin filter.

    Returns:
        A key that puts whole numbers first, by number, then other values as text,
        and ``%null%`` last.
    """
    if _WHOLE.fullmatch(stored):
        return 0, int(stored), ""
    return (2, 0, "") if stored == _NULL else (1, 0, stored)


def _defined_in_copy(ds: etree._Element, ws: etree._Element, instance: str) -> bool:
    """Tell whether only the sheet's copy of the datasource knows the field as a bin.

    Returns:
        True for a plain instance of a field the datasource has no column of, while
        the sheet's dependencies define it as a bin.
    """
    match = _PLAIN.fullmatch(instance)
    if match is None:
        return False
    name = f"[{match.group(1)}]"
    if any(col.get("name") == name for col in ds.findall("column")):
        return False
    return any(
        _plain_bin(deps, instance) is not None
        for deps in ws.iterfind(".//datasource-dependencies")
        if deps.get("datasource") == ds.get("name")
    )


def _bin_reader(
    root: etree._Element,
    own: etree._Element | None,
    ws: etree._Element,
    column: str,
) -> Callable[[str], str] | None:
    """Make the converter from the stored members of a filter to start values.

    ``own`` is the sheet's datasource, ``column`` the filter's column. Without a
    bin size (sized by a parameter, unusable or with its definition gone) the
    converter names the bin by its number.

    Returns:
        The converter, which leaves ``%null%`` and values that are no whole number
        as stored; None for a column that is no plain bin.
    """
    ds, instance = _stored_parts(root, own if own is not None else root, column)
    col = _plain_bin(ds, instance)
    if col is None and not _defined_in_copy(ds, ws, instance):
        return None
    calc = None if col is None else col.find("calculation")
    scale = None
    if col is not None and calc is not None and calc.get("size-parameter") is None:
        scale = _scale(col)

    def convert(stored: str) -> str:
        if not _WHOLE.fullmatch(stored):
            return stored
        if scale is None:
            return f"bin number {stored}"
        return _shown_number(scale.peg + int(stored) * scale.size)

    return convert
