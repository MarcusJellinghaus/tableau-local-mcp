"""A setting the call leaves out stays as it is in the workbook."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.annotations import AddTotalsInput, tableau_add_totals
from tableau_local_mcp.tools.themes import ApplyThemeInput, tableau_apply_theme
from tableau_local_mcp.workbook_io import _check_path


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns."""
    return sheet_workbook(["Amount"], ["Region"])


def _totals(path: Path, **kwargs: Any) -> str:
    params = AddTotalsInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", **kwargs}
    )
    reply: str = asyncio.run(tableau_add_totals(params))
    return reply


def _theme(path: Path, **kwargs: Any) -> str:
    params = ApplyThemeInput.model_validate(
        {"filepath": str(path), "theme_name": "Test", **kwargs}
    )
    reply: str = asyncio.run(tableau_apply_theme(params))
    return reply


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _table(path: Path) -> etree._Element:
    table = _root(path).find(".//worksheet[@name='Sheet 1']/table")
    assert table is not None
    return table


def _total_shelves(path: Path) -> list[str]:
    """The shelves of Sheet 1 that carry a grand total."""
    return [
        child.tag
        for child in _table(path)
        if child.tag in ("rows", "cols") and child.get("total") == "true"
    ]


def _formats(path: Path, *attrs: str) -> list[tuple[str, dict[str, str]]]:
    """(rule element, format attributes) of Sheet 1's formats of ``attrs``."""
    return [
        (str(rule.get("element")), {str(k): str(v) for k, v in fmt.items()})
        for rule in _table(path).findall("style/style-rule")
        for fmt in rule.findall("format")
        if fmt.get("attr") in attrs
    ]


@pytest.mark.parametrize(
    ("side", "shelf"), [("row_totals", "cols"), ("col_totals", "rows")]
)
def test_one_side_keeps_the_other(workbook: Path, side: str, shelf: str) -> None:
    other = "col_totals" if side == "row_totals" else "row_totals"
    _totals(workbook, **{other: True})
    _totals(workbook, **{side: True})
    assert sorted(_total_shelves(workbook)) == ["cols", "rows"]
    _totals(workbook, **{side: False})
    assert _total_shelves(workbook) == [t for t in ("rows", "cols") if t != shelf]


def test_reply_names_only_the_sides_given(workbook: Path) -> None:
    assert _totals(workbook, row_totals=True) == "Grand totals on 'Sheet 1': rows on."
    assert _totals(workbook, col_totals=True) == (
        "Grand totals on 'Sheet 1': columns on."
    )


def test_both_false_removes_both(workbook: Path) -> None:
    _totals(workbook, row_totals=True, col_totals=True)
    reply = _totals(workbook, row_totals=False, col_totals=False)
    assert reply == "Grand totals on 'Sheet 1': rows off, columns off."
    assert _total_shelves(workbook) == []


@pytest.mark.parametrize(
    ("kwargs", "what"),
    [
        ({"row_totals": False}, "row grand totals"),
        ({"col_totals": False}, "column grand totals"),
        ({"row_totals": False, "col_totals": False}, "grand totals"),
    ],
)
def test_removing_what_is_not_there_changes_nothing(
    workbook: Path, kwargs: dict[str, bool], what: str
) -> None:
    _totals(workbook, row_totals=True)
    _totals(workbook, row_totals=False)
    before = etree.tostring(_root(workbook))
    assert _totals(workbook, **kwargs) == f"No change: 'Sheet 1' has no {what}."
    assert etree.tostring(_root(workbook)) == before


def test_neither_side_is_refused(workbook: Path) -> None:
    with pytest.raises(
        ToolFailure, match=r"^Nothing to change: give row_totals or col_totals\.$"
    ):
        _totals(workbook)


_COLOURS = ("background-color", "band-color", "band-size", "color")


def test_theme_with_only_a_font_keeps_the_colours(workbook: Path) -> None:
    _theme(
        workbook,
        background_color="#111111",
        row_band_color="#222222",
        text_color="#eeeeee",
    )
    before = _formats(workbook, *_COLOURS)
    _theme(workbook, font_family="Inter")
    assert _formats(workbook, *_COLOURS) == before
    assert ("worksheet", {"attr": "font-family", "value": "Inter"}) in _formats(
        workbook, "font-family"
    )


def test_theme_keeps_the_narrower_formats_of_a_rule(workbook: Path) -> None:
    """A format for one field or for totals is not the setting the theme names."""
    _theme(workbook, font_family="Inter")
    style = _table(workbook).find("style")
    assert style is not None
    rule = etree.SubElement(style, "style-rule", element="cell")
    etree.SubElement(rule, "format", attr="color", field="[x]", value="#ff0000")
    etree.SubElement(
        rule, "format", {"attr": "color", "data-class": "total", "value": "#00ff00"}
    )
    _theme(workbook, text_color="#eeeeee")
    assert [f for element, f in _formats(workbook, "color") if element == "cell"] == [
        {"attr": "color", "field": "[x]", "value": "#ff0000"},
        {"attr": "color", "data-class": "total", "value": "#00ff00"},
        {"attr": "color", "value": "#eeeeee"},
    ]


def test_repeated_theme_leaves_the_same_xml(workbook: Path) -> None:
    _theme(workbook, background_color="#111111", text_color="#eeeeee")
    before = etree.tostring(_root(workbook))
    _theme(workbook, background_color="#111111", text_color="#eeeeee")
    assert etree.tostring(_root(workbook)) == before
