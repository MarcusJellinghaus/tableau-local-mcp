"""Removing a worksheet filter removes its filter zones on dashboards and stories.

A zone goes only when its kind is ``filter``, its ``name`` is the sheet and its ``param``
is the stored filter's ``column``; device layouts, nested containers and stories count.
Replacing a filter with one of another column reference removes the old filter's zones;
a replacement with the same reference keeps them.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.calc_fields import (
    RemoveCalculatedFieldInput,
    tableau_remove_calculated_field,
)
from tableau_local_mcp.tools.dashboard_objects import (
    AddDashboardFilterInput,
    tableau_add_dashboard_filter,
)
from tableau_local_mcp.tools.dashboards import (
    ModifyDashboardInput,
    tableau_modify_dashboard,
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
AMOUNT: dict[str, Any] = {
    "field_name": "Amount",
    "filter_type": "quantitative",
    "mode": "min",
    "min_value": "0",
}
ORDER_DATE_ALL: dict[str, Any] = {
    "field_name": "Order Date",
    "filter_type": "categorical",
    "mode": "all",
}


def _root(path: Path) -> etree._Element:
    """Return the root of the workbook cached for ``path``."""
    return state.context.workbooks[_check_path(str(path))].getroot()


def _dashboard(path: Path, name: str) -> etree._Element:
    found = _root(path).find(f"./dashboards/dashboard[@name='{name}']")
    assert found is not None, name
    return found


def _add_filter(
    path: Path, run_tool: RunTool, sheet: str = "Sheet 1", **fields: Any
) -> str:
    """Add a worksheet filter and return the ``column`` the view stores for it."""
    before = (
        {f.get("column") for f in _filters(path, sheet)} if _cached(path) else set()
    )
    reply = run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name=sheet,
        **fields,
    )
    added = [
        str(f.get("column"))
        for f in _filters(path, sheet)
        if f.get("column") not in before
    ]
    assert len(added) == 1, reply
    return added[0]


def _cached(path: Path) -> bool:
    return _check_path(str(path)) in state.context.workbooks


def _filters(path: Path, sheet: str = "Sheet 1") -> list[etree._Element]:
    return _root(path).findall(
        f"./worksheets/worksheet[@name='{sheet}']/table/view/filter"
    )


def _add_card(
    path: Path, run_tool: RunTool, field: str, sheet: str = "Sheet 1"
) -> None:
    """Add a filter card for ``field`` of ``sheet`` to the dashboard Dash."""
    run_tool(
        tableau_add_dashboard_filter,
        AddDashboardFilterInput,
        filepath=str(path),
        dashboard_name="Dash",
        worksheet_name=sheet,
        field_name=field,
    )


def _place_sheet_2(path: Path, run_tool: RunTool) -> None:
    """Put Sheet 2 on Dash, so its filter cards may go there."""
    run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="Dash",
        add_worksheet="Sheet 2",
    )


def _remove(path: Path, run_tool: RunTool, field: str | None = None) -> str:
    return run_tool(
        tableau_remove_worksheet_filter,
        RemoveWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name=field,
    )


def _zone(
    parent: etree._Element, column: str, sheet: str = "Sheet 1", kind: str = "type-v2"
) -> None:
    """Add a filter zone of ``sheet`` for ``column`` to ``parent``."""
    etree.SubElement(
        parent,
        "zone",
        {
            "h": "10000",
            "id": "90",
            "name": sheet,
            "param": column,
            kind: "filter",
            "w": "20000",
            "x": "0",
            "y": "0",
        },
    )


def _board(path: Path, name: str, story: bool = False) -> etree._Element:
    """Add a dashboard (or story) to the workbook and return its ``<zones>``."""
    dashboards = _root(path).find("./dashboards")
    assert dashboards is not None
    board = etree.SubElement(dashboards, "dashboard", name=name)
    if story:
        board.set("type-v2", "storyboard")
    return etree.SubElement(board, "zones")


def _dash_zones(path: Path) -> etree._Element:
    zones = _dashboard(path, "Dash").find("zones")
    assert zones is not None
    return zones


def _phone_zones(path: Path) -> etree._Element:
    layout = _dashboard(path, "Dash").find("devicelayouts/devicelayout")
    assert layout is not None
    return etree.SubElement(layout, "zones")


def _zones_of(path: Path, column: str) -> list[etree._Element]:
    return [z for z in _root(path).iter("zone") if z.get("param") == column]


def test_removed_filter_takes_its_card_off_the_dashboard(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **REGION)
    _add_card(path, run_tool, "Region")
    assert len(_zones_of(path, column)) == 1

    reply = _remove(path, run_tool, "Region")

    assert _zones_of(path, column) == []
    assert reply == (
        "Removed 1 filter from 'Sheet 1'. "
        "Also removed: filter card from dashboard 'Dash'."
    )
    assert schema_errors(path) == []


def test_filter_on_no_dashboard_keeps_the_plain_reply(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_filter(path, run_tool, **REGION)

    assert _remove(path, run_tool, "Region") == "Removed 1 filter from 'Sheet 1'."


def test_cards_on_two_dashboards_are_removed(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **REGION)
    _add_card(path, run_tool, "Region")
    _zone(_board(path, "Dash 2"), column)

    reply = _remove(path, run_tool, "Region")

    assert _zones_of(path, column) == []
    assert reply.endswith(
        "Also removed: filter cards from dashboard 'Dash', dashboard 'Dash 2'."
    )


def test_two_cards_on_one_dashboard_name_it_once(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **REGION)
    _add_card(path, run_tool, "Region")
    _add_card(path, run_tool, "Region")
    assert len(_zones_of(path, column)) == 2

    reply = _remove(path, run_tool, "Region")

    assert _zones_of(path, column) == []
    assert reply.endswith("Also removed: filter cards from dashboard 'Dash'.")


def test_removing_all_filters_removes_all_their_cards(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    region = _add_filter(path, run_tool, **REGION)
    amount = _add_filter(path, run_tool, **AMOUNT)
    _add_card(path, run_tool, "Region")
    _add_card(path, run_tool, "Amount")

    reply = _remove(path, run_tool)

    assert _zones_of(path, region) == []
    assert _zones_of(path, amount) == []
    assert reply == (
        "Removed 2 filters from 'Sheet 1'. "
        "Also removed: filter cards from dashboard 'Dash'."
    )


def test_cards_in_phone_layout_and_nested_container_are_removed(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **REGION)
    _zone(_phone_zones(path), column)
    container = next(
        z for z in _dashboard(path, "Dash").iter("zone") if z.get("param") == "vert"
    )
    _zone(container, column)

    reply = _remove(path, run_tool, "Region")

    assert _zones_of(path, column) == []
    assert reply.endswith("Also removed: filter cards from dashboard 'Dash'.")
    assert container.getparent() is not None


def test_card_in_a_story_is_removed(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **REGION)
    _zone(_board(path, "Story", story=True), column)

    reply = _remove(path, run_tool, "Region")

    assert _zones_of(path, column) == []
    assert reply.endswith("Also removed: filter card from story 'Story'.")


def test_other_sheets_card_on_the_same_field_stays(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **REGION)
    other = _add_filter(path, run_tool, "Sheet 2", **REGION)
    _place_sheet_2(path, run_tool)
    _add_card(path, run_tool, "Region")
    _add_card(path, run_tool, "Region", "Sheet 2")

    _remove(path, run_tool, "Region")

    left = [z for z in _root(path).iter("zone") if z.get("type-v2") == "filter"]
    assert [(z.get("name"), z.get("param")) for z in left] == [("Sheet 2", other)]
    assert [f.get("column") for f in _filters(path, "Sheet 2")] == [other]
    assert column == other


def test_card_of_another_derivation_of_the_field_stays(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    plain = _add_filter(
        path, run_tool, field_name="Order Date", filter_type="categorical", mode="all"
    )
    year = plain.replace("[none:", "[yr:")
    view = _root(path).find("./worksheets/worksheet[@name='Sheet 1']/table/view")
    assert view is not None
    etree.SubElement(view, "filter", {"class": "categorical", "column": year})
    _add_card(path, run_tool, "Order Date")
    _zone(_dash_zones(path), year)

    reply = _remove(path, run_tool, "yr:Order Date:ok")

    assert reply.startswith("Removed 1 filter from 'Sheet 1'.")
    assert _zones_of(path, year) == []
    assert len(_zones_of(path, plain)) == 1
    assert [f.get("column") for f in _filters(path)] == [plain]


def test_zone_kind_in_the_type_attribute_is_found(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **REGION)
    _zone(_dash_zones(path), column, kind="type")

    reply = _remove(path, run_tool, "Region")

    assert _zones_of(path, column) == []
    assert reply.endswith("Also removed: filter card from dashboard 'Dash'.")


def test_calculated_field_can_be_removed_after_its_filter(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(
        path,
        run_tool,
        field_name="Profit Ratio",
        filter_type="quantitative",
        mode="min",
        min_value="0",
    )
    _zone(_phone_zones(path), column)

    _remove(path, run_tool, "Profit Ratio")
    reply = run_tool(
        tableau_remove_calculated_field,
        RemoveCalculatedFieldInput,
        filepath=str(path),
        datasource_name="Sales",
        field_name="Profit Ratio",
    )

    assert "Profit Ratio" in reply
    assert _zones_of(path, column) == []


def test_reply_names_ten_dashboards_then_the_rest(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **REGION)
    for i in range(1, 13):
        _zone(_board(path, f"D{i}"), column)

    reply = _remove(path, run_tool, "Region")

    named = ", ".join(f"dashboard 'D{i}'" for i in range(1, 11))
    assert reply.endswith(f"Also removed: filter cards from {named}, 2 more.")
    assert _zones_of(path, column) == []


def _add_relative(path: Path, run_tool: RunTool, sheet: str = "Sheet 1") -> str:
    """Add a last-3-months filter on Order Date to ``sheet`` and return the reply."""
    return run_tool(
        tableau_add_relative_date_filter,
        AddRelativeDateFilterInput,
        filepath=str(path),
        worksheet_name=sheet,
        field_name="Order Date",
        period_type="months",
        range_type="last",
        range_n=3,
    )


def _columns(path: Path, sheet: str = "Sheet 1") -> list[str]:
    return [str(f.get("column")) for f in _filters(path, sheet)]


def test_relative_date_filter_replacing_a_categorical_one_removes_its_card(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    path = write_twb(BASE_TWB)
    old = _add_filter(path, run_tool, **ORDER_DATE_ALL)
    _add_card(path, run_tool, "Order Date")
    assert len(_zones_of(path, old)) == 1

    reply = _add_relative(path, run_tool)

    assert _zones_of(path, old) == []
    assert _columns(path) == [old.replace(":ok]", ":qk]")]
    assert reply == (
        "Replaced relative date filter of 'Order Date' on 'Sheet 1'. "
        "Also removed: filter card from dashboard 'Dash'."
    )
    assert schema_errors(path) == []


def test_categorical_filter_replacing_a_relative_date_one_removes_its_card(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_relative(path, run_tool)
    [old] = _columns(path)
    _add_card(path, run_tool, "Order Date")
    assert len(_zones_of(path, old)) == 1

    reply = run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        **ORDER_DATE_ALL,
    )

    assert _zones_of(path, old) == []
    assert _columns(path) == [old.replace(":qk]", ":ok]")]
    assert reply == (
        "Replaced filter none:Order Date:ok on 'Sheet 1'. "
        "Also removed: filter card from dashboard 'Dash'."
    )


def test_replacement_with_the_same_reference_keeps_the_card(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **REGION)
    _add_card(path, run_tool, "Region")

    reply = run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        **{**REGION, "values": ["West"]},
    )

    assert reply == "Replaced filter none:Region:nk on 'Sheet 1'."
    assert len(_zones_of(path, column)) == 1


def test_replacing_another_sheets_filter_keeps_this_sheets_card(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    column = _add_filter(path, run_tool, **ORDER_DATE_ALL)
    _add_filter(path, run_tool, "Sheet 2", **ORDER_DATE_ALL)
    _place_sheet_2(path, run_tool)
    _add_card(path, run_tool, "Order Date")
    _add_card(path, run_tool, "Order Date", "Sheet 2")

    reply = _add_relative(path, run_tool, "Sheet 2")

    left = [z for z in _root(path).iter("zone") if z.get("type-v2") == "filter"]
    assert [(z.get("name"), z.get("param")) for z in left] == [("Sheet 1", column)]
    assert _columns(path) == [column]
    assert reply.endswith("Also removed: filter card from dashboard 'Dash'.")


def test_replacement_keeps_the_card_of_another_derivation(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    plain = _add_filter(path, run_tool, **ORDER_DATE_ALL)
    year = plain.replace("[none:", "[yr:")
    view = _root(path).find("./worksheets/worksheet[@name='Sheet 1']/table/view")
    assert view is not None
    etree.SubElement(view, "filter", {"class": "categorical", "column": year})
    _add_card(path, run_tool, "Order Date")
    _zone(_dash_zones(path), year)

    reply = _add_relative(path, run_tool)

    assert reply.endswith("Also removed: filter card from dashboard 'Dash'.")
    assert _zones_of(path, plain) == []
    assert len(_zones_of(path, year)) == 1
    assert year in _columns(path)
