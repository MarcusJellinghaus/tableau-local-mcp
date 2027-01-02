"""Schema cases of the tools that add filters and sorts to a worksheet."""

from schema_cases.schema_case import Case, _replace_once

from tableau_local_mcp.tools import filters_worksheet, sorts

# The dependencies of Sheet 2 in BASE_TWB hold Order Date and Amount, not Region
_SHEET_2_DEPS = (
    "//worksheet[@name='Sheet 2']/table/view/datasource-dependencies"
    "[column[@name='[Region]']]"
)

# A string member is written in quotes
_EAST = (
    "//worksheet[@name='Sheet 1']/table/view/filter//groupfilter[@member='\"East\"']"
)

_SHEET_1_VIEW = "//worksheet[@name='Sheet 1']/table/view"

_REGION_SLICE = f"{_SHEET_1_VIEW}/slices[column='[federated.sales].[none:Region:nk]']"

_REGION_ALL = {"worksheet_name": "Sheet 1", "field_name": "Region", "mode": "all"}


def _shelf_sort_in_sheet_1(twb: str) -> str:
    """Insert <single-value-per-nest-shelf-sorts /> before Sheet 1's <aggregation>.

    Returns:
        The workbook text with the shelf sort element.
    """
    sheet_1, sep, rest = twb.partition("<worksheet name='Sheet 2'>")
    sheet_1 = _replace_once(
        sheet_1,
        "<aggregation value='true' />",
        "<single-value-per-nest-shelf-sorts />\n          <aggregation value='true' />",
    )
    return sheet_1 + sep + rest


def _old_manifest(twb: str) -> str:
    """Return the workbook as version 18.1 without <ManifestByVersion />.

    So the sort rule applies: new-format sorts need SortTagCleanup in the manifest.

    Returns:
        The workbook text as version 18.1.
    """
    old = twb.replace("version='26.3'", "version='18.1'")
    return _replace_once(old, "<ManifestByVersion />", "")


_MANIFEST_SORT = "/workbook/document-format-change-manifest/SortTagCleanup"

_REGION_FILTER = (
    filters_worksheet.add_worksheet_filter,
    filters_worksheet.AddWorksheetFilterInput,
    {"worksheet_name": "Sheet 1", "field_name": "Region", "values": ["East"]},
)

_RATIO_FILTER = (
    filters_worksheet.add_worksheet_filter,
    filters_worksheet.AddWorksheetFilterInput,
    {
        "worksheet_name": "Sheet 1",
        "field_name": "Profit Ratio",
        "filter_type": "quantitative",
        "mode": "min",
        "min_value": "0",
    },
)

_REGION_SORT = (
    sorts.add_sort,
    sorts.AddSortInput,
    {"worksheet_name": "Sheet 1", "field_name": "Region", "direction": "DESC"},
)

_AMOUNT_SORT = (
    sorts.add_sort,
    sorts.AddSortInput,
    {
        "worksheet_name": "Sheet 1",
        "field_name": "Region",
        "sort_type": "field",
        "sort_by_field": "Amount",
    },
)

_SHARED_CASES = [
    Case(
        f"add_worksheet_filter-shared_{name}",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 1",
            "shared_worksheet_names": ["Sheet 2"],
            "field_name": "Region",
            **args,
        },
        xpath="//worksheets[count(worksheet/table/view/filter[@filter-group='3'])=2]",
    )
    for name, args in (("values", {"values": ["East"]}), ("all", {"mode": "all"}))
] + [
    Case(
        "add_worksheet_filter-shared_join",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 2",
            "shared_worksheet_names": ["Sheet 1"],
            "field_name": "Region",
        },
        xpath="//worksheets[count(worksheet/table/view/filter[@filter-group='3'])=2]",
        setup=(_REGION_FILTER,),
    )
]

_REMOVE_CASES = [
    Case(
        "remove_worksheet_filter-one_field",
        filters_worksheet.remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "field_name": "Region"},
        xpath=f"{_SHEET_1_VIEW}[count(filter)=1]/filter[contains(@column, 'Calculation_1')]",
        setup=(_REGION_FILTER, _RATIO_FILTER),
    ),
    Case(
        "remove_worksheet_filter-all",
        filters_worksheet.remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "remove_all": True},
        xpath=f"{_SHEET_1_VIEW}[not(filter)]",
        setup=(_REGION_FILTER, _RATIO_FILTER),
    ),
    Case(
        "remove_worksheet_filter-filter_box",
        filters_worksheet.remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "field_name": "Region"},
        xpath=f"{_SHEET_1_VIEW}[not(slices)][not(filter)]",
        setup=(
            (
                filters_worksheet.add_worksheet_filter,
                filters_worksheet.AddWorksheetFilterInput,
                _REGION_ALL,
            ),
        ),
    ),
    Case(
        "remove_sort-one_field",
        sorts.remove_sort,
        sorts.RemoveSortInput,
        {"worksheet_name": "Sheet 1", "field_name": "Region"},
        xpath=f"{_SHEET_1_VIEW}[not(*[@column='[federated.sales].[none:Region:nk]'])]",
        setup=(_REGION_SORT,),
    ),
    Case(
        "remove_sort-all",
        sorts.remove_sort,
        sorts.RemoveSortInput,
        {"worksheet_name": "Sheet 1", "remove_all": True},
        xpath=f"{_SHEET_1_VIEW}[not(*[contains(local-name(), 'sort')])]",
        setup=(_AMOUNT_SORT,),
    ),
]

CASES = [
    Case(
        "add_worksheet_filter-include_one",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "field_name": "Region", "values": ["East"]},
        xpath=_EAST,
    ),
    Case(
        "add_worksheet_filter-include_two",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Region",
            "values": ["East", "West"],
        },
        xpath=_EAST,
    ),
    Case(
        "add_worksheet_filter-exclude",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Region",
            "mode": "exclude",
            "values": ["East"],
        },
        xpath=_EAST,
    ),
    Case(
        "add_worksheet_filter-all",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        _REGION_ALL,
        xpath=_REGION_SLICE,
    ),
    Case(
        "add_worksheet_filter-all_after_shelf_sort",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        _REGION_ALL,
        xpath=_REGION_SLICE,
        prepare=_shelf_sort_in_sheet_1,
    ),
    Case(
        "add_worksheet_filter-new_field",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Profit Ratio",
            "filter_type": "quantitative",
            "mode": "range",
            "min_value": "0",
            "max_value": "1",
        },
        xpath=(
            "//worksheet[@name='Sheet 1']/table/view[filter]/datasource-dependencies"
            "[column[@name='[Calculation_1]']]"
            "/column-instance[@name='[usr:Calculation_1:qk]']"
        ),
    ),
    Case(
        "add_worksheet_filter-single_rows",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Amount",
            "filter_type": "quantitative",
            "mode": "min",
            "min_value": "500",
            "apply_to": "rows",
        },
        xpath=(
            "//worksheet[@name='Sheet 1']/table/view"
            "[filter[@column='[federated.sales].[none:Amount:qk]']]/datasource-dependencies"
            "/column-instance[@name='[none:Amount:qk]'][@derivation='None']"
        ),
    ),
    Case(
        "add_relative_date_filter-new_field",
        filters_worksheet.add_relative_date_filter,
        filters_worksheet.AddRelativeDateFilterInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Order Date",
            "period_type": "months",
            "range_type": "last",
            "range_n": 3,
        },
        xpath=(
            "//worksheet[@name='Sheet 1']/table/view[filter]/datasource-dependencies"
            "[column[@name='[Order Date]']]"
            "/column-instance[@name='[none:Order Date:qk]'][@type='quantitative']"
        ),
    ),
    Case(
        "add_sort-natural_new_field",
        sorts.add_sort,
        sorts.AddSortInput,
        {"worksheet_name": "Sheet 2", "field_name": "Region", "direction": "ASC"},
        xpath=f"{_SHEET_2_DEPS}/column-instance[@name='[none:Region:nk]']",
    ),
    Case(
        "add_sort-computed_new_fields",
        sorts.add_sort,
        sorts.AddSortInput,
        {
            "worksheet_name": "Sheet 2",
            "field_name": "Region",
            "sort_type": "field",
            "sort_by_field": "Amount",
            "sort_aggregation": "avg",
        },
        xpath=(
            f"{_SHEET_2_DEPS}[column-instance[@name='[none:Region:nk]']]"
            "/column-instance[@name='[avg:Amount:qk]'][@derivation='Avg']"
        ),
    ),
    Case(
        "add_sort-natural_18_1",
        sorts.add_sort,
        sorts.AddSortInput,
        _REGION_SORT[2],
        xpath=_MANIFEST_SORT,
        prepare=_old_manifest,
    ),
    Case(
        "add_sort-computed_18_1",
        sorts.add_sort,
        sorts.AddSortInput,
        _AMOUNT_SORT[2],
        xpath=_MANIFEST_SORT,
        prepare=_old_manifest,
    ),
    *_REMOVE_CASES,
    *_SHARED_CASES,
]
