"""tableau_add_group and tableau_add_bin: field resolution and the group's form."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools import groups_bins
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]

_GROUP = {"group_name": "G", "groups": {"North": ["East", "West"]}}


@pytest.mark.parametrize(
    ("tool", "model", "args"),
    [
        (groups_bins.tableau_add_group, groups_bins.AddGroupInput, _GROUP),
        (groups_bins.tableau_add_bin, groups_bins.AddBinInput, {"bin_size": 10}),
    ],
    ids=["group", "bin"],
)
def test_unknown_field_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    tool: Any,
    model: type[BaseModel],
    args: dict[str, Any],
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match="^Field 'Nope' not found in datasource"):
        run_tool(tool, model, filepath=str(path), field_name="Nope", **args)

    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


@pytest.mark.parametrize(
    ("tool", "model", "args", "error"),
    [
        (
            groups_bins.tableau_add_group,
            groups_bins.AddGroupInput,
            {**_GROUP, "groups": {"North": 1}},
            "Members of group 'North' must be a list of text",
        ),
        (
            groups_bins.tableau_add_group,
            groups_bins.AddGroupInput,
            {**_GROUP, "groups": {"North": ["East", 2]}},
            "Members of group 'North' must be a list of text",
        ),
        (
            groups_bins.tableau_add_bin,
            groups_bins.AddBinInput,
            {"bin_size": float("inf")},
            "bin_size must be a finite number",
        ),
    ],
    ids=["group_members_not_a_list", "group_member_not_text", "bin_size_infinite"],
)
def test_bad_input_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    tool: Any,
    model: type[BaseModel],
    args: dict[str, Any],
    error: str,
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match=error):
        run_tool(tool, model, filepath=str(path), field_name="Region", **args)

    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_used_group_name_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    args = {"filepath": str(path), "field_name": "Region", **_GROUP}
    run_tool(groups_bins.tableau_add_group, groups_bins.AddGroupInput, **args)

    with pytest.raises(ToolFailure, match="A group named 'G' already exists"):
        run_tool(groups_bins.tableau_add_group, groups_bins.AddGroupInput, **args)


def test_group_writes_no_group_element(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = run_tool(
        groups_bins.tableau_add_group,
        groups_bins.AddGroupInput,
        filepath=str(path),
        field_name="region",
        **_GROUP,
    )

    assert "- **Field:** Region" in reply, reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert root.xpath("//datasource/group") == []
    values = root.xpath("//column[@caption='G']/calculation/bin/value/text()")
    assert values == ['"East"', '"West"']
