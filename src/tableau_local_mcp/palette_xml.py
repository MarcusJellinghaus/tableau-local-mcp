"""The colour field of a sheet and where its palette is stored.

The palette encoding sits in the sheet's mark style rule; a custom palette's colours
go into the workbook's <preferences>.
"""

from lxml import etree

from tableau_local_mcp.xml_helpers import _table_style_rule
from tableau_local_mcp.xml_order import _WORKBOOK_ORDER, _insert_in_order


def _color_field(table: etree._Element) -> str | None:
    """Return the column of the first <encodings>/<color> in the table's panes, or None.

    Returns:
        The colour encoding's ``column`` reference, or None without a colour encoding.
    """
    for color in table.findall("panes/pane/encodings/color"):
        column = color.get("column")
        if column:
            return column
    return None


def _palette_encoding(table: etree._Element, field: str) -> etree._Element:
    """Return a fresh <encoding attr='color' field=…> in the table's mark style rule.

    An existing one for the field is removed first, so the rule holds one per field;
    ``type`` is 'interpolated' for a measure (ref ends in ':qk]') and 'palette'
    otherwise; callers add palette details.

    Returns:
        The new ``<encoding>`` element.
    """
    rule = _table_style_rule(table, "mark")
    for enc in rule.findall("encoding"):
        if enc.get("attr") == "color" and enc.get("field") == field:
            rule.remove(enc)
    enc = etree.SubElement(rule, "encoding")
    enc.set("attr", "color")
    enc.set("field", field)
    enc.set("type", "interpolated" if field.endswith(":qk]") else "palette")
    return enc


def _workbook_palette(root: etree._Element, name: str, colors: list[str]) -> None:
    """Write <color-palette name=… type='regular'> into <preferences>, once per name."""
    prefs = root.find("preferences")
    if prefs is None:
        prefs = _insert_in_order(root, "preferences", _WORKBOOK_ORDER)
    for old in prefs.findall("color-palette"):
        if old.get("name") == name:
            prefs.remove(old)
    palette = etree.SubElement(prefs, "color-palette", name=name, type="regular")
    for color in colors:
        etree.SubElement(palette, "color").text = color
