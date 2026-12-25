"""The tools' XML against Tableau's published workbook schemas."""

from collections.abc import Callable
from pathlib import Path

import pytest

from tableau_local_mcp import state

SchemaErrors = Callable[[Path], list[str]]


@pytest.fixture(params=["26.1", "26.2", "26.3"])
def workbook_with_sheet(
    request: pytest.FixtureRequest, sheet_workbook: Callable[..., Path]
) -> Path:
    """A workbook of each schema version, with a worksheet from tableau_create_worksheet."""
    return sheet_workbook(["Amount"], ["Region"], request.param)


def test_created_worksheet_is_valid(
    workbook_with_sheet: Path, schema_errors: SchemaErrors
) -> None:
    assert schema_errors(workbook_with_sheet) == []


def test_misplaced_element_is_reported(
    workbook_with_sheet: Path, schema_errors: SchemaErrors
) -> None:
    root = state._workbook_cache[str(workbook_with_sheet)].getroot()
    datasources = root.find("datasources")
    assert datasources is not None
    root.append(datasources)
    assert any("'datasources'" in error for error in schema_errors(workbook_with_sheet))
