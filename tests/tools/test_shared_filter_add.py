"""``add_worksheet_filter`` with ``shared_worksheet_names``: one filter on several sheets.

The sheets' filters are identical and carry the same new ``filter-group`` number.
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
    AddWorksheetFilterInput,
    RemoveWorksheetFilterInput,
    add_worksheet_filter,
    remove_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_create import (
    DuplicateWorksheetInput,
    duplicate_worksheet,
)
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]

COLUMN = "[federated.sales].[none:Region:nk]"


def _root(path: Path) -> etree._Element:
    return _parse_workbook_for_edit(str(path)).getroot()


def _filters(path: Path, sheet: str) -> list[etree._Element]:
    return _root(path).findall(
        f"./worksheets/worksheet[@name='{sheet}']/table/view/filter"
    )


def _groups(path: Path, sheet: str) -> list[str | None]:
    return [f.get("filter-group") for f in _filters(path, sheet)]


def _boxes(path: Path, sheet: str) -> int:
    return len(
        _root(path).findall(f"./windows/window[@name='{sheet}']//card[@type='filter']")
    )


def _add(
    path: Path,
    run_tool: RunTool,
    sheet: str = "Sheet 1",
    shared: list[str] | None = None,
    **fields: Any,
) -> str:
    args: dict[str, Any] = {"field_name": "Region", **fields}
    if args.get("mode") != "all" and args.get("filter_type") != "quantitative":
        args.setdefault("values", ["East"])
    return run_tool(
        add_worksheet_filter,
        AddWorksheetFilterInput,
        file_path=str(path),
        worksheet_name=sheet,
        shared_worksheet_names=shared,
        **args,
    )


def _third_sheet(path: Path, run_tool: RunTool) -> None:
    run_tool(
        duplicate_worksheet,
        DuplicateWorksheetInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        new_name="Sheet 3",
    )


def _board_card(path: Path, run_tool: RunTool) -> None:
    run_tool(
        add_dashboard_item,
        AddDashboardItemInput,
        file_path=str(path),
        dashboard_name="Dash",
        item_type="filter",
        worksheet_name="Sheet 1",
        field_name="Region",
    )


def test_two_sheets_share_identical_filters(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(path, run_tool, shared=["Sheet 2"])

    assert reply == "Shared filter none:Region:nk: added on 'Sheet 1', 'Sheet 2'."
    [first] = _filters(path, "Sheet 1")
    [second] = _filters(path, "Sheet 2")
    assert first.get("filter-group") == "1"
    assert etree.tostring(first).strip() == etree.tostring(second).strip()
    assert schema_errors(path) == []


def test_three_sheets_and_one_already_filtered(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = write_twb(BASE_TWB)
    _third_sheet(path, run_tool)
    _add(path, run_tool, values=["West"])

    reply = _add(path, run_tool, shared=["Sheet 2", "Sheet 3"])

    assert reply == (
        "Shared filter none:Region:nk: added on 'Sheet 2', 'Sheet 3';"
        " replaced on 'Sheet 1'."
    )
    for sheet in ("Sheet 1", "Sheet 2", "Sheet 3"):
        assert _groups(path, sheet) == ["1"], sheet
    assert schema_errors(path) == []


def test_mode_all_shows_the_box_only_on_the_first_sheet(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = write_twb(BASE_TWB)

    _add(path, run_tool, shared=["Sheet 2"], mode="all")

    assert _groups(path, "Sheet 1") == _groups(path, "Sheet 2") == ["1"]
    assert (_boxes(path, "Sheet 1"), _boxes(path, "Sheet 2")) == (1, 0)
    assert schema_errors(path) == []


def test_a_second_shared_filter_gets_another_number(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, shared=["Sheet 2"])

    _add(path, run_tool, shared=["Sheet 2"], field_name="Order Date", mode="all")

    assert _groups(path, "Sheet 1") == ["1", "2"]
    assert _groups(path, "Sheet 2") == ["1", "2"]


@pytest.mark.parametrize(
    "parent",
    [
        "<shared-views><shared-view name='x'>{}</shared-view></shared-views>",
        "<dashboards><dashboard name='S' type-v2='storyboard'>{}</dashboard></dashboards>",
    ],
)
def test_number_is_above_those_outside_the_worksheets(
    write_twb: Callable[[str], Path], run_tool: RunTool, parent: str
) -> None:
    extra = parent.format("<filter filter-group='7' />")
    path = write_twb(BASE_TWB.replace("</workbook>", f"{extra}</workbook>"))

    _add(path, run_tool, shared=["Sheet 2"])

    assert _groups(path, "Sheet 1") == ["8"]


def test_an_old_group_partly_named_keeps_its_other_sheet(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _third_sheet(path, run_tool)
    _add(path, run_tool, shared=["Sheet 2", "Sheet 3"])

    reply = _add(path, run_tool, "sheet 1", shared=["sheet 2"], values=["West"])

    assert reply == (
        "Shared filter none:Region:nk: replaced on 'Sheet 1', 'Sheet 2'."
        " No longer shared; the old filter stays on 'Sheet 3'."
    )
    assert _groups(path, "Sheet 1") == _groups(path, "Sheet 2") == ["2"]
    assert _groups(path, "Sheet 3") == ["1"]


def test_existing_filter_box_on_another_sheet_is_named(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, "Sheet 2", mode="all")

    reply = _add(path, run_tool, shared=["Sheet 2"])

    assert reply.endswith("Filter cards on 'Sheet 2' stay."), reply
    assert _boxes(path, "Sheet 2") == 1


def test_existing_dashboard_card_of_another_sheet_is_named(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool)
    _board_card(path, run_tool)

    reply = _add(path, run_tool, "Sheet 2", shared=["Sheet 1"])

    assert reply.endswith("Filter cards on 'Sheet 1' stay."), reply
    assert _root(path).find(f".//zone[@param='{COLUMN}']") is not None


def test_names_match_in_any_case(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(path, run_tool, "SHEET 1", shared=["sheet 2"])

    assert reply == "Shared filter none:Region:nk: added on 'Sheet 1', 'Sheet 2'."


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"shared": []}, "two different worksheets"),
        ({"shared": ["sheet 1"]}, "two different worksheets"),
        ({"shared": ["Nope"]}, "'Nope' not found"),
        (
            {"shared": ["Sheet 2"], "filter_type": "quantitative", "mode": "min"},
            "categorical",
        ),
        (
            {
                "shared": ["Sheet 2"],
                "filter_type": "quantitative",
                "mode": "min",
                "apply_to": "rows",
            },
            "categorical",
        ),
        ({"shared": ["Sheet 2"], "values": []}, "'values' required"),
    ],
)
def test_refusals_leave_the_workbook_unchanged(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    fields: dict[str, Any],
    message: str,
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure, match=message):
        _add(path, run_tool, **fields)

    assert etree.tostring(_root(path)) == before


def test_a_sheet_of_another_datasource_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    first, mark, second = BASE_TWB.partition("<worksheet name='Sheet 2'>")
    second = second.replace("name='federated.sales' />", "name='other' />", 1)
    path = write_twb(first + mark + second)
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure, match="'Sheet 2' doesn't use .*'Sales'"):
        _add(path, run_tool, shared=["Sheet 2"])

    assert etree.tostring(_root(path)) == before


def test_replacing_or_removing_one_sheet_afterwards_says_it_was_shared(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _third_sheet(path, run_tool)
    _add(path, run_tool, shared=["Sheet 2", "Sheet 3"])

    replaced = _add(path, run_tool, values=["West"])
    removed = run_tool(
        remove_worksheet_filter,
        RemoveWorksheetFilterInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        field_name="Region",
    )

    assert replaced.endswith(
        "No longer shared; the old filter stays on 'Sheet 2', 'Sheet 3'."
    ), replaced
    assert removed.endswith("The shared filter stays on 'Sheet 3'."), removed


def test_duplicate_worksheet_keeps_the_number(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, shared=["Sheet 2"])

    _third_sheet(path, run_tool)

    assert _groups(path, "Sheet 3") == ["1"]
