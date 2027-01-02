"""Each repair hint names a tool that removes the finding it is given for."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from check_samples import DS, ROWS, Damage
from pydantic import BaseModel

from tableau_local_mcp import state
from tableau_local_mcp.checks.read import read_package
from tableau_local_mcp.checks.report import HINTS
from tableau_local_mcp.checks.run import check_file, check_root
from tableau_local_mcp.tools.actions import RemoveActionInput, remove_action
from tableau_local_mcp.tools.calc_fields import (
    ModifyCalculatedFieldInput,
    modify_calculated_field,
)
from tableau_local_mcp.tools.dashboards import (
    ModifyDashboardInput,
    modify_dashboard,
)
from tableau_local_mcp.tools.field_properties import (
    ModifyFieldInput,
    modify_field,
)
from tableau_local_mcp.tools.filters_data_source import (
    RemoveDataSourceFilterInput,
    remove_data_source_filter,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddRelativeDateFilterInput,
    RemoveWorksheetFilterInput,
    add_relative_date_filter,
    remove_worksheet_filter,
)
from tableau_local_mcp.tools.mark_properties import (
    AddMarkPropertyInput,
    RemoveMarkPropertyInput,
    add_mark_property,
    remove_mark_property,
)
from tableau_local_mcp.tools.sorts import (
    AddSortInput,
    RemoveSortInput,
    add_sort,
    remove_sort,
)
from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    modify_shelves,
)
from tableau_local_mcp.tools.worksheets_manage import (
    ModifyWorksheetInput,
    modify_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SHEET = {"worksheet_name": "Sheet 1"}
VIEW_END = "</datasource-dependencies>"


def _repaired(
    path: Path,
    kind: str,
    run_tool: RunTool,
    tool: Callable[..., Any],
    model: type[BaseModel],
    **fields: Any,
) -> None:
    """Assert the file has a finding of kind, and the cached tree none after the tool."""
    assert any(f.kind == kind for f in check_file(path)), kind
    run_tool(tool, model, file_path=str(path), **fields)
    root = state.context.workbooks[_check_path(str(path))].getroot()
    found = check_root(root, read_package(path)[1])
    assert [f for f in found if f.kind == kind] == []


def _hinted(kind: str, tool: Callable[..., Any]) -> None:
    assert HINTS[kind].split()[0] == tool.__name__


def test_formula(damage: Damage, run_tool: RunTool) -> None:
    _hinted("formula", modify_calculated_field)
    column = (
        "<column caption='A' datatype='real' name='[Calculation_A]' role='measure'"
        " type='quantitative'><calculation class='tableau' formula='SUM([Gone])' />"
        "</column>"
    )
    path = damage(("<extract count", f"{column}<extract count"))
    _repaired(
        path,
        "formula",
        run_tool,
        modify_calculated_field,
        ModifyCalculatedFieldInput,
        field_name="A",
        formula="SUM([Amount])",
    )


def test_shelf(damage: Damage, run_tool: RunTool) -> None:
    _hinted("shelf", modify_shelves)
    path = damage((ROWS, f"<rows>[{DS}].[none:Region:nk]</rows>"))
    _repaired(
        path,
        "shelf",
        run_tool,
        modify_shelves,
        ModifyShelvesInput,
        rows=[],
        **SHEET,
    )


def test_filter(damage_rich: Damage, run_tool: RunTool) -> None:
    _hinted("filter", remove_worksheet_filter)
    path = damage_rich(
        (
            f"<filter class='categorical' column='[{DS}].[none:Product:nk]'",
            f"<filter class='categorical' column='[{DS}].[none:Region:nk]'",
        )
    )
    _repaired(
        path,
        "filter",
        run_tool,
        remove_worksheet_filter,
        RemoveWorksheetFilterInput,
        field_name="Region",
        **SHEET,
    )


def test_encoding(damage: Damage, run_tool: RunTool) -> None:
    _hinted("encoding", remove_mark_property)
    path = damage((".[Multiple Values]", ".[sum:Gone:qk]"))
    _repaired(
        path,
        "encoding",
        run_tool,
        remove_mark_property,
        RemoveMarkPropertyInput,
        mark_property="text",
        **SHEET,
    )


def test_action(damage_rich: Damage, run_tool: RunTool) -> None:
    _hinted("action", remove_action)
    path = damage_rich(("name='target' value='Dash'", "name='target' value='Gone'"))
    _repaired(
        path,
        "action",
        run_tool,
        remove_action,
        RemoveActionInput,
        action_name="Filter",
    )


def test_manifest(damage: Damage, run_tool: RunTool) -> None:
    _hinted("manifest", add_sort)
    sort = f"<natural-sort column='[{DS}].[none:Product:nk]' direction='ASC' />"
    path = damage((VIEW_END, f"{VIEW_END}{sort}"))
    _repaired(
        path,
        "manifest",
        run_tool,
        add_sort,
        AddSortInput,
        field_name="Product",
        direction="ASC",
        **SHEET,
    )


def test_date_filter(damage: Damage, run_tool: RunTool) -> None:
    _hinted("date-filter", add_relative_date_filter)
    # The column has the field and derivation the tool writes, so the tool replaces it.
    date_filter = (
        f"<filter class='relative-date' column='[{DS}].[none:Order Date:qk]'"
        " first-period='0' include-future='true' include-null='false'"
        " last-period='0' period-type-v2='month' />"
    )
    path = damage((VIEW_END, f"{VIEW_END}{date_filter}"))
    _repaired(
        path,
        "date-filter",
        run_tool,
        add_relative_date_filter,
        AddRelativeDateFilterInput,
        field_name="Order Date",
        period_type="months",
        range_type="current",
        **SHEET,
    )


def test_heatmap(damage: Damage, run_tool: RunTool) -> None:
    _hinted("heatmap", modify_worksheet)
    path = damage(("<mark class='Automatic' />", "<mark class='Heatmap' />"))
    _repaired(
        path,
        "heatmap",
        run_tool,
        modify_worksheet,
        ModifyWorksheetInput,
        mark_type="Density",
        **SHEET,
    )


def test_dashboard_size(damage_rich: Damage, run_tool: RunTool) -> None:
    _hinted("dashboard-size", modify_dashboard)
    path = damage_rich(
        (
            "<size maxheight='800' maxwidth='1000' minheight='800' minwidth='1000' />",
            "<size minwidth='800' sizing-mode='range' />",
        )
    )
    _repaired(
        path,
        "dashboard-size",
        run_tool,
        modify_dashboard,
        ModifyDashboardInput,
        dashboard_name="Dash",
        size_type="range",
        min_width=800,
        min_height=600,
    )


def test_sort(damage: Damage, run_tool: RunTool) -> None:
    _hinted("sort", remove_sort)
    sort = f"<natural-sort column='[{DS}].[none:Gone:nk]' direction='ASC' />"
    manifest = "<document-format-change-manifest>"
    path = damage(
        (VIEW_END, f"{VIEW_END}{sort}"), (manifest, f"{manifest}<SortTagCleanup />")
    )
    _repaired(
        path,
        "sort",
        run_tool,
        remove_sort,
        RemoveSortInput,
        field_name="Gone",
        **SHEET,
    )


def test_datasource_filter(damage: Damage, run_tool: RunTool) -> None:
    _hinted("datasource-filter", remove_data_source_filter)
    graph = "<object-graph>"
    datasource_filter = (
        "<filter class='categorical' column='[Gone]'>"
        "<groupfilter function='level-members' level='[Region]' /></filter>"
    )
    path = damage((graph, f"{datasource_filter}{graph}"))
    _repaired(
        path,
        "datasource-filter",
        run_tool,
        remove_data_source_filter,
        RemoveDataSourceFilterInput,
        field_name="Gone",
    )


def test_hidden_field(damage: Damage, run_tool: RunTool) -> None:
    _hinted("hidden-field", modify_field)
    column = (
        "<column datatype='string' hidden='true' name='[Product]' role='dimension'"
        " type='nominal' />"
    )
    path = damage(("<extract count", f"{column}<extract count"))
    _repaired(
        path,
        "hidden-field",
        run_tool,
        modify_field,
        ModifyFieldInput,
        field_name="Product",
        hidden=False,
    )


def test_tooltip_dimension(damage: Damage, run_tool: RunTool) -> None:
    _hinted("tooltip-dimension", add_mark_property)
    tooltip = f"<tooltip column='[{DS}].[none:Product:nk]' />"
    path = damage(("<encodings>", f"<encodings>{tooltip}"))
    _repaired(
        path,
        "tooltip-dimension",
        run_tool,
        add_mark_property,
        AddMarkPropertyInput,
        mark_property="tooltip",
        field_name="Product",
        **SHEET,
    )


def test_tooltip_unsupported(damage: Damage, run_tool: RunTool) -> None:
    _hinted("tooltip-unsupported", remove_mark_property)
    tooltip = f"<tooltip column='[{DS}].[tmn:Order Date:ok]' />"
    instance = (
        "<column-instance column='[Order Date]' derivation='Month-Trunc'"
        " name='[tmn:Order Date:ok]' pivot='key' type='ordinal' />"
    )
    path = damage(
        ("<encodings>", f"<encodings>{tooltip}"), (VIEW_END, f"{instance}{VIEW_END}")
    )
    _repaired(
        path,
        "tooltip-unsupported",
        run_tool,
        remove_mark_property,
        RemoveMarkPropertyInput,
        mark_property="tooltip",
        **SHEET,
    )


@pytest.mark.parametrize("kind", ["zone", "window", "simple-id"])
def test_zone_and_window_have_no_hint(kind: str) -> None:
    assert kind not in HINTS
