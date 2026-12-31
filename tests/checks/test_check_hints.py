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
from tableau_local_mcp.tools.actions import RemoveActionInput, tableau_remove_action
from tableau_local_mcp.tools.calc_fields import (
    ModifyCalculatedFieldInput,
    tableau_modify_calculated_field,
)
from tableau_local_mcp.tools.dashboards import (
    ModifyDashboardInput,
    tableau_modify_dashboard,
)
from tableau_local_mcp.tools.encodings import (
    AddEncodingInput,
    RemoveEncodingInput,
    tableau_add_encoding,
    tableau_remove_encoding,
)
from tableau_local_mcp.tools.field_properties import (
    SetFieldPropertiesInput,
    tableau_set_field_properties,
)
from tableau_local_mcp.tools.filters_datasource import (
    RemoveDatasourceFilterInput,
    tableau_remove_datasource_filter,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddRelativeDateFilterInput,
    RemoveWorksheetFilterInput,
    tableau_add_relative_date_filter,
    tableau_remove_worksheet_filter,
)
from tableau_local_mcp.tools.sorts import (
    AddSortInput,
    RemoveSortInput,
    tableau_add_sort,
    tableau_remove_sort,
)
from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    tableau_modify_shelves,
)
from tableau_local_mcp.tools.worksheets_manage import (
    ModifyWorksheetInput,
    tableau_modify_worksheet,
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
    run_tool(tool, model, filepath=str(path), **fields)
    root = state.context.workbooks[_check_path(str(path))].getroot()
    found = check_root(root, read_package(path)[1])
    assert [f for f in found if f.kind == kind] == []


def _hinted(kind: str, tool: Callable[..., Any]) -> None:
    assert HINTS[kind].split()[0] == tool.__name__


def test_formula(damage: Damage, run_tool: RunTool) -> None:
    _hinted("formula", tableau_modify_calculated_field)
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
        tableau_modify_calculated_field,
        ModifyCalculatedFieldInput,
        field_name="A",
        new_formula="SUM([Amount])",
    )


def test_shelf(damage: Damage, run_tool: RunTool) -> None:
    _hinted("shelf", tableau_modify_shelves)
    path = damage((ROWS, f"<rows>[{DS}].[none:Region:nk]</rows>"))
    _repaired(
        path,
        "shelf",
        run_tool,
        tableau_modify_shelves,
        ModifyShelvesInput,
        rows=[],
        **SHEET,
    )


def test_filter(damage_rich: Damage, run_tool: RunTool) -> None:
    _hinted("filter", tableau_remove_worksheet_filter)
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
        tableau_remove_worksheet_filter,
        RemoveWorksheetFilterInput,
        field_name="Region",
        **SHEET,
    )


def test_encoding(damage: Damage, run_tool: RunTool) -> None:
    _hinted("encoding", tableau_remove_encoding)
    path = damage((".[Multiple Values]", ".[sum:Gone:qk]"))
    _repaired(
        path,
        "encoding",
        run_tool,
        tableau_remove_encoding,
        RemoveEncodingInput,
        encoding_type="text",
        **SHEET,
    )


def test_action(damage_rich: Damage, run_tool: RunTool) -> None:
    _hinted("action", tableau_remove_action)
    path = damage_rich(("name='target' value='Dash'", "name='target' value='Gone'"))
    _repaired(
        path,
        "action",
        run_tool,
        tableau_remove_action,
        RemoveActionInput,
        action_name="Filter",
    )


def test_manifest(damage: Damage, run_tool: RunTool) -> None:
    _hinted("manifest", tableau_add_sort)
    sort = f"<natural-sort column='[{DS}].[none:Product:nk]' direction='ASC' />"
    path = damage((VIEW_END, f"{VIEW_END}{sort}"))
    _repaired(
        path,
        "manifest",
        run_tool,
        tableau_add_sort,
        AddSortInput,
        field_name="Product",
        direction="ASC",
        **SHEET,
    )


def test_date_filter(damage: Damage, run_tool: RunTool) -> None:
    _hinted("date-filter", tableau_add_relative_date_filter)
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
        tableau_add_relative_date_filter,
        AddRelativeDateFilterInput,
        field_name="Order Date",
        period_type="months",
        range_type="current",
        **SHEET,
    )


def test_heatmap(damage: Damage, run_tool: RunTool) -> None:
    _hinted("heatmap", tableau_modify_worksheet)
    path = damage(("<mark class='Automatic' />", "<mark class='Heatmap' />"))
    _repaired(
        path,
        "heatmap",
        run_tool,
        tableau_modify_worksheet,
        ModifyWorksheetInput,
        mark_type="Density",
        **SHEET,
    )


def test_dashboard_size(damage_rich: Damage, run_tool: RunTool) -> None:
    _hinted("dashboard-size", tableau_modify_dashboard)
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
        tableau_modify_dashboard,
        ModifyDashboardInput,
        dashboard_name="Dash",
        size_type="range",
        min_width=800,
        min_height=600,
    )


def test_sort(damage: Damage, run_tool: RunTool) -> None:
    _hinted("sort", tableau_remove_sort)
    sort = f"<natural-sort column='[{DS}].[none:Gone:nk]' direction='ASC' />"
    manifest = "<document-format-change-manifest>"
    path = damage(
        (VIEW_END, f"{VIEW_END}{sort}"), (manifest, f"{manifest}<SortTagCleanup />")
    )
    _repaired(
        path,
        "sort",
        run_tool,
        tableau_remove_sort,
        RemoveSortInput,
        field_name="Gone",
        **SHEET,
    )


def test_datasource_filter(damage: Damage, run_tool: RunTool) -> None:
    _hinted("datasource-filter", tableau_remove_datasource_filter)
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
        tableau_remove_datasource_filter,
        RemoveDatasourceFilterInput,
        field_name="Gone",
    )


def test_hidden_field(damage: Damage, run_tool: RunTool) -> None:
    _hinted("hidden-field", tableau_set_field_properties)
    column = (
        "<column datatype='string' hidden='true' name='[Product]' role='dimension'"
        " type='nominal' />"
    )
    path = damage(("<extract count", f"{column}<extract count"))
    _repaired(
        path,
        "hidden-field",
        run_tool,
        tableau_set_field_properties,
        SetFieldPropertiesInput,
        field_name="Product",
        hidden=False,
    )


def test_tooltip_dimension(damage: Damage, run_tool: RunTool) -> None:
    _hinted("tooltip-dimension", tableau_add_encoding)
    tooltip = f"<tooltip column='[{DS}].[none:Product:nk]' />"
    path = damage(("<encodings>", f"<encodings>{tooltip}"))
    _repaired(
        path,
        "tooltip-dimension",
        run_tool,
        tableau_add_encoding,
        AddEncodingInput,
        encoding_type="tooltip",
        field_name="Product",
        **SHEET,
    )


def test_tooltip_unsupported(damage: Damage, run_tool: RunTool) -> None:
    _hinted("tooltip-unsupported", tableau_remove_encoding)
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
        tableau_remove_encoding,
        RemoveEncodingInput,
        encoding_type="tooltip",
        **SHEET,
    )


@pytest.mark.parametrize("kind", ["zone", "window", "simple-id"])
def test_zone_and_window_have_no_hint(kind: str) -> None:
    assert kind not in HINTS
