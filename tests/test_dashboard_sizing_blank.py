"""Unsized blanks, images, web pages and inner containers beside a column's content.

A column holding content (legends, filter cards, texts) but no free child with a
sheet lets its last unsized blank or web page fill the rest, without a fixed size;
an unsized image or inner container without a sheet keeps its own height. Fixed at
the whole remaining height, any of them would squeeze the legends and cards.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.dashboard_sizing import Child, Size, _free_runs, _plan
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    RemoveDashboardItemInput,
    tableau_add_dashboard_item,
    tableau_remove_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_tree import (
    ModifyDashboardLayoutInput,
    tableau_modify_dashboard_layout,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import _zone_kind

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]

_SHARE_NOTE = "fixed at their share"
_LEGEND = Child("color-legend", None, False)
_FILTER = Child("filter", None, False)
_BLANK = Child("blank", None, False)
_IMAGE = Child("image", None, False)
_WEB = Child("web", None, False)
_TITLE = Child("title", None, False)
_SHEET = Child("worksheet", None, True)


@pytest.mark.parametrize(
    "children",
    [
        [_LEGEND, _FILTER, _BLANK],
        [_BLANK, _LEGEND, _FILTER],
        [_LEGEND, _BLANK, _FILTER],
        [_FILTER, _BLANK],
    ],
    ids=["below", "above", "between", "below_one_filter"],
)
def test_a_blank_in_a_column_of_content_fills_the_rest(children: list[Child]) -> None:
    plan = _plan("vert", children, 900, exact=False)

    assert plan.kept_free == children.index(_BLANK)
    assert plan.fixed == [None] * len(children)
    assert not any(_SHARE_NOTE in note for note in plan.notes)


def test_of_two_blanks_only_the_last_fills_the_rest() -> None:
    plan = _plan("vert", [_LEGEND, _BLANK, _FILTER, _BLANK], 900, exact=False)

    assert plan.kept_free == 3
    assert plan.fixed == [None, 450, None, None]


def test_a_blank_in_a_row_stays_fixed() -> None:
    legend = Child("color-legend", Size(200, "px"), False)
    plan = _plan("horz", [legend, _BLANK], 900, exact=False)

    assert plan.kept_free is None
    assert plan.fixed == [200, 700]


def test_a_free_worksheet_stays_the_child_that_fills_the_rest() -> None:
    plan = _plan("vert", [_SHEET, _LEGEND, _BLANK], 900, exact=False)

    assert plan.kept_free == 0
    assert plan.fixed == [None, None, 450]


@pytest.mark.parametrize(
    ("children", "kept", "fixed"),
    [
        ([_LEGEND, _IMAGE], None, [None, None]),
        ([_LEGEND, _WEB], 1, [None, None]),
        ([_LEGEND, Child("vert", None, False)], None, [None, None]),
        ([_TITLE, _IMAGE], None, [None, None]),
        (
            [_LEGEND, _IMAGE, Child("horz", None, False), _IMAGE],
            None,
            [None, None, None, None],
        ),
        ([_LEGEND, _BLANK, _IMAGE, _WEB], 3, [None, 300, None, None]),
        ([_LEGEND, _WEB, _BLANK], 2, [None, 450, None]),
    ],
    ids=[
        "image",
        "web",
        "container",
        "image_below_title",
        "images_and_container",
        "blank_image_web",
        "web_then_blank",
    ],
)
def test_beside_a_columns_content_images_and_containers_keep_their_own_height(
    children: list[Child], kept: int | None, fixed: list[int | None]
) -> None:
    plan = _plan("vert", children, 900, exact=False)

    assert plan.kept_free == kept
    assert plan.fixed == fixed
    assert not any(_SHARE_NOTE in note for note in plan.notes)


def test_a_container_with_a_sheet_beside_a_legend_fills_the_rest() -> None:
    plan = _plan("vert", [Child("vert", None, True), _LEGEND], 900, exact=False)

    assert plan.kept_free == 0
    assert plan.fixed == [None, None]


def test_an_image_in_a_row_stays_fixed() -> None:
    legend = Child("color-legend", Size(200, "px"), False)
    plan = _plan("horz", [legend, _IMAGE], 900, exact=False)

    assert plan.kept_free is None
    assert plan.fixed == [200, 700]


def test_an_image_with_a_size_keeps_it() -> None:
    image = Child("image", Size(120, "px"), False)
    plan = _plan("vert", [_LEGEND, image], 900, exact=False)

    assert plan.fixed == [None, 120]


def test_an_image_beside_a_free_worksheet_stays_fixed() -> None:
    plan = _plan("vert", [_SHEET, _LEGEND, _IMAGE], 900, exact=False)

    assert plan.kept_free == 0
    assert plan.fixed == [None, None, 450]


@pytest.mark.parametrize(
    "children",
    [[_LEGEND, _BLANK, _BLANK], [_LEGEND, _BLANK, Child("vert", None, False)]],
    ids=["blanks", "blank_and_container"],
)
def test_neighbouring_unsized_items_beside_a_columns_content_form_no_run(
    children: list[Child],
) -> None:
    assert not _free_runs("vert", children)


def test_neighbouring_charts_beside_a_legend_still_form_a_run() -> None:
    assert _free_runs("vert", [_LEGEND, _SHEET, _SHEET]) == [range(1, 3)]


def _zones(path: Path) -> list[etree._Element]:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    board = root.find("./dashboards/dashboard[@name='Dash']")
    assert board is not None
    zones = board.find("zones")
    assert zones is not None
    return list(zones.iter("zone"))


def _of_type(path: Path, type_v2: str) -> etree._Element:
    return next(z for z in _zones(path) if z.get("type-v2") == type_v2)


def _build(run_tool: RunTool, path: Path) -> None:
    tree: dict[str, Any] = {
        "type": "vertical_container",
        "children": [
            {"type": "worksheet", "worksheet_name": "Sheet 1", "size": "300px"},
            {"type": "legend", "worksheet_name": "Sheet 1", "mark_property": "color"},
            {"type": "blank"},
        ],
    }
    run_tool(
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="Dash",
        layout=tree,
    )


def test_the_layout_tree_writes_no_fixed_size_on_the_blank_or_the_legend(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    _build(run_tool, path)

    for type_v2 in ("empty", "color"):
        zone = _of_type(path, type_v2)
        assert zone.get("is-fixed") is None
        assert zone.get("fixed-size") is None


def _remove(run_tool: RunTool, path: Path, zone: etree._Element) -> None:
    run_tool(
        tableau_remove_dashboard_item,
        RemoveDashboardItemInput,
        filepath=str(path),
        dashboard_name="Dash",
        item_id=str(zone.get("id")),
    )


def _sheet(path: Path) -> etree._Element:
    return next(z for z in _zones(path) if _zone_kind(z) == "worksheet")


def _column_with_legend(run_tool: RunTool, path: Path) -> str:
    """Build ``[worksheet 'Sheet 1' '300px', color legend]``.

    Returns:
        The id of the column holding them.
    """
    run_tool(
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="Dash",
        layout={
            "type": "vertical_container",
            "children": [
                {"type": "worksheet", "worksheet_name": "Sheet 1", "size": "300px"},
                {
                    "type": "legend",
                    "worksheet_name": "Sheet 1",
                    "mark_property": "color",
                },
            ],
        },
    )
    column = _sheet(path).getparent()
    assert column is not None
    return str(column.get("id"))


def _add(run_tool: RunTool, path: Path, column: str, item: str) -> etree._Element:
    """Add a blank, web page, image or vertical container to the column.

    Returns:
        The new zone.
    """
    urls = {"image": "https://example.com/a.png", "web": "https://example.com"}
    extra = {"url": urls[item]} if item in urls else {}
    run_tool(
        tableau_add_dashboard_item,
        AddDashboardItemInput,
        filepath=str(path),
        dashboard_name="Dash",
        item_type="vertical_container" if item == "container" else item,
        container_id=column,
        **extra,
    )
    if item == "container":
        return next(
            z for z in _zones(path) if _zone_kind(z) == "vert" and z.get("id") != column
        )
    type_v2 = {"blank": "empty", "image": "bitmap", "web": "web"}[item]
    return _of_type(path, type_v2)


@pytest.mark.parametrize(
    ("item", "keeps_size"),
    [("blank", False), ("web", False), ("image", True), ("container", True)],
)
def test_removing_an_item_beside_the_legend_frees_the_sheet_only_if_it_filled_the_rest(
    write_twb: WriteTwb, run_tool: RunTool, item: str, keeps_size: bool
) -> None:
    path = write_twb(BASE_TWB)
    column = _column_with_legend(run_tool, path)
    zone = _add(run_tool, path, column, item)
    zone_id = zone.get("id")

    _remove(run_tool, path, zone)

    assert not any(z.get("id") == zone_id for z in _zones(path))
    sheet = _sheet(path)
    if keeps_size:
        assert sheet.get("is-fixed") == "true"
        assert sheet.get("fixed-size") == "300"
    else:
        assert sheet.get("is-fixed") is None
        assert sheet.get("fixed-size") is None
    assert _of_type(path, "color").get("name") == "Sheet 1"


def test_removing_an_unfixed_container_from_a_column_without_content_frees_the_sheet(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="Dash",
        layout={
            "type": "vertical_container",
            "children": [
                {"type": "worksheet", "worksheet_name": "Sheet 1", "size": "300px"},
                {
                    "type": "vertical_container",
                    "children": [{"type": "text", "text": "Note"}],
                },
            ],
        },
    )
    column = _sheet(path).getparent()
    assert column is not None
    inner = next(z for z in column.findall("zone") if z.get("type-v2") == "layout-flow")
    assert inner.get("is-fixed") == "true"
    for key in ("is-fixed", "fixed-size"):  # as a file Tableau wrote
        del inner.attrib[key]

    _remove(run_tool, path, inner)

    sheet = _sheet(path)
    assert sheet.get("is-fixed") is None
    assert sheet.get("fixed-size") is None


def test_the_layout_tree_wraps_no_inner_container_around_two_blanks(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    tree: dict[str, Any] = {
        "type": "vertical_container",
        "children": [
            {"type": "worksheet", "worksheet_name": "Sheet 1", "size": "300px"},
            {"type": "legend", "worksheet_name": "Sheet 1", "mark_property": "color"},
            {"type": "blank"},
            {"type": "blank"},
        ],
    }

    reply = run_tool(
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="Dash",
        layout=tree,
    )

    column = next(
        z
        for z in _zones(path)
        if _zone_kind(z) == "vert"
        and any(_zone_kind(c) == "worksheet" for c in z.findall("zone"))
    )
    children = column.findall("zone")
    assert len(children) == 4
    assert not any(c.get("type-v2") == "layout-flow" for c in children)
    first, second = (c for c in children if c.get("type-v2") == "empty")
    assert first.get("is-fixed") == "true"
    for zone in (second, _of_type(path, "color")):
        assert zone.get("is-fixed") is None
    assert "shared evenly" not in reply


_INNER_TEXT: dict[str, Any] = {
    "type": "vertical_container",
    "children": [{"type": "text", "text": "Note"}],
}
_INNER_FILTERS: dict[str, Any] = {
    "type": "horizontal_container",
    "children": [
        {"type": "filter", "worksheet_name": "Sheet 1", "field_name": "Region"},
        {"type": "filter", "worksheet_name": "Sheet 1", "field_name": "Amount"},
    ],
}


def _filter_sheet_1(run_tool: RunTool, path: Path) -> None:
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        values=["East"],
    )
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Amount",
        filter_type="quantitative",
        mode="min",
        min_value="0",
    )


@pytest.mark.parametrize(
    ("inner", "zone_kind"),
    [(_INNER_TEXT, "vert"), (_INNER_FILTERS, "horz")],
    ids=["vertical", "horizontal"],
)
def test_the_layout_tree_writes_no_fixed_size_on_an_inner_container_or_the_legend(
    write_twb: WriteTwb, run_tool: RunTool, inner: dict[str, Any], zone_kind: str
) -> None:
    """Fails when the planner no longer recognises a container node of the layout."""
    path = write_twb(BASE_TWB)
    _filter_sheet_1(run_tool, path)
    tree: dict[str, Any] = {
        "type": "vertical_container",
        "children": [
            {"type": "worksheet", "worksheet_name": "Sheet 1", "size": "300px"},
            {"type": "legend", "worksheet_name": "Sheet 1", "mark_property": "color"},
            inner,
        ],
    }

    run_tool(
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="Dash",
        layout=tree,
    )

    inner_zone = next(
        z
        for z in _zones(path)
        if _zone_kind(z) == zone_kind
        and (parent := z.getparent()) is not None
        and _zone_kind(parent) == "vert"
    )
    for zone in (inner_zone, _of_type(path, "color")):
        assert zone.get("is-fixed") is None
        assert zone.get("fixed-size") is None


def test_adding_a_blank_image_web_page_and_container_keeps_the_legend_free(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _column_with_legend(run_tool, path)

    for item in ("blank", "image", "web"):
        _add(run_tool, path, column, item)
    inner = _add(run_tool, path, column, "container")

    assert _of_type(path, "empty").get("is-fixed") == "true"
    legend = _of_type(path, "color")
    for zone in (_of_type(path, "bitmap"), _of_type(path, "web"), inner, legend):
        assert zone.get("is-fixed") is None
        assert zone.get("fixed-size") is None
    assert _sheet(path).get("fixed-size") == "300"
