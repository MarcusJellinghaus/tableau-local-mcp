"""A legend or filter card needs its worksheet on the same board.

Tableau never shows a legend or filter card whose sheet has no zone on that dashboard
or story, and reports no error. The add tool and the layout tree refuse one; an
encoding or filter error comes first. Any worksheet zone among the board's own zones
counts, hidden ones and ones later in the tree too.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB, _replace_once

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    add_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_layout import (
    ModifyDashboardLayoutInput,
    modify_dashboard_layout,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    add_worksheet_filter,
)
from tableau_local_mcp.tools.mark_properties import (
    AddMarkPropertyInput,
    add_mark_property,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]

_OFF_BOARD = (
    r"^Worksheet 'Sheet 2' isn't on '{board}'; "
    r"place it on the dashboard first with add_dashboard_item\.$"
)
_SHEET_1 = {"type": "worksheet", "worksheet_name": "Sheet 1"}
_LEGEND_1 = {"type": "legend", "worksheet_name": "Sheet 1", "mark_property": "color"}
_SHEET_1_ZONE = "<zone h='94000' id='5' name='Sheet 1' w='100000' x='0' y='6000' />"
_DASH_END = "</dashboard>\n  </dashboards>"
_STORY = (
    "</dashboard>\n"
    "    <dashboard name='Story' type-v2='storyboard'>\n"
    "      <zones>\n"
    "        <zone h='100000' id='2' name='Sheet 1' w='100000' x='0' y='0' />\n"
    "      </zones>\n"
    "    </dashboard>\n"
    "  </dashboards>"
)


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _controls(path: Path, board: str = "Dash") -> list[tuple[str, str]]:
    """Return (sheet, type-v2) of every legend and filter zone of the board."""
    found = _root(path).find(f"./dashboards/dashboard[@name='{board}']")
    assert found is not None
    return [
        (str(z.get("name")), str(z.get("type-v2")))
        for z in found.iter("zone")
        if z.get("type-v2") in ("filter", "color", "size", "shape")
    ]


def _add(run_tool: RunTool, path: Path, board: str = "Dash", **fields: Any) -> str:
    """Add a legend with mark_property, else a filter card."""
    kind = "legend" if "mark_property" in fields else "filter"
    return run_tool(
        add_dashboard_item,
        AddDashboardItemInput,
        file_path=str(path),
        dashboard_name=board,
        item_type=kind,
        **fields,
    )


def _color(run_tool: RunTool, path: Path, sheet: str = "Sheet 2") -> None:
    run_tool(
        add_mark_property,
        AddMarkPropertyInput,
        file_path=str(path),
        worksheet_name=sheet,
        mark_property="color",
        field_name="Amount",
    )


def _filter(run_tool: RunTool, path: Path, sheet: str = "Sheet 2") -> None:
    run_tool(
        add_worksheet_filter,
        AddWorksheetFilterInput,
        file_path=str(path),
        worksheet_name=sheet,
        field_name="Amount",
        filter_type="quantitative",
        mode="min",
        min_value="0",
    )


def _build(run_tool: RunTool, path: Path, tree: dict[str, Any]) -> str:
    return run_tool(
        modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        file_path=str(path),
        dashboard_name="Dash",
        layout=tree,
    )


def test_legend_of_a_sheet_off_the_dashboard_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _color(run_tool, path)

    with pytest.raises(ToolFailure, match=_OFF_BOARD.format(board="Dash")):
        _add(run_tool, path, worksheet_name="Sheet 2", mark_property="color")
    assert _controls(path) == []


def test_filter_card_of_a_sheet_off_the_dashboard_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _filter(run_tool, path)

    with pytest.raises(ToolFailure, match=_OFF_BOARD.format(board="Dash")):
        _add(run_tool, path, worksheet_name="Sheet 2", field_name="Amount")
    assert _controls(path) == []


def test_the_encoding_error_comes_first(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Sheet 2' has no field on color\. Add one"
    ):
        _add(run_tool, path, worksheet_name="Sheet 2", mark_property="color")


def test_a_hidden_zone_of_the_sheet_counts(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    hidden = "<zone h='10000' hidden='true' id='6' name='Sheet 2' w='100000' x='0' y='90000' />"
    path = write_twb(
        _replace_once(
            BASE_TWB, _SHEET_1_ZONE, _SHEET_1_ZONE + "\n            " + hidden
        )
    )
    _color(run_tool, path)

    _add(run_tool, path, worksheet_name="Sheet 2", mark_property="color")

    assert _controls(path) == [("Sheet 2", "color")]


def test_an_orphan_legend_in_the_file_does_not_block_another_sheet(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    orphan = (
        "<zone h='10000' id='9' name='Sheet 2' pane-specification-id='0'"
        " param='[federated.sales].[sum:Amount:qk]' type-v2='color'"
        " w='20000' x='0' y='0' />"
    )
    path = write_twb(
        _replace_once(
            BASE_TWB, _SHEET_1_ZONE, _SHEET_1_ZONE + "\n            " + orphan
        )
    )

    _add(run_tool, path, worksheet_name="Sheet 1", mark_property="color")

    assert _controls(path) == [("Sheet 2", "color"), ("Sheet 1", "color")]


@pytest.mark.parametrize(
    ("setup", "fields"),
    [
        pytest.param(_color, {"mark_property": "color"}, id="legend"),
        pytest.param(_filter, {"field_name": "Amount"}, id="filter"),
    ],
)
def test_on_a_story_the_same_rule_holds(
    write_twb: WriteTwb,
    run_tool: RunTool,
    setup: Callable[[RunTool, Path], None],
    fields: dict[str, str],
) -> None:
    path = write_twb(_replace_once(BASE_TWB, _DASH_END, _STORY))
    setup(run_tool, path)

    with pytest.raises(ToolFailure, match=_OFF_BOARD.format(board="Story")):
        _add(run_tool, path, board="Story", worksheet_name="Sheet 2", **fields)
    assert _controls(path, "Story") == []


def test_tree_legend_before_its_sheet_and_in_a_nested_container(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    _build(
        run_tool,
        path,
        {
            "type": "vertical_container",
            "children": [
                _LEGEND_1,
                {
                    "type": "horizontal_container",
                    "children": [_SHEET_1, _LEGEND_1],
                },
            ],
        },
    )

    assert _controls(path) == [("Sheet 1", "color"), ("Sheet 1", "color")]


@pytest.mark.parametrize(
    ("setup", "node"),
    [
        pytest.param(_color, {**_LEGEND_1, "worksheet_name": "Sheet 2"}, id="legend"),
        pytest.param(
            _filter,
            {"type": "filter", "worksheet_name": "Sheet 2", "field_name": "Amount"},
            id="filter",
        ),
    ],
)
def test_tree_control_of_a_sheet_not_in_the_tree_is_refused(
    write_twb: WriteTwb,
    run_tool: RunTool,
    setup: Callable[[RunTool, Path], None],
    node: dict[str, str],
) -> None:
    path = write_twb(BASE_TWB)
    setup(run_tool, path)

    with pytest.raises(ToolFailure, match=_OFF_BOARD.format(board="Dash")):
        _build(
            run_tool,
            path,
            {"type": "vertical_container", "children": [_SHEET_1, node]},
        )


def test_tree_filter_error_comes_first(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Sheet 2' has no filter on 'Region'\."
    ):
        _build(
            run_tool,
            path,
            {
                "type": "vertical_container",
                "children": [
                    _SHEET_1,
                    {
                        "type": "filter",
                        "worksheet_name": "Sheet 2",
                        "field_name": "Region",
                    },
                ],
            },
        )
