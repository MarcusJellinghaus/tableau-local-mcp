"""tableau_analyze_visuals: what it reports about worksheet sorts and dashboard zones."""

from collections.abc import Callable
from pathlib import Path

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp.tools.analysis_visuals import (
    AnalyzeVisualsInput,
    tableau_analyze_visuals,
)
from tableau_local_mcp.tools.annotations import AddTotalsInput, tableau_add_totals
from tableau_local_mcp.tools.dashboard_layout import (
    AddDashboardObjectInput,
    tableau_add_dashboard_object,
)
from tableau_local_mcp.tools.encodings import (
    AddEncodingInput,
    SetColorPaletteInput,
    tableau_add_encoding,
    tableau_set_color_palette,
)
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    tableau_create_combo_chart,
)

IMAGE_URL = "https://example.com/logo.png"
WEB_URL = "https://example.com/page"

_DS = "federated.region_data"

_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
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
    path = write_twb(_TWB)
    reply = run_tool(
        tableau_analyze_visuals,
        AnalyzeVisualsInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
    )

    assert "**Sorts:**" in reply, reply
    sorts_block = reply.split("**Sorts:**", 1)[1]
    assert (
        f"- `[{_DS}].[none:Region:nk]` DESC (by: [{_DS}].[sum:Sales:qk])" in sorts_block
    )
    assert f"- `[{_DS}].[none:Category:nk]` ASC" in sorts_block


def test_image_and_web_zones_show_their_urls(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    for object_type, url in (("image", IMAGE_URL), ("web", WEB_URL)):
        reply = run_tool(
            tableau_add_dashboard_object,
            AddDashboardObjectInput,
            filepath=str(dashboard_workbook),
            dashboard_name="D",
            object_type=object_type,
            url=url,
        )
        assert reply.startswith("✅"), reply

    reply = run_tool(
        tableau_analyze_visuals,
        AnalyzeVisualsInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
    )

    zone_block = reply.split("## Dashboards", 1)[1]
    assert f" image {IMAGE_URL} " in zone_block, reply
    assert f" web {WEB_URL} " in zone_block, reply


@pytest.mark.parametrize(
    ("sheet", "colors", "palette_name", "reported"),
    [
        ("Sheet 1", None, "tableau10_0", "[none:Region:nk]` -> tableau10_0"),
        (
            "Sheet 1",
            ["#FF0000", "#0000FF"],
            None,
            "[none:Region:nk]` -> Sheet 1 Region",
        ),
        ("Sheet 2", ["#FF0000", "#0000FF"], None, "[sum:Amount:qk]` -> Custom"),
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

    reply = run_tool(
        tableau_analyze_visuals,
        AnalyzeVisualsInput,
        filepath=str(path),
        worksheet_name=sheet,
    )

    assert "**color_palettes:**" in reply, reply
    assert reported in reply.split("**color_palettes:**", 1)[1], reply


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

    reply = run_tool(
        tableau_analyze_visuals,
        AnalyzeVisualsInput,
        filepath=str(path),
        worksheet_name="Combo",
    )

    assert "**Dual Axis Detected**" in reply, reply
    assert "Multiple panes" not in reply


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

    reply = run_tool(
        tableau_analyze_visuals,
        AnalyzeVisualsInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
    )

    assert "**Totals:** Grand Total (Row), Grand Total (Column)" in reply, reply


def test_two_panes_without_fold_are_separate_axes(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    two_panes = (
        "<panes><pane><mark class='Bar' /></pane>"
        "<pane id='1'><mark class='Line' /></pane></panes>"
    )
    path = write_twb(_TWB.replace("<rows>", two_panes + "<rows>", 1))

    reply = run_tool(
        tableau_analyze_visuals,
        AnalyzeVisualsInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
    )

    assert "**Multiple panes (separate axes)**" in reply, reply
    assert "Dual Axis" not in reply


def _analyze(run_tool: Callable[..., str], path: Path, sheet: str) -> list[str]:
    reply = run_tool(
        tableau_analyze_visuals,
        AnalyzeVisualsInput,
        filepath=str(path),
        worksheet_name=sheet,
    )
    return reply.split("\n")


_MV = f"[{_DS}].[Multiple Values]"
_REGION = f"[{_DS}].[none:Region:nk]"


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
    lines = _analyze(run_tool, sample(), "Sheet 1")

    shown = [line for line in lines if "[Multiple Values]" in line]
    assert shown, lines
    assert all(line.endswith("` (row count, SUM(Amount))") for line in shown), lines


def test_measure_names_filter_limits_the_listed_measures(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    measure_filter = (
        f"<filter class='categorical' column='[{_DS}].[:Measure Names]'>"
        "<groupfilter function='member' level='[:Measure Names]' "
        f"member='&quot;[{_DS}].[sum:Sales:qk]&quot;' /></filter>"
    )
    path = write_twb(_mv_twb(_REGION, "", panes=_MV_TEXT, view=measure_filter))

    lines = _analyze(run_tool, path, "MV")

    assert f"- **text:** `{_MV}` (SUM(Sales))" in lines, lines


@pytest.mark.parametrize(
    ("rows", "cols", "listed", "plain"),
    [
        pytest.param(
            f"({_REGION} / {_MV})",
            _REGION,
            f"**Rows:** `({_REGION} / {_MV})` (SUM(Sales), SUM(Profit))",
            f"**Columns:** `{_REGION}`",
            id="rows",
        ),
        pytest.param(
            _REGION,
            _MV,
            f"**Columns:** `{_MV}` (SUM(Sales), SUM(Profit))",
            f"**Rows:** `{_REGION}`",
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
    lines = _analyze(run_tool, write_twb(_mv_twb(rows, cols)), "MV")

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

    lines = _analyze(run_tool, write_twb(twb), "MV")

    assert f"- **text:** `{_MV}` (SUM(Sales), SUM(Profit), Margin)" in lines, lines


def test_sheet_without_measure_values_lists_no_measures(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    lines = _analyze(run_tool, write_twb(_TWB), "Sheet 1")

    assert f"**Rows:** `{_REGION}`" in lines, lines
    assert f"**Columns:** `[{_DS}].[sum:Sales:qk]`" in lines, lines
    assert not any("SUM(" in line for line in lines), lines


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        pytest.param(
            {"worksheet_name": "Nope"},
            "Worksheet 'Nope' not found. Available: Sheet 1",
            id="worksheet",
        ),
        pytest.param(
            {"dashboard_name": "Nope"},
            "Dashboard 'Nope' not found. Available: ",
            id="dashboard",
        ),
    ],
)
def test_unknown_sheet_fails_and_names_the_available_ones(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    kwargs: dict[str, str],
    message: str,
) -> None:
    path = write_twb(_TWB)
    with pytest.raises(ToolFailure) as caught:
        run_tool(
            tableau_analyze_visuals, AnalyzeVisualsInput, filepath=str(path), **kwargs
        )
    assert str(caught.value) == message
