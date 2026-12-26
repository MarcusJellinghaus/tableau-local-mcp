"""A datasource's fields, their shown names, and the column a tool may write a field property on."""

from lxml import etree

from tableau_local_mcp.formula_text import _unbracket
from tableau_local_mcp.xml_helpers import (
    _field_candidates,
    _field_column,
    _find_column_in_ds,
)
from tableau_local_mcp.xml_order import _insert_in_ds_order


def _datasource_fields(ds: etree._Element) -> dict[str, etree._Element]:
    """Collect each field of a datasource once, by its internal name.

    Columns with a role come first, so they win over the raw connection copy of a
    field; a field stored only as a raw column gets the role and type Tableau gives
    it by default. The internal table object is not a field.

    Returns:
        Unbracketed internal name -> column, in datasource order.
    """
    fields: dict[str, etree._Element] = {}
    for candidate in _field_candidates(ds):
        if candidate.get("datatype") == "table":
            continue
        field = candidate if candidate.get("role") else _field_column(candidate)
        fields.setdefault(_unbracket(field.get("name", "")), field)
    return fields


def _field_labels(fields: dict[str, etree._Element]) -> dict[str, str]:
    """Name each field as the user sees it, telling apart fields with equal captions.

    Returns:
        Internal name -> caption (internal name without caption); a caption that
        several fields share gets the stored internal name added, ``caption [key]``.
    """
    shown = {key: col.get("caption") or key for key, col in fields.items()}
    counts: dict[str, int] = {}
    for caption in shown.values():
        counts[caption] = counts.get(caption, 0) + 1
    return {
        key: (
            f"{caption} {fields[key].get('name') or f'[{key}]'}"
            if counts[caption] > 1
            else caption
        )
        for key, caption in shown.items()
    }


def _editable_column(
    ds: etree._Element, field_name: str, *, ignore_case: bool = False
) -> etree._Element | None:
    """Find the field's column in the datasource tree, creating it for a field stored only in the connection.

    A raw connection field gets a complete direct <column> (name, datatype, role and type
    from ``_field_column``) at its place in the datasource; the raw columns stay unchanged.
    A second call for the same field finds that column again instead of adding another.

    Returns:
        The column element of the workbook tree, or None when no field matches.
    """
    col = _find_column_in_ds(ds, field_name, ignore_case=ignore_case)
    if col is None or col.getparent() is not None:
        return col
    new = _insert_in_ds_order(ds, "column")
    new.attrib.update(col.attrib)
    return new
