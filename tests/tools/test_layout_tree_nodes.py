"""tableau_modify_dashboard_layout: the title and parameter nodes, the lost-title warning."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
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
    ModifyDashboardInput,
    tableau_create_dashboard,
    tableau_modify_dashboard,
)
from tableau_local_mcp.tools.parameters import AddParameterInput, tableau_add_parameter
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]

_LOST_TITLE = (
    "The old layout had a title; the new one has none, so the title isn't shown."
    " Add a {'type': 'title'} node to show it."
)
_SHEET = {"type": "worksheet", "worksheet_name": "Sheet 1"}
_TITLE = {"type": "title"}


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _board(path: Path) -> etree._Element:
    db = _root(path).find("./dashboards/dashboard[@name='D']")
    assert db is not None
    return db


def _title_zones(path: Path) -> list[etree._Element]:
    return list(_board(path).iterfind("zones//zone[@type-v2='title']"))


def _layout_options(path: Path) -> bytes:
    options = _board(path).find("layout-options")
    assert options is not None
    return etree.tostring(options)


def _clean(path: Path, schema_errors: SchemaErrors) -> None:
    assert schema_errors(path) == []
    assert problems(check_root(_root(path))) == []


def _dashboard(
    sheet_workbook: Callable[..., Path], run_tool: RunTool, show_title: bool
) -> Path:
    """A workbook with Sheet 1 on dashboard "D" in the vertical layout."""
    path = sheet_workbook(["Amount"], ["Region"])
    run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        worksheets=[{"worksheet_name": "Sheet 1"}],
        show_title=show_title,
    )
    return path


def _build(run_tool: RunTool, path: Path, tree: dict[str, Any]) -> str:
    return run_tool(
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=str(path),
        dashboard_name="D",
        layout=tree,
    )


def test_title_node_adds_one_title_zone_where_it_was_placed(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        title="<b>Hello</b>",
    )
    before = _layout_options(path)

    _build(run_tool, path, {"type": "vertical_container", "children": [_SHEET, _TITLE]})

    [zone] = _title_zones(path)
    column = zone.getparent()
    assert column is not None
    assert column.get("param") == "vert"
    assert list(column).index(zone) == 1
    assert zone.get("is-fixed") is None
    assert _layout_options(path) == before
    _clean(path, schema_errors)


def test_title_node_without_stored_title_writes_no_layout_title(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    assert _board(path).find("layout-options/title") is None

    _build(run_tool, path, {"type": "vertical_container", "children": [_TITLE, _SHEET]})

    assert len(_title_zones(path)) == 1
    assert _board(path).find("layout-options/title") is None
    _clean(path, schema_errors)


def test_two_title_nodes_are_refused(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=True)
    before = etree.tostring(_root(path))

    with pytest.raises(
        ToolFailure, match=r"^A layout tree takes at most one title node\.$"
    ):
        _build(
            run_tool,
            path,
            {"type": "vertical_container", "children": [_TITLE, _SHEET, _TITLE]},
        )

    assert etree.tostring(_root(path)) == before


def test_title_node_with_an_extra_key_is_refused(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    with pytest.raises(ToolFailure, match="Unknown key 'text' in a title node"):
        _build(
            run_tool,
            path,
            {
                "type": "vertical_container",
                "children": [{"type": "title", "text": "Hi"}, _SHEET],
            },
        )


def test_rebuild_without_title_node_warns_when_the_old_layout_had_one(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=True)
    assert _title_zones(path)

    reply = _build(run_tool, path, {"type": "vertical_container", "children": [_SHEET]})

    assert reply.endswith(_LOST_TITLE), reply
    assert not _title_zones(path)


def test_rebuild_with_title_node_has_no_warning(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=True)
    reply = _build(
        run_tool, path, {"type": "vertical_container", "children": [_TITLE, _SHEET]}
    )
    assert _LOST_TITLE not in reply
    assert len(_title_zones(path)) == 1


def test_rebuild_of_a_dashboard_without_title_zone_has_no_warning(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    assert not _title_zones(path)
    reply = _build(run_tool, path, {"type": "vertical_container", "children": [_SHEET]})
    assert _LOST_TITLE not in reply


def _with_parameter(path: Path, run_tool: RunTool) -> str:
    """Add the parameter "Threshold" and return the param a control of it writes."""
    run_tool(
        tableau_add_parameter,
        AddParameterInput,
        filepath=str(path),
        param_name="Threshold",
        datatype="integer",
        current_value="5",
    )
    col = _root(path).find(
        ".//datasource[@name='Parameters']/column[@caption='Threshold']"
    )
    assert col is not None
    return f"[Parameters].{col.get('name')}"


def _controls(path: Path) -> list[etree._Element]:
    return list(_board(path).iterfind("zones//zone[@type-v2='paramctrl']"))


def test_parameter_node_by_caption_writes_a_minimal_control(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    param = _with_parameter(path, run_tool)

    _build(
        run_tool,
        path,
        {
            "type": "vertical_container",
            "children": [{"type": "parameter", "parameter_name": "threshold"}],
        },
    )

    [zone] = _controls(path)
    assert sorted(zone.attrib) == ["h", "id", "param", "type-v2", "w", "x", "y"]
    assert zone.get("param") == param
    assert len(zone) == 0
    _clean(path, schema_errors)


def test_parameter_node_in_a_column_keeps_its_height_and_the_chart_fills_the_rest(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    _with_parameter(path, run_tool)

    _build(
        run_tool,
        path,
        {
            "type": "vertical_container",
            "children": [{"type": "parameter", "parameter_name": "Threshold"}, _SHEET],
        },
    )

    [control] = _controls(path)
    column = control.getparent()
    assert column is not None
    _, chart = column.findall("zone")
    assert chart.get("name") == "Sheet 1"
    assert (control.get("is-fixed"), control.get("fixed-size")) == (None, None)
    assert (chart.get("is-fixed"), chart.get("fixed-size")) == (None, None)
    vp = _root(path).find(
        "./windows/window[@class='dashboard'][@name='D']"
        "/viewpoints/viewpoint[@name='Sheet 1']/zoom"
    )
    assert vp is not None
    assert vp.get("type") == "fit-height"
    _clean(path, schema_errors)


def test_the_same_parameter_twice_gives_two_zones(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    param = _with_parameter(path, run_tool)
    node = {"type": "parameter", "parameter_name": "Threshold"}

    _build(
        run_tool,
        path,
        {"type": "horizontal_container", "children": [node, _SHEET, node]},
    )

    first, second = _controls(path)
    assert first.get("param") == second.get("param") == param
    assert first.get("id") != second.get("id")
    _clean(path, schema_errors)


@pytest.mark.parametrize(
    "node",
    [
        pytest.param({"type": "parameter"}, id="missing"),
        pytest.param({"type": "parameter", "parameter_name": 5}, id="number"),
        pytest.param({"type": "parameter", "parameter_name": ""}, id="empty"),
    ],
)
def test_parameter_node_without_a_name_is_refused(
    sheet_workbook: Callable[..., Path], run_tool: RunTool, node: dict[str, Any]
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    _with_parameter(path, run_tool)
    before = etree.tostring(_root(path))

    with pytest.raises(
        ToolFailure, match=r"^A parameter node needs 'parameter_name'\.$"
    ):
        _build(
            run_tool, path, {"type": "vertical_container", "children": [node, _SHEET]}
        )

    assert etree.tostring(_root(path)) == before


def test_unknown_parameter_is_refused_with_the_available_ones(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    _with_parameter(path, run_tool)
    before = etree.tostring(_root(path))

    with pytest.raises(
        ToolFailure, match=r"^Parameter 'Nope' not found\. Available: Threshold$"
    ):
        _build(
            run_tool,
            path,
            {
                "type": "vertical_container",
                "children": [{"type": "parameter", "parameter_name": "Nope"}],
            },
        )

    assert etree.tostring(_root(path)) == before


def test_parameter_node_in_a_workbook_without_parameters_is_refused(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = _dashboard(sheet_workbook, run_tool, show_title=False)
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure, match=r"^No parameters found in this workbook\.$"):
        _build(
            run_tool,
            path,
            {
                "type": "vertical_container",
                "children": [{"type": "parameter", "parameter_name": "Threshold"}],
            },
        )

    assert etree.tostring(_root(path)) == before
