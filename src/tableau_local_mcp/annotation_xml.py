"""The corners of an area note, tied to the values on the sheet's Rows and Columns.

Tableau shows an area note only with a <top-left> and a <bottom-right> corner. Each
corner names a place on both axes: for a text field one of its values (a cell, with a
``cell-offset`` of 0 at its top-left and 1 at its bottom-right), for an aggregated
measure a number of its axis, for an empty shelf the whole pane. Other shelves (dates,
sets, groups, several fields, …) are refused: no corner form for them is known to work.
"""

import math

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.formula_text import _is_name_chain, _split_chain, _unbracket
from tableau_local_mcp.value_keys import _value_key
from tableau_local_mcp.xml_helpers import _AGGREGATIONS, _find_column_in_ds

Position = list[str | float]

_SHELF_LABELS = {"rows": "Rows", "cols": "Columns"}
_NEEDED = (
    "a note can be tied only to a shelf that is empty or holds one text field or one "
    "aggregated measure."
)


def _named_ds(root: etree._Element, ds_name: str) -> etree._Element | None:
    """Return the top-level datasource of that internal name, or None.

    Returns:
        The ``<datasource>`` element, or None.
    """
    return next(
        (
            d
            for d in root.findall("./datasources/datasource")
            if d.get("name") == ds_name
        ),
        None,
    )


def _shelf_column(
    table: etree._Element, ds: etree._Element | None, ds_name: str, instance: str
) -> etree._Element | None:
    """Find the <column> behind a shelf's column instance.

    The sheet's <datasource-dependencies> of the datasource come first: the copy that
    the column-instance names, or a copy of the instance's own name (a group). Else
    the datasource's column of that field name.

    Returns:
        The <column> element, or None when neither has it.
    """
    deps = [
        d
        for d in table.findall("view/datasource-dependencies")
        if d.get("datasource") == ds_name
    ]
    column_name = instance
    for dep in deps:
        for ci in dep.findall("column-instance"):
            if ci.get("name") == instance:
                column_name = ci.get("column", instance)
    for dep in deps:
        for col in dep.findall("column"):
            if col.get("name") == column_name:
                return col
    if ds is None:
        return None
    if column_name == instance:
        parts = _unbracket(instance).split(":")
        name = ":".join(parts[1:-1]) if len(parts) >= 3 else parts[0]
    else:
        name = _unbracket(column_name)
    return _find_column_in_ds(ds, name)


def _is_set(ds: etree._Element | None, instance: str, prefix: str) -> bool:
    """Whether the instance is a set: prefix ``io`` or a <group> of the datasource.

    Returns:
        True for a set.
    """
    if prefix == "io":
        return True
    if ds is None:
        return False
    name = _unbracket(instance)
    return any(_unbracket(g.get("name", "")) == name for g in ds.findall("group"))


def _refusal(
    instance: str, parts: list[str], col: etree._Element | None, is_set: bool
) -> str | None:
    """The reason a single field can't hold a note corner, or None when it can.

    Returns:
        The reason, such as ``a set``; None for a text field (``none:X:nk``, datatype
        string) or an aggregated measure (``<agg>:X:qk``, datatype integer or real).
    """
    datatype = col.get("datatype", "") if col is not None else ""
    calc = col.find("calculation") if col is not None else None
    calc_class = calc.get("class") if calc is not None else None
    name = _unbracket(col.get("name", "")) if col is not None else _unbracket(instance)
    reasons = [
        (instance == "[:Measure Names]", "Measure Names"),
        (instance == "[Multiple Values]", "Measure Values"),
        (is_set, "a set"),
        (calc_class == "categorical-bin", "a group"),
        (calc_class == "bin", "a bin"),
        (datatype in ("date", "datetime"), "a date"),
        (name.endswith("(generated)"), "generated latitude or longitude"),
        (len(parts) > 3, "a table calculation"),
    ]
    dimension = parts[0] == "none" and parts[-1] != "qk"
    reasons += [
        (dimension and datatype in ("integer", "real"), "a number dimension"),
        (dimension and datatype == "boolean", "a yes/no dimension"),
    ]
    for matched, reason in reasons:
        if matched:
            return reason
    text = parts[0] == "none" and parts[-1] == "nk" and datatype == "string"
    measure = (
        parts[0] in _AGGREGATIONS
        and parts[-1] == "qk"
        and datatype in ("integer", "real")
    )
    if len(parts) == 3 and (text or measure):
        return None
    return "neither a text field nor an aggregated measure"


def _field_label(
    ds: etree._Element | None, instance: str, col: etree._Element | None
) -> str:
    """Name a shelf field for a message: its caption, else its field name.

    Returns:
        The caption of the column or set, else the field name of the instance.
    """
    if col is not None:
        return col.get("caption") or _unbracket(col.get("name", ""))
    parts = _unbracket(instance).split(":")
    name = ":".join(parts[1:-1]) if len(parts) >= 3 else parts[0]
    if ds is not None:
        for group in ds.findall("group"):
            if _unbracket(group.get("name", "")) == name:
                return group.get("caption") or name
    return name


def _shelf_field(table: etree._Element, shelf: str) -> tuple[str, str] | None:
    """Classify a shelf: None when empty, ('text', ref) or ('measure', ref).

    Returns:
        None for an empty shelf, else the kind of its one field and its ref.

    Raises:
        ToolFailure: For any other shelf, with the reason.
    """
    label = _SHELF_LABELS[shelf]
    elem = table.find(shelf)
    text = (elem.text or "").strip() if elem is not None else ""
    if not text:
        return None
    if not _is_name_chain(text):
        raise ToolFailure(f"{label} has several fields; {_NEEDED}")
    split = _split_chain(text)
    ds_name, instance = (
        (_unbracket(split[0]), split[1]) if split is not None else ("", text)
    )
    ds = _named_ds(table.getroottree().getroot(), ds_name)
    parts = _unbracket(instance).split(":")
    col = _shelf_column(table, ds, ds_name, instance)
    reason = _refusal(instance, parts, col, _is_set(ds, instance, parts[0]))
    if reason is None:
        return ("text" if parts[0] == "none" else "measure"), text
    if reason in ("Measure Names", "Measure Values"):
        raise ToolFailure(f"{label} has {reason}; {_NEEDED}")
    field = _field_label(ds, instance, col)
    raise ToolFailure(f"{label} has '{field}', {reason}; {_NEEDED}")


def _field_name(table: etree._Element, ref: str) -> str:
    """Name an accepted shelf field for a message.

    Returns:
        The caption of the field's column, else its field name.
    """
    split = _split_chain(ref)
    if split is None:
        return _unbracket(ref)
    ds_name, instance = _unbracket(split[0]), split[1]
    ds = _named_ds(table.getroottree().getroot(), ds_name)
    return _field_label(ds, instance, _shelf_column(table, ds, ds_name, instance))


def _corner_values(
    table: etree._Element, shelf: str, values: Position | None
) -> tuple[str, str, tuple[str, str]]:
    """Check a shelf's position and return its kind, ref and the two corner values.

    Returns:
        ``(kind, ref, (top-left, bottom-right))``: kind 'empty', 'text' or 'measure';
        text values written as Tableau writes a string key, numbers as floats.

    Raises:
        ToolFailure: For a missing or wrong position, or a position for an empty shelf.
    """
    label = _SHELF_LABELS[shelf]
    arg = f"{shelf}_position"
    kind_ref = _shelf_field(table, shelf)
    if kind_ref is None:
        if values:
            raise ToolFailure(f"{label} is empty: leave {arg} out.")
        return "empty", "", ("", "")
    kind, ref = kind_ref
    field = _field_name(table, ref)
    if kind == "text":
        if not values or len(values) > 2:
            raise ToolFailure(
                f"{label} has '{field}': give {arg} with one or two of its values."
            )
        keys = [_value_key(str(v), "string") for v in values]
        return kind, ref, (keys[0], keys[-1])
    if not values or len(values) != 2:
        raise ToolFailure(
            f"{label} has '{field}': give {arg} with two numbers of its axis."
        )
    numbers = []
    for value in values:
        try:
            number = float(value)
        except ValueError:
            number = math.nan
        if not math.isfinite(number):
            raise ToolFailure(
                f"{arg} for '{field}' must be numbers of its axis, not '{value}'."
            )
        numbers.append(number)
    low, high = sorted(numbers)
    pair = (low, high) if shelf == "cols" else (high, low)
    return kind, ref, (repr(pair[0]), repr(pair[1]))


def _write_coord(
    vc: etree._Element, tag: str, kind: str, ref: str, value: str, side: int
) -> None:
    """Append one coordinate (``x-coord`` or ``y-coord``) of a corner."""
    if kind == "measure":
        coord = etree.SubElement(vc, tag, {"axis-value": value})
        node = etree.SubElement(coord, "node-reference")
        etree.SubElement(node, "axis").text = ref
        return
    coord = etree.SubElement(vc, tag, {"cell-offset": str(side)})
    node = etree.SubElement(coord, "node-reference")
    if kind == "text":
        etree.SubElement(etree.SubElement(node, "fields"), "field").text = ref
        bucket = etree.SubElement(etree.SubElement(node, "multibucket"), "bucket")
        bucket.text = value


def _add_corners(
    anno: etree._Element,
    table: etree._Element,
    rows: Position | None,
    cols: Position | None,
) -> bool:
    """Append <top-left> and <bottom-right> to an area annotation, tied to the shelves.

    Columns give each corner's ``x-coord``, Rows its ``y-coord``. A shelf the note
    can't be tied to, a missing or wrong position, or a position for an empty shelf
    raises ToolFailure from ``_corner_values`` before anything is written; the message
    names the shelf, the field and what is needed.

    Returns:
        True when a corner names a text value (the reply then says the note shows only
        where that value is on the sheet).
    """
    x_kind, x_ref, x_values = _corner_values(table, "cols", cols)
    y_kind, y_ref, y_values = _corner_values(table, "rows", rows)
    for side, corner in enumerate(("top-left", "bottom-right")):
        vc = etree.SubElement(
            etree.SubElement(anno, corner), "visual-coordinate", {"class": "axis"}
        )
        _write_coord(vc, "x-coord", x_kind, x_ref, x_values[side], side)
        _write_coord(vc, "y-coord", y_kind, y_ref, y_values[side], side)
        etree.SubElement(vc, "page-reference")
    return "text" in (x_kind, y_kind)
