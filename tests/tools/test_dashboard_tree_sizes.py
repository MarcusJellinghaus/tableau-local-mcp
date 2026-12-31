"""Layout tree sizes as Tableau respects them: even containers, fixed pixels, fits."""

import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from llm_test_setups import SAMPLE
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.checks.findings import problems
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.dashboard_tree import (
    ModifyDashboardLayoutInput,
    tableau_modify_dashboard_layout,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import (
    _check_path,
    _parse_workbook_for_edit,
    _store_workbook,
)

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _zones(path: Path, dashboard: str = "D") -> list[etree._Element]:
    zones = _root(path).find(f"./dashboards/dashboard[@name='{dashboard}']/zones")
    assert zones is not None
    return list(zones.iter("zone"))


def _sizing(zone: etree._Element) -> tuple[str | None, ...]:
    return tuple(zone.get(k) for k in ("layout-strategy-id", "is-fixed", "fixed-size"))


def _zoom(path: Path, sheet: str, dashboard: str = "D") -> str | None:
    vp = _root(path).find(
        f"./windows/window[@class='dashboard'][@name='{dashboard}']"
        f"/viewpoints/viewpoint[@name='{sheet}']"
    )
    assert vp is not None
    zoom = vp.find("zoom")
    return None if zoom is None else zoom.get("type")


def _sheet(name: str, size: str | None = None) -> dict[str, Any]:
    node: dict[str, Any] = {"type": "worksheet", "worksheet_name": name}
    if size:
        node["size"] = size
    return node


def _filter(size: str | None = None) -> dict[str, Any]:
    node: dict[str, Any] = {
        "type": "filter",
        "worksheet_name": "Sheet 1",
        "field_name": "Region",
    }
    if size:
        node["size"] = size
    return node


def _text(size: str | None = None) -> dict[str, Any]:
    node: dict[str, Any] = {"type": "text", "text": "Sales"}
    if size:
        node["size"] = size
    return node


def _blank(size: str) -> dict[str, Any]:
    return {"type": "blank", "size": size}


_CONTAINERS = {"vert": "vertical_container", "horz": "horizontal_container"}


def _flow(kind: str, *children: dict[str, Any], size: str | None = None) -> Any:
    """A container node of the direction its zone gets: ``vert`` or ``horz``."""
    node: dict[str, Any] = {"type": _CONTAINERS[kind], "children": list(children)}
    if size:
        node["size"] = size
    return node


def _build(path: Path, run_tool: RunTool, layout: dict[str, Any]) -> str:
    return run_tool(
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="D",
        layout=layout,
    )


def _notes(reply: str) -> str:
    return reply.splitlines()[-1]


def _set_size(path: Path, **attrs: str) -> None:
    """Replace the attributes of dashboard D's <size>, as a modifying tool does."""
    tree = _parse_workbook_for_edit(str(path))
    size = tree.getroot().find("./dashboards/dashboard[@name='D']/size")
    assert size is not None
    size.attrib.clear()
    for key, value in attrs.items():
        size.set(key, value)
    _store_workbook(str(path), tree)


def _clean(path: Path, schema_errors: SchemaErrors) -> None:
    assert schema_errors(path) == []
    assert problems(check_root(_root(path))) == []


@pytest.fixture
def workbook(dashboard_workbook: Path, run_tool: RunTool) -> Path:
    """Dashboard D (1200×900, fixed) with Sheets 1 to 3 and a Region filter on Sheet 1."""
    for name in ("Sheet 2", "Sheet 3"):
        run_tool(
            tableau_create_worksheet,
            CreateWorksheetInput,
            filepath=str(dashboard_workbook),
            worksheet_name=name,
            rows=["Amount"],
            cols=["Region"],
        )
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(dashboard_workbook),
        worksheet_name="Sheet 1",
        field_name="Region",
        filter_type="categorical",
        mode="all",
    )
    # The fit the create tool gave Sheet 1 is cleared: each test sees only its tree's
    tree = _parse_workbook_for_edit(str(dashboard_workbook))
    for zoom in tree.getroot().iterfind(
        "./windows/window[@class='dashboard'][@name='D']/viewpoints/viewpoint/zoom"
    ):
        parent = zoom.getparent()
        assert parent is not None
        parent.remove(zoom)
    _store_workbook(str(dashboard_workbook), tree)
    return dashboard_workbook


@pytest.mark.parametrize(("kind", "share"), [("horz", "w"), ("vert", "h")])
def test_two_charts_share_evenly(
    workbook: Path,
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    kind: str,
    share: str,
) -> None:
    reply = _build(
        workbook, run_tool, _flow(kind, _sheet("Sheet 1"), _sheet("Sheet 2"))
    )
    root_zone, first, second = _zones(workbook)
    assert _sizing(root_zone) == ("distribute-evenly", None, None)
    assert _sizing(first) == _sizing(second) == (None, None, None)
    assert (first.get(share), second.get(share)) == ("50000", "50000")
    assert _zoom(workbook, "Sheet 1") is None
    assert " even\n" in reply, reply
    _clean(workbook, schema_errors)


def test_three_children_and_a_nested_container_share_evenly(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    layout = _flow(
        "horz",
        _sheet("Sheet 1"),
        _sheet("Sheet 2"),
        _flow("vert", _sheet("Sheet 3"), _text()),
    )
    _build(workbook, run_tool, layout)
    root_zone, one, two, column, three, text = _zones(workbook)
    assert [z.get("w") for z in (one, two, column)] == ["33333", "33333", "33334"]
    assert _sizing(root_zone) == ("distribute-evenly", None, None)
    # the text keeps its height, so the column isn't even and Sheet 3 fills it
    assert _sizing(column) == (None, None, None)
    assert _sizing(text) == _sizing(three) == (None, None, None)
    assert _zoom(workbook, "Sheet 3") == "fit-height"
    _clean(workbook, schema_errors)


def test_nested_even_containers(workbook: Path, run_tool: RunTool) -> None:
    layout = _flow(
        "vert",
        _flow("horz", _sheet("Sheet 1"), _sheet("Sheet 2")),
        _sheet("Sheet 3"),
    )
    _build(workbook, run_tool, layout)
    root_zone, row, *_ = _zones(workbook)
    assert _sizing(root_zone) == _sizing(row) == ("distribute-evenly", None, None)


def test_fixed_filter_beside_a_chart(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    reply = _build(
        workbook, run_tool, _flow("horz", _filter("200px"), _sheet("Sheet 1"))
    )
    root_zone, card, chart = _zones(workbook)
    assert _sizing(root_zone) == (None, None, None)
    assert _sizing(card) == (None, "true", "200")
    assert _sizing(chart) == (None, None, None)
    assert (card.get("w"), chart.get("x"), chart.get("w")) == (
        "16666",
        "16666",
        "83334",
    )
    assert _zoom(workbook, "Sheet 1") == "fit-width"
    assert "fixed 200px" in reply, reply
    assert "Fit on this dashboard: 'Sheet 1' Fit Width." in _notes(reply), reply
    _clean(workbook, schema_errors)


def test_percentage_is_converted_to_pixels(workbook: Path, run_tool: RunTool) -> None:
    reply = _build(workbook, run_tool, _flow("horz", _filter("20%"), _sheet("Sheet 1")))
    card = _zones(workbook)[1]
    assert _sizing(card) == (None, "true", "240")
    assert "Percentages converted to pixels: 20% = 240 px." in _notes(reply), reply
    assert "Pixels computed" not in reply


def test_largest_percentage_stays_free(workbook: Path, run_tool: RunTool) -> None:
    layout = _flow("horz", _sheet("Sheet 1", "60%"), _sheet("Sheet 2", "40%"))
    _build(workbook, run_tool, layout)
    _, sixty, forty = _zones(workbook)
    assert _sizing(sixty) == (None, None, None)
    assert _sizing(forty) == (None, "true", "480")
    assert _zoom(workbook, "Sheet 1") == "fit-width"
    assert _zoom(workbook, "Sheet 2") is None


def test_chart_below_a_headline_fills_the_column(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    _build(workbook, run_tool, _flow("vert", _text(), _sheet("Sheet 1")))
    root_zone, headline, chart = _zones(workbook)
    assert _sizing(root_zone) == _sizing(headline) == _sizing(chart) == (None,) * 3
    assert _zoom(workbook, "Sheet 1") == "fit-height"
    _clean(workbook, schema_errors)


def test_two_charts_below_a_headline_get_an_inner_even_column(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    reply = _build(
        workbook, run_tool, _flow("vert", _text(), _sheet("Sheet 1"), _sheet("Sheet 2"))
    )
    root_zone, headline, inner, one, two = _zones(workbook)
    assert inner.get("type-v2") == "layout-flow"
    assert inner.get("param") == "vert"
    assert [one.getparent(), two.getparent()] == [inner, inner]
    assert _sizing(inner) == ("distribute-evenly", None, None)
    assert _sizing(root_zone) == _sizing(headline) == (None,) * 3
    message = (
        f"Zone {inner.get('id')} holds zones {one.get('id')}–{two.get('id')}"
        " one above the other, shared evenly."
    )
    assert message in _notes(reply), reply
    assert _zoom(workbook, "Sheet 1") == _zoom(workbook, "Sheet 2") == "fit-height"
    _clean(workbook, schema_errors)


def test_two_charts_beside_a_fixed_filter_get_an_inner_even_row(
    workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    layout = _flow("horz", _filter("200px"), _sheet("Sheet 1"), _sheet("Sheet 2"))
    reply = _build(workbook, run_tool, layout)
    _, card, inner, one, two = _zones(workbook)
    assert _sizing(card) == (None, "true", "200")
    assert inner.get("param") == "horz"
    assert _sizing(inner) == ("distribute-evenly", None, None)
    assert _sizing(one) == _sizing(two) == (None,) * 3
    assert f"Zone {inner.get('id')} holds zones" in reply
    assert "side by side, shared evenly." in reply
    assert _zoom(workbook, "Sheet 1") == _zoom(workbook, "Sheet 2") == "fit-width"
    _clean(workbook, schema_errors)


def test_headline_counts_as_zero_for_a_nested_percentage(
    workbook: Path, run_tool: RunTool
) -> None:
    layout = _flow(
        "vert", _text(), _flow("vert", _sheet("Sheet 1", "50%"), _sheet("Sheet 2"))
    )
    _build(workbook, run_tool, layout)
    half = next(z for z in _zones(workbook) if z.get("name") == "Sheet 1")
    assert _sizing(half) == (None, "true", "450")


def test_percentage_inside_a_fixed_container_uses_its_pixels(
    workbook: Path, run_tool: RunTool
) -> None:
    layout = _flow(
        "vert",
        _text(),
        _flow("vert", _sheet("Sheet 1", "50%"), _sheet("Sheet 2"), size="450px"),
        _sheet("Sheet 3", "450px"),
    )
    reply = _build(workbook, run_tool, layout)
    zones = _zones(workbook)
    column = zones[2]
    half = next(z for z in zones if z.get("name") == "Sheet 1")
    assert _sizing(column) == (None, "true", "450")
    assert _sizing(half) == (None, "true", "225")
    assert "already fill the column" in _notes(reply), reply


def test_free_child_that_holds_a_sheet_fills_the_row(
    workbook: Path, run_tool: RunTool
) -> None:
    layout = _flow("horz", _sheet("Sheet 1"), _filter("200px"), _text())
    _build(workbook, run_tool, layout)
    _, chart, card, text = _zones(workbook)
    assert _sizing(chart) == (None, None, None)
    assert _sizing(card) == (None, "true", "200")
    assert _sizing(text) == (None, "true", "500")
    assert _zoom(workbook, "Sheet 1") == "fit-width"


def test_part_without_a_sheet_is_fixed_and_noted(
    workbook: Path, run_tool: RunTool
) -> None:
    _set_size(workbook, **{"sizing-mode": "automatic"})
    layout = _flow(
        "horz", _sheet("Sheet 1", "900px"), _flow("vert", _filter(), _text())
    )
    reply = _build(workbook, run_tool, layout)
    _, chart, column, card, text = _zones(workbook)
    assert _sizing(chart) == (None, "true", "900")
    assert _sizing(column) == (None, "true", "300")
    assert _sizing(card) == _sizing(text) == (None,) * 3
    notes = _notes(reply)
    assert "fixed at their share, since none holds a sheet" in notes, reply
    assert "Pixels computed for 1200×900, the default size" in notes, reply


def test_no_room_for_a_free_child_is_refused_on_a_fixed_dashboard(
    workbook: Path, run_tool: RunTool
) -> None:
    layout = _flow("horz", _blank("800px"), _blank("600px"), _sheet("Sheet 1"))
    before = etree.tostring(_root(workbook))
    with pytest.raises(ToolFailure, match=re.escape("add up to 1400 px")):
        _build(workbook, run_tool, layout)
    assert etree.tostring(_root(workbook)) == before


def test_no_room_for_a_free_child_is_noted_on_an_automatic_dashboard(
    workbook: Path, run_tool: RunTool
) -> None:
    _set_size(workbook, **{"sizing-mode": "automatic"})
    layout = _flow("horz", _blank("800px"), _blank("600px"), _sheet("Sheet 1"))
    reply = _build(workbook, run_tool, layout)
    assert "add up to 1400 px" in _notes(reply), reply
    # The container's 1200 px are the reference size, a guess on this dashboard
    assert (
        "Pixels computed for 1200×900, the default size, since the dashboard"
        " gives none." in _notes(reply)
    ), reply


@pytest.mark.parametrize(
    ("attrs", "fixed", "note"),
    [
        (
            {"sizing-mode": "automatic"},
            "300",
            "Pixels computed for 1200×900, the default size, since the dashboard"
            " gives none.",
        ),
        (
            {
                "sizing-mode": "range",
                "minwidth": "800",
                "minheight": "600",
                "maxwidth": "1600",
                "maxheight": "1200",
            },
            "200",
            "Pixels computed for 800×600, the dashboard's minimum size.",
        ),
    ],
    ids=["automatic", "range"],
)
def test_reference_size_of_a_dashboard_without_a_fixed_size(
    workbook: Path,
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    attrs: dict[str, str],
    fixed: str,
    note: str,
) -> None:
    _set_size(workbook, **attrs)
    reply = _build(workbook, run_tool, _flow("horz", _filter("25%"), _sheet("Sheet 1")))
    assert _sizing(_zones(workbook)[1]) == (None, "true", fixed)
    assert note in _notes(reply), reply
    _clean(workbook, schema_errors)


def test_given_pixels_on_an_automatic_dashboard_have_no_reference_note(
    workbook: Path, run_tool: RunTool
) -> None:
    _set_size(workbook, **{"sizing-mode": "automatic"})
    reply = _build(
        workbook, run_tool, _flow("horz", _filter("200px"), _sheet("Sheet 1"))
    )
    assert "Pixels computed" not in reply, reply


def test_sheet_placed_in_a_row_and_a_column_gets_entire_view(
    workbook: Path, run_tool: RunTool
) -> None:
    layout = _flow(
        "vert",
        _text(),
        _flow("horz", _blank("200px"), _sheet("Sheet 1")),
        _sheet("Sheet 1"),
    )
    reply = _build(workbook, run_tool, layout)
    assert _zoom(workbook, "Sheet 1") == "entire-view"
    assert "'Sheet 1' Entire View" in _notes(reply), reply


def test_existing_fit_width_becomes_entire_view(
    workbook: Path, run_tool: RunTool
) -> None:
    tree = _parse_workbook_for_edit(str(workbook))
    vp = tree.getroot().find(
        "./windows/window[@class='dashboard'][@name='D']"
        "/viewpoints/viewpoint[@name='Sheet 1']"
    )
    assert vp is not None
    etree.SubElement(vp, "zoom", type="fit-width")
    _store_workbook(str(workbook), tree)
    _build(workbook, run_tool, _flow("vert", _text(), _sheet("Sheet 1")))
    assert _zoom(workbook, "Sheet 1") == "entire-view"


@pytest.mark.parametrize(
    ("layout", "message"),
    [
        (
            _flow("horz", {"type": "blank", "size": 200}, _sheet("Sheet 1")),
            "layout.children[0].size is 200; use '<n>px' or '<n>%',"
            " such as '200px' or '20%'.",
        ),
        (
            {"type": "horizontal_container", "size": "200px", "children": []},
            "layout.size: size is only for children of a container.",
        ),
        (
            _flow("horz", {"type": "blank", "w": 20000}),
            "layout.children[0].w: x/y/w/h are only for the root;"
            " give a child 'size', such as '200px' or '20%'.",
        ),
    ],
    ids=["plain_number", "size_on_the_root", "w_on_a_child"],
)
def test_invalid_size_is_refused(
    workbook: Path, run_tool: RunTool, layout: dict[str, Any], message: str
) -> None:
    before = etree.tostring(_root(workbook))
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        _build(workbook, run_tool, layout)
    assert etree.tostring(_root(workbook)) == before


def test_unmodified_sample_copy_stays_clean(
    tmp_path: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    for name, rows in (("Regions", ["Region"]), ("Products", ["Product"])):
        run_tool(
            tableau_create_worksheet,
            CreateWorksheetInput,
            filepath=str(path),
            worksheet_name=name,
            rows=rows,
            cols=["Amount"],
        )
    run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        worksheets=[{"worksheet_name": "Regions"}],
    )
    assert problems(check_root(_root(path))) == []
    layout = _flow(
        "vert",
        _text(),
        _flow("horz", _sheet("Regions", "30%"), _sheet("Products")),
        _flow("horz", _sheet("Regions"), _sheet("Products")),
    )
    reply = _build(path, run_tool, layout)
    assert reply.startswith("Built layout of 'D'."), reply
    _clean(path, schema_errors)
    assert _zoom(path, "Products") == "entire-view"
