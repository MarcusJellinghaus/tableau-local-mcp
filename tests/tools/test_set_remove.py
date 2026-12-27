"""tableau_remove_set: only sets are removed, a set in use is refused."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from removal_samples import (
    CONDITION_SET,
    IN_SET,
    MANUAL_SET,
    NAME_DEFAULT_SORT,
    NAME_FIELD,
    NAME_FIELD_INSTANCE,
    NAME_FOLDER,
    NAME_SET,
    NAME_SET_INSTANCE,
    REGION_SET_INSTANCE,
    SALES,
    SHEET_1_ROWS,
    calc,
    edits,
    in_sales,
    in_sheet_1,
    in_sheet_1_deps,
)
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools import sets
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]

_PARSER = etree.XMLParser(remove_blank_text=True)

# A manual set Best and a calculated field InBest whose formula uses it
_BEST = (
    "<group caption='Best' name='[Best]' name-style='unqualified' "
    "user:ui-builder='filter-group'><groupfilter function='member' level='[Region]' "
    "member='&quot;East&quot;' /></group>"
)
_IN_BEST = calc("InBest", "[InBest]", "IF [Best] THEN 1 END")

# The hidden group a filter action leaves: a <group>, but no set
_ACTION_GROUP = (
    "<group caption='Action (Region)' hidden='true' name='[Action (Region)]' "
    "name-style='unqualified' user:auto-column='sheet_link'>"
    "<groupfilter function='crossjoin'>"
    "<groupfilter function='level-members' level='[Region]' /></groupfilter></group>"
)

_SALES_DS = f"./datasources/datasource[@name='{SALES}']"


def _root(path: Path) -> etree._Element:
    root: etree._Element = state.context.workbooks[_check_path(str(path))].getroot()
    return root


def _cached(path: Path) -> bytes:
    """Return the cached workbook's XML without the whitespace between elements."""
    return etree.tostring(etree.fromstring(etree.tostring(_root(path)), _PARSER))


def _remove(run_tool: RunTool, path: Path, set_name: str) -> str:
    return run_tool(
        sets.tableau_remove_set,
        sets.RemoveSetInput,
        filepath=str(path),
        set_name=set_name,
    )


def _refusal(run_tool: RunTool, path: Path, set_name: str) -> str:
    """Return the error and check that the cached workbook stayed as it was."""
    _parse_workbook(str(path))
    before = _cached(path)
    with pytest.raises(ToolFailure) as info:
        _remove(run_tool, path, set_name)
    assert _cached(path) == before
    return str(info.value)


def _reply(caption: str) -> str:
    return f"Removed set '{caption}'."


def test_set_used_by_a_formula_is_refused_and_names_modify_set(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(edits(in_sales(_BEST), in_sales(_IN_BEST))(BASE_TWB))

    text = _refusal(run_tool, path, "Best")

    assert text.splitlines() == [
        "Can't remove 'Best': first remove it from formula 'InBest'.",
        "To change the set in place, use tableau_modify_set.",
    ]


def test_condition_set_in_use_is_refused_without_modify_set(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(edits(in_sales(CONDITION_SET), in_sales(IN_SET))(BASE_TWB))

    text = _refusal(run_tool, path, "Region Set")

    assert text.startswith(
        "Can't remove 'Region Set': first remove it from formula 'In Set'."
    ), text
    assert "tableau_modify_set" not in text


def test_group_that_is_no_set_is_not_found_and_stays(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(in_sales(_ACTION_GROUP)(BASE_TWB))

    text = _refusal(run_tool, path, "Action (Region)")

    assert text == "Set 'Action (Region)' not found in datasource 'Sales'."
    assert _root(path).find(f"{_SALES_DS}/group[@name='[Action (Region)]']") is not None


def test_unused_set_goes_with_its_instance(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(
        edits(in_sales(MANUAL_SET), in_sheet_1_deps(REGION_SET_INSTANCE))(BASE_TWB)
    )

    assert _remove(run_tool, path, "Region Set") == _reply("Region Set")

    root = _root(path)
    assert root.find(f"{_SALES_DS}/group") is None
    assert root.findall(".//column-instance[@column='[Region Set]']") == []


def test_set_sharing_its_name_with_a_field_leaves_the_field_alone(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    name_key = f"[{SALES}].[none:Name:nk]"
    path = write_twb(
        edits(
            in_sales(NAME_FIELD),
            in_sales(NAME_SET),
            in_sales(NAME_FOLDER),
            in_sales(NAME_DEFAULT_SORT),
            in_sheet_1_deps(NAME_FIELD + NAME_FIELD_INSTANCE + NAME_SET_INSTANCE),
            in_sheet_1(SHEET_1_ROWS, f"<rows>{name_key}</rows>"),
        )(BASE_TWB)
    )

    assert _remove(run_tool, path, "Name Set") == _reply("Name Set")

    root = _root(path)
    sales = root.find(_SALES_DS)
    assert sales is not None
    assert sales.find("group") is None
    assert sales.find("column[@name='[Name]']") is not None
    assert sales.find(".//folder-item[@name='[Name]']") is not None
    assert sales.find("default-sorts/computed-sort[@column='[Name]']") is not None
    deps = root.findall(".//worksheet//datasource-dependencies")
    assert [d.find("column[@name='[Name]']") is not None for d in deps].count(True) == 1
    assert root.find(".//column-instance[@name='[none:Name:nk]']") is not None
    assert root.find(".//column-instance[@name='[io:Name:nk]']") is None
    rows = root.find(".//worksheet[@name='Sheet 1']/table/rows")
    assert rows is not None and rows.text == name_key
