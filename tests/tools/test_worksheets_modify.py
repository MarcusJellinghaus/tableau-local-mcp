"""tableau_reorder_shelves resolves every field or changes nothing; shelf nesting; mark types."""

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheets_modify import (
    ModifyWorksheetInput,
    ReorderShelvesInput,
    SetMarkTypeInput,
    tableau_modify_worksheet,
    tableau_reorder_shelves,
    tableau_set_mark_type,
)
from tableau_local_mcp.workbook_io import _check_path

REGION = "[federated.sales].[none:Region:nk]"
AMOUNT = "[federated.sales].[sum:Amount:qk]"
ORDER_DATE = "[federated.sales].[none:Order Date:ok]"


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns."""
    return sheet_workbook(["Amount"], ["Region"])


def _reorder(path: Path, **shelves: list[str]) -> str:
    params = ReorderShelvesInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", **shelves}
    )
    reply: str = asyncio.run(tableau_reorder_shelves(params))
    return reply


def _shelf_text(path: Path, shelf: str) -> str | None:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    elem = root.find(f".//worksheet[@name='Sheet 1']/table/{shelf}")
    assert elem is not None
    return elem.text


def test_plain_name_resolves_to_qualified_ref(workbook: Path) -> None:
    reply = _reorder(workbook, rows=["Region"])
    assert "Reordered shelves" in reply
    assert _shelf_text(workbook, "rows") == REGION


def test_two_fields_on_one_shelf_are_nested(workbook: Path) -> None:
    _reorder(workbook, rows=["Region", "Amount"])
    assert _shelf_text(workbook, "rows") == f"({REGION} / {AMOUNT})"


@pytest.mark.parametrize(
    "shelves",
    [
        {"rows": ["X"]},
        {"rows": ["Region"], "cols": ["X"]},
    ],
)
def test_unknown_field_is_an_error_and_changes_nothing(
    workbook: Path, shelves: dict[str, list[str]]
) -> None:
    reply = _reorder(workbook, **shelves)
    assert reply == "Error: Field 'X' not found in datasource."
    assert _shelf_text(workbook, "rows") == AMOUNT
    assert _shelf_text(workbook, "cols") == REGION


def test_bracketed_plain_name_resolves(workbook: Path) -> None:
    reply = _reorder(workbook, rows=["[Region]"])
    assert "Reordered shelves" in reply
    assert _shelf_text(workbook, "rows") == REGION


def test_qualified_ref_of_existing_field_is_kept(workbook: Path) -> None:
    _reorder(workbook, rows=[REGION, AMOUNT])
    assert _shelf_text(workbook, "rows") == f"({REGION} / {AMOUNT})"


@pytest.mark.parametrize(
    "field",
    [
        "[Nope]",
        "[federated.sales].[none:Nope:nk]",
        "[federated.other].[none:Region:nk]",
    ],
)
def test_unknown_bracketed_field_is_an_error_and_changes_nothing(
    workbook: Path, field: str
) -> None:
    reply = _reorder(workbook, rows=[field])
    assert reply == f"Error: Field '{field}' not found in datasource."
    assert _shelf_text(workbook, "rows") == AMOUNT
    assert _shelf_text(workbook, "cols") == REGION


def test_empty_rows_clear_the_shelf(workbook: Path) -> None:
    reply = _reorder(workbook, rows=[])
    assert "Reordered shelves" in reply
    assert _shelf_text(workbook, "rows") is None
    assert _shelf_text(workbook, "cols") == REGION


def test_add_rows_to_nested_shelf_nests_again(workbook: Path) -> None:
    _reorder(workbook, rows=["Amount", "Region"])
    params = ModifyWorksheetInput.model_validate(
        {
            "filepath": str(workbook),
            "worksheet_name": "Sheet 1",
            "add_rows": ["Order Date"],
        }
    )
    reply = asyncio.run(tableau_modify_worksheet(params))

    assert "Added to Rows: Order Date" in reply, reply
    assert _shelf_text(workbook, "rows") == f"(({AMOUNT} / {REGION}) / {ORDER_DATE})"


def test_set_mark_type_unknown_type_is_an_error_and_changes_nothing(
    workbook: Path,
) -> None:
    tree = state.context.workbooks[_check_path(str(workbook))]
    before = etree.tostring(tree)
    params = SetMarkTypeInput.model_validate(
        {"filepath": str(workbook), "worksheet_name": "Sheet 1", "mark_type": "Blob"}
    )
    reply = asyncio.run(tableau_set_mark_type(params))
    assert reply.startswith("Error: Invalid mark type 'Blob'"), reply
    assert etree.tostring(state.context.workbooks[_check_path(str(workbook))]) == before
