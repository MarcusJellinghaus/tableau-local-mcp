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
    ModifyDashboardLayoutInput,
    tableau_modify_dashboard_layout,
)
from tableau_local_mcp.tools.describe_workbook import (
    DescribeWorkbookInput,
    tableau_describe_workbook,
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
    "type": "vertical_container",
    "children": [
        {"type": "worksheet", "worksheet_name": "Sheet 1"},
        {
            "type": "filter",
            "worksheet_name": "Sheet 1",
            "field_name": "Region",
            "size": "20%",
        },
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
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="D",
        layout=layout,
    )


def _add_region_filter(path: Path, run_tool: Callable[..., str]) -> str:
    """Add a categorical worksheet filter on Region to Sheet 1 and return its column."""
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        filter_type="categorical",
        mode="all",
    )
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
    assert reply.startswith("Built layout of 'D'.\nD "), reply
    assert schema_errors(dashboard_workbook) == []
    tags = [child.tag for child in _dashboard(dashboard_workbook)]
    assert tags.index("zones") < tags.index("devicelayouts")
    for zone in _zones(dashboard_workbook):
        assert None not in _box(zone), etree.tostring(zone)


def test_children_split_the_root_evenly(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {
        "type": "vertical_container",
        "children": [{"type": "blank"}, {"type": "blank"}],
    }
    _build(dashboard_workbook, run_tool, layout)
    root_zone, first, second = _zones(dashboard_workbook)
    assert _box(root_zone) == ("0", "0", "100000", "100000")
    assert _box(first) == ("0", "0", "100000", "50000")
    assert _box(second) == ("0", "50000", "100000", "50000")


def test_given_position_wins(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {
        "type": "horizontal_container",
        "y": 20000,
        "h": 50000,
        "children": [{"type": "blank"}, {"type": "blank"}],
    }
    _build(dashboard_workbook, run_tool, layout)
    root_zone, first, second = _zones(dashboard_workbook)
    assert _box(root_zone) == ("0", "20000", "100000", "50000")
    assert _box(first) == ("0", "20000", "50000", "50000")
    assert _box(second) == ("50000", "20000", "50000", "50000")


def test_worksheet_zone_is_counted_as_worksheet(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {
        "type": "vertical_container",
        "children": [{"type": "worksheet", "worksheet_name": "Sheet 1"}],
    }
    _build(dashboard_workbook, run_tool, layout)
    zone = _zones(dashboard_workbook)[1]
    assert zone.get("name") == "Sheet 1"
    assert zone.get("type-v2") is None
    overview = run_tool(
        tableau_describe_workbook,
        DescribeWorkbookInput,
        filepath=str(dashboard_workbook),
    )
    assert "\nDashboard D, 1200×900: Sheet 1\n" in overview, overview


def test_filter_zone_param_is_worksheet_filter_column(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    column = _add_region_filter(dashboard_workbook, run_tool)
    _build(dashboard_workbook, run_tool, DOC_EXAMPLE)
    zone = _zones(dashboard_workbook)[2]
    assert zone.get("name") == "Sheet 1"
    assert zone.get("type-v2") == "filter"
    assert zone.get("param") == column
    assert column.startswith("[federated.sales].")


@pytest.mark.parametrize(
    ("node", "message"),
    [
        (
            {"type": "filter", "worksheet_name": "Sheet 1"},
            "needs 'worksheet_name' and 'field_name'",
        ),
        (
            {"type": "filter", "field_name": "Region"},
            "needs 'worksheet_name' and 'field_name'",
        ),
        (
            {"type": "worksheet", "worksheet_name": "Nope"},
            "Worksheet 'Nope' not found.",
        ),
        ({"type": "chart"}, "Unknown node type 'chart'"),
        (
            {"type": "vert"},
            "Unknown node type 'vert'. Use: vertical_container, horizontal_container,"
            " worksheet, filter, text, blank, title, parameter, legend",
        ),
        (
            {"type": "color-legend", "worksheet_name": "Sheet 1"},
            "Unknown node type 'color-legend'",
        ),
        (
            {"type": "worksheet", "name": "Sheet 1"},
            "Unknown key 'name' in a worksheet node. Use: type, worksheet_name, size.",
        ),
        (
            {"type": "filter", "worksheet_name": "Sheet 1", "field_name": "Amount"},
            "tableau_add_worksheet_filter",
        ),
    ],
    ids=[
        "filter_without_field",
        "filter_without_worksheet",
        "unknown_worksheet",
        "unknown_type",
        "old_type_vert",
        "old_type_legend",
        "old_key_name",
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
        _build(
            dashboard_workbook,
            run_tool,
            {"type": "vertical_container", "children": [node]},
        )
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
            {"type": "vertical_container", "x": -5, "w": -7},
            "layout.x is -5; it must be 0 to 100000.",
        ),
        (
            {"type": "vertical_container", "h": 300000},
            "layout.h is 300000; it must be 1 to 100000.",
        ),
        (
            {"type": "vertical_container", "w": 0.9},
            "layout.w is 0; it must be 1 to 100000.",
        ),
        (
            {
                "type": "horizontal_container",
                "x": 90000,
                "w": 100000,
                "children": [{"type": "blank"}, {"type": "blank"}],
            },
            "layout.children[1]: computed x is 140000; it must be 0 to 100000.",
        ),
    ],
    ids=["given_root_x", "given_root_h", "given_root_w_truncated", "computed_x"],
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
    layout = {"type": "vertical_container", "w": value, "children": [{"type": "blank"}]}
    message = f"layout.w is {value!r}; it must be a number."
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        _build(dashboard_workbook, run_tool, layout)
    assert _workbook_bytes(dashboard_workbook) == before


def test_digit_string_zone_value_is_accepted(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {
        "type": "vertical_container",
        "w": "40000",
        "children": [{"type": "blank"}],
    }
    _build(dashboard_workbook, run_tool, layout)
    assert [z.get("w") for z in _zones(dashboard_workbook)] == ["40000", "40000"]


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
    layout: dict[str, Any] = {
        "type": "vertical_container",
        "children": [{"type": "blank"}],
        **dict(zip("xywh", box, strict=True)),
    }
    _build(dashboard_workbook, run_tool, layout)
    assert _box(_zones(dashboard_workbook)[0]) == tuple(str(v) for v in box)


@pytest.mark.parametrize(
    "layout",
    [
        {},
        {"type": "horizontal_container", "children": []},
        {
            "type": "vertical_container",
            "children": [{"type": "horizontal_container"}],
        },
    ],
    ids=["empty_dict", "empty_container", "nested_empty_containers"],
)
def test_layout_without_an_item_is_refused(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    layout: dict[str, Any],
) -> None:
    before = _workbook_bytes(dashboard_workbook)
    with pytest.raises(ToolFailure, match=r"^The layout holds no item;"):
        _build(dashboard_workbook, run_tool, layout)
    assert _workbook_bytes(dashboard_workbook) == before


@pytest.mark.parametrize(
    ("key", "edge"), [("x", "right edge"), ("y", "bottom edge")], ids=["x", "y"]
)
def test_zone_over_the_edge_is_noted(
    dashboard_workbook: Path, run_tool: Callable[..., str], key: str, edge: str
) -> None:
    layout = {"type": "vertical_container", key: 50000, "children": [{"type": "blank"}]}
    reply = _build(dashboard_workbook, run_tool, layout)
    assert edge in reply.splitlines()[-1], reply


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
        "type": "horizontal_container",
        "children": [
            {"type": "worksheet", "worksheet_name": "Sheet 1"},
            {"type": "worksheet", "worksheet_name": "Sheet 2"},
        ],
    }
    _build(dashboard_workbook, run_tool, layout)
    assert "Sheet 2" in _viewpoints(dashboard_workbook)


def test_placing_sheet_again_keeps_one_viewpoint(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    assert _viewpoints(dashboard_workbook).count("Sheet 1") == 1
    layout = {
        "type": "vertical_container",
        "children": [{"type": "worksheet", "worksheet_name": "Sheet 1"}],
    }
    _build(dashboard_workbook, run_tool, layout)
    assert _viewpoints(dashboard_workbook).count("Sheet 1") == 1


def test_zone_ids_are_unique(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {
        "type": "vertical_container",
        "children": [
            {"type": "text", "text": "<b>Sales</b>"},
            {
                "type": "horizontal_container",
                "children": [
                    {"type": "worksheet", "worksheet_name": "Sheet 1"},
                    {"type": "blank"},
                ],
            },
        ],
    }
    _build(dashboard_workbook, run_tool, layout)
    ids = [z.get("id") for z in _zones(dashboard_workbook)]
    assert len(ids) == 5
    assert len(set(ids)) == len(ids)


@pytest.mark.parametrize(
    ("layout", "message"),
    [
        (
            {"type": "vertical_container", "worksheets": []},
            "Unknown key 'worksheets' in a vertical_container node."
            " Use: type, children, x, y, w, h.",
        ),
        (
            {"type": "horizontal_container", "content": "x"},
            "Unknown key 'content' in a horizontal_container node."
            " Use: type, children, x, y, w, h.",
        ),
        (
            {
                "type": "vertical_container",
                "children": [
                    {"type": "worksheet", "worksheet_name": "Sheet 1", "title": "Sales"}
                ],
            },
            "Unknown key 'title' in a worksheet node. Use: type, worksheet_name, size.",
        ),
        (
            {
                "type": "vertical_container",
                "children": [
                    {
                        "type": "filter",
                        "worksheet_name": "Sheet 1",
                        "field_name": "Region",
                        "name": "Region",
                    }
                ],
            },
            "Unknown key 'name' in a filter node."
            " Use: type, worksheet_name, field_name, size.",
        ),
        (
            {
                "type": "vertical_container",
                "children": [{"type": "text", "content": "Sales"}],
            },
            "Unknown key 'content' in a text node. Use: type, text, size.",
        ),
        (
            {
                "type": "vertical_container",
                "children": [{"type": "blank", "text": "Sales"}],
            },
            "Unknown key 'text' in a blank node. Use: type, size.",
        ),
        (
            {"worksheets": ["Sheet 1"]},
            "Unknown key 'worksheets' in a vertical_container node."
            " Use: type, children, x, y, w, h.",
        ),
        (
            {
                "type": "vertical_container",
                "children": [{"type": "text", "content": "x", "w": -1}],
            },
            "Unknown key 'content' in a text node. Use: type, text, size.",
        ),
        (
            {
                "type": "vertical_container",
                "children": [{"type": "horizontal_container", "children": [], "x": 1}],
            },
            "layout.children[0].x: x/y/w/h are only for the root;"
            " give a child 'size', such as '200px' or '20%'.",
        ),
    ],
    ids=[
        "vertical_container",
        "horizontal_container",
        "worksheet",
        "filter",
        "text",
        "blank",
        "root_without_type",
        "key_before_range",
        "nested_child_x",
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
        _build(
            dashboard_workbook,
            run_tool,
            {"type": "vertical_container", "children": [node]},
        )
    assert _workbook_bytes(dashboard_workbook) == before


def test_number_text_is_written_as_text(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    layout = {
        "type": "vertical_container",
        "children": [{"type": "text", "text": 2026}],
    }
    _build(dashboard_workbook, run_tool, layout)
    zone = _zones(dashboard_workbook)[1]
    assert [run.text for run in zone.iter("run")] == ["2026"]
