"""tableau_add_set and tableau_list_sets: argument checks and the Top N form."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import sets
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]

_TOP_5 = {"set_name": "Top", "field_name": "Region", "top_n": 5}
_MEMBERS = {"set_name": "S", "field_name": "Region", "members": ["East"]}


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
