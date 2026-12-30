"""Shelves: neighbouring fields with an axis get one axis each (+), the rest is nested (/)."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    tableau_modify_shelves,
)
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    tableau_create_combo_chart,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

_REGION = "[federated.sales].[none:Region:nk]"
_AMOUNT = "[federated.sales].[sum:Amount:qk]"
_RATIO = "[federated.sales].[usr:Calculation_1:qk]"


def _shelf(path: Path, sheet: str, tag: str) -> str | None:
    root: etree._Element = state.context.workbooks[_check_path(str(path))].getroot()
    return root.findtext(f".//worksheet[@name='{sheet}']/table/{tag}")


@pytest.mark.parametrize("tag", ["rows", "cols"])
def test_create_joins_measures_after_a_dimension(
    write_twb: Callable[[str], Path], run_tool: RunTool, tag: str
) -> None:
    path = write_twb(BASE_TWB)
    fields = {tag: ["Region", "Amount", "Profit Ratio"]}
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="New",
        **fields,
    )
    assert _shelf(path, "New", tag) == f"({_REGION} / ({_AMOUNT} + {_RATIO}))"


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        (["Amount", "Profit Ratio"], f"({_AMOUNT} + {_RATIO})"),
        (["Amount", "Amount"], f"({_AMOUNT} + {_AMOUNT})"),
        (
            ["sum:Amount:ok", "Amount"],
            f"([federated.sales].[sum:Amount:ok] / {_AMOUNT})",
        ),
        (
            ["tmn:Order Date:qk", "Amount"],
            f"([federated.sales].[tmn:Order Date:qk] + {_AMOUNT})",
        ),
    ],
    ids=["only_measures", "same_measure_twice", "discrete_measure", "continuous_date"],
)
def test_create_joins_only_fields_with_an_axis(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    rows: list[str],
    expected: str,
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="New",
        rows=rows,
    )
    assert _shelf(path, "New", "rows") == expected


def test_rows_join_a_numeric_parameter_to_a_measure(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_modify_shelves,
        ModifyShelvesInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        rows=["Amount", "[Parameters].[Threshold]"],
    )
    assert (
        _shelf(path, "Sheet 1", "rows") == f"({_AMOUNT} + [Parameters].[Parameter 1])"
    )


def test_combo_nests_continuous_dates_on_columns(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_create_combo_chart,
        CreateComboChartInput,
        filepath=str(path),
        worksheet_name="Combo",
        dimensions=["tmn:Order Date:qk", "tyr:Order Date:qk"],
        measure_1="Amount",
        measure_2="Profit Ratio",
    )
    assert _shelf(path, "Combo", "cols") == (
        "([federated.sales].[tmn:Order Date:qk] / [federated.sales].[tyr:Order Date:qk])"
    )


_OD = "[federated.sales].[none:Order Date:ok]"


def _modify(path: Path, run_tool: RunTool, **args: object) -> None:
    run_tool(
        tableau_modify_shelves,
        ModifyShelvesInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        **args,
    )


@pytest.mark.parametrize(
    ("calls", "expected"),
    [
        (
            [["Amount"], ["Profit Ratio"]],
            f"({_OD} / ({_AMOUNT} + {_RATIO}))",
        ),
        (
            [["Amount"], ["Profit Ratio"], ["Region"]],
            f"(({_OD} / ({_AMOUNT} + {_RATIO})) / {_REGION})",
        ),
        (
            [["Amount"], ["Profit Ratio", "Region"]],
            f"(({_OD} / ({_AMOUNT} + {_RATIO})) / {_REGION})",
        ),
    ],
    ids=["measure_added", "dimension_added_after", "measure_and_dimension"],
)
def test_modify_joins_measures_to_the_end_of_the_shelf(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    calls: list[list[str]],
    expected: str,
) -> None:
    path = write_twb(BASE_TWB)
    for rows in calls:
        _modify(path, run_tool, add_rows=rows)
    assert _shelf(path, "Sheet 2", "rows") == expected


def test_modify_joins_measures_on_a_replaced_shelf(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _modify(path, run_tool, columns=["Amount", "Profit Ratio"])
    assert _shelf(path, "Sheet 2", "cols") == f"({_AMOUNT} + {_RATIO})"


def test_add_columns_joins_measures_on_an_empty_shelf(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _modify(path, run_tool, columns=[])
    _modify(path, run_tool, add_columns=["Amount", "Profit Ratio"])
    assert _shelf(path, "Sheet 2", "cols") == f"({_AMOUNT} + {_RATIO})"
