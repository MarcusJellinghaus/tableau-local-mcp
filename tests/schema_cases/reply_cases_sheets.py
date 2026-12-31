"""Reply cases of the tools that rename and remove worksheets and dashboards."""

from schema_cases.cases_dashboards import _FILTER_ACTION, _SHEET_2_ON_DASH
from schema_cases.schema_case import ReplyCase

from tableau_local_mcp.tools import dashboards, worksheets_manage

REPLY_CASES_SHEETS = [
    ReplyCase(
        "modify_worksheet-rename_reply",
        worksheets_manage.tableau_modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "new_name": "Renamed"},
        expect=(
            "Modified worksheet 'Sheet 1' → 'Renamed'.",
            "Also updated: window, 1 dashboard zone.",
        ),
        absent=("saved",),
    ),
    ReplyCase(
        "modify_worksheet-same_name",
        worksheets_manage.tableau_modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "new_name": "Sheet 1"},
        expect=("No change: worksheet 'Sheet 1' already looks like this.",),
    ),
    ReplyCase(
        "remove_worksheet-on_dashboard",
        worksheets_manage.tableau_remove_worksheet,
        worksheets_manage.RemoveWorksheetInput,
        {"worksheet_name": "Sheet 1"},
        expect=(
            "Removed worksheet 'Sheet 1'.",
            "Also removed: window, 1 dashboard zone.",
        ),
        absent=("saved",),
    ),
    ReplyCase(
        "modify_dashboard-rename_reply",
        dashboards.tableau_modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "new_name": "Board"},
        setup=(_SHEET_2_ON_DASH, _FILTER_ACTION),
        expect=(
            "Modified dashboard 'Dash' → 'Board'.",
            "Also updated: window, 1 action.",
        ),
        absent=("saved",),
    ),
    ReplyCase(
        "modify_dashboard-same_name",
        dashboards.tableau_modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "new_name": "Dash"},
        expect=("No change: dashboard 'Dash' already looks like this.",),
    ),
    ReplyCase(
        "remove_dashboard-reply",
        dashboards.tableau_remove_dashboard,
        dashboards.RemoveDashboardInput,
        {"dashboard_name": "Dash"},
        setup=(_SHEET_2_ON_DASH, _FILTER_ACTION),
        expect=("Removed dashboard 'Dash'.", "Also removed: window, 1 action."),
        absent=("saved",),
    ),
]
