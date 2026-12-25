"""The tools' XML against Tableau's published workbook schemas."""

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest

from tableau_local_mcp import state
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import field_organization as fo
from tableau_local_mcp.tools import filters_datasource as fd
from tableau_local_mcp.tools import filters_worksheet as fw
from tableau_local_mcp.tools import sorts
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)

SchemaErrors = Callable[[Path], list[str]]

# The schema requires at least one worksheet and window: valid once a worksheet is created.
TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook original-version='{version}' source-build='0.0.0 (0000.0.0.0)' source-platform='win' version='{version}' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <ManifestByVersion />
  </document-format-change-manifest>
  <datasources>
    <datasource caption='Sales' inline='true' name='federated.sales' version='{version}'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
    </datasource>
  </datasources>
  <worksheets />
  <windows />
</workbook>
"""


@pytest.fixture(params=["26.1", "26.2", "26.3"])
def workbook_with_sheet(request: pytest.FixtureRequest, tmp_path: Path) -> Path:
    """A workbook of each schema version, with a worksheet from tableau_create_worksheet."""
    path = tmp_path / "sales.twb"
    path.write_text(TWB.format(version=request.param), encoding="utf-8")
    params = CreateWorksheetInput.model_validate(
        {
            "filepath": str(path),
            "worksheet_name": "Sheet 1",
            "rows": ["Amount"],
            "cols": ["Region"],
        }
    )
    reply = asyncio.run(tableau_create_worksheet(params))
    assert "Created worksheet" in reply
    return path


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


def test_alias_is_valid(
    workbook_with_sheet: Path,
    schema_errors: SchemaErrors,
    run_tool: Callable[..., str],
) -> None:
    reply = run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(workbook_with_sheet),
        field_name="Region",
        aliases={"East": "E"},
    )
    assert not reply.startswith("Error"), reply
    assert schema_errors(workbook_with_sheet) == []


@pytest.mark.parametrize("addressing", ["Region", "Region,Amount"])
def test_table_calculation_is_valid(
    workbook_with_sheet: Path,
    schema_errors: SchemaErrors,
    run_tool: Callable[..., str],
    addressing: str,
) -> None:
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(workbook_with_sheet),
        field_name="Running",
        formula="RUNNING_SUM(SUM([Amount]))",
        addressing=addressing,
    )
    assert not reply.startswith("Error"), reply
    assert schema_errors(workbook_with_sheet) == []


def test_calculated_field_is_valid(
    workbook_with_sheet: Path,
    schema_errors: SchemaErrors,
    run_tool: Callable[..., str],
) -> None:
    reply = run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(workbook_with_sheet),
        field_name="Double",
        formula="[Amount] * 2",
    )
    assert not reply.startswith("Error"), reply
    assert schema_errors(workbook_with_sheet) == []


@pytest.mark.parametrize(
    "criteria",
    [{"include_values": ["East"]}, {"min_value": "1", "max_value": "9"}],
    ids=["categorical", "range"],
)
def test_datasource_filter_is_valid(
    workbook_with_sheet: Path,
    schema_errors: SchemaErrors,
    run_tool: Callable[..., str],
    criteria: dict[str, object],
) -> None:
    field = "Region" if "include_values" in criteria else "Amount"
    reply = run_tool(
        fd.tableau_add_datasource_filter,
        fd.AddDatasourceFilterInput,
        filepath=str(workbook_with_sheet),
        field_name=field,
        **criteria,
    )
    assert not reply.startswith("Error"), reply
    assert schema_errors(workbook_with_sheet) == []


def test_worksheet_filter_is_valid(
    workbook_with_sheet: Path,
    schema_errors: SchemaErrors,
    run_tool: Callable[..., str],
) -> None:
    reply = run_tool(
        fw.tableau_add_worksheet_filter,
        fw.AddWorksheetFilterInput,
        filepath=str(workbook_with_sheet),
        worksheet_name="Sheet 1",
        field_name="Region",
        values=["East"],
    )
    assert not reply.startswith("Error"), reply
    assert schema_errors(workbook_with_sheet) == []


@pytest.mark.parametrize(
    ("range_type", "range_n"),
    [
        ("last", 3),
        ("lastn", 3),
        ("next", 3),
        ("nextn", 3),
        ("current", None),
        ("todate", None),
    ],
)
def test_relative_date_filter_is_valid(
    workbook_with_sheet: Path,
    schema_errors: SchemaErrors,
    run_tool: Callable[..., str],
    range_type: str,
    range_n: int | None,
) -> None:
    reply = run_tool(
        fw.tableau_add_relative_date_filter,
        fw.AddRelativeDateFilterInput,
        filepath=str(workbook_with_sheet),
        worksheet_name="Sheet 1",
        field_name="Order Date",
        period_type="months",
        range_type=range_type,
        range_n=range_n,
    )
    assert not reply.startswith("Error"), reply
    assert schema_errors(workbook_with_sheet) == []


@pytest.mark.parametrize(
    "sort",
    [
        {"sort_type": "natural"},
        {"sort_type": "field", "sort_by_field": "Amount"},
        {"sort_type": "manual", "manual_order": ["West", "East"]},
    ],
    ids=["natural", "field", "manual"],
)
def test_sort_is_valid(
    workbook_with_sheet: Path,
    schema_errors: SchemaErrors,
    run_tool: Callable[..., str],
    sort: dict[str, object],
) -> None:
    reply = run_tool(
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        filepath=str(workbook_with_sheet),
        worksheet_name="Sheet 1",
        field_name="Region",
        **sort,
    )
    assert not reply.startswith("Error"), reply
    assert schema_errors(workbook_with_sheet) == []
