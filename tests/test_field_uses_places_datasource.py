"""One field in each place of a datasource, found by the field use search."""

from collections.abc import Callable
from pathlib import Path

import pytest
from field_uses_place_case import _check_place, _Place
from schema_cases.schema_case import _replace_once

_SALES = "federated.sales"
_PARAMETERS = "Parameters"
_AMOUNT = (_SALES, "[Amount]")
_REGION = (_SALES, "[Region]")
_THRESHOLD = (_PARAMETERS, "[Parameter 1]")

# Anchors in the Sales datasource of BASE_TWB
_SALES_OPEN = (
    "<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>"
)
_SALES_END = "    </datasource>\n  </datasources>"
_PARAMETERS_END = "    </datasource>\n    <datasource caption='Sales'"


def _in_sales(xml: str) -> Callable[[str], str]:
    """Return an edit that adds elements at the end of the Sales datasource."""
    return lambda text: _replace_once(text, _SALES_END, xml + _SALES_END)


def _in_parameters(xml: str) -> Callable[[str], str]:
    """Return an edit that adds elements at the end of the Parameters datasource."""
    return lambda text: _replace_once(text, _PARAMETERS_END, xml + _PARAMETERS_END)


def _first_in_sales(xml: str) -> Callable[[str], str]:
    """Return an edit that adds elements at the start of the Sales datasource."""
    return lambda text: _replace_once(text, _SALES_OPEN, _SALES_OPEN + xml)


def _unchanged(text: str) -> str:
    return text


def _on_sales(place: str, *, use: str = "use") -> tuple[str, str, str, str]:
    return use, "datasource", "Sales", place


def _bin(size: str) -> str:
    return (
        "<column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' "
        "role='dimension' type='ordinal'><calculation class='bin' decimals='0' "
        f"formula='[Amount]' peg='0' {size} /></column>"
    )


_REGION_FILTER = (
    "<filter class='categorical' column='[Region]'>"
    "<groupfilter function='member' level='[Region]' member='&quot;East&quot;' />"
    "</filter>"
)

_DEFAULT_SORT = (
    "<default-sorts><computed-sort column='[Region]' direction='DESC' "
    "using='[Amount]' /></default-sorts>"
)

DATASOURCE_PLACES: list[_Place] = [
    _Place(
        "calculated_field",
        _unchanged,
        _AMOUNT,
        ("use", "formula", "Profit Ratio", "formula"),
    ),
    _Place(
        "bin",
        _in_sales(_bin("size='10'")),
        _AMOUNT,
        ("use", "bin", "Amount (bin)", "bin"),
    ),
    _Place(
        "bin_size_parameter",
        _in_sales(_bin("size-parameter='[Parameters].[Parameter 1]'")),
        _THRESHOLD,
        ("use", "bin", "Amount (bin)", "bin"),
    ),
    _Place(
        "group",
        _in_sales(
            "<column caption='Region (group)' datatype='string' "
            "name='[Region (group)]' role='dimension' type='nominal'>"
            "<calculation class='categorical-bin' column='[Region]' new-bin='true'>"
            "<bin value='&quot;East&quot;'><value>&quot;East&quot;</value></bin>"
            "</calculation></column>"
        ),
        _REGION,
        ("use", "group", "Region (group)", "group"),
    ),
    _Place(
        "set",
        _in_sales(
            "<group caption='Region Set' name='[Region Set]' name-style='unqualified' "
            "user:ui-builder='filter-group'><groupfilter function='member' "
            "level='[Region]' member='&quot;East&quot;' /></group>"
        ),
        _REGION,
        ("use", "set", "Region Set", "set definition"),
    ),
    _Place(
        "datasource_filter", _in_sales(_REGION_FILTER), _REGION, _on_sales("filter")
    ),
    _Place(
        "extract_filter",
        _in_sales(
            "<extract count='-1' enabled='true' object-id='' units='records'>"
            "<connection class='hyper' dbname='Data/Extracts/sales.hyper' />"
            f"{_REGION_FILTER}</extract>"
        ),
        _REGION,
        _on_sales("extract filter"),
    ),
    _Place(
        "relationship",
        _in_sales(
            "<object-graph><relationships><relationship>"
            "<expression op='='><expression op='[Region]' />"
            "<expression op='[Region (Targets)]' /></expression>"
            "<first-end-point object-id='Orders_1' />"
            "<second-end-point object-id='Targets_2' />"
            "</relationship></relationships></object-graph>"
        ),
        _REGION,
        _on_sales("relationship"),
    ),
    _Place(
        "default_sort",
        _in_sales(_DEFAULT_SORT),
        _REGION,
        _on_sales("default sort", use="describes"),
    ),
    _Place(
        "default_sort_using",
        _in_sales(_DEFAULT_SORT),
        _AMOUNT,
        _on_sales("default sort"),
    ),
    _Place(
        "default_colours",
        _in_sales(
            "<style><style-rule element='mark'><encoding attr='color' "
            "field='[none:Region:nk]' type='palette'><map to='#4e79a7'>"
            "<bucket>&quot;East&quot;</bucket></map></encoding></style-rule></style>"
        ),
        _REGION,
        _on_sales("default colours", use="describes"),
    ),
    _Place(
        "parameter_bound_to_field",
        _in_parameters(
            "<column caption='Region Pick' datatype='string' name='[Parameter 2]' "
            "param-domain-type='list' role='measure' "
            "source-field='[federated.sales].[Region]' type='nominal' "
            "value='&quot;East&quot;'><calculation class='tableau' "
            "formula='&quot;East&quot;' /><members>"
            "<member value='&quot;East&quot;' /></members></column>"
        ),
        _REGION,
        ("use", "parameter", "Region Pick", "parameter values"),
    ),
    _Place(
        "hierarchy",
        _in_sales(
            "<drill-paths><drill-path name='Geo'><field>[Region]</field>"
            "</drill-path></drill-paths>"
        ),
        _REGION,
        ("organised in", "hierarchy", "Geo", "hierarchy"),
    ),
    _Place(
        "folder",
        _in_sales(
            "<folders-common><folder name='Money'>"
            "<folder-item name='[Amount]' type='field' /></folder></folders-common>"
        ),
        _AMOUNT,
        ("organised in", "folder", "Money", "folder"),
    ),
    _Place(
        "custom_sql_parameter",
        _first_in_sales(
            "<connection class='federated'>"
            "<relation name='Custom SQL Query' type='text'>SELECT * FROM "
            "[dbo].[Orders] WHERE [Region] = &lt;[Parameters].[Parameter 1]&gt;"
            "</relation></connection>"
        ),
        _THRESHOLD,
        _on_sales("custom SQL"),
    ),
    _Place(
        "datasource_action",
        _in_sales(
            "<actions><action caption='Search' "
            "expression='https://example.com/?q=&lt;[Region]&gt;' name='[Action1]' />"
            "</actions>"
        ),
        _REGION,
        ("use", "action", "Search", "other: action"),
    ),
]


@pytest.mark.parametrize("case", DATASOURCE_PLACES, ids=lambda c: c.id)
def test_datasource_place_is_found(
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
    case: _Place,
) -> None:
    _check_place(write_twb, schema_errors, case)
