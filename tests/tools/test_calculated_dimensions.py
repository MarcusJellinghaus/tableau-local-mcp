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
