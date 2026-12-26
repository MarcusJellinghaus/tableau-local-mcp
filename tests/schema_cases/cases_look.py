"""Schema cases of the tools that change how a worksheet looks: titles and size."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import worksheets_manage, worksheets_modify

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
]
