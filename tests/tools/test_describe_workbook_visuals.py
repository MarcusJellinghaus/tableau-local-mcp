"""tableau_describe_workbook with a worksheet's name: sorts, colours, axes, totals, measures."""

from collections.abc import Callable
from pathlib import Path

import pytest
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp.tools import filters_worksheet, sorts
from tableau_local_mcp.tools.annotations import AddTotalsInput, tableau_add_totals
from tableau_local_mcp.tools.color_palette import (
    SetColorPaletteInput,
    tableau_set_color_palette,
)
from tableau_local_mcp.tools.describe_workbook import (
    DescribeWorkbookInput,
    tableau_describe_workbook,
)
from tableau_local_mcp.tools.encodings import AddEncodingInput, tableau_add_encoding
from tableau_local_mcp.tools.formatting import (
    SetAxisInput,
    SetWorksheetFormatInput,
    tableau_set_axis,
    tableau_set_worksheet_format,
)
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    tableau_create_combo_chart,
)

_DS = "federated.a"
_REGION = f"[{_DS}].[none:Region:nk]"


def _lines(run_tool: Callable[..., str], path: Path, name: str) -> list[str]:
    reply = run_tool(
        tableau_describe_workbook, DescribeWorkbookInput, filepath=str(path), name=name
    )
    return reply.split("\n")


_SORTS_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
          <computed-sort column='[{_DS}].[none:Region:nk]' direction='DESC' using='[{_DS}].[sum:Sales:qk]' />
          <natural-sort column='[{_DS}].[none:Category:nk]' direction='ASC' />
        </view>
        <rows>[{_DS}].[none:Region:nk]</rows>
        <cols>[{_DS}].[sum:Sales:qk]</cols>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def test_lists_computed_and_natural_sorts(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    lines = _lines(run_tool, write_twb(_SORTS_TWB), "Sheet 1")

    assert (
        "sorts: none:Region:nk descending by sum:Sales:qk, none:Category:nk ascending"
        in lines
    ), lines


@pytest.mark.parametrize(
    ("sheet", "colors", "palette_name", "reported"),
    [
        ("Sheet 1", None, "tableau10_0", "color: none:Region:nk, palette tableau10_0"),
        (
            "Sheet 1",
            ["#FF0000", "#0000FF"],
            None,
            "color: none:Region:nk, palette Region",
        ),
        (
            "Sheet 2",
            ["#FF0000", "#0000FF"],
            None,
            "color: sum:Amount:qk, palette Custom",
        ),
    ],
    ids=["palette_name", "custom_dimension", "custom_measure"],
)
def test_reports_palette_of_set_color_palette(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    sheet: str,
    colors: list[str] | None,
    palette_name: str | None,
    reported: str,
) -> None:
    path = write_twb(BASE_TWB)
    if sheet == "Sheet 2":
        run_tool(
            tableau_add_encoding,
            AddEncodingInput,
            filepath=str(path),
            worksheet_name=sheet,
            encoding_type="color",
            field_name="Amount",
        )
    run_tool(
        tableau_set_color_palette,
        SetColorPaletteInput,
        filepath=str(path),
        worksheet_name=sheet,
        palette_name=palette_name,
        custom_colors=colors,
    )

    assert reported in _lines(run_tool, path, sheet)


def test_reports_shared_palette_on_a_sheet_without_an_entry_of_its_own(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    """A text field's palette lives in the datasource, so Sheet 2 shows it as well."""
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        encoding_type="color",
        field_name="Region",
    )
    run_tool(
        tableau_set_color_palette,
        SetColorPaletteInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        palette_name="tableau10_0",
    )

    lines = _lines(run_tool, path, "Sheet 2")
    assert "color: none:Region:nk, palette tableau10_0" in lines, lines


def test_reports_the_background_of_set_worksheet_format(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_set_worksheet_format,
        SetWorksheetFormatInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        background_color="#0B0D17",
    )

    lines = _lines(run_tool, path, "Sheet 1")
    assert "formatting: background-color=#0B0D17" in lines, lines


@pytest.mark.parametrize(
    ("field_name", "reported"),
    [(None, "grid lines: hidden"), ("Amount", "grid lines: vertical hidden")],
    ids=["whole_sheet", "one_field"],
)
def test_reports_grid_lines_hidden_by_set_axis(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    field_name: str | None,
    reported: str,
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_set_axis,
        SetAxisInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name=field_name,
        hide_gridlines=True,
    )

    lines = _lines(run_tool, path, "Sheet 1")
    assert reported in lines, lines


def test_combo_chart_is_a_dual_axis(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_create_combo_chart,
        CreateComboChartInput,
        filepath=str(path),
        worksheet_name="Combo",
        dimensions=["Order Date"],
        measure_1="Amount",
        measure_2="Profit Ratio",
    )

    lines = _lines(run_tool, path, "Combo")

    marks = next(line for line in lines if line.startswith("marks: "))
    assert marks.endswith(", dual axis"), lines
    assert not any("multiple panes" in line for line in lines)


def test_reports_both_grand_totals(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_add_totals,
        AddTotalsInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        row_totals=True,
        col_totals=True,
    )

    lines = _lines(run_tool, path, "Sheet 1")

    assert "totals: Grand Total (Row), Grand Total (Column)" in lines


def test_two_panes_without_fold_are_separate_axes(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    two_panes = (
        "<panes><pane><mark class='Bar' /></pane>"
        "<pane id='1'><mark class='Line' /></pane></panes>"
    )
    path = write_twb(_SORTS_TWB.replace("<rows>", two_panes + "<rows>", 1))

    lines = _lines(run_tool, path, "Sheet 1")

    assert "marks: Bar/Line, multiple panes" in lines, lines
    assert not any("dual axis" in line for line in lines)


_MV = f"[{_DS}].[Multiple Values]"


def _mv_twb(rows: str, cols: str, panes: str = "", view: str = "") -> str:
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
      <column caption='Profit' datatype='real' name='[Profit]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='MV'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
          <datasource-dependencies datasource='{_DS}'>
            <column-instance column='[Sales]' derivation='Sum' name='[sum:Sales:qk]' pivot='key' type='quantitative' />
            <column-instance column='[Profit]' derivation='Sum' name='[sum:Profit:qk]' pivot='key' type='quantitative' />
            <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
          </datasource-dependencies>
          {view}
        </view>
        {panes}
        <rows>{rows}</rows>
        <cols>{cols}</cols>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


_MV_TEXT = f"<panes><pane><encodings><text column='{_MV}' /></encodings></pane></panes>"


def test_sample_lists_the_measures_behind_multiple_values(
    sample: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    lines = _lines(run_tool, sample(), "Sheet 1")

    shown = [line for line in lines if "Measure Values" in line]
    assert shown, lines
    assert all("Measure Values (row count, SUM(Amount))" in line for line in shown)


# Other uses of SUM(Amount) on Sheet 1 of the sample: (tool, input model, kwargs)
_AMOUNT_USES = [
    pytest.param(
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Product",
            "sort_type": "field",
            "sort_by_field": "Amount",
            "direction": "DESC",
        },
        id="sort",
    ),
    pytest.param(
        filters_worksheet.tableau_add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Amount",
            "filter_type": "quantitative",
            "mode": "min",
            "min_value": "100",
        },
        id="range_filter",
    ),
    pytest.param(
        tableau_add_encoding,
        AddEncodingInput,
        {
            "worksheet_name": "Sheet 1",
            "encoding_type": "color",
            "field_name": "Amount",
            "aggregation": "sum",
        },
        id="colour",
    ),
]


@pytest.mark.parametrize(("tool", "model", "kwargs"), _AMOUNT_USES)
def test_sample_keeps_both_measures_when_amount_is_also_used(
    sample: Callable[..., Path],
    run_tool: Callable[..., str],
    tool: Callable[..., object],
    model: type,
    kwargs: dict[str, str],
) -> None:
    path = sample()
    run_tool(tool, model, filepath=str(path), **kwargs)

    lines = _lines(run_tool, path, "Sheet 1")

    shown = [line for line in lines if "Measure Values" in line]
    assert shown, lines
    assert all("Measure Values (row count, SUM(Amount))" in line for line in shown), (
        lines
    )


def test_measure_names_filter_limits_the_listed_measures(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    measure_filter = (
        f"<filter class='categorical' column='[{_DS}].[:Measure Names]'>"
        "<groupfilter function='member' level='[:Measure Names]' "
        f"member='&quot;[{_DS}].[sum:Sales:qk]&quot;' /></filter>"
    )
    path = write_twb(_mv_twb(_REGION, "", panes=_MV_TEXT, view=measure_filter))

    lines = _lines(run_tool, path, "MV")

    assert "label: Measure Values (SUM(Sales))" in lines, lines


@pytest.mark.parametrize(
    ("rows", "cols", "listed", "plain"),
    [
        pytest.param(
            f"({_REGION} / {_MV})",
            _REGION,
            "rows: (none:Region:nk / Measure Values (SUM(Sales), SUM(Profit)))",
            "columns: none:Region:nk",
            id="rows",
        ),
        pytest.param(
            _REGION,
            _MV,
            "columns: Measure Values (SUM(Sales), SUM(Profit))",
            "rows: none:Region:nk",
            id="cols",
        ),
    ],
)
def test_shelf_with_multiple_values_lists_the_measures(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    rows: str,
    cols: str,
    listed: str,
    plain: str,
) -> None:
    lines = _lines(run_tool, write_twb(_mv_twb(rows, cols)), "MV")

    assert listed in lines, lines
    assert plain in lines, lines


def test_aggregated_calc_is_listed_by_its_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = (
        _mv_twb(_REGION, "", panes=_MV_TEXT)
        .replace(
            "    </datasource>\n",
            "      <column caption='Margin' datatype='real' name='[Calculation_1]' "
            "role='measure' type='quantitative'><calculation class='tableau' "
            "formula='SUM([Profit]) / SUM([Sales])' /></column>\n    </datasource>\n",
            1,
        )
        .replace(
            "          </datasource-dependencies>",
            "            <column-instance column='[Calculation_1]' derivation='User' "
            "name='[usr:Calculation_1:qk]' pivot='key' type='quantitative' />\n"
            "          </datasource-dependencies>",
            1,
        )
    )

    lines = _lines(run_tool, write_twb(twb), "MV")

    assert "label: Measure Values (SUM(Sales), SUM(Profit), Margin)" in lines, lines


def test_sheet_without_measure_values_lists_no_measures(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    lines = _lines(run_tool, write_twb(_SORTS_TWB), "Sheet 1")

    assert "rows: none:Region:nk" in lines, lines
    assert "columns: sum:Sales:qk" in lines, lines
    assert not any("SUM(" in line for line in lines), lines
