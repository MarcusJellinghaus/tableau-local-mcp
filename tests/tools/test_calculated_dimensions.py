"""A calculated text or yes/no field is written on a sheet in the form Tableau draws."""

from collections.abc import Callable
from pathlib import Path

import pytest
from compact_workbook import build_compact_workbook

from tableau_local_mcp import state
from tableau_local_mcp.tools.calc_fields import (
    AddCalculatedFieldInput,
    add_calculated_field,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    add_worksheet_filter,
)
from tableau_local_mcp.tools.sorts import AddSortInput, add_sort
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]


@pytest.mark.parametrize(
    ("formula", "data_type", "prefix", "derivation"),
    [
        (
            "IF RANK(SUM([Amount])) <= 2 THEN 'top' ELSE 'other' END",
            "string",
            "usr",
            "User",
        ),
        ("RANK(SUM([Amount])) = 1", "boolean", "usr", "User"),
        ("IF SUM([Amount]) > 5 THEN 'big' ELSE 'small' END", "string", "usr", "User"),
        ("IF [Amount] > 5 THEN 'big' ELSE 'small' END", "string", "none", "None"),
    ],
    ids=["table-calc-text", "table-calc-boolean", "aggregated-text", "row-level-text"],
)
def test_calculated_dimension_prefix(
    run_tool: RunTool,
    tmp_path: Path,
    formula: str,
    data_type: str,
    prefix: str,
    derivation: str,
) -> None:
    """Tableau leaves a sheet empty when an aggregated dimension is written ``none:``."""
    path = build_compact_workbook(tmp_path / "calc.twb", fields=4, calcs=0, sheets=0)
    run_tool(
        add_calculated_field,
        AddCalculatedFieldInput,
        file_path=str(path),
        field_name="Band",
        formula=formula,
        data_type=data_type,
    )
    run_tool(
        create_worksheet,
        CreateWorksheetInput,
        file_path=str(path),
        worksheet_name="New",
        rows=["Region", "Band"],
        columns=["Amount"],
        color="Band",
    )
    root = state.context.workbooks[_check_path(str(path))].getroot()
    sheet = root.find("./worksheets/worksheet[@name='New']")
    assert sheet is not None
    name = f"[{prefix}:Calculation_Band:nk]"
    ref = f"[federated.sales].{name}"
    assert ref in sheet.findtext("table/rows", "")
    assert [c.get("column") for c in sheet.iter("color")] == [ref]
    instance = sheet.find(f".//column-instance[@name='{name}']")
    assert instance is not None
    assert instance.get("derivation") == derivation


@pytest.mark.parametrize(
    ("formula", "data_type", "value"),
    [
        ("IF SUM([Amount]) > 5 THEN 'big' ELSE 'small' END", "string", "big"),
        ("SUM([Amount]) > 5", "boolean", "true"),
    ],
    ids=["text", "boolean"],
)
@pytest.mark.parametrize(
    ("tool", "model", "args", "tags"),
    [
        (add_sort, AddSortInput, {}, ("natural-sort",)),
        (add_worksheet_filter, AddWorksheetFilterInput, {}, ("filter",)),
    ],
    ids=["sort", "filter"],
)
def test_an_old_none_entry_is_replaced(
    run_tool: RunTool,
    tmp_path: Path,
    formula: str,
    data_type: str,
    value: str,
    tool: Callable[..., object],
    model: type,
    args: dict[str, object],
    tags: tuple[str, ...],
) -> None:
    """A ``none:`` sort or filter in a file shows a broken sheet, so a new one replaces it."""
    path = build_compact_workbook(tmp_path / "calc.twb", fields=4, calcs=0, sheets=0)
    run_tool(
        add_calculated_field,
        AddCalculatedFieldInput,
        file_path=str(path),
        field_name="Band",
        formula=formula,
        data_type=data_type,
    )
    run_tool(
        create_worksheet,
        CreateWorksheetInput,
        file_path=str(path),
        worksheet_name="New",
        rows=["Band"],
        columns=["Amount"],
    )
    if tool is add_worksheet_filter:
        args = {"values": [value]}
    call = {"file_path": str(path), "worksheet_name": "New", "field_name": "Band"}
    run_tool(tool, model, **call, **args)

    def entries() -> list[str]:
        root = state.context.workbooks[_check_path(str(path))].getroot()
        sheet = root.find("./worksheets/worksheet[@name='New']")
        assert sheet is not None
        return [e.get("column", "") for e in sheet.iter(*tags)]

    new_ref = "[federated.sales].[usr:Calculation_Band:nk]"
    assert entries() == [new_ref]
    root = state.context.workbooks[_check_path(str(path))].getroot()
    for element in root.iter(*tags):
        element.set("column", new_ref.replace("usr:", "none:"))

    run_tool(tool, model, **call, **args)

    assert entries() == [new_ref]
