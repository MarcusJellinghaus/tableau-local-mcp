"""Reply cases of the tools that rename and remove worksheets and dashboards."""

from schema_cases.cases_dashboards import _FILTER_ACTION, _SHEET_2_ON_DASH
from schema_cases.schema_case import ReplyCase

from tableau_local_mcp.tools import dashboards, worksheets_manage

REPLY_CASES_SHEETS = [
    ReplyCase(
        "rename_worksheet-reply",
        worksheets_manage.tableau_rename_worksheet,
        worksheets_manage.RenameWorksheetInput,
        {"old_name": "Sheet 1", "new_name": "Renamed"},
        expect=(
            "Renamed worksheet 'Sheet 1' → 'Renamed'.",
            "Also updated: window, 1 dashboard zone.",
        ),
        absent=("saved",),
    ),
    ReplyCase(
        "rename_worksheet-same_name",
        worksheets_manage.tableau_rename_worksheet,
        worksheets_manage.RenameWorksheetInput,
        {"old_name": "Sheet 1", "new_name": "Sheet 1"},
        expect=("No change: worksheet 'Sheet 1' already has this name.",),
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
        "rename_dashboard-reply",
        dashboards.tableau_rename_dashboard,
        dashboards.RenameDashboardInput,
        {"old_name": "Dash", "new_name": "Board"},
        setup=(_SHEET_2_ON_DASH, _FILTER_ACTION),
        expect=(
            "Renamed dashboard 'Dash' → 'Board'.",
            "Also updated: window, 1 action.",
        ),
        absent=("saved",),
    ),
    ReplyCase(
        "rename_dashboard-same_name",
        dashboards.tableau_rename_dashboard,
        dashboards.RenameDashboardInput,
        {"old_name": "Dash", "new_name": "Dash"},
        expect=("No change: dashboard 'Dash' already has this name.",),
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
