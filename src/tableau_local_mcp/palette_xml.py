"""The colour field of a sheet and where its palette is stored.

Tableau reads the palette of a continuous colour field from the sheet's mark style
rule, and that of any other colour field from the mark style rule of the field's
datasource, keyed by the bare column instance; there it applies to every sheet
coloured by that field. A custom palette's colours go into the workbook's
<preferences>.
"""

import copy

from lxml import etree

from tableau_local_mcp.formula_text import _split_chain, _unbracket
from tableau_local_mcp.xml_helpers import (
    _ds_label,
    _field_caption,
    _ref_datasource,
    _table_style_rule,
)
from tableau_local_mcp.xml_order import (
    _WORKBOOK_ORDER,
    _insert_in_ds_order,
    _insert_in_order,
)

# Date part prefix of a column instance -> the word a palette name shows
_DATE_PARTS = {
    "yr": "Year",
    "qr": "Quarter",
    "mn": "Month",
    "wk": "Week",
    "dy": "Day",
    "tyr": "Year",
    "tqr": "Quarter",
    "tmn": "Month",
    "twk": "Week",
    "tdy": "Day",
}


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


def _ref_parts(field: str) -> tuple[str, str]:
    """Split a colour ref into its datasource name and bare instance.

    Returns:
        ``[ds].[none:R:nk]`` as ``("ds", "[none:R:nk]")``; ``("", field)`` for a ref
        that is no chain of two names.
    """
    split = _split_chain(field)
    if split is None:
        return "", field
    return _unbracket(split[0]), split[1]


def _is_continuous(table: etree._Element, field: str) -> bool:
    """Whether the sheet's colour field is continuous.

    The field's column-instance, else its <column> copy, in the sheet's
    <datasource-dependencies> of the ref's datasource decides: continuous when its
    ``type`` is 'quantitative'. Without either, a 'qk' part after the field name
    decides (``sum:A:qk``, ``pcto:sum:A:qk:2``).

    Returns:
        True for a continuous colour field.
    """
    ds_name, instance = _ref_parts(field)
    deps = [
        d
        for d in table.findall("view/datasource-dependencies")
        if d.get("datasource") == ds_name
    ]
    for tag in ("column-instance", "column"):
        for dep in deps:
            for elem in dep.findall(tag):
                if elem.get("name") == instance:
                    return elem.get("type") == "quantitative"
    parts = _unbracket(instance).split(":")
    return len(parts) >= 3 and "qk" in parts[2:]


def _new_encoding(rule: etree._Element, field: str, kind: str) -> etree._Element:
    """Replace the rule's colour encodings of the field by a fresh one.

    Returns:
        The new ``<encoding attr='color' field=… type=…>``.
    """
    for enc in rule.findall("encoding"):
        if enc.get("attr") == "color" and enc.get("field") == field:
            rule.remove(enc)
    return etree.SubElement(rule, "encoding", attr="color", field=field, type=kind)


def _ds_mark_rule(ds: etree._Element) -> etree._Element:
    """Find or create the datasource's <style> and its mark <style-rule>.

    Returns:
        The ``<style-rule element='mark'>`` of the datasource.
    """
    style = ds.find("style")
    if style is None:
        style = _insert_in_ds_order(ds, "style")
    for rule in style.findall("style-rule"):
        if rule.get("element") == "mark":
            return rule
    return etree.SubElement(style, "style-rule", element="mark")


def _copy_instance(table: etree._Element, ds: etree._Element, instance: str) -> None:
    """Copy the sheet's column-instance into the datasource, unless it has one already.

    A field without a column-instance on the sheet (a group, a set) gets none.
    """
    if any(ci.get("name") == instance for ci in ds.findall("column-instance")):
        return
    for deps in table.findall("view/datasource-dependencies"):
        if deps.get("datasource") != ds.get("name"):
            continue
        for ci in deps.findall("column-instance"):
            if ci.get("name") == instance:
                new = _insert_in_ds_order(ds, "column-instance")
                for key, value in ci.attrib.items():
                    new.set(key, value)
                new.extend(copy.deepcopy(child) for child in ci)
                return


def _palette_encoding(
    root: etree._Element, table: etree._Element, field: str
) -> etree._Element:
    """Return a fresh <encoding attr='color'> for the field, where Tableau reads it.

    A continuous field gets it in the sheet's mark rule, type 'interpolated'. Any
    other field gets it in the mark rule of the datasource the ref names, keyed by the
    bare instance, type 'palette'; the sheet's column-instance is copied there, and the
    sheet's own entry for the field, which Tableau ignores, is removed. An existing
    encoding for the field is replaced, so a rule holds one per field; callers add
    the palette details.

    Returns:
        The new ``<encoding>`` element.
    """
    ds_part, instance = _ref_parts(field)
    if _is_continuous(table, field) or not ds_part:
        return _new_encoding(_table_style_rule(table, "mark"), field, "interpolated")
    ds = _ref_datasource(root, f"[{ds_part}]", field)
    for rule in table.findall("style/style-rule"):
        if rule.get("element") == "mark":
            for enc in rule.findall("encoding"):
                if enc.get("attr") == "color" and enc.get("field") == field:
                    rule.remove(enc)
    enc = _new_encoding(_ds_mark_rule(ds), instance, "palette")
    _copy_instance(table, ds, instance)
    return enc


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


def _ds_encoding(root: etree._Element, field: str) -> etree._Element | None:
    """Return the colour encoding of the field in its datasource's mark rule, if any.

    Returns:
        The ``<encoding attr='color'>`` keyed by the bare instance, or None.
    """
    ds_name, instance = _ref_parts(field)
    ds = _named_ds(root, ds_name)
    if ds is None:
        return None
    for enc in ds.findall("style/style-rule[@element='mark']/encoding"):
        if enc.get("attr") == "color" and enc.get("field") == instance:
            return enc
    return None


def _palette_name(root: etree._Element, field: str) -> str:
    """Name for a custom palette of the field: free or already this field's own.

    The candidates are the field's caption, then the caption with the date part (for
    a date part) or the datasource label in parentheses, then that name numbered 2,
    3, …. A name is free when no <preferences> palette has it.

    Returns:
        The first candidate that is free or the field's current palette.
    """
    caption = _field_caption(root, field)
    ds_name, instance = _ref_parts(field)
    prefix = _unbracket(instance).split(":", 1)[0]
    if prefix in _DATE_PARTS:
        second = f"{caption} ({_DATE_PARTS[prefix]})"
    else:
        ds = _named_ds(root, ds_name)
        second = f"{caption} ({_ds_label(ds) if ds is not None else ds_name})"
    taken = {p.get("name") for p in root.findall("preferences/color-palette")}
    own_enc = _ds_encoding(root, field)
    own = own_enc.get("palette") if own_enc is not None else None
    number = 1
    name = caption
    while name in taken and name != own:
        number += 1
        name = second if number == 2 else f"{second} {number - 1}"
    return name


def _sheets_coloured_by(root: etree._Element, field: str) -> list[str]:
    """Names of the worksheets whose colour field is this ref, in file order.

    Returns:
        The worksheet names.
    """
    names = []
    for ws in root.findall("./worksheets/worksheet"):
        table = ws.find("table")
        if table is not None and _color_field(table) == field:
            names.append(ws.get("name", ""))
    return names


def _encoding_palette(enc: etree._Element) -> str | None:
    """Return the palette name of a colour encoding: its attribute or nested palette.

    Returns:
        The name, or None when the encoding names none.
    """
    nested = enc.find("color-palette")
    return enc.get("palette") or (nested.get("name") if nested is not None else None)


def _sheet_palettes(
    root: etree._Element, table: etree._Element
) -> list[dict[str, str]]:
    """The palettes Tableau applies to the sheet, as ``{field ref: palette}``.

    Those of continuous fields come from the sheet's mark rule; the colour field's
    palette, for a field that is not continuous, from its datasource's mark rule. Sheet
    entries of non-continuous fields are ignored, as Tableau ignores them.

    Returns:
        One dict per palette, in that order.
    """
    palettes = []
    for enc in table.findall(
        "style/style-rule[@element='mark']/encoding[@attr='color']"
    ):
        field = enc.get("field", "?")
        palette = _encoding_palette(enc)
        if palette and _is_continuous(table, field):
            palettes.append({field: palette})
    color = _color_field(table)
    if color is not None and not _is_continuous(table, color):
        ds_enc = _ds_encoding(root, color)
        ds_palette = _encoding_palette(ds_enc) if ds_enc is not None else None
        if ds_palette:
            palettes.append({color: ds_palette})
    return palettes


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
