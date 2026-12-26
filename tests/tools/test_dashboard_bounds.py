"""Range checks on dashboard sizes and zone positions, and the edge notes in replies."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_layout import (
    AddDashboardContainerInput,
    AddDashboardFilterInput,
    AddDashboardObjectInput,
    SetDashboardDeviceInput,
    SetDashboardLayoutInput,
    tableau_add_dashboard_container,
    tableau_add_dashboard_filter,
    tableau_add_dashboard_object,
    tableau_set_dashboard_layout,
    tableau_set_dashboard_size,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    ModifyDashboardInput,
    tableau_create_dashboard,
    tableau_modify_dashboard,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]


def _xml(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def _newest_zone(path: Path) -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    zones = root.find("./dashboards/dashboard[@name='D']/zones")
    assert zones is not None
    return max(zones.iter("zone"), key=lambda z: int(z.get("id", "0")))


def _no_setup(path: Path, run_tool: RunTool) -> None:
    del path, run_tool


def _region_filter(path: Path, run_tool: RunTool) -> None:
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


ZONE_TOOLS = [
    pytest.param(
        tableau_add_dashboard_object,
        AddDashboardObjectInput,
        {"object_type": "blank"},
        _no_setup,
        id="object",
    ),
    pytest.param(
        tableau_add_dashboard_container,
        AddDashboardContainerInput,
        {"container_type": "vertical"},
        _no_setup,
        id="container",
    ),
    pytest.param(
        tableau_add_dashboard_filter,
        AddDashboardFilterInput,
        {"worksheet_name": "Sheet 1", "field_name": "Region"},
        _region_filter,
        id="filter",
    ),
]

Setup = Callable[[Path, RunTool], None]


def _add(
    path: Path,
    run_tool: RunTool,
    tool: Any,
    model: type[BaseModel],
    extra: dict[str, Any],
    **box: int,
) -> str:
    return run_tool(tool, model, filepath=str(path), dashboard_name="D", **extra, **box)


@pytest.mark.parametrize(("tool", "model", "extra", "setup"), ZONE_TOOLS)
@pytest.mark.parametrize(
    ("name", "value", "low"),
    [("x", -1, 0), ("w", 0, 1), ("y", 100001, 0), ("h", 100001, 1)],
)
def test_zone_value_out_of_range_is_refused(
    dashboard_workbook: Path,
    run_tool: RunTool,
    tool: Any,
    model: type[BaseModel],
    extra: dict[str, Any],
    setup: Setup,
    name: str,
    value: int,
    low: int,
) -> None:
    setup(dashboard_workbook, run_tool)
    before = _xml(dashboard_workbook)

    message = f"{name} is {value}; it must be {low} to 100000."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _add(dashboard_workbook, run_tool, tool, model, extra, **{name: value})

    assert _xml(dashboard_workbook) == before


@pytest.mark.parametrize(("tool", "model", "extra", "setup"), ZONE_TOOLS)
@pytest.mark.parametrize("box", [(0, 0, 1, 1), (100000, 100000, 100000, 100000)])
def test_zone_values_at_the_limits_are_written(
    dashboard_workbook: Path,
    run_tool: RunTool,
    tool: Any,
    model: type[BaseModel],
    extra: dict[str, Any],
    setup: Setup,
    box: tuple[int, int, int, int],
) -> None:
    setup(dashboard_workbook, run_tool)
    x, y, w, h = box

    reply = _add(dashboard_workbook, run_tool, tool, model, extra, x=x, y=y, w=w, h=h)

    assert reply.startswith("✅"), reply
    zone = _newest_zone(dashboard_workbook)
    assert tuple(zone.get(k) for k in "xywh") == tuple(str(v) for v in box)


@pytest.mark.parametrize(("tool", "model", "extra", "setup"), ZONE_TOOLS)
@pytest.mark.parametrize(
    ("box", "note"),
    [
        (
            {"x": 50000, "w": 60000},
            "reaches over the right edge (x + w = 110000 > 100000)",
        ),
        (
            {"y": 95000, "h": 10000},
            "bottom edge (y + h = 105000 > 100000)",
        ),
    ],
)
def test_zone_over_the_edge_gets_a_note(
    dashboard_workbook: Path,
    run_tool: RunTool,
    tool: Any,
    model: type[BaseModel],
    extra: dict[str, Any],
    setup: Setup,
    box: dict[str, int],
    note: str,
) -> None:
    setup(dashboard_workbook, run_tool)

    reply = _add(dashboard_workbook, run_tool, tool, model, extra, **box)

    assert reply.startswith("✅"), reply
    zone_id = _newest_zone(dashboard_workbook).get("id")
    assert f"Zone {zone_id} " in reply
    assert note in reply
    assert reply.index(note) < reply.index("**Important:**")


@pytest.mark.parametrize(("tool", "model", "extra", "setup"), ZONE_TOOLS)
def test_zone_with_default_values_gets_no_note(
    dashboard_workbook: Path,
    run_tool: RunTool,
    tool: Any,
    model: type[BaseModel],
    extra: dict[str, Any],
    setup: Setup,
) -> None:
    setup(dashboard_workbook, run_tool)

    reply = _add(dashboard_workbook, run_tool, tool, model, extra)

    assert reply.startswith("✅"), reply
    assert "reaches over" not in reply


def _move(path: Path, run_tool: RunTool, **box: int) -> str:
    return run_tool(
        tableau_set_dashboard_layout,
        SetDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="D",
        zone_name="Sheet 1",
        **box,
    )


@pytest.mark.parametrize(
    ("name", "value"),
    [("w", -100), ("h", 999999), ("w", 0), ("x", -1), ("y", 100001)],
)
def test_layout_value_out_of_range_is_refused(
    dashboard_workbook: Path, run_tool: RunTool, name: str, value: int
) -> None:
    before = _xml(dashboard_workbook)

    low = 0 if name in "xy" else 1
    message = f"{name} is {value}; it must be {low} to 100000."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _move(dashboard_workbook, run_tool, **{name: value})

    assert _xml(dashboard_workbook) == before


@pytest.mark.parametrize("box", [(0, 0, 1, 1), (100000, 100000, 100000, 100000)])
def test_layout_values_at_the_limits_are_written(
    dashboard_workbook: Path, run_tool: RunTool, box: tuple[int, int, int, int]
) -> None:
    x, y, w, h = box

    reply = _move(dashboard_workbook, run_tool, x=x, y=y, w=w, h=h)

    assert reply.startswith("✅"), reply
    root = state.context.workbooks[_check_path(str(dashboard_workbook))].getroot()
    zone = root.find("./dashboards/dashboard[@name='D']/zones//zone[@name='Sheet 1']")
    assert zone is not None
    assert tuple(zone.get(k) for k in "xywh") == tuple(str(v) for v in box)


@pytest.mark.parametrize(
    ("box", "note"),
    [
        ({"x": 1000}, "right edge (x + w = 101000 > 100000)"),
        ({"y": 10000}, "bottom edge (y + h = 104000 > 100000)"),
    ],
)
def test_layout_note_uses_the_zone_values_in_the_file(
    dashboard_workbook: Path, run_tool: RunTool, box: dict[str, int], note: str
) -> None:
    reply = _move(dashboard_workbook, run_tool, **box)

    assert reply.startswith("✅"), reply
    assert note in reply
    assert reply.index(note) < reply.index("**Important:**")


def test_layout_inside_the_dashboard_gets_no_note(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    reply = _move(dashboard_workbook, run_tool, x=0, y=0, w=50000, h=50000)

    assert reply.startswith("✅"), reply
    assert "reaches over" not in reply


def _resize(path: Path, run_tool: RunTool, size_type: str, **sizes: int) -> str:
    return run_tool(
        tableau_set_dashboard_size,
        SetDashboardDeviceInput,
        filepath=str(path),
        dashboard_name="D",
        size_type=size_type,
        **sizes,
    )


def _size_attrs(path: Path) -> dict[str, str | None]:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    size = root.find("./dashboards/dashboard[@name='D']/size")
    assert size is not None
    keys = ("minwidth", "maxwidth", "minheight", "maxheight", "sizing-mode")
    return {key: size.get(key) for key in keys}


@pytest.mark.parametrize(
    ("size_type", "sizes", "name", "value"),
    [
        ("fixed", {"width": -1, "height": -2}, "width", -1),
        ("fixed", {"width": 0}, "width", 0),
        ("fixed", {"height": 0}, "height", 0),
        ("fixed", {"width": 2147483648}, "width", 2147483648),
        ("range", {"min_width": -10, "max_width": -5}, "min_width", -10),
        ("range", {"min_width": 0}, "min_width", 0),
        ("range", {"max_width": 0}, "max_width", 0),
        ("range", {"max_height": 0}, "max_height", 0),
    ],
)
def test_dashboard_size_out_of_range_is_refused(
    dashboard_workbook: Path,
    run_tool: RunTool,
    size_type: str,
    sizes: dict[str, int],
    name: str,
    value: int,
) -> None:
    before = _xml(dashboard_workbook)

    message = f"{name} is {value}; it must be 1 to 2147483647."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _resize(dashboard_workbook, run_tool, size_type, **sizes)

    assert _xml(dashboard_workbook) == before


def test_fixed_size_at_the_limits_is_written(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    reply = _resize(dashboard_workbook, run_tool, "fixed", width=1, height=2147483647)

    assert reply.startswith("✅"), reply
    attrs = _size_attrs(dashboard_workbook)
    assert attrs["minwidth"] == attrs["maxwidth"] == "1"
    assert attrs["minheight"] == attrs["maxheight"] == "2147483647"


def test_range_size_at_the_limits_is_written(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    reply = _resize(
        dashboard_workbook, run_tool, "range", min_width=1, max_width=2147483647
    )

    assert reply.startswith("✅"), reply
    attrs = _size_attrs(dashboard_workbook)
    assert attrs["minwidth"] == "1"
    assert attrs["maxwidth"] == "2147483647"


def test_automatic_size_ignores_the_width(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    reply = _resize(dashboard_workbook, run_tool, "automatic", width=-1)

    assert reply.startswith("✅"), reply
    assert _size_attrs(dashboard_workbook)["sizing-mode"] == "automatic"


def _create(path: Path, run_tool: RunTool, **fields: Any) -> str:
    """Create dashboard "New" with Sheet 1; ``sheet`` adds to its placement.

    The layout is "custom" unless ``layout`` is given.
    """
    sheet: dict[str, Any] = {"worksheet_name": "Sheet 1", **fields.pop("sheet", {})}
    fields.setdefault("layout", "custom")
    return run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="New",
        worksheets=[sheet],
        **fields,
    )


@pytest.mark.parametrize(
    ("sizes", "name", "value"),
    [
        ({"width": -500}, "width", -500),
        ({"height": 0}, "height", 0),
        ({"width": 3000000000}, "width", 3000000000),
    ],
)
def test_create_size_out_of_range_is_refused(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    sizes: dict[str, int],
    name: str,
    value: int,
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    before = _xml(path)

    message = f"{name} is {value}; it must be 1 to 2147483647."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _create(path, run_tool, **sizes)

    assert _xml(path) == before


@pytest.mark.parametrize(
    ("name", "value", "low"), [("x", -10, 0), ("w", 0, 1), ("h", 200000, 1)]
)
def test_create_custom_sheet_out_of_range_is_refused(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    name: str,
    value: int,
    low: int,
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    before = _xml(path)

    message = f"worksheets[0].{name} is {value}; it must be {low} to 100000."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _create(path, run_tool, sheet={name: value})

    assert _xml(path) == before


def test_create_size_at_the_limits_succeeds(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])

    reply = _create(path, run_tool, width=1, height=2147483647)

    assert reply.startswith("✅"), reply


@pytest.mark.parametrize(
    "box",
    [
        {"x": 0, "y": 0, "w": 1, "h": 1},
        {"x": 100000, "y": 100000, "w": 100000, "h": 100000},
    ],
)
def test_create_custom_sheet_at_the_limits_succeeds(
    sheet_workbook: Callable[..., Path], run_tool: RunTool, box: dict[str, int]
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])

    reply = _create(path, run_tool, sheet=box)

    assert reply.startswith("✅"), reply


@pytest.mark.parametrize(
    ("box", "note"),
    [
        ({"x": 50000, "w": 60000}, "right edge"),
        ({"y": 50000, "h": 60000}, "bottom edge"),
    ],
)
def test_create_custom_sheet_over_the_edge_gets_a_note(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    box: dict[str, int],
    note: str,
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])

    reply = _create(path, run_tool, sheet=box)

    assert reply.startswith("✅"), reply
    assert note in reply
    assert reply.index(note) < reply.index("**Important:**")


def test_create_vertical_layout_ignores_sheet_positions(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])

    reply = _create(path, run_tool, layout="vertical", sheet={"x": -10})

    assert reply.startswith("✅"), reply
    assert "reaches over" not in reply


def _modify(path: Path, run_tool: RunTool, **fields: Any) -> str:
    return run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        **fields,
    )


@pytest.mark.parametrize(
    ("sizes", "name", "value"),
    [
        ({"new_width": -1}, "new_width", -1),
        ({"new_width": 0}, "new_width", 0),
        ({"new_height": 0}, "new_height", 0),
        ({"new_width": 2147483648}, "new_width", 2147483648),
    ],
)
def test_modify_size_out_of_range_is_refused(
    dashboard_workbook: Path,
    run_tool: RunTool,
    sizes: dict[str, int],
    name: str,
    value: int,
) -> None:
    before = _xml(dashboard_workbook)

    message = f"{name} is {value}; it must be 1 to 2147483647."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _modify(dashboard_workbook, run_tool, **sizes)

    assert _xml(dashboard_workbook) == before


@pytest.mark.parametrize(
    ("name", "value", "low"),
    [
        ("add_ws_w", -5, 1),
        ("add_ws_w", 0, 1),
        ("add_ws_x", -1, 0),
        ("add_ws_h", 100001, 1),
    ],
)
def test_modify_added_worksheet_out_of_range_is_refused(
    dashboard_workbook: Path, run_tool: RunTool, name: str, value: int, low: int
) -> None:
    before = _xml(dashboard_workbook)

    message = f"{name} is {value}; it must be {low} to 100000."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _modify(dashboard_workbook, run_tool, add_worksheet="Sheet 1", **{name: value})

    assert _xml(dashboard_workbook) == before


def test_modify_size_at_the_limits_succeeds(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    reply = _modify(dashboard_workbook, run_tool, new_width=1, new_height=2147483647)

    assert reply.startswith("✅"), reply
    attrs = _size_attrs(dashboard_workbook)
    assert attrs["maxwidth"] == "1"
    assert attrs["maxheight"] == "2147483647"


@pytest.mark.parametrize("box", [(0, 0, 1, 1), (100000, 100000, 100000, 100000)])
def test_modify_added_worksheet_at_the_limits_is_written(
    dashboard_workbook: Path, run_tool: RunTool, box: tuple[int, int, int, int]
) -> None:
    x, y, w, h = box

    reply = _modify(
        dashboard_workbook,
        run_tool,
        add_worksheet="Sheet 1",
        add_ws_x=x,
        add_ws_y=y,
        add_ws_w=w,
        add_ws_h=h,
    )

    assert reply.startswith("✅"), reply
    zone = _newest_zone(dashboard_workbook)
    assert tuple(zone.get(k) for k in "xywh") == tuple(str(v) for v in box)


@pytest.mark.parametrize(
    ("box", "note"),
    [({"add_ws_x": 10000}, "right edge"), ({"add_ws_y": 60000}, "bottom edge")],
)
def test_modify_added_worksheet_over_the_edge_gets_a_note(
    dashboard_workbook: Path, run_tool: RunTool, box: dict[str, int], note: str
) -> None:
    reply = _modify(dashboard_workbook, run_tool, add_worksheet="Sheet 1", **box)

    assert reply.startswith("✅"), reply
    assert note in reply
    assert reply.index(note) < reply.index("**Important:**")


def test_modify_without_added_worksheet_ignores_its_values(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    reply = _modify(dashboard_workbook, run_tool, add_ws_w=-5, title="T")

    assert reply.startswith("✅"), reply
    assert "reaches over" not in reply
