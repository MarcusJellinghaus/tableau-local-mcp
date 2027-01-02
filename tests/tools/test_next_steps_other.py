"""A comma in a name and the remaining refusals name a next step."""

from collections.abc import Callable
from pathlib import Path

import pytest
from group_samples import categorical, grouped, member, union
from next_steps_helpers import RunTool, WriteTwb
from next_steps_helpers import refused as _refused
from set_samples import set_group

from tableau_local_mcp import state
from tableau_local_mcp.tools.actions import AddActionInput, add_action
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    add_dashboard_item,
)
from tableau_local_mcp.tools.field_properties import (
    SetFieldPropertiesInput,
    modify_field,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    add_worksheet_filter,
)
from tableau_local_mcp.tools.groups_bins import ModifyGroupInput, modify_group
from tableau_local_mcp.tools.parameters import AddParameterInput, add_parameter
from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    modify_shelves,
)
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import _insert_in_ds_order


def _add_filter_action(run_tool: RunTool, path: Path, **fields: object) -> None:
    run_tool(
        add_action,
        AddActionInput,
        **{
            "file_path": str(path),
            "dashboard_name": "Dash",
            "action_name": "A",
            "action_type": "filter",
            "source_worksheets": ["Sheet 1"],
            "target_worksheets": ["Sheet 2"],
            **fields,
        },
    )


def test_comma_in_excluded_sheet_name(action_workbook: Path, run_tool: RunTool) -> None:
    root = state.context.workbooks[_check_path(str(action_workbook))].getroot()
    for elem in root.iter("worksheet", "zone"):
        if elem.get("name") == "Sheet 3":
            elem.set("name", "Sheet, 3")

    with _refused(
        "Worksheet 'Sheet, 3' has a comma in its name, so the action cannot leave it"
        " out. Make it a target; rename it only if the user asks."
    ):
        _add_filter_action(run_tool, action_workbook)


def test_comma_in_highlight_field(action_workbook: Path, run_tool: RunTool) -> None:
    root = state.context.workbooks[_check_path(str(action_workbook))].getroot()
    ds = root.find("./datasources/datasource[@name='federated.sales']")
    assert ds is not None
    column = _insert_in_ds_order(ds, "column")
    for key, value in (
        ("caption", "North, South"),
        ("datatype", "string"),
        ("name", "[NS]"),
        ("role", "dimension"),
        ("type", "nominal"),
    ):
        column.set(key, value)

    with _refused(
        "'North, South' has a comma in its caption, so a highlight cannot name it."
        " Leave it out of highlight_fields, or omit highlight_fields for all shared"
        " fields; rename it only if the user asks."
    ):
        _add_filter_action(
            run_tool,
            action_workbook,
            action_type="highlight",
            highlight_fields=["North, South"],
        )


def test_action_sheet_off_the_dashboard(
    action_workbook: Path, run_tool: RunTool
) -> None:
    with _refused(
        "Source worksheet 'Sheet 4' is not on dashboard 'Dash'."
        " Add it with add_dashboard_item."
    ):
        _add_filter_action(run_tool, action_workbook, source_worksheets=["Sheet 4"])


def test_filter_card_of_a_sheet_off_the_dashboard(
    action_workbook: Path, run_tool: RunTool
) -> None:
    run_tool(
        add_worksheet_filter,
        AddWorksheetFilterInput,
        file_path=str(action_workbook),
        worksheet_name="Sheet 4",
        field_name="Region",
        values=["East"],
    )

    with _refused(
        "Worksheet 'Sheet 4' isn't on 'Dash';"
        " place it on the dashboard first with add_dashboard_item."
    ):
        run_tool(
            add_dashboard_item,
            AddDashboardItemInput,
            file_path=str(action_workbook),
            dashboard_name="Dash",
            item_type="filter",
            worksheet_name="Sheet 4",
            field_name="Region",
        )


def test_parameter_action_field_not_on_the_sheet(
    action_workbook: Path, run_tool: RunTool
) -> None:
    run_tool(
        add_parameter,
        AddParameterInput,
        file_path=str(action_workbook),
        parameter_name="Limit",
        current_value="1",
        allowable_values="all",
    )

    with _refused(
        "Field 'Order Date' is not on Rows, Columns or the marks card of: Sheet 1."
        " The action takes its value from every source sheet."
        " Add it with modify_shelves or add_mark_property."
    ):
        _add_filter_action(
            run_tool,
            action_workbook,
            action_type="change-parameter",
            target_worksheets=None,
            parameter_name="Limit",
            field_name="Order Date",
        )


def test_not_a_group(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(grouped())

    with _refused("'Product' is not a group. list_fields shows the groups."):
        run_tool(
            modify_group,
            ModifyGroupInput,
            file_path=str(path),
            field_name="Product",
            remove_groups=["Gadgets"],
        )


def test_not_a_bin(sheet_workbook: Callable[..., Path], run_tool: RunTool) -> None:
    path = sheet_workbook(["Amount"], ["Region"])

    with _refused("'Amount' is not a bin. list_fields shows the bins."):
        run_tool(
            modify_field,
            SetFieldPropertiesInput,
            file_path=str(path),
            field_name="Amount",
            bin_size=10,
        )


def test_unknown_datasource(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])

    with _refused(
        "Unknown datasource [nope] in [nope].[Amount]."
        " describe_workbook shows the names."
    ):
        run_tool(
            modify_shelves,
            ModifyShelvesInput,
            file_path=str(path),
            worksheet_name="Sheet 1",
            rows=["[nope].[Amount]"],
        )


_RANGE = (
    "<groupfilter function='range' level='[Devices]' from='&quot;Gadgets&quot;' "
    "to='&quot;Toys&quot;' />"
)
_USE_SHEET_FILTER = " Use add_worksheet_filter or remove_worksheet_filter."


def shared_view(groupfilter: str) -> str:
    """Return a filter on the group that several sheets share."""
    return (
        "<shared-views><shared-view name='federated.sales'>"
        f"{categorical(groupfilter)}</shared-view></shared-views>"
    )


@pytest.mark.parametrize(
    ("twb", "message"),
    [
        pytest.param(
            grouped(sets=(set_group("Only", union("Gadgets")),)),
            "Set 'Only' would be empty without 'Gadgets'; change or remove it first."
            " Use modify_set.",
            id="set",
        ),
        pytest.param(
            grouped(sheet_filters=categorical(member("Gadgets"))),
            "The filter of sheet 'Sheet 1' shows only 'Gadgets';"
            f" change or remove it first.{_USE_SHEET_FILTER}",
            id="worksheet-filter",
        ),
        pytest.param(
            grouped(sheet_filters=categorical(_RANGE)),
            "A range in sheet 'Sheet 1' ends at 'Gadgets';"
            f" change or remove it first.{_USE_SHEET_FILTER}",
            id="worksheet-range",
        ),
        pytest.param(
            grouped(sets=(), shared=shared_view(member("Gadgets"))),
            "The filter of shared filter shows only 'Gadgets';"
            f" change or remove it first.{_USE_SHEET_FILTER}",
            id="shared-filter",
        ),
        pytest.param(
            grouped(sets=(), shared=shared_view(_RANGE)),
            "A range in shared filter ends at 'Gadgets';"
            f" change or remove it first.{_USE_SHEET_FILTER}",
            id="shared-range",
        ),
        pytest.param(
            grouped(
                sets=(),
                datasource_filter=categorical(member("Gadgets"), column="[Devices]"),
            ),
            "The filter of data source 'Sales' shows only 'Gadgets';"
            " change or remove it first."
            " Use add_data_source_filter or remove_data_source_filter.",
            id="datasource-filter",
        ),
    ],
)
def test_value_in_use(
    write_twb: WriteTwb, run_tool: RunTool, twb: str, message: str
) -> None:
    path = write_twb(twb)

    with _refused(message):
        run_tool(
            modify_group,
            ModifyGroupInput,
            file_path=str(path),
            field_name="Devices",
            remove_groups=["Gadgets"],
        )
