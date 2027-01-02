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
    ModifyAxisInput,
    ModifyFieldFormatInput,
    ModifyWorksheetFormatInput,
    modify_axis,
    modify_field_format,
    modify_worksheet_format,
)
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
    _modify_axis(workbook, field_name="Amount", fixed_range_min=0, fixed_range_max=100)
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
    _modify_axis(workbook, field_name="Amount", fixed_range_min=5)
    [encoding] = _encodings(workbook)
    assert encoding.get("range-type") == "fixedmin"
    assert encoding.get("min") == "5.0"
    assert encoding.get("max") is None


def test_max_only_is_fixedmax(workbook: Path) -> None:
    _modify_axis(workbook, field_name="Amount", fixed_range_max=5)
    [encoding] = _encodings(workbook)
    assert encoding.get("range-type") == "fixedmax"
    assert encoding.get("max") == "5.0"
    assert encoding.get("min") is None


def test_second_call_keeps_the_existing_min(workbook: Path) -> None:
    _modify_axis(workbook, field_name="Amount", fixed_range_min=0, fixed_range_max=100)
    _modify_axis(workbook, field_name="Amount", fixed_range_max=200)
    [encoding] = _encodings(workbook)
    assert encoding.get("min") == "0.0"
    assert encoding.get("max") == "200.0"
    assert encoding.get("range-type") == "fixed"


def test_field_on_cols_gets_cols_scope(sheet_workbook: Callable[..., Path]) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _modify_axis(path, field_name="Amount", fixed_range_min=0, fixed_range_max=1)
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
            r"^Worksheet 'Nope' not found\. Available: Sheet 1$",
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
        _modify_axis(path, **{"title": "T", **kwargs})
    assert _dump(path) == before


def test_title_with_field_goes_into_the_table_style(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _modify_axis(workbook, field_name="Amount", title="Revenue")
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
    _modify_axis(workbook, title="All")
    _modify_axis(workbook, field_name="Amount", title="Revenue")
    formats = _axis_rule(workbook).findall("format")
    assert [(f.get("field"), f.get("value")) for f in formats] == [
        (None, "All"),
        (AMOUNT, "Revenue"),
    ]


def test_no_settings_change_nothing(workbook: Path) -> None:
    before = _dump(workbook)
    with pytest.raises(ToolFailure, match=r"^No axis changes specified\.$"):
        _modify_axis(workbook)
    assert _dump(workbook) == before


def test_named_tick_colour_is_an_error(workbook: Path) -> None:
    before = _dump(workbook)
    with pytest.raises(
        ToolFailure, match=r"^Color 'blue' must be #RRGGBB, such as '#FF0000'\.$"
    ):
        _modify_axis(workbook, title="T", tick_color="blue")
    assert _dump(workbook) == before


def _set_format(path: Path, **kwargs: Any) -> str:
    params = ModifyWorksheetFormatInput.model_validate(
        {"file_path": str(path), "worksheet_name": "Sheet 1", **kwargs}
    )
    reply: str = asyncio.run(modify_worksheet_format(params))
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
            {"mark_opacity": 256},
            "^Mark opacity 256 must be between 0 and 255",
            id="opacity-above-255",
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
            r"^Worksheet 'Nope' not found\. Available: Sheet 1$",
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
        mark_opacity=200,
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
        ToolFailure,
        match=r"^Field 'Missing' not found in datasource 'Sales'\. "
        r"list_fields shows the names\.$",
    ):
        run_tool(
            modify_field_format,
            ModifyFieldFormatInput,
            file_path=str(path),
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
        modify_field_format,
        ModifyFieldFormatInput,
        file_path=str(path),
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
