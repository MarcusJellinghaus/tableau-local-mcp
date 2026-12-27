"""Names of new sets, groups and bins: no name another field of the datasource uses."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB, COPIES_TWB
from set_samples import EAST_WEST, set_group, union_filter, with_sales

from tableau_local_mcp import state
from tableau_local_mcp.tools import groups_bins, sets
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]

_GROUP = (
    "<column caption='Areas' datatype='string' name='[Areas]' role='dimension' "
    "type='nominal'><calculation class='categorical-bin' column='[Region]' "
    "new-bin='true'><bin value='\"North\"'><value>\"East\"</value></bin>"
    "</calculation></column>"
)
_BIN = (
    "<column aggregation='None' caption='Amount (bin)' datatype='integer' "
    "name='[Amount (bin)]' role='dimension' type='ordinal'><calculation class='bin' "
    "decimals='0' formula='[Amount]' peg='0' size='10' /></column>"
)

_SET_TOOL = (sets.tableau_add_set, sets.AddSetInput)
_GROUP_TOOL = (groups_bins.tableau_add_group, groups_bins.AddGroupInput)
_BIN_TOOL = (groups_bins.tableau_add_bin, groups_bins.AddBinInput)


def _set_args(name: str) -> dict[str, Any]:
    return {"set_name": name, "field_name": "Region", "members": ["East"]}


def _group_args(name: str) -> dict[str, Any]:
    return {
        "group_name": name,
        "field_name": "Region",
        "groups": {"North": ["East", "West"]},
    }


def _bin_args(name: str) -> dict[str, Any]:
    return {"bin_name": name, "field_name": "Amount", "bin_size": 10}


_ARGS = {"set": _set_args, "group": _group_args, "bin": _bin_args}
_TOOLS = {"set": _SET_TOOL, "group": _GROUP_TOOL, "bin": _BIN_TOOL}


def _cached(path: Path) -> etree._ElementTree:
    return state.context.workbooks[_check_path(str(path))]


@pytest.mark.parametrize(
    ("kind", "twb", "name"),
    [
        ("set", BASE_TWB, "Region"),
        ("set", BASE_TWB, "region"),
        ("set", with_sales(_GROUP), "Areas"),
        ("set", with_sales(_BIN), "Amount (bin)"),
        ("set", COPIES_TWB, "Segment"),
        ("group", BASE_TWB, "Region"),
        ("group", with_sales(EAST_WEST), "S"),
        ("group", with_sales(_GROUP), "areas"),
        ("bin", BASE_TWB, "Region"),
        ("bin", with_sales(EAST_WEST), "S"),
        ("bin", with_sales(_GROUP), "Areas"),
    ],
    ids=[
        "set_like_field",
        "set_like_field_other_case",
        "set_like_group",
        "set_like_bin",
        "set_like_raw_column",
        "group_like_field",
        "group_like_set",
        "group_like_group",
        "bin_like_field",
        "bin_like_set",
        "bin_like_group",
    ],
)
def test_used_name_is_refused_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    kind: str,
    twb: str,
    name: str,
) -> None:
    path = write_twb(twb)
    before = etree.tostring(_parse_workbook(str(path)))
    tool, model = _TOOLS[kind]

    with pytest.raises(ToolFailure) as info:
        run_tool(
            tool,
            model,
            filepath=str(path),
            datasource_name="Sales",
            **_ARGS[kind](name),
        )

    assert str(info.value).startswith(
        f"A field named '{name}' already exists in datasource 'Sales'."
    ), info.value
    assert etree.tostring(_cached(path)) == before


def test_set_named_like_a_field_leaves_a_single_field_of_that_name(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(ToolFailure):
        run_tool(*_SET_TOOL, filepath=str(path), **_set_args("Region"))

    sales = _cached(path).getroot().find(".//datasource[@name='federated.sales']")
    assert sales is not None
    assert [e.tag for e in sales if e.get("name") == "[Region]"] == ["column"]


@pytest.mark.parametrize(
    ("given", "named"), [("s", "s"), (" S ", "S")], ids=["other-case", "outer-spaces"]
)
def test_existing_set_name_points_to_modify_set(
    write_twb: Callable[[str], Path], run_tool: RunTool, given: str, named: str
) -> None:
    path = write_twb(with_sales(set_group("S", union_filter('"West"'))))

    with pytest.raises(ToolFailure) as info:
        run_tool(*_SET_TOOL, filepath=str(path), **_set_args(given))

    assert str(info.value) == (
        f"A set named '{named}' already exists in 'Sales'. "
        "To change it, use tableau_modify_set."
    )


@pytest.mark.parametrize("kind", ["set", "group", "bin"])
def test_name_with_brackets_is_escaped_and_passes_the_schema(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
    kind: str,
) -> None:
    path = write_twb(BASE_TWB)
    tool, model = _TOOLS[kind]

    run_tool(tool, model, filepath=str(path), **_ARGS[kind]("Size [cm]"))

    found = _cached(path).getroot().findall(".//datasource/*[@caption='Size [cm]']")
    assert [e.get("name") for e in found] == ["[Size [cm]]]"]
    assert schema_errors(path) == []
