"""Pairs of changing calls with a reason: the workbook has no checker finding afterwards.

A pair is a Case: setup holds the earlier calls, the case's call is the last one. The list
it is in says whether the last call succeeds or is refused.
"""

import re
from pathlib import Path
from typing import Any

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.cases_dashboards import _FILTER_ACTION, _SHEET_2_ON_DASH
from schema_cases.schema_case import Call, Case, run_call, start_case

from tableau_local_mcp import state
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools import (
    calc_fields,
    dashboard_items,
    dashboards,
    filters_worksheet,
    mark_properties,
    parameters,
    sets,
    worksheets_create,
    worksheets_manage,
)
from tableau_local_mcp.workbook_io import _check_path

_RENAME_SHEET_1: Call = (
    worksheets_manage.modify_worksheet,
    worksheets_manage.ModifyWorksheetInput,
    {"worksheet_name": "Sheet 1", "new_name": "Main"},
)

_RENAME_DASH: Call = (
    dashboards.modify_dashboard,
    dashboards.ModifyDashboardInput,
    {"dashboard_name": "Dash", "new_name": "Board"},
)

_OVERVIEW_WORKSHEET: dict[str, Any] = {"worksheet_name": "Overview", "rows": ["Region"]}

SUCCEEDS: list[Case] = [
    Case(
        "filter-card-remove_filter",
        filters_worksheet.remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "field_name": "Region"},
        # The checker can't see a filter zone without its filter
        xpath="/workbook[not(//zone[@type-v2='filter'])]",
        setup=(
            (
                filters_worksheet.add_worksheet_filter,
                filters_worksheet.AddWorksheetFilterInput,
                {
                    "worksheet_name": "Sheet 1",
                    "field_name": "Region",
                    "values": ["East"],
                },
            ),
            (
                dashboard_items.add_dashboard_item,
                dashboard_items.AddDashboardItemInput,
                {
                    "dashboard_name": "Dash",
                    "item_type": "filter",
                    "worksheet_name": "Sheet 1",
                    "field_name": "Region",
                },
            ),
        ),
    ),
    Case(
        "modify_worksheet_rename-remove_worksheet",
        worksheets_manage.remove_worksheet,
        worksheets_manage.RemoveWorksheetInput,
        {"worksheet_name": "Main"},
        setup=(_RENAME_SHEET_1,),
    ),
    Case(
        "modify_worksheet_rename-remove_worksheet-action",
        worksheets_manage.remove_worksheet,
        worksheets_manage.RemoveWorksheetInput,
        {"worksheet_name": "Main"},
        setup=(_SHEET_2_ON_DASH, _FILTER_ACTION, _RENAME_SHEET_1),
    ),
    Case(
        "modify_dashboard_rename-remove_dashboard",
        dashboards.remove_dashboard,
        dashboards.RemoveDashboardInput,
        {"dashboard_name": "Board"},
        setup=(_RENAME_DASH,),
    ),
    Case(
        "modify_dashboard_rename-remove_dashboard-action",
        dashboards.remove_dashboard,
        dashboards.RemoveDashboardInput,
        {"dashboard_name": "Board"},
        setup=(_SHEET_2_ON_DASH, _FILTER_ACTION, _RENAME_DASH),
    ),
]

# Each refused pair with the start of its refusal, so a refusal for another reason
# (e.g. "not found") fails the test
REFUSED: list[tuple[Case, str]] = [
    (
        Case(
            "create_worksheet-create_dashboard_same_name",
            dashboards.create_dashboard,
            dashboards.CreateDashboardInput,
            {"dashboard_name": "overview"},
            setup=(
                (
                    worksheets_create.create_worksheet,
                    worksheets_create.CreateWorksheetInput,
                    _OVERVIEW_WORKSHEET,
                ),
            ),
        ),
        "A worksheet named 'Overview' already exists.",
    ),
    (
        Case(
            "create_dashboard-create_worksheet_same_name",
            worksheets_create.create_worksheet,
            worksheets_create.CreateWorksheetInput,
            _OVERVIEW_WORKSHEET,
            setup=(
                (
                    dashboards.create_dashboard,
                    dashboards.CreateDashboardInput,
                    {"dashboard_name": "Overview"},
                ),
            ),
        ),
        "A dashboard named 'Overview' already exists.",
    ),
    (
        Case(
            "calculated_field-on_color-remove",
            calc_fields.remove_calculated_field,
            calc_fields.RemoveCalculatedFieldInput,
            {"field_name": "Double"},
            setup=(
                (
                    calc_fields.add_calculated_field,
                    calc_fields.AddCalculatedFieldInput,
                    {"field_name": "Double", "formula": "[Amount] * 2"},
                ),
                (
                    mark_properties.add_mark_property,
                    mark_properties.AddMarkPropertyInput,
                    {
                        "worksheet_name": "Sheet 2",
                        "mark_property": "color",
                        "field_name": "Double",
                    },
                ),
            ),
        ),
        "Can't remove 'Double'",
    ),
    (
        Case(
            "parameter-in_formula-remove",
            parameters.remove_parameter,
            parameters.RemoveParameterInput,
            {"parameter_name": "Limit"},
            setup=(
                (
                    parameters.add_parameter,
                    parameters.AddParameterInput,
                    {
                        "parameter_name": "Limit",
                        "data_type": "integer",
                        "current_value": "5",
                    },
                ),
                (
                    calc_fields.add_calculated_field,
                    calc_fields.AddCalculatedFieldInput,
                    # BASE_TWB has [Parameter 1], so Limit becomes [Parameter 2]
                    {
                        "field_name": "Scaled",
                        "formula": "[Amount] * [Parameters].[Parameter 2]",
                    },
                ),
            ),
        ),
        "Can't remove 'Limit'",
    ),
    (
        Case(
            "set-in_formula-remove",
            sets.remove_set,
            sets.RemoveSetInput,
            {"set_name": "S"},
            # A set is used only through a formula: add_mark_property and modify_shelves refuse a set
            setup=(
                (
                    sets.add_set,
                    sets.AddSetInput,
                    {"set_name": "S", "field_name": "Region", "members": ["East"]},
                ),
                (
                    calc_fields.add_calculated_field,
                    calc_fields.AddCalculatedFieldInput,
                    {"field_name": "In S", "formula": "IF [S] THEN 1 ELSE 0 END"},
                ),
            ),
        ),
        "Can't remove 'S'",
    ),
]


@pytest.mark.parametrize(
    ("case", "refusal"),
    [
        *(pytest.param(case, None, id=case.id) for case in SUCCEEDS),
        *(pytest.param(case, refusal, id=case.id) for case, refusal in REFUSED),
    ],
)
def test_pair_leaves_no_findings(
    case: Case, refusal: str | None, tmp_path: Path
) -> None:
    """The last call ends as its list states, and the checker finds nothing afterwards.

    BASE_TWB has no findings, so any finding comes from the calls.
    """
    path = tmp_path / "pair.twb"
    file_path = start_case(case, path)
    args = {**file_path, **case.args}
    if refusal is not None:
        with pytest.raises(ToolFailure, match=f"^{re.escape(refusal)}"):
            run_call(case.tool, case.model, args)
    else:
        run_call(case.tool, case.model, args)

    tree = state.context.workbooks[_check_path(str(path))]
    assert [finding.text for finding in check_root(tree.getroot())] == []
    if case.xpath:
        assert tree.xpath(case.xpath), case.xpath
