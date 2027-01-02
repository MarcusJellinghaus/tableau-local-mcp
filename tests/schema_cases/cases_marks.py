"""Schema cases of the tools that set a worksheet's mark type."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import (
    color_palette,
    dashboard_items,
    mark_properties,
    worksheets_combo,
    worksheets_create,
    worksheets_manage,
)

_SHEET_2_ENCODINGS = "//worksheet[@name='Sheet 2']//pane/encodings"


def _empty_panes_of_sheet_2(twb: str) -> str:
    """Return the base workbook with the <panes> of "Sheet 2" emptied."""
    start = twb.index("<panes>", twb.index("<worksheet name='Sheet 2'>"))
    end = twb.index("</panes>", start) + len("</panes>")
    return twb[:start] + "<panes />" + twb[end:]


def _style_instead_of_encodings_in_sheet_2(twb: str) -> str:
    """Return the base workbook whose "Sheet 2" pane has a <style> and no <encodings>."""
    assert twb.count("<encodings />") == 1
    return twb.replace("<encodings />", "<style />")


def _add_mark_property(mark_property: str, field_name: str, xpath: str) -> Case:
    """Return the case of one encoding type on "Sheet 2"."""
    return Case(
        f"add_mark_property-{mark_property}",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {
            "worksheet_name": "Sheet 2",
            "mark_property": mark_property,
            "field_name": field_name,
        },
        xpath=xpath,
    )


_ENCODING_CASES = [
    _add_mark_property(
        "color",
        "Region",
        f"{_SHEET_2_ENCODINGS}/color[@column='[federated.sales].[none:Region:nk]']",
    ),
    _add_mark_property(
        "size",
        "Amount",
        f"{_SHEET_2_ENCODINGS}/size[@column='[federated.sales].[sum:Amount:qk]']",
    ),
    _add_mark_property(
        "label",
        "Amount",
        f"{_SHEET_2_ENCODINGS}/text[@column='[federated.sales].[sum:Amount:qk]']",
    ),
    _add_mark_property(
        "detail",
        "Region",
        f"{_SHEET_2_ENCODINGS}/lod[@column='[federated.sales].[none:Region:nk]']",
    ),
    _add_mark_property(
        "tooltip",
        "Profit Ratio",
        f"{_SHEET_2_ENCODINGS}/tooltip"
        "[@column='[federated.sales].[usr:Calculation_1:qk]']",
    ),
    Case(
        "add_mark_property-tooltip_dimension",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {
            "worksheet_name": "Sheet 2",
            "mark_property": "tooltip",
            "field_name": "Region",
        },
        xpath=f"{_SHEET_2_ENCODINGS}/tooltip"
        "[@column='[federated.sales].[attr:Region:nk]']",
    ),
    _add_mark_property(
        "shape",
        "Region",
        f"{_SHEET_2_ENCODINGS}/shape[@column='[federated.sales].[none:Region:nk]']",
    ),
    _add_mark_property("angle", "Amount", "//pane/encodings/wedge-size[@column]"),
    Case(
        "add_mark_property-second_detail",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {
            "worksheet_name": "Sheet 2",
            "mark_property": "detail",
            "field_name": "Order Date",
        },
        xpath=f"count({_SHEET_2_ENCODINGS}/lod)=2",
        setup=(
            (
                mark_properties.add_mark_property,
                mark_properties.AddMarkPropertyInput,
                {
                    "worksheet_name": "Sheet 2",
                    "mark_property": "detail",
                    "field_name": "Region",
                },
            ),
        ),
    ),
    Case(
        "add_mark_property-pane_with_style",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {"worksheet_name": "Sheet 2", "mark_property": "color", "field_name": "Region"},
        xpath=f"{_SHEET_2_ENCODINGS}[color][following-sibling::style]",
        prepare=_style_instead_of_encodings_in_sheet_2,
    ),
    Case(
        "remove_mark_property-color",
        mark_properties.remove_mark_property,
        mark_properties.RemoveMarkPropertyInput,
        {"worksheet_name": "Sheet 1", "mark_property": "color"},
        xpath="not(//worksheet[@name='Sheet 1']//pane/encodings/color)",
    ),
    Case(
        "remove_mark_property-color_with_legend",
        mark_properties.remove_mark_property,
        mark_properties.RemoveMarkPropertyInput,
        {"worksheet_name": "Sheet 1", "mark_property": "color"},
        xpath="not(//zone[@type-v2='color'])",
        setup=(
            (
                dashboard_items.add_dashboard_item,
                dashboard_items.AddDashboardItemInput,
                {
                    "dashboard_name": "Dash",
                    "item_type": "legend",
                    "worksheet_name": "Sheet 1",
                    "mark_property": "color",
                    "container_id": "3",
                },
            ),
        ),
    ),
]


_SHEET_MARK_RULE = "//worksheet[@name='{}']/table/style/style-rule[@element='mark']"
# Where Tableau reads the palette of a non-continuous colour field
_SALES_MARK_RULE = (
    "/workbook/datasources/datasource[@name='federated.sales']"
    "/style/style-rule[@element='mark']"
)

_PALETTE_CASES = [
    Case(
        "modify_color_palette-mark_color",
        color_palette.modify_color_palette,
        color_palette.ModifyColorPaletteInput,
        {"worksheet_name": "Sheet 2", "mark_color": "#4e79a7"},
        xpath=_SHEET_MARK_RULE.format("Sheet 2")
        + "/format[@attr='mark-color'][@value='#4e79a7']",
    ),
    Case(
        "modify_color_palette-palette_name",
        color_palette.modify_color_palette,
        color_palette.ModifyColorPaletteInput,
        {"worksheet_name": "Sheet 1", "palette_name": "tableau10_0", "reverse": True},
        xpath=_SALES_MARK_RULE + "/encoding[@attr='color'][@field='[none:Region:nk]']"
        "[@palette='tableau10_0'][@type='palette'][@reverse='true']",
    ),
    Case(
        "modify_color_palette-custom_measure",
        color_palette.modify_color_palette,
        color_palette.ModifyColorPaletteInput,
        {"worksheet_name": "Sheet 2", "custom_colors": ["#FF0000", "#0000FF"]},
        xpath=_SHEET_MARK_RULE.format("Sheet 2")
        + "/encoding[@attr='color'][@field='[federated.sales].[sum:Amount:qk]']"
        "[@type='custom-interpolated']/color-palette[@name='Custom']"
        "[@type='ordered-sequential'][count(color)=2]",
        setup=(
            (
                mark_properties.add_mark_property,
                mark_properties.AddMarkPropertyInput,
                {
                    "worksheet_name": "Sheet 2",
                    "mark_property": "color",
                    "field_name": "Amount",
                },
            ),
        ),
    ),
    Case(
        "modify_color_palette-custom_dimension",
        color_palette.modify_color_palette,
        color_palette.ModifyColorPaletteInput,
        {"worksheet_name": "Sheet 1", "custom_colors": ["#FF0000", "#0000FF"]},
        xpath="//preferences/color-palette[@name='Region'][@type='regular']"
        "[count(color)=2] and "
        + _SALES_MARK_RULE
        + "/encoding[@attr='color'][@field='[none:Region:nk]'][@palette='Region']"
        "[@type='palette'] and /workbook/datasources"
        "/datasource[@name='federated.sales']/column-instance[@name='[none:Region:nk]']",
    ),
    Case(
        "modify_color_palette-custom_measure_names",
        color_palette.modify_color_palette,
        color_palette.ModifyColorPaletteInput,
        {"worksheet_name": "Chart", "custom_colors": ["#FF0000", "#0000FF"]},
        xpath=_SALES_MARK_RULE
        + "/encoding[@attr='color'][@field='[:Measure Names]'][@type='palette']"
        "[map[1][@to='#FF0000']/bucket='\"[federated.sales].[sum:Amount:qk]\"']"
        "[map[2][@to='#0000FF']"
        "/bucket='\"[federated.sales].[usr:Calculation_1:qk]\"']",
        setup=(
            (
                worksheets_create.create_worksheet,
                worksheets_create.CreateWorksheetInput,
                {
                    "worksheet_name": "Chart",
                    "columns": ["Region"],
                    "mark_type": "Bar",
                    "measure_values": ["Amount", "Profit Ratio"],
                },
            ),
        ),
    ),
]


_COMBO_ARGS = {
    "worksheet_name": "Combo",
    "dimensions": ["Order Date"],
    "measure_1": "Amount",
    "measure_1_mark_type": "Bar",
    "measure_1_color": "#4e79a7",
    "measure_2": "Profit Ratio",
    "measure_2_mark_type": "Line",
}

_COMBO_SPACE = (
    "//worksheet[@name='Combo']/table/style/style-rule[@element='axis']"
    "/encoding[@attr='space'][@fold='true']"
    "[@field='[federated.sales].[usr:Calculation_1:qk]']"
)

_COMBO_CASES = [
    Case(
        "create_combo_chart-synchronized",
        worksheets_combo.create_combo_chart,
        worksheets_combo.CreateComboChartInput,
        _COMBO_ARGS,
        xpath=f"{_COMBO_SPACE}[@synchronized='true'] and "
        "//worksheet[@name='Combo']/table/panes"
        "/pane[@id='1'][mark[@class='Bar']]/style/style-rule[@element='mark']"
        "/format[@attr='mark-color'][@value='#4e79a7']",
    ),
    Case(
        "create_combo_chart-not_synchronized",
        worksheets_combo.create_combo_chart,
        worksheets_combo.CreateComboChartInput,
        {**_COMBO_ARGS, "synchronize_axes": False},
        xpath=f"{_COMBO_SPACE}[not(@synchronized)]",
    ),
]


CASES = [
    Case(
        "create_worksheet-mark_gantt_bar",
        worksheets_create.create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"], "mark_type": "Gantt Bar"},
        xpath="//worksheet[@name='New']//pane/mark[@class='GanttBar']",
    ),
    Case(
        "create_worksheet-mark_map",
        worksheets_create.create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"], "mark_type": "Map"},
        xpath="//worksheet[@name='New']//pane/mark[@class='Multipolygon']",
    ),
    Case(
        "modify_worksheet-mark_gantt_bar",
        worksheets_manage.modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "mark_type": "Gantt Bar"},
        xpath="//worksheet[@name='Sheet 1']//pane/mark[@class='GanttBar']",
    ),
    Case(
        "modify_worksheet-mark_density",
        worksheets_manage.modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "mark_type": "Density"},
        xpath="//worksheet[@name='Sheet 1']//pane/mark[@class='Heatmap']",
    ),
    Case(
        "modify_worksheet-mark_map",
        worksheets_manage.modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "mark_type": "map"},
        xpath="//worksheet[@name='Sheet 1']//pane/mark[@class='Multipolygon']",
    ),
    Case(
        "modify_worksheet-mark_empty_panes",
        worksheets_manage.modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 2", "mark_type": "Bar"},
        xpath=(
            "//worksheet[@name='Sheet 2']/table[count(panes)=1]"
            "/panes[count(pane)=1]/pane[view/breakdown][mark[@class='Bar']]"
        ),
        prepare=_empty_panes_of_sheet_2,
    ),
    *_ENCODING_CASES,
    *_PALETTE_CASES,
    *_COMBO_CASES,
]
