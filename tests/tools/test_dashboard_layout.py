"""Dashboard layout tools: zones and size of the dashboard itself, in schema order."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from pydantic import BaseModel

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_layout import (
    AddDashboardContainerInput,
    AddDashboardObjectInput,
    SetDashboardDeviceInput,
    SetDashboardLayoutInput,
    tableau_add_dashboard_container,
    tableau_add_dashboard_object,
    tableau_set_dashboard_layout,
    tableau_set_dashboard_size,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.workbook_io import _check_path

ZONE_TOOLS: list[tuple[Any, type[BaseModel], dict[str, Any]]] = [
    (tableau_add_dashboard_object, AddDashboardObjectInput, {"object_type": "blank"}),
    (
        tableau_add_dashboard_container,
        AddDashboardContainerInput,
        {"container_type": "vertical"},
    ),
]
ZONE_TOOL_IDS = ["object_blank", "container"]


def _dashboard(path: Path) -> etree._Element:
    db = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find("./dashboards/dashboard")
    )
    assert db is not None
    return db


def _zones(path: Path) -> etree._Element:
    zones = _dashboard(path).find("zones")
    assert zones is not None
    return zones


def _remove_child(path: Path, tag: str) -> None:
    db = _dashboard(path)
    child = db.find(tag)
    assert child is not None
    db.remove(child)


def _add_devicelayout_zone(path: Path, attrs: dict[str, str]) -> None:
    layout = _dashboard(path).find("devicelayouts/devicelayout")
    assert layout is not None
    zones = etree.SubElement(layout, "zones")
    etree.SubElement(zones, "zone", attrs)


@pytest.mark.parametrize(("tool", "model", "fields"), ZONE_TOOLS, ids=ZONE_TOOL_IDS)
def test_zone_tools_recreate_zones_in_schema_order(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
    tool: Any,
    model: type[BaseModel],
    fields: dict[str, Any],
) -> None:
    _remove_child(dashboard_workbook, "zones")
    reply = run_tool(
        tool, model, filepath=str(dashboard_workbook), dashboard_name="D", **fields
    )
    assert reply.startswith("✅"), reply
    assert schema_errors(dashboard_workbook) == []


@pytest.mark.parametrize(("tool", "model", "fields"), ZONE_TOOLS, ids=ZONE_TOOL_IDS)
def test_new_zone_id_is_unique_across_nested_zones(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    tool: Any,
    model: type[BaseModel],
    fields: dict[str, Any],
) -> None:
    deepest = list(_zones(dashboard_workbook).iter("zone"))[-1]
    etree.SubElement(deepest, "zone", {"id": "50"})
    before = {z.get("id") for z in _zones(dashboard_workbook).iter("zone")}

    reply = run_tool(
        tool, model, filepath=str(dashboard_workbook), dashboard_name="D", **fields
    )
    assert reply.startswith("✅"), reply

    after = [z.get("id") for z in _zones(dashboard_workbook).iter("zone")]
    assert len(after) == len(set(after))
    assert set(after) - before == {"51"}


def test_size_tool_recreates_size_in_schema_order(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    _remove_child(dashboard_workbook, "size")
    reply = run_tool(
        tableau_set_dashboard_size,
        SetDashboardDeviceInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
        size_type="automatic",
    )
    assert reply.startswith("✅"), reply
    assert schema_errors(dashboard_workbook) == []
    tags = [child.tag for child in _dashboard(dashboard_workbook)]
    assert tags.index("size") < tags.index("datasources")


def test_set_layout_ignores_devicelayout_zones(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    _add_devicelayout_zone(
        dashboard_workbook, {"id": "99", "x": "0", "y": "0", "w": "10", "h": "10"}
    )
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    reply = run_tool(
        tableau_set_dashboard_layout,
        SetDashboardLayoutInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
        zone_id="99",
        x=500,
    )
    assert reply.startswith("Error"), reply
    assert "not found" in reply
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


def _set_size_attrs(path: Path, attrs: dict[str, str]) -> None:
    size = _dashboard(path).find("size")
    assert size is not None
    size.attrib.clear()
    for key, value in attrs.items():
        size.set(key, value)


def _size(path: Path) -> dict[str, str]:
    size = _dashboard(path).find("size")
    assert size is not None
    return {str(key): str(value) for key, value in size.attrib.items()}


def _set_size(path: Path, run_tool: Callable[..., str], **fields: Any) -> str:
    return run_tool(
        tableau_set_dashboard_size,
        SetDashboardDeviceInput,
        filepath=str(path),
        dashboard_name="D",
        **fields,
    )


@pytest.mark.parametrize(
    "start",
    [
        {"sizing-mode": "automatic"},
        {"sizing-mode": "range", "minwidth": "800", "maxwidth": "1600"},
    ],
    ids=["automatic", "range"],
)
def test_fixed_size_replaces_automatic_and_range(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
    start: dict[str, str],
) -> None:
    _set_size_attrs(dashboard_workbook, start)
    reply = _set_size(
        dashboard_workbook, run_tool, size_type="fixed", width=1000, height=700
    )
    assert reply.startswith("✅"), reply
    assert "Fixed 1000×700" in reply
    assert _size(dashboard_workbook) == {
        "sizing-mode": "fixed",
        "minwidth": "1000",
        "maxwidth": "1000",
        "minheight": "700",
        "maxheight": "700",
    }
    assert schema_errors(dashboard_workbook) == []


def test_fixed_size_with_only_width_keeps_fixed_height(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    reply = _set_size(dashboard_workbook, run_tool, size_type="fixed", width=800)
    assert reply.startswith("✅"), reply
    assert "Fixed 800×900" in reply
    size = _size(dashboard_workbook)
    assert size["minheight"] == size["maxheight"] == "900"
    assert size["minwidth"] == size["maxwidth"] == "800"
    assert size["sizing-mode"] == "fixed"


def test_fixed_size_with_only_width_on_automatic_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    _set_size_attrs(dashboard_workbook, {"sizing-mode": "automatic"})
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    reply = _set_size(dashboard_workbook, run_tool, size_type="fixed", width=800)
    assert reply == (
        "Error: The dashboard has no fixed size to keep; give both width and height."
    )
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


@pytest.mark.parametrize(
    "selector",
    [{"zone_id": "2", "zone_name": "Sheet 1"}, {}],
    ids=["id_and_name", "neither"],
)
def test_set_layout_needs_exactly_one_selector(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    selector: dict[str, str],
) -> None:
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    reply = run_tool(
        tableau_set_dashboard_layout,
        SetDashboardLayoutInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
        x=500,
        **selector,
    )
    assert reply == "Error: Give either zone_id or zone_name."
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


def test_range_size_without_bounds_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    reply = _set_size(dashboard_workbook, run_tool, size_type="range")
    assert reply == (
        "Error: range needs at least one of min_width, max_width, min_height,"
        " max_height."
    )
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


def test_range_size_min_above_max_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    reply = _set_size(
        dashboard_workbook, run_tool, size_type="range", min_width=1200, max_width=800
    )
    assert reply == "Error: minwidth must not exceed maxwidth."
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


def test_range_size_writes_only_given_bounds(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    reply = _set_size(dashboard_workbook, run_tool, size_type="range", min_width=800)
    assert reply.startswith("✅"), reply
    assert "**Range minwidth 800**" in reply
    assert "?" not in reply
    assert _size(dashboard_workbook) == {"sizing-mode": "range", "minwidth": "800"}
    assert schema_errors(dashboard_workbook) == []


def _add_text(path: Path, run_tool: Callable[..., str], **fields: Any) -> str:
    return run_tool(
        tableau_add_dashboard_object,
        AddDashboardObjectInput,
        filepath=str(path),
        dashboard_name="D",
        object_type="text",
        **fields,
    )


def _last_runs(path: Path) -> list[etree._Element]:
    zone = list(_zones(path).iter("zone"))[-1]
    return zone.findall("formatted-text/run")


def test_text_bold_and_italic_tags_become_runs(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    reply = _add_text(
        dashboard_workbook, run_tool, text_content="Total <b>Sales</b> <i>2026</i>"
    )
    assert reply.startswith("✅"), reply
    runs = _last_runs(dashboard_workbook)
    assert [(r.text, r.get("bold"), r.get("italic")) for r in runs] == [
        ("Total ", None, None),
        ("Sales", "true", None),
        (" ", None, None),
        ("2026", None, "true"),
    ]
    assert all("<" not in (r.text or "") for r in runs)
    assert schema_errors(dashboard_workbook) == []


@pytest.mark.parametrize(
    "fields",
    [
        {"text_content": "Hi", "font_size": "12pt"},
        {"text_content": "Hi", "font_color": "red"},
        {"font_size": "12pt"},
        {"font_color": "red"},
    ],
    ids=["font_size_with_unit", "named_color", "size_no_text", "color_no_text"],
)
def test_text_invalid_font_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str], fields: dict[str, str]
) -> None:
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    reply = _add_text(dashboard_workbook, run_tool, **fields)
    assert reply.startswith("Error"), reply
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


def test_text_font_size_and_color_are_written(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    reply = _add_text(
        dashboard_workbook,
        run_tool,
        text_content="Hi",
        font_size="12",
        font_color="#FF0000",
    )
    assert reply.startswith("✅"), reply
    runs = _last_runs(dashboard_workbook)
    assert [(r.get("fontsize"), r.get("fontcolor")) for r in runs] == [
        ("12", "#FF0000")
    ]
    assert schema_errors(dashboard_workbook) == []


@pytest.fixture
def untitled_dashboard(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> Path:
    """A 26.3 workbook with Sheet 1 on dashboard "D", created without a title zone."""
    path = sheet_workbook(["Amount"], ["Region"])
    reply = run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        worksheets=[{"worksheet_name": "Sheet 1"}],
        show_title=False,
    )
    assert not reply.startswith("Error"), reply
    return path


def _add_object(path: Path, run_tool: Callable[..., str], **fields: Any) -> str:
    return run_tool(
        tableau_add_dashboard_object,
        AddDashboardObjectInput,
        filepath=str(path),
        dashboard_name="D",
        **fields,
    )


def _zone_by_id(path: Path, zone_id: str) -> etree._Element:
    return next(z for z in _zones(path).iter("zone") if z.get("id") == zone_id)


def _new_zone_id(reply: str) -> str:
    return reply.split("**Zone ID:** ")[1].split("\n")[0]


OBJECT_CASES: list[tuple[str, dict[str, str], dict[str, str]]] = [
    ("text", {"text_content": "Hi"}, {"type-v2": "text", "is-centered": "false"}),
    ("title", {"text_content": "Hi"}, {"type-v2": "title"}),
    ("blank", {}, {"type-v2": "empty"}),
    (
        "image",
        {"url": "https://example.com/a.png"},
        {
            "type-v2": "bitmap",
            "param": "https://example.com/a.png",
            "image-file-url": "https://example.com/a.png",
        },
    ),
    (
        "web",
        {"url": "https://example.com"},
        {"type-v2": "web", "url": "https://example.com"},
    ),
]
OBJECT_IDS = [case[0] for case in OBJECT_CASES]


@pytest.mark.parametrize(
    ("object_type", "fields", "expected"), OBJECT_CASES, ids=OBJECT_IDS
)
def test_object_zone_has_declared_attributes(
    untitled_dashboard: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
    object_type: str,
    fields: dict[str, str],
    expected: dict[str, str],
) -> None:
    reply = _add_object(untitled_dashboard, run_tool, object_type=object_type, **fields)
    assert reply.startswith("✅"), reply
    zone = _zone_by_id(untitled_dashboard, _new_zone_id(reply))
    for key, value in expected.items():
        assert zone.get(key) == value, key
    for attr in ("type", "image", "background-color"):
        assert zone.get(attr) is None, attr
    assert schema_errors(untitled_dashboard) == []


@pytest.mark.parametrize(
    ("object_type", "fields", "expected"), OBJECT_CASES, ids=OBJECT_IDS
)
def test_object_background_is_last_zone_style(
    untitled_dashboard: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
    object_type: str,
    fields: dict[str, str],
    expected: dict[str, str],
) -> None:
    del expected
    reply = _add_object(
        untitled_dashboard,
        run_tool,
        object_type=object_type,
        background_color="#112233",
        **fields,
    )
    assert reply.startswith("✅"), reply
    zone = _zone_by_id(untitled_dashboard, _new_zone_id(reply))
    last = zone[-1]
    assert last.tag == "zone-style"
    formats = last.findall("format[@attr='background-color'][@value='#112233']")
    assert len(formats) == 1
    assert schema_errors(untitled_dashboard) == []


@pytest.mark.parametrize(
    ("object_type", "fields", "expected"), OBJECT_CASES, ids=OBJECT_IDS
)
def test_object_named_background_color_is_an_error(
    untitled_dashboard: Path,
    run_tool: Callable[..., str],
    object_type: str,
    fields: dict[str, str],
    expected: dict[str, str],
) -> None:
    del expected
    before = etree.tostring(
        state.context.workbooks[_check_path(str(untitled_dashboard))]
    )
    reply = _add_object(
        untitled_dashboard,
        run_tool,
        object_type=object_type,
        background_color="blue",
        **fields,
    )
    assert reply.startswith("Error"), reply
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(untitled_dashboard))])
        == before
    )


@pytest.mark.parametrize("object_type", ["image", "web"])
def test_object_without_url_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str], object_type: str
) -> None:
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    reply = _add_object(dashboard_workbook, run_tool, object_type=object_type)
    assert reply == f"Error: object_type '{object_type}' needs url."
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


def test_title_object_writes_layout_options_title(
    untitled_dashboard: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    reply = _add_object(
        untitled_dashboard, run_tool, object_type="title", text_content="Sales"
    )
    assert reply.startswith("✅"), reply
    db = _dashboard(untitled_dashboard)
    assert db[0].tag == "layout-options"
    runs = db.findall("layout-options/title/formatted-text/run")
    assert [r.text for r in runs] == ["Sales"]
    zone_types = [z.get("type-v2") for z in _zones(untitled_dashboard).iter("zone")]
    assert zone_types.count("title") == 1
    assert schema_errors(untitled_dashboard) == []


def test_title_object_on_titled_dashboard_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    reply = _add_object(
        dashboard_workbook, run_tool, object_type="title", text_content="Sales"
    )
    assert reply == (
        "Error: Dashboard 'D' already has a title; change its text with"
        " tableau_modify_dashboard."
    )
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


@pytest.mark.parametrize(
    ("container_type", "param"), [("horizontal", "horz"), ("vertical", "vert")]
)
def test_container_writes_flow_direction_param(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
    container_type: str,
    param: str,
) -> None:
    reply = run_tool(
        tableau_add_dashboard_container,
        AddDashboardContainerInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
        container_type=container_type,
    )
    assert reply.startswith("✅"), reply
    assert "child zones" not in reply
    zone = _zone_by_id(dashboard_workbook, _new_zone_id(reply))
    assert zone.get("type-v2") == "layout-flow"
    assert zone.get("param") == param
    assert zone.get("layoutDirection") is None
    assert schema_errors(dashboard_workbook) == []
