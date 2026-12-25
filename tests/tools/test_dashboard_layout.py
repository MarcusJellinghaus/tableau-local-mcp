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
    db = state._workbook_cache[str(path)].getroot().find("./dashboards/dashboard")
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
    before = etree.tostring(state._workbook_cache[str(dashboard_workbook)])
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
    assert etree.tostring(state._workbook_cache[str(dashboard_workbook)]) == before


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
    before = etree.tostring(state._workbook_cache[str(dashboard_workbook)])
    reply = _set_size(dashboard_workbook, run_tool, size_type="fixed", width=800)
    assert reply == (
        "Error: The dashboard has no fixed size to keep; give both width and height."
    )
    assert etree.tostring(state._workbook_cache[str(dashboard_workbook)]) == before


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
    before = etree.tostring(state._workbook_cache[str(dashboard_workbook)])
    reply = run_tool(
        tableau_set_dashboard_layout,
        SetDashboardLayoutInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
        x=500,
        **selector,
    )
    assert reply == "Error: Give either zone_id or zone_name."
    assert etree.tostring(state._workbook_cache[str(dashboard_workbook)]) == before


def test_range_size_without_bounds_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = etree.tostring(state._workbook_cache[str(dashboard_workbook)])
    reply = _set_size(dashboard_workbook, run_tool, size_type="range")
    assert reply == (
        "Error: range needs at least one of min_width, max_width, min_height,"
        " max_height."
    )
    assert etree.tostring(state._workbook_cache[str(dashboard_workbook)]) == before


def test_range_size_min_above_max_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = etree.tostring(state._workbook_cache[str(dashboard_workbook)])
    reply = _set_size(
        dashboard_workbook, run_tool, size_type="range", min_width=1200, max_width=800
    )
    assert reply == "Error: minwidth must not exceed maxwidth."
    assert etree.tostring(state._workbook_cache[str(dashboard_workbook)]) == before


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
    [{"font_size": "12pt"}, {"font_color": "red"}],
    ids=["font_size_with_unit", "named_color"],
)
def test_text_invalid_font_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str], fields: dict[str, str]
) -> None:
    before = etree.tostring(state._workbook_cache[str(dashboard_workbook)])
    reply = _add_text(dashboard_workbook, run_tool, text_content="Hi", **fields)
    assert reply.startswith("Error"), reply
    assert etree.tostring(state._workbook_cache[str(dashboard_workbook)]) == before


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
