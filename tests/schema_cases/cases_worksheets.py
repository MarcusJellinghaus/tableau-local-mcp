"""Schema cases of the tools that create, modify and rearrange worksheets."""

from schema_cases.schema_case import Case, _replace_once

from tableau_local_mcp.tools import (
    worksheet_shelves,
    worksheets_create,
    worksheets_manage,
)


def _cut(twb: str, tag: str, replacement: str = "") -> str:
    """Return the workbook text with the element ``<tag>…</tag>`` replaced."""
    start = twb.index(f"<{tag}>")
    end = twb.index(f"</{tag}>", start) + len(f"</{tag}>")
    return twb[:start] + replacement + twb[end:]


def _no_worksheets(twb: str) -> str:
    """Return the base workbook without worksheets and dashboard, with an empty <windows>."""
    return _cut(_cut(_cut(twb, "worksheets"), "dashboards"), "windows", "<windows />")


def _thumbnails_instead_of_windows(twb: str) -> str:
    """Return the base workbook whose <windows> is replaced by an empty <thumbnails>."""
    return _cut(twb, "windows", "<thumbnails />")


def _old_manifest(twb: str) -> str:
    """Return the workbook as version 18.1 without <ManifestByVersion />.

    So the sort rule applies: the Measure Names sort needs SortTagCleanup in the
    manifest. The entries of the simple-ids stay declared, as a new sheet needs one.

    Returns:
        The workbook text as version 18.1.
    """
    old = twb.replace("version='26.3'", "version='18.1'")
    return _replace_once(
        old,
        "<ManifestByVersion />",
        "<SheetIdentifierTracking /><WindowsPersistSimpleIdentifiers />",
    )


def _no_sheet_2_window(twb: str) -> str:
    """Return the base workbook without the window of "Sheet 2"."""
    start = twb.index("<window class='worksheet' hidden='true' name='Sheet 2'>")
    end = twb.index("</window>", start) + len("</window>")
    return twb[:start] + twb[end:]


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
        "create_worksheet-measure_filter",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "Grid", "measure_filter": ["Amount"]},
        xpath=(
            "//worksheet[@name='Grid']"
            "//column[@name='[:Measure Names]'][@datatype='string']"
        ),
    ),
    Case(
        "create_worksheet-measure_chart",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {
            "worksheet_name": "Chart",
            "cols": ["Region"],
            "mark_type": "Bar",
            "measure_filter": ["Amount", "Profit Ratio"],
        },
        xpath=(
            "//worksheet[@name='Chart']/table"
            "[rows='[federated.sales].[Multiple Values]']"
            "/panes/pane/encodings"
            "/color[@column='[federated.sales].[:Measure Names]']"
        ),
    ),
    Case(
        "create_worksheet-measure_order_18_1",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "Grid", "measure_filter": ["Profit Ratio", "Amount"]},
        xpath=(
            "/workbook[document-format-change-manifest/SortTagCleanup]"
            "//worksheet[@name='Grid']/table/view"
            "/filter[@column='[federated.sales].[:Measure Names]']"
            "/following-sibling::*[1][self::manual-sort]"
            "[@column='[federated.sales].[:Measure Names]']"
            "[dictionary/bucket[1]='\"[federated.sales].[usr:Calculation_1:qk]\"']"
            "[dictionary/bucket[2]='\"[federated.sales].[sum:Amount:qk]\"']"
        ),
        prepare=_old_manifest,
    ),
    Case(
        "create_worksheet-no_worksheets",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"]},
        xpath=(
            "/workbook/worksheets[worksheet[@name='New']]"
            "[following-sibling::*[1][self::windows]]"
        ),
        prepare=_no_worksheets,
    ),
    Case(
        "create_worksheet-no_windows",
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Region"]},
        xpath=(
            "/workbook/windows[window[@name='New']]"
            "[following-sibling::*[1][self::thumbnails]]"
        ),
        prepare=_thumbnails_instead_of_windows,
    ),
    Case(
        "modify_worksheet-rename",
        worksheets_manage.tableau_modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "new_name": "Renamed"},
        xpath=(
            "/workbook[.//worksheet[@name='Renamed']][.//zone[@name='Renamed']]"
            "[.//window[@name='Renamed']][not(.//*[@name='Sheet 1'])]"
        ),
    ),
    Case(
        "duplicate_worksheet",
        worksheets_create.tableau_duplicate_worksheet,
        worksheets_create.DuplicateWorksheetInput,
        {"source_worksheet": "Sheet 1", "new_name": "Copy"},
        xpath=(
            "/workbook/windows/window[@name='Sheet 1']"
            "/following-sibling::*[1][self::window[@name='Copy'][not(@hidden)]]"
            "/simple-id[@uuid!='{8CE90A70-9CAB-44A5-BB0C-41CD427BD326}']"
        ),
    ),
    Case(
        "duplicate_worksheet-no_window",
        worksheets_create.tableau_duplicate_worksheet,
        worksheets_create.DuplicateWorksheetInput,
        {"source_worksheet": "Sheet 2", "new_name": "Copy"},
        xpath=(
            "/workbook/windows/window[@class='worksheet'][@name='Copy']"
            "[cards/edge[@name='left']][simple-id]"
        ),
        prepare=_no_sheet_2_window,
    ),
    Case(
        "remove_worksheet",
        worksheets_manage.tableau_remove_worksheet,
        worksheets_manage.RemoveWorksheetInput,
        {"worksheet_name": "Sheet 2"},
        xpath="/workbook[not(.//*[@name='Sheet 2'])][.//worksheet[@name='Sheet 1']]",
    ),
    Case(
        "modify_shelves-add_rows",
        worksheet_shelves.tableau_modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        {"worksheet_name": "Sheet 1", "add_rows": ["Order Date"]},
        xpath=(
            "//worksheet[@name='Sheet 1']/table"
            "[rows='([federated.sales].[none:Region:nk]"
            " / [federated.sales].[none:Order Date:ok])']"
            "/view/datasource-dependencies/column-instance[@name='[none:Order Date:ok]']"
        ),
    ),
    Case(
        "modify_shelves-add_columns_nested",
        worksheet_shelves.tableau_modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        {"worksheet_name": "Sheet 1", "add_columns": ["Order Date"]},
        xpath=(
            "//worksheet[@name='Sheet 1']/table"
            "[cols='(([federated.sales].[sum:Amount:qk]"
            " / [federated.sales].[none:Region:nk])"
            " / [federated.sales].[none:Order Date:ok])']"
            "/view/datasource-dependencies/column-instance[@name='[none:Order Date:ok]']"
        ),
        setup=(
            (
                worksheet_shelves.tableau_modify_shelves,
                worksheet_shelves.ModifyShelvesInput,
                {"worksheet_name": "Sheet 1", "add_columns": ["Region"]},
            ),
        ),
    ),
    Case(
        "modify_worksheet-show",
        worksheets_manage.tableau_modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 2", "hidden": False},
        xpath="/workbook/windows/window[@class='worksheet'][@name='Sheet 2'][not(@hidden)]",
    ),
    Case(
        "modify_worksheet-hide",
        worksheets_manage.tableau_modify_worksheet,
        worksheets_manage.ModifyWorksheetInput,
        {"worksheet_name": "Sheet 2", "hidden": True},
        xpath=(
            "/workbook/windows/window[@class='worksheet'][@name='Sheet 2']"
            "[@hidden='true']"
        ),
        setup=(
            (
                worksheets_manage.tableau_modify_worksheet,
                worksheets_manage.ModifyWorksheetInput,
                {"worksheet_name": "Sheet 2", "hidden": False},
            ),
        ),
    ),
    Case(
        "modify_shelves-measure_values",
        worksheet_shelves.tableau_modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        {"worksheet_name": "Grid", "measure_values": ["Profit Ratio", "Amount"]},
        xpath=(
            "//worksheet[@name='Grid']/table/view"
            "[count(manual-sort)=1]"
            "/filter[@column='[federated.sales].[:Measure Names]']"
            "[groupfilter/groupfilter[1]"
            "/@member='\"[federated.sales].[usr:Calculation_1:qk]\"']"
            "/following-sibling::*[1][self::manual-sort]"
            "[dictionary/bucket[1]='\"[federated.sales].[usr:Calculation_1:qk]\"']"
            "[dictionary/bucket[2]='\"[federated.sales].[sum:Amount:qk]\"']"
        ),
        setup=(
            (
                worksheets_create.tableau_create_worksheet,
                worksheets_create.CreateWorksheetInput,
                {"worksheet_name": "Grid", "measure_filter": ["Amount"]},
            ),
        ),
    ),
    Case(
        "modify_shelves-new_field",
        worksheet_shelves.tableau_modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        {
            "worksheet_name": "Sheet 1",
            "rows": ["Region", "[federated.sales].[pcto:usr:Calculation_1:qk]"],
        },
        xpath=(
            "//worksheet[@name='Sheet 1']/table/view/datasource-dependencies"
            "[column[@name='[Calculation_1]']]"
            "/column-instance[@name='[pcto:usr:Calculation_1:qk]']"
            "[@column='[Calculation_1]'][@derivation='User']"
        ),
    ),
    Case(
        "modify_shelves-swap",
        worksheet_shelves.tableau_modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        {"worksheet_name": "Sheet 1", "swap": True},
        xpath="//worksheet[@name='Sheet 1']//cols[.='[federated.sales].[none:Region:nk]']",
    ),
]
