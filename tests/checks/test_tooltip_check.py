"""The check for a dimension on Tooltip without aggregation, which empties the sheet."""

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB, _replace_once

from tableau_local_mcp.checks.report import line
from tableau_local_mcp.checks.run import check_root

DS = "federated.sales"
_SHEET_2 = "<worksheet name='Sheet 2'>"
_COLOR = f"<color column='[{DS}].[none:Region:nk]' />"
_DEPS_END = "</datasource-dependencies>"

_INSTANCES = {
    "attr": "<column-instance column='[Region]' derivation='Attribute'"
    " name='[attr:Region:nk]' pivot='key' type='nominal' />",
    "measure": "<column-instance column='[Amount]' derivation='None'"
    " name='[none:Amount:qk]' pivot='key' type='quantitative' />",
    "group": "<column caption='Region (group)' datatype='string'"
    " name='[Region (group)]' role='dimension' type='nominal'>"
    "<calculation class='categorical-bin' column='[Region]' new-bin='true' />"
    "</column>"
    "<column-instance column='[Region (group)]' derivation='None'"
    " name='[none:Region (group):nk]' pivot='key' type='nominal' />",
}


def _sheet_1(tooltip: str, instance: str = "", aggregation: str = "true") -> str:
    """Return BASE_TWB with a tooltip in Sheet 1's pane.

    Args:
        tooltip: The instance name on Tooltip, e.g. "none:Region:nk".
        instance: A key of _INSTANCES to add to Sheet 1's dependencies; "" for none.
        aggregation: The value of Sheet 1's <aggregation>.
    """
    sheet_1, sep, rest = BASE_TWB.partition(_SHEET_2)
    tip = f"<tooltip column='[{DS}].[{tooltip}]' />"
    sheet_1 = _replace_once(sheet_1, _COLOR, _COLOR + tip)
    if instance:
        sheet_1 = _replace_once(sheet_1, _DEPS_END, _INSTANCES[instance] + _DEPS_END)
    sheet_1 = _replace_once(
        sheet_1,
        "<aggregation value='true' />",
        f"<aggregation value='{aggregation}' />",
    )
    return sheet_1 + sep + rest


def _tooltip_findings(text: str) -> list[str]:
    root = etree.fromstring(text.encode("utf-8"))
    return [line(f) for f in check_root(root) if f.kind == "tooltip-dimension"]


def test_dimension_on_tooltip_is_reported() -> None:
    assert _tooltip_findings(_sheet_1("none:Region:nk")) == [
        "worksheet 'Sheet 1': dimension [none:Region:nk] is on Tooltip without"
        " aggregation → tableau_add_encoding with encoding_type='tooltip' on the"
        " same field"
    ]


def test_ordinal_date_on_tooltip_is_reported() -> None:
    text = _replace_once(
        BASE_TWB,
        "<encodings />",
        f"<encodings><tooltip column='[{DS}].[none:Order Date:ok]' /></encodings>",
    )
    found = _tooltip_findings(text)
    assert [f.split(" → ")[0] for f in found] == [
        "worksheet 'Sheet 2': dimension [none:Order Date:ok] is on Tooltip without"
        " aggregation"
    ]


@pytest.mark.parametrize(
    ("tooltip", "instance"),
    [
        ("attr:Region:nk", "attr"),
        ("none:Amount:qk", "measure"),
        ("none:Region (group):nk", "group"),
        ("sum:Amount:qk", ""),
    ],
)
def test_aggregated_fields_measures_and_groups_are_not_reported(
    tooltip: str, instance: str
) -> None:
    assert _tooltip_findings(_sheet_1(tooltip, instance)) == []


@pytest.mark.parametrize("value", ["false", "0"])
def test_sheet_with_aggregation_off_is_reported(value: str) -> None:
    assert _tooltip_findings(_sheet_1("none:Region:nk", aggregation=value)) == [
        "worksheet 'Sheet 1': dimension [none:Region:nk] is on Tooltip without"
        " aggregation → tableau_add_encoding with encoding_type='tooltip' on the"
        " same field"
    ]


def test_base_workbook_has_no_finding() -> None:
    assert _tooltip_findings(BASE_TWB) == []
