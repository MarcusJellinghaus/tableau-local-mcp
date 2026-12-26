"""tableau_add_set and tableau_list_sets: argument checks and the Top N form."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import set_xml, state
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import sets
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]

_TOP_5 = {"set_name": "Top", "field_name": "Region", "top_n": 5}
_MEMBERS = {"set_name": "S", "field_name": "Region", "members": ["East"]}

_USER_NS = "xmlns:user='http://www.tableausoftware.com/xml/user'"
_STORE = (
    "<column caption='Store' datatype='integer' name='[Store]' role='dimension' "
    "type='ordinal' />"
)
_SALES_END = "    </datasource>\n  </datasources>"


def _with_sales(xml: str) -> str:
    """Return BASE_TWB with ``xml`` appended to the Sales datasource."""
    assert BASE_TWB.count(_SALES_END) == 1
    return BASE_TWB.replace(_SALES_END, f"      {xml}\n{_SALES_END}")


def _set_group(caption: str, body: str) -> str:
    """Return a set group on the Sales datasource with the given groupfilters."""
    return (
        f"<group caption='{caption}' name='[{caption}]' name-style='unqualified' "
        f"user:ui-builder='filter-group'>{body}</group>"
    )


def _union(*members: str) -> str:
    """Return a union of member groupfilters on [Region] with the raw keys given."""
    kids = "".join(
        f"<groupfilter function='member' level='[Region]' member='{m}' />"
        for m in members
    )
    return f"<groupfilter function='union' user:ui-marker='filter-group'>{kids}</groupfilter>"


def _members_of(path: Path, caption: str) -> list[str | None]:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    found = root.findall(
        f".//group[@caption='{caption}']/groupfilter[@function='union']"
        "/groupfilter[@function='member']"
    )
    return [m.get("member") for m in found]


def _list(run_tool: RunTool, path: Path) -> str:
    return run_tool(
        sets.tableau_list_sets,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
    )


@pytest.mark.parametrize(
    ("args", "error"),
    [
        (
            {**_TOP_5, "top_by_field": "Amount", "top_direction": "up"},
            "Error: top_direction must be 'top' or 'bottom'",
        ),
        (
            {**_TOP_5, "field_name": "Nope", "top_by_field": "Amount"},
            "Error: Field 'Nope' not found in datasource",
        ),
        (
            {**_TOP_5, "top_by_field": "Nope"},
            "Error: Field 'Nope' not found in datasource",
        ),
        (
            {"set_name": "S", "field_name": "Nope", "members": ["East"]},
            "Error: Field 'Nope' not found in datasource",
        ),
        (
            {**_MEMBERS, "top_n": 5, "top_by_field": "Amount"},
            "Error: members, top_n and top_by_field can't be combined; give only one kind.",
        ),
        (
            {**_MEMBERS, "top_n": 5},
            "Error: members and top_n can't be combined",
        ),
        (
            {**_MEMBERS, "top_by_field": "Amount"},
            "Error: members and top_by_field can't be combined",
        ),
        (
            {**_MEMBERS, "top_direction": "bottom"},
            "Error: members and top_direction can't be combined",
        ),
        (
            {**_MEMBERS, "top_n": 5, "top_by_field": "Nope"},
            "Error: members, top_n and top_by_field can't be combined",
        ),
        (
            {**_MEMBERS, "top_direction": "up"},
            "Error: top_direction must be 'top' or 'bottom'",
        ),
        (
            {**_TOP_5, "set_name": "S", "top_by_field": "Amount", "top_direction": ""},
            "Error: top_direction must be 'top' or 'bottom'",
        ),
    ],
    ids=[
        "direction",
        "unknown_field",
        "unknown_by_field",
        "unknown_member_field",
        "members_with_top_n_and_by_field",
        "members_with_top_n",
        "members_with_by_field",
        "members_with_bottom",
        "members_with_unknown_by_field",
        "members_with_bad_direction",
        "top_n_with_empty_direction",
    ],
)
def test_bad_argument_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    args: dict[str, Any],
    error: str,
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    reply = run_tool(sets.tableau_add_set, sets.AddSetInput, filepath=str(path), **args)

    assert reply.startswith(error), reply
    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


@pytest.mark.parametrize(
    "extra",
    [{"top_direction": "top"}, {"top_direction": ""}, {"top_by_field": ""}],
    ids=["direction_top", "direction_empty", "empty_by_field"],
)
def test_members_with_unset_top_n_inputs_write_a_manual_set(
    write_twb: Callable[[str], Path], run_tool: RunTool, extra: dict[str, Any]
) -> None:
    path = write_twb(BASE_TWB)

    reply = run_tool(
        sets.tableau_add_set,
        sets.AddSetInput,
        filepath=str(path),
        **_MEMBERS,
        **extra,
    )

    assert not reply.startswith("Error"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    members = root.findall(
        ".//group[@caption='S']/groupfilter[@function='union']"
        "/groupfilter[@function='member']"
    )
    assert [m.get("member") for m in members] == ['"East"']


def test_list_sets_shows_field_and_ranking_of_top_n(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        sets.tableau_add_set,
        sets.AddSetInput,
        filepath=str(path),
        top_by_field="amount",
        **_TOP_5,
    )
    assert not reply.startswith("Error"), reply

    listing = run_tool(
        sets.tableau_list_sets,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
    )

    assert "- **Type:** Top 5" in listing, listing
    assert "- **Field:** [Region]" in listing, listing
    assert "- **Ranked by:** SUM([Amount])" in listing, listing


@pytest.mark.parametrize(
    ("field_name", "members", "expected"),
    [
        ("Store", ["1", "2"], ["1", "2"]),
        ("Order Date", ["2025-01-31"], ["#2025-01-31#"]),
        ("Region", ["East", "East", "West"], ['"East"', '"West"']),
    ],
    ids=["integer_bare", "date_hashes", "duplicates_once"],
)
def test_add_set_writes_members_by_datatype_once(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    field_name: str,
    members: list[str],
    expected: list[str],
) -> None:
    path = write_twb(_with_sales(_STORE))

    reply = run_tool(
        sets.tableau_add_set,
        sets.AddSetInput,
        filepath=str(path),
        set_name="S",
        field_name=field_name,
        members=members,
    )

    assert not reply.startswith("Error"), reply
    assert _members_of(path, "S") == expected
    assert f"Members: {', '.join(dict.fromkeys(members))}**" in reply, reply


@pytest.mark.parametrize(
    ("group", "names_modify"),
    [
        (_set_group("S", _union('"West"')), True),
        (
            "<group caption='S' name='[S]' name-style='unqualified'>"
            "<groupfilter function='member' level='[Region]' member='\"West\"' />"
            "</group>",
            False,
        ),
    ],
    ids=["set", "group_not_a_set"],
)
def test_add_set_name_clash_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    group: str,
    names_modify: bool,
) -> None:
    path = write_twb(_with_sales(group))
    before = etree.tostring(_parse_workbook(str(path)))

    reply = run_tool(
        sets.tableau_add_set, sets.AddSetInput, filepath=str(path), **_MEMBERS
    )

    assert reply.startswith("Error: A set named 'S' already exists in 'Sales'."), reply
    assert ("tableau_modify_set" in reply) is names_modify, reply
    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_list_sets_shows_one_member_form_as_manual_set(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    single = (
        "<groupfilter function='member' level='[Region]' member='\"East\"' "
        "user:ui-enumeration='inclusive' user:ui-marker='enumerate' />"
    )
    path = write_twb(_with_sales(_set_group("One", single)))

    listing = _list(run_tool, path)

    assert "- **Type:** Manual set" in listing, listing
    assert "- **Members (1):** East" in listing, listing


@pytest.mark.parametrize(
    "raw", ['"5\\" pipe"', '"5" pipe"'], ids=["escaped_quote", "bare_quote"]
)
def test_list_sets_removes_only_the_outer_quotes(
    write_twb: Callable[[str], Path], run_tool: RunTool, raw: str
) -> None:
    path = write_twb(_with_sales(_set_group("Q", _union(raw))))

    listing = _list(run_tool, path)

    assert '- **Members (1):** 5" pipe\n' in listing, listing


def test_list_sets_shows_ten_members_and_how_many_more(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    members = [f'"R{i}"' for i in range(1, 13)]
    path = write_twb(_with_sales(_set_group("Many", _union(*members))))

    listing = _list(run_tool, path)

    shown = ", ".join(f"R{i}" for i in range(1, 11))
    assert f"- **Members (12):** {shown} and 2 more\n" in listing, listing


_MEMBER = "<groupfilter function='member' level='[Region]' member='\"East\"' />"
_MEMBER_2 = "<groupfilter function='member' level='[Region]' member='\"West\"' />"
_OTHER_LEVEL = "<groupfilter function='member' level='[Store]' member='1' />"
_RANGE = "<groupfilter from='\"A\"' function='range' level='[Region]' to='\"C\"' />"
_RANGE_OTHER_LEVEL = "<groupfilter from='1' function='range' level='[Store]' to='3' />"
_EXCEPT = (
    "<groupfilter function='except'>"
    "<groupfilter function='level-members' level='[Region]' />"
    f"{_MEMBER}</groupfilter>"
)
_ORDER = (
    "<groupfilter direction='DESC' expression='SUM([Amount])' function='order'>"
    "<groupfilter function='level-members' level='[Region]' /></groupfilter>"
)


def _union_of(*kids: str) -> str:
    return f"<groupfilter function='union'>{''.join(kids)}</groupfilter>"


def _end(units: str, body: str) -> str:
    return (
        f"<groupfilter count='5' end='top' function='end' units='{units}'>{body}"
        "</groupfilter>"
    )


@pytest.mark.parametrize(
    ("body", "form"),
    [
        (_union_of(_MEMBER, _MEMBER_2), "members"),
        (_MEMBER, "single"),
        (_union_of(_MEMBER, _RANGE), "mixed"),
        (_union_of(), "other"),
        (_union_of(_MEMBER, _OTHER_LEVEL), "other"),
        (_union_of(_MEMBER, _RANGE_OTHER_LEVEL), "other"),
        (_union_of(_MEMBER, _EXCEPT), "other"),
        (_end("records", _ORDER), "top"),
        (
            _end(
                "records", "<groupfilter function='level-members' level='[Region]' />"
            ),
            "other",
        ),
        (_end("percent", _ORDER), "other"),
    ],
    ids=[
        "members",
        "single",
        "mixed",
        "empty_union",
        "members_on_two_levels",
        "mixed_on_two_levels",
        "union_with_except",
        "top",
        "end_without_order",
        "end_by_percent",
    ],
)
def test_set_form(body: str, form: str) -> None:
    group = etree.fromstring(
        f"<group {_USER_NS} caption='S' name='[S]' user:ui-builder='filter-group'>"
        f"{body}</group>"
    )

    assert set_xml._set_form(group) == form
