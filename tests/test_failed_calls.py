"""Tool calls that fail leave the cached workbook unchanged, and changes that succeed are stored."""

import asyncio
import inspect
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel

from tableau_local_mcp import state
from tableau_local_mcp.tools import (
    actions,
    calc_fields,
    dashboard_items,
    dashboard_layout,
    dashboards,
    field_organization,
    filters_worksheet,
    formatting,
    groups_bins,
    mark_properties,
    sets,
    sorts,
    workbook_format,
    worksheet_shelves,
    worksheets_combo,
    worksheets_create,
    worksheets_manage,
)
from tableau_local_mcp.twb_writer import workbook_bytes
from tableau_local_mcp.workbook_io import (
    _check_path,
    _parse_workbook,
    _parse_workbook_for_edit,
)

Tool = Callable[[Any], Coroutine[Any, Any, str]]
Call = tuple[Tool, type[BaseModel], dict[str, Any]]


def test_modify_workbook_format_header_font_only_is_a_change(
    rich_twb_path: Path,
) -> None:
    """A header font alone is a theme change: it is stored in the cache."""
    asyncio.run(
        workbook_format.modify_workbook_format(
            workbook_format.ModifyWorkbookFormatInput(
                file_path=str(rich_twb_path),
                header_font_name="Georgia",
            )
        )
    )

    tree = state.context.workbooks[_check_path(str(rich_twb_path))]
    assert (
        tree.find(
            ".//worksheet[@name='Sheet 1']//style-rule[@element='header']"
            "/format[@attr='font-family'][@value='Georgia']"
        )
        is not None
    )


def test_edit_copy_keeps_root_siblings(rich_twb_path: Path) -> None:
    """The copy a modifying tool edits serialises and saves byte for byte like the original.

    Tableau writes a build comment before <workbook>; a copy that dropped siblings of the
    root would lose it on save and change the unsaved-edits hash.
    """
    text = rich_twb_path.read_text(encoding="utf-8")
    rich_twb_path.write_text(
        text.replace("<workbook", "<!-- build 20261.26.0101.0000 -->\n<workbook", 1),
        encoding="utf-8",
    )
    path = str(rich_twb_path)
    original = _parse_workbook(path)

    edit_copy = _parse_workbook_for_edit(path)

    assert edit_copy is not original
    assert b"<!-- build 20261.26.0101.0000 -->" in etree.tostring(original)
    assert etree.tostring(edit_copy) == etree.tostring(original)
    source = rich_twb_path.read_bytes()
    saved = workbook_bytes(original, source)
    assert b"<!-- build 20261.26.0101.0000 -->" in saved
    assert workbook_bytes(edit_copy, source) == saved


class _DashboardRef(BaseModel):
    """A dashboard in a workbook."""

    file_path: str
    dashboard_name: str


async def _drop_dashboard_size(params: _DashboardRef) -> str:
    """Remove the dashboard's <size>, so a size call has to create one.

    Returns:
        "Removed size."
    """
    root = state.context.workbooks[_check_path(params.file_path)].getroot()
    dashboard = root.find(f".//dashboard[@name='{params.dashboard_name}']")
    assert dashboard is not None
    size = dashboard.find("size")
    assert size is not None
    dashboard.remove(size)
    return "Removed size."


DASHBOARD: Call = (
    dashboards.create_dashboard,
    dashboards.CreateDashboardInput,
    {"dashboard_name": "D", "worksheets": [{"worksheet_name": "Sheet 1"}]},
)
REGION_FILTER: Call = (
    filters_worksheet.add_worksheet_filter,
    filters_worksheet.AddWorksheetFilterInput,
    {
        "worksheet_name": "Sheet 1",
        "field_name": "Region",
        "values": ["East"],
        "data_source_name": "Sales",
    },
)
REGION_SORT: Call = (
    sorts.add_sort,
    sorts.AddSortInput,
    {
        "worksheet_name": "Sheet 1",
        "field_name": "Region",
        "direction": "ASC",
        "data_source_name": "Sales",
    },
)

CASES = [
    pytest.param(
        [],
        worksheets_combo.create_combo_chart,
        worksheets_combo.CreateComboChartInput,
        {
            "worksheet_name": "Combo",
            "data_source_name": "Sales",
            "dimensions": ["Nope"],
            "measure_1": "Amount",
            "measure_2": "Amount",
        },
        None,
        id="combo_chart",
    ),
    pytest.param(
        [DASHBOARD],
        dashboard_items.add_dashboard_item,
        dashboard_items.AddDashboardItemInput,
        {"dashboard_name": "D", "item_type": "bogus"},
        None,
        id="dashboard_item",
    ),
    pytest.param(
        [DASHBOARD],
        actions.add_action,
        actions.AddActionInput,
        {
            "dashboard_name": "D",
            "action_name": "Go",
            "action_type": "url",
            "source_worksheets": ["Sheet 1"],
        },
        None,
        id="action_url",
    ),
    pytest.param(
        [DASHBOARD],
        dashboard_layout.modify_dashboard_layout,
        dashboard_layout.ModifyDashboardLayoutInput,
        {
            "dashboard_name": "D",
            "layout": {"type": "vertical_container", "children": ["x"]},
        },
        None,
        id="layout",
    ),
    pytest.param(
        [REGION_FILTER],
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {**REGION_FILTER[2], "mode": "bogus"},
        None,
        id="filter_mode",
    ),
    pytest.param(
        [REGION_FILTER],
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {**REGION_FILTER[2], "filter_type": "bogus"},
        None,
        id="filter_type",
    ),
    pytest.param(
        [REGION_FILTER, REGION_SORT],
        sorts.add_sort,
        sorts.AddSortInput,
        {**REGION_SORT[2], "direction": "sideways"},
        None,
        id="sort",
    ),
    pytest.param(
        [],
        field_organization.add_alias,
        field_organization.AddAliasInput,
        {"data_source_name": "Sales", "field_name": "Region", "aliases": {"East": 1}},
        None,
        id="alias",
    ),
    pytest.param(
        [],
        field_organization.modify_hierarchy,
        field_organization.ModifyHierarchyInput,
        {
            "data_source_name": "Sales",
            "hierarchy_name": "H",
            "field_names": ["Region", "Nope"],
        },
        None,
        id="hierarchy",
    ),
    pytest.param(
        [],
        groups_bins.add_group,
        groups_bins.AddGroupInput,
        {
            "data_source_name": "Sales",
            "group_name": "G",
            "field_name": "Region",
            "groups": {"North": 1},
        },
        None,
        id="group",
    ),
    pytest.param(
        [
            (
                groups_bins.add_group,
                groups_bins.AddGroupInput,
                {
                    "data_source_name": "Sales",
                    "group_name": "G",
                    "field_name": "Region",
                    "groups": {"North": ["East"]},
                },
            )
        ],
        groups_bins.modify_group,
        groups_bins.ModifyGroupInput,
        {
            "data_source_name": "Sales",
            "field_name": "G",
            "remove_groups": ["Nope"],
        },
        None,
        id="change-group",
    ),
    pytest.param(
        [
            (
                worksheets_create.create_worksheet,
                worksheets_create.CreateWorksheetInput,
                {
                    "worksheet_name": "WS",
                    "data_source_name": "Sales",
                    "rows": ["Region"],
                    "columns": ["Amount"],
                },
            )
        ],
        worksheet_shelves.modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        {
            "worksheet_name": "WS",
            "data_source_name": "Sales",
            "columns": [],
            "add_rows": ["Nope"],
        },
        None,
        id="modify_shelves",
    ),
    pytest.param(
        [
            (
                worksheets_create.create_worksheet,
                worksheets_create.CreateWorksheetInput,
                {
                    "worksheet_name": "WS",
                    "data_source_name": "Sales",
                    "rows": ["Region"],
                },
            )
        ],
        worksheet_shelves.modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        {"worksheet_name": "WS", "rows": ["Region"]},
        "No change: the shelves of 'WS' already look like this.",
        id="modify_shelves-no_change",
    ),
    pytest.param(
        [DASHBOARD],
        dashboard_items.remove_dashboard_item,
        dashboard_items.RemoveDashboardItemInput,
        {"dashboard_name": "D", "item_id": "Nope"},
        None,
        id="remove_dashboard_item",
    ),
    pytest.param(
        [],
        sets.add_set,
        sets.AddSetInput,
        {"data_source_name": "Sales", "set_name": "S", "field_name": "Region"},
        None,
        id="set_empty",
    ),
    pytest.param(
        [
            (
                sets.add_set,
                sets.AddSetInput,
                {"set_name": "S", "field_name": "Region", "members": ["East"]},
            )
        ],
        sets.modify_set,
        sets.ModifySetInput,
        {"data_source_name": "Sales", "set_name": "S", "remove_members": ["Nope"]},
        None,
        id="modify_set_missing_member",
    ),
    pytest.param(
        [],
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {
            "worksheet_name": "Sheet 1",
            "mark_property": "bogus",
            "field_name": "Region",
            "data_source_name": "Sales",
        },
        None,
        id="encoding",
    ),
    pytest.param(
        [DASHBOARD, (_drop_dashboard_size, _DashboardRef, {"dashboard_name": "D"})],
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "D", "size_type": "bogus"},
        None,
        id="dashboard_size",
    ),
    pytest.param(
        [],
        worksheets_manage.modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "fit": "bogus"},
        None,
        id="worksheet_size",
    ),
    pytest.param(
        [],
        worksheets_manage.modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "sheet 1", "new_name": "Sheet 1"},
        "No change: worksheet 'Sheet 1' already looks like this.",
        id="modify_worksheet-no_change",
    ),
    pytest.param(
        [],
        groups_bins.add_bin,
        groups_bins.AddBinInput,
        {"data_source_name": "Sales", "field_name": "Amount", "bin_size": float("inf")},
        None,
        id="bin",
    ),
    pytest.param(
        [
            (
                workbook_format.modify_workbook_format,
                workbook_format.ModifyWorkbookFormatInput,
                {"background_color": "#000000"},
            )
        ],
        workbook_format.modify_workbook_format,
        workbook_format.ModifyWorkbookFormatInput,
        {},
        None,
        id="theme_no_settings",
    ),
    pytest.param(
        [],
        formatting.modify_axis,
        formatting.ModifyAxisInput,
        {"worksheet_name": "Sheet 1"},
        None,
        id="axis_no_changes",
    ),
    pytest.param(
        [],
        formatting.modify_worksheet_format,
        formatting.ModifyWorksheetFormatInput,
        {"worksheet_name": "Sheet 1"},
        None,
        id="format_no_changes",
    ),
    pytest.param(
        [],
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {
            "data_source_name": "Sales",
            "field_name": "Word",
            # A regex "\b" escaped only once in JSON arrives as a backspace.
            "formula": "REGEXP_MATCH([Region], '\b')",
            "data_type": "boolean",
        },
        None,
        id="control_char",
    ),
    pytest.param(
        [],
        calc_fields.modify_calculated_field,
        calc_fields.ModifyCalculatedFieldInput,
        {"data_source_name": "Sales", "field_name": "Region", "formula": "1"},
        None,
        id="modify_calc_not_calculated",
    ),
]


def _run(tool: Tool, model: type[BaseModel], args: dict[str, Any], path: str) -> str:
    return asyncio.run(tool(model(file_path=path, **args)))


@pytest.mark.parametrize(("setup", "tool", "model", "args", "expected"), CASES)
def test_failed_call_leaves_cache_unchanged(
    rich_twb_path: Path,
    setup: list[Call],
    tool: Tool,
    model: type[BaseModel],
    args: dict[str, Any],
    expected: str | None,
) -> None:
    """An error or "no changes" reply leaves the cached workbook byte for byte as it was."""
    path = str(rich_twb_path)
    for setup_tool, setup_model, setup_args in setup:
        _run(setup_tool, setup_model, setup_args, path)
    _parse_workbook(path)
    before = etree.tostring(state.context.workbooks[_check_path(path)])

    if expected is None:
        with pytest.raises(ToolFailure):
            _run(tool, model, args, path)
    else:
        assert _run(tool, model, args, path) == expected
    assert etree.tostring(state.context.workbooks[_check_path(path)]) == before


def test_modifying_tools_do_not_use_the_cached_tree(
    modifying_tools: dict[str, Callable[..., Any]],
) -> None:
    """Every tool that stores into the cache loads a copy, so a failure can't touch the cache."""
    for name, fn in modifying_tools.items():
        assert "_parse_workbook(" not in inspect.getsource(fn), (
            f"{name} edits the cache"
        )
    assert len(modifying_tools) >= 52
