"""Layout tree: schema-valid zones with positions, worksheet and filter zones, viewpoints."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_tree import (
    BuildLayoutTreeInput,
    tableau_build_layout_tree,
)
from tableau_local_mcp.tools.dashboards import (
    ListDashboardsInput,
    tableau_list_dashboards,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

DOC_EXAMPLE: dict[str, Any] = {
    "type": "vert",
    "children": [
        {"type": "worksheet", "name": "Sheet 1"},
        {"type": "filter", "worksheet": "Sheet 1", "field": "Region"},
    ],
}


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _dashboard(path: Path) -> etree._Element:
    db = _root(path).find("./dashboards/dashboard")
    assert db is not None
    return db


def _zones(path: Path) -> list[etree._Element]:
    zones = _dashboard(path).find("zones")
    assert zones is not None
    return list(zones.iter("zone"))


def _build(path: Path, run_tool: Callable[..., str], layout: dict[str, Any]) -> str:
    return run_tool(
        tableau_build_layout_tree,
        BuildLayoutTreeInput,
        filepath=str(path),
        dashboard_name="D",
        layout_tree=layout,
    )


def _add_region_filter(path: Path, run_tool: Callable[..., str]) -> str:
    """Add a categorical worksheet filter on Region to Sheet 1 and return its column."""
    reply = run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        filter_type="categorical",
        mode="all",
    )
    assert reply.startswith("✅"), reply
    filt = _root(path).find("./worksheets/worksheet/table/view/filter")
    assert filt is not None
    return str(filt.get("column"))


def _viewpoints(path: Path) -> list[str]:
    win = _root(path).find("./windows/window[@class='dashboard'][@name='D']")
    assert win is not None
    return [str(vp.get("name")) for vp in win.findall("viewpoints/viewpoint")]


def _box(zone: etree._Element) -> tuple[str | None, ...]:
    return tuple(zone.get(k) for k in "xywh")


def test_documented_example_is_schema_valid(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    _add_region_filter(dashboard_workbook, run_tool)
    reply = _build(dashboard_workbook, run_tool, DOC_EXAMPLE)
    assert reply.startswith("Successfully built layout tree for dashboard 'D'."), reply
    assert schema_errors(dashboard_workbook) == []
    tags = [child.tag for child in _dashboard(dashboard_workbook)]
    assert tags.index("zones") < tags.index("devicelayouts")
    for zone in _zones(dashboard_workbook):
        assert None not in _box(zone), etree.tostring(zone)


def test_children_split_the_root_evenly(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {"type": "vert", "children": [{"type": "blank"}, {"type": "blank"}]}
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    root_zone, first, second = _zones(dashboard_workbook)
    assert _box(root_zone) == ("0", "0", "100000", "100000")
    assert _box(first) == ("0", "0", "100000", "50000")
    assert _box(second) == ("0", "50000", "100000", "50000")


def test_given_position_wins(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {
        "type": "horz",
        "children": [{"type": "blank", "h": 20000}, {"type": "blank"}],
    }
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    _, first, second = _zones(dashboard_workbook)
    assert _box(first) == ("0", "0", "50000", "20000")
    assert _box(second) == ("50000", "0", "50000", "100000")


def test_worksheet_zone_is_counted_as_worksheet(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {"type": "vert", "children": [{"type": "worksheet", "name": "Sheet 1"}]}
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    zone = _zones(dashboard_workbook)[1]
    assert zone.get("name") == "Sheet 1"
    assert zone.get("type-v2") is None
    listing = run_tool(
        tableau_list_dashboards, ListDashboardsInput, filepath=str(dashboard_workbook)
    )
    assert "1 worksheet zones" in listing, listing


def test_filter_zone_param_is_worksheet_filter_column(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    column = _add_region_filter(dashboard_workbook, run_tool)
    reply = _build(dashboard_workbook, run_tool, DOC_EXAMPLE)
    assert reply.startswith("Successfully"), reply
    zone = _zones(dashboard_workbook)[2]
    assert zone.get("name") == "Sheet 1"
    assert zone.get("type-v2") == "filter"
    assert zone.get("param") == column
    assert column.startswith("[federated.sales].")


@pytest.mark.parametrize(
    ("node", "message"),
    [
        ({"type": "filter", "worksheet": "Sheet 1"}, "needs 'worksheet' and 'field'"),
        ({"type": "filter", "field": "Region"}, "needs 'worksheet' and 'field'"),
        ({"type": "worksheet", "name": "Nope"}, "Worksheet 'Nope' not found."),
        ({"type": "chart"}, "Unknown node type 'chart'"),
        (
            {"type": "filter", "worksheet": "Sheet 1", "field": "Amount"},
            "tableau_add_worksheet_filter",
        ),
    ],
    ids=[
        "filter_without_field",
        "filter_without_worksheet",
        "unknown_worksheet",
        "unknown_type",
        "filter_without_worksheet_filter",
    ],
)
def test_invalid_node_is_an_error(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    node: dict[str, str],
    message: str,
) -> None:
    _add_region_filter(dashboard_workbook, run_tool)
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _build(dashboard_workbook, run_tool, {"type": "vert", "children": [node]})
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


def _workbook_bytes(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


@pytest.mark.parametrize(
    ("layout", "message"),
    [
        (
            {"type": "vert", "x": -5, "w": -7},
            "layout_tree.x is -5; it must be 0 to 100000.",
        ),
        (
            {"type": "vert", "children": [{"type": "blank", "h": 300000}]},
            "layout_tree.children[0].h is 300000; it must be 1 to 100000.",
        ),
        (
            {"type": "vert", "children": [{"type": "blank", "w": 0.9}]},
            "layout_tree.children[0].w is 0; it must be 1 to 100000.",
        ),
        (
            {"type": "vert", "h": 3, "children": [{"type": "blank"}] * 4},
            "layout_tree.children[0]: computed h is 0; it must be 1 to 100000.",
        ),
        (
            {
                "type": "horz",
                "x": 90000,
                "w": 100000,
                "children": [{"type": "blank"}, {"type": "blank"}],
            },
            "layout_tree.children[1]: computed x is 140000; it must be 0 to 100000.",
        ),
    ],
    ids=[
        "given_root_x",
        "given_child_h",
        "given_child_w_truncated",
        "computed_h",
        "computed_x",
    ],
)
def test_zone_value_out_of_range_is_an_error(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    layout: dict[str, Any],
    message: str,
) -> None:
    before = _workbook_bytes(dashboard_workbook)
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        _build(dashboard_workbook, run_tool, layout)
    assert _workbook_bytes(dashboard_workbook) == before


@pytest.mark.parametrize(
    "value", ["abc", None, True, [1], {}], ids=["text", "none", "bool", "list", "dict"]
)
def test_non_numeric_zone_value_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str], value: Any
) -> None:
    before = _workbook_bytes(dashboard_workbook)
    layout = {"type": "vert", "children": [{"type": "blank", "w": value}]}
    message = f"layout_tree.children[0].w is {value!r}; it must be a number."
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        _build(dashboard_workbook, run_tool, layout)
    assert _workbook_bytes(dashboard_workbook) == before


def test_digit_string_zone_value_is_accepted(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {"type": "vert", "children": [{"type": "blank", "w": "40000"}]}
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    assert _zones(dashboard_workbook)[1].get("w") == "40000"


@pytest.mark.parametrize(
    "box",
    [(0, 0, 1, 1), (100000, 100000, 100000, 100000)],
    ids=["lowest", "highest"],
)
def test_zone_value_limits_are_accepted(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    box: tuple[int, int, int, int],
) -> None:
    layout: dict[str, Any] = {"type": "vert", **dict(zip("xywh", box, strict=True))}
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    assert _box(_zones(dashboard_workbook)[0]) == tuple(str(v) for v in box)


@pytest.mark.parametrize(
    ("key", "edge"), [("x", "right edge"), ("y", "bottom edge")], ids=["x", "y"]
)
def test_zone_over_the_edge_is_noted(
    dashboard_workbook: Path, run_tool: Callable[..., str], key: str, edge: str
) -> None:
    layout = {"type": "vert", "children": [{"type": "blank", key: 50000}]}
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    assert edge in reply
    assert reply.index(edge) < reply.index("**Important:**")


def test_second_worksheet_gets_a_viewpoint(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    reply = run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(dashboard_workbook),
        worksheet_name="Sheet 2",
        rows=["Amount"],
        cols=["Region"],
    )
    assert "Created worksheet" in reply, reply
    layout = {
        "type": "horz",
        "children": [
            {"type": "worksheet", "name": "Sheet 1"},
            {"type": "worksheet", "name": "Sheet 2"},
        ],
    }
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    assert "Sheet 2" in _viewpoints(dashboard_workbook)


def test_placing_sheet_again_keeps_one_viewpoint(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    assert _viewpoints(dashboard_workbook).count("Sheet 1") == 1
    layout = {"type": "vert", "children": [{"type": "worksheet", "name": "Sheet 1"}]}
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    assert _viewpoints(dashboard_workbook).count("Sheet 1") == 1


def test_zone_ids_are_unique(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {
        "type": "vert",
        "children": [
            {"type": "text", "text": "<b>Sales</b>"},
            {
                "type": "horz",
                "children": [
                    {"type": "worksheet", "name": "Sheet 1"},
                    {"type": "blank"},
                ],
            },
        ],
    }
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    ids = [z.get("id") for z in _zones(dashboard_workbook)]
    assert len(ids) == 5
    assert len(set(ids)) == len(ids)


@pytest.mark.parametrize(
    ("layout", "message"),
    [
        (
            {"type": "vert", "worksheets": []},
            "Unknown key 'worksheets' in a vert node. Use: type, children, x, y, w, h.",
        ),
        (
            {"type": "horz", "content": "x"},
            "Unknown key 'content' in a horz node. Use: type, children, x, y, w, h.",
        ),
        (
            {
                "type": "vert",
                "children": [
                    {"type": "worksheet", "name": "Sheet 1", "title": "Sales"}
                ],
            },
            "Unknown key 'title' in a worksheet node. Use: type, name, x, y, w, h.",
        ),
        (
            {
                "type": "vert",
                "children": [
                    {
                        "type": "filter",
                        "worksheet": "Sheet 1",
                        "field": "Region",
                        "name": "Region",
                    }
                ],
            },
            "Unknown key 'name' in a filter node."
            " Use: type, worksheet, field, x, y, w, h.",
        ),
        (
            {"type": "vert", "children": [{"type": "text", "content": "Sales"}]},
            "Unknown key 'content' in a text node. Use: type, text, x, y, w, h.",
        ),
        (
            {"type": "vert", "children": [{"type": "blank", "text": "Sales"}]},
            "Unknown key 'text' in a blank node. Use: type, x, y, w, h.",
        ),
        (
            {"worksheets": ["Sheet 1"]},
            "Unknown key 'worksheets' in a vert node. Use: type, children, x, y, w, h.",
        ),
        (
            {"type": "vert", "children": [{"type": "text", "content": "x", "w": -1}]},
            "Unknown key 'content' in a text node. Use: type, text, x, y, w, h.",
        ),
    ],
    ids=[
        "vert",
        "horz",
        "worksheet",
        "filter",
        "text",
        "blank",
        "root_without_type",
        "key_before_range",
    ],
)
def test_unknown_node_key_is_an_error(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    layout: dict[str, Any],
    message: str,
) -> None:
    _add_region_filter(dashboard_workbook, run_tool)
    before = _workbook_bytes(dashboard_workbook)
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        _build(dashboard_workbook, run_tool, layout)
    assert _workbook_bytes(dashboard_workbook) == before


_MISSING = object()


@pytest.mark.parametrize(
    "text",
    [_MISSING, None, [], {}, True, "", "  ", "<b></b>"],
    ids=["missing", "none", "list", "dict", "bool", "empty", "blank", "only_tags"],
)
def test_text_node_without_visible_text_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str], text: object
) -> None:
    node: dict[str, Any] = {"type": "text"}
    if text is not _MISSING:
        node["text"] = text
    before = _workbook_bytes(dashboard_workbook)
    message = (
        "A text node needs 'text', a string or number;"
        " for an empty area use type 'blank'."
    )
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        _build(dashboard_workbook, run_tool, {"type": "vert", "children": [node]})
    assert _workbook_bytes(dashboard_workbook) == before


def test_number_text_is_written_as_text(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {"type": "vert", "children": [{"type": "text", "text": 2026}]}
    reply = _build(dashboard_workbook, run_tool, layout)
    assert reply.startswith("Successfully"), reply
    zone = _zones(dashboard_workbook)[1]
    assert [run.text for run in zone.iter("run")] == ["2026"]
