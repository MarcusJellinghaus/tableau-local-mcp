"""Schema cases of the tools that create, rename and rearrange worksheets."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import (
    worksheets_create,
    worksheets_manage,
    worksheets_modify,
)

CASES = [
    Case(
        "create_worksheet-shelves",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"], "cols": ["Amount"]},
        xpath="//worksheet[@name='New']//rows[.='[federated.sales].[none:Region:nk]']",
    ),
    Case(
        "create_worksheet-encodings",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {
            "worksheet_name": "New",
            "rows": ["Region"],
            "cols": ["Amount"],
            "color": "Region",
            "size": "Amount",
            "label": "Profit Ratio",
            "detail": ["Order Date"],
        },
        xpath="//worksheet[@name='New']//encodings/lod",
    ),
    Case(
        "rename_worksheet",
        worksheets_manage.tableau_rename_worksheet,
        worksheets_manage.RenameWorksheetInput,
        {"old_name": "Sheet 1", "new_name": "Renamed"},
        xpath=(
            "/workbook[.//worksheet[@name='Renamed']][.//zone[@name='Renamed']]"
            "[.//window[@name='Renamed']][not(.//*[@name='Sheet 1'])]"
        ),
    ),
    Case(
        "swap_rows_cols",
        worksheets_modify.tableau_swap_rows_cols,
        worksheets_modify.SwapRowsColsInput,
        {"worksheet_name": "Sheet 1"},
        xpath="//worksheet[@name='Sheet 1']//cols[.='[federated.sales].[none:Region:nk]']",
    ),
]
