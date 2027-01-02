"""Grid lines in modify_axis: hidden directions as gridline pairs in <table><style>."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.formatting import ModifyAxisInput, modify_axis
from tableau_local_mcp.workbook_io import _check_path

AMOUNT = "[federated.sales].[sum:Amount:qk]"


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns."""
    return sheet_workbook(["Amount"], ["Region"])


def _modify_axis(path: Path, **kwargs: Any) -> str:
    params = ModifyAxisInput.model_validate(
        {"file_path": str(path), "worksheet_name": "Sheet 1", **kwargs}
    )
    reply: str = asyncio.run(modify_axis(params))
    return reply


def _table(path: Path) -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    table = root.find(".//worksheet[@name='Sheet 1']/table")
    assert table is not None
    return table


def _axis_rule(path: Path) -> etree._Element:
    rule = _table(path).find("style/style-rule[@element='axis']")
    assert rule is not None
    return rule


def _gridline_formats(path: Path) -> list[dict[str, str]]:
    """Every format of the sheet's gridline rules, as attribute dicts."""
    return [
        {str(k): str(v) for k, v in fmt.items()}
        for fmt in _table(path).iterfind("style/style-rule[@element='gridline']/format")
    ]


def _pair(scope: str | None = None) -> list[dict[str, str]]:
    """The stroke-size / line-visibility pair that hides grid lines."""
    scoped = {"scope": scope} if scope else {}
    return [
        {"attr": "stroke-size", **scoped, "value": "0"},
        {"attr": "line-visibility", **scoped, "value": "off"},
    ]


def _add_style(path: Path, rules: str) -> None:
    """Put the given style rules into the sheet's <table><style> (cached tree)."""
    table = _table(path)
    old = table.find("style")
    if old is not None:
        table.remove(old)
    style = etree.fromstring(f"<style>{rules}</style>")
    view = table.find("view")
    table.insert(table.index(view) + 1 if view is not None else 0, style)


_SCOPED_PAIRS = (
    "<style-rule element='gridline'>"
    "<format attr='stroke-size' scope='rows' value='0'/>"
    "<format attr='line-visibility' scope='rows' value='off'/>"
    "<format attr='stroke-size' scope='cols' value='0'/>"
    "<format attr='line-visibility' scope='cols' value='off'/>"
    "</style-rule>"
)

_OLD_AXIS_LINES = (
    "<style-rule element='axis'>"
    "<format attr='line-visibility' value='off'/>"
    f"<format attr='line-visibility' class='0' field='{AMOUNT}' scope='rows' value='off'/>"
    "<format attr='tick-color' value='#112233'/>"
    "</style-rule>"
)

_THEME_AXIS_PAIR = (
    "<style-rule element='axis'>"
    "<format attr='stroke-size' value='0'/>"
    "<format attr='line-visibility' value='off'/>"
    "</style-rule>"
)


def test_hide_gridlines_without_field_writes_one_unscoped_pair(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _add_style(workbook, _SCOPED_PAIRS)
    _modify_axis(workbook, hide_gridlines=True)
    assert _gridline_formats(workbook) == _pair()
    assert schema_errors(workbook) == []


def test_hide_gridlines_with_field_on_rows_is_scoped_rows(workbook: Path) -> None:
    _modify_axis(workbook, field_name="Amount", hide_gridlines=True)
    assert _gridline_formats(workbook) == _pair("rows")


def test_hide_gridlines_with_field_on_cols_is_scoped_cols(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _modify_axis(path, field_name="Amount", hide_gridlines=True)
    assert _gridline_formats(path) == _pair("cols")


def test_hide_gridlines_with_field_on_both_shelves_is_rows(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Amount"])
    _modify_axis(path, field_name="Amount", hide_gridlines=True)
    assert _gridline_formats(path) == _pair("rows")


def test_both_directions_hidden_one_by_one_become_one_unscoped_pair(
    workbook: Path,
) -> None:
    _add_style(
        workbook,
        "<style-rule element='gridline'>"
        "<format attr='stroke-size' scope='cols' value='0'/>"
        "<format attr='line-visibility' scope='cols' value='off'/>"
        "</style-rule>",
    )
    _modify_axis(workbook, field_name="Amount", hide_gridlines=True)
    assert _gridline_formats(workbook) == _pair()


def test_show_gridlines_without_field_removes_every_gridline_format(
    workbook: Path,
) -> None:
    _add_style(workbook, _SCOPED_PAIRS + _OLD_AXIS_LINES)
    _modify_axis(workbook, hide_gridlines=False)
    assert _table(workbook).find("style/style-rule[@element='gridline']") is None
    assert [dict(f.items()) for f in _axis_rule(workbook).findall("format")] == [
        {"attr": "tick-color", "value": "#112233"}
    ]


def test_show_gridlines_with_field_keeps_the_other_direction_hidden(
    workbook: Path,
) -> None:
    _modify_axis(workbook, hide_gridlines=True)
    _modify_axis(workbook, field_name="Amount", hide_gridlines=False)
    assert _gridline_formats(workbook) == _pair("cols")


@pytest.mark.parametrize("off_field", [None, "Amount"])
def test_custom_stroke_size_of_the_other_direction_stays(
    workbook: Path, off_field: str | None
) -> None:
    custom = {"attr": "stroke-size", "scope": "cols", "value": "2"}
    _add_style(
        workbook,
        "<style-rule element='gridline'>"
        "<format attr='stroke-size' scope='cols' value='2'/>"
        "</style-rule>",
    )
    _modify_axis(workbook, field_name="Amount", hide_gridlines=True)
    assert _gridline_formats(workbook) == [custom, *_pair("rows")]
    _modify_axis(workbook, field_name=off_field, hide_gridlines=False)
    assert _gridline_formats(workbook) == [custom]


@pytest.mark.parametrize("field", [None, "Amount"])
def test_hide_gridlines_drops_old_axis_lines(workbook: Path, field: str | None) -> None:
    _add_style(workbook, _OLD_AXIS_LINES)
    _modify_axis(workbook, field_name=field, hide_gridlines=True)
    assert [dict(f.items()) for f in _axis_rule(workbook).findall("format")] == [
        {"attr": "tick-color", "value": "#112233"}
    ]


def test_hide_gridlines_keeps_the_theme_axis_pair(workbook: Path) -> None:
    _add_style(workbook, _THEME_AXIS_PAIR)
    rule = _axis_rule(workbook)
    rule.append(
        etree.fromstring(
            f"<format attr='line-visibility' class='0' field='{AMOUNT}' "
            "scope='rows' value='off'/>"
        )
    )
    _modify_axis(workbook, field_name="Amount", hide_gridlines=True)
    assert [dict(f.items()) for f in _axis_rule(workbook).findall("format")] == [
        {"attr": "stroke-size", "value": "0"},
        {"attr": "line-visibility", "value": "off"},
    ]


def test_only_hide_gridlines_writes_no_axis_rule(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    reply = _modify_axis(workbook, hide_gridlines=True)
    assert reply == "Set axes on 'Sheet 1'."
    assert _gridline_formats(workbook) == _pair()
    assert _table(workbook).find("style/style-rule[@element='axis']") is None
    assert schema_errors(workbook) == []
