"""Tests for the palette helpers in palette_xml."""

from lxml import etree

from tableau_local_mcp.palette_xml import _color_field, _palette_encoding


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


def test_palette_encoding_twice_leaves_one_encoding() -> None:
    """A second call for the same field replaces the first encoding, in table/style."""
    table = etree.fromstring("<table><view/><panes/></table>")

    first = _palette_encoding(table, "[ds].[none:R:nk]")
    first.set("palette", "old")
    second = _palette_encoding(table, "[ds].[none:R:nk]")

    encodings = table.findall("style/style-rule[@element='mark']/encoding")
    assert encodings == [second]
    assert second.get("palette") is None
    assert (second.get("attr"), second.get("type")) == ("color", "palette")
    assert [c.tag for c in table] == ["view", "style", "panes"]


def test_palette_encoding_of_measure_is_interpolated() -> None:
    """A measure (ref ending in ':qk]') gets type 'interpolated'."""
    table = etree.fromstring("<table><view/></table>")

    assert _palette_encoding(table, "[ds].[sum:A:qk]").get("type") == "interpolated"
