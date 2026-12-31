"""tableau_add_dashboard_item and tableau_modify_dashboard_item.

Adding: each item type, its inputs, its default size and its place. Moving and resizing:
how the dashboard is found and which inputs are refused.

Each item type needs some inputs and allows a few more; every other input is refused,
and an input sent as null counts as left out. Without container_id the item lies on top
of the layout at its default size; with it the item goes last into that container.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import app, state
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    ModifyDashboardItemInput,
    tableau_add_dashboard_item,
    tableau_modify_dashboard_item,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_manage import (
    ModifyWorksheetInput,
    tableau_modify_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]
WriteTwb = Callable[[str], Path]

_URL = "https://example.com/a.png"


@pytest.fixture
def path(write_twb: WriteTwb) -> Path:
    """BASE_TWB: dashboard Dash with a column (id 3) of a title (4) and Sheet 1 (5)."""
    return write_twb(BASE_TWB)


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _xml(path: Path) -> bytes:
    return etree.tostring(_parse_workbook(str(path)))


def _add(run_tool: RunTool, path: Path, **fields: Any) -> str:
    fields.setdefault("dashboard_name", "Dash")
    return run_tool(
        tableau_add_dashboard_item, AddDashboardItemInput, filepath=str(path), **fields
    )


def _zone(path: Path, reply: str) -> etree._Element:
    """The zone whose id the reply names: ``Added <label> item <id> to ...``."""
    zone_id = reply.split(" item ")[1].split(" ")[0]
    zones = _root(path).find("./dashboards/dashboard[@name='Dash']/zones")
    assert zones is not None
    return next(z for z in zones.iter("zone") if z.get("id") == zone_id)


def _region_filter(path: Path, run_tool: RunTool) -> None:
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        filter_type="categorical",
        mode="all",
    )


def _no_title_zone(path: Path, run_tool: RunTool) -> None:
    del run_tool
    title = _parse_workbook(str(path)).getroot().find(".//zone[@id='4']")
    assert title is not None
    parent = title.getparent()
    assert parent is not None
    parent.remove(title)


def _nothing(path: Path, run_tool: RunTool) -> None:
    del path, run_tool


# item type: (its needed inputs, setup, label in the reply, attributes of the zone)
_TYPES: dict[str, tuple[dict[str, str], Any, str, dict[str, str]]] = {
    "worksheet": (
        {"worksheet_name": "sheet 2"},
        _nothing,
        "worksheet",
        {"name": "Sheet 2"},
    ),
    "text": ({"text": "Hi"}, _nothing, "text", {"type-v2": "text"}),
    "title": ({}, _no_title_zone, "title", {"type-v2": "title"}),
    "blank": ({}, _nothing, "blank", {"type-v2": "empty"}),
    "image": ({"url": _URL}, _nothing, "image", {"type-v2": "bitmap", "param": _URL}),
    "web": ({"url": _URL}, _nothing, "web page", {"type-v2": "web", "url": _URL}),
    "horizontal_container": (
        {},
        _nothing,
        "horizontal container",
        {"type-v2": "layout-flow", "param": "horz"},
    ),
    "vertical_container": (
        {},
        _nothing,
        "vertical container",
        {"type-v2": "layout-flow", "param": "vert"},
    ),
    "filter": (
        {"worksheet_name": "Sheet 1", "field_name": "Region"},
        _region_filter,
        "filter card",
        {"type-v2": "filter", "name": "Sheet 1"},
    ),
    "parameter": (
        {"parameter_name": "Threshold"},
        _nothing,
        "parameter control",
        {"type-v2": "paramctrl", "param": "[Parameters].[Parameter 1]"},
    ),
    "legend": (
        {"worksheet_name": "Sheet 1", "mark_property": "color"},
        _nothing,
        "color legend",
        {"type-v2": "color", "name": "Sheet 1"},
    ),
}

_SIZES = {
    "worksheet": ("100000", "50000"),
    "text": ("100000", "10000"),
    "title": ("100000", "10000"),
    "blank": ("100000", "10000"),
    "image": ("100000", "10000"),
    "web": ("100000", "10000"),
    "horizontal_container": ("80000", "80000"),
    "vertical_container": ("80000", "80000"),
    "filter": ("20000", "50000"),
    "parameter": ("20000", "50000"),
    "legend": ("20000", "50000"),
}


@pytest.mark.parametrize("item_type", list(_TYPES))
def test_each_type_with_its_inputs_at_its_default_size(
    path: Path, run_tool: RunTool, schema_errors: SchemaErrors, item_type: str
) -> None:
    fields, setup, label, attrs = _TYPES[item_type]
    setup(path, run_tool)

    reply = _add(run_tool, path, item_type=item_type.upper(), **fields)

    zone = _zone(path, reply)
    assert reply.startswith(f"Added {label} item {zone.get('id')} to 'Dash'."), reply
    for key, value in attrs.items():
        assert zone.get(key) == value, key
    assert (zone.get("x"), zone.get("y")) == ("0", "0")
    assert (zone.get("w"), zone.get("h")) == _SIZES[item_type]
    assert schema_errors(path) == []


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (
            {"item_type": "text", "text": "Hi", "url": _URL},
            "item_type 'text' takes no url; omit it.",
        ),
        (
            {"item_type": "image", "url": _URL, "text": "Hi"},
            "item_type 'image' takes no text; omit it.",
        ),
        (
            {
                "item_type": "filter",
                "worksheet_name": "Sheet 1",
                "field_name": "Region",
                "font_size": "12",
            },
            "item_type 'filter' takes no font_size; omit it.",
        ),
        (
            {"item_type": "blank", "text": "Hi"},
            "item_type 'blank' takes no text; omit it.",
        ),
        (
            {"item_type": "blank", "font_size": "12", "font_color": "#112233"},
            "item_type 'blank' takes no font_color and font_size; omit them.",
        ),
        (
            {"item_type": "web", "url": _URL, "font_color": "#112233"},
            "item_type 'web' takes no font_color; omit it.",
        ),
        (
            {"item_type": "title", "url": _URL},
            "item_type 'title' takes no url; omit it.",
        ),
        (
            {"item_type": "vertical_container", "background_color": "#112233"},
            "item_type 'vertical_container' takes no background_color; omit it.",
        ),
        (
            {"item_type": "worksheet", "worksheet_name": "Sheet 2", "field_name": "R"},
            "item_type 'worksheet' takes no field_name; omit it.",
        ),
        (
            {"item_type": "legend", "mark_property": "color"},
            "item_type 'legend' needs worksheet_name.",
        ),
        (
            {"item_type": "legend"},
            "item_type 'legend' needs mark_property and worksheet_name.",
        ),
        (
            {"item_type": "filter", "worksheet_name": "Sheet 1"},
            "item_type 'filter' needs field_name.",
        ),
        ({"item_type": "worksheet"}, "item_type 'worksheet' needs worksheet_name."),
        ({"item_type": "image"}, "item_type 'image' needs url."),
        ({"item_type": "image", "url": ""}, "item_type 'image' needs url."),
        ({"item_type": "text"}, "item_type 'text' needs text."),
        (
            {"item_type": "chart"},
            "Unknown item_type 'chart'. Use: worksheet, text, title, blank, image,"
            " web, horizontal_container, vertical_container, filter, parameter,"
            " legend",
        ),
    ],
)
def test_refused_combinations_change_nothing(
    path: Path, run_tool: RunTool, fields: dict[str, Any], message: str
) -> None:
    before = _xml(path)

    with pytest.raises(ToolFailure) as info:
        _add(run_tool, path, **fields)

    assert str(info.value) == message
    assert _xml(path) == before


def test_unknown_input_is_refused() -> None:
    with pytest.raises(ValidationError, match="parent_zone_id"):
        AddDashboardItemInput.model_validate(
            {
                "filepath": "a.twb",
                "dashboard_name": "Dash",
                "item_type": "blank",
                "parent_zone_id": "3",
            }
        )


def test_inputs_sent_as_null_count_as_left_out(path: Path, run_tool: RunTool) -> None:
    reply = _add(run_tool, path, item_type="text", text="Hi", url=None, w=None)

    zone = _zone(path, reply)
    assert zone.get("type-v2") == "text"
    assert (zone.get("w"), zone.get("h")) == ("100000", "10000")


def test_blank_with_null_text_is_added_without_text(
    path: Path, run_tool: RunTool
) -> None:
    reply = _add(run_tool, path, item_type="blank", text=None)

    zone = _zone(path, reply)
    assert zone.get("type-v2") == "empty"
    assert zone.find("formatted-text") is None


def test_dashboard_found_in_another_case(path: Path, run_tool: RunTool) -> None:
    reply = _add(run_tool, path, dashboard_name="DASH", item_type="blank")

    assert reply.startswith("Added blank item 6 to 'Dash'."), reply


def test_sheet_in_a_container_gets_a_viewpoint_and_keeps_its_hidden_title(
    path: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    run_tool(
        tableau_modify_worksheet,
        ModifyWorksheetInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        hide_title=True,
    )

    reply = _add(
        run_tool,
        path,
        item_type="worksheet",
        worksheet_name="Sheet 2",
        container_id="3",
    )

    zone = _zone(path, reply)
    column = zone.getparent()
    assert column is not None and column.get("id") == "3"
    assert column.findall("zone")[-1] is zone
    assert zone.get("name") == "Sheet 2"
    assert zone.get("show-title") == "false"
    viewpoints = _root(path).findall(
        "./windows/window[@class='dashboard'][@name='Dash']/viewpoints/viewpoint"
    )
    assert "Sheet 2" in [v.get("name") for v in viewpoints]
    assert "lies on top" not in reply
    assert schema_errors(path) == []


def test_w_given_in_a_row_fixes_the_item(
    path: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    row = _zone(path, _add(run_tool, path, item_type="horizontal_container"))

    reply = _add(
        run_tool, path, item_type="blank", container_id=row.get("id"), w=20000, h=5
    )

    blank = _zone(path, reply)
    parent = blank.getparent()
    assert parent is not None and parent.get("id") == row.get("id")
    assert blank.get("is-fixed") == "true"
    assert blank.get("fixed-size") is not None
    assert "h has no effect in a horz container." in reply
    assert schema_errors(path) == []


@pytest.mark.parametrize(
    ("fields", "setup"),
    [
        pytest.param(
            {"item_type": "legend", "mark_property": "color"}, "color", id="legend"
        ),
        pytest.param(
            {"item_type": "filter", "field_name": "Amount"}, "filter", id="filter"
        ),
    ],
)
def test_control_of_a_sheet_off_the_dashboard_is_refused(
    path: Path, run_tool: RunTool, fields: dict[str, str], setup: str
) -> None:
    if setup == "color":
        color = (
            _parse_workbook(str(path))
            .getroot()
            .find("./worksheets/worksheet[@name='Sheet 2']//pane/encodings")
        )
        assert color is not None
        etree.SubElement(color, "color", column="[federated.sales].[sum:Amount:qk]")
    else:
        run_tool(
            tableau_add_worksheet_filter,
            AddWorksheetFilterInput,
            filepath=str(path),
            worksheet_name="Sheet 2",
            field_name="Amount",
            filter_type="quantitative",
            mode="min",
            min_value="0",
        )
    before = _xml(path)

    with pytest.raises(
        ToolFailure,
        match=r"^Worksheet 'Sheet 2' isn't on 'Dash'; place it on the dashboard first\.$",
    ):
        _add(run_tool, path, worksheet_name="Sheet 2", **fields)
    assert _xml(path) == before


def test_missing_encoding_error_comes_before_the_off_board_error(
    path: Path, run_tool: RunTool
) -> None:
    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Sheet 2' has no color encoding\.$"
    ):
        _add(
            run_tool,
            path,
            item_type="legend",
            worksheet_name="Sheet 2",
            mark_property="color",
        )


def test_hidden_zone_of_the_sheet_counts_as_on_the_dashboard(
    path: Path, run_tool: RunTool
) -> None:
    sheet = _parse_workbook(str(path)).getroot().find(".//zone[@id='5']")
    assert sheet is not None
    sheet.set("hidden", "true")

    reply = _add(
        run_tool,
        path,
        item_type="legend",
        worksheet_name="Sheet 1",
        mark_property="color",
    )

    assert reply.startswith("Added color legend item 6 to 'Dash'."), reply


def test_labels_say_not_idempotent_and_not_destructive() -> None:
    """A second call adds a second item; nothing is removed."""
    tools = {tool.name: tool for tool in asyncio.run(app.mcp.list_tools())}
    labels = tools["tableau_add_dashboard_item"].annotations
    assert labels is not None
    assert (labels.idempotentHint, labels.destructiveHint) == (False, False)


def _modify(run_tool: RunTool, path: Path, **fields: Any) -> str:
    return run_tool(
        tableau_modify_dashboard_item,
        ModifyDashboardItemInput,
        filepath=str(path),
        **fields,
    )


def test_modify_finds_the_dashboard_in_another_case(
    path: Path, run_tool: RunTool
) -> None:
    reply = _modify(run_tool, path, dashboard_name="DASH", item_id="5", h=50000)

    assert reply.startswith("Changed item 5 on 'Dash'."), reply


def test_modify_on_a_missing_dashboard_lists_the_dashboards(
    path: Path, run_tool: RunTool
) -> None:
    before = _xml(path)

    with pytest.raises(
        ToolFailure, match=r"^Dashboard 'Nope' not found\. Available: Dash$"
    ):
        _modify(run_tool, path, dashboard_name="Nope", item_id="5", h=50000)
    assert _xml(path) == before


@pytest.mark.parametrize("name", ["zone_id", "zone_name"])
def test_modify_refuses_an_unknown_input(name: str) -> None:
    with pytest.raises(ValidationError, match=name):
        ModifyDashboardItemInput.model_validate(
            {"filepath": "a.twb", "dashboard_name": "Dash", name: "5"}
        )
