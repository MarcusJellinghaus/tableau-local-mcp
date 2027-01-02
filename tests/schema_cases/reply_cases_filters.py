"""Reply cases of the worksheet filter, datasource filter and sort tools."""

import re
from typing import Any

from schema_cases.reply_cases_worksheets import _with_targets
from schema_cases.schema_case import Call, ReplyCase

from tableau_local_mcp.tools import (
    dashboard_items,
    filters_data_source,
    filters_worksheet,
    sorts,
)

_REGION_FILTER: dict[str, Any] = {
    "worksheet_name": "Sheet 1",
    "field_name": "Region",
    "values": ["East"],
}

_REGION_FILTER_CALL: Call = (
    filters_worksheet.add_worksheet_filter,
    filters_worksheet.AddWorksheetFilterInput,
    _REGION_FILTER,
)

_AMOUNT_FILTER_CALL: Call = (
    filters_worksheet.add_worksheet_filter,
    filters_worksheet.AddWorksheetFilterInput,
    {
        "worksheet_name": "Sheet 1",
        "field_name": "Amount",
        "filter_type": "quantitative",
        "mode": "min",
        "min_value": "0",
    },
)

_LAST_3_MONTHS: dict[str, Any] = {
    "worksheet_name": "Sheet 1",
    "field_name": "Order Date",
    "period_type": "months",
    "range_type": "last",
    "range_n": 3,
}

_ORDER_DATE_ALL: dict[str, Any] = {
    "worksheet_name": "Sheet 1",
    "field_name": "Order Date",
    "mode": "all",
}

_ORDER_DATE_CARD_CALL: Call = (
    dashboard_items.add_dashboard_item,
    dashboard_items.AddDashboardItemInput,
    {
        "dashboard_name": "Dash",
        "item_type": "filter",
        "worksheet_name": "Sheet 1",
        "field_name": "Order Date",
    },
)

_DATASOURCE_FILTER: dict[str, Any] = {
    "field_name": "Region",
    "include_values": ["East"],
}

_REGION_SORT: dict[str, Any] = {"worksheet_name": "Sheet 1", "field_name": "Region"}

_REGION_SORT_CALL: Call = (sorts.add_sort, sorts.AddSortInput, _REGION_SORT)


_SHARED_REGION = (
    "<filter class='categorical' column='[federated.sales].[none:Region:nk]'"
    " filter-group='2'><groupfilter function='level-members'"
    " level='[none:Region:nk]' user:ui-enumeration='all'"
    " user:ui-marker='enumerate' /></filter>"
)

_AGGREGATION = "<aggregation value='true' />"


def _shared_region(twb: str) -> str:
    """Return the workbook text with one Region filter in group 2 on each sheet."""
    assert twb.count(_AGGREGATION) == 2, "expected one <aggregation> per sheet"
    return twb.replace(_AGGREGATION, _SHARED_REGION + _AGGREGATION)


def _remove_filter_of_short_field(reply: str) -> Call:
    """Return a call that removes the filter of the short field the reply names."""
    match = re.search(r"\bfilter (\w+:[^:\s]+:\w+) on\b", reply)
    assert match, reply
    return (
        filters_worksheet.remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "field_name": match[1]},
    )


REPLY_CASES_FILTERS = [
    ReplyCase(
        "add_worksheet_filter-added_short_field",
        *_REGION_FILTER_CALL,
        expect=("Added filter none:Region:nk on 'Sheet 1'.",),
        absent=("federated", "East", "saved"),
        then=_remove_filter_of_short_field,
    ),
    ReplyCase(
        "add_worksheet_filter-replaced",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {**_REGION_FILTER, "values": ["West"]},
        setup=(_REGION_FILTER_CALL,),
        expect=("Replaced filter none:Region:nk on 'Sheet 1'.",),
    ),
    ReplyCase(
        "add_worksheet_filter-single_rows_reply",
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
        expect=("Added filter none:Amount:qk on 'Sheet 1'. It filters single rows.",),
        absent=("stays",),
    ),
    ReplyCase(
        "add_worksheet_filter-replaced_shared",
        *_REGION_FILTER_CALL,
        prepare=_shared_region,
        expect=(
            "Replaced filter none:Region:nk on 'Sheet 1'. No longer shared; the old"
            " filter stays on 'Sheet 2'.",
        ),
    ),
    ReplyCase(
        "add_worksheet_filter-shared_new",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {**_REGION_FILTER, "shared_worksheet_names": ["Sheet 2"]},
        setup=(_REGION_FILTER_CALL,),
        expect=(
            "Shared filter none:Region:nk: added on 'Sheet 2'; replaced on 'Sheet 1'.",
        ),
        absent=("federated", "East"),
    ),
    ReplyCase(
        "add_worksheet_filter-shared_copied",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        {
            "worksheet_name": "Sheet 2",
            "shared_worksheet_names": ["Sheet 1"],
            "field_name": "Region",
        },
        setup=(_REGION_FILTER_CALL,),
        expect=(
            "Shared filter none:Region:nk: added on 'Sheet 2'; replaced on 'Sheet 1'."
            " Copied from 'Sheet 1'.",
        ),
        absent=("federated", "East"),
    ),
    ReplyCase(
        "remove_worksheet_filter-count",
        filters_worksheet.remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "remove_all": True},
        setup=(_REGION_FILTER_CALL, _AMOUNT_FILTER_CALL),
        expect=("Removed 2 filters from 'Sheet 1'.",),
    ),
    ReplyCase(
        "remove_worksheet_filter-shared",
        filters_worksheet.remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "field_name": "Region"},
        prepare=_shared_region,
        expect=(
            "Removed 1 filter from 'Sheet 1'. The shared filter stays on 'Sheet 2'.",
        ),
    ),
    ReplyCase(
        "remove_worksheet_filter-dashboard_zone",
        filters_worksheet.remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        {"worksheet_name": "Sheet 1", "field_name": "Region"},
        setup=(
            _REGION_FILTER_CALL,
            (
                dashboard_items.add_dashboard_item,
                dashboard_items.AddDashboardItemInput,
                {
                    "dashboard_name": "Dash",
                    "item_type": "filter",
                    "worksheet_name": "Sheet 1",
                    "field_name": "Region",
                },
            ),
        ),
        expect=(
            "Removed 1 filter from 'Sheet 1'."
            " Also removed: filter card from dashboard 'Dash'.",
        ),
    ),
    ReplyCase(
        "add_relative_date_filter-added",
        filters_worksheet.add_relative_date_filter,
        filters_worksheet.AddRelativeDateFilterInput,
        _LAST_3_MONTHS,
        expect=("Added relative date filter of 'Order Date' on 'Sheet 1'.",),
        absent=("months", "Datasource:", "saved"),
    ),
    ReplyCase(
        "add_relative_date_filter-replaced",
        filters_worksheet.add_relative_date_filter,
        filters_worksheet.AddRelativeDateFilterInput,
        {**_LAST_3_MONTHS, "range_n": 6},
        setup=(
            (
                filters_worksheet.add_relative_date_filter,
                filters_worksheet.AddRelativeDateFilterInput,
                _LAST_3_MONTHS,
            ),
        ),
        expect=("Replaced relative date filter of 'Order Date' on 'Sheet 1'.",),
    ),
    ReplyCase(
        "add_relative_date_filter-replaced_zone",
        filters_worksheet.add_relative_date_filter,
        filters_worksheet.AddRelativeDateFilterInput,
        _LAST_3_MONTHS,
        setup=(
            (
                filters_worksheet.add_worksheet_filter,
                filters_worksheet.AddWorksheetFilterInput,
                _ORDER_DATE_ALL,
            ),
            _ORDER_DATE_CARD_CALL,
        ),
        expect=(
            "Replaced relative date filter of 'Order Date' on 'Sheet 1'."
            " Also removed: filter card from dashboard 'Dash'.",
        ),
    ),
    ReplyCase(
        "add_worksheet_filter-replaced_zone",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        _ORDER_DATE_ALL,
        setup=(
            (
                filters_worksheet.add_relative_date_filter,
                filters_worksheet.AddRelativeDateFilterInput,
                _LAST_3_MONTHS,
            ),
            _ORDER_DATE_CARD_CALL,
        ),
        expect=("Also removed: filter card from dashboard 'Dash'.",),
    ),
    ReplyCase(
        "add_relative_date_filter-datasource_note",
        filters_worksheet.add_relative_date_filter,
        filters_worksheet.AddRelativeDateFilterInput,
        _LAST_3_MONTHS,
        prepare=_with_targets,
        expect=(
            "Added relative date filter of 'Order Date' on 'Sheet 1'."
            " Datasource: 'Sales'.",
        ),
    ),
    ReplyCase(
        "add_data_source_filter-all_worksheets",
        filters_data_source.add_data_source_filter,
        filters_data_source.AddDataSourceFilterInput,
        _DATASOURCE_FILTER,
        expect=(
            "Added datasource filter on 'Region'; applies to all worksheets of"
            " 'Sales'.",
        ),
        absent=("East", "saved"),
    ),
    ReplyCase(
        "add_data_source_filter-replaced",
        filters_data_source.add_data_source_filter,
        filters_data_source.AddDataSourceFilterInput,
        {**_DATASOURCE_FILTER, "include_values": ["West"]},
        setup=(
            (
                filters_data_source.add_data_source_filter,
                filters_data_source.AddDataSourceFilterInput,
                _DATASOURCE_FILTER,
            ),
        ),
        expect=(
            "Replaced datasource filter on 'Region'; applies to all worksheets of"
            " 'Sales'.",
        ),
    ),
    ReplyCase(
        "remove_data_source_filter-count",
        filters_data_source.remove_data_source_filter,
        filters_data_source.RemoveDataSourceFilterInput,
        {"remove_all": True},
        setup=(
            (
                filters_data_source.add_data_source_filter,
                filters_data_source.AddDataSourceFilterInput,
                _DATASOURCE_FILTER,
            ),
        ),
        expect=("Removed 1 datasource filter from 'Sales'.",),
    ),
    ReplyCase(
        "add_sort-added",
        *_REGION_SORT_CALL,
        expect=("Added sort of 'Region' on 'Sheet 1'.",),
        absent=("DESC", "natural", "Datasource:", "saved"),
    ),
    ReplyCase(
        "add_sort-replaced",
        sorts.add_sort,
        sorts.AddSortInput,
        {**_REGION_SORT, "direction": "ASC"},
        setup=(_REGION_SORT_CALL,),
        expect=("Replaced sort of 'Region' on 'Sheet 1'.",),
    ),
    ReplyCase(
        "add_sort-datasource_note",
        *_REGION_SORT_CALL,
        prepare=_with_targets,
        expect=("Added sort of 'Region' on 'Sheet 1'. Datasource: 'Sales'.",),
    ),
    ReplyCase(
        "add_sort-datasource_given",
        sorts.add_sort,
        sorts.AddSortInput,
        {**_REGION_SORT, "data_source_name": "Sales"},
        prepare=_with_targets,
        expect=("Added sort of 'Region' on 'Sheet 1'.",),
        absent=("Datasource:",),
    ),
    ReplyCase(
        "remove_sort-count",
        sorts.remove_sort,
        sorts.RemoveSortInput,
        {"worksheet_name": "Sheet 1", "remove_all": True},
        setup=(_REGION_SORT_CALL,),
        expect=("Removed 1 sort from 'Sheet 1'.",),
    ),
]
