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

    assert f"url: `{IMAGE_URL}`" in reply
    assert f"url: `{WEB_URL}`" in reply
    placements = reply.split("**Worksheet placements")[1].split("**Other elements")[0]
    assert IMAGE_URL not in placements
    assert WEB_URL not in placements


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
        reply = run_tool(
            tableau_add_encoding,
            AddEncodingInput,
            filepath=str(path),
            worksheet_name=sheet,
            encoding_type="color",
            field_name="Amount",
        )
        assert not reply.startswith("Error"), reply
    reply = run_tool(
        tableau_set_color_palette,
        SetColorPaletteInput,
        filepath=str(path),
        worksheet_name=sheet,
        palette_name=palette_name,
        custom_colors=colors,
    )
    assert not reply.startswith("Error"), reply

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
    reply = run_tool(
        tableau_create_combo_chart,
        CreateComboChartInput,
        filepath=str(path),
        worksheet_name="Combo",
        dimensions=["Order Date"],
        measure_1="Amount",
        measure_2="Profit Ratio",
    )
    assert not reply.startswith("Error"), reply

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
