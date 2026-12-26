"""Dashboard tools and sheet names across worksheets, dashboards and stories.

Names are unique together, ignoring case. CLASH_TWB (``clash_workbook``) already holds
a worksheet and a dashboard both called "Sheet 1".
"""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ValidationError
from sheet_name_clash import NAME, cached_root, fill_name, only_window, window_list

from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    RenameDashboardInput,
    tableau_create_dashboard,
    tableau_rename_dashboard,
)
from tableau_local_mcp.workbook_io import _parse_workbook

# Tool, model and the fields besides filepath. Rename renames "Dash".
DASHBOARD_TOOLS: dict[
    str, tuple[Callable[..., Any], type[BaseModel], dict[str, Any]]
] = {
    "create": (
        tableau_create_dashboard,
        CreateDashboardInput,
        {"dashboard_name": NAME},
    ),
    "rename": (
        tableau_rename_dashboard,
        RenameDashboardInput,
        {"old_name": "Dash", "new_name": NAME},
    ),
}


def _dashboard_tool(
    run_tool: Callable[..., str], tool_id: str, path: Path, name: str
) -> str:
    """Run one of DASHBOARD_TOOLS with the new dashboard name ``name``."""
    tool, model, fields = DASHBOARD_TOOLS[tool_id]
    return run_tool(tool, model, filepath=str(path), **fill_name(fields, name))


def _dashboard_names(path: Path) -> list[str | None]:
    """Names of the direct children of <dashboards> in the cached tree."""
    return [d.get("name") for d in cached_root(path).findall("./dashboards/dashboard")]


@pytest.mark.parametrize("tool_id", list(DASHBOARD_TOOLS))
@pytest.mark.parametrize(
    ("name", "error"),
    [
        ("sheet 2", "A worksheet named 'Sheet 2' already exists."),
        ("STORY 1", "A story named 'Story 1' already exists."),
    ],
)
def test_dashboard_tools_refuse_a_taken_name_in_any_case(
    run_tool: Callable[..., str],
    clash_workbook: Path,
    tool_id: str,
    name: str,
    error: str,
) -> None:
    before = etree.tostring(_parse_workbook(str(clash_workbook)).getroot())

    with pytest.raises(ToolFailure, match=f"^{re.escape(error)}$"):
        _dashboard_tool(run_tool, tool_id, clash_workbook, name)
    assert etree.tostring(cached_root(clash_workbook)) == before


def test_create_dashboard_refuses_a_dashboard_name_in_another_case(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    before = etree.tostring(_parse_workbook(str(clash_workbook)).getroot())

    message = "A dashboard named 'Dash' already exists."
    with pytest.raises(ToolFailure, match=f"^{re.escape(message)}$"):
        _dashboard_tool(run_tool, "create", clash_workbook, "dash")

    assert etree.tostring(cached_root(clash_workbook)) == before


@pytest.mark.parametrize("tool_id", list(DASHBOARD_TOOLS))
def test_dashboard_tools_strip_outer_spaces(
    run_tool: Callable[..., str], clash_workbook: Path, tool_id: str
) -> None:
    reply = _dashboard_tool(run_tool, tool_id, clash_workbook, " New ")
    if tool_id == "create":
        assert reply.startswith("✅"), reply
        assert "**New**" in reply
    else:
        assert reply.startswith("Renamed dashboard"), reply
        assert "'New'" in reply
    assert " New " not in reply

    assert "New" in _dashboard_names(clash_workbook)
    only_window(clash_workbook, "dashboard", "New")
    assert all(n != " New " for _, n in window_list(clash_workbook))


@pytest.mark.parametrize("tool_id", list(DASHBOARD_TOOLS))
@pytest.mark.parametrize("name", ["", "   "])
def test_dashboard_tools_refuse_a_blank_name(
    run_tool: Callable[..., str], clash_workbook: Path, tool_id: str, name: str
) -> None:
    before = etree.tostring(_parse_workbook(str(clash_workbook)).getroot())
    if tool_id == "create" and name == "":
        # Only create's model refuses an empty name itself
        with pytest.raises(ValidationError):
            _dashboard_tool(run_tool, tool_id, clash_workbook, name)
    else:
        with pytest.raises(ToolFailure, match=r"^A name can't be blank\.$"):
            _dashboard_tool(run_tool, tool_id, clash_workbook, name)

    assert etree.tostring(cached_root(clash_workbook)) == before


def test_rename_dashboard_to_own_name_in_another_case(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    reply = _dashboard_tool(run_tool, "rename", clash_workbook, "DASH")
    assert reply.startswith("Renamed dashboard"), reply

    assert _dashboard_names(clash_workbook) == ["Sheet 1", "DASH", "Story 1"]
