"""The worksheet formatters: readable overview line, detail block in short form."""

from typing import Any

from lxml import etree
from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp.field_reading import _instance_columns
from tableau_local_mcp.worksheet_view import (
    _analyze_worksheet,
    _detail_block,
    _overview_line,
    _readable_ref,
    _short_ref,
    _split_ref,
)

_A = "federated.a"
_SUM_AMOUNT = f"[{_A}].[sum:Amount:qk]"
_AVG_AMOUNT = f"[{_A}].[avg:Amount:qk]"
_SUM_NET = f"[{_A}].[sum:Net:qk]"
_REGION = f"[{_A}].[none:Region:nk]"
_CATEGORY = f"[{_A}].[none:Category:nk]"
_RATIO = f"[{_A}].[usr:Calculation_1:qk]"
_MEASURE_NAMES = f"[{_A}].[:Measure Names]"
_MULTIPLE_VALUES = f"[{_A}].[Multiple Values]"

_INSTANCES = """
          <column-instance column='[Amount]' derivation='Sum' name='[sum:Amount:qk]' pivot='key' type='quantitative' />
          <column-instance column='[Amount]' derivation='Avg' name='[avg:Amount:qk]' pivot='key' type='quantitative' />
          <column-instance column='[Net]' derivation='Sum' name='[sum:Net:qk]' pivot='key' type='quantitative' />
          <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
          <column-instance column='[Category]' derivation='None' name='[none:Category:nk]' pivot='key' type='nominal' />
          <column-instance column='[Calculation_1]' derivation='User' name='[usr:Calculation_1:qk]' pivot='key' type='quantitative' />"""


def _sheet(
    name: str,
    rows: str,
    cols: str,
    *,
    mark: str = "Bar",
    encodings: str = "",
    view: str = "",
    pane: str = "",
) -> str:
    return f"""
    <worksheet name='{name}'>
      <table>
        <view>
          <datasources><datasource caption='Sales' name='{_A}' /></datasources>
          <datasource-dependencies datasource='{_A}'>{_INSTANCES}
          </datasource-dependencies>{view}
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane>
            <mark class='{mark}' />
            <encodings>{encodings}</encodings>{pane}
          </pane>
        </panes>
        <rows>{rows}</rows>
        <cols>{cols}</cols>
      </table>
    </worksheet>"""


_FILTERS = (
    f"<filter class='categorical' column='{_CATEGORY}' />"
    f"<filter class='categorical' column='{_REGION}' />"
)

_SHEETS = (
    _sheet(
        "Sales by Region",
        _REGION,
        _SUM_AMOUNT,
        encodings=f"<color column='{_RATIO}' />",
        view=_FILTERS
        + f"<computed-sort column='{_REGION}' direction='DESC' using='{_SUM_AMOUNT}' />",
        pane=(
            f"<reference-line axis-column='{_SUM_AMOUNT}' formula='average' "
            "id='refline0' label-type='automatic' scope='per-pane' "
            f"value-column='{_SUM_AMOUNT}' />"
        ),
    )
    + _sheet(
        "Measures",
        _MULTIPLE_VALUES,
        _MEASURE_NAMES,
        mark="Automatic",
        view=(
            f"<filter class='categorical' column='{_MEASURE_NAMES}'>"
            "<groupfilter function='union'>"
            f"<groupfilter function='member' level='[:Measure Names]' "
            f"member='&quot;{_SUM_AMOUNT}&quot;' />"
            f"<groupfilter function='member' level='[:Measure Names]' "
            f"member='&quot;{_AVG_AMOUNT}&quot;' />"
            "</groupfilter></filter>"
        ),
    )
    + _sheet(
        "Nested",
        f"({_CATEGORY} / {_REGION})",
        f"({_SUM_AMOUNT} * {_RATIO})",
    )
    + _sheet(
        "Net",
        _SUM_NET,
        "",
        view=(
            f"<filter class='quantitative' column='[{_A}].[Net]' />"
            f"<filter class='categorical' column='{_REGION}' />"
        ),
    )
    + """
    <worksheet name='Blank'>
      <layout-options><title><formatted-text><run>Notes</run></formatted-text></title></layout-options>
    </worksheet>"""
)

_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='26.3'>
  <datasources>
    <datasource caption='Sales' inline='true' name='{_A}' version='26.3'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Sales, net' datatype='real' name='[Net]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
      <column caption='Profit Ratio' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Amount]) / 2' />
      </column>
    </datasource>
  </datasources>
  <worksheets>{_SHEETS}
  </worksheets>
</workbook>
"""


def _parse(text: str) -> etree._Element:
    return etree.fromstring(text.encode("utf-8"))


_ROOT = _parse(_TWB)
_INSTANCE_MAP = _instance_columns(_ROOT)


def _info(name: str, root: etree._Element = _ROOT) -> dict[str, Any]:
    ws = root.find(f"./worksheets/worksheet[@name='{name}']")
    assert ws is not None
    return _analyze_worksheet(ws, _instance_columns(root))


def _overview(name: str) -> str:
    return _overview_line(_ROOT, _info(name), _INSTANCE_MAP)


def _details(name: str, root: etree._Element = _ROOT) -> str:
    info = _info(name, root)
    return _detail_block(root, info, info.get("measure_values", []))


def test_split_ref() -> None:
    assert _split_ref(_SUM_AMOUNT) == (_A, "[sum:Amount:qk]")
    assert _split_ref("[Amount]") is None


def test_short_ref_own_datasource() -> None:
    assert _short_ref(_A, _SUM_AMOUNT, []) == "sum:Amount:qk"


def test_short_ref_other_datasource_keeps_long_form() -> None:
    assert _short_ref("federated.b", _SUM_AMOUNT, []) == _SUM_AMOUNT


def test_short_ref_table_calculation_keeps_long_form() -> None:
    chain = f"[{_A}].[pcto:sum:Amount:qk]"
    assert _short_ref(_A, chain, []) == chain


def test_short_ref_measure_names_and_values() -> None:
    assert _short_ref(_A, _MEASURE_NAMES, []) == "Measure Names"
    measures = ["SUM(Amount)", "row count"]
    assert (
        _short_ref(_A, _MULTIPLE_VALUES, measures)
        == "Measure Values (SUM(Amount), row count)"
    )


def test_readable_ref() -> None:
    assert _readable_ref(_ROOT, _SUM_AMOUNT, _INSTANCE_MAP, []) == "SUM(Amount)"
    assert _readable_ref(_ROOT, _REGION, _INSTANCE_MAP, []) == "Region"
    assert _readable_ref(_ROOT, _RATIO, _INSTANCE_MAP, []) == "Profit Ratio"
    assert _readable_ref(_ROOT, f"[{_A}].[Net]", _INSTANCE_MAP, []) == "Sales, net"
    assert _readable_ref(_ROOT, _MEASURE_NAMES, _INSTANCE_MAP, []) == "Measure Names"
    assert (
        _readable_ref(_ROOT, _MULTIPLE_VALUES, _INSTANCE_MAP, ["SUM(Amount)"])
        == "Measure Values (SUM(Amount))"
    )


def test_readable_ref_attribute_shows_attr() -> None:
    attr = (
        "<column-instance column='[Region]' derivation='Attribute' "
        "name='[attr:Region:nk]' pivot='key' type='nominal' />"
    )
    root = _parse(_TWB.replace(_INSTANCES, _INSTANCES + attr, 1))
    ref = f"[{_A}].[attr:Region:nk]"
    assert _readable_ref(root, ref, _instance_columns(root), []) == "ATTR(Region)"


def test_overview_line_bar_sheet() -> None:
    assert _overview("Sales by Region") == (
        "Sales by Region: Region × SUM(Amount); Bar; color Profit Ratio;"
        " filters Category, Region"
    )


def test_overview_line_lists_measures_of_measure_values() -> None:
    assert _overview("Measures") == (
        "Measures: Measure Values (SUM(Amount), AVG(Amount)) × Measure Names;"
        " Automatic; filters Measure Names"
    )


def test_overview_line_sheet_without_view() -> None:
    assert _overview("Blank") == "Blank: no view"


def test_detail_block_short_form_reference_lines_and_filters() -> None:
    assert _details("Sales by Region") == "\n".join(
        [
            "Sales by Region (datasource Sales)",
            "rows: none:Region:nk",
            "columns: sum:Amount:qk",
            "marks: Bar",
            "color: usr:Calculation_1:qk",
            "filters: none:Category:nk (categorical), none:Region:nk (categorical)",
            "sorts: none:Region:nk descending by sum:Amount:qk",
            "reference lines: refline0 on sum:Amount:qk, label automatic,"
            " value average",
        ]
    )


def test_detail_block_filters_show_field_and_kind_only() -> None:
    lines = _details("Measures").splitlines()
    assert "rows: Measure Values (SUM(Amount), AVG(Amount))" in lines
    assert "filters: Measure Names (categorical)" in lines
    assert not any("avg:Amount:qk" in line for line in lines)


def test_detail_block_sheet_without_view() -> None:
    assert _details("Blank") == 'Blank\ntitle: "Notes"\nview: none'


def test_nesting_and_crossing_keep_operators_and_parentheses() -> None:
    details = _details("Nested")
    assert "rows: (none:Category:nk / none:Region:nk)" in details
    assert "columns: (sum:Amount:qk * usr:Calculation_1:qk)" in details
    assert _overview("Nested").startswith(
        "Nested: (Category / Region) × (SUM(Amount) * Profit Ratio); Bar"
    )


def test_overview_line_quotes_names_holding_a_comma() -> None:
    assert _overview("Net") == (
        'Net: "SUM(Sales, net)"; Bar; filters "Sales, net", Region'
    )


def test_detail_block_of_a_blended_sheet() -> None:
    root = _parse(TWO_DATASOURCES_TWB)
    details = _details("Blend", root)
    lines = details.splitlines()
    assert lines[0] == "Blend (datasources Sales, Plan)"
    assert "rows: (sum:Amount:qk / [federated.b].[sum:Amount:qk])" in lines


def test_formatting_reads_the_background_from_the_table_rule() -> None:
    """Tableau ignores a worksheet-rule background, so only the table rule's is shown."""
    style = (
        "<style>"
        "<style-rule element='worksheet'>"
        "<format attr='font-family' value='Arial' />"
        "<format attr='background-color' value='#FFFFFF' />"
        "</style-rule>"
        "<style-rule element='table'>"
        "<format attr='band-size' scope='rows' value='1' />"
        "<format attr='background-color' value='#0B0D17' />"
        "</style-rule>"
        "<style-rule element='cell'><format attr='color' value='#333333' /></style-rule>"
        "</style>"
    )
    sheet = _sheet("Styled", _REGION, _SUM_AMOUNT).replace("<style />", style)
    root = _parse(_TWB.replace("<worksheets>", "<worksheets>" + sheet, 1))
    assert _info("Styled", root)["worksheet_formatting"] == [
        "font-family=Arial",
        "background-color=#0B0D17",
        "cell-color=#333333",
    ]


def _gridline_root(formats: str) -> etree._Element:
    style = f"<style><style-rule element='gridline'>{formats}</style-rule></style>"
    sheet = _sheet("Grid", _REGION, _SUM_AMOUNT).replace("<style />", style)
    return _parse(_TWB.replace("<worksheets>", "<worksheets>" + sheet, 1))


_HIDE = "<format attr='stroke-size'{scope} value='0' />" + (
    "<format attr='line-visibility'{scope} value='off' />"
)


def test_gridlines_unscoped_hides_all() -> None:
    root = _gridline_root(_HIDE.format(scope=""))
    assert _info("Grid", root)["gridlines"] == "all"
    assert "grid lines: hidden" in _details("Grid", root).splitlines()


def test_gridlines_rows_and_cols() -> None:
    rows = _gridline_root(_HIDE.format(scope=" scope='rows'"))
    cols = _gridline_root(_HIDE.format(scope=" scope='cols'"))
    assert _info("Grid", rows)["gridlines"] == "rows"
    assert _info("Grid", cols)["gridlines"] == "cols"
    assert "grid lines: horizontal hidden" in _details("Grid", rows).splitlines()
    assert "grid lines: vertical hidden" in _details("Grid", cols).splitlines()


def test_gridlines_absent_when_nothing_is_hidden() -> None:
    root = _gridline_root("<format attr='stroke-size' value='1' />")
    assert "gridlines" not in _info("Grid", root)
    assert "grid lines" not in _details("Grid", root)


def test_gridlines_line_follows_formatting() -> None:
    formats = _HIDE.format(scope="")
    sheet = _sheet("Grid", _REGION, _SUM_AMOUNT).replace(
        "<style />",
        "<style><style-rule element='table'>"
        "<format attr='background-color' value='#0B0D17' /></style-rule>"
        f"<style-rule element='gridline'>{formats}</style-rule></style>",
    )
    root = _parse(_TWB.replace("<worksheets>", "<worksheets>" + sheet, 1))
    assert _details("Grid", root).splitlines()[-2:] == [
        "formatting: background-color=#0B0D17",
        "grid lines: hidden",
    ]
