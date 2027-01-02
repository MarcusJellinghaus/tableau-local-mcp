"""A "not found" error names a next step."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from next_steps_helpers import RunTool, WriteTwb
from next_steps_helpers import refused as _refused
from pydantic import BaseModel
from sheet_name_clash import PLAIN_TWB, cached_root, window_list

from tableau_local_mcp.tools.actions import AddActionInput, add_action
from tableau_local_mcp.tools.annotations import (
    AddAnnotationInput,
    AddReferenceLineInput,
    AddTotalsInput,
    RemoveAnnotationInput,
    RemoveReferenceLineInput,
    add_annotation,
    add_reference_line,
    add_totals,
    remove_annotation,
    remove_reference_line,
)
from tableau_local_mcp.tools.calc_fields import (
    AddCalculatedFieldInput,
    ModifyCalculatedFieldInput,
    RemoveCalculatedFieldInput,
    add_calculated_field,
    modify_calculated_field,
    remove_calculated_field,
)
from tableau_local_mcp.tools.color_palette import (
    ModifyColorPaletteInput,
    modify_color_palette,
)
from tableau_local_mcp.tools.dashboard_item_modify import (
    ModifyDashboardItemInput,
    modify_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    RemoveDashboardItemInput,
    add_dashboard_item,
    remove_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_layout import (
    ModifyDashboardLayoutInput,
    modify_dashboard_layout,
)
from tableau_local_mcp.tools.dashboards import (
    RemoveDashboardInput,
    remove_dashboard,
)
from tableau_local_mcp.tools.field_dependencies import (
    ListFieldDependenciesInput,
    list_field_dependencies,
)
from tableau_local_mcp.tools.field_organization import (
    ModifyHierarchyInput,
    modify_hierarchy,
)
from tableau_local_mcp.tools.formatting import (
    ModifyAxisInput,
    ModifyFieldFormatInput,
    ModifyWorksheetFormatInput,
    modify_axis,
    modify_field_format,
    modify_worksheet_format,
)
from tableau_local_mcp.tools.groups_bins import ModifyGroupInput, modify_group
from tableau_local_mcp.tools.mark_properties import (
    AddMarkPropertyInput,
    ModifyLegendInput,
    RemoveMarkPropertyInput,
    add_mark_property,
    modify_legend,
    remove_mark_property,
)
from tableau_local_mcp.tools.parameters import AddParameterInput, add_parameter
from tableau_local_mcp.tools.sets import (
    AddSetInput,
    RemoveSetInput,
    add_set,
    remove_set,
)
from tableau_local_mcp.tools.sorts import (
    AddSortInput,
    RemoveSortInput,
    add_sort,
    remove_sort,
)
from tableau_local_mcp.tools.workbook_format import (
    ModifyWorkbookFormatInput,
    modify_workbook_format,
)
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    create_combo_chart,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    create_worksheet,
)


def _on_sheet(tool: Callable[..., Any], model: type[BaseModel], **fields: Any) -> Any:
    """A case of ``tool`` called on the worksheet "Nope"."""
    return pytest.param(
        tool, model, {"worksheet_name": "Nope", **fields}, id=tool.__name__
    )


_SHEETS = "Worksheet 'Nope' not found. Available: Sheet 1, Sheet 2"
_BOARDS = "Dashboard 'Nope' not found. Available: Board, Dash, Story 1"


@pytest.mark.parametrize(
    ("tool", "model", "fields"),
    [
        _on_sheet(
            add_mark_property,
            AddMarkPropertyInput,
            mark_property="color",
            field_name="Region",
        ),
        _on_sheet(remove_mark_property, RemoveMarkPropertyInput, mark_property="color"),
        _on_sheet(modify_legend, ModifyLegendInput, mark_property="color"),
        _on_sheet(modify_color_palette, ModifyColorPaletteInput, mark_color="#123456"),
        _on_sheet(add_sort, AddSortInput, field_name="Region"),
        _on_sheet(remove_sort, RemoveSortInput, remove_all=True),
        _on_sheet(modify_axis, ModifyAxisInput, title="Sum"),
        _on_sheet(
            modify_worksheet_format, ModifyWorksheetFormatInput, font_name="Arial"
        ),
        _on_sheet(add_reference_line, AddReferenceLineInput, axis_field="Amount"),
        _on_sheet(remove_reference_line, RemoveReferenceLineInput, remove_all=True),
        _on_sheet(add_annotation, AddAnnotationInput, text="Note"),
        _on_sheet(remove_annotation, RemoveAnnotationInput, remove_all=True),
        _on_sheet(add_totals, AddTotalsInput, row_grand_totals=True),
    ],
)
def test_worksheet_not_found(
    write_twb: WriteTwb,
    run_tool: RunTool,
    tool: Callable[..., Any],
    model: type[BaseModel],
    fields: dict[str, Any],
) -> None:
    path = write_twb(PLAIN_TWB)

    with _refused(_SHEETS):
        run_tool(tool, model, file_path=str(path), **fields)


@pytest.mark.parametrize(
    ("tool", "model", "fields", "message"),
    [
        pytest.param(
            modify_dashboard_layout,
            ModifyDashboardLayoutInput,
            {"dashboard_name": "Nope", "layout": {"type": "blank"}},
            _BOARDS,
            id="layout",
        ),
        pytest.param(
            remove_dashboard,
            RemoveDashboardInput,
            {"dashboard_name": "Nope"},
            _BOARDS,
            id="remove-dashboard",
        ),
        pytest.param(
            modify_workbook_format,
            ModifyWorkbookFormatInput,
            {"dashboard_name": "Nope", "background_color": "#123456"},
            _BOARDS,
            id="theme-dashboard",
        ),
        pytest.param(
            modify_workbook_format,
            ModifyWorkbookFormatInput,
            {
                "worksheet_names": ["Nope", "Sheet 1", "Gone"],
                "background_color": "#123456",
            },
            "Worksheet(s) not found: Nope, Gone. Available: Sheet 1, Sheet 2",
            id="theme-worksheets",
        ),
        pytest.param(
            modify_dashboard_layout,
            ModifyDashboardLayoutInput,
            {"dashboard_name": "Dash", "layout": {"type": "worksheet"}},
            "Worksheet 'None' not found. Available: Sheet 1, Sheet 2",
            id="layout-node-without-name",
        ),
        pytest.param(
            modify_dashboard_layout,
            ModifyDashboardLayoutInput,
            {
                "dashboard_name": "Dash",
                "layout": {"type": "worksheet", "worksheet_name": "Nope"},
            },
            _SHEETS,
            id="layout-node-unknown",
        ),
    ],
)
def test_dashboard_or_listed_worksheet_not_found(
    write_twb: WriteTwb,
    run_tool: RunTool,
    tool: Callable[..., Any],
    model: type[BaseModel],
    fields: dict[str, Any],
    message: str,
) -> None:
    path = write_twb(PLAIN_TWB)

    with _refused(message):
        run_tool(tool, model, file_path=str(path), **fields)


def test_remove_dashboard_in_another_case(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(PLAIN_TWB)

    reply = run_tool(
        remove_dashboard,
        RemoveDashboardInput,
        file_path=str(path),
        dashboard_name="dash",
    )

    assert reply.startswith("Removed dashboard 'Dash'.")
    names = [d.get("name") for d in cached_root(path).iter("dashboard")]
    assert names == ["Board", "Story 1"]
    assert ("dashboard", "Dash") not in window_list(path)


def test_worksheet_tool_in_another_case(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(PLAIN_TWB)

    reply = run_tool(
        add_sort,
        AddSortInput,
        file_path=str(path),
        worksheet_name="sheet 2",
        field_name="Region",
    )

    assert reply.startswith("Added sort of 'Region' on 'Sheet 2'.")
    sorted_sheets = [
        ws.get("name")
        for ws in cached_root(path).findall("./worksheets/worksheet")
        if ws.find("table/view/natural-sort") is not None
    ]
    assert sorted_sheets == ["Sheet 2"]


_FIELDS_HINT = "list_fields shows the names."
_NO_FIELD = f"Field 'Nope' not found in datasource 'Sales'. {_FIELDS_HINT}"


@pytest.mark.parametrize(
    ("tool", "model", "fields", "message"),
    [
        pytest.param(
            modify_field_format,
            ModifyFieldFormatInput,
            {"field_name": "Nope", "format_string": "0"},
            _NO_FIELD,
            id="not-found",
        ),
        pytest.param(
            create_worksheet,
            CreateWorksheetInput,
            {"worksheet_name": "New", "rows": ["Nope"]},
            f"Could not resolve fields: Nope. {_FIELDS_HINT}",
            id="could-not-resolve",
        ),
        pytest.param(
            create_combo_chart,
            CreateComboChartInput,
            {
                "worksheet_name": "New",
                "dimensions": ["Nope"],
                "measure_1": "Amount",
                "measure_2": "Amount",
            },
            f"Dimension field 'Nope' could not be resolved. {_FIELDS_HINT}",
            id="could-not-be-resolved",
        ),
        pytest.param(
            add_calculated_field,
            AddCalculatedFieldInput,
            {"field_name": "Double", "formula": "[Nope] * 2"},
            f"Unknown field [Nope] in datasource 'Sales'. {_FIELDS_HINT}",
            id="unknown-field",
        ),
        pytest.param(
            modify_group,
            ModifyGroupInput,
            {"field_name": "Nope", "remove_groups": ["x"]},
            _NO_FIELD,
            id="modify-group",
        ),
        pytest.param(
            modify_hierarchy,
            ModifyHierarchyInput,
            {"hierarchy_name": "Places", "field_names": ["Nope"]},
            _NO_FIELD,
            id="modify-hierarchy",
        ),
        pytest.param(
            list_field_dependencies,
            ListFieldDependenciesInput,
            {"field_name": "Regoin"},
            "Unknown field 'Regoin'. Similar fields: Region. "
            "list_fields, list_parameters and list_sets show the names.",
            id="field-dependencies",
        ),
        pytest.param(
            add_mark_property,
            AddMarkPropertyInput,
            {
                "worksheet_name": "Sheet 2",
                "mark_property": "color",
                "field_name": "Nope",
            },
            f"Field 'Nope' not found. {_FIELDS_HINT}",
            id="add-mark-property",
        ),
        pytest.param(
            add_sort,
            AddSortInput,
            {"worksheet_name": "Sheet 2", "field_name": "Nope"},
            _NO_FIELD,
            id="add-sort",
        ),
    ],
)
def test_field_not_found(
    write_twb: WriteTwb,
    run_tool: RunTool,
    tool: Callable[..., Any],
    model: type[BaseModel],
    fields: dict[str, Any],
    message: str,
) -> None:
    path = write_twb(PLAIN_TWB)

    with _refused(message):
        run_tool(tool, model, file_path=str(path), **fields)


def _workbook_with_parameter(write_twb: WriteTwb, run_tool: RunTool) -> Path:
    path = write_twb(PLAIN_TWB)
    run_tool(
        add_parameter,
        AddParameterInput,
        file_path=str(path),
        parameter_name="Limit",
        current_value="1",
        allowable_values="all",
    )
    return path


def test_field_of_parameter_action_not_found(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = _workbook_with_parameter(write_twb, run_tool)

    with _refused(
        f"Field 'Nope' not found in datasource 'federated.sales'. {_FIELDS_HINT}"
    ):
        run_tool(
            add_action,
            AddActionInput,
            file_path=str(path),
            dashboard_name="Dash",
            action_name="Choose",
            action_type="change-parameter",
            source_worksheets=["Sheet 2"],
            parameter_name="Limit",
            field_name="Nope",
        )


@pytest.mark.parametrize("has_parameters", [True, False])
def test_unknown_parameter_in_formula(
    write_twb: WriteTwb, run_tool: RunTool, has_parameters: bool
) -> None:
    path = (
        _workbook_with_parameter(write_twb, run_tool)
        if has_parameters
        else write_twb(PLAIN_TWB)
    )

    with _refused(
        "Unknown field [Zzz] in datasource 'Parameters'. "
        "list_parameters shows the names."
    ):
        run_tool(
            add_calculated_field,
            AddCalculatedFieldInput,
            file_path=str(path),
            field_name="Double",
            formula="[Parameters].[Zzz] * 2",
        )


_ITEMS_HINT = "describe_workbook with sheet_name shows the items and their ids."
_NO_ITEM = "Item '99' not found on dashboard 'Dash'."


@pytest.mark.parametrize(
    ("tool", "model", "fields", "message"),
    [
        pytest.param(
            remove_set,
            RemoveSetInput,
            {"set_name": "Nope"},
            "Set 'Nope' not found in datasource 'Sales'. Sets: none",
            id="remove-set",
        ),
        pytest.param(
            remove_dashboard_item,
            RemoveDashboardItemInput,
            {"dashboard_name": "Dash", "item_id": "99"},
            f"{_NO_ITEM} {_ITEMS_HINT}",
            id="remove-item",
        ),
        pytest.param(
            modify_dashboard_item,
            ModifyDashboardItemInput,
            {"dashboard_name": "Dash", "item_id": "99", "x": 0},
            f"{_NO_ITEM}\nAvailable: id=1 name=Sheet 2\n{_ITEMS_HINT}",
            id="modify-item",
        ),
        pytest.param(
            add_dashboard_item,
            AddDashboardItemInput,
            {"dashboard_name": "Dash", "item_type": "blank", "container_id": "99"},
            f"Item '99' not found on 'Dash'. {_ITEMS_HINT}",
            id="unknown-container",
        ),
    ],
)
def test_set_or_item_not_found(
    write_twb: WriteTwb,
    run_tool: RunTool,
    tool: Callable[..., Any],
    model: type[BaseModel],
    fields: dict[str, Any],
    message: str,
) -> None:
    path = write_twb(PLAIN_TWB)

    with _refused(message):
        run_tool(tool, model, file_path=str(path), **fields)


def test_remove_set_lists_the_sets(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(PLAIN_TWB)
    for name, member in (("East", "East"), ("West", "West")):
        run_tool(
            add_set,
            AddSetInput,
            file_path=str(path),
            set_name=name,
            field_name="Region",
            members=[member],
        )

    with _refused("Set 'Nope' not found in datasource 'Sales'. Sets: East, West"):
        run_tool(remove_set, RemoveSetInput, file_path=str(path), set_name="Nope")


_REMOVE_OTHERS = "Remove a set with remove_set, a parameter with remove_parameter."
_CHANGE_OTHERS = (
    "Change a set with modify_set, a group with modify_group, "
    "a parameter with modify_parameter, a bin with modify_field."
)
_OTHER_FIELDS = (
    "<column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' "
    "role='dimension' type='ordinal'>"
    "<calculation class='bin' decimals='0' formula='[Amount]' peg='0' size='5' />"
    "</column>"
    "<column caption='Region Group' datatype='string' name='[Region (group)]' "
    "role='dimension' type='nominal'>"
    "<calculation class='categorical-bin' column='[Region]' new-bin='true' />"
    "</column>"
    "<group caption='Core' name='[Core]' name-style='unqualified'>"
    "<groupfilter function='member' level='[Region]' member='&quot;West&quot;' />"
    "</group>"
)


@pytest.mark.parametrize(
    ("field_name", "message"),
    [
        pytest.param(
            name,
            f"Field '{name}' not found in datasource 'Sales'. "
            f"{_FIELDS_HINT} {_REMOVE_OTHERS}",
            id=kind,
        )
        for kind, name in (("set", "Core"), ("parameter", "Limit"))
    ]
    + [
        pytest.param(
            "Region",
            "'Region' is not a calculated field and cannot be removed. "
            "To hide it, use modify_field.",
            id="database-field",
        )
    ],
)
def test_remove_calculated_field_on_something_else(
    write_twb: WriteTwb, run_tool: RunTool, field_name: str, message: str
) -> None:
    path = _workbook_with_parameter(write_twb, run_tool)
    run_tool(
        add_set,
        AddSetInput,
        file_path=str(path),
        set_name="Core",
        field_name="Region",
        members=["West"],
    )

    with _refused(message):
        run_tool(
            remove_calculated_field,
            RemoveCalculatedFieldInput,
            file_path=str(path),
            field_name=field_name,
        )


def _not_calculated(name: str) -> str:
    return (
        f"'{name}' in datasource 'Sales' isn't a calculated field; only a "
        "calculated field's formula can be changed."
    )


def _unknown(name: str) -> str:
    return f"Unknown field '{name}' in datasource 'Sales'. {_FIELDS_HINT}"


@pytest.mark.parametrize(
    ("field_name", "message"),
    [
        pytest.param("Core", _not_calculated("Core"), id="set"),
        pytest.param("Region Group", _not_calculated("Region Group"), id="group"),
        pytest.param("Limit", _unknown("Limit"), id="parameter"),
        pytest.param("Amount (bin)", _not_calculated("Amount (bin)"), id="bin"),
    ],
)
def test_modify_calculated_field_on_something_else(
    write_twb: WriteTwb, run_tool: RunTool, field_name: str, message: str
) -> None:
    path = write_twb(
        PLAIN_TWB.replace("</datasource>", f"{_OTHER_FIELDS}</datasource>", 1)
    )

    with _refused(f"{message} {_CHANGE_OTHERS}"):
        run_tool(
            modify_calculated_field,
            ModifyCalculatedFieldInput,
            file_path=str(path),
            field_name=field_name,
            formula="1",
        )
