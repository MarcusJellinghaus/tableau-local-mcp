"""Reply cases of the worksheet tools."""

import re

from schema_cases.schema_case import Call, ReplyCase, _replace_once

from tableau_local_mcp.tools import (
    worksheets_combo,
    worksheets_create,
    worksheets_manage,
    worksheets_modify,
)

_TARGETS = """
    <datasource caption='Targets' inline='true' name='federated.targets' version='26.3'>
      <column caption='Target' datatype='real' name='[Target]' role='measure' type='quantitative' />
    </datasource>
  </datasources>"""


def _with_targets(twb: str) -> str:
    """Return the workbook text with a second datasource, Targets."""
    return _replace_once(twb, "\n  </datasources>", _TARGETS)


_SHEET_1_WINDOW = "<window class='worksheet' hidden='true' name='Sheet 1'>"


def _sheet_1_window_without_cards(twb: str) -> str:
    """Return the workbook text with the <cards> of Sheet 1's window removed."""
    head, sep, rest = twb.partition(_SHEET_1_WINDOW)
    assert sep, "Sheet 1 has no window"
    rest = re.sub(r"\s*<cards>.*?</cards>", "", rest, count=1, flags=re.DOTALL)
    return head + sep + rest


def _set_mark_type_of_named(reply: str) -> Call:
    """Return a call that sets the mark type of the worksheet named in the reply."""
    match = re.search(r"'([^']+)'", reply)
    assert match, reply
    return (
        worksheets_modify.tableau_set_mark_type,
        worksheets_modify.SetMarkTypeInput,
        {"worksheet_name": match[1], "mark_type": "Line"},
    )


REPLY_CASES_WORKSHEETS = [
    ReplyCase(
        "create_worksheet-measure_filter_replaced",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {
            "worksheet_name": "Grid",
            "mark_type": "Square",
            "measure_filter": ["Amount", "Profit Ratio"],
        },
        expect=(
            "Created worksheet 'Grid'. measure_filter replaced mark type 'Square' with"
            " Text.",
        ),
        absent=("Mark type:", "saved"),
    ),
    ReplyCase(
        "create_worksheet-measure_chart_color_replaced",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {
            "worksheet_name": "Chart",
            "cols": ["Region"],
            "mark_type": "Bar",
            "color": "Region",
            "measure_filter": ["Amount", "Profit Ratio"],
        },
        expect=(
            "Created worksheet 'Chart'. measure_filter replaced color 'Region' with"
            " Measure Names.",
        ),
        absent=("Text", "saved"),
    ),
    ReplyCase(
        "create_worksheet-mark_note",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"], "mark_type": "Density"},
        expect=("Created worksheet 'New'. Mark type: Density (written as Heatmap).",),
        absent=("Region", "Sales", "saved"),
        then=_set_mark_type_of_named,
    ),
    ReplyCase(
        "create_worksheet-no_mark_note",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"], "mark_type": "bar"},
        expect=("Created worksheet 'New'.",),
        absent=("Mark type", "Bar"),
    ),
    ReplyCase(
        "create_worksheet-hidden",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"], "hidden": True},
        expect=("Created worksheet 'New'.",),
        absent=("Hidden", "tab"),
    ),
    ReplyCase(
        "duplicate_worksheet-hidden",
        worksheets_create.tableau_duplicate_worksheet,
        worksheets_create.DuplicateWorksheetInput,
        {"source_worksheet": "Sheet 1", "new_name": "Copy", "hidden": True},
        expect=("Created worksheet 'Copy'.",),
        absent=("Hidden", "tab", "Sheet 1"),
        then=_set_mark_type_of_named,
    ),
    ReplyCase(
        "create_combo_chart-mark_note",
        worksheets_combo.tableau_create_combo_chart,
        worksheets_combo.CreateComboChartInput,
        {
            "worksheet_name": "Combo",
            "dimensions": ["Region"],
            "measure_1": "Amount",
            "measure_1_mark": "Density",
            "measure_2": "Profit Ratio",
        },
        expect=(
            "Created worksheet 'Combo'. Mark type of measure_1: Density"
            " (written as Heatmap).",
        ),
        absent=("Line", "Amount", "saved"),
        then=_set_mark_type_of_named,
    ),
    ReplyCase(
        "create_combo_chart-two_mark_notes",
        worksheets_combo.tableau_create_combo_chart,
        worksheets_combo.CreateComboChartInput,
        {
            "worksheet_name": "Combo",
            "dimensions": ["Region"],
            "measure_1": "Amount",
            "measure_1_mark": "Density",
            "measure_2": "Profit Ratio",
            "measure_2_mark": "Density",
        },
        expect=(
            "Created worksheet 'Combo'. Mark type of measure_1: Density (written as"
            " Heatmap). Mark type of measure_2: Density (written as Heatmap).",
        ),
    ),
    ReplyCase(
        "modify_worksheet-visible_nowhere",
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 2", "hidden": True},
        expect=(
            "Modified worksheet 'Sheet 2'. No dashboard shows this sheet, so it is"
            " visible nowhere.",
        ),
    ),
    ReplyCase(
        "modify_worksheet-mark_note",
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "mark_type": "Map"},
        expect=(
            "Modified worksheet 'Sheet 1'. Mark type: Map (written as Multipolygon).",
        ),
    ),
    ReplyCase(
        "modify_worksheet-datasource_note",
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "add_rows": ["Order Date"]},
        prepare=_with_targets,
        expect=("Modified worksheet 'Sheet 1'. Datasource: 'Sales'.",),
        absent=("Order Date",),
    ),
    ReplyCase(
        "modify_worksheet-datasource_given",
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {
            "worksheet_name": "Sheet 1",
            "add_rows": ["Order Date"],
            "datasource_name": "Sales",
        },
        prepare=_with_targets,
        expect=("Modified worksheet 'Sheet 1'.",),
        absent=("Datasource:",),
    ),
    ReplyCase(
        "modify_worksheet-no_fields_no_datasource_note",
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "mark_type": "Bar", "clear_cols": True},
        prepare=_with_targets,
        expect=("Modified worksheet 'Sheet 1'.",),
        absent=("Datasource:", "Mark type"),
    ),
    ReplyCase(
        "modify_worksheet-measures_added_removed",
        worksheets_modify.tableau_modify_worksheet,
        worksheets_modify.ModifyWorksheetInput,
        {"worksheet_name": "Grid", "measure_filter": ["Profit Ratio"]},
        setup=(
            (
                worksheets_create.tableau_create_worksheet,
                worksheets_create.CreateWorksheetInput,
                {"worksheet_name": "Grid", "measure_filter": ["Amount"]},
            ),
        ),
        expect=(
            "Modified worksheet 'Grid'. Measures added: Profit Ratio."
            " Removed: SUM(Amount).",
        ),
    ),
    ReplyCase(
        "set_mark_type-mark_note",
        worksheets_modify.tableau_set_mark_type,
        worksheets_modify.SetMarkTypeInput,
        {"worksheet_name": "Sheet 1", "mark_type": "Density"},
        expect=(
            "Set mark type of 'Sheet 1'. Mark type: Density (written as Heatmap).",
        ),
    ),
    ReplyCase(
        "set_worksheet_title-not_recorded",
        worksheets_manage.tableau_set_worksheet_title,
        worksheets_manage.SetWorksheetTitleInput,
        {"worksheet_name": "Sheet 1", "hide_title": True},
        prepare=_sheet_1_window_without_cards,
        expect=(
            "Hid title of 'Sheet 1'. Its text is kept. The sheet's window has no"
            " cards, so the hidden title is not recorded there; placing this sheet on"
            " a dashboard later shows its title again.",
        ),
    ),
    ReplyCase(
        "set_worksheet_title-text_and_hide",
        worksheets_manage.tableau_set_worksheet_title,
        worksheets_manage.SetWorksheetTitleInput,
        {"worksheet_name": "Sheet 1", "title_text": "Sales", "hide_title": True},
        expect=("Set and hid title of 'Sheet 1'.",),
        absent=("Sales", "cards"),
    ),
    ReplyCase(
        "set_worksheet_size-no_change",
        worksheets_manage.tableau_set_worksheet_size,
        worksheets_manage.SetWorksheetSizeInput,
        {"worksheet_name": "Sheet 1", "fit": "standard"},
        expect=("No change: worksheet 'Sheet 1' already has the standard size.",),
        absent=("saved",),
    ),
]
