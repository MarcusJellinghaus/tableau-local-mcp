"""The member values of a categorical worksheet filter and the Measure Names filter."""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.filter_xml import (
    _categorical_filter,
    _measure_names_filter,
    _member,
    _shown_measures,
)

_SET = etree.Element("group", {"caption": "Big", "name": "[Big]"})
_STRING = etree.Element("column", {"datatype": "string", "name": "[Region]"})
_NUMBER = etree.Element("column", {"datatype": "integer", "name": "[Store]"})


@pytest.mark.parametrize(
    ("value", "member"),
    [
        ("In", "true"),
        ("in", "true"),
        ("IN", "true"),
        ("Out", "false"),
        ("out", "false"),
    ],
)
def test_set_member_in_and_out_become_true_and_false(value: str, member: str) -> None:
    assert _member(value, _SET) == member


@pytest.mark.parametrize("value", ["East", "true", '"In"', ""])
def test_set_member_other_than_in_or_out_is_refused(value: str) -> None:
    with pytest.raises(ToolFailure) as info:
        _member(value, _SET)
    assert str(info.value) == (
        "A set filter takes 'In' or 'Out'. "
        "To change the members, use tableau_modify_set."
    )


def test_string_member_is_quoted_once() -> None:
    assert _member("East", _STRING) == '"East"'
    assert _member('"East"', _STRING) == '"East"'


def test_number_member_stays_as_given() -> None:
    assert _member("7", _NUMBER) == "7"


def test_set_filter_keeps_the_in_members() -> None:
    filt = _categorical_filter(
        ["In"], "include", "[ds].[io:Big:nk]", "[io:Big:nk]", _SET
    )
    member = filt.find("groupfilter")
    assert member is not None
    assert member.get("function") == "member"
    assert member.get("level") == "[io:Big:nk]"
    assert member.get("member") == "true"


_MN = "[ds].[:Measure Names]"


def _view(filter_xml: str, sort_xml: str = "") -> etree._Element:
    """A worksheet <view> with a Region filter, the given filter and sort."""
    return etree.fromstring(
        "<view>"
        "<filter class='categorical' column='[ds].[none:Region:nk]'>"
        "<groupfilter function='member' level='[none:Region:nk]' member='\"East\"'/>"
        "</filter>"
        f"{filter_xml}{sort_xml}"
        "</view>"
    )


def _union(*refs: str) -> str:
    members = "".join(
        f"<groupfilter function='member' level='[:Measure Names]' member='\"{r}\"'/>"
        for r in refs
    )
    return (
        f"<filter class='categorical' column='{_MN}'>"
        f"<groupfilter function='union'>{members}</groupfilter></filter>"
    )


def _sort(*refs: str) -> str:
    buckets = "".join(f'<bucket>"{r}"</bucket>' for r in refs)
    return (
        f"<manual-sort column='{_MN}' direction='ASC'>"
        f"<dictionary>{buckets}</dictionary></manual-sort>"
    )


def _name(ref: str) -> str:
    """The readable name: the field name of a ref like [ds].[sum:Amount:qk]."""
    return ref.split(":")[1]


_SALES = "[ds].[sum:Sales:qk]"
_PROFIT = "[ds].[sum:Profit:qk]"
_AMOUNT = "[ds].[sum:Amount:qk]"
_COUNT = "[ds].[sum:count:qk]"


def test_measure_names_filter_is_found_among_other_filters() -> None:
    view = _view(_union(_SALES))
    filt = _measure_names_filter(view)
    assert filt is not None
    assert filt.get("column") == _MN


def test_measure_names_filter_is_none_without_one() -> None:
    assert _measure_names_filter(_view("")) is None


def test_measure_names_filter_is_none_without_a_view() -> None:
    assert _measure_names_filter(None) is None


def test_shown_measures_follow_the_sort_then_the_rest_alphabetically() -> None:
    view = _view(_union(_SALES, _PROFIT, _AMOUNT, _COUNT), _sort(_PROFIT))
    filt = _measure_names_filter(view)
    assert filt is not None
    assert _shown_measures(view, filt, _name) == [_PROFIT, _AMOUNT, _COUNT, _SALES]


def test_shown_measures_of_one_member_groupfilter() -> None:
    view = _view(
        f"<filter class='categorical' column='{_MN}'>"
        f"<groupfilter function='member' level='[:Measure Names]'"
        f" member='\"{_SALES}\"'/></filter>"
    )
    filt = _measure_names_filter(view)
    assert filt is not None
    assert _shown_measures(view, filt, _name) == [_SALES]


def test_shown_measures_are_none_for_all() -> None:
    view = _view(
        f"<filter class='categorical' column='{_MN}'>"
        "<groupfilter function='level-members' level='[:Measure Names]'/></filter>"
    )
    filt = _measure_names_filter(view)
    assert filt is not None
    assert _shown_measures(view, filt, _name) is None


def test_shown_measures_are_none_for_all_except() -> None:
    view = _view(
        f"<filter class='categorical' column='{_MN}'>"
        "<groupfilter function='except'>"
        "<groupfilter function='level-members' level='[:Measure Names]'/>"
        f"<groupfilter function='member' level='[:Measure Names]'"
        f" member='\"{_SALES}\"'/>"
        "</groupfilter></filter>"
    )
    filt = _measure_names_filter(view)
    assert filt is not None
    assert _shown_measures(view, filt, _name) is None
