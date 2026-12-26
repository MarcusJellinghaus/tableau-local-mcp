"""The filter box of a worksheet filter: the card in the sheet's window and <slices>.

Only ``mode: "all"`` shows a filter box. The card's ``param``, the slice entry and the
filter's ``column`` hold the same reference.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB, _replace_once

from tableau_local_mcp import state
from tableau_local_mcp.tools.encodings import SetLegendInput, tableau_set_legend
from tableau_local_mcp.tools.filters_worksheet import (
    AddRelativeDateFilterInput,
    AddWorksheetFilterInput,
    RemoveWorksheetFilterInput,
    tableau_add_relative_date_filter,
    tableau_add_worksheet_filter,
    tableau_remove_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_create import (
    DuplicateWorksheetInput,
    tableau_duplicate_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

_REGION = "[federated.sales].[none:Region:nk]"

_ORDER_DATE_OK = "[federated.sales].[none:Order Date:ok]"

_ORDER_DATE_QK = "[federated.sales].[none:Order Date:qk]"

_SHEET_1_WINDOW_OPEN = "<window class='worksheet' hidden='true' name='Sheet 1'>"

_STANDARD_CARDS = {"pages", "filters", "marks", "columns", "rows", "title"}


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _window(path: Path, name: str = "Sheet 1") -> etree._Element:
    return next(
        w
        for w in _root(path).findall("./windows/window[@class='worksheet']")
        if w.get("name") == name
    )


def _view(path: Path, name: str = "Sheet 1") -> etree._Element:
    sheet = next(w for w in _root(path).iter("worksheet") if w.get("name") == name)
    view = sheet.find("table/view")
    assert view is not None
    return view


def _filter_cards(win: etree._Element) -> list[etree._Element]:
    return [c for c in win.iter("card") if c.get("type") == "filter"]


def _add_all(
    run_tool: RunTool,
    path: Path,
    worksheet: str = "Sheet 1",
    field_name: str = "Region",
) -> str:
    return run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name=worksheet,
        field_name=field_name,
        mode="all",
    )


def _add_include(
    run_tool: RunTool, path: Path, field_name: str, values: list[str]
) -> str:
    return run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name=field_name,
        values=values,
    )


def _add_relative_date(run_tool: RunTool, path: Path) -> str:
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


def _remove(run_tool: RunTool, path: Path, field_name: str | None = None) -> str:
    return run_tool(
        tableau_remove_worksheet_filter,
        RemoveWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name=field_name,
    )


def _add_legend(run_tool: RunTool, path: Path) -> str:
    return run_tool(
        tableau_set_legend,
        SetLegendInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        legend_type="color",
    )


def _slice_texts(path: Path) -> list[str | None]:
    return [c.text for c in _view(path).findall("slices/column")]


def _without_sheet_1_window(text: str) -> str:
    """Cut Sheet 1's whole <window> out of the workbook text."""
    head, sep, tail = text.partition(_SHEET_1_WINDOW_OPEN)
    assert sep
    end = "</window>"
    result = head + tail[tail.index(end) + len(end) :]
    assert _SHEET_1_WINDOW_OPEN not in result
    return result


def _has_sheet_1_window(path: Path) -> bool:
    return any(
        w.get("name") == "Sheet 1"
        for w in _root(path).findall("./windows/window[@class='worksheet']")
    )


def _without_sheet_1_window_part(text: str, start: str, end: str) -> str:
    """Cut from ``start`` to the first ``end`` after it inside Sheet 1's window."""
    head, sep, tail = text.partition(_SHEET_1_WINDOW_OPEN)
    assert sep
    begin = tail.index(start)
    stop = tail.index(end, begin) + len(end)
    return head + sep + tail[:begin] + tail[stop:]


def test_all_writes_card_and_slice(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_all(run_tool, path)

    win = _window(path)
    cards = win.find("cards")
    assert cards is not None
    filter_cards = _filter_cards(win)
    assert len(filter_cards) == 1
    card = filter_cards[0]
    assert card.get("param") == _REGION
    assert card.get("pane-specification-id") is None
    strip = card.getparent()
    assert strip is not None
    assert strip.tag == "strip"
    assert strip.get("size") == "160"
    edge = strip.getparent()
    assert edge is not None
    assert edge.tag == "edge"
    assert edge.get("name") == "right"
    assert cards[-1] is edge

    view = _view(path)
    slice_columns = view.findall("slices/column")
    assert [c.text for c in slice_columns] == [_REGION]
    slices = view.find("slices")
    assert slices is not None
    following = slices.getnext()
    assert following is not None
    assert following.tag == "aggregation"

    filters = view.findall("filter")
    assert len(filters) == 1
    assert card.get("param") == slice_columns[0].text == filters[0].get("column")


def test_all_twice_keeps_one_card_and_slice(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_all(run_tool, path)
    _add_all(run_tool, path)

    assert len(_filter_cards(_window(path))) == 1
    assert len(_view(path).findall("slices/column")) == 1


@pytest.mark.parametrize(
    ("tool", "model", "args"),
    [
        (
            tableau_add_worksheet_filter,
            AddWorksheetFilterInput,
            {"field_name": "Region", "values": ["East"]},
        ),
        (
            tableau_add_worksheet_filter,
            AddWorksheetFilterInput,
            {"field_name": "Region", "mode": "exclude", "values": ["East"]},
        ),
        (
            tableau_add_worksheet_filter,
            AddWorksheetFilterInput,
            {
                "field_name": "Amount",
                "filter_type": "quantitative",
                "mode": "range",
                "min_value": "0",
                "max_value": "10",
            },
        ),
        (
            tableau_add_relative_date_filter,
            AddRelativeDateFilterInput,
            {
                "field_name": "Order Date",
                "period_type": "months",
                "range_type": "last",
                "range_n": 3,
            },
        ),
    ],
    ids=["include", "exclude", "quantitative_range", "relative_date"],
)
def test_other_filters_show_no_box(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    tool: Callable[..., Any],
    model: type[Any],
    args: dict[str, Any],
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(tool, model, filepath=str(path), worksheet_name="Sheet 1", **args)

    assert not _filter_cards(_window(path))
    assert _view(path).find("slices") is None


def test_slices_after_shelf_sort_and_before_aggregation(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    sheet_1, sep, rest = BASE_TWB.partition("<worksheet name='Sheet 2'>")
    sheet_1 = _replace_once(
        sheet_1,
        "<aggregation value='true' />",
        "<single-value-per-nest-shelf-sorts />\n<aggregation value='true' />",
    )
    path = write_twb(sheet_1 + sep + rest)
    _add_all(run_tool, path)

    slices = _view(path).find("slices")
    assert slices is not None
    previous, following = slices.getprevious(), slices.getnext()
    assert previous is not None
    assert previous.tag == "single-value-per-nest-shelf-sorts"
    assert following is not None
    assert following.tag == "aggregation"


def test_legend_and_filter_card_share_the_right_edge(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_set_legend,
        SetLegendInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        legend_type="color",
    )
    _add_all(run_tool, path)

    win = _window(path)
    edges = [e for e in win.iter("edge") if e.get("name") == "right"]
    assert len(edges) == 1
    assert len(edges[0].findall("strip")) == 2
    legend = next(c for c in win.iter("card") if c.get("type") == "color")
    assert legend.get("pane-specification-id") == "0"
    (card,) = _filter_cards(win)
    assert card.get("pane-specification-id") is None


def test_window_without_cards_gets_cards(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    text = _without_sheet_1_window_part(BASE_TWB, "<cards>", "</cards>")
    sheet_1_window = text.partition(_SHEET_1_WINDOW_OPEN)[2].split("</window>")[0]
    assert "<cards>" not in sheet_1_window
    path = write_twb(text)
    _add_all(run_tool, path)

    win = _window(path)
    assert win[0].tag == "cards"
    assert [c.get("param") for c in _filter_cards(win)] == [_REGION]


def test_sheet_without_window_gets_one(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_without_sheet_1_window(BASE_TWB))
    _add_all(run_tool, path)

    win = _window(path)
    card_types = {c.get("type") for c in win.iter("card")}
    assert card_types == _STANDARD_CARDS | {"filter"}
    assert [c.get("param") for c in _filter_cards(win)] == [_REGION]


def test_duplicate_copies_card_and_slice(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_all(run_tool, path)
    run_tool(
        tableau_duplicate_worksheet,
        DuplicateWorksheetInput,
        filepath=str(path),
        source_worksheet="Sheet 1",
        new_name="Sheet 3",
    )

    assert [c.get("param") for c in _filter_cards(_window(path, "Sheet 3"))] == [
        _REGION
    ]
    assert [c.text for c in _view(path, "Sheet 3").findall("slices/column")] == [
        _REGION
    ]


def test_reply_names_the_filter_box(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = _add_all(run_tool, path)

    assert "**Filter:** all values, filter box shown on the sheet" in reply
    assert "quick filter" not in reply.lower()


def test_remove_one_keeps_other_boxes_and_cards(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_legend(run_tool, path)
    _add_all(run_tool, path)
    _add_all(run_tool, path, field_name="Order Date")
    _remove(run_tool, path, "Region")

    win = _window(path)
    assert [c.get("param") for c in _filter_cards(win)] == [_ORDER_DATE_OK]
    assert _slice_texts(path) == [_ORDER_DATE_OK]
    card_types = {c.get("type") for c in win.iter("card")}
    assert card_types == _STANDARD_CARDS | {"filter", "color"}


def test_remove_all_drops_every_box_and_slices(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_legend(run_tool, path)
    _add_all(run_tool, path)
    _add_all(run_tool, path, field_name="Order Date")
    _remove(run_tool, path)

    win = _window(path)
    assert not _filter_cards(win)
    assert _view(path).find("slices") is None
    legend = next(c for c in win.iter("card") if c.get("type") == "color")
    strip = legend.getparent()
    assert strip is not None
    edge = strip.getparent()
    assert edge is not None
    assert edge.get("name") == "right"


def test_remove_all_keeps_boxes_no_filter_uses(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    other = "[federated.sales].[none:Unused:nk]"
    path = write_twb(BASE_TWB)
    _add_all(run_tool, path)
    cards = _window(path).find("cards")
    assert cards is not None
    strip = etree.SubElement(cards[-1], "strip", size="160")
    etree.SubElement(strip, "card", param=other, type="filter")
    slices = _view(path).find("slices")
    assert slices is not None
    etree.SubElement(slices, "column").text = other
    _remove(run_tool, path)

    assert [c.get("param") for c in _filter_cards(_window(path))] == [other]
    assert _slice_texts(path) == [other]


def test_remove_leaves_dashboard_window_of_same_name(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_all(run_tool, path)
    windows = _root(path).find("windows")
    assert windows is not None
    # First in <windows>, so a match by name alone would find it before the sheet's
    dashboard = etree.Element("window", {"class": "dashboard"})
    dashboard.set("name", "Sheet 1")
    windows.insert(0, dashboard)
    strip = etree.SubElement(
        etree.SubElement(etree.SubElement(dashboard, "cards"), "edge", name="right"),
        "strip",
        size="160",
    )
    etree.SubElement(strip, "card", param=_REGION, type="filter")
    _remove(run_tool, path, "Region")

    assert not _filter_cards(_window(path))
    assert [c.get("param") for c in _filter_cards(dashboard)] == [_REGION]


def test_include_replacing_all_keeps_box(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_all(run_tool, path)
    _add_include(run_tool, path, "Region", ["East"])

    assert [c.get("param") for c in _filter_cards(_window(path))] == [_REGION]
    assert _slice_texts(path) == [_REGION]


def test_relative_date_replacing_all_drops_box(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_all(run_tool, path, field_name="Order Date")
    assert _slice_texts(path) == [_ORDER_DATE_OK]
    _add_relative_date(run_tool, path)

    assert not _filter_cards(_window(path))
    assert _view(path).find("slices") is None
    assert [f.get("column") for f in _view(path).findall("filter")] == [_ORDER_DATE_QK]


def test_remove_without_window_creates_none(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_without_sheet_1_window(BASE_TWB))
    _add_include(run_tool, path, "Region", ["East"])
    _remove(run_tool, path, "Region")

    assert not _view(path).findall("filter")
    assert not _has_sheet_1_window(path)


def test_relative_date_replacing_without_window_creates_none(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_without_sheet_1_window(BASE_TWB))
    _add_include(run_tool, path, "Order Date", ["#2024-01-01#"])
    assert [f.get("column") for f in _view(path).findall("filter")] == [_ORDER_DATE_OK]
    _add_relative_date(run_tool, path)

    assert [f.get("column") for f in _view(path).findall("filter")] == [_ORDER_DATE_QK]
    assert not _has_sheet_1_window(path)
