"""Schema cases of the tools that add filters and sorts to a worksheet."""

from schema_cases.schema_case import Case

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

CASES = [
    Case(
        "add_worksheet_filter-include_one",
        filters_worksheet.tableau_add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "field_name": "Region", "values": ["East"]},
        xpath=_EAST,
    ),
    Case(
        "add_worksheet_filter-include_two",
        filters_worksheet.tableau_add_worksheet_filter,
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
        filters_worksheet.tableau_add_worksheet_filter,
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
        "add_worksheet_filter-new_field",
        filters_worksheet.tableau_add_worksheet_filter,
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
        "add_relative_date_filter-new_field",
        filters_worksheet.tableau_add_relative_date_filter,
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
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        {"worksheet_name": "Sheet 2", "field_name": "Region", "direction": "ASC"},
        xpath=f"{_SHEET_2_DEPS}/column-instance[@name='[none:Region:nk]']",
    ),
    Case(
        "add_sort-computed_new_fields",
        sorts.tableau_add_sort,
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
]
