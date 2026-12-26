"""Schema cases of the tools that set a worksheet's mark type."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import worksheets_create, worksheets_modify


def _empty_panes_of_sheet_2(twb: str) -> str:
    """Return the base workbook with the <panes> of "Sheet 2" emptied."""
    start = twb.index("<panes>", twb.index("<worksheet name='Sheet 2'>"))
    end = twb.index("</panes>", start) + len("</panes>")
    return twb[:start] + "<panes />" + twb[end:]


CASES = [
    Case(
        "create_worksheet-mark_gantt_bar",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"], "mark_type": "Gantt Bar"},
        xpath="//worksheet[@name='New']//pane/mark[@class='GanttBar']",
    ),
    Case(
        "create_worksheet-mark_map",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"], "mark_type": "Map"},
        xpath="//worksheet[@name='New']//pane/mark[@class='Multipolygon']",
    ),
    Case(
        "modify_worksheet-mark_gantt_bar",
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "mark_type": "Gantt Bar"},
        xpath="//worksheet[@name='Sheet 1']//pane/mark[@class='GanttBar']",
    ),
    Case(
        "set_mark_type-density",
        worksheets_modify.tableau_set_mark_type,
        worksheets_modify.SetMarkTypeInput,
        {"worksheet_name": "Sheet 1", "mark_type": "Density"},
        xpath="//worksheet[@name='Sheet 1']//pane/mark[@class='Heatmap']",
    ),
    Case(
        "set_mark_type-map",
        worksheets_modify.tableau_set_mark_type,
        worksheets_modify.SetMarkTypeInput,
        {"worksheet_name": "Sheet 1", "mark_type": "map"},
        xpath="//worksheet[@name='Sheet 1']//pane/mark[@class='Multipolygon']",
    ),
    Case(
        "set_mark_type-empty_panes",
        worksheets_modify.tableau_set_mark_type,
        worksheets_modify.SetMarkTypeInput,
        {"worksheet_name": "Sheet 2", "mark_type": "Bar"},
        xpath=(
            "//worksheet[@name='Sheet 2']/table[count(panes)=1]"
            "/panes[count(pane)=1]/pane[view/breakdown][mark[@class='Bar']]"
        ),
        prepare=_empty_panes_of_sheet_2,
    ),
]
