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

from tableau_local_mcp.tools import (
    actions,
    describe_workbook,
    extracts,
    filters,
    parameters,
    sets,
    tooltips,
    workbook,
)
from tableau_local_mcp.tools.sets import ListSetsInput

Tool = Callable[[Any], Coroutine[Any, Any, str]]

# tool name -> (tool, input model, fields beside file_path, budget in characters)
BUDGETS: dict[str, tuple[Tool, type[BaseModel], dict[str, Any], int]] = {
    "list_fields": (
        workbook.list_fields,
        workbook.ListFieldsInput,
        {},
        4_500,
    ),
    "list_sets": (
        sets.list_sets,
        ListSetsInput,
        {},
        105,
    ),
    "list_parameters": (
        parameters.list_parameters,
        parameters.ListParametersInput,
        {},
        112,
    ),
    "describe_workbook": (
        describe_workbook.describe_workbook,
        describe_workbook.DescribeWorkbookInput,
        {},
        960,
    ),
    "list_filters": (
        filters.list_filters,
        filters.ListFiltersInput,
        {},
        112,
    ),
    "list_tooltips": (
        tooltips.list_tooltips,
        tooltips.ListTooltipsInput,
        {},
        48,
    ),
    "list_actions": (
        actions.list_actions,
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

    reply = run_tool(tool, model, file_path=str(path), **fields)

    assert len(reply) <= budget, (len(reply), reply)


# The Hyper tools read the credit_limit_hyper extract instead of the synthetic workbook.
HYPER_BUDGETS: dict[str, tuple[Tool, type[BaseModel], dict[str, Any], int]] = {
    "list_extract_tables": (
        extracts.list_extract_tables,
        extracts.ListExtractTablesInput,
        {},
        76,
    ),
    "describe_extract_table": (
        extracts.describe_extract_table,
        extracts.DescribeExtractTableInput,
        {"schema_name": "public"},
        113,
    ),
    # 50 rows x 3 columns
    "query_extract": (
        extracts.query_extract,
        extracts.QueryExtractInput,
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
    if name == "query_extract":
        extracts.enable_query_tool()

    reply = run_tool(tool, model, file_path=str(credit_limit_hyper), **fields)

    assert len(reply) <= budget, (len(reply), reply)
