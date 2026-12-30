"""Tests for the palette helpers in palette_xml."""

import pytest
from lxml import etree

from tableau_local_mcp.palette_xml import (
    _color_field,
    _measure_colors,
    _palette_encoding,
    _palette_name,
    _sheet_palettes,
    _sheets_coloured_by,
    _sheets_showing,
)

_DEPS = """
<datasource-dependencies datasource='ds'>
  <column caption='Product' datatype='string' name='[Product]' role='dimension' type='nominal'/>
  <column-instance column='[Product]' derivation='None' name='[none:Product:nk]' pivot='key' type='nominal'/>
  <column datatype='real' name='[Multiple Values]' role='measure' type='quantitative'/>
  <column datatype='real' name='[Latitude (generated)]' role='measure' type='quantitative'/>
  <column-instance column='[Order Date]' derivation='Year' name='[yr:Order Date:ok]' pivot='key' type='ordinal'/>
</datasource-dependencies>
"""


def _workbook(color: str = "[ds].[none:Product:nk]", extra: str = "") -> etree._Element:
    """Two sheets coloured by ``color`` and one by a measure; ``extra`` in <workbook>."""
    sheet = (
        "<worksheet name='{name}'><table><view>" + _DEPS + "</view>"
        "<panes><pane><encodings><color column='{color}'/></encodings></pane></panes>"
        "</table></worksheet>"
    )
    return etree.fromstring(
        "<workbook>"
        f"{extra}"
        "<datasources><datasource caption='Sales' name='ds'>"
        "<column caption='Product' datatype='string' name='[Product]' role='dimension' type='nominal'/>"
        "<column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal'/>"
        "<column caption='Product (group)' datatype='string' name='[Product (group)]' role='dimension' type='nominal'/>"
        "<group caption='Top Products' name='[Product Set]'/>"
        "</datasource></datasources>"
        "<worksheets>"
        + sheet.format(name="S1", color=color)
        + sheet.format(name="S2", color=color)
        + sheet.format(name="S3", color="[ds].[sum:Amount:qk]")
        + "</worksheets></workbook>"
    )


def _table(root: etree._Element, name: str = "S1") -> etree._Element:
    table = root.find(f"worksheets/worksheet[@name='{name}']/table")
    assert table is not None
    return table


def _ds_encodings(root: etree._Element) -> list[etree._Element]:
    return root.findall(
        "datasources/datasource/style/style-rule[@element='mark']/encoding"
    )


def test_color_field_is_none_without_color_encoding() -> None:
    """A pane with other encodings but no <color> has no colour field."""
    table = etree.fromstring(
        "<table><panes><pane><encodings><size column='[ds].[sum:A:qk]'/>"
        "</encodings></pane></panes></table>"
    )

    assert _color_field(table) is None


def test_color_field_returns_first_color_column() -> None:
    """The column of the first pane's <color> is the colour field."""
    table = etree.fromstring(
        "<table><panes><pane><encodings><color column='[ds].[none:R:nk]'/>"
        "</encodings></pane></panes></table>"
    )

    assert _color_field(table) == "[ds].[none:R:nk]"


def test_palette_encoding_of_text_field_goes_into_the_datasource() -> None:
    """Bare field, type 'palette', the sheet's column-instance copied, old sheet entry gone."""
    root = _workbook()
    table = _table(root)
    etree.SubElement(table, "style").append(
        etree.fromstring(
            "<style-rule element='mark'><encoding attr='color' "
            "field='[ds].[none:Product:nk]' palette='old' type='palette'/></style-rule>"
        )
    )

    enc = _palette_encoding(root, table, "[ds].[none:Product:nk]")

    assert _ds_encodings(root) == [enc]
    assert (enc.get("attr"), enc.get("field"), enc.get("type")) == (
        "color",
        "[none:Product:nk]",
        "palette",
    )
    ds = root.find("datasources/datasource")
    assert ds is not None
    instances = ds.findall("column-instance")
    assert [ci.get("name") for ci in instances] == ["[none:Product:nk]"]
    assert instances[0].get("type") == "nominal"
    assert [c.tag for c in ds] == [
        "column",
        "column",
        "column",
        "column-instance",
        "group",
        "style",
    ]
    assert not table.findall("style/style-rule/encoding")


def test_palette_encoding_twice_leaves_one_encoding() -> None:
    """A second call for the same field replaces the first datasource encoding."""
    root = _workbook()
    table = _table(root)

    first = _palette_encoding(root, table, "[ds].[none:Product:nk]")
    first.set("palette", "old")
    second = _palette_encoding(root, _table(root, "S2"), "[ds].[none:Product:nk]")

    assert _ds_encodings(root) == [second]
    assert second.get("palette") is None
    assert len(root.findall("datasources/datasource/column-instance")) == 1


def test_palette_encoding_of_a_group_copies_no_instance() -> None:
    root = _workbook("[ds].[Product (group)]")

    enc = _palette_encoding(root, _table(root), "[ds].[Product (group)]")

    assert enc.get("field") == "[Product (group)]"
    assert not root.findall("datasources/datasource/column-instance")


def test_palette_encoding_of_measure_stays_at_the_sheet() -> None:
    """A continuous field gets type 'interpolated' in the sheet's mark rule."""
    root = _workbook()
    table = _table(root, "S3")

    enc = _palette_encoding(root, table, "[ds].[sum:Amount:qk]")

    assert enc.get("type") == "interpolated"
    assert table.findall("style/style-rule[@element='mark']/encoding") == [enc]
    assert not _ds_encodings(root)
    assert [c.tag for c in table] == ["view", "style", "panes"]


def _prefs(*names: str) -> str:
    palettes = "".join(f"<color-palette name='{n}' type='regular'/>" for n in names)
    return f"<preferences>{palettes}</preferences>"


@pytest.mark.parametrize(
    ("field", "taken", "expected"),
    [
        ("[ds].[none:Product:nk]", (), "Product"),
        ("[ds].[none:Product:nk]", ("Product",), "Product (Sales)"),
        ("[ds].[yr:Order Date:ok]", ("Order Date",), "Order Date (Year)"),
        (
            "[ds].[none:Product:nk]",
            ("Product", "Product (Sales)", "Product (Sales) 2"),
            "Product (Sales) 3",
        ),
        ("[ds].[Product Set]", (), "Top Products"),
    ],
    ids=["free", "taken", "date_part", "numbered", "set"],
)
def test_palette_name(field: str, taken: tuple[str, ...], expected: str) -> None:
    root = _workbook(field, _prefs(*taken))

    assert _palette_name(root, field) == expected


def test_palette_name_reuses_the_fields_own_palette() -> None:
    root = _workbook(extra=_prefs("Product"))
    _palette_encoding(root, _table(root), "[ds].[none:Product:nk]").set(
        "palette", "Product"
    )

    assert _palette_name(root, "[ds].[none:Product:nk]") == "Product"


def test_sheets_coloured_by() -> None:
    root = _workbook()

    assert _sheets_coloured_by(root, "[ds].[none:Product:nk]") == ["S1", "S2"]
    assert _sheets_coloured_by(root, "[ds].[sum:Amount:qk]") == ["S3"]
    assert _sheets_coloured_by(root, "[ds].[none:Other:nk]") == []


def test_sheet_palettes_read_sheet_and_datasource() -> None:
    """A measure's palette from the sheet, a text field's from its datasource."""
    root = _workbook()
    _palette_encoding(root, _table(root, "S3"), "[ds].[sum:Amount:qk]").set(
        "palette", "blue_10_0"
    )
    _palette_encoding(root, _table(root), "[ds].[none:Product:nk]").set(
        "palette", "Product"
    )

    assert _sheet_palettes(root, _table(root, "S3")) == [
        {"[ds].[sum:Amount:qk]": "blue_10_0"}
    ]
    assert _sheet_palettes(root, _table(root, "S2")) == [
        {"[ds].[none:Product:nk]": "Product"}
    ]


def test_sheet_palettes_ignore_an_old_sheet_entry_of_a_text_field() -> None:
    root = _workbook()
    table = _table(root)
    etree.SubElement(table, "style").append(
        etree.fromstring(
            "<style-rule element='mark'><encoding attr='color' "
            "field='[ds].[none:Product:nk]' palette='old' type='palette'/></style-rule>"
        )
    )

    assert _sheet_palettes(root, table) == []


_MN = "[ds].[:Measure Names]"
_A = "[ds].[sum:A:qk]"
_B = "[ds].[sum:B:qk]"
_C = "[ds].[sum:C:qk]"


def _mn_entry(root: etree._Element) -> etree._Element:
    encs = [e for e in _ds_encodings(root) if e.get("field") == "[:Measure Names]"]
    assert len(encs) == 1
    return encs[0]


def _maps(enc: etree._Element) -> list[tuple[str | None, str | None]]:
    return [(m.get("to"), m.findtext("bucket")) for m in enc.findall("map")]


def test_measure_colors_new_entry_has_one_map_per_measure_in_pair_order() -> None:
    root = _workbook(_MN)

    _measure_colors(root, _MN, [(_B, "#111111"), (_A, "#222222")])

    enc = _mn_entry(root)
    assert (enc.get("attr"), enc.get("type")) == ("color", "palette")
    assert _maps(enc) == [("#111111", f'"{_B}"'), ("#222222", f'"{_A}"')]


def test_measure_colors_keep_maps_of_measures_not_listed() -> None:
    root = _workbook(_MN)
    _measure_colors(root, _MN, [(_A, "#111111"), (_C, "#333333")])

    _measure_colors(root, _MN, [(_A, "#999999")])

    assert _maps(_mn_entry(root)) == [("#333333", f'"{_C}"'), ("#999999", f'"{_A}"')]


def test_measure_colors_keep_palette_reverse_and_nested_palette() -> None:
    """The maps follow the <color-palette>; the entry's attributes stay."""
    root = _workbook(_MN)
    ds = root.find("datasources/datasource")
    assert ds is not None
    ds.append(
        etree.fromstring(
            "<style><style-rule element='mark'><encoding attr='color' "
            "field='[:Measure Names]' palette='blue_10_0' reverse='true' "
            "type='palette'><color-palette name='Custom' type='regular'>"
            "<color>#000000</color></color-palette></encoding></style-rule></style>"
        )
    )

    _measure_colors(root, _MN, [(_A, "#111111")])

    enc = _mn_entry(root)
    assert (enc.get("palette"), enc.get("reverse")) == ("blue_10_0", "true")
    assert [c.tag for c in enc] == ["color-palette", "map"]


def test_measure_colors_twice_replace_the_maps() -> None:
    root = _workbook(_MN)
    pairs = [(_A, "#111111"), (_B, "#222222")]

    _measure_colors(root, _MN, pairs)
    _measure_colors(root, _MN, pairs)

    assert _maps(_mn_entry(root)) == [("#111111", f'"{_A}"'), ("#222222", f'"{_B}"')]


def _list_measures(root: etree._Element, sheet: str, refs: list[str]) -> None:
    view = _table(root, sheet).find("view")
    assert view is not None
    members = "".join(
        f"<groupfilter function='member' level='[:Measure Names]' member='\"{r}\"'/>"
        for r in refs
    )
    view.append(
        etree.fromstring(
            f"<filter class='categorical' column='{_MN}'>"
            f"<groupfilter function='union'>{members}</groupfilter></filter>"
        )
    )


def test_sheets_showing_skip_a_sheet_of_other_measures() -> None:
    root = _workbook(_MN)
    _list_measures(root, "S1", [_A, _B])
    _list_measures(root, "S2", [_C])

    assert _sheets_showing(root, _MN, [_A]) == ["S1"]


def test_sheets_showing_name_a_sheet_without_a_listing_filter() -> None:
    root = _workbook(_MN)
    _list_measures(root, "S1", [_A])

    assert _sheets_showing(root, _MN, [_A]) == ["S1", "S2"]
