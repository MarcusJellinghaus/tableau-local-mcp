"""Size budget of each reading tool's reply on the shared synthetic workbook.

A budget is the size the reply had when the tool was made compact, plus about 10 %,
so a reply that grows again fails here.
"""

from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

import pytest
from compact_workbook import build_compact_workbook
from pydantic import BaseModel

from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import (
    actions,
    analysis_visuals,
    calc_fields,
    dashboards,
    filters,
    hyper,
    parameters,
    sets,
    tooltips,
    workbook,
    worksheets_manage,
)

Tool = Callable[[Any], Coroutine[Any, Any, str]]

# tool name -> (tool, input model, fields beside filepath, budget in characters)
BUDGETS: dict[str, tuple[Tool, type[BaseModel], dict[str, Any], int]] = {
    "tableau_list_fields": (
        workbook.tableau_list_fields,
        DatasourceSelector,
        {},
        4_500,
    ),
    "tableau_list_calculated_fields": (
        calc_fields.tableau_list_calculated_fields,
        DatasourceSelector,
        {},
        550,
    ),
    "tableau_list_sets": (
        sets.tableau_list_sets,
        DatasourceSelector,
        {},
        105,
    ),
    "tableau_list_parameters": (
        parameters.tableau_list_parameters,
        parameters.ListParametersInput,
        {},
        112,
    ),
    "tableau_analyze_visuals": (
        analysis_visuals.tableau_analyze_visuals,
        analysis_visuals.AnalyzeVisualsInput,
        {},
        750,
    ),
    "tableau_list_filters": (
        filters.tableau_list_filters,
        filters.ListFiltersInput,
        {},
        112,
    ),
    "tableau_list_tooltips": (
        tooltips.tableau_list_tooltips,
        tooltips.ListTooltipsInput,
        {},
        48,
    ),
    "tableau_list_worksheets": (
        worksheets_manage.tableau_list_worksheets,
        worksheets_manage.ListWorksheetsInput,
        {},
        300,
    ),
    "tableau_list_dashboards": (
        dashboards.tableau_list_dashboards,
        dashboards.ListDashboardsInput,
        {},
        22,
    ),
    "tableau_list_actions": (
        actions.tableau_list_actions,
        actions.ListActionsInput,
        {},
        38,
    ),
}


@pytest.mark.parametrize("name", list(BUDGETS))
def test_reply_within_budget(
    name: str, tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    tool, model, fields, budget = BUDGETS[name]
    path = build_compact_workbook(tmp_path / "compact.twb")

    reply = run_tool(tool, model, filepath=str(path), **fields)

    assert len(reply) <= budget, (len(reply), reply)


# The Hyper tools read the credit_limit_hyper extract instead of the synthetic workbook.
HYPER_BUDGETS: dict[str, tuple[Tool, type[BaseModel], dict[str, Any], int]] = {
    "tableau_list_hyper_tables": (
        hyper.tableau_list_hyper_tables,
        hyper.HyperFileInput,
        {},
        76,
    ),
    "tableau_describe_hyper_table": (
        hyper.tableau_describe_hyper_table,
        hyper.HyperTableInput,
        {"schema_name": "public"},
        113,
    ),
    # 50 rows x 3 columns
    "tableau_query_hyper": (
        hyper.tableau_query_hyper,
        hyper.HyperQueryInput,
        {
            "sql": 'SELECT "Credit Limit", CAST("Credit Limit" AS DOUBLE PRECISION) / 3, '
            '\'abc\' FROM "public"."t"'
        },
        1_400,
    ),
}


@pytest.mark.parametrize("name", list(HYPER_BUDGETS))
def test_hyper_reply_within_budget(
    name: str, credit_limit_hyper: Path, run_tool: Callable[..., str]
) -> None:
    tool, model, fields, budget = HYPER_BUDGETS[name]
    if name == "tableau_query_hyper":
        hyper.enable_query_tool()

    reply = run_tool(tool, model, filepath=str(credit_limit_hyper), **fields)

    assert len(reply) <= budget, (len(reply), reply)
