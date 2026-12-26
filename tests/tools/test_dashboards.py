"""Dashboard tools: schema-valid placement of <dashboards>, removal and renaming."""

import asyncio
import re
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from llm_test_setups import SAMPLE
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    ListDashboardsInput,
    ModifyDashboardInput,
    RemoveDashboardInput,
    RenameDashboardInput,
    tableau_create_dashboard,
    tableau_list_dashboards,
    tableau_modify_dashboard,
    tableau_remove_dashboard,
    tableau_rename_dashboard,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook


def _create(path: Path, name: str) -> None:
    params = CreateDashboardInput.model_validate(
        {
            "filepath": str(path),
            "dashboard_name": name,
            "worksheets": [{"worksheet_name": "Sheet 1"}],
        }
    )
    asyncio.run(tableau_create_dashboard(params))


def _remove(path: Path, name: str) -> str:
    params = RemoveDashboardInput(filepath=str(path), dashboard_name=name)
    reply: str = asyncio.run(tableau_remove_dashboard(params))
    return reply


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 placed on two dashboards, A and B."""
    path = sheet_workbook(["Amount"], ["Region"])
    for name in ("A", "B"):
        _create(path, name)
    return path


def _rename(path: Path, old_name: str, new_name: str) -> str:
    params = RenameDashboardInput(
        filepath=str(path), old_name=old_name, new_name=new_name
    )
    reply: str = asyncio.run(tableau_rename_dashboard(params))
    return reply


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _names(path: Path) -> list[str | None]:
    return [db.get("name") for db in _root(path).findall(".//dashboard")]


def test_name_of_other_dashboard_is_refused(workbook: Path) -> None:
    before = etree.tostring(_root(workbook))
    with pytest.raises(ToolFailure, match="^A dashboard named 'B' already exists.$"):
        _rename(workbook, "A", "b")
    assert _names(workbook) == ["A", "B"]
    assert etree.tostring(_root(workbook)) == before


def test_own_name_is_allowed(workbook: Path) -> None:
    reply = _rename(workbook, "A", "A")
    assert reply == "No change: dashboard 'A' already has this name."
    assert _names(workbook) == ["A", "B"]


def test_new_dashboards_element_comes_before_windows(
    sheet_workbook: Callable[..., Path], schema_errors: Callable[[Path], list[str]]
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _create(path, "D")
    tags = [child.tag for child in _root(path)]
    assert tags[tags.index("dashboards") + 1] == "windows"
    assert schema_errors(path) == []


def test_removing_last_dashboard_removes_dashboards_element(
    sheet_workbook: Callable[..., Path], schema_errors: Callable[[Path], list[str]]
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _create(path, "D")
    assert _remove(path, "D").startswith("Removed dashboard")
    assert _root(path).find("dashboards") is None
    assert schema_errors(path) == []


def test_removing_one_of_two_dashboards_keeps_dashboards_element(
    workbook: Path,
) -> None:
    assert _remove(workbook, "A").startswith("Removed dashboard")
    assert _root(workbook).find("dashboards") is not None
    assert _names(workbook) == ["B"]


def _dashboard(path: Path) -> etree._Element:
    db = _root(path).find("./dashboards/dashboard")
    assert db is not None
    return db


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


def test_modify_add_worksheet_recreates_zones_in_schema_order(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    _remove_child(dashboard_workbook, "zones")
    reply = run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
        add_worksheet="Sheet 1",
    )
    assert reply.startswith("✅"), reply
    assert schema_errors(dashboard_workbook) == []


def test_modify_size_recreates_size_in_schema_order(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    _remove_child(dashboard_workbook, "size")
    reply = run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
        new_width=800,
        new_height=600,
    )
    assert reply.startswith("✅"), reply
    assert schema_errors(dashboard_workbook) == []
    tags = [child.tag for child in _dashboard(dashboard_workbook)]
    assert tags.index("size") < tags.index("datasources")


def test_modify_remove_zone_ignores_devicelayout_zones(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    _add_devicelayout_zone(
        dashboard_workbook, {"id": "99", "x": "0", "y": "0", "w": "10", "h": "10"}
    )
    with pytest.raises(ToolFailure, match="Zone '99' not found"):
        run_tool(
            tableau_modify_dashboard,
            ModifyDashboardInput,
            filepath=str(dashboard_workbook),
            dashboard_name="D",
            remove_zone_id="99",
        )
    ids = [
        z.get("id")
        for z in _dashboard(dashboard_workbook).iterfind("devicelayouts//zone")
    ]
    assert ids == ["99"]


def test_modify_remove_missing_zone_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = etree.tostring(_root(dashboard_workbook))
    with pytest.raises(
        ToolFailure, match=re.escape("Zone '999' not found in dashboard 'D'.")
    ):
        run_tool(
            tableau_modify_dashboard,
            ModifyDashboardInput,
            filepath=str(dashboard_workbook),
            dashboard_name="D",
            new_width=640,
            remove_zone_id="999",
        )
    assert etree.tostring(_root(dashboard_workbook)) == before


def test_modify_without_changes_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = etree.tostring(_root(dashboard_workbook))
    with pytest.raises(ToolFailure, match=r"^No changes specified\.$"):
        run_tool(
            tableau_modify_dashboard,
            ModifyDashboardInput,
            filepath=str(dashboard_workbook),
            dashboard_name="D",
        )
    assert etree.tostring(_root(dashboard_workbook)) == before


def _make_automatic(path: Path) -> None:
    size = _dashboard(path).find("size")
    assert size is not None
    size.attrib.clear()
    size.set("sizing-mode", "automatic")


def _modify_size(path: Path, run_tool: Callable[..., str], **fields: int) -> str:
    return run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        **fields,
    )


def test_modify_size_makes_automatic_dashboard_fixed(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    _make_automatic(dashboard_workbook)
    reply = _modify_size(dashboard_workbook, run_tool, new_width=800, new_height=600)
    assert reply.startswith("✅"), reply
    assert "Size → fixed 800×600px" in reply
    size = _dashboard(dashboard_workbook).find("size")
    assert size is not None
    assert {str(k): str(v) for k, v in size.attrib.items()} == {
        "sizing-mode": "fixed",
        "minwidth": "800",
        "maxwidth": "800",
        "minheight": "600",
        "maxheight": "600",
    }
    assert schema_errors(dashboard_workbook) == []


def test_modify_only_width_on_automatic_dashboard_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    _make_automatic(dashboard_workbook)
    before = etree.tostring(_root(dashboard_workbook))
    message = "The dashboard has no fixed size to keep; give both width and height."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _modify_size(dashboard_workbook, run_tool, new_width=800)
    assert etree.tostring(_root(dashboard_workbook)) == before


def test_modify_only_width_keeps_fixed_height(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    reply = _modify_size(dashboard_workbook, run_tool, new_width=800)
    assert reply.startswith("✅"), reply
    assert "Size → fixed 800×900px" in reply
    size = _dashboard(dashboard_workbook).find("size")
    assert size is not None
    assert size.get("minheight") == size.get("maxheight") == "900"
    assert size.get("sizing-mode") == "fixed"


def _create_with_layout(path: Path, layout: str, run_tool: Callable[..., str]) -> str:
    return run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        worksheets=[{"worksheet_name": "Sheet 1"}],
        layout=layout,
    )


def test_create_layout_is_case_insensitive(
    sheet_workbook: Callable[..., Path],
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _create_with_layout(path, "Vertical", run_tool)
    assert reply.startswith("✅"), reply
    assert "**Layout:** vertical" in reply
    assert _dashboard(path).find(".//zones//zone[@name='Sheet 1']") is not None
    assert schema_errors(path) == []


def test_create_unknown_layout_is_an_error(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    message = "layout must be 'vertical', 'horizontal' or 'custom'."
    with pytest.raises(ToolFailure, match=re.escape(message)):
        _create_with_layout(path, "diagonal", run_tool)
    assert _root(path).find(".//dashboard") is None


def test_create_on_18_1_sample_writes_no_tab_order_attribute(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    # Tableau refuses an 18.1 workbook whose <dashboard> carries
    # enable-sort-zone-taborder, although the 26.x schemas declare it.
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    manifest = (
        _parse_workbook(str(path)).getroot().find("document-format-change-manifest")
    )
    assert manifest is not None
    before = etree.tostring(manifest)
    reply = _create_with_layout(path, "vertical", run_tool)
    assert reply.startswith("✅"), reply
    dashboard = _root(path).find("./dashboards/dashboard[@name='D']")
    assert dashboard is not None
    assert dashboard.get("enable-sort-zone-taborder") is None
    after = _root(path).find("document-format-change-manifest")
    assert after is not None
    assert etree.tostring(after) == before


def test_list_dashboards_ignores_devicelayout_zones(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    def _list() -> str:
        return run_tool(
            tableau_list_dashboards,
            ListDashboardsInput,
            filepath=str(dashboard_workbook),
        )

    before = _list()
    _add_devicelayout_zone(
        dashboard_workbook,
        {"id": "99", "name": "Sheet 1", "x": "0", "y": "0", "w": "10", "h": "10"},
    )
    assert _list() == before


def _create_titled(path: Path, title: str, run_tool: Callable[..., str]) -> str:
    return run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        worksheets=[{"worksheet_name": "Sheet 1"}],
        title=title,
    )


def _modify_title(path: Path, title: str, run_tool: Callable[..., str]) -> str:
    return run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        title=title,
    )


def _title_texts(db: etree._Element) -> list[str]:
    return ["".join(str(s) for s in t.itertext()) for t in db.iter("title")]


def test_create_title_is_first_child_of_dashboard(
    sheet_workbook: Callable[..., Path],
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _create_titled(path, "T", run_tool)
    assert reply.startswith("✅"), reply
    db = _dashboard(path)
    assert db[0].tag == "layout-options"
    assert _title_texts(db) == ["T"]
    assert schema_errors(path) == []


def test_modify_title_replaces_layout_options_title(
    sheet_workbook: Callable[..., Path],
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    assert _create_titled(path, "Old", run_tool).startswith("✅")
    reply = _modify_title(path, "New", run_tool)
    assert reply.startswith("✅"), reply
    db = _dashboard(path)
    assert _title_texts(db) == ["New"]
    assert db.find("layout-options/title") is not None
    assert db.find("title") is None
    assert schema_errors(path) == []


def test_modify_title_removes_stray_title(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    stray = etree.SubElement(_dashboard(dashboard_workbook), "title")
    stray.text = "Stray"
    reply = _modify_title(dashboard_workbook, "New", run_tool)
    assert reply.startswith("✅"), reply
    db = _dashboard(dashboard_workbook)
    assert db.find("title") is None
    assert _title_texts(db) == ["New"]
    assert db[0].tag == "layout-options"
    assert schema_errors(dashboard_workbook) == []


def test_modify_add_worksheet_adds_viewpoint(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    created = run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(dashboard_workbook),
        worksheet_name="Sheet 2",
        rows=["Amount"],
        cols=["Region"],
    )
    assert "Created worksheet" in created, created
    reply = run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
        add_worksheet="Sheet 2",
    )
    assert reply.startswith("✅"), reply
    names = [
        vp.get("name")
        for vp in _root(dashboard_workbook).iterfind(
            "./windows/window[@class='dashboard'][@name='D']/viewpoints/viewpoint"
        )
    ]
    assert names == ["Sheet 1", "Sheet 2"]
    assert schema_errors(dashboard_workbook) == []
