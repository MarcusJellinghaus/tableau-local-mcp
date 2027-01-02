"""A ``MONTH(…)`` field is refused with the two spellings Tableau's months have."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    modify_shelves,
)
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    create_combo_chart,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _tree_hash

_NAMES = "list_fields shows the names."
_HINT = (
    " For all years added together (January to December) use 'mn:Order Date:ok';"
    " for a timeline, one point per month and year, 'tmn:Order Date:qk'."
)


def _hash(path: Path) -> object:
    tree = state.context.workbooks.get(_check_path(str(path)))
    return None if tree is None else _tree_hash(tree)


def _refused(
    run_tool: Callable[..., str],
    path: Path,
    tool: Callable[..., Any],
    model: type[BaseModel],
    **fields: Any,
) -> str:
    """Call a tool that must fail, check the workbook is unchanged, return the error."""
    saved = path.read_bytes()
    cached = _hash(path)
    with pytest.raises(ToolFailure) as caught:
        run_tool(tool, model, file_path=str(path), **fields)
    assert path.read_bytes() == saved
    assert _hash(path) == cached
    return str(caught.value)


def test_modify_shelves_hint(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], [])
    message = _refused(
        run_tool,
        path,
        modify_shelves,
        ModifyShelvesInput,
        worksheet_name="Sheet 1",
        columns=["MONTH(Order Date)"],
    )
    assert message == (
        f"Field 'MONTH(Order Date)' not found in datasource. {_NAMES}{_HINT}"
    )


def test_create_worksheet_lists_all_unresolved_fields(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], [])
    message = _refused(
        run_tool,
        path,
        create_worksheet,
        CreateWorksheetInput,
        worksheet_name="Months",
        columns=["MONTH(Order Date)", "Nope"],
    )
    assert message == (
        f"Could not resolve fields: MONTH(Order Date), Nope. {_NAMES}{_HINT}"
    )


@pytest.mark.parametrize("color", ["MONTH(Order Date)", "month([Order Date])"])
def test_create_worksheet_gives_the_hint_once_per_field(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str], color: str
) -> None:
    path = sheet_workbook(["Region"], [])
    message = _refused(
        run_tool,
        path,
        create_worksheet,
        CreateWorksheetInput,
        worksheet_name="Months",
        columns=["MONTH(Order Date)"],
        color=color,
    )
    assert message.endswith(f"{color}. {_NAMES}{_HINT}")
    assert message.count(_HINT) == 1


def test_create_worksheet_without_hint(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], [])
    message = _refused(
        run_tool,
        path,
        create_worksheet,
        CreateWorksheetInput,
        worksheet_name="Months",
        columns=["Nope"],
    )
    assert message == f"Could not resolve fields: Nope. {_NAMES}"


@pytest.mark.parametrize(
    ("fields", "start"),
    [
        (
            {"dimensions": ["MONTH(Order Date)"]},
            "Dimension field 'MONTH(Order Date)' could not be resolved.",
        ),
        (
            {"measure_1": "MONTH(Order Date)"},
            "Measure 'MONTH(Order Date)' could not be resolved.",
        ),
        (
            {"measure_2": "MONTH(Order Date)"},
            "Measure 'MONTH(Order Date)' could not be resolved.",
        ),
    ],
)
def test_create_combo_chart_hint(
    sheet_workbook: Callable[..., Path],
    run_tool: Callable[..., str],
    fields: dict[str, Any],
    start: str,
) -> None:
    path = sheet_workbook(["Region"], [])
    inputs = {
        "worksheet_name": "Combo",
        "dimensions": ["Region"],
        "measure_1": "Amount",
        "measure_2": "Amount",
        **fields,
    }
    message = _refused(
        run_tool, path, create_combo_chart, CreateComboChartInput, **inputs
    )
    assert message == f"{start} {_NAMES}{_HINT}"


@pytest.mark.parametrize("field", ["mn:Order Date:ok", "tmn:Order Date:qk"])
def test_hinted_spelling_works(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str], field: str
) -> None:
    path = sheet_workbook(["Region"], [])
    reply = run_tool(
        modify_shelves,
        ModifyShelvesInput,
        file_path=str(path),
        worksheet_name="Sheet 1",
        columns=[field],
    )
    assert reply.startswith("Modified shelves of 'Sheet 1'.")


def test_field_named_like_the_function_is_used(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], [])
    tree = state.context.workbooks[_check_path(str(path))]
    datasource = tree.find("./datasources/datasource")
    assert datasource is not None
    datasource.append(
        etree.fromstring(
            "<column caption='MONTH(Order Date)' datatype='string' name='[Label]'"
            " role='dimension' type='nominal' />"
        )
    )
    run_tool(
        modify_shelves,
        ModifyShelvesInput,
        file_path=str(path),
        worksheet_name="Sheet 1",
        columns=["MONTH(Order Date)"],
    )
    tree = state.context.workbooks[_check_path(str(path))]
    assert "[none:Label:nk]" in (
        tree.findtext("./worksheets/worksheet/table/cols") or ""
    )
