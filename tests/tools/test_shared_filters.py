"""Replacing a shared worksheet filter names the other sheets that keep the old filter.

Filters of several sheets with the same ``filter-group`` number are one shared filter
in Tableau. A replacement changes only the named sheet; the new filter gets no
``filter-group``, and the reply names the other sheets that keep the old filter.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    tableau_add_dashboard_item,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddRelativeDateFilterInput,
    AddWorksheetFilterInput,
    RemoveWorksheetFilterInput,
    tableau_add_relative_date_filter,
    tableau_add_worksheet_filter,
    tableau_remove_worksheet_filter,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

REGION: dict[str, Any] = {"field_name": "Region", "values": ["East"]}
ORDER_DATE_ALL: dict[str, Any] = {
    "field_name": "Order Date",
    "filter_type": "categorical",
    "mode": "all",
}
NOTE = "No longer shared; the old filter stays on 'Sheet 2'."
KEEP_NOTE = "The shared filter stays on 'Sheet 2'."


def _root(path: Path) -> etree._Element:
    """Return the root of the workbook cached for ``path``."""
    return state.context.workbooks[_check_path(str(path))].getroot()


def _view(path: Path, sheet: str) -> etree._Element:
    view = _root(path).find(f"./worksheets/worksheet[@name='{sheet}']/table/view")
    assert view is not None, sheet
    return view


def _filters(path: Path, sheet: str) -> list[etree._Element]:
    return _view(path, sheet).findall("filter")


def _add(path: Path, run_tool: RunTool, sheet: str = "Sheet 1", **fields: Any) -> str:
    return run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name=sheet,
        **fields,
    )


def _add_grouped(
    path: Path, run_tool: RunTool, sheet: str, group: str, **fields: Any
) -> None:
    """Add a filter to ``sheet`` and put that sheet's filters in ``group``."""
    _add(path, run_tool, sheet, **fields)
    for filt in _filters(path, sheet):
        filt.set("filter-group", group)


def _add_relative(path: Path, run_tool: RunTool) -> str:
    """Add a last-3-months filter on Order Date to Sheet 1 and return the reply."""
    return run_tool(
        tableau_add_relative_date_filter,
        AddRelativeDateFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Order Date",
        period_type="months",
        range_type="last",
        range_n=3,
    )


def _remove(path: Path, run_tool: RunTool, **fields: Any) -> str:
    """Remove filters from Sheet 1 and return the reply."""
    return run_tool(
        tableau_remove_worksheet_filter,
        RemoveWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        **fields,
    )


def test_replacing_a_shared_filter_names_the_other_sheet(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    path = write_twb(BASE_TWB)
    _add_grouped(path, run_tool, "Sheet 1", "1", **REGION)
    _add_grouped(path, run_tool, "Sheet 2", "1", **REGION)
    before = etree.tostring(_view(path, "Sheet 2"))

    reply = _add(path, run_tool, **{**REGION, "values": ["West"]})

    assert reply.endswith(NOTE), reply
    [new] = _filters(path, "Sheet 1")
    assert new.get("filter-group") is None
    assert etree.tostring(_view(path, "Sheet 2")) == before
    assert schema_errors(path) == []


def test_replacing_a_filter_that_is_not_shared_has_no_note(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, **REGION)
    _add(path, run_tool, "Sheet 2", **REGION)

    reply = _add(path, run_tool, **{**REGION, "values": ["West"]})

    assert reply == "Replaced filter none:Region:nk on 'Sheet 1'."


def test_a_number_no_other_sheet_has_gives_no_note(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_grouped(path, run_tool, "Sheet 1", "1", **REGION)
    _add_grouped(path, run_tool, "Sheet 2", "3", **REGION)

    reply = _add(path, run_tool, **{**REGION, "values": ["West"]})

    assert reply == "Replaced filter none:Region:nk on 'Sheet 1'."


def test_a_second_replacement_has_no_note(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_grouped(path, run_tool, "Sheet 1", "1", **REGION)
    _add_grouped(path, run_tool, "Sheet 2", "1", **REGION)
    _add(path, run_tool, **{**REGION, "values": ["West"]})

    reply = _add(path, run_tool, **{**REGION, "values": ["North"]})

    assert reply == "Replaced filter none:Region:nk on 'Sheet 1'."


def test_relative_date_filter_replacing_a_shared_filter_names_the_other_sheet(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_grouped(path, run_tool, "Sheet 1", "1", **ORDER_DATE_ALL)
    _add_grouped(path, run_tool, "Sheet 2", "1", **ORDER_DATE_ALL)

    reply = _add_relative(path, run_tool)

    assert reply == (
        f"Replaced relative date filter of 'Order Date' on 'Sheet 1'. {NOTE}"
    )
    [new] = _filters(path, "Sheet 1")
    assert new.get("filter-group") is None


def test_sharing_note_comes_before_the_removed_card(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_grouped(path, run_tool, "Sheet 1", "1", **ORDER_DATE_ALL)
    _add_grouped(path, run_tool, "Sheet 2", "1", **ORDER_DATE_ALL)
    run_tool(
        tableau_add_dashboard_item,
        AddDashboardItemInput,
        filepath=str(path),
        dashboard_name="Dash",
        item_type="filter",
        worksheet_name="Sheet 1",
        field_name="Order Date",
    )

    reply = _add_relative(path, run_tool)

    assert reply == (
        f"Replaced relative date filter of 'Order Date' on 'Sheet 1'. {NOTE}"
        " Also removed: filter card from dashboard 'Dash'."
    )


def test_removing_a_shared_filter_names_the_other_sheet(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_grouped(path, run_tool, "Sheet 1", "1", **REGION)
    _add_grouped(path, run_tool, "Sheet 2", "1", **REGION)
    before = etree.tostring(_view(path, "Sheet 2"))

    reply = _remove(path, run_tool, field_name="Region")

    assert reply.endswith(KEEP_NOTE), reply
    assert etree.tostring(_view(path, "Sheet 2")) == before
    [kept] = _filters(path, "Sheet 2")
    assert kept.get("filter-group") == "1"


def test_removing_two_shared_filters_names_the_other_sheet_once(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, **REGION)
    _add(path, run_tool, **ORDER_DATE_ALL)
    _add(path, run_tool, "Sheet 2", **REGION)
    _add(path, run_tool, "Sheet 2", **ORDER_DATE_ALL)
    for sheet in ("Sheet 1", "Sheet 2"):
        for filt in _filters(path, sheet):
            filt.set("filter-group", "1" if "Region" in filt.get("column", "") else "2")

    reply = _remove(path, run_tool, remove_all=True)

    assert reply == f"Removed 2 filters from 'Sheet 1'. {KEEP_NOTE}"


def test_removing_a_filter_that_is_not_shared_has_no_note(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add(path, run_tool, **REGION)
    _add(path, run_tool, "Sheet 2", **REGION)

    reply = _remove(path, run_tool, field_name="Region")

    assert reply == "Removed 1 filter from 'Sheet 1'."


def test_keep_note_comes_before_the_removed_card(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_grouped(path, run_tool, "Sheet 1", "1", **REGION)
    _add_grouped(path, run_tool, "Sheet 2", "1", **REGION)
    run_tool(
        tableau_add_dashboard_item,
        AddDashboardItemInput,
        filepath=str(path),
        dashboard_name="Dash",
        item_type="filter",
        worksheet_name="Sheet 1",
        field_name="Region",
    )

    reply = _remove(path, run_tool, field_name="Region")

    assert reply == (
        f"Removed 1 filter from 'Sheet 1'. {KEEP_NOTE}"
        " Also removed: filter card from dashboard 'Dash'."
    )
