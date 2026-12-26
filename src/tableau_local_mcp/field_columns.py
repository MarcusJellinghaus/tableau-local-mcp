"""The column a tool may write a field property on."""

from lxml import etree

from tableau_local_mcp.xml_helpers import _find_column_in_ds
from tableau_local_mcp.xml_order import _insert_in_ds_order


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
