"""Schema cases of the tools that change how a worksheet looks: titles, size, legend, format."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import (
    encodings,
    formatting,
    themes,
    worksheets_manage,
    worksheets_modify,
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
    ("mark_transparency", 128, "mark", "mark-transparency", "128", None),
    ("mark_border_color", "#000000", "mark", "stroke-color", "#000000", None),
    ("row_band_color", "#EEEEEE", "pane", "band-color", "#EEEEEE", "rows"),
]

_SHOW_COLOR_LEGEND_SHEET_1 = (
    encodings.tableau_set_legend,
    encodings.SetLegendInput,
    {"worksheet_name": "Sheet 1", "legend_type": "color"},
)

_HIDE_SHEET_1 = (
    worksheets_manage.tableau_set_worksheet_title,
    worksheets_manage.SetWorksheetTitleInput,
    {"worksheet_name": "Sheet 1", "title_text": "", "hide_title": True},
)

_ENTIRE_VIEW_SHEET_1 = (
    worksheets_manage.tableau_set_worksheet_size,
    worksheets_manage.SetWorksheetSizeInput,
    {"worksheet_name": "Sheet 1", "fit": "entire-view"},
)

CASES = [
    Case(
        "set_legend-show_color",
        *_SHOW_COLOR_LEGEND_SHEET_1,
        xpath=(
            "//window[@name='Sheet 1']/cards/edge[@name='right']/strip/card[@type='color']"
            "[@param='[federated.sales].[none:Region:nk]']"
        ),
    ),
    Case(
        "set_legend-hide_color",
        encodings.tableau_set_legend,
        encodings.SetLegendInput,
        {"worksheet_name": "Sheet 1", "legend_type": "color", "visible": False},
        xpath=(
            "//window[@name='Sheet 1'][not(.//card[@type='color'])]"
            "[not(cards/edge[@name='right'])]"
        ),
        setup=(_SHOW_COLOR_LEGEND_SHEET_1,),
    ),
    *(
        Case(
            f"set_worksheet_size-{fit}",
            worksheets_manage.tableau_set_worksheet_size,
            worksheets_manage.SetWorksheetSizeInput,
            {"worksheet_name": "Sheet 1", "fit": fit},
            xpath=f"//window[@name='Sheet 1']/viewpoint/zoom[@type='{fit}']",
        )
        for fit in ("fit-width", "fit-height", "entire-view")
    ),
    Case(
        "set_worksheet_size-standard",
        worksheets_manage.tableau_set_worksheet_size,
        worksheets_manage.SetWorksheetSizeInput,
        {"worksheet_name": "Sheet 1", "fit": "standard"},
        xpath="//window[@name='Sheet 1'][not(viewpoint/zoom)]",
        setup=(_ENTIRE_VIEW_SHEET_1,),
    ),
    Case(
        "set_worksheet_title-font",
        worksheets_manage.tableau_set_worksheet_title,
        worksheets_manage.SetWorksheetTitleInput,
        {
            "worksheet_name": "Sheet 1",
            "title_text": "Sales by Region",
            "font_name": "Tableau Semibold",
            "font_size": "15",
            "font_color": "#333333",
        },
        xpath=(
            "//worksheet[@name='Sheet 1']/*[1][self::layout-options]/title//run"
            "[@fontname='Tableau Semibold'][@fontsize='15'][@fontcolor='#333333']"
            "[.='Sales by Region']"
        ),
    ),
    Case(
        "set_worksheet_title-hide",
        *_HIDE_SHEET_1,
        xpath=(
            "/workbook[.//zone[@name='Sheet 1'][@show-title='false']]"
            "[not(.//window[@name='Sheet 1']//card[@type='title'])]"
        ),
    ),
    Case(
        "set_worksheet_title-after_hide",
        worksheets_manage.tableau_set_worksheet_title,
        worksheets_manage.SetWorksheetTitleInput,
        {"worksheet_name": "Sheet 1", "title_text": "Back"},
        xpath=(
            "/workbook[.//zone[@name='Sheet 1'][not(@show-title)]]"
            "[.//window[@name='Sheet 1']/cards/edge[@name='top']/strip/card[@type='title']]"
            "[.//worksheet[@name='Sheet 1']/layout-options/title//run[.='Back']]"
        ),
        setup=(_HIDE_SHEET_1,),
    ),
    Case(
        "modify_worksheet-title",
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "title": "T"},
        xpath="//worksheet[@name='Sheet 1']/*[1][self::layout-options]/title//run[.='T']",
    ),
    Case(
        "modify_worksheet-clear_title",
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "title": ""},
        xpath="//worksheet[@name='Sheet 1'][not(layout-options)][not(layout)]",
        setup=(
            (
                worksheets_modify.tableau_modify_worksheet,
                worksheets_modify.ModifyWorksheetInput,
                {"worksheet_name": "Sheet 1", "title": "T"},
            ),
        ),
    ),
    *(
        Case(
            f"set_worksheet_format-{option}",
            formatting.tableau_set_worksheet_format,
            formatting.SetWorksheetFormatInput,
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
        "set_axis-tick_color",
        formatting.tableau_set_axis,
        formatting.SetAxisInput,
        {"worksheet_name": "Sheet 1", "tick_color": "#112233"},
        xpath=(
            f"{_SHEET_1_STYLE}/style-rule[@element='axis']"
            "/format[@attr='tick-color'][@value='#112233']"
        ),
    ),
    Case(
        "set_axis-hide_gridlines",
        formatting.tableau_set_axis,
        formatting.SetAxisInput,
        {"worksheet_name": "Sheet 1", "field_name": "Amount", "hide_gridlines": True},
        xpath=(
            f"{_SHEET_1_STYLE}[not(style-rule[@element='axis'])]"
            "/style-rule[@element='gridline']"
            "[format[@attr='stroke-size'][@scope='cols'][@value='0']]"
            "/format[@attr='line-visibility'][@scope='cols'][@value='off']"
        ),
    ),
    Case(
        "set_axis-title",
        formatting.tableau_set_axis,
        formatting.SetAxisInput,
        {"worksheet_name": "Sheet 1", "field_name": "Amount", "title": "Revenue"},
        xpath=(
            f"{_SHEET_1_STYLE}/style-rule[@element='axis']/format[@attr='title']"
            "[@field='[federated.sales].[sum:Amount:qk]'][@scope='cols'][@value='Revenue']"
        ),
    ),
    Case(
        "apply_theme-background_color",
        themes.tableau_apply_theme,
        themes.ApplyThemeInput,
        {"theme_name": "Dark", "background_color": "#0B0D17"},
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
        "apply_theme-dashboard_background_color",
        themes.tableau_apply_theme,
        themes.ApplyThemeInput,
        {
            "theme_name": "Dark",
            "dashboard_name": "Dash",
            "background_color": "#0B0D17",
            "dashboard_background_color": "#15151A",
            "text_color": "#FFFFFF",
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
        "apply_theme-row_band_color",
        themes.tableau_apply_theme,
        themes.ApplyThemeInput,
        {"theme_name": "Banded", "row_band_color": "#151828"},
        xpath=(
            f"{_SHEET_1_STYLE}/style-rule[@element='pane']"
            "/format[@attr='band-color'][@value='#151828'][@scope='rows']"
        ),
    ),
    Case(
        "apply_theme-mark_palette",
        themes.tableau_apply_theme,
        themes.ApplyThemeInput,
        {"theme_name": "Palette", "mark_palette": "tableau10_0"},
        xpath=(
            "/workbook/datasources/datasource[@name='federated.sales']/style"
            "/style-rule[@element='mark']"
            "/encoding[@field='[none:Region:nk]'][@palette='tableau10_0']"
        ),
    ),
]
