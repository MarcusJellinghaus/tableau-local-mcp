"""The places that name a value of a field, and how changed labels follow into them."""

from group_samples import (
    COLOURS,
    SHARED,
    SORT,
    categorical,
    grouped,
    member,
    union,
)
from lxml import etree

from tableau_local_mcp.value_places import _follow_labels, _value_places

# A story point's values, and a filter on another field that has the same value
_DELTA = (
    "<worksheet name='Point'><currentDeltas>"
    f"{categorical(member('Gadgets'))}</currentDeltas></worksheet>"
)
_OTHER_FIELD = (
    "<filter class='categorical' column='[federated.sales].[Region]'>"
    f"{member('Gadgets', '[Region]')}</filter>"
)


def _workbook() -> tuple[etree._Element, etree._Element, etree._Element]:
    twb = grouped(
        sheet_filters=categorical(union("Gadgets", "Toys")) + _OTHER_FIELD,
        sort=SORT,
        colours=COLOURS,
        shared=SHARED,
    ).replace("</worksheets>", f"{_DELTA}</worksheets>")
    root = etree.fromstring(twb.encode())
    ds = root.find("./datasources/datasource[@name='federated.sales']")
    assert ds is not None
    col = ds.find("column[@name='[Devices]']")
    assert col is not None
    return root, ds, col


def test_every_place_is_found() -> None:
    root, ds, col = _workbook()

    found = {
        (p.kind, p.owner)
        for p in _value_places(root, ds, col)
        if p.value() == "Gadgets"
    }

    assert found == {
        ("set", "set 'S'"),
        ("filter", "sheet 'Sheet 1'"),
        ("filter", "shared filter"),
        ("colour", "sheet 'Sheet 1'"),
        ("sort", "sheet 'Sheet 1'"),
        ("nested group", "group 'Sector'"),
        ("alias", "data source 'Sales'"),
    }


def test_every_place_is_rewritten() -> None:
    root, ds, col = _workbook()
    before = [p for p in _value_places(root, ds, col) if p.value() == "Gadgets"]

    assert _follow_labels(root, ds, col, {"Gadgets": "Gear"}) == ([], [])

    assert [p.value() for p in before] == ["Gear"] * len(before)
    assert "Gadgets" not in [p.value() for p in _value_places(root, ds, col)]


def test_story_points_and_other_fields_stay() -> None:
    root, ds, col = _workbook()

    _follow_labels(root, ds, col, {"Gadgets": "Gear"})

    delta = root.find(".//currentDeltas//groupfilter")
    region = root.find(".//groupfilter[@level='[Region]'][@member]")
    assert delta is not None
    assert region is not None
    assert delta.get("member") == '"Gadgets"'
    assert region.get("member") == '"Gadgets"'


def test_a_removed_label_is_cleaned_up() -> None:
    root, ds, col = _workbook()

    cleaned, nested = _follow_labels(root, ds, col, {"Gadgets": None})

    assert nested == [("Sector", ["Tech"]), ("Size", ["Big"])]

    assert set(cleaned) == {
        "set 'S'",
        "sheet 'Sheet 1'",
        "shared filter",
        "group 'Sector'",
        "data source 'Sales'",
        "group 'Size'",
    }
    assert col.find("aliases") is None
    assert [b.text for b in root.iterfind(".//manual-sort/dictionary/bucket")] == [
        '"Toys"'
    ]
    assert [b.text for b in root.iterfind(".//encoding/map/bucket")] == ['"Toys"']
