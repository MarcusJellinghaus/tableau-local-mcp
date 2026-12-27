"""The XML writers of dashboard container sizes: sizes, boxes, sheets and fits."""

from lxml import etree

from tableau_local_mcp.dashboard_fits import _add_viewpoint, _apply_fits, _write_zoom
from tableau_local_mcp.dashboard_sizing import (
    Plan,
    _move_zone,
    _resize_note,
    _sheets_in,
    _write_sizes,
)


def _plan(even: bool, fixed: list[int | None]) -> Plan:
    return Plan(even, fixed, [0.0] * len(fixed), None, False, [])


def _container(xml: str) -> tuple[etree._Element, list[etree._Element]]:
    container = etree.fromstring(xml)
    return container, list(container.findall("zone"))


def test_write_sizes_even_sets_strategy_and_clears_fixed() -> None:
    container, children = _container(
        "<zone type-v2='layout-flow' param='horz'>"
        "<zone name='A' is-fixed='1' fixed-size='120'/><zone name='B'/></zone>"
    )
    _write_sizes(container, _plan(True, [None, None]), children)
    assert container.get("layout-strategy-id") == "distribute-evenly"
    for child in children:
        assert child.get("is-fixed") is None
        assert child.get("fixed-size") is None


def test_write_sizes_fixed_sets_pixels_and_removes_strategy() -> None:
    container, children = _container(
        "<zone type-v2='layout-flow' param='vert' layout-strategy-id='distribute-evenly'>"
        "<zone name='A'/><zone name='B' is-fixed='true' fixed-size='80'/></zone>"
    )
    _write_sizes(container, _plan(False, [200, None]), children)
    assert container.get("layout-strategy-id") is None
    assert children[0].get("is-fixed") == "true"
    assert children[0].get("fixed-size") == "200"
    assert children[1].get("is-fixed") is None
    assert children[1].get("fixed-size") is None


def test_write_sizes_leaves_a_hidden_child_untouched() -> None:
    container, children = _container(
        "<zone type-v2='layout-flow' param='horz'>"
        "<zone name='A'/><zone name='H' hidden='true' is-fixed='true' fixed-size='9'/>"
        "</zone>"
    )
    _write_sizes(container, _plan(False, [150, None]), children)
    assert children[1].get("is-fixed") == "true"
    assert children[1].get("fixed-size") == "9"
    _write_sizes(container, _plan(True, [None, None]), children)
    assert children[1].get("fixed-size") == "9"


def test_move_zone_scales_nested_zones_with_their_container() -> None:
    zone = etree.fromstring(
        "<zone x='0' y='0' w='100' h='100'>"
        "<zone x='0' y='0' w='50' h='100'><zone x='50' y='25' w='50' h='75'/></zone>"
        "</zone>"
    )
    _move_zone(zone, (1000, 2000, 200, 400))
    assert [zone.get(k) for k in "xywh"] == ["1000", "2000", "200", "400"]
    inner, deepest = zone[0], zone[0][0]
    assert [inner.get(k) for k in "xywh"] == ["1000", "2000", "100", "400"]
    assert [deepest.get(k) for k in "xywh"] == ["1100", "2100", "100", "300"]


def test_sheets_in_counts_a_sheet_once_and_not_its_filter_card() -> None:
    zone = etree.fromstring(
        "<zone type-v2='layout-flow' param='vert'>"
        "<zone name='Sales'/>"
        "<zone name='Sales' type-v2='filter' param='[x]'/>"
        "<zone name='Map' type-v2='color'/>"
        "<zone name='Map'/>"
        "<zone name='Sales'/>"
        "</zone>"
    )
    assert _sheets_in(zone) == ["Sales", "Map"]


def _workbook(dashboard_window: bool = True, zoom: str | None = None) -> etree._Element:
    vp = ""
    if zoom is not None:
        vp = f"<viewpoints><viewpoint name='Sales'><zoom type='{zoom}'/></viewpoint></viewpoints>"
    window = f"<window class='dashboard' name='D'>{vp}<active/></window>"
    return etree.fromstring(
        "<workbook><windows>"
        "<window class='worksheet' name='Sales'/>"
        f"{window if dashboard_window else ''}"
        "</windows></workbook>"
    )


def _zoom_of(root: etree._Element, sheet: str) -> str | None:
    for vp in root.iter("viewpoint"):
        if vp.get("name") == sheet:
            zoom = vp.find("zoom")
            return None if zoom is None else zoom.get("type")
    raise AssertionError(f"no viewpoint for {sheet}")


def test_add_viewpoint_returns_the_existing_or_new_viewpoint() -> None:
    root = _workbook()
    first = _add_viewpoint(root, "D", "Sales")
    assert first is not None and first.get("name") == "Sales"
    assert _add_viewpoint(root, "D", "Sales") is first
    win = root.find("windows/window[@class='dashboard']")
    assert win is not None and win[0].tag == "viewpoints"
    assert _add_viewpoint(_workbook(dashboard_window=False), "D", "Sales") is None


def test_write_zoom_after_current_page_and_removed_by_none() -> None:
    vp = etree.fromstring("<viewpoint name='S'><current-page/><other/></viewpoint>")
    assert _write_zoom(vp, "fit-width")
    assert [c.tag for c in vp] == ["current-page", "zoom", "other"]
    assert not _write_zoom(vp, "fit-width")
    assert _write_zoom(vp, None)
    assert vp.find("zoom") is None
    assert not _write_zoom(vp, None)


def test_apply_fits_sets_a_new_fit() -> None:
    root = _workbook()
    note = _apply_fits(root, "D", {"Sales": {"height"}, "Map": {"width", "height"}})
    assert _zoom_of(root, "Sales") == "fit-height"
    assert _zoom_of(root, "Map") == "entire-view"
    assert note == "Fit on this dashboard: 'Sales' Fit Height, 'Map' Entire View."


def test_apply_fits_merges_width_and_height_into_entire_view() -> None:
    root = _workbook(zoom="fit-width")
    note = _apply_fits(root, "D", {"Sales": {"height"}})
    assert _zoom_of(root, "Sales") == "entire-view"
    assert note == "Fit on this dashboard: 'Sales' Entire View."


def test_apply_fits_keeps_an_entire_view() -> None:
    root = _workbook(zoom="entire-view")
    assert _apply_fits(root, "D", {"Sales": {"width"}}) == ""
    assert _zoom_of(root, "Sales") == "entire-view"


def test_apply_fits_notes_a_dashboard_without_window() -> None:
    root = _workbook(dashboard_window=False)
    note = _apply_fits(root, "D", {"Sales": {"width"}})
    assert "no window" in note
    assert "'Sales'" in note


def test_resize_note_counts_fixed_zones_of_the_dashboard_and_its_devices() -> None:
    db = etree.fromstring(
        "<dashboard><zones><zone type-v2='layout-flow' param='horz'>"
        "<zone name='A' is-fixed='true' fixed-size='200'/>"
        "<zone name='B' is-fixed='false' fixed-size='100'/>"
        "<zone name='C' is-fixed='true'/></zone></zones>"
        "<devicelayouts><devicelayout name='Phone'><zones>"
        "<zone name='A' is-fixed='1' fixed-size='120'/></zones></devicelayout>"
        "</devicelayouts></dashboard>"
    )
    assert _resize_note(db) == "2 zones keep their fixed size in pixels."


def test_resize_note_is_empty_without_fixed_zones() -> None:
    db = etree.fromstring("<dashboard><zones><zone name='A'/></zones></dashboard>")
    assert _resize_note(db) == ""
