"""The XML writers of dashboard container sizes: sizes, boxes, sheets and fits."""

import pytest
from lxml import etree

from tableau_local_mcp import dashboard_sizing
from tableau_local_mcp.dashboard_fits import _add_viewpoint, _apply_fits, _write_zoom
from tableau_local_mcp.dashboard_sizing import (
    Plan,
    _move_zone,
    _remove_zones,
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


def _board(container: str, pixels: bool = False) -> etree._Element:
    is_pixels = " is-pixels='true'" if pixels else ""
    return etree.fromstring(
        "<workbook><dashboards><dashboard name='D'>"
        f"<zones{is_pixels}>{container}</zones></dashboard></dashboards>"
        "<windows><window class='dashboard' name='D'><active/></window></windows>"
        "</workbook>"
    )


def _zone(root: etree._Element, zone_id: str) -> etree._Element:
    zone = root.find(f".//zone[@id='{zone_id}']")
    assert zone is not None
    return zone


def _fixed(zone: etree._Element) -> tuple[str | None, str | None]:
    return zone.get("is-fixed"), zone.get("fixed-size")


def _remove(root: etree._Element, *zone_ids: str) -> list[str]:
    return _remove_zones([_zone(root, i) for i in zone_ids])


def test_removing_the_free_child_frees_the_last_sheet_and_fits_it() -> None:
    root = _board(
        "<zone id='1' type-v2='layout-flow' param='horz'>"
        "<zone id='2' name='A' is-fixed='true' fixed-size='200'/><zone id='3' name='B'/>"
        "</zone>"
    )
    assert _remove(root, "3") == ["Fit on this dashboard: 'A' Fit Width."]
    assert _fixed(_zone(root, "2")) == (None, None)
    assert _zoom_of(root, "A") == "fit-width"


def test_repair_on_a_dashboard_without_a_window_says_no_fit_was_set() -> None:
    root = _board(
        "<zone id='1' type-v2='layout-flow' param='horz'>"
        "<zone id='2' name='A' is-fixed='true' fixed-size='200'/><zone id='3' name='B'/>"
        "</zone>"
    )
    windows = root.find("windows")
    assert windows is not None
    root.remove(windows)
    assert _remove(root, "3") == [
        "Dashboard 'D' has no window, so no fit was set for 'A'."
    ]
    assert _fixed(_zone(root, "2")) == (None, None)


def test_removal_without_repair_has_no_notes() -> None:
    root = _board(_ALL_FIXED)
    assert _remove(root, "3") == []


def test_removing_the_free_child_of_a_column_fits_the_height() -> None:
    root = _board(
        "<zone id='1' type-v2='layout-flow' param='vert'>"
        "<zone id='2' name='A' is-fixed='1' fixed-size='200'/>"
        "<zone id='3' type-v2='text' is-fixed='true' fixed-size='50'/>"
        "<zone id='4' name='B'/></zone>"
    )
    _remove(root, "4")
    assert _fixed(_zone(root, "2")) == (None, None)
    assert _fixed(_zone(root, "3")) == ("true", "50")
    assert _zoom_of(root, "A") == "fit-height"


_ALL_FIXED = (
    "<zone id='1' type-v2='layout-flow' param='horz'>"
    "<zone id='2' name='A' is-fixed='true' fixed-size='200'/>"
    "<zone id='3' name='B' is-fixed='true' fixed-size='300'/></zone>"
)


def test_removing_a_fixed_child_repairs_nothing() -> None:
    root = _board(_ALL_FIXED)
    _remove(root, "3")
    assert _fixed(_zone(root, "2")) == ("true", "200")
    assert root.find(".//viewpoint") is None


@pytest.mark.parametrize(
    "container",
    [
        # even: the free child's removal leaves nothing to repair
        "<zone id='1' type-v2='layout-flow' param='horz' layout-strategy-id="
        "'distribute-evenly'><zone id='2' name='A'/><zone id='3' name='B'/></zone>",
        # another free child is left
        "<zone id='1' type-v2='layout-flow' param='horz'>"
        "<zone id='2' name='A' is-fixed='true' fixed-size='200'/>"
        "<zone id='4' name='C'/><zone id='3' name='B'/></zone>",
        # no sheet is left
        "<zone id='1' type-v2='layout-flow' param='horz'>"
        "<zone id='2' type-v2='text' is-fixed='true' fixed-size='200'/>"
        "<zone id='3' name='B'/></zone>",
        # an unsized headline in a column is content, not free
        "<zone id='1' type-v2='layout-flow' param='vert'>"
        "<zone id='3' type-v2='text'/><zone id='2' name='B' is-fixed='true'"
        " fixed-size='300'/></zone>",
    ],
    ids=["even", "free_child_left", "no_sheet", "content_not_free"],
)
def test_removal_without_repair_changes_nothing_else(container: str) -> None:
    expected = _board(container)
    plain = _zone(expected, "3")
    parent = plain.getparent()
    assert parent is not None
    parent.remove(plain)
    root = _board(container)
    _remove(root, "3")
    assert etree.tostring(root) == etree.tostring(expected)


def test_removing_the_free_child_under_pixel_zones_repairs_nothing() -> None:
    root = _board(
        "<zone id='1' type-v2='layout-flow' param='horz'>"
        "<zone id='2' name='A' is-fixed='true' fixed-size='200'/><zone id='3' name='B'/>"
        "</zone>",
        pixels=True,
    )
    _remove(root, "3")
    assert _fixed(_zone(root, "2")) == ("true", "200")


def test_removing_two_free_children_repairs_the_container_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _board(
        "<zone id='1' type-v2='layout-flow' param='horz'>"
        "<zone id='2' name='A' is-fixed='true' fixed-size='200'/>"
        "<zone id='3' name='B'/><zone id='4' name='B'/></zone>"
    )
    calls: list[etree._Element] = []
    repair = dashboard_sizing._repair_container

    def counted(container: etree._Element) -> str:
        calls.append(container)
        return repair(container)

    monkeypatch.setattr(dashboard_sizing, "_repair_container", counted)
    _remove(root, "3", "4")
    assert calls == [_zone(root, "1")]
    assert _fixed(_zone(root, "2")) == (None, None)
    assert _zoom_of(root, "A") == "fit-width"


def test_repair_frees_the_last_sheet_holding_child_and_fits_its_sheets() -> None:
    root = _board(
        "<zone id='1' type-v2='layout-flow' param='horz'>"
        "<zone id='2' type-v2='layout-flow' param='vert' is-fixed='true'"
        " fixed-size='400'><zone id='5' name='A'/><zone id='6' name='C'/></zone>"
        "<zone id='7' type-v2='text' is-fixed='true' fixed-size='100'/>"
        "<zone id='3' name='B'/></zone>"
    )
    _remove(root, "3")
    assert _fixed(_zone(root, "2")) == (None, None)
    assert _fixed(_zone(root, "7")) == ("true", "100")
    assert _zoom_of(root, "A") == _zoom_of(root, "C") == "fit-width"
