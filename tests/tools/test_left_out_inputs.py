"""A setting the call leaves out stays as it is in the workbook."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.annotations import AddTotalsInput, add_totals
from tableau_local_mcp.tools.formatting import ModifyAxisInput, modify_axis
from tableau_local_mcp.tools.mark_properties import ModifyLegendInput
from tableau_local_mcp.tools.parameters import (
    ModifyParameterInput,
    modify_parameter,
)
from tableau_local_mcp.tools.tooltips import ModifyTooltipInput, modify_tooltip
from tableau_local_mcp.tools.workbook_format import (
    ModifyWorkbookFormatInput,
    modify_workbook_format,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns."""
    return sheet_workbook(["Amount"], ["Region"])


def _totals(path: Path, **kwargs: Any) -> str:
    params = AddTotalsInput.model_validate(
        {"file_path": str(path), "worksheet_name": "Sheet 1", **kwargs}
    )
    reply: str = asyncio.run(add_totals(params))
    return reply


def _theme(path: Path, **kwargs: Any) -> str:
    params = ModifyWorkbookFormatInput.model_validate(
        {"file_path": str(path), **kwargs}
    )
    reply: str = asyncio.run(modify_workbook_format(params))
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
    ("side", "shelf"), [("row_grand_totals", "cols"), ("column_grand_totals", "rows")]
)
def test_one_side_keeps_the_other(workbook: Path, side: str, shelf: str) -> None:
    other = "column_grand_totals" if side == "row_grand_totals" else "row_grand_totals"
    _totals(workbook, **{other: True})
    _totals(workbook, **{side: True})
    assert sorted(_total_shelves(workbook)) == ["cols", "rows"]
    _totals(workbook, **{side: False})
    assert _total_shelves(workbook) == [t for t in ("rows", "cols") if t != shelf]


def test_reply_names_only_the_sides_given(workbook: Path) -> None:
    assert (
        _totals(workbook, row_grand_totals=True)
        == "Grand totals on 'Sheet 1': rows on."
    )
    assert _totals(workbook, column_grand_totals=True) == (
        "Grand totals on 'Sheet 1': columns on."
    )


def test_both_false_removes_both(workbook: Path) -> None:
    _totals(workbook, row_grand_totals=True, column_grand_totals=True)
    reply = _totals(workbook, row_grand_totals=False, column_grand_totals=False)
    assert reply == "Grand totals on 'Sheet 1': rows off, columns off."
    assert _total_shelves(workbook) == []


@pytest.mark.parametrize(
    ("kwargs", "what"),
    [
        ({"row_grand_totals": False}, "row grand totals"),
        ({"column_grand_totals": False}, "column grand totals"),
        ({"row_grand_totals": False, "column_grand_totals": False}, "grand totals"),
    ],
)
def test_removing_what_is_not_there_changes_nothing(
    workbook: Path, kwargs: dict[str, bool], what: str
) -> None:
    _totals(workbook, row_grand_totals=True)
    _totals(workbook, row_grand_totals=False)
    before = etree.tostring(_root(workbook))
    assert _totals(workbook, **kwargs) == f"No change: 'Sheet 1' has no {what}."
    assert etree.tostring(_root(workbook)) == before


def test_neither_side_is_refused(workbook: Path) -> None:
    with pytest.raises(
        ToolFailure,
        match=r"^Nothing to change: give row_grand_totals or column_grand_totals\.$",
    ):
        _totals(workbook)


_COLOURS = ("background-color", "band-color", "band-size", "color")


def test_theme_with_only_a_font_keeps_the_colours(workbook: Path) -> None:
    _theme(
        workbook,
        background_color="#111111",
        row_band_color="#222222",
        font_color="#eeeeee",
    )
    before = _formats(workbook, *_COLOURS)
    _theme(workbook, font_name="Inter")
    assert _formats(workbook, *_COLOURS) == before
    assert ("worksheet", {"attr": "font-family", "value": "Inter"}) in _formats(
        workbook, "font-family"
    )


def test_theme_keeps_the_narrower_formats_of_a_rule(workbook: Path) -> None:
    """A format for one field or for totals is not the setting the theme names."""
    _theme(workbook, font_name="Inter")
    style = _table(workbook).find("style")
    assert style is not None
    rule = etree.SubElement(style, "style-rule", element="cell")
    etree.SubElement(rule, "format", attr="color", field="[x]", value="#ff0000")
    etree.SubElement(
        rule, "format", {"attr": "color", "data-class": "total", "value": "#00ff00"}
    )
    _theme(workbook, font_color="#eeeeee")
    assert [f for element, f in _formats(workbook, "color") if element == "cell"] == [
        {"attr": "color", "field": "[x]", "value": "#ff0000"},
        {"attr": "color", "data-class": "total", "value": "#00ff00"},
        {"attr": "color", "value": "#eeeeee"},
    ]


def test_repeated_theme_leaves_the_same_xml(workbook: Path) -> None:
    _theme(workbook, background_color="#111111", font_color="#eeeeee")
    before = etree.tostring(_root(workbook))
    _theme(workbook, background_color="#111111", font_color="#eeeeee")
    assert etree.tostring(_root(workbook)) == before


def _refused(
    path: Path,
    tool: Callable[..., Any],
    model: type[Any],
    message: str,
    **kwargs: Any,
) -> None:
    """The call fails with ``message`` and leaves the workbook as it was."""
    before = etree.tostring(_parse_workbook(str(path)))
    params = model.model_validate({"file_path": str(path), **kwargs})
    with pytest.raises(ToolFailure, match=message):
        asyncio.run(tool(params))
    assert etree.tostring(_parse_workbook(str(path))) == before


def test_theme_refuses_an_empty_worksheet_list(workbook: Path) -> None:
    _refused(
        workbook,
        modify_workbook_format,
        ModifyWorkbookFormatInput,
        r"^worksheet_names is empty\. Name the worksheets, "
        r"or leave it out to style all\.$",
        worksheet_names=[],
        background_color="#111111",
    )


def test_theme_without_worksheet_names_styles_every_sheet(workbook: Path) -> None:
    reply = _theme(workbook, background_color="#111111")
    assert reply == "Applied theme to 1 worksheet."


@pytest.mark.parametrize("lines", [[], [{}], [{"segments": []}]])
def test_modify_tooltip_refuses_a_tooltip_without_segments(
    workbook: Path, lines: list[dict[str, Any]]
) -> None:
    _refused(
        workbook,
        modify_tooltip,
        ModifyTooltipInput,
        r"^tooltip_lines has no segments\. Give at least one line with a segment\.$",
        worksheet_name="Sheet 1",
        tooltip_lines=lines,
    )


def test_modify_parameter_refuses_an_empty_value_list(
    write_twb: Callable[[str], Path],
) -> None:
    _refused(
        write_twb(BASE_TWB),
        modify_parameter,
        ModifyParameterInput,
        r"^values is empty\. Give at least one value, or leave it out\.$",
        parameter_name="Threshold",
        values=[],
    )


@pytest.mark.parametrize("field_name", ["", "  "])
def test_modify_axis_refuses_an_empty_field_name(
    workbook: Path, field_name: str
) -> None:
    _refused(
        workbook,
        modify_axis,
        ModifyAxisInput,
        r"^field_name is empty\. Name a measure, or leave it out for all axes\.$",
        worksheet_name="Sheet 1",
        field_name=field_name,
        title="T",
    )


def test_modify_axis_without_field_name_sets_all_axes(workbook: Path) -> None:
    params = ModifyAxisInput.model_validate(
        {"file_path": str(workbook), "worksheet_name": "Sheet 1", "title": "T"}
    )
    assert asyncio.run(modify_axis(params)) == "Set axes on 'Sheet 1'."


def test_modify_legend_requires_mark_property() -> None:
    with pytest.raises(ValidationError, match="mark_property\n  Field required"):
        ModifyLegendInput.model_validate(
            {"file_path": "w.twb", "worksheet_name": "Sheet 1"}
        )
