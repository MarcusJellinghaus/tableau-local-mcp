"""Dashboard title: the reply says whether the dashboard shows the title it sets."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_layout import (
    AddDashboardObjectInput,
    tableau_add_dashboard_object,
)
from tableau_local_mcp.tools.dashboard_tree import (
    BuildLayoutTreeInput,
    tableau_build_layout_tree,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    ModifyDashboardInput,
    tableau_create_dashboard,
    tableau_modify_dashboard,
)
from tableau_local_mcp.workbook_io import _check_path

NOTE = (
    "Title set, but not shown: the dashboard has no title zone. Add one with"
    ' tableau_add_dashboard_object (object_type "title") and give x/y/w/h where'
    " there is room."
)

Setup = Callable[[Path, Callable[..., str]], None]


def _dashboard(path: Path) -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    db = root.find("./dashboards/dashboard[@name='D']")
    assert db is not None
    return db


def _title_zone(path: Path) -> etree._Element:
    zones = _dashboard(path).find("zones")
    assert zones is not None
    return next(z for z in zones.iter("zone") if z.get("type-v2") == "title")


def _layout_title(path: Path) -> str:
    title = _dashboard(path).find("layout-options/title")
    assert title is not None
    return "".join(str(run.text) for run in title.iter("run"))


def _modify(path: Path, run_tool: Callable[..., str], **fields: str) -> str:
    return run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        **fields,
    )


def _new_dashboard(
    sheet_workbook: Callable[..., Path],
    run_tool: Callable[..., str],
    show_title: bool,
) -> Path:
    """A 26.3 workbook with Sheet 1 on dashboard "D" in the vertical layout."""
    path = sheet_workbook(["Amount"], ["Region"])
    reply = run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        worksheets=[{"worksheet_name": "Sheet 1"}],
        show_title=show_title,
    )
    assert reply.startswith("✅"), reply
    return path


def _build_vert_tree(path: Path, run_tool: Callable[..., str]) -> None:
    reply = run_tool(
        tableau_build_layout_tree,
        BuildLayoutTreeInput,
        filepath=str(path),
        dashboard_name="D",
        layout_tree={
            "type": "vert",
            "children": [{"type": "worksheet", "name": "Sheet 1"}],
        },
    )
    assert reply.startswith("Successfully built layout tree"), reply


def _remove_title_zone(path: Path, run_tool: Callable[..., str]) -> None:
    reply = _modify(path, run_tool, remove_zone_id=str(_title_zone(path).get("id")))
    assert reply.startswith("✅"), reply


def _remove_title_container(path: Path, run_tool: Callable[..., str]) -> None:
    container = _title_zone(path).getparent()
    assert container is not None
    reply = _modify(path, run_tool, remove_zone_id=str(container.get("id")))
    assert reply.startswith("✅"), reply


def _title_zone_on_phone_only(path: Path, run_tool: Callable[..., str]) -> None:
    del run_tool
    phone = _dashboard(path).find("devicelayouts/devicelayout")
    assert phone is not None
    zones = etree.SubElement(phone, "zones")
    etree.SubElement(
        zones,
        "zone",
        {
            "h": "8000",
            "id": "90",
            "type-v2": "title",
            "w": "100000",
            "x": "0",
            "y": "0",
        },
    )


@pytest.mark.parametrize("hidden", [False, True], ids=["shown", "hidden"])
def test_title_with_title_zone_reply_as_today(
    dashboard_workbook: Path, run_tool: Callable[..., str], hidden: bool
) -> None:
    if hidden:
        _title_zone(dashboard_workbook).set("hidden", "true")
    reply = _modify(dashboard_workbook, run_tool, title="Hello")
    assert "Title → 'Hello'" in reply, reply
    assert NOTE not in reply


@pytest.mark.parametrize(
    ("show_title", "setup"),
    [
        (False, None),
        (True, _build_vert_tree),
        (True, _remove_title_zone),
        (True, _remove_title_container),
        (False, _title_zone_on_phone_only),
    ],
    ids=[
        "show_title_false",
        "layout_tree",
        "title_zone_removed",
        "title_container_removed",
        "title_zone_on_phone_only",
    ],
)
def test_title_without_title_zone_has_note(
    sheet_workbook: Callable[..., Path],
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
    show_title: bool,
    setup: Setup | None,
) -> None:
    path = _new_dashboard(sheet_workbook, run_tool, show_title)
    if setup is not None:
        setup(path, run_tool)
    reply = _modify(path, run_tool, title="Hello")
    assert reply.startswith("✅"), reply
    assert NOTE in reply
    assert "Title → " not in reply
    assert _layout_title(path) == "Hello"
    assert schema_errors(path) == []


def test_remove_title_zone_and_set_title_in_one_call(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    zone_id = str(_title_zone(dashboard_workbook).get("id"))
    reply = _modify(dashboard_workbook, run_tool, remove_zone_id=zone_id, title="Hello")
    assert f"Removed zone {zone_id}" in reply, reply
    assert NOTE in reply


def test_empty_title_without_title_zone_has_no_note(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = _new_dashboard(sheet_workbook, run_tool, show_title=False)
    reply = _modify(path, run_tool, title="")
    assert "Title → ''" in reply, reply
    assert NOTE not in reply


def _title_runs(path: Path) -> list[etree._Element]:
    return _dashboard(path).findall("layout-options/title/formatted-text/run")


def _add_title_object(
    path: Path, run_tool: Callable[..., str], **fields: str | None
) -> str:
    reply = run_tool(
        tableau_add_dashboard_object,
        AddDashboardObjectInput,
        filepath=str(path),
        dashboard_name="D",
        object_type="title",
        **fields,
    )
    assert reply.startswith("✅"), reply
    return reply


def test_title_object_keeps_existing_text_and_format(
    sheet_workbook: Callable[..., Path],
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    path = _new_dashboard(sheet_workbook, run_tool, show_title=False)
    _modify(path, run_tool, title="<b>Hello</b>")
    _add_title_object(path, run_tool, font_size="20", font_color="#FF0000")
    runs = _title_runs(path)
    assert [r.text for r in runs] == ["Hello"]
    assert runs[0].get("bold") == "true"
    assert runs[0].get("fontsize") == "20"
    assert runs[0].get("fontcolor") == "#FF0000"
    assert _title_zone(path) is not None
    reply = _modify(path, run_tool, title="Hello")
    assert NOTE not in reply, reply
    assert schema_errors(path) == []


def test_title_object_with_empty_text_keeps_existing_text(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = _new_dashboard(sheet_workbook, run_tool, show_title=False)
    _modify(path, run_tool, title="<b>Hello</b>")
    before = [dict(r.attrib) for r in _title_runs(path)]
    _add_title_object(path, run_tool, text_content="")
    runs = _title_runs(path)
    assert [r.text for r in runs] == ["Hello"]
    assert [dict(r.attrib) for r in runs] == before


def test_title_object_without_any_title_uses_dashboard_name(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = _new_dashboard(sheet_workbook, run_tool, show_title=False)
    _add_title_object(path, run_tool)
    assert [r.text for r in _title_runs(path)] == ["D"]


def test_title_object_with_text_replaces_title(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = _new_dashboard(sheet_workbook, run_tool, show_title=False)
    _modify(path, run_tool, title="Hello")
    _add_title_object(path, run_tool, text_content="New")
    assert [r.text for r in _title_runs(path)] == ["New"]
