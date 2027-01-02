"""Schema cases of the tools that change how a worksheet looks: titles, size, legend, format."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import (
    formatting,
    mark_properties,
    workbook_format,
    worksheets_manage,
)

_SHEET_1_STYLE = "//worksheet[@name='Sheet 1']/table/style"

# (option, value, style-rule element, format attr, expected value, scope)
_WORKSHEET_FORMATS = [
    ("background_color", "#F5F5F5", "table", "background-color", "#F5F5F5", None),
    ("font_name", "Arial", "cell", "font-family", "Arial", None),
    ("font_size", "12", "cell", "font-size", "12", None),
    ("font_color", "#333333", "cell", "color", "#333333", None),
    ("border_color", "#CCCCCC", "cell", "border-color", "#CCCCCC", None),
    ("border_style", "thin", "cell", "border-width", "1", None),
    ("header_font_size", "11", "header", "font-size", "11", None),
    ("header_font_color", "#111111", "header", "color", "#111111", None),
    ("mark_opacity", 128, "mark", "mark-transparency", "128", None),
    ("mark_border_color", "#000000", "mark", "stroke-color", "#000000", None),
    ("row_band_color", "#EEEEEE", "pane", "band-color", "#EEEEEE", "rows"),
]

_SHOW_COLOR_LEGEND_SHEET_1 = (
    mark_properties.modify_legend,
    mark_properties.ModifyLegendInput,
    {"worksheet_name": "Sheet 1", "mark_property": "color"},
)

_MODIFY = (
    worksheets_manage.modify_worksheet,
    worksheets_manage.ModifyWorksheetInput,
)

_HIDE_SHEET_1 = (
    *_MODIFY,
    {"worksheet_name": "Sheet 1", "title": "", "hide_title": True},
)

_ENTIRE_VIEW_SHEET_1 = (*_MODIFY, {"worksheet_name": "Sheet 1", "fit": "entire-view"})

CASES = [
    Case(
        "modify_legend-show_color",
        *_SHOW_COLOR_LEGEND_SHEET_1,
        xpath=(
            "//window[@name='Sheet 1']/cards/edge[@name='right']/strip/card[@type='color']"
            "[@param='[federated.sales].[none:Region:nk]']"
        ),
    ),
    Case(
        "modify_legend-hide_color",
        mark_properties.modify_legend,
        mark_properties.ModifyLegendInput,
        {"worksheet_name": "Sheet 1", "mark_property": "color", "visible": False},
        xpath=(
            "//window[@name='Sheet 1'][not(.//card[@type='color'])]"
            "[not(cards/edge[@name='right'])]"
        ),
        setup=(_SHOW_COLOR_LEGEND_SHEET_1,),
    ),
    *(
        Case(
            f"modify_worksheet-fit_{fit}",
            *_MODIFY,
            {"worksheet_name": "Sheet 1", "fit": fit},
            xpath=f"//window[@name='Sheet 1']/viewpoint/zoom[@type='{fit}']",
        )
        for fit in ("fit-width", "fit-height", "entire-view")
    ),
    Case(
        "modify_worksheet-fit_standard",
        *_MODIFY,
        {"worksheet_name": "Sheet 1", "fit": "standard"},
        xpath="//window[@name='Sheet 1'][not(viewpoint/zoom)]",
        setup=(_ENTIRE_VIEW_SHEET_1,),
    ),
    Case(
        "modify_worksheet-title_font",
        *_MODIFY,
        {
            "worksheet_name": "Sheet 1",
            "title": "Sales by Region",
            "title_font_name": "Tableau Semibold",
            "title_font_size": "15",
            "title_font_color": "#333333",
        },
        xpath=(
            "//worksheet[@name='Sheet 1']/*[1][self::layout-options]/title//run"
            "[@fontname='Tableau Semibold'][@fontsize='15'][@fontcolor='#333333']"
            "[.='Sales by Region']"
        ),
    ),
    Case(
        "modify_worksheet-hide_title",
        *_HIDE_SHEET_1,
        xpath=(
            "/workbook[.//zone[@name='Sheet 1'][@show-title='false']]"
            "[not(.//window[@name='Sheet 1']//card[@type='title'])]"
        ),
    ),
    Case(
        "modify_worksheet-title_after_hide",
        *_MODIFY,
        {"worksheet_name": "Sheet 1", "title": "Back"},
        xpath=(
            "/workbook[.//zone[@name='Sheet 1'][not(@show-title)]]"
            "[.//window[@name='Sheet 1']/cards/edge[@name='top']/strip/card[@type='title']]"
            "[.//worksheet[@name='Sheet 1']/layout-options/title//run[.='Back']]"
        ),
        setup=(_HIDE_SHEET_1,),
    ),
    Case(
        "modify_worksheet-title",
        *_MODIFY,
        {"worksheet_name": "Sheet 1", "title": "T"},
        xpath="//worksheet[@name='Sheet 1']/*[1][self::layout-options]/title//run[.='T']",
    ),
    Case(
        "modify_worksheet-clear_title",
        *_MODIFY,
        {"worksheet_name": "Sheet 1", "title": ""},
        xpath="//worksheet[@name='Sheet 1'][not(layout-options)][not(layout)]",
        setup=((*_MODIFY, {"worksheet_name": "Sheet 1", "title": "T"}),),
    ),
    *(
        Case(
            f"modify_worksheet_format-{option}",
            formatting.modify_worksheet_format,
            formatting.ModifyWorksheetFormatInput,
            {"worksheet_name": "Sheet 1", option: value},
            xpath=(
                f"{_SHEET_1_STYLE}/style-rule[@element='{element}']"
                f"/format[@attr='{attr}'][@value='{expected}']"
                + (f"[@scope='{scope}']" if scope else "")
            ),
        )
        for option, value, element, attr, expected, scope in _WORKSHEET_FORMATS
    ),
    Case(
        "modify_axis-tick_color",
        formatting.modify_axis,
        formatting.ModifyAxisInput,
        {"worksheet_name": "Sheet 1", "tick_color": "#112233"},
        xpath=(
            f"{_SHEET_1_STYLE}/style-rule[@element='axis']"
            "/format[@attr='tick-color'][@value='#112233']"
        ),
    ),
    Case(
        "modify_axis-hide_gridlines",
        formatting.modify_axis,
        formatting.ModifyAxisInput,
        {"worksheet_name": "Sheet 1", "field_name": "Amount", "hide_gridlines": True},
        xpath=(
            f"{_SHEET_1_STYLE}[not(style-rule[@element='axis'])]"
            "/style-rule[@element='gridline']"
            "[format[@attr='stroke-size'][@scope='cols'][@value='0']]"
            "/format[@attr='line-visibility'][@scope='cols'][@value='off']"
        ),
    ),
    Case(
        "modify_axis-title",
        formatting.modify_axis,
        formatting.ModifyAxisInput,
        {"worksheet_name": "Sheet 1", "field_name": "Amount", "title": "Revenue"},
        xpath=(
            f"{_SHEET_1_STYLE}/style-rule[@element='axis']/format[@attr='title']"
            "[@field='[federated.sales].[sum:Amount:qk]'][@scope='cols'][@value='Revenue']"
        ),
    ),
    Case(
        "modify_workbook_format-background_color",
        workbook_format.modify_workbook_format,
        workbook_format.ModifyWorkbookFormatInput,
        {"background_color": "#0B0D17"},
        xpath=(
            f"{_SHEET_1_STYLE}[style-rule[@element='table']"
            "/format[@attr='background-color'][@value='#0B0D17']]"
            "[not(style-rule[@element='worksheet']/format[@attr='background-color'])]"
            "[style-rule[@element='pane']"
            "/format[@attr='band-color'][@scope='rows'][@value='#0B0D17']]"
            "/style-rule[@element='pane']"
            "/format[@attr='background-color'][@value='#0B0D17'][not(@data-class)]"
        ),
    ),
    Case(
        "modify_workbook_format-dashboard_background_color",
        workbook_format.modify_workbook_format,
        workbook_format.ModifyWorkbookFormatInput,
        {
            "dashboard_name": "Dash",
            "background_color": "#0B0D17",
            "dashboard_background_color": "#15151A",
            "font_color": "#FFFFFF",
        },
        xpath=(
            "//dashboard[@name='Dash']/style"
            "[style-rule[@element='table']"
            "/format[@attr='background-color'][@value='#15151A']]"
            "[not(style-rule[@element='dashboard'])]"
            "[style-rule[@element='dash-title']/format[@attr='color'][@value='#FFFFFF']]"
            "/style-rule[@element='dash-subtitle']"
            "/format[@attr='background-color'][@value='#0B0D17']"
        ),
    ),
    Case(
        "modify_workbook_format-row_band_color",
        workbook_format.modify_workbook_format,
        workbook_format.ModifyWorkbookFormatInput,
        {"row_band_color": "#151828"},
        xpath=(
            f"{_SHEET_1_STYLE}/style-rule[@element='pane']"
            "/format[@attr='band-color'][@value='#151828'][@scope='rows']"
        ),
    ),
    Case(
        "modify_workbook_format-mark_palette",
        workbook_format.modify_workbook_format,
        workbook_format.ModifyWorkbookFormatInput,
        {"mark_palette": "tableau10_0"},
        xpath=(
            "/workbook/datasources/datasource[@name='federated.sales']/style"
            "/style-rule[@element='mark']"
            "/encoding[@field='[none:Region:nk]'][@palette='tableau10_0']"
        ),
    ),
]
