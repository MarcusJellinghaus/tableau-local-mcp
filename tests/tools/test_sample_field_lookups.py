"""Lookup-only tools and the field property tools on fields stored only in the connection."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel

from tableau_local_mcp import state
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools import (
    calc_fields,
    field_organization,
    field_properties,
    filters_datasource,
    filters_worksheet,
    formatting,
    groups_bins,
    sets,
    sorts,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

DS = "federated.07fu49913oy1311csguh715cu05l"
Errors = Callable[[Path], list[str]]
Run = Callable[..., str]


def _ds(path: Path) -> etree._Element:
    ds = (
        _parse_workbook(str(path))
        .getroot()
        .find(f"datasources/datasource[@name='{DS}']")
    )
    assert ds is not None
    return ds


def _connection(path: Path) -> bytes:
    """The datasource's <connection>, which holds the raw columns."""
    connection = _ds(path).find("connection")
    assert connection is not None
    return etree.tostring(connection)


def _view(path: Path) -> etree._Element:
    root = _parse_workbook(str(path)).getroot()
    view = root.find("worksheets/worksheet[@name='Sheet 1']/table/view")
    assert view is not None
    return view


def _run_ok(
    run_tool: Run,
    schema_errors: Errors,
    path: Path,
    tool: Callable[..., Any],
    model: type[BaseModel],
    **fields: Any,
) -> None:
    """Run a tool that must succeed, keep the workbook schema valid and the raw columns."""
    before = _connection(path)
    run_tool(tool, model, filepath=str(path), **fields)
    assert schema_errors(path) == []
    assert _connection(path) == before


def test_add_relative_date_filter(sample: Callable[..., Path], run_tool: Run) -> None:
    # The 18.1 manifest lacks ISO8601PeriodTypes, so the tool writes period-type, which
    # the raw schema rejects; the check, which follows the manifest, accepts it.
    path = sample()
    before = _connection(path)
    run_tool(
        filters_worksheet.tableau_add_relative_date_filter,
        filters_worksheet.AddRelativeDateFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Order Date",
        period_type="months",
        range_type="current",
    )
    assert _connection(path) == before

    filt = _view(path).find("filter[@class='relative-date']")
    assert filt is not None
    assert filt.get("column") == f"[{DS}].[none:Order Date:qk]"
    assert filt.get("period-type") == "month"
    root = state.context.workbooks[_check_path(str(path))].getroot()
    kinds = {f.kind for f in check_root(root)}
    assert not kinds & {"schema", "date-filter"}


def test_add_datasource_filter(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    _run_ok(
        run_tool,
        schema_errors,
        path,
        filters_datasource.tableau_add_datasource_filter,
        filters_datasource.AddDatasourceFilterInput,
        field_name="Region",
        include_values=["North"],
    )

    filt = _ds(path).find("filter")
    assert filt is not None
    assert filt.get("column") == "[Region]"


def test_add_sort_natural(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    _run_ok(
        run_tool,
        schema_errors,
        path,
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        worksheet_name="Sheet 1",
        field_name="Product",
    )

    sort = _view(path).find("natural-sort")
    assert sort is not None
    assert sort.get("column") == f"[{DS}].[none:Product:nk]"


def test_add_sort_by_field(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    _run_ok(
        run_tool,
        schema_errors,
        path,
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        worksheet_name="Sheet 1",
        field_name="Product",
        sort_type="field",
        sort_by_field="Amount",
    )

    sort = _view(path).find("computed-sort")
    assert sort is not None
    assert sort.get("column") == f"[{DS}].[none:Product:nk]"
    assert sort.get("using") == f"[{DS}].[sum:Amount:qk]"


def test_organize_folders(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    _run_ok(
        run_tool,
        schema_errors,
        path,
        field_organization.tableau_organize_folders,
        field_organization.OrganizeFoldersInput,
        folder_name="Main",
        field_names=["Amount", "Region"],
    )

    items = _ds(path).findall("folders-common/folder[@name='Main']/folder-item")
    assert [i.get("name") for i in items] == ["[Amount]", "[Region]"]


def test_add_table_calculation_with_compute_using(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    _run_ok(
        run_tool,
        schema_errors,
        path,
        calc_fields.tableau_add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        field_name="Running Amount",
        formula="RUNNING_SUM(SUM([Amount]))",
        compute_using=["Region"],
    )

    table_calc = next(_ds(path).iter("table-calc"))
    assert table_calc.get("ordering-field") == f"[{DS}].[Region]"


def test_add_group(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    _run_ok(
        run_tool,
        schema_errors,
        path,
        groups_bins.tableau_add_group,
        groups_bins.AddGroupInput,
        group_name="Product Groups",
        field_name="Product",
        groups={"Some": ["A", "B"]},
    )

    calc = _ds(path).find("column[@caption='Product Groups']/calculation")
    assert calc is not None
    assert calc.get("column") == "[Product]"


def test_add_bin(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    _run_ok(
        run_tool,
        schema_errors,
        path,
        groups_bins.tableau_add_bin,
        groups_bins.AddBinInput,
        field_name="Amount",
        bin_size=100,
    )

    calc = _ds(path).find("column[@caption='Amount (bin)']/calculation")
    assert calc is not None
    assert calc.get("formula") == "[Amount]"


def test_add_set_with_members(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    _run_ok(
        run_tool,
        schema_errors,
        path,
        sets.tableau_add_set,
        sets.AddSetInput,
        set_name="Some Products",
        field_name="Product",
        members=["A"],
    )

    group = _ds(path).find("group[@caption='Some Products']")
    assert group is not None
    levels = {g.get("level") for g in group.iter("groupfilter") if g.get("level")}
    assert levels == {"[Product]"}


def test_add_set_top_n(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    _run_ok(
        run_tool,
        schema_errors,
        path,
        sets.tableau_add_set,
        sets.AddSetInput,
        set_name="Top Products",
        field_name="Product",
        top_n=3,
        top_by_field="Amount",
    )

    group = _ds(path).find("group[@caption='Top Products']")
    assert group is not None
    order = next(g for g in group.iter("groupfilter") if g.get("function") == "order")
    assert order.get("expression") == "SUM([Amount])"


def _raw_columns(path: Path) -> list[bytes]:
    """Every column of the datasource without a role, serialized."""
    return [etree.tostring(c) for c in _ds(path).iter("column") if not c.get("role")]


def _own(path: Path, name: str) -> list[etree._Element]:
    """The direct columns of the datasource named ``name``."""
    return [c for c in _ds(path).findall("column") if c.get("name") == name]


@pytest.mark.parametrize(
    ("tool", "model", "args"),
    [
        (
            field_properties.tableau_set_field_properties,
            field_properties.SetFieldPropertiesInput,
            {"field_name": "Order Date", "hidden": True},
        ),
        (
            field_properties.tableau_set_field_properties,
            field_properties.SetFieldPropertiesInput,
            {"field_name": "Product", "description": "x"},
        ),
        (
            field_properties.tableau_set_field_properties,
            field_properties.SetFieldPropertiesInput,
            {"field_name": "Amount", "aggregation": "avg"},
        ),
        (
            field_properties.tableau_set_field_properties,
            field_properties.SetFieldPropertiesInput,
            {"field_name": "Amount", "role": "dimension"},
        ),
        (
            field_properties.tableau_set_field_properties,
            field_properties.SetFieldPropertiesInput,
            {"field_name": "Region", "geo_role": "State"},
        ),
        (
            field_organization.tableau_add_alias,
            field_organization.AddAliasInput,
            {"field_name": "Region", "aliases": {"North": "N"}},
        ),
        (
            formatting.tableau_format_field,
            formatting.FormatFieldInput,
            {"field_name": "Amount", "format_string": "#,##0"},
        ),
    ],
)
def test_field_property_tools_create_one_column(
    sample: Callable[..., Path],
    run_tool: Run,
    schema_errors: Errors,
    tool: Callable[..., Any],
    model: type[BaseModel],
    args: dict[str, Any],
) -> None:
    """A field stored only in the connection gets its own column; the raw columns stay."""
    path = sample()
    raw_before = _raw_columns(path)

    _run_ok(run_tool, schema_errors, path, tool, model, **args)

    assert _raw_columns(path) == raw_before
    assert len(_own(path, f"[{args['field_name']}]")) == 1


def test_two_properties_give_one_column(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()

    _run_ok(
        run_tool,
        schema_errors,
        path,
        field_properties.tableau_set_field_properties,
        field_properties.SetFieldPropertiesInput,
        field_name="Order Date",
        hidden=True,
    )
    _run_ok(
        run_tool,
        schema_errors,
        path,
        field_properties.tableau_set_field_properties,
        field_properties.SetFieldPropertiesInput,
        field_name="Order Date",
        description="When it was ordered",
    )

    columns = _own(path, "[Order Date]")
    assert len(columns) == 1
    assert columns[0].get("hidden") == "true"
    assert columns[0].find("desc") is not None


def test_name_with_bracket_gets_one_column(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample(("name='Amount'", "name='Size [cm]'"))

    _run_ok(
        run_tool,
        schema_errors,
        path,
        field_properties.tableau_set_field_properties,
        field_properties.SetFieldPropertiesInput,
        field_name="Size [cm]",
        aggregation="avg",
    )
    _run_ok(
        run_tool,
        schema_errors,
        path,
        formatting.tableau_format_field,
        formatting.FormatFieldInput,
        field_name="Size [cm]",
        format_string="#,##0",
    )

    # The schema accepts duplicate columns, so count them
    columns = _own(path, "[Size [cm]]]")
    assert len(columns) == 1
    assert columns[0].get("aggregation") == "Avg"
    assert columns[0].get("default-format") == "*#,##0"


def test_failed_call_leaves_no_column(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match="^A field named 'Product' already exists"):
        run_tool(
            field_properties.tableau_set_field_properties,
            field_properties.SetFieldPropertiesInput,
            filepath=str(path),
            field_name="Amount",
            new_name="Product",
        )

    cached = state.context.workbooks.get(_check_path(str(path)))
    assert cached is None or etree.tostring(cached) == before


@pytest.mark.parametrize("field", ["Order Date", "Amount"])
def test_convert_to_dimension_is_ordinal(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors, field: str
) -> None:
    path = sample()

    _run_ok(
        run_tool,
        schema_errors,
        path,
        field_properties.tableau_set_field_properties,
        field_properties.SetFieldPropertiesInput,
        field_name=field,
        role="dimension",
    )

    columns = _own(path, f"[{field}]")
    assert len(columns) == 1
    assert (columns[0].get("role"), columns[0].get("type")) == ("dimension", "ordinal")
