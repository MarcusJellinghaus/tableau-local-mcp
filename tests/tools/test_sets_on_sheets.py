"""Sets on sheets: written ``[ds].[io:<set>:nk]`` with one ``InOut`` column instance.

A plain name means the field when a set has the same name; ``[io:<set>:nk]`` names the
set. A set filter takes In or Out. Reference lines, action mappings and sort-by fields
refuse a set.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from set_samples import cached, set_group, union_filter, with_sales

from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools import (
    actions,
    annotations,
    dashboard_items,
    encodings,
    filters_worksheet,
    sorts,
    tooltips,
    worksheet_shelves,
    worksheets_create,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]

_REF = "[federated.sales].[io:Big:nk]"
_SHEET_1 = {"worksheet_name": "Sheet 1"}


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    return write_twb(with_sales(set_group("Big", union_filter('"East"'))))


@pytest.fixture
def clash(write_twb: Callable[[str], Path]) -> Path:
    """A set named like the field it is built on, Region."""
    return write_twb(with_sales(set_group("Region", union_filter('"East"'))))


def _assert_valid(path: Path, schema_errors: Callable[[Path], list[str]]) -> None:
    assert schema_errors(path) == []
    assert [f.text for f in check_root(cached(path).getroot())] == []


def _view(path: Path, sheet: str) -> etree._Element:
    view = cached(path).getroot().find(f".//worksheet[@name='{sheet}']/table/view")
    assert view is not None
    return view


def _assert_set_dependency(path: Path, sheet: str, set_name: str = "Big") -> None:
    deps = _view(path, sheet).find("datasource-dependencies")
    assert deps is not None
    instances = [
        ci for ci in deps.findall("column-instance") if ci.get("derivation") == "InOut"
    ]
    assert [(ci.get("column"), ci.get("name")) for ci in instances] == [
        (f"[{set_name}]", f"[io:{set_name}:nk]")
    ]
    assert deps.find(f"column[@name='[{set_name}]']") is None
    assert deps.find("group") is None


def test_create_worksheet_with_a_set_on_rows_and_colour(
    run_tool: RunTool, path: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    run_tool(
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="New",
        rows=["Big"],
        cols=["Amount"],
        color="Big",
    )

    table = cached(path).getroot().find(".//worksheet[@name='New']/table")
    assert table is not None
    assert table.findtext("rows") == _REF
    color = table.find(".//encodings/color")
    assert color is not None
    assert color.get("column") == _REF
    _assert_set_dependency(path, "New")
    _assert_valid(path, schema_errors)


# (tool, input model, fields)
_SHELF_TOOLS: list[tuple[Any, Any, dict[str, Any]]] = [
    (
        encodings.tableau_add_encoding,
        encodings.AddEncodingInput,
        {**_SHEET_1, "encoding_type": "color", "field_name": "Big"},
    ),
    (
        worksheet_shelves.tableau_modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        {**_SHEET_1, "add_rows": ["Big"]},
    ),
    (
        worksheet_shelves.tableau_modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        {**_SHEET_1, "rows": ["Big", "Region"]},
    ),
]


@pytest.mark.parametrize(
    ("tool", "model", "fields"),
    _SHELF_TOOLS,
    ids=["encoding", "add_rows", "rows"],
)
def test_set_on_a_shelf_or_mark_card(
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
    assert _REF in etree.tostring(sheet).decode()
    _assert_set_dependency(path, "Sheet 1")
    _assert_valid(path, schema_errors)


def _add_filter(run_tool: RunTool, path: Path, field: str, values: list[str]) -> str:
    return run_tool(
        filters_worksheet.tableau_add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        filepath=str(path),
        **_SHEET_1,
        field_name=field,
        values=values,
    )


@pytest.mark.parametrize(("value", "member"), [("In", "true"), ("Out", "false")])
def test_set_filter_in_or_out(
    run_tool: RunTool,
    path: Path,
    schema_errors: Callable[[Path], list[str]],
    value: str,
    member: str,
) -> None:
    _add_filter(run_tool, path, "Big", [value])

    filt = _view(path, "Sheet 1").find("filter")
    assert filt is not None
    assert filt.get("column") == _REF
    groupfilter = filt.find("groupfilter")
    assert groupfilter is not None
    assert groupfilter.get("function") == "member"
    assert groupfilter.get("level") == "[io:Big:nk]"
    assert groupfilter.get("member") == member
    _assert_set_dependency(path, "Sheet 1")
    _assert_valid(path, schema_errors)


def test_set_filter_with_another_value_is_refused(
    run_tool: RunTool, path: Path
) -> None:
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure) as info:
        _add_filter(run_tool, path, "Big", ["East"])
    assert str(info.value) == (
        "A set filter takes 'In' or 'Out'. "
        "To change the members, use tableau_modify_set."
    )
    assert etree.tostring(_parse_workbook(str(path))) == before


def test_natural_sort_on_a_set(
    run_tool: RunTool, path: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    run_tool(
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        filepath=str(path),
        **_SHEET_1,
        field_name="Big",
    )

    sort = _view(path, "Sheet 1").find("natural-sort")
    assert sort is not None
    assert sort.get("column") == _REF
    _assert_set_dependency(path, "Sheet 1")
    _assert_valid(path, schema_errors)


def test_set_as_sort_by_field_is_refused(run_tool: RunTool, path: Path) -> None:
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure) as info:
        run_tool(
            sorts.tableau_add_sort,
            sorts.AddSortInput,
            filepath=str(path),
            **_SHEET_1,
            field_name="Region",
            sort_type="field",
            sort_by_field="Big",
        )
    assert str(info.value) == (
        "'Big' is a set and has no value to sort by. "
        "Sort by a measure, or sort the set itself with field_name."
    )
    assert etree.tostring(_parse_workbook(str(path))) == before


@pytest.mark.parametrize(
    ("field", "ref"),
    [
        ("Region", "[federated.sales].[none:Region:nk]"),
        ("[io:Region:nk]", "[federated.sales].[io:Region:nk]"),
    ],
    ids=["plain_name_is_the_field", "io_form_is_the_set"],
)
def test_set_named_like_a_field(
    run_tool: RunTool, clash: Path, field: str, ref: str
) -> None:
    run_tool(
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        filepath=str(clash),
        worksheet_name="New",
        rows=[field],
    )

    table = cached(clash).getroot().find(".//worksheet[@name='New']/table")
    assert table is not None
    assert table.findtext("rows") == ref


def test_removing_a_filter_by_a_name_a_field_and_set_share_keeps_the_set_filter(
    run_tool: RunTool, clash: Path
) -> None:
    _add_filter(run_tool, clash, "Region", ["East"])
    _add_filter(run_tool, clash, "[io:Region:nk]", ["In"])

    run_tool(
        filters_worksheet.tableau_remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        filepath=str(clash),
        **_SHEET_1,
        field_name="Region",
    )

    columns = [f.get("column") for f in _view(clash, "Sheet 1").findall("filter")]
    assert columns == ["[federated.sales].[io:Region:nk]"]


def test_removing_a_set_filter_by_the_set_name(run_tool: RunTool, path: Path) -> None:
    _add_filter(run_tool, path, "Big", ["In"])

    reply = run_tool(
        filters_worksheet.tableau_remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        filepath=str(path),
        **_SHEET_1,
        field_name="Big",
    )

    assert reply.startswith("Removed 1 filter from 'Sheet 1'."), reply
    assert _view(path, "Sheet 1").find("filter") is None


def test_set_in_a_tooltip(
    run_tool: RunTool, path: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    run_tool(
        tooltips.tableau_set_tooltip,
        tooltips.SetTooltipInput,
        filepath=str(path),
        **_SHEET_1,
        tooltip_lines=[{"segments": [{"text": "In set: "}, {"text": "<Big>"}]}],
    )

    sheet = cached(path).getroot().find(".//worksheet[@name='Sheet 1']")
    assert sheet is not None
    texts = [run.text or "" for run in sheet.iter("run")]
    assert f"<{_REF}>" in texts, texts
    _assert_valid(path, schema_errors)


def test_set_as_reference_line_axis_is_refused(run_tool: RunTool, path: Path) -> None:
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure) as info:
        run_tool(
            annotations.tableau_add_reference_line,
            annotations.AddReferenceLineInput,
            filepath=str(path),
            **_SHEET_1,
            axis_field="Big",
        )
    assert str(info.value) == (
        "'Big' is a set and has no axis. "
        "A reference line needs a measure on Rows or Columns."
    )
    assert etree.tostring(_parse_workbook(str(path))) == before


def test_set_in_an_action_mapping_is_refused(run_tool: RunTool, path: Path) -> None:
    run_tool(
        dashboard_items.tableau_add_dashboard_item,
        dashboard_items.AddDashboardItemInput,
        filepath=str(path),
        dashboard_name="Dash",
        item_type="worksheet",
        worksheet_name="Sheet 2",
    )
    with pytest.raises(ToolFailure) as info:
        run_tool(
            actions.tableau_add_action,
            actions.AddActionInput,
            filepath=str(path),
            dashboard_name="Dash",
            action_name="A",
            action_type="filter",
            source_worksheets=["Sheet 1"],
            target_worksheets=["Sheet 2"],
            field_mappings={"Big": "Region"},
        )
    assert str(info.value) == (
        "'Big' is a set; an action maps fields. Map the field the set is built on."
    )
