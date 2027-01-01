"""Reply cases of the dashboard, dashboard layout and action tools."""

import re
from collections.abc import Callable

from schema_cases.cases_dashboards import (
    _ADD_ITEM,
    _CHOOSE_REGION,
    _FILTER_ACTION,
    _NO_TITLE_ZONE,
    _REGION_PARAMETER,
    _REMOVE_ITEM,
    _SHEET_2_ON_DASH,
)
from schema_cases.schema_case import Call, ReplyCase

from tableau_local_mcp.tools import actions, dashboard_item_modify, dashboards


def _move_zone(
    dashboard: str, pattern: str, key: str = "x", value: int = 100
) -> Callable[[str], Call]:
    """Return a builder of a call that sets key of the zone whose id pattern finds."""

    def build(reply: str) -> Call:
        match = re.search(pattern, reply, re.MULTILINE)
        assert match, reply
        return (
            dashboard_item_modify.modify_dashboard_item,
            dashboard_item_modify.ModifyDashboardItemInput,
            {"dashboard_name": dashboard, "item_id": match[1], key: value},
        )

    return build


def _remove_named_action(reply: str) -> Call:
    """Return a call that removes the action the reply names."""
    match = re.search(r"\baction '([^']+)'", reply)
    assert match, reply
    return (
        actions.remove_action,
        actions.RemoveActionInput,
        {"action_name": match[1]},
    )


REPLY_CASES_DASHBOARDS = [
    ReplyCase(
        "create_dashboard-zone_lines",
        dashboards.create_dashboard,
        dashboards.CreateDashboardInput,
        {
            "dashboard_name": "D2",
            "worksheets": [
                {"worksheet_name": "Sheet 1"},
                {"worksheet_name": "Sheet 2"},
            ],
        },
        expect=(
            "Created dashboard 'D2'.\nD2 1200×900, items id kind name x,y w×h",
            "\n    5 vert 0,5555 100000×94445 even\n",
            "\n      7 worksheet Sheet 2 0,52777 100000×47223",
            "Fit on this dashboard: 'Sheet 1' Fit Height, 'Sheet 2' Fit Height.",
        ),
        absent=("**", "Layout:", "saved"),
        # Sheet 2 is in a column: only its height counts there
        then=_move_zone("D2", r"^\s*(\d+) worksheet Sheet 2 ", "h", 40000),
    ),
    ReplyCase(
        "create_dashboard-title_not_shown",
        dashboards.create_dashboard,
        dashboards.CreateDashboardInput,
        {"dashboard_name": "D2", "title": "Overview", "show_title": False},
        expect=("\nTitle set, but not shown (show_title=false).",),
        absent=("saved",),
    ),
    ReplyCase(
        "add_dashboard_item-text_id",
        *_ADD_ITEM,
        {"dashboard_name": "Dash", "item_type": "text", "text": "Hello"},
        expect=("Added text item 6 to 'Dash'.",),
        absent=("Position", "saved"),
        then=_move_zone("Dash", r"\bitem (\d+) to\b"),
    ),
    ReplyCase(
        "add_dashboard_item-edge_note",
        *_ADD_ITEM,
        {"dashboard_name": "Dash", "item_type": "blank", "x": 50000, "w": 60000},
        expect=(
            "Added blank item 6 to 'Dash'. Item 6 reaches over the right edge"
            " (x + w = 110000 > 100000).",
        ),
    ),
    ReplyCase(
        "add_dashboard_item-in_container_notes",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "blank",
            "container_id": "3",
            "x": 10,
        },
        expect=(
            "Added blank item 6 to 'Dash'. x has no effect in a vertical_container.",
            "Container 3 is no longer even",
        ),
        absent=("reaches over",),
    ),
    ReplyCase(
        "add_dashboard_item-parameter_on_top",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "parameter",
            "parameter_name": "Threshold",
        },
        expect=(
            "Added parameter control item 6 to 'Dash'."
            " Item 6 lies on top of the layout",
        ),
        absent=("saved",),
    ),
    ReplyCase(
        "add_dashboard_item-legend_on_top",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "legend",
            "worksheet_name": "Sheet 1",
            "mark_property": "color",
        },
        expect=(
            "Added color legend item 6 to 'Dash'. Item 6 lies on top of the layout",
        ),
        absent=("saved",),
    ),
    ReplyCase(
        "add_dashboard_item-container_id",
        *_ADD_ITEM,
        {"dashboard_name": "Dash", "item_type": "vertical_container"},
        expect=("Added vertical container item 6 to 'Dash'.",),
    ),
    ReplyCase(
        "add_dashboard_item-worksheet_id",
        *_SHEET_2_ON_DASH,
        expect=(
            "Added worksheet item 6 to 'Dash'. Item 6 lies on top of the"
            " layout and may cover other items.",
        ),
        absent=("saved",),
        then=_move_zone("Dash", r"\bitem (\d+) to\b"),
    ),
    ReplyCase(
        "modify_dashboard_item-by_name_shows_id",
        dashboard_item_modify.modify_dashboard_item,
        dashboard_item_modify.ModifyDashboardItemInput,
        {"dashboard_name": "Dash", "item_name": "Sheet 1", "y": 60000, "h": 50000},
        expect=(
            "Changed item 5 on 'Dash'. y has no effect in a vertical_container."
            " 450 px of the container's 900 px stay empty.",
        ),
        absent=("Y →", "reaches over"),
    ),
    ReplyCase(
        "modify_dashboard_item-dropped_setting",
        dashboard_item_modify.modify_dashboard_item,
        dashboard_item_modify.ModifyDashboardItemInput,
        {"dashboard_name": "Dash", "item_id": "6", "text": "Preliminary numbers"},
        setup=(
            (
                *_ADD_ITEM,
                {
                    "dashboard_name": "Dash",
                    "item_type": "text",
                    "text": "<b>Draft</b> numbers",
                },
            ),
        ),
        expect=(
            "Changed item 6 on 'Dash'. Not kept, because only part of the old text"
            " had it: bold.",
        ),
    ),
    ReplyCase(
        "modify_dashboard-range_short",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {
            "dashboard_name": "Dash",
            "size_type": "range",
            "max_width": 1200,
            "max_height": 1000,
        },
        setup=(
            (
                dashboards.modify_dashboard,
                dashboards.ModifyDashboardInput,
                {
                    "dashboard_name": "Dash",
                    "size_type": "range",
                    "min_width": 800,
                    "min_height": 600,
                    "max_width": 1600,
                    "max_height": 1200,
                },
            ),
        ),
        expect=("Modified dashboard 'Dash'. Size range.",),
        absent=("min_width", "max_width", "max_height", "1000"),
    ),
    ReplyCase(
        "modify_dashboard-size_one_side",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "width": 800},
        expect=("Modified dashboard 'Dash'. Size fixed 800×900.",),
    ),
    ReplyCase(
        "remove_dashboard_item-container",
        *_REMOVE_ITEM,
        {"dashboard_name": "Dash", "item_id": "3"},
        expect=("Removed item 3 and 2 items inside it from 'Dash'.",),
    ),
    ReplyCase(
        "remove_dashboard_item-plain",
        *_REMOVE_ITEM,
        {"dashboard_name": "Dash", "item_id": "5"},
        expect=("Removed item 5 from 'Dash'.",),
        absent=("inside",),
    ),
    ReplyCase(
        "remove_dashboard_item-sheet_controls",
        *_REMOVE_ITEM,
        {"dashboard_name": "Dash", "item_id": "5"},
        setup=(
            (
                *_ADD_ITEM,
                {
                    "dashboard_name": "Dash",
                    "item_type": "legend",
                    "worksheet_name": "Sheet 1",
                    "mark_property": "color",
                },
            ),
        ),
        expect=(
            "Removed item 5 from 'Dash'. Also removed 1 legend of 'Sheet 1', which"
            " left the dashboard.",
        ),
    ),
    ReplyCase(
        "modify_dashboard-title_not_shown",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "title": "Sales"},
        setup=(_NO_TITLE_ZONE,),
        expect=(
            "Modified dashboard 'Dash'. Title set, but not shown: the dashboard has"
            " no title item.",
        ),
    ),
    ReplyCase(
        "add_action-name",
        *_FILTER_ACTION,
        setup=(_SHEET_2_ON_DASH,),
        expect=("Added action 'A'.",),
        absent=("Action1_", "Internal", "Sheet 2", "saved"),
        then=_remove_named_action,
    ),
    ReplyCase(
        "add_action-go_to_sheet_name",
        actions.add_action,
        actions.AddActionInput,
        {
            "dashboard_name": "Dash",
            "action_name": "Go",
            "action_type": "go-to-sheet",
            "source_worksheets": ["Sheet 1"],
            "target_sheet_name": "Sheet 2",
        },
        expect=("Added action 'Go'.",),
        absent=("Action1_", "saved"),
        then=_remove_named_action,
    ),
    ReplyCase(
        "add_action-change_parameter_name",
        actions.add_action,
        actions.AddActionInput,
        _CHOOSE_REGION,
        expect=("Added action 'Choose'.",),
        absent=("Action1_", "Parameter 1", "saved"),
        setup=(_REGION_PARAMETER,),
        then=_remove_named_action,
    ),
    ReplyCase(
        "remove_action-name",
        actions.remove_action,
        actions.RemoveActionInput,
        {"action_name": "a"},
        setup=(_SHEET_2_ON_DASH, _FILTER_ACTION),
        expect=("Removed action 'A'.",),
    ),
]
