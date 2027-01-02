"""``add_worksheet_filter`` with ``shared_worksheet_names`` and no values: join a filter.

The named sheets get a copy of the one filter on the field that a named sheet has.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    add_dashboard_item,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddRelativeDateFilterInput,
    AddWorksheetFilterInput,
    add_relative_date_filter,
    add_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_create import (
    DuplicateWorksheetInput,
    duplicate_worksheet,
)
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]

COLUMN = "[federated.sales].[none:Region:nk]"


def _root(path: Path) -> etree._Element:
    return _parse_workbook_for_edit(str(path)).getroot()


def _sheet(root: etree._Element, sheet: str) -> etree._Element:
    [ws] = root.findall(f"./worksheets/worksheet[@name='{sheet}']")
    return ws


def _filters(path: Path, sheet: str) -> list[etree._Element]:
    return _sheet(_root(path), sheet).findall("./table/view/filter")


def _groups(path: Path, sheet: str) -> list[str | None]:
    return [f.get("filter-group") for f in _filters(path, sheet)]


def _members(path: Path, sheet: str) -> list[str]:
    return [
        str(g.get("member"))
        for f in _filters(path, sheet)
        for g in f.iter("groupfilter")
        if g.get("member")
    ]


def _add(
    path: Path,
    run_tool: RunTool,
    sheet: str = "Sheet 1",
    shared: list[str] | None = None,
    **fields: Any,
) -> str:
    return run_tool(
        add_worksheet_filter,
        AddWorksheetFilterInput,
        file_path=str(path),
        worksheet_name=sheet,
        shared_worksheet_names=shared,
        **{"field_name": "Region", **fields},
    )


def _copy_sheet_2(path: Path, run_tool: RunTool, new_name: str = "Sheet 3") -> None:
    run_tool(
        duplicate_worksheet,
        DuplicateWorksheetInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        new_name=new_name,
    )


def _edit(path: Path, change: Callable[[etree._Element], None]) -> None:
    # The tools keep unsaved edits in memory, so change the cached tree, not the file
    tree = _parse_workbook_for_edit(str(path))
    change(tree.getroot())
    _store_workbook(str(path), tree)


def _rewrite(path: Path, old: str, new: str) -> None:
    """Replace ``old`` by ``new`` in every attribute and text of the workbook."""

    def change(root: etree._Element) -> None:
        for element in root.iter(etree.Element):
            for key, value in element.attrib.items():
                element.set(key, str(value).replace(old, new))
            if element.text:
                element.text = element.text.replace(old, new)

    _edit(path, change)


def _set_group(path: Path, sheet: str, number: str) -> None:
    def change(root: etree._Element) -> None:
        for filt in _sheet(root, sheet).findall("./table/view/filter"):
            filt.set("filter-group", number)

    _edit(path, change)


def _refused(
    path: Path, run_tool: RunTool, message: str, sheet: str, **fields: Any
) -> None:
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure, match=message):
        _add(path, run_tool, sheet, **fields)

    assert etree.tostring(_root(path)) == before


def test_join_an_unshared_filter(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, values=["East", "West"])

    reply = _add(path, run_tool, "Sheet 2", shared=["Sheet 1"])

    assert reply == (
        "Shared filter none:Region:nk: added on 'Sheet 2'; replaced on 'Sheet 1'."
        " Copied from 'Sheet 1'."
    )
    [first] = _filters(path, "Sheet 1")
    [second] = _filters(path, "Sheet 2")
    assert first.get("filter-group") == "3"
    assert etree.tostring(first).strip() == etree.tostring(second).strip()
    assert _members(path, "Sheet 2") == ['"East"', '"West"']
    assert schema_errors(path) == []


def test_add_a_sheet_later_to_a_shared_filter(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = write_twb(BASE_TWB)
    _copy_sheet_2(path, run_tool)
    _add(path, run_tool, shared=["Sheet 2"], values=["East"])

    reply = _add(path, run_tool, "Sheet 3", shared=["Sheet 1"])

    assert reply == (
        "Shared filter none:Region:nk: added on 'Sheet 3'; replaced on 'Sheet 1'."
        " Copied from 'Sheet 1'. Shared by 'Sheet 1', 'Sheet 2', 'Sheet 3'."
    )
    for sheet in ("Sheet 1", "Sheet 2", "Sheet 3"):
        assert _groups(path, sheet) == ["3"], sheet
        assert _members(path, sheet) == ['"East"'], sheet
    assert schema_errors(path) == []


def test_identical_unshared_filters_join(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, values=["East"])
    _add(path, run_tool, "Sheet 2", values=["East"])

    reply = _add(path, run_tool, shared=["Sheet 2"])

    assert reply == (
        "Shared filter none:Region:nk: replaced on 'Sheet 1', 'Sheet 2'."
        " Copied from 'Sheet 1'."
    )
    assert _groups(path, "Sheet 1") == _groups(path, "Sheet 2") == ["3"]
    assert schema_errors(path) == []


def test_the_numbered_filter_is_the_one_copied(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, values=["East"])
    _add(path, run_tool, "Sheet 2", values=["East"])
    _set_group(path, "Sheet 2", "5")

    reply = _add(path, run_tool, shared=["Sheet 2"], values=[])

    assert reply.endswith("Copied from 'Sheet 2'."), reply
    assert _groups(path, "Sheet 1") == _groups(path, "Sheet 2") == ["5"]


def test_no_filter_on_the_named_sheets_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    _refused(
        path,
        run_tool,
        "None of 'Sheet 1', 'Sheet 2' has a filter",
        "Sheet 1",
        shared=["Sheet 2"],
    )


def test_different_filters_are_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, values=["East"])
    _add(path, run_tool, "Sheet 2", values=["West"])

    _refused(path, run_tool, "differ", "Sheet 1", shared=["Sheet 2"])


def test_two_group_numbers_are_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, values=["East"])
    _add(path, run_tool, "Sheet 2", values=["East"])
    _set_group(path, "Sheet 1", "1")
    _set_group(path, "Sheet 2", "2")

    _refused(path, run_tool, "differ", "Sheet 1", shared=["Sheet 2"])


def test_a_quantitative_filter_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(
        path,
        run_tool,
        field_name="Amount",
        filter_type="quantitative",
        mode="min",
        min_value="1",
    )

    _refused(
        path,
        run_tool,
        "'Sheet 1' isn't a list of values",
        "Sheet 2",
        shared=["Sheet 1"],
        field_name="Amount",
    )


def test_a_relative_date_filter_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        add_relative_date_filter,
        AddRelativeDateFilterInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        field_name="Order Date",
        period_type="years",
        range_type="current",
    )

    _refused(
        path,
        run_tool,
        "'Sheet 2' isn't a list of values",
        "Sheet 1",
        shared=["Sheet 2"],
        field_name="Order Date",
    )


@pytest.mark.parametrize("function", ["end", "filter"], ids=["top_n", "condition"])
def test_top_n_and_condition_filters_are_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool, function: str
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, values=["East"])

    def change(root: etree._Element) -> None:
        [top] = _sheet(root, "Sheet 1").findall("./table/view/filter/groupfilter")
        top.set("function", function)

    _edit(path, change)

    _refused(
        path,
        run_tool,
        "'Sheet 1' isn't a list of values",
        "Sheet 2",
        shared=["Sheet 1"],
    )


def test_a_sheet_of_another_datasource_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    first, mark, second = BASE_TWB.partition("<worksheet name='Sheet 2'>")
    second = second.replace("name='federated.sales' />", "name='other' />", 1)
    path = write_twb(first + mark + second)
    _add(path, run_tool, values=["East"])

    _refused(
        path,
        run_tool,
        "'Sheet 2' doesn't use",
        "Sheet 1",
        shared=["Sheet 2"],
    )


def test_exclude_without_values_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, values=["East"])

    _refused(
        path,
        run_tool,
        "mode 'exclude' is not used without values",
        "Sheet 2",
        shared=["Sheet 1"],
        mode="exclude",
    )


def test_the_template_column_wins_over_the_input(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, mode="all")
    run_tool(
        add_dashboard_item,
        AddDashboardItemInput,
        file_path=str(path),
        dashboard_name="Dash",
        item_type="filter",
        worksheet_name="Sheet 1",
        field_name="Region",
    )
    _rewrite(path, "none:Region:nk", "none:Region:ok")
    template_column = "[federated.sales].[none:Region:ok]"

    reply = _add(path, run_tool, "Sheet 2", shared=["Sheet 1"])

    assert reply == (
        "Shared filter none:Region:ok: added on 'Sheet 2'; replaced on 'Sheet 1'."
        " Copied from 'Sheet 1'. Filter cards on 'Sheet 1' stay."
    )
    for sheet in ("Sheet 1", "Sheet 2"):
        columns = [f.get("column") for f in _filters(path, sheet)]
        assert columns == [template_column], sheet
    root = _root(path)
    instances = [
        ci.get("name")
        for ci in _sheet(root, "Sheet 2").iter("column-instance")
        if ci.get("column") == "[Region]"
    ]
    assert instances == ["[none:Region:ok]"]
    assert root.find(f".//card[@param='{template_column}']") is not None
    assert root.find(f".//zone[@param='{template_column}']") is not None
    assert schema_errors(path) == []


def test_a_legacy_ref_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    calculated = (
        "<column caption='Double' datatype='real' name='[Calculation_2]'"
        " role='measure' type='quantitative'>"
        "<calculation class='tableau' formula='[Amount]*2' /></column>"
    )
    region = "<column caption='Region' datatype='string' name='[Region]'"
    path = write_twb(BASE_TWB.replace(region, calculated + region, 1))
    _add(path, run_tool, field_name="Double", values=["2"])
    _rewrite(path, "sum:Calculation_2:", "usr:Calculation_2:")

    _refused(
        path,
        run_tool,
        "old form of the field",
        "Sheet 2",
        shared=["Sheet 1"],
        field_name="Double",
    )
