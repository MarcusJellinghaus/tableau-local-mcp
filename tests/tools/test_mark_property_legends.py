"""Removing or replacing a colour, size or shape encoding takes its legends along.

An old field reference loses its legends once no pane of the sheet has it on that
encoding any more: the sheet's legend zones on every dashboard, story and device
layout, and the legend card in the sheet's own window. Other sheets' legends, and
encodings without a legend (label, tooltip ...), stay as they are.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    add_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_layout import (
    ModifyDashboardLayoutInput,
    modify_dashboard_layout,
)
from tableau_local_mcp.tools.mark_properties import (
    AddMarkPropertyInput,
    ModifyLegendInput,
    RemoveMarkPropertyInput,
    add_mark_property,
    modify_legend,
    remove_mark_property,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]
WriteTwb = Callable[[str], Path]

_REGION = "[federated.sales].[none:Region:nk]"
_AMOUNT = "[federated.sales].[sum:Amount:qk]"
_COLOR = f"<color column='{_REGION}' />"


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _dashboard(path: Path) -> etree._Element:
    found = _root(path).find("./dashboards/dashboard[@name='Dash']")
    assert found is not None
    return found


def _legends(path: Path, legend_type: str = "color") -> list[tuple[str, str]]:
    """Return (sheet, param) of every legend zone of that type in the workbook."""
    return [
        (str(z.get("name")), str(z.get("param")))
        for z in _root(path).iter("zone")
        if z.get("type-v2") == legend_type
    ]


def _cards(path: Path, legend_type: str = "color") -> list[str]:
    """Return the param of every legend card of that type in Sheet 1's window."""
    win = _root(path).find("./windows/window[@class='worksheet'][@name='Sheet 1']")
    assert win is not None
    return [
        str(c.get("param")) for c in win.iter("card") if c.get("type") == legend_type
    ]


def _place(
    run_tool: RunTool, path: Path, legend_type: str = "color", sheet: str = "Sheet 1"
) -> None:
    run_tool(
        add_dashboard_item,
        AddDashboardItemInput,
        file_path=str(path),
        dashboard_name="Dash",
        item_type="legend",
        worksheet_name=sheet,
        mark_property=legend_type,
        container_id="3",
    )


def _encode(
    run_tool: RunTool, path: Path, encoding: str, field: str, sheet: str = "Sheet 1"
) -> str:
    return run_tool(
        add_mark_property,
        AddMarkPropertyInput,
        file_path=str(path),
        worksheet_name=sheet,
        mark_property=encoding,
        field_name=field,
    )


def _remove(run_tool: RunTool, path: Path, encoding: str = "color") -> str:
    return run_tool(
        remove_mark_property,
        RemoveMarkPropertyInput,
        file_path=str(path),
        worksheet_name="Sheet 1",
        mark_property=encoding,
    )


def _show_card(run_tool: RunTool, path: Path, legend_type: str = "color") -> None:
    run_tool(
        modify_legend,
        ModifyLegendInput,
        file_path=str(path),
        worksheet_name="Sheet 1",
        mark_property=legend_type,
    )


def _zone(parent: etree._Element, column: str, legend_type: str = "color") -> None:
    """Add a legend zone of Sheet 1 for ``column`` to ``parent``."""
    etree.SubElement(
        parent,
        "zone",
        {
            "h": "10000",
            "id": "90",
            "name": "Sheet 1",
            "pane-specification-id": "0",
            "param": column,
            "type-v2": legend_type,
            "w": "20000",
            "x": "0",
            "y": "0",
        },
    )


def _story(path: Path) -> etree._Element:
    """Add a story to the workbook and return its ``<zones>``."""
    dashboards = _root(path).find("./dashboards")
    assert dashboards is not None
    board = etree.SubElement(dashboards, "dashboard", name="Story")
    board.set("type-v2", "storyboard")
    return etree.SubElement(board, "zones")


def _phone(path: Path) -> etree._Element:
    layout = _dashboard(path).find("devicelayouts/devicelayout")
    assert layout is not None
    return etree.SubElement(layout, "zones")


def test_removed_color_takes_its_legends_from_every_board_and_the_sheet(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _place(run_tool, path)
    _show_card(run_tool, path)
    _zone(_story(path), _REGION)
    _zone(_phone(path), _REGION)
    assert len(_legends(path)) == 3

    reply = _remove(run_tool, path)

    assert _legends(path) == []
    assert _cards(path) == []
    assert reply == (
        "Removed color from 'Sheet 1'. "
        "Also removed: legends from dashboard 'Dash', story 'Story'."
    )


def test_replaced_color_takes_the_old_legend_and_shows_no_new_one(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)
    _place(run_tool, path)

    reply = _encode(run_tool, path, "color", "Amount")

    assert _legends(path) == []
    assert _cards(path) == []
    assert reply == (
        "Replaced color none:Region:nk with sum:Amount:qk on 'Sheet 1'. "
        "Also removed: legend from dashboard 'Dash'. "
        "The color legend is hidden; modify_legend shows it."
    )
    assert schema_errors(path) == []


def test_replaced_color_takes_the_sheets_legend_card(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)
    _show_card(run_tool, path)
    assert _cards(path) == [_REGION]

    reply = _encode(run_tool, path, "color", "Amount")

    assert _cards(path) == []
    assert reply == (
        "Replaced color none:Region:nk with sum:Amount:qk on 'Sheet 1'. "
        "The color legend is hidden; modify_legend shows it."
    )
    assert schema_errors(path) == []


def test_the_same_field_again_changes_nothing_and_keeps_the_legend(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _place(run_tool, path)
    _show_card(run_tool, path)
    before = etree.tostring(_root(path))

    reply = _encode(run_tool, path, "color", "Region")

    assert reply == "No change: 'Region' is already on the color shelf of 'Sheet 1'."
    assert etree.tostring(_root(path)) == before
    assert _legends(path) == [("Sheet 1", _REGION)]
    assert _cards(path) == [_REGION]


@pytest.mark.parametrize(
    ("encoding", "first", "second", "replaced"),
    [
        ("color", "Region", "Amount", "none:Region:nk with sum:Amount:qk"),
        ("size", "Amount", "Profit Ratio", "sum:Amount:qk with usr:Calculation_1:qk"),
        ("shape", "Region", "Order Date", "none:Region:nk with none:Order Date:ok"),
        ("label", "Region", "Amount", "none:Region:nk with sum:Amount:qk"),
        ("angle", "Amount", "Profit Ratio", "sum:Amount:qk with usr:Calculation_1:qk"),
    ],
)
def test_a_replaced_field_is_named_with_the_new_one(
    write_twb: WriteTwb,
    run_tool: RunTool,
    encoding: str,
    first: str,
    second: str,
    replaced: str,
) -> None:
    path = write_twb(BASE_TWB)
    _encode(run_tool, path, encoding, first, sheet="Sheet 2")

    reply = _encode(run_tool, path, encoding, second, sheet="Sheet 2")

    note = f" {_hidden(encoding)}" if encoding in ("color", "size", "shape") else ""
    assert reply == f"Replaced {encoding} {replaced} on 'Sheet 2'.{note}"


def _labels_shown(path: Path) -> list[str | None]:
    """Return the attr of every format in Sheet 2's pane mark style rules."""
    sheet = _root(path).find("./worksheets/worksheet[@name='Sheet 2']")
    assert sheet is not None
    return [
        f.get("attr")
        for f in sheet.iterfind(".//pane/style/style-rule[@element='mark']/format")
    ]


def test_the_same_label_again_turns_mark_labels_on(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _encode(run_tool, path, "label", "Region", sheet="Sheet 2")
    for style in _root(path).findall(".//pane/style"):
        parent = style.getparent()
        assert parent is not None
        parent.remove(style)
    assert _labels_shown(path) == []

    reply = _encode(run_tool, path, "label", "Region", sheet="Sheet 2")

    assert reply == "Turned on mark labels for label none:Region:nk on 'Sheet 2'."
    assert _labels_shown(path) == ["mark-labels-show"]


def test_the_same_field_again_completes_missing_field_definitions(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _encode(run_tool, path, "color", "Region", sheet="Sheet 2")
    for deps in _root(path).findall(
        "./worksheets/worksheet[@name='Sheet 2']//datasource-dependencies"
    ):
        parent = deps.getparent()
        assert parent is not None
        parent.remove(deps)

    reply = _encode(run_tool, path, "color", "Region", sheet="Sheet 2")

    assert reply == (
        "Updated the field definitions for color none:Region:nk on 'Sheet 2'. "
        f"{_hidden('color')}"
    )


def test_the_same_label_again_keeps_the_order_of_the_formats(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _encode(run_tool, path, "label", "Region", sheet="Sheet 2")
    rule = _root(path).find(".//pane/style/style-rule[@element='mark']")
    assert rule is not None
    etree.SubElement(rule, "format", attr="mark-labels-cull", value="true")
    before = etree.tostring(_root(path))

    reply = _encode(run_tool, path, "label", "Region", sheet="Sheet 2")

    assert reply == "No change: 'Region' is already on the label shelf of 'Sheet 2'."
    assert etree.tostring(_root(path)) == before


def test_a_second_pane_with_the_old_field_keeps_the_legend(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    second = (
        "</pane><pane><mark class='Automatic' />"
        f"<encodings>{_COLOR}</encodings></pane></panes>"
    )
    path = write_twb(BASE_TWB.replace("</pane>\n        </panes>", second, 1))
    _place(run_tool, path)

    reply = _encode(run_tool, path, "color", "Amount")

    assert _legends(path) == [("Sheet 1", _REGION)]
    assert reply == (
        "Replaced color none:Region:nk with sum:Amount:qk on 'Sheet 1'. "
        f"{_hidden('color')}"
    )


def test_a_second_pane_with_the_old_field_in_the_old_form_keeps_the_legend(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    second = (
        "</pane><pane><mark class='Automatic' />"
        f"<encodings><encoding attr='color' column='{_REGION}' /></encodings>"
        "</pane></panes>"
    )
    path = write_twb(BASE_TWB.replace("</pane>\n        </panes>", second, 1))
    _place(run_tool, path)

    reply = _encode(run_tool, path, "color", "Amount")

    assert _legends(path) == [("Sheet 1", _REGION)]
    assert reply == (
        "Replaced color none:Region:nk with sum:Amount:qk on 'Sheet 1'. "
        f"{_hidden('color')}"
    )


def test_the_old_encoding_form_takes_its_legend(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(
        BASE_TWB.replace(_COLOR, f"<encoding attr='color' column='{_REGION}' />")
    )
    _parse_workbook(str(path))
    container = next(z for z in _dashboard(path).iter("zone") if z.get("id") == "3")
    _zone(container, _REGION)

    reply = _remove(run_tool, path)

    assert _legends(path) == []
    assert reply == (
        "Removed color from 'Sheet 1'. Also removed: legend from dashboard 'Dash'."
    )


@pytest.mark.parametrize(
    ("encoding", "field", "column"),
    [("size", "Amount", _AMOUNT), ("shape", "Region", _REGION)],
)
def test_size_and_shape_take_their_legends(
    write_twb: WriteTwb,
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    encoding: str,
    field: str,
    column: str,
) -> None:
    path = write_twb(BASE_TWB)
    _encode(run_tool, path, encoding, field)
    _place(run_tool, path, encoding)
    _show_card(run_tool, path, encoding)
    _place(run_tool, path)
    assert _legends(path, encoding) == [("Sheet 1", column)]

    reply = _remove(run_tool, path, encoding)

    assert _legends(path, encoding) == []
    assert _cards(path, encoding) == []
    assert _legends(path) == [("Sheet 1", _REGION)]
    assert reply == (
        f"Removed {encoding} from 'Sheet 1'. "
        "Also removed: legend from dashboard 'Dash'."
    )
    assert schema_errors(path) == []


@pytest.mark.parametrize("encoding", ["label", "tooltip"])
def test_label_and_tooltip_leave_legends_alone(
    write_twb: WriteTwb, run_tool: RunTool, encoding: str
) -> None:
    path = write_twb(BASE_TWB)
    _encode(run_tool, path, encoding, "Region")
    _place(run_tool, path)
    _show_card(run_tool, path)

    reply = _remove(run_tool, path, encoding)

    assert _legends(path) == [("Sheet 1", _REGION)]
    assert _cards(path) == [_REGION]
    assert reply == f"Removed {encoding} from 'Sheet 1'."


def test_another_sheets_legend_on_the_same_field_stays(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _encode(run_tool, path, "color", "Region", sheet="Sheet 2")
    run_tool(
        add_dashboard_item,
        AddDashboardItemInput,
        file_path=str(path),
        dashboard_name="Dash",
        item_type="worksheet",
        worksheet_name="Sheet 2",
    )
    _place(run_tool, path)
    _place(run_tool, path, sheet="Sheet 2")

    _remove(run_tool, path)

    assert _legends(path) == [("Sheet 2", _REGION)]


def test_a_legend_that_filled_its_row_leaves_a_repair_note(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)
    tree: dict[str, Any] = {
        "type": "horizontal_container",
        "children": [
            {"type": "worksheet", "worksheet_name": "Sheet 1", "size": "300px"},
            {"type": "legend", "worksheet_name": "Sheet 1", "mark_property": "color"},
        ],
    }
    run_tool(
        modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        file_path=str(path),
        dashboard_name="Dash",
        layout=tree,
    )
    # The legend fills the row, the sheet keeps its 300 px
    legend = next(
        z for z in _dashboard(path).iter("zone") if z.get("type-v2") == "color"
    )
    for key in ("is-fixed", "fixed-size"):
        del legend.attrib[key]

    reply = _remove(run_tool, path)

    assert _legends(path) == []
    sheet = next(z for z in _dashboard(path).iter("zone") if z.get("name"))
    assert sheet.get("is-fixed") is None
    assert reply == (
        "Removed color from 'Sheet 1'. Also removed: legend from dashboard 'Dash'. "
        "Fit on dashboard 'Dash': 'Sheet 1' Fit Width."
    )
    assert schema_errors(path) == []


def _hidden(legend_type: str) -> str:
    return f"The {legend_type} legend is hidden; modify_legend shows it."


@pytest.mark.parametrize(
    ("encoding", "field", "short"),
    [
        ("color", "Region", "none:Region:nk"),
        ("size", "Amount", "sum:Amount:qk"),
        ("shape", "Region", "none:Region:nk"),
    ],
)
def test_the_first_field_of_a_legend_shelf_says_the_legend_is_hidden(
    write_twb: WriteTwb, run_tool: RunTool, encoding: str, field: str, short: str
) -> None:
    path = write_twb(BASE_TWB)

    reply = _encode(run_tool, path, encoding, field, sheet="Sheet 2")

    assert reply == f"Added {encoding} {short} on 'Sheet 2'. {_hidden(encoding)}"


def test_the_same_field_again_says_that_the_legend_is_hidden(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _encode(run_tool, path, "color", "Region")

    assert reply == (
        "No change: 'Region' is already on the color shelf of 'Sheet 1'. "
        f"{_hidden('color')}"
    )


@pytest.mark.parametrize(
    ("encoding", "field"),
    [
        ("label", "Region"),
        ("detail", "Region"),
        ("tooltip", "Region"),
        ("angle", "Amount"),
    ],
)
def test_a_shelf_without_a_legend_gets_no_legend_note(
    write_twb: WriteTwb, run_tool: RunTool, encoding: str, field: str
) -> None:
    path = write_twb(BASE_TWB)

    replies = [
        _encode(run_tool, path, encoding, field, sheet="Sheet 2") for _ in range(2)
    ]

    assert not [reply for reply in replies if "legend" in reply], replies
