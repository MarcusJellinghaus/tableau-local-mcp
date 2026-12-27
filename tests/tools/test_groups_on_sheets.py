"""Groups on sheets: written ``[ds].[<group>]``, the direct form, without column instance.

The group's column and the column of the grouped field go into the dependencies.
``[none:<group>:nk]``, the form older versions wrote, is read as the group and still
names old filters and sorts.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB
from set_samples import cached, with_sales

from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.field_refs import _resolve_sheet_field
from tableau_local_mcp.tools import (
    encodings,
    filters_worksheet,
    groups_bins,
    sorts,
    worksheets_create,
    worksheets_modify,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]

_REF = "[federated.sales].[Area]"
_OLD_REF = "[federated.sales].[none:Area:nk]"
_SHEET_1 = {"worksheet_name": "Sheet 1"}

_GROUP = (
    "<column caption='Area' datatype='string' name='[Area]' role='dimension' "
    "type='nominal'><calculation class='categorical-bin' column='[Region]' "
    "new-bin='true'><bin value='\"North\"'><value>\"East\"</value></bin>"
    "</calculation></column>"
)
_BIN = (
    "<column aggregation='None' caption='Amount (bin)' datatype='integer' "
    "name='[Amount (bin)]' role='dimension' type='ordinal'><calculation class='bin' "
    "decimals='0' formula='[Amount]' peg='0' size='10' /></column>"
)
_REGION = (
    "<column caption='Region' datatype='string' name='[Region]' role='dimension' "
    "type='nominal' />\n      <column caption='Order Date'"
)
_SHEET_1_DEPS_END = (
    "          </datasource-dependencies>\n          <aggregation value='true' />"
)
_OLD_FILTER = (
    f"<filter class='categorical' column='{_OLD_REF}'><groupfilter function='member' "
    "level='[none:Area:nk]' member='&quot;North&quot;' /></filter>"
)
_OLD_SORT = f"<natural-sort column='{_OLD_REF}' direction='ASC' />"


def _in_sheet_1_view(twb: str, xml: str) -> str:
    """Return the workbook text with ``xml`` after Sheet 1's dependencies."""
    return twb.replace(
        _SHEET_1_DEPS_END,
        _SHEET_1_DEPS_END.replace("<aggregation", f"{xml}\n          <aggregation"),
        1,
    )


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    return write_twb(with_sales(_GROUP, _BIN))


@pytest.fixture
def old_forms(write_twb: Callable[[str], Path]) -> Path:
    """Sheet 1 with a filter and a sort on the group as older versions wrote them."""
    return write_twb(_in_sheet_1_view(with_sales(_GROUP), _OLD_FILTER + _OLD_SORT))


def _assert_valid(path: Path, schema_errors: Callable[[Path], list[str]]) -> None:
    assert schema_errors(path) == []
    assert [f.text for f in check_root(cached(path).getroot())] == []


def _view(path: Path, sheet: str) -> etree._Element:
    view = cached(path).getroot().find(f".//worksheet[@name='{sheet}']/table/view")
    assert view is not None
    return view


def _assert_group_dependency(path: Path, sheet: str) -> None:
    deps = _view(path, sheet).find("datasource-dependencies")
    assert deps is not None
    group = deps.find("column[@name='[Area]']")
    assert group is not None
    calc = group.find("calculation")
    assert calc is not None
    assert calc.get("class") == "categorical-bin"
    assert deps.find("column[@name='[Region]']") is not None
    assert deps.find("column-instance[@column='[Area]']") is None


def test_create_worksheet_with_a_group_on_rows_and_colour(
    run_tool: RunTool, path: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    run_tool(
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="New",
        rows=["Area"],
        cols=["Amount"],
        color="Area",
    )

    table = cached(path).getroot().find(".//worksheet[@name='New']/table")
    assert table is not None
    assert table.findtext("rows") == _REF
    color = table.find(".//encodings/color")
    assert color is not None
    assert color.get("column") == _REF
    _assert_group_dependency(path, "New")
    _assert_valid(path, schema_errors)


def test_old_prefixed_form_resolves_to_the_direct_form(path: Path) -> None:
    root = _parse_workbook(str(path)).getroot()
    ds = root.find("./datasources/datasource[@name='federated.sales']")
    assert ds is not None

    info = _resolve_sheet_field(root, "[none:Area:nk]", ds, ds_param=False)

    assert info is not None
    assert info["qualified_name"] == "[Area]"
    assert info["qualified_ref"] == _REF
    assert info["typed_name"] == "[none:Area:nk]"
    assert info["note"] == ""
    assert info["derivation"] == "None"
    assert info["ci_type"] == "nominal"


def test_plain_group_name_has_no_typed_form(path: Path) -> None:
    root = _parse_workbook(str(path)).getroot()
    ds = root.find("./datasources/datasource[@name='federated.sales']")
    assert ds is not None

    info = _resolve_sheet_field(root, "Area", ds, ds_param=False)

    assert info is not None
    assert info["qualified_name"] == "[Area]"
    assert info["typed_name"] == ""


def test_modify_worksheet_accepts_the_old_prefixed_form(
    run_tool: RunTool, path: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    run_tool(
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        filepath=str(path),
        **_SHEET_1,
        add_rows=["[none:Area:nk]"],
    )

    rows = cached(path).getroot().findtext(".//worksheet[@name='Sheet 1']/table/rows")
    assert rows is not None
    assert _REF in rows
    assert "none:Area" not in rows
    _assert_group_dependency(path, "Sheet 1")
    _assert_valid(path, schema_errors)


# (tool, input model, fields)
_SHELF_TOOLS: list[tuple[Any, Any, dict[str, Any]]] = [
    (
        encodings.tableau_add_encoding,
        encodings.AddEncodingInput,
        {**_SHEET_1, "encoding_type": "color", "field_name": "Area"},
    ),
    (
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {**_SHEET_1, "add_rows": ["Area"]},
    ),
    (
        worksheets_modify.tableau_reorder_shelves,
        worksheets_modify.ReorderShelvesInput,
        {**_SHEET_1, "rows": ["Area", "Region"]},
    ),
]


@pytest.mark.parametrize(
    ("tool", "model", "fields"),
    _SHELF_TOOLS,
    ids=["encoding", "modify_worksheet", "reorder_shelves"],
)
def test_group_on_a_shelf_or_mark_card(
    run_tool: RunTool,
    path: Path,
    schema_errors: Callable[[Path], list[str]],
    tool: Any,
    model: Any,
    fields: dict[str, Any],
) -> None:
    run_tool(tool, model, filepath=str(path), **fields)

    sheet = cached(path).getroot().find(".//worksheet[@name='Sheet 1']")
    assert sheet is not None
    text = etree.tostring(sheet).decode()
    assert _REF in text
    assert "none:Area" not in text
    _assert_group_dependency(path, "Sheet 1")
    _assert_valid(path, schema_errors)


def _add_filter(run_tool: RunTool, path: Path, field: str) -> str:
    return run_tool(
        filters_worksheet.tableau_add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        filepath=str(path),
        **_SHEET_1,
        field_name=field,
        values=["North"],
    )


def test_group_filter(
    run_tool: RunTool, path: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _add_filter(run_tool, path, "Area")

    filt = _view(path, "Sheet 1").find("filter")
    assert filt is not None
    assert filt.get("column") == _REF
    groupfilter = filt.find("groupfilter")
    assert groupfilter is not None
    assert groupfilter.get("level") == "[Area]"
    assert groupfilter.get("member") == '"North"'
    _assert_group_dependency(path, "Sheet 1")
    _assert_valid(path, schema_errors)


def test_group_filter_replaces_an_old_and_a_direct_filter(
    run_tool: RunTool, old_forms: Path
) -> None:
    _add_filter(run_tool, old_forms, "Area")
    columns = [f.get("column") for f in _view(old_forms, "Sheet 1").findall("filter")]
    assert columns == [_REF]

    _add_filter(run_tool, old_forms, "Area")
    columns = [f.get("column") for f in _view(old_forms, "Sheet 1").findall("filter")]
    assert columns == [_REF]


def test_removing_an_old_filter_by_the_typed_old_form(
    run_tool: RunTool, old_forms: Path
) -> None:
    reply = run_tool(
        filters_worksheet.tableau_remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        filepath=str(old_forms),
        **_SHEET_1,
        field_name="[none:Area:nk]",
    )

    assert reply.startswith("Removed 1 filter from 'Sheet 1'."), reply
    assert _view(old_forms, "Sheet 1").find("filter") is None


def test_removing_an_old_sort_by_the_typed_old_form(
    run_tool: RunTool, old_forms: Path
) -> None:
    reply = run_tool(
        sorts.tableau_remove_sort,
        sorts.RemoveSortInput,
        filepath=str(old_forms),
        **_SHEET_1,
        field_name="[none:Area:nk]",
    )

    assert reply.startswith("Removed 1 sort from 'Sheet 1'."), reply
    assert _view(old_forms, "Sheet 1").find("natural-sort") is None


def test_group_sort_replaces_an_old_sort(run_tool: RunTool, old_forms: Path) -> None:
    reply = run_tool(
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        filepath=str(old_forms),
        **_SHEET_1,
        field_name="Area",
    )

    assert reply.startswith("Replaced sort of 'Area' on 'Sheet 1'."), reply
    sorts_left = _view(old_forms, "Sheet 1").findall("natural-sort")
    assert [s.get("column") for s in sorts_left] == [_REF]


def test_natural_sort_on_a_group(
    run_tool: RunTool, path: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    run_tool(
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        filepath=str(path),
        **_SHEET_1,
        field_name="Area",
    )

    sort = _view(path, "Sheet 1").find("natural-sort")
    assert sort is not None
    assert sort.get("column") == _REF
    _assert_group_dependency(path, "Sheet 1")
    _assert_valid(path, schema_errors)


def test_group_whose_grouped_field_is_hidden_goes_on_a_sheet(
    run_tool: RunTool,
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    assert BASE_TWB.count(_REGION) == 1
    hidden = BASE_TWB.replace(_REGION, _REGION.replace("role=", "hidden='true' role="))
    path = write_twb(with_sales(_GROUP, twb=hidden))

    run_tool(
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="New",
        rows=["Area"],
    )

    table = cached(path).getroot().find(".//worksheet[@name='New']/table")
    assert table is not None
    assert table.findtext("rows") == _REF
    _assert_group_dependency(path, "New")
    assert schema_errors(path) == []


def test_bin_on_a_sheet_keeps_its_column_instance(
    run_tool: RunTool, path: Path
) -> None:
    run_tool(
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="New",
        rows=["Amount (bin)"],
    )

    table = cached(path).getroot().find(".//worksheet[@name='New']/table")
    assert table is not None
    assert table.findtext("rows") == "[federated.sales].[none:Amount (bin):ok]"
    deps = _view(path, "New").find("datasource-dependencies")
    assert deps is not None
    instance = deps.find("column-instance[@column='[Amount (bin)]']")
    assert instance is not None
    assert instance.get("name") == "[none:Amount (bin):ok]"


def test_add_group_writes_no_default(run_tool: RunTool, path: Path) -> None:
    run_tool(
        groups_bins.tableau_add_group,
        groups_bins.AddGroupInput,
        filepath=str(path),
        group_name="Zones",
        field_name="Region",
        groups={"South": ["West"]},
    )

    group = cached(path).getroot().find(".//datasource/column[@name='[Zones]']")
    assert group is not None
    calc = group.find("calculation")
    assert calc is not None
    assert calc.get("default") is None
    assert group.get("default") is None


def test_measure_filter_keeps_measure_names_and_values_instances(
    run_tool: RunTool, path: Path
) -> None:
    run_tool(
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="New",
        rows=["Region"],
        measure_filter=["Amount"],
    )

    deps = _view(path, "New").find("datasource-dependencies")
    assert deps is not None
    names = {ci.get("name") for ci in deps.findall("column-instance")}
    assert {"[:Measure Names]", "[Multiple Values]"} <= names
