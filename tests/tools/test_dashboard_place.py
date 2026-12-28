"""Tests for the input models and placement of the dashboard add tools."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ValidationError

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_objects import (
    AddDashboardContainerInput,
    AddDashboardFilterInput,
    AddDashboardObjectInput,
    tableau_add_dashboard_container,
    tableau_add_dashboard_filter,
    tableau_add_dashboard_object,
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
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]

_NO_LONGER_EVEN = "is no longer even"


@pytest.mark.parametrize(
    ("model", "fields"),
    [
        (
            AddDashboardObjectInput,
            {"filepath": "a.twb", "dashboard_name": "D", "object_type": "blank"},
        ),
        (
            AddDashboardFilterInput,
            {
                "filepath": "a.twb",
                "dashboard_name": "D",
                "worksheet_name": "S",
                "field_name": "Region",
            },
        ),
        (
            AddDashboardContainerInput,
            {"filepath": "a.twb", "dashboard_name": "D", "container_type": "vertical"},
        ),
    ],
)
def test_add_models_reject_unknown_keys(
    model: type[BaseModel], fields: dict[str, Any]
) -> None:
    """A mistyped key fails validation instead of being ignored."""
    model.model_validate(fields)
    with pytest.raises(ValidationError, match="unknown_key"):
        model.model_validate({**fields, "unknown_key": 1})


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _board(path: Path) -> etree._Element:
    db = _root(path).find("./dashboards/dashboard[@name='C']")
    assert db is not None
    return db


def _flow(path: Path) -> etree._Element:
    """The row or column create_dashboard puts the two charts in."""
    zones = _board(path).find("zones")
    assert zones is not None
    return next(z for z in zones.iter("zone") if z.get("param") in ("horz", "vert"))


def _zone(path: Path, zone_id: str) -> etree._Element:
    zone = _board(path).find(f"zones//zone[@id='{zone_id}']")
    assert zone is not None
    return zone


def _sizing(zone: etree._Element) -> tuple[str | None, str | None]:
    return zone.get("is-fixed"), zone.get("fixed-size")


def _add(run_tool: RunTool, path: Path, **fields: Any) -> str:
    return run_tool(
        tableau_add_dashboard_object,
        AddDashboardObjectInput,
        filepath=str(path),
        dashboard_name="C",
        **fields,
    )


def _add_filter(run_tool: RunTool, path: Path, **fields: Any) -> str:
    """Add a Region filter to Sheet 1, then its filter card to dashboard "C"."""
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        filter_type="categorical",
        mode="all",
    )
    return run_tool(
        tableau_add_dashboard_filter,
        AddDashboardFilterInput,
        filepath=str(path),
        dashboard_name="C",
        worksheet_name="Sheet 1",
        field_name="Region",
        **fields,
    )


def _add_container(run_tool: RunTool, path: Path, **fields: Any) -> str:
    return run_tool(
        tableau_add_dashboard_container,
        AddDashboardContainerInput,
        filepath=str(path),
        dashboard_name="C",
        container_type="vertical",
        **fields,
    )


@pytest.fixture
def two_charts(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> Callable[[str], Path]:
    """Factory: dashboard "C" with Sheet 1 and Sheet 2 in a row or column."""

    def _make(layout: str) -> Path:
        path = sheet_workbook(["Amount"], ["Region"])
        run_tool(
            tableau_create_worksheet,
            CreateWorksheetInput,
            filepath=str(path),
            worksheet_name="Sheet 2",
            rows=["Amount"],
            cols=["Region"],
        )
        run_tool(
            tableau_create_dashboard,
            CreateDashboardInput,
            filepath=str(path),
            dashboard_name="C",
            worksheets=[{"worksheet_name": "Sheet 1"}, {"worksheet_name": "Sheet 2"}],
            layout=layout,
            show_title=False,
        )
        return path

    return _make


def _full_column(path: Path) -> etree._Element:
    """Fix Sheet 1 at the whole 900 px of the column; Sheet 2 stays free."""
    flow = _flow(path)
    flow.attrib.pop("layout-strategy-id", "")
    one = flow.findall("zone")[0]
    one.set("is-fixed", "true")
    one.set("fixed-size", "900")
    return flow


def _empty_column(path: Path, run_tool: RunTool) -> str:
    reply = _add_container(run_tool, path)
    zones = _board(path).find("zones")
    assert zones is not None
    new_id = zones.findall("zone")[-1].get("id", "")
    assert f"zone {new_id} " in reply
    return new_id


@pytest.mark.parametrize(
    ("layout", "direction"), [("vertical", "vert"), ("horizontal", "horz")]
)
def test_object_goes_to_the_end_of_a_container(
    two_charts: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    layout: str,
    direction: str,
) -> None:
    path = two_charts(layout)
    flow = _flow(path)
    assert flow.get("param") == direction
    reply = _add(run_tool, path, object_type="blank", parent_zone_id=flow.get("id"))
    flow = _flow(path)
    children = flow.findall("zone")
    last = children[-1]
    assert [z.get("name") for z in children[:2]] == ["Sheet 1", "Sheet 2"]
    assert last.get("type-v2") == "empty"
    assert reply.startswith(f"Added blank zone {last.get('id')} to 'C'.")
    assert flow.get("layout-strategy-id") == "distribute-evenly"
    assert [_sizing(z) for z in children] == [(None, None)] * 3
    assert "no effect" not in reply
    assert schema_errors(path) == []


def test_title_added_to_a_column_lands_at_the_bottom(
    two_charts: Callable[[str], Path], run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = two_charts("vertical")
    flow_id = _flow(path).get("id")
    reply = _add(run_tool, path, object_type="title", parent_zone_id=flow_id)
    flow = _flow(path)
    one, two, title = flow.findall("zone")
    assert title.get("type-v2") == "title"
    assert _sizing(title) == (None, None)
    assert _sizing(one) == ("true", "450")
    assert _sizing(two) == (None, None)
    assert flow.get("layout-strategy-id") is None
    assert f"Container {flow_id} is no longer even" in reply
    assert "Fit on this dashboard: 'Sheet 2'" in reply
    assert schema_errors(path) == []


def test_given_height_in_a_column_fixes_the_zone(
    two_charts: Callable[[str], Path], run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = two_charts("vertical")
    flow_id = _flow(path).get("id")
    reply = _add(run_tool, path, object_type="blank", parent_zone_id=flow_id, h=20000)
    flow = _flow(path)
    one, two, blank = flow.findall("zone")
    assert _sizing(blank) == ("true", "180")
    assert _sizing(one) == ("true", "360")
    assert _sizing(two) == (None, None)
    assert flow.get("layout-strategy-id") is None
    assert _NO_LONGER_EVEN not in reply
    assert "Fit on this dashboard: 'Sheet 2'" in reply
    assert schema_errors(path) == []


def test_values_across_a_column_have_no_effect(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    flow_id = _flow(path).get("id")
    reply = _add(
        run_tool,
        path,
        object_type="blank",
        parent_zone_id=flow_id,
        x=10,
        y=20,
        w=5000,
    )
    blank = _flow(path).findall("zone")[-1]
    assert "x, y and w have no effect in a vert container." in reply
    assert _sizing(blank) == (None, None)
    assert _flow(path).get("layout-strategy-id") == "distribute-evenly"


def _unknown(path: Path) -> tuple[str, str]:
    del path
    return "999", "Zone '999' not found on 'C'."


def _worksheet(path: Path) -> tuple[str, str]:
    zone = _flow(path).findall("zone")[0]
    zone_id = zone.get("id", "")
    return zone_id, f"Zone {zone_id} is a worksheet, not a horz or vert container."


def _device_only(path: Path) -> tuple[str, str]:
    db = _board(path)
    devices = db.find("devicelayouts")
    if devices is None:
        devices = etree.SubElement(db, "devicelayouts")
    layout = etree.SubElement(devices, "devicelayout", name="Tablet")
    etree.SubElement(
        etree.SubElement(layout, "zones"),
        "zone",
        {"id": "777", "type-v2": "layout-flow", "param": "vert"},
    )
    return "777", "Zone 777 is only in a device layout"


def _pixels(path: Path) -> tuple[str, str]:
    zones = _board(path).find("zones")
    assert zones is not None
    zones.set("is-pixels", "true")
    zone_id = _flow(path).get("id", "")
    return zone_id, f"Zone {zone_id} lies in a layout with pixel positions"


@pytest.mark.parametrize(
    "setup",
    [_unknown, _worksheet, _device_only, _pixels],
    ids=["unknown", "worksheet", "device_only", "pixels"],
)
def test_invalid_parent_is_refused(
    two_charts: Callable[[str], Path],
    run_tool: RunTool,
    setup: Callable[[Path], tuple[str, str]],
) -> None:
    path = two_charts("vertical")
    parent_id, message = setup(path)
    before = etree.tostring(_root(path))
    with pytest.raises(ToolFailure, match=message):
        _add(run_tool, path, object_type="blank", parent_zone_id=parent_id)
    assert etree.tostring(_root(path)) == before


def test_a_container_that_is_not_a_row_or_column_is_refused(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    outer = _flow(path).getparent()
    assert outer is not None and outer.tag == "zone"
    with pytest.raises(ToolFailure, match="not a horz or vert container"):
        _add(run_tool, path, object_type="blank", parent_zone_id=outer.get("id"))


def test_hidden_container_is_accepted_and_noted(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    flow = _flow(path)
    flow.set("hidden", "true")
    flow_id = flow.get("id")
    reply = _add(run_tool, path, object_type="blank", parent_zone_id=flow_id)
    assert f"Container {flow_id} is hidden." in reply
    assert _flow(path).findall("zone")[-1].get("type-v2") == "empty"


def test_full_container_is_refused_on_a_fixed_size_dashboard(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    flow_id = _full_column(path).get("id")
    before = etree.tostring(_root(path))
    with pytest.raises(
        ToolFailure,
        match=f"Container {flow_id} has no room left for the new zone; make a child"
        " smaller with tableau_set_dashboard_layout.",
    ):
        _add(run_tool, path, object_type="blank", parent_zone_id=flow_id)
    assert etree.tostring(_root(path)) == before


def test_full_container_is_noted_on_an_automatic_dashboard(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    flow_id = _full_column(path).get("id")
    size = _board(path).find("size")
    assert size is not None
    size.attrib.clear()
    size.set("sizing-mode", "automatic")
    reply = _add(run_tool, path, object_type="blank", parent_zone_id=flow_id)
    blank = _flow(path).findall("zone")[-1]
    assert _sizing(blank) == ("true", "1")
    assert "fill all 900 px" in reply
    assert f"Zone {blank.get('id')} gets 1 px" in reply


def test_text_without_a_size_in_a_full_column_is_added_with_a_note(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    flow_id = _full_column(path).get("id")
    reply = _add(
        run_tool, path, object_type="text", text_content="Hi", parent_zone_id=flow_id
    )
    text = _flow(path).findall("zone")[-1]
    assert text.get("type-v2") == "text"
    assert _sizing(text) == (None, None)
    assert "fill all 900 px" in reply


def test_text_in_an_empty_column_gives_no_even_note(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    column_id = _empty_column(path, run_tool)
    reply = _add(
        run_tool, path, object_type="text", text_content="Hi", parent_zone_id=column_id
    )
    column = _zone(path, column_id)
    assert [z.get("type-v2") for z in column.findall("zone")] == ["text"]
    assert column.get("layout-strategy-id") is None
    assert _NO_LONGER_EVEN not in reply


def test_blank_in_a_column_of_texts_gives_no_even_note(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    column_id = _empty_column(path, run_tool)
    for text in ("One", "Two"):
        _add(
            run_tool,
            path,
            object_type="text",
            text_content=text,
            parent_zone_id=column_id,
        )
    reply = _add(run_tool, path, object_type="blank", parent_zone_id=column_id)
    column = _zone(path, column_id)
    assert [z.get("type-v2") for z in column.findall("zone")] == [
        "text",
        "text",
        "empty",
    ]
    assert column.get("layout-strategy-id") is None
    assert _NO_LONGER_EVEN not in reply


@pytest.mark.parametrize(
    ("layout", "direction"), [("vertical", "vert"), ("horizontal", "horz")]
)
@pytest.mark.parametrize(
    ("add", "kind", "type_v2"),
    [(_add_filter, "filter", "filter"), (_add_container, "container", "layout-flow")],
    ids=["filter", "container"],
)
def test_filter_and_container_go_to_the_end_of_a_container(
    two_charts: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    add: Callable[..., str],
    kind: str,
    type_v2: str,
    layout: str,
    direction: str,
) -> None:
    path = two_charts(layout)
    flow_id = _flow(path).get("id")
    reply = add(run_tool, path, parent_zone_id=flow_id)
    flow = _flow(path)
    assert flow.get("id") == flow_id
    one, two, new = flow.findall("zone")
    assert [one.get("name"), two.get("name")] == ["Sheet 1", "Sheet 2"]
    assert new.get("type-v2") == type_v2
    assert reply.startswith(f"Added {kind} zone {new.get('id')} to 'C'.")
    assert _sizing(new) == (None, None)
    if kind == "filter" and direction == "vert":
        # A filter card keeps its own height in a column
        assert _sizing(one) == ("true", "450")
        assert flow.get("layout-strategy-id") is None
    else:
        assert _sizing(one) == (None, None)
        assert flow.get("layout-strategy-id") == "distribute-evenly"
    assert _sizing(two) == (None, None)
    assert schema_errors(path) == []


def test_position_given_to_a_filter_in_a_column_has_no_effect(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    flow_id = _flow(path).get("id")
    reply = _add_filter(run_tool, path, parent_zone_id=flow_id, x=10, y=20)
    card = _flow(path).findall("zone")[-1]
    assert card.get("type-v2") == "filter"
    assert _sizing(card) == (None, None)
    assert "x and y have no effect in a vert container." in reply


def _assert_no_longer_even(path: Path, flow_id: str | None, reply: str) -> None:
    """The first chart is fixed at its share, the last chart fills the rest."""
    flow = _flow(path)
    one, two, new = flow.findall("zone")
    assert flow.get("layout-strategy-id") is None
    assert _sizing(one) == ("true", "450")
    assert _sizing(two) == (None, None)
    assert _sizing(new) == (None, None)
    assert f"Container {flow_id} {_NO_LONGER_EVEN}" in reply


def test_text_in_an_even_column_makes_it_uneven(
    two_charts: Callable[[str], Path], run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = two_charts("vertical")
    flow_id = _flow(path).get("id")
    assert _flow(path).get("layout-strategy-id") == "distribute-evenly"
    reply = _add(
        run_tool, path, object_type="text", text_content="Hi", parent_zone_id=flow_id
    )
    assert _flow(path).findall("zone")[-1].get("type-v2") == "text"
    _assert_no_longer_even(path, flow_id, reply)
    assert schema_errors(path) == []


def test_filter_in_a_column_without_sizes_makes_it_uneven(
    two_charts: Callable[[str], Path], run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = two_charts("vertical")
    flow = _flow(path)
    del flow.attrib["layout-strategy-id"]
    flow_id = flow.get("id")
    count = len(list(_board(path).iter("zone")))
    reply = _add_filter(run_tool, path, parent_zone_id=flow_id)
    assert len(list(_board(path).iter("zone"))) == count + 1
    assert _flow(path).findall("zone")[-1].get("type-v2") == "filter"
    _assert_no_longer_even(path, flow_id, reply)
    assert schema_errors(path) == []


def _on_top(zone_id: str | None) -> str:
    return f"Zone {zone_id} lies on top of the layout and may cover other zones."


def _last_own_zone(path: Path) -> etree._Element:
    zones = _board(path).find("zones")
    assert zones is not None
    return zones.findall("zone")[-1]


def test_zone_without_a_parent_is_noted_on_top_of_the_layout(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    reply = _add(run_tool, path, object_type="blank")
    assert reply.endswith(_on_top(_last_own_zone(path).get("id")))


def _bare_board(
    sheet_workbook: Callable[..., Path], run_tool: RunTool, keep_root: bool
) -> Path:
    """Dashboard "C" with only its bare root container, or with no zone at all."""
    path = sheet_workbook(["Amount"], ["Region"])
    run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="C",
        show_title=False,
    )
    zones = _board(path).find("zones")
    assert zones is not None
    assert [z.get("type-v2") for z in zones.iter("zone")] == ["layout-basic"]
    if not keep_root:
        zones.remove(zones[0])
    return path


@pytest.mark.parametrize("keep_root", [True, False], ids=["bare_root", "no_zones"])
def test_on_top_note_counts_the_bare_root_container(
    sheet_workbook: Callable[..., Path], run_tool: RunTool, keep_root: bool
) -> None:
    path = _bare_board(sheet_workbook, run_tool, keep_root)
    reply = _add(run_tool, path, object_type="blank")
    if keep_root:
        assert reply.endswith(_on_top(_last_own_zone(path).get("id")))
    else:
        assert "lies on top" not in reply


def test_zone_in_a_parent_gets_no_on_top_note(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    reply = _add(
        run_tool, path, object_type="blank", parent_zone_id=_flow(path).get("id")
    )
    assert "lies on top" not in reply


def test_modify_dashboard_add_worksheet_is_noted_on_top(
    two_charts: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = two_charts("vertical")
    reply = run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="C",
        add_worksheet="Sheet 1",
    )
    zone = _last_own_zone(path)
    assert zone.get("name") == "Sheet 1"
    assert reply == (
        f"Modified dashboard 'C'. Added zone {zone.get('id')}. "
        + _on_top(zone.get("id"))
    )
