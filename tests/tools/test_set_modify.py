"""tableau_modify_set on manual sets: add, remove and replace members in place."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools import sets
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]

_USER = "{http://www.tableausoftware.com/xml/user}"
_SALES_OPEN = (
    "<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>"
)
_SALES_END = "    </datasource>\n  </datasources>"


def _with_sales(*xml: str, twb: str = BASE_TWB) -> str:
    """Return the workbook text with ``xml`` appended to the Sales datasource."""
    assert twb.count(_SALES_END) == 1
    body = "".join(f"      {x}\n" for x in xml)
    return twb.replace(_SALES_END, f"{body}{_SALES_END}")


def _set_group(caption: str, body: str) -> str:
    """Return a set group with the given groupfilters."""
    return (
        f"<group caption='{caption}' name='[{caption}]' name-style='unqualified' "
        f"user:ui-builder='filter-group'>{body}</group>"
    )


def _member(key: str, level: str = "[Region]") -> str:
    return f"<groupfilter function='member' level='{level}' member='{key}' />"


def _union(*members: str, level: str = "[Region]") -> str:
    """Return a union of member groupfilters with the raw keys given."""
    kids = "".join(_member(m, level) for m in members)
    return f"<groupfilter function='union' user:ui-marker='filter-group'>{kids}</groupfilter>"


_EAST = _member('"East"')
_EAST_WEST = _set_group("S", _union('"East"', '"West"'))
_RANGE = "<groupfilter from='\"A\"' function='range' level='[Region]' to='\"C\"' />"
_MIXED = f"<groupfilter function='union'>{_EAST}{_RANGE}</groupfilter>"
_TOP = _set_group(
    "Top",
    "<groupfilter count='5' end='top' function='end' units='records'>"
    "<groupfilter direction='DESC' expression='SUM([Amount])' function='order'>"
    "<groupfilter function='level-members' level='[Region]' /></groupfilter>"
    "</groupfilter>",
)


def _cached(path: Path) -> etree._ElementTree:
    return state.context.workbooks[_check_path(str(path))]


def _group(path: Path, caption: str) -> etree._Element:
    group = _cached(path).getroot().find(f".//group[@caption='{caption}']")
    assert group is not None
    return group


def _members(path: Path, caption: str = "S") -> list[str | None]:
    found = _group(path, caption).findall(
        "groupfilter[@function='union']/groupfilter[@function='member']"
    )
    return [m.get("member") for m in found]


def _modify(run_tool: RunTool, path: Path, **args: Any) -> str:
    return run_tool(
        sets.tableau_modify_set,
        sets.ModifySetInput,
        filepath=str(path),
        datasource_name="Sales",
        **{"set_name": "S", **args},
    )


@pytest.mark.parametrize(
    ("args", "expected", "lines"),
    [
        (
            {"add_members": ["South"]},
            ['"East"', '"West"', '"South"'],
            ["- Added: South", "- Members now: 3"],
        ),
        ({"remove_members": ["East"]}, ['"West"'], ["- Removed: East"]),
        (
            {"add_members": ["South"], "remove_members": ["East"]},
            ['"West"', '"South"'],
            ["- Added: South", "- Removed: East", "- Members now: 2"],
        ),
        (
            {"new_members": ["West", "North"]},
            ['"West"', '"North"'],
            ["- Added: North", "- Removed: East", "- Members now: 2"],
        ),
        (
            {"add_members": ["East", "South"]},
            ['"East"', '"West"', '"South"'],
            ["- Added: South", "- Already in the set: East", "- Members now: 3"],
        ),
        (
            {"add_members": ["South", "South"]},
            ['"East"', '"West"', '"South"'],
            ["- Added: South", "- Members now: 3"],
        ),
        (
            {"add_members": ['"South"']},
            ['"East"', '"West"', '"South"'],
            ["- Added: South"],
        ),
        (
            {"add_members": [" South "]},
            ['"East"', '"West"', '"South"'],
            ["- Added: South"],
        ),
        ({"remove_members": ['"East"']}, ['"West"'], ["- Removed: East"]),
    ],
    ids=[
        "add",
        "remove",
        "add_and_remove",
        "new_members",
        "already_in_the_set",
        "duplicate_input",
        "quoted_input",
        "blanks_in_input",
        "quoted_remove",
    ],
)
def test_change_members(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    args: dict[str, Any],
    expected: list[str],
    lines: list[str],
) -> None:
    path = write_twb(_with_sales(_EAST_WEST))

    reply = _modify(run_tool, path, **args)

    assert reply.startswith("Changed set 'S' in 'Sales':\n"), reply
    for line in lines:
        assert f"\n{line}\n" in reply, reply
    assert reply.endswith("**Important:** Call `tableau_save_workbook` to persist.")
    assert _members(path) == expected


def test_nothing_changed_is_not_stored(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_sales(_EAST_WEST))
    tree = _parse_workbook(str(path))
    before = etree.tostring(tree)

    reply = _modify(run_tool, path, add_members=["East"])

    assert reply == "Set 'S' in 'Sales': nothing changed.\n- Already in the set: East"
    assert _cached(path) is tree
    assert etree.tostring(tree) == before


_MANY = _set_group("S", _union(*(f'"R{i}"' for i in range(1, 13))))
_ONE = _set_group("S", _union('"East"'))
_ACTION = (
    "<group hidden='true' name='[Action (Region)]' name-style='unqualified' "
    "user:auto-column='sheet_link'>"
    "<groupfilter function='crossjoin'>"
    "<groupfilter function='level-members' level='[Region]' /></groupfilter></group>"
)
_EXCEPT = (
    "<groupfilter function='except' user:ui-domain='database' "
    "user:ui-enumeration='exclusive'>"
    f"<groupfilter function='level-members' level='[Region]' />{_EAST}</groupfilter>"
)
_CONDITION = (
    "<groupfilter function='filter' expression='SUM([Amount]) &gt; 100'>"
    "<groupfilter function='level-members' level='[Region]' /></groupfilter>"
)
_CANT_CHANGE = "its form can't be changed"


@pytest.mark.parametrize(
    ("groups", "args", "error"),
    [
        (
            (_MANY,),
            {"remove_members": ["Nope"]},
            "Error: 'Nope' not in set 'S'. Members: "
            + ", ".join(f"R{i}" for i in range(1, 11))
            + " and 2 more",
        ),
        (
            (_EAST_WEST,),
            {"remove_members": ["Nope", "Nada"]},
            "Error: 'Nope' and 'Nada' not in set 'S'. Members: East, West",
        ),
        ((_ONE,), {"remove_members": ["East"]}, "Error: Set 'S' would be empty"),
        ((_EAST_WEST,), {}, "Error: No change given."),
        (
            (_EAST_WEST,),
            {"new_members": ["East"], "add_members": ["West"]},
            "Error: new_members can't be combined with add_members or remove_members.",
        ),
        (
            (_EAST_WEST,),
            {"add_members": ["East"], "remove_members": ["East"]},
            "Error: add_members and remove_members both name 'East'.",
        ),
        (
            (_EAST_WEST,),
            {"add_members": ['"South"'], "remove_members": ["South"]},
            "Error: add_members and remove_members both name 'South'.",
        ),
        (
            (_EAST_WEST, _TOP),
            {"set_name": "Nope", "add_members": ["South"]},
            "Error: Set 'Nope' not found in 'Sales'. Sets: S, Top",
        ),
        (
            (_ACTION,),
            {"set_name": "Action (Region)", "add_members": ["South"]},
            "Error: Set 'Action (Region)' not found in 'Sales'. Sets: none",
        ),
        (
            (_TOP,),
            {"set_name": "Top", "add_members": ["A"], "remove_members": ["B"]},
            "Error: Set 'Top' is a Top N set. add_members and remove_members only apply",
        ),
        (
            (_set_group("S", "<groupfilter function='union' />"),),
            {"new_members": ["East"]},
            "Error: Set 'S' is neither",
        ),
        (
            (_set_group("S", _EXCEPT),),
            {"new_members": ["East"]},
            "Error: Set 'S' is neither",
        ),
        (
            (_set_group("S", _CONDITION),),
            {"new_members": ["East"]},
            "Error: Set 'S' is neither",
        ),
        (
            (
                _set_group(
                    "S",
                    "<groupfilter function='union'>"
                    f"{_EAST}{_member('1', '[Store]')}</groupfilter>",
                ),
            ),
            {"new_members": ["East"]},
            "Error: Set 'S' is neither",
        ),
        (
            (_set_group("S", _MIXED),),
            {"add_members": ["West"]},
            "Error: Set 'S' holds ranges as well as members; only new_members can change",
        ),
    ],
    ids=[
        "not_in_set_lists_ten_members",
        "several_not_in_set",
        "last_member",
        "no_change",
        "new_with_add",
        "same_value_in_add_and_remove",
        "same_value_after_normalising",
        "unknown_set",
        "action_group_is_not_a_set",
        "top_n_names_all_given_inputs",
        "empty_union",
        "except",
        "condition",
        "union_on_two_levels",
        "mixed_with_add",
    ],
)
def test_error_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    groups: tuple[str, ...],
    args: dict[str, Any],
    error: str,
) -> None:
    path = write_twb(_with_sales(*groups))
    tree = _parse_workbook(str(path))
    before = etree.tostring(tree)

    reply = _modify(run_tool, path, **args)

    assert reply.startswith(error), reply
    if "is neither" in error:
        assert _CANT_CHANGE in reply, reply
    assert _cached(path) is tree
    assert etree.tostring(tree) == before


def test_single_member_becomes_a_union_before_desc(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    single = (
        "<groupfilter function='member' level='[Region]' member='\"East\"' "
        "user:ui-enumeration='inclusive' user:ui-marker='enumerate' />"
        "<desc><formatted-text><run>Core</run></formatted-text></desc>"
    )
    path = write_twb(_with_sales(_set_group("S", single)))

    reply = _modify(run_tool, path, add_members=["West"])

    assert "- Added: West" in reply, reply
    group = _group(path, "S")
    assert [child.tag for child in group] == ["groupfilter", "desc"]
    union = group[0]
    assert union.get("function") == "union"
    assert union.get(_USER + "ui-enumeration") == "inclusive"
    assert union.get(_USER + "ui-marker") == "enumerate"
    assert all(not str(k).startswith(_USER) for m in union for k in m.attrib)
    assert _members(path) == ['"East"', '"West"']
    assert schema_errors(path) == []


def test_mixed_set_takes_new_members_and_drops_ranges(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_sales(_set_group("S", _MIXED)))

    reply = _modify(run_tool, path, new_members=["East", "West"])

    assert "- Added: West" in reply, reply
    union = _group(path, "S")[0]
    assert union.find("groupfilter[@function='range']") is None
    assert _members(path) == ['"East"', '"West"']


# Store is an integer column; Segment exists only in the connection, as an integer.
_STORE = (
    "<column caption='Store' datatype='integer' name='[Store]' role='dimension' "
    "type='ordinal' />"
)
_CONNECTION = (
    "<connection class='textscan' directory='.' filename='a.csv'>"
    "<relation name='a.csv' table='[a#csv]' type='table'><columns>"
    "<column datatype='integer' name='Segment' ordinal='0' />"
    "</columns></relation></connection>"
)


@pytest.mark.parametrize(
    ("level", "keys", "args", "expected"),
    [
        ("[Store]", ["1"], {"add_members": ["2"]}, ["1", "2"]),
        (
            "[Order Date]",
            ["#2025-01-31#"],
            {"add_members": ["2025-02-01"]},
            ["#2025-01-31#", "#2025-02-01#"],
        ),
        ("[Store]", ['"1"', "2"], {"remove_members": ["1"]}, ["2"]),
        (
            "[Region]",
            ['" South "', '"East"'],
            {"remove_members": ["South"]},
            ['"East"'],
        ),
        (
            "[Region]",
            ['"5\\" pipe"', '"East"'],
            {"remove_members": ['5" pipe']},
            ['"East"'],
        ),
        ("[Segment]", ['"1"'], {"add_members": ["2"]}, ['"1"', "2"]),
        (
            "[Ghost]",
            ["#2025-01-31#"],
            {"add_members": ["2025-02-01"]},
            ["#2025-01-31#", "#2025-02-01#"],
        ),
        ("[Ghost]", ["7"], {"add_members": ["8"]}, ["7", "8"]),
    ],
    ids=[
        "integer",
        "date",
        "integer_written_as_text",
        "blanks_inside_quotes",
        "escaped_quote",
        "connection_column",
        "no_column_date",
        "no_column_number",
    ],
)
def test_members_by_datatype(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    level: str,
    keys: list[str],
    args: dict[str, Any],
    expected: list[str],
) -> None:
    twb = BASE_TWB.replace(_SALES_OPEN, _SALES_OPEN + _CONNECTION)
    group = _set_group("S", _union(*keys, level=level))
    path = write_twb(_with_sales(_STORE, group, twb=twb))

    reply = _modify(run_tool, path, **args)

    assert reply.startswith("Changed set 'S'"), reply
    assert _members(path) == expected


_SET_INSTANCE = (
    "<column-instance column='[S]' derivation='None' name='[none:S:nk]' "
    "pivot='key' type='nominal' />"
)
_IN_S = (
    "<column caption='In S' datatype='boolean' name='[Calculation_3]' "
    "role='dimension' type='nominal'><calculation class='tableau' formula='[S]' />"
    "</column>"
)


def test_set_in_use_keeps_name_position_and_references(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    region = (
        "<column-instance column='[Region]' derivation='None' name='[none:Region:nk]'"
    )
    twb = BASE_TWB.replace(region, _SET_INSTANCE + region, 1).replace(
        "<rows>[federated.sales].[none:Region:nk]</rows>",
        "<rows>[federated.sales].[none:Region:nk] / [federated.sales].[none:S:nk]</rows>",
    )
    path = write_twb(_with_sales(_IN_S, _EAST_WEST, twb=twb))
    root = _parse_workbook(str(path)).getroot()
    sheet = root.find(".//worksheet[@name='Sheet 1']")
    assert sheet is not None
    sheet_before = etree.tostring(sheet)
    assert sheet_before.count(b"[none:S:nk]") == 2
    group = root.find(".//group[@caption='S']")
    assert group is not None
    ds = group.getparent()
    assert ds is not None
    index = ds.index(group)

    reply = _modify(run_tool, path, add_members=["South"], remove_members=["East"])

    assert reply.startswith("Changed set 'S'"), reply
    new_root = _cached(path).getroot()
    new_group = _group(path, "S")
    new_ds = new_group.getparent()
    assert new_ds is not None
    assert (new_group.get("name"), new_group.get("caption")) == ("[S]", "S")
    assert new_ds.index(new_group) == index
    sheet = new_root.find(".//worksheet[@name='Sheet 1']")
    assert sheet is not None
    assert etree.tostring(sheet) == sheet_before
    formula = new_root.find(".//column[@name='[Calculation_3]']/calculation")
    assert formula is not None
    assert formula.get("formula") == "[S]"
