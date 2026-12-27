"""Axis ranges and formats in <table><style>, and field formats on the right column; errors change nothing."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.formatting import (
    FormatFieldInput,
    SetAxisInput,
    SetWorksheetFormatInput,
    tableau_format_field,
    tableau_set_axis,
    tableau_set_worksheet_format,
)
from tableau_local_mcp.workbook_io import _check_path

AMOUNT = "[federated.sales].[sum:Amount:qk]"


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns."""
    return sheet_workbook(["Amount"], ["Region"])


def _set_axis(path: Path, **kwargs: Any) -> str:
    params = SetAxisInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", **kwargs}
    )
    reply: str = asyncio.run(tableau_set_axis(params))
    return reply


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _dump(path: Path) -> bytes:
    return etree.tostring(_root(path))


def _axis_rule(path: Path) -> etree._Element:
    rule = _root(path).find(
        ".//worksheet[@name='Sheet 1']/table/style/style-rule[@element='axis']"
    )
    assert rule is not None
    return rule


def _encodings(path: Path) -> list[etree._Element]:
    return _axis_rule(path).findall("encoding")


def test_min_and_max_write_a_valid_space_encoding(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _set_axis(workbook, field_name="Amount", fixed_range_min=0, fixed_range_max=100)
    assert schema_errors(workbook) == []
    [encoding] = _encodings(workbook)
    assert dict(encoding.items()) == {
        "attr": "space",
        "class": "0",
        "field": AMOUNT,
        "field-type": "quantitative",
        "scope": "rows",
        "type": "space",
        "min": "0.0",
        "max": "100.0",
        "range-type": "fixed",
    }


def test_min_only_is_fixedmin(workbook: Path) -> None:
    _set_axis(workbook, field_name="Amount", fixed_range_min=5)
    [encoding] = _encodings(workbook)
    assert encoding.get("range-type") == "fixedmin"
    assert encoding.get("min") == "5.0"
    assert encoding.get("max") is None


def test_max_only_is_fixedmax(workbook: Path) -> None:
    _set_axis(workbook, field_name="Amount", fixed_range_max=5)
    [encoding] = _encodings(workbook)
    assert encoding.get("range-type") == "fixedmax"
    assert encoding.get("max") == "5.0"
    assert encoding.get("min") is None


def test_second_call_keeps_the_existing_min(workbook: Path) -> None:
    _set_axis(workbook, field_name="Amount", fixed_range_min=0, fixed_range_max=100)
    _set_axis(workbook, field_name="Amount", fixed_range_max=200)
    [encoding] = _encodings(workbook)
    assert encoding.get("min") == "0.0"
    assert encoding.get("max") == "200.0"
    assert encoding.get("range-type") == "fixed"


def test_field_on_cols_gets_cols_scope(sheet_workbook: Callable[..., Path]) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _set_axis(path, field_name="Amount", fixed_range_min=0, fixed_range_max=1)
    [encoding] = _encodings(path)
    assert encoding.get("scope") == "cols"


def _remove_table(path: Path) -> None:
    ws = _root(path).find(".//worksheet[@name='Sheet 1']")
    assert ws is not None
    table = ws.find("table")
    assert table is not None
    ws.remove(table)


@pytest.mark.parametrize(
    ("shelves", "prepare", "kwargs", "message"),
    [
        pytest.param(
            (["Amount"], ["Region"]),
            None,
            {"fixed_range_min": 0},
            "^fixed_range_min / fixed_range_max require field_name",
            id="range-without-field",
        ),
        pytest.param(
            (["Amount"], ["Region"]),
            None,
            {"field_name": "X", "fixed_range_min": 0},
            "^Field 'X' not found in datasource",
            id="unknown-field",
        ),
        pytest.param(
            (["Amount"], ["Region"]),
            None,
            {"field_name": "Region", "fixed_range_min": 0},
            "^Field 'Region' is not a measure",
            id="dimension",
        ),
        pytest.param(
            (["Region"], []),
            None,
            {"field_name": "Amount", "fixed_range_min": 0},
            "^Field 'Amount' is on neither Rows nor Columns",
            id="field-on-neither-shelf",
        ),
        pytest.param(
            (["Amount"], ["Region"]),
            _remove_table,
            {"field_name": "Amount", "fixed_range_min": 0},
            r"^Worksheet 'Sheet 1' has no table\.$",
            id="no-table",
        ),
        pytest.param(
            (["Amount"], ["Region"]),
            None,
            {"field_name": "Amount", "fixed_range_min": 5, "fixed_range_max": 5},
            r"^Range min \(5\.0\) must be below range max \(5\.0\)\.$",
            id="min-not-below-max",
        ),
        pytest.param(
            (["Amount"], ["Region"]),
            None,
            {"worksheet_name": "Nope"},
            r"^Worksheet 'Nope' not found\.$",
            id="unknown-worksheet",
        ),
    ],
)
def test_errors_change_nothing(
    sheet_workbook: Callable[..., Path],
    shelves: tuple[list[str], list[str]],
    prepare: Callable[[Path], None] | None,
    kwargs: dict[str, Any],
    message: str,
) -> None:
    path = sheet_workbook(*shelves)
    if prepare is not None:
        prepare(path)
    before = _dump(path)
    with pytest.raises(ToolFailure, match=message):
        _set_axis(path, **{"title": "T", **kwargs})
    assert _dump(path) == before


def test_title_with_field_goes_into_the_table_style(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _set_axis(workbook, field_name="Amount", title="Revenue")
    [fmt] = _axis_rule(workbook).findall("format")
    assert dict(fmt.items()) == {
        "attr": "title",
        "class": "0",
        "field": AMOUNT,
        "scope": "rows",
        "value": "Revenue",
    }
    assert _root(workbook).find(".//worksheet[@name='Sheet 1']/style") is None
    assert schema_errors(workbook) == []


def test_title_without_and_with_field_are_two_formats(workbook: Path) -> None:
    _set_axis(workbook, title="All")
    _set_axis(workbook, field_name="Amount", title="Revenue")
    formats = _axis_rule(workbook).findall("format")
    assert [(f.get("field"), f.get("value")) for f in formats] == [
        (None, "All"),
        (AMOUNT, "Revenue"),
    ]


def test_no_settings_change_nothing(workbook: Path) -> None:
    before = _dump(workbook)
    with pytest.raises(ToolFailure, match=r"^No axis changes specified\.$"):
        _set_axis(workbook)
    assert _dump(workbook) == before


def test_named_tick_colour_is_an_error(workbook: Path) -> None:
    before = _dump(workbook)
    with pytest.raises(
        ToolFailure, match=r"^Color 'blue' must be #RRGGBB, such as '#FF0000'\.$"
    ):
        _set_axis(workbook, title="T", tick_color="blue")
    assert _dump(workbook) == before


def _table(path: Path) -> etree._Element:
    table = _root(path).find(".//worksheet[@name='Sheet 1']/table")
    assert table is not None
    return table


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
    _set_axis(workbook, hide_gridlines=True)
    assert _gridline_formats(workbook) == _pair()
    assert schema_errors(workbook) == []


def test_hide_gridlines_with_field_on_rows_is_scoped_rows(workbook: Path) -> None:
    _set_axis(workbook, field_name="Amount", hide_gridlines=True)
    assert _gridline_formats(workbook) == _pair("rows")


def test_hide_gridlines_with_field_on_cols_is_scoped_cols(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _set_axis(path, field_name="Amount", hide_gridlines=True)
    assert _gridline_formats(path) == _pair("cols")


def test_hide_gridlines_with_field_on_both_shelves_is_rows(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Amount"])
    _set_axis(path, field_name="Amount", hide_gridlines=True)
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
    _set_axis(workbook, field_name="Amount", hide_gridlines=True)
    assert _gridline_formats(workbook) == _pair()


def test_show_gridlines_without_field_removes_every_gridline_format(
    workbook: Path,
) -> None:
    _add_style(workbook, _SCOPED_PAIRS + _OLD_AXIS_LINES)
    _set_axis(workbook, hide_gridlines=False)
    assert _table(workbook).find("style/style-rule[@element='gridline']") is None
    assert [dict(f.items()) for f in _axis_rule(workbook).findall("format")] == [
        {"attr": "tick-color", "value": "#112233"}
    ]


def test_show_gridlines_with_field_keeps_the_other_direction_hidden(
    workbook: Path,
) -> None:
    _set_axis(workbook, hide_gridlines=True)
    _set_axis(workbook, field_name="Amount", hide_gridlines=False)
    assert _gridline_formats(workbook) == _pair("cols")


@pytest.mark.parametrize("field", [None, "Amount"])
def test_hide_gridlines_drops_old_axis_lines(workbook: Path, field: str | None) -> None:
    _add_style(workbook, _OLD_AXIS_LINES)
    _set_axis(workbook, field_name=field, hide_gridlines=True)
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
    _set_axis(workbook, field_name="Amount", hide_gridlines=True)
    assert [dict(f.items()) for f in _axis_rule(workbook).findall("format")] == [
        {"attr": "stroke-size", "value": "0"},
        {"attr": "line-visibility", "value": "off"},
    ]


def test_only_hide_gridlines_writes_no_axis_rule(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    reply = _set_axis(workbook, hide_gridlines=True)
    assert reply == "Set axes on 'Sheet 1'."
    assert _gridline_formats(workbook) == _pair()
    assert _table(workbook).find("style/style-rule[@element='axis']") is None
    assert schema_errors(workbook) == []


def _set_format(path: Path, **kwargs: Any) -> str:
    params = SetWorksheetFormatInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", **kwargs}
    )
    reply: str = asyncio.run(tableau_set_worksheet_format(params))
    return reply


@pytest.mark.parametrize(
    ("prepare", "kwargs", "message"),
    [
        pytest.param(None, {"font_color": "red"}, "^Color 'red'", id="named-colour"),
        pytest.param(None, {"font_size": "9pt"}, "9pt", id="font-size-with-unit"),
        pytest.param(
            None, {"header_font_size": "0"}, "'0'", id="header-font-size-zero"
        ),
        pytest.param(
            None,
            {"border_style": "dashed"},
            "^Border style 'dashed' must be",
            id="unknown-border-style",
        ),
        pytest.param(
            None,
            {"mark_transparency": 256},
            "^Mark transparency 256 must be between 0 and 255",
            id="transparency-above-255",
        ),
        pytest.param(None, {"row_band_color": "#EEE"}, "^Color '#EEE'", id="short-hex"),
        pytest.param(
            _remove_table,
            {"font_size": "10"},
            r"^Worksheet 'Sheet 1' has no table\.$",
            id="no-table",
        ),
        pytest.param(
            None,
            {"worksheet_name": "Nope"},
            r"^Worksheet 'Nope' not found\.$",
            id="unknown-worksheet",
        ),
    ],
)
def test_worksheet_format_errors_change_nothing(
    workbook: Path,
    prepare: Callable[[Path], None] | None,
    kwargs: dict[str, Any],
    message: str,
) -> None:
    if prepare is not None:
        prepare(workbook)
    before = _dump(workbook)
    with pytest.raises(ToolFailure, match=message):
        _set_format(workbook, background_color="#FFFFFF", **kwargs)
    assert _dump(workbook) == before


def test_no_format_settings_is_an_error(workbook: Path) -> None:
    before = _dump(workbook)
    with pytest.raises(ToolFailure, match=r"^No format changes specified\.$"):
        _set_format(workbook, font_name="")
    assert _dump(workbook) == before


def test_worksheet_format_writes_only_the_table_style(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _set_format(
        workbook,
        background_color="#F5F5F5",
        font_name="Arial",
        font_size="10",
        font_color="#333333",
        border_color="#CCCCCC",
        border_style="medium",
        header_font_size="11",
        header_font_color="#111111",
        mark_transparency=200,
        mark_border_color="#000000",
        row_band_color="#EEEEEE",
    )
    ws = _root(workbook).find(".//worksheet[@name='Sheet 1']")
    assert ws is not None
    assert ws.find("style") is None
    style = ws.find("table/style")
    assert style is not None
    formats = {
        (rule.get("element"), f.get("attr"), f.get("scope")): f.get("value")
        for rule in style.findall("style-rule")
        for f in rule.findall("format")
    }
    assert formats == {
        ("table", "background-color", None): "#F5F5F5",
        ("cell", "font-family", None): "Arial",
        ("cell", "font-size", None): "10",
        ("cell", "color", None): "#333333",
        ("cell", "border-color", None): "#CCCCCC",
        ("cell", "border-style", None): "solid",
        ("cell", "border-width", None): "2",
        ("header", "font-size", None): "11",
        ("header", "color", None): "#111111",
        ("mark", "mark-transparency", None): "200",
        ("mark", "stroke-color", None): "#000000",
        ("pane", "band-color", "rows"): "#EEEEEE",
        ("header", "band-color", "rows"): "#EEEEEE",
        ("cell", "band-color", "rows"): "#EEEEEE",
        ("table", "band-size", "rows"): "1",
    }
    assert all(len(rule) for rule in style.findall("style-rule"))
    assert schema_errors(workbook) == []


def test_background_replaces_an_old_worksheet_background(workbook: Path) -> None:
    """Tableau ignores a worksheet-rule background; its other formats stay."""
    _set_format(workbook, font_name="Arial")
    table = _root(workbook).find(".//worksheet[@name='Sheet 1']/table")
    assert table is not None
    style = table.find("style")
    assert style is not None
    etree.SubElement(
        etree.SubElement(style, "style-rule", element="worksheet"),
        "format",
        attr="background-color",
        value="#FFFFFF",
    )
    style[-1].append(etree.Element("format", attr="font-family", value="Georgia"))
    _set_format(workbook, background_color="#0B0D17")
    style = _root(workbook).find(".//worksheet[@name='Sheet 1']/table/style")
    assert style is not None
    formats = [
        (rule.get("element"), f.get("attr"), f.get("value"))
        for rule in style.findall("style-rule")
        for f in rule.findall("format")
    ]
    assert formats == [
        ("cell", "font-family", "Arial"),
        ("worksheet", "font-family", "Georgia"),
        ("table", "background-color", "#0B0D17"),
    ]


def test_border_style_none_has_no_width(workbook: Path) -> None:
    _set_format(workbook, border_style="none")
    rule = _root(workbook).find(
        ".//worksheet[@name='Sheet 1']/table/style/style-rule[@element='cell']"
    )
    assert rule is not None
    assert [(f.get("attr"), f.get("value")) for f in rule.findall("format")] == [
        ("border-style", "none")
    ]


def test_worksheet_format_second_call_replaces_the_value(workbook: Path) -> None:
    _set_format(workbook, font_color="#111111")
    _set_format(workbook, font_color="#222222")
    formats = _root(workbook).findall(
        ".//worksheet[@name='Sheet 1']/table/style/style-rule[@element='cell']/format"
    )
    assert [(f.get("attr"), f.get("value")) for f in formats] == [("color", "#222222")]


_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <connection class='federated'>
        <relation name='Orders' table='[Orders]' type='table'>
          <columns>
            <column datatype='real' name='Amount' ordinal='0' />
          </columns>
        </relation>
        <column datatype='real' name='Amount' />
      </connection>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""


def test_unknown_field_is_an_error_and_adds_no_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    with pytest.raises(
        ToolFailure, match=r"^Field 'Missing' not found in datasource 'Sales'\.$"
    ):
        run_tool(
            tableau_format_field,
            FormatFieldInput,
            filepath=str(path),
            field_name="Missing",
            format_string="#,##0",
        )

    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        ds = cached.getroot().find("./datasources/datasource")
        assert ds is not None
        assert len(ds.findall("column")) == 1


def test_format_lands_on_top_level_column_not_connection_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    run_tool(
        tableau_format_field,
        FormatFieldInput,
        filepath=str(path),
        field_name="amount",
        format_string="$#,##0",
    )

    root = state.context.workbooks[_check_path(str(path))].getroot()
    top = root.find("./datasources/datasource/column")
    assert top is not None
    assert top.get("default-format") == "*$#,##0"
    assert top.findall("format") == []
    connection_columns = root.findall("./datasources/datasource/connection//column")
    assert all(c.get("default-format") is None for c in connection_columns)
    assert root.findall("./datasources/datasource/connection//format") == []
