"""Reply cases of the encoding, colour, legend, tooltip and theme tools."""

import re

from schema_cases.cases_annotations import _TOOLTIP_LINES
from schema_cases.reply_cases_worksheets import _with_targets
from schema_cases.schema_case import Call, ReplyCase

from tableau_local_mcp.tools import (
    color_palette,
    dashboard_items,
    filters_worksheet,
    mark_properties,
    tooltips,
    workbook_format,
    worksheets_create,
)

_COLOR_AMOUNT_SHEET_2 = {
    "worksheet_name": "Sheet 2",
    "mark_property": "color",
    "field_name": "Amount",
}

_DETAIL_REGION_SHEET_2: Call = (
    mark_properties.add_mark_property,
    mark_properties.AddMarkPropertyInput,
    {"worksheet_name": "Sheet 2", "mark_property": "detail", "field_name": "Region"},
)

_SHOW_COLOR_LEGEND_SHEET_1 = {"worksheet_name": "Sheet 1", "mark_property": "color"}

_COLOR_LEGEND_ON_DASH: Call = (
    dashboard_items.add_dashboard_item,
    dashboard_items.AddDashboardItemInput,
    {
        "dashboard_name": "Dash",
        "item_type": "legend",
        "worksheet_name": "Sheet 1",
        "mark_property": "color",
        "container_id": "3",
    },
)


def _filter_on_short_field(reply: str) -> Call:
    """Return a call that filters Sheet 2 on the short field the reply names."""
    match = re.search(r"\b(\w+:[^:\s]+:\w+)\b", reply)
    assert match, reply
    return (
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 2",
            "field_name": match[1],
            "filter_type": "quantitative",
            "mode": "min",
            "min_value": "0",
        },
    )


def _palette_of_reply_on_sheet_1(reply: str) -> Call:
    """Return a call that sets the new palette the reply names on Sheet 1."""
    match = re.search(r"new palette '([^']+)'", reply)
    assert match, reply
    return (
        color_palette.modify_color_palette,
        color_palette.ModifyColorPaletteInput,
        {"worksheet_name": "Sheet 1", "palette_name": match[1]},
    )


REPLY_CASES_MARKS = [
    ReplyCase(
        "add_mark_property-added_short_field",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        _COLOR_AMOUNT_SHEET_2,
        expect=(
            "Added color sum:Amount:qk on 'Sheet 2'. "
            "The color legend is hidden; modify_legend shows it.",
        ),
        absent=("federated", "Datasource:", "saved"),
        then=_filter_on_short_field,
    ),
    ReplyCase(
        "add_mark_property-replaced",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {"worksheet_name": "Sheet 1", "mark_property": "color", "field_name": "Amount"},
        expect=(
            "Replaced color none:Region:nk with sum:Amount:qk on 'Sheet 1'. "
            "The color legend is hidden; modify_legend shows it.",
        ),
    ),
    ReplyCase(
        "add_mark_property-datasource_note",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        _COLOR_AMOUNT_SHEET_2,
        prepare=_with_targets,
        expect=(
            "Added color sum:Amount:qk on 'Sheet 2'. "
            "The color legend is hidden; modify_legend shows it. Datasource: 'Sales'.",
        ),
    ),
    ReplyCase(
        "add_mark_property-datasource_given",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {**_COLOR_AMOUNT_SHEET_2, "data_source_name": "Sales"},
        prepare=_with_targets,
        expect=(
            "Added color sum:Amount:qk on 'Sheet 2'. "
            "The color legend is hidden; modify_legend shows it.",
        ),
        absent=("Datasource:",),
    ),
    ReplyCase(
        "add_mark_property-tooltip_dimension_attr",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {
            "worksheet_name": "Sheet 2",
            "mark_property": "tooltip",
            "field_name": "Region",
        },
        expect=(
            "Added tooltip attr:Region:nk on 'Sheet 2'. "
            "Written as ATTR(Region): shows * for several values.",
        ),
    ),
    ReplyCase(
        "add_mark_property-no_change",
        *_DETAIL_REGION_SHEET_2,
        setup=(_DETAIL_REGION_SHEET_2,),
        expect=("No change: 'Region' is already on the detail shelf of 'Sheet 2'.",),
    ),
    ReplyCase(
        "remove_mark_property-short",
        mark_properties.remove_mark_property,
        mark_properties.RemoveMarkPropertyInput,
        {"worksheet_name": "Sheet 1", "mark_property": "Color"},
        expect=("Removed color from 'Sheet 1'.",),
    ),
    ReplyCase(
        "remove_mark_property-legend",
        mark_properties.remove_mark_property,
        mark_properties.RemoveMarkPropertyInput,
        {"worksheet_name": "Sheet 1", "mark_property": "color"},
        setup=(_COLOR_LEGEND_ON_DASH,),
        expect=(
            "Removed color from 'Sheet 1'. Also removed: legend from dashboard 'Dash'.",
        ),
    ),
    ReplyCase(
        "add_mark_property-replaced_legend",
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {"worksheet_name": "Sheet 1", "mark_property": "color", "field_name": "Amount"},
        setup=(_COLOR_LEGEND_ON_DASH,),
        expect=(
            "Replaced color none:Region:nk with sum:Amount:qk on 'Sheet 1'. "
            "Also removed: legend from dashboard 'Dash'. "
            "The color legend is hidden; modify_legend shows it.",
        ),
    ),
    ReplyCase(
        "modify_legend-no_change",
        mark_properties.modify_legend,
        mark_properties.ModifyLegendInput,
        _SHOW_COLOR_LEGEND_SHEET_1,
        setup=(
            (
                mark_properties.modify_legend,
                mark_properties.ModifyLegendInput,
                _SHOW_COLOR_LEGEND_SHEET_1,
            ),
        ),
        expect=("No change: the color legend on 'Sheet 1' is already shown.",),
    ),
    ReplyCase(
        "modify_legend-hidden_no_change",
        mark_properties.modify_legend,
        mark_properties.ModifyLegendInput,
        {**_SHOW_COLOR_LEGEND_SHEET_1, "visible": False},
        expect=("No change: the color legend on 'Sheet 1' is already hidden.",),
    ),
    ReplyCase(
        "modify_color_palette-new_palette",
        color_palette.modify_color_palette,
        color_palette.ModifyColorPaletteInput,
        {"worksheet_name": "Sheet 1", "custom_colors": ["#FF0000", "#0000FF"]},
        expect=("Set colors on 'Sheet 1', new palette 'Region'.",),
        absent=("#FF0000", "saved"),
        then=_palette_of_reply_on_sheet_1,
    ),
    ReplyCase(
        "modify_color_palette-no_new_palette",
        color_palette.modify_color_palette,
        color_palette.ModifyColorPaletteInput,
        {"worksheet_name": "Sheet 1", "palette_name": "tableau10_0"},
        expect=("Set colors on 'Sheet 1'.",),
        absent=("palette", "tableau10_0"),
    ),
    ReplyCase(
        "modify_color_palette-measure_colors",
        color_palette.modify_color_palette,
        color_palette.ModifyColorPaletteInput,
        {"worksheet_name": "Chart", "custom_colors": ["#FF0000", "#0000FF"]},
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
        expect=("Set colors on 'Chart': SUM(Amount) #FF0000, Profit Ratio #0000FF.",),
        absent=("palette", "federated", "saved"),
    ),
    ReplyCase(
        "modify_tooltip-replaced",
        tooltips.modify_tooltip,
        tooltips.ModifyTooltipInput,
        {"worksheet_name": "Sheet 1", "tooltip_lines": _TOOLTIP_LINES},
        setup=(
            (
                tooltips.modify_tooltip,
                tooltips.ModifyTooltipInput,
                {"worksheet_name": "Sheet 1", "tooltip_lines": _TOOLTIP_LINES},
            ),
        ),
        expect=("Replaced tooltip on 'Sheet 1'.",),
        absent=("segments", "saved"),
    ),
    ReplyCase(
        "modify_workbook_format-skipped_sheets",
        workbook_format.modify_workbook_format,
        workbook_format.ModifyWorkbookFormatInput,
        {"mark_palette": "tableau10_0"},
        expect=(
            "Applied theme to 2 worksheets. Sheets without a field on Color: Sheet 2.",
        ),
        absent=("Palette", "tableau10_0"),
    ),
]
