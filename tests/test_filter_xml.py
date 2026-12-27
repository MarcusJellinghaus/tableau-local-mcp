"""The member values of a categorical worksheet filter."""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.filter_xml import _categorical_filter, _member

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
