"""One field in each place of a worksheet, found by the field use search."""

from collections.abc import Callable
from pathlib import Path

import pytest
from field_uses_place_case import _check_place, _edits, _in_sheet_1, _Place
from schema_cases.schema_case import BASE_TWB, _replace_once

from tableau_local_mcp.field_reading import _all_fields
from tableau_local_mcp.field_uses import _find_uses
from tableau_local_mcp.workbook_io import _parse_workbook

_SALES = "federated.sales"
_TARGETS = "federated.targets"
_AMOUNT = (_SALES, "[Amount]")
_REGION = (_SALES, "[Region]")
_ORDER_DATE = (_SALES, "[Order Date]")

_SUM_AMOUNT = "[federated.sales].[sum:Amount:qk]"
_DATE = "[federated.sales].[none:Order Date:ok]"
_REGION_KEY = "[federated.sales].[none:Region:nk]"

# Anchors in "Sheet 1" of BASE_TWB
_ROWS = f"<rows>{_REGION_KEY}</rows>"
_COLS = f"<cols>{_SUM_AMOUNT}</cols>"
_COLOR = f"<color column='{_REGION_KEY}' />"
_ENCODINGS_END = "            </encodings>"
_VIEW_END = "          <aggregation value='true' />"
_DEPS_END = "          </datasource-dependencies>"
_TABLE_STYLE = "        <style />"


def _on(sheet: str, *, use: str = "use") -> Callable[[str], tuple[str, str, str, str]]:
    return lambda place: (use, "sheet", sheet, place)


_SHEET_1 = _on("Sheet 1")
_DESCRIBES = _on("Sheet 1", use="describes")


def _encoding(tag: str, column: str) -> Callable[[str], str]:
    """Return an edit that adds an encoding of ``column`` to the pane of "Sheet 1"."""
    return _in_sheet_1(_COLOR, f"{_COLOR}<{tag} column='{column}' />")


def _in_view(xml: str) -> Callable[[str], str]:
    """Return an edit that adds view elements (filters, sorts, slices) to "Sheet 1"."""
    return _in_sheet_1(_VIEW_END, xml + _VIEW_END)


def _in_pane(xml: str) -> Callable[[str], str]:
    """Return an edit that adds elements after the encodings of the "Sheet 1" pane."""
    return _in_sheet_1(_ENCODINGS_END, _ENCODINGS_END + xml)


def _after_cols(xml: str) -> Callable[[str], str]:
    """Return an edit that adds table elements after the columns of "Sheet 1"."""
    return _in_sheet_1(_COLS, _COLS + xml)


def _in_style(xml: str) -> Callable[[str], str]:
    """Return an edit that fills the table style of "Sheet 1" with style rules."""
    return _in_sheet_1(_TABLE_STYLE, f"<style>{xml}</style>")


def _text(chain: str) -> str:
    return f"<formatted-text><run>&lt;{chain}&gt;</run></formatted-text>"


_MULTIPLE_VALUES = _encoding("text", "[federated.sales].[Multiple Values]")

_MEASURE_NAMES_FILTER = (
    "<filter class='categorical' column='[federated.sales].[:Measure Names]'>"
    "<groupfilter function='member' level='[:Measure Names]' "
    f"member='&quot;{_SUM_AMOUNT}&quot;' /></filter>"
)

_AVG_AMOUNT = (
    "<column-instance column='[Amount]' derivation='Avg' name='[avg:Amount:qk]' "
    "pivot='key' type='quantitative' />"
)

_PROFIT_RATIO = (_SALES, "[Calculation_1]")

# Profit Ratio aggregates in its formula, so its instance has derivation User
_USR_PROFIT_RATIO = (
    "<column-instance column='[Calculation_1]' derivation='User' "
    "name='[usr:Calculation_1:qk]' pivot='key' type='quantitative' />"
)

_COLUMN_WIDTH = _in_style(
    "<style-rule element='cell'><format attr='width' "
    f"field='{_REGION_KEY}' value='120' /></style-rule>"
)

_COMPUTED_SORT = (
    f"<computed-sort column='{_REGION_KEY}' direction='DESC' using='{_SUM_AMOUNT}' />"
)

_TARGETS_DS = (
    "    <datasource caption='Targets' inline='true' name='federated.targets' "
    "version='26.3'>\n"
    "      <column caption='Region' datatype='string' name='[Region]' "
    "role='dimension' type='nominal' />\n"
    "    </datasource>\n"
)

_DATASOURCES_END = "  </datasources>\n  <worksheets>"


def _with_targets(text: str) -> str:
    """Add a second datasource, Targets, that shares the field Region with Sales."""
    return _replace_once(text, _DATASOURCES_END, _TARGETS_DS + _DATASOURCES_END)


def _blend_relationship(text: str) -> str:
    """Link Region of Sales and Targets for blending."""
    relationship = (
        "  <datasource-relationships><datasource-relationship "
        f"source='{_SALES}' target='{_TARGETS}'><column-mapping>"
        "<map key='[federated.targets].[Region]' value='[federated.sales].[Region]' />"
        "</column-mapping></datasource-relationship></datasource-relationships>\n"
    )
    end = "  </datasources>\n"
    return _replace_once(
        text, end + "  <worksheets>", end + relationship + "  <worksheets>"
    )


_SECONDARY_IN_VIEW = _in_sheet_1(
    "<datasource caption='Sales' name='federated.sales' />",
    "<datasource caption='Sales' name='federated.sales' />"
    "<datasource caption='Targets' name='federated.targets' />",
)

SHEET_PLACES: list[_Place] = [
    _Place(
        "rows",
        _in_sheet_1(_ROWS, f"<rows>{_DATE}</rows>"),
        _ORDER_DATE,
        _SHEET_1("rows"),
    ),
    _Place(
        "columns",
        _in_sheet_1(_COLS, f"<cols>{_DATE}</cols>"),
        _ORDER_DATE,
        _SHEET_1("columns"),
    ),
    _Place(
        "pages",
        _after_cols(f"<pages><column>{_DATE}</column></pages>"),
        _ORDER_DATE,
        _SHEET_1("pages"),
    ),
    _Place(
        "color",
        _in_sheet_1(_COLOR, f"<color column='{_DATE}' />"),
        _ORDER_DATE,
        _SHEET_1("color"),
    ),
    _Place("size", _encoding("size", _SUM_AMOUNT), _AMOUNT, _SHEET_1("size")),
    _Place("shape", _encoding("shape", _DATE), _ORDER_DATE, _SHEET_1("shape")),
    _Place("label", _encoding("text", _SUM_AMOUNT), _AMOUNT, _SHEET_1("label")),
    _Place("detail", _encoding("lod", _DATE), _ORDER_DATE, _SHEET_1("detail")),
    _Place("tooltip", _encoding("tooltip", _SUM_AMOUNT), _AMOUNT, _SHEET_1("tooltip")),
    _Place("path", _encoding("path", _DATE), _ORDER_DATE, _SHEET_1("path")),
    _Place("angle", _encoding("wedge-size", _SUM_AMOUNT), _AMOUNT, _SHEET_1("angle")),
    _Place(
        "filter",
        _in_view(
            f"<filter class='categorical' column='{_REGION_KEY}'>"
            "<groupfilter function='member' level='[none:Region:nk]' "
            "member='&quot;East&quot;' /></filter>"
        ),
        _REGION,
        _SHEET_1("filter"),
    ),
    _Place(
        "filter_box",
        _in_view(f"<slices><column>{_REGION_KEY}</column></slices>"),
        _REGION,
        _SHEET_1("filter"),
    ),
    _Place(
        "measure_names_filter",
        _in_view(_MEASURE_NAMES_FILTER),
        _AMOUNT,
        _SHEET_1("filter"),
    ),
    _Place(
        "measure_names_filter_with_multiple_values",
        _edits(_in_view(_MEASURE_NAMES_FILTER), _MULTIPLE_VALUES),
        _AMOUNT,
        _SHEET_1("Measure Values (sum)"),
    ),
    _Place(
        "measure_values_without_filter",
        _edits(_in_sheet_1(_DEPS_END, _AVG_AMOUNT + _DEPS_END), _MULTIPLE_VALUES),
        _AMOUNT,
        _SHEET_1("Measure Values (avg)"),
    ),
    _Place(
        "measure_values_aggregated_calc",
        _edits(_in_sheet_1(_DEPS_END, _USR_PROFIT_RATIO + _DEPS_END), _MULTIPLE_VALUES),
        _PROFIT_RATIO,
        _SHEET_1("Measure Values (as is)"),
    ),
    _Place("sort_column", _in_view(_COMPUTED_SORT), _REGION, _SHEET_1("sort")),
    _Place("sort_using", _in_view(_COMPUTED_SORT), _AMOUNT, _SHEET_1("sort")),
    _Place(
        "manual_sort",
        _in_view(
            f"<manual-sort column='{_REGION_KEY}' direction='ASC'><dictionary>"
            "<bucket>&quot;West&quot;</bucket><bucket>&quot;East&quot;</bucket>"
            "</dictionary></manual-sort>"
        ),
        _REGION,
        _SHEET_1("sort"),
    ),
    _Place(
        "top_n",
        _in_view(
            f"<filter class='categorical' column='{_REGION_KEY}'>"
            "<groupfilter count='10' end='top' function='end' units='records'>"
            "<groupfilter direction='DESC' expression='SUM([Amount])' "
            "function='order'><groupfilter function='level-members' "
            "level='[none:Region:nk]' /></groupfilter></groupfilter></filter>"
        ),
        _AMOUNT,
        _SHEET_1("Top N"),
    ),
    _Place(
        "reference_line",
        _in_pane(
            f"<reference-line axis-column='{_SUM_AMOUNT}' "
            "enable-instant-analytics='true' formula='average' id='refline0' "
            f"label-type='automatic' scope='per-pane' value-column='{_SUM_AMOUNT}' "
            "z-order='1' />"
        ),
        _AMOUNT,
        _SHEET_1("reference line"),
    ),
    _Place(
        "title",
        _in_sheet_1(
            "<worksheet name='Sheet 1'>",
            "<worksheet name='Sheet 1'><layout-options><title>"
            f"{_text(_DATE)}</title></layout-options>",
        ),
        _ORDER_DATE,
        _SHEET_1("title"),
    ),
    _Place(
        "tooltip_text",
        _in_pane(f"<customized-tooltip>{_text(_SUM_AMOUNT)}</customized-tooltip>"),
        _AMOUNT,
        _SHEET_1("tooltip text"),
    ),
    _Place(
        "label_text",
        _in_pane(f"<customized-label>{_text(_SUM_AMOUNT)}</customized-label>"),
        _AMOUNT,
        _SHEET_1("label text"),
    ),
    _Place(
        "annotation",
        _after_cols(
            "<annotations><annotation class='area' id='0'>"
            f"{_text(_SUM_AMOUNT)}</annotation></annotations>"
        ),
        _AMOUNT,
        _SHEET_1("annotation"),
    ),
    _Place(
        "subtotals",
        _after_cols(f"<subtotals><column>{_REGION_KEY}</column></subtotals>"),
        _REGION,
        _SHEET_1("subtotals"),
    ),
    _Place(
        "colours",
        _in_style(
            "<style-rule element='mark'><encoding attr='color' "
            f"field='{_REGION_KEY}' type='palette'><map to='#4e79a7'>"
            "<bucket>&quot;East&quot;</bucket></map></encoding></style-rule>"
        ),
        _REGION,
        _DESCRIBES("colours"),
    ),
    _Place(
        "number_format",
        _in_style(
            "<style-rule element='cell'><format attr='text-format' "
            f"field='{_SUM_AMOUNT}' value='n#,##0' /></style-rule>"
        ),
        _AMOUNT,
        _DESCRIBES("number format"),
    ),
    _Place("column_width", _COLUMN_WIDTH, _REGION, _DESCRIBES("column width")),
    _Place(
        "table_calculation_addressing",
        _in_sheet_1(
            _DEPS_END,
            "<column-instance column='[Amount]' derivation='Sum' "
            "name='[pcto:sum:Amount:qk]' pivot='key' type='quantitative'>"
            f"<table-calc ordering-field='{_DATE}' ordering-type='Field' "
            "type='PctTotal' /></column-instance>" + _DEPS_END,
        ),
        _ORDER_DATE,
        _SHEET_1("table calculation"),
    ),
    _Place(
        "blending",
        _edits(_with_targets, _blend_relationship),
        _REGION,
        ("use", "workbook", "", "blending"),
    ),
    _Place(
        "blending_secondary_filter",
        _edits(
            _with_targets,
            _SECONDARY_IN_VIEW,
            _in_view(
                "<filter class='categorical' "
                "column='[federated.targets].[none:Region:nk]'>"
                "<groupfilter function='member' level='[none:Region:nk]' "
                "member='&quot;East&quot;' /></filter>"
            ),
        ),
        (_TARGETS, "[Region]"),
        _SHEET_1("filter"),
    ),
]


def test_column_width_is_no_number_format(write_twb: Callable[[str], Path]) -> None:
    root = _parse_workbook(str(write_twb(_COLUMN_WIDTH(BASE_TWB)))).getroot()
    ds = root.find(f"./datasources/datasource[@name='{_SALES}']")
    assert ds is not None
    region = next(f.elem for f in _all_fields(ds) if f.name == "[Region]")
    places = [u.place for u in _find_uses(root, ds, region) if u.role == "describes"]
    assert places == ["column width"]


@pytest.mark.parametrize("case", SHEET_PLACES, ids=lambda c: c.id)
def test_sheet_place_is_found(
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
    case: _Place,
) -> None:
    _check_place(write_twb, schema_errors, case)
