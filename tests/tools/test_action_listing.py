"""Listing actions: both listing tools show the sheets, activation, URL and mappings."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.actions import (
    AddActionInput,
    ListActionsInput,
    tableau_add_action,
    tableau_list_actions,
)
from tableau_local_mcp.tools.analysis_visuals import (
    AnalyzeVisualsInput,
    tableau_analyze_visuals,
)
from tableau_local_mcp.workbook_io import _check_path


@dataclass(frozen=True)
class Tool:
    """One listing tool and the line formats its reply uses."""

    run: Callable[[Path], str]
    sources: str
    targets: str
    menu: str
    filter_type: str
    url_type: str
    url: str
    mappings: str


def _list(path: Path) -> str:
    params = ListActionsInput.model_validate({"filepath": str(path)})
    reply: str = asyncio.run(tableau_list_actions(params))
    return reply


def _analyze(path: Path) -> str:
    params = AnalyzeVisualsInput.model_validate({"filepath": str(path)})
    reply: str = asyncio.run(tableau_analyze_visuals(params))
    return reply


LIST = Tool(
    run=_list,
    sources="**Source:** {}",
    targets="**Target:** {}",
    menu="**Activation:** On Menu",
    filter_type="**Type:** Filter",
    url_type="**Type:** URL",
    url="**URL:** `{}`",
    mappings="**Field Mappings:**\n  - `{}` → `{}`",
)
ANALYZE = Tool(
    run=_analyze,
    sources="  - Sources: {}",
    targets="  - Targets: {}",
    menu="  - Activation: menu",
    filter_type="(type: filter)",
    url_type="(type: url)",
    url="  - URL: `{}`",
    mappings="  - Field mappings: `{}` → `{}`",
)
TOOLS = pytest.mark.parametrize("tool", [LIST, ANALYZE], ids=["list", "analyze"])


def _has_line(reply: str, line: str) -> bool:
    """Tell whether ``line`` is a whole line of ``reply``, not just its start."""
    return f"\n{line}\n" in f"\n{reply}\n"


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _add(path: Path, **kwargs: Any) -> None:
    fields: dict[str, Any] = {
        "filepath": str(path),
        "dashboard_name": "Dash",
        "action_name": "A",
        "action_type": "filter",
        "source_worksheets": ["Sheet 1"],
        "target_worksheets": ["Sheet 2"],
        **kwargs,
    }
    reply = asyncio.run(tableau_add_action(AddActionInput.model_validate(fields)))
    assert reply.startswith("Successfully"), reply


@TOOLS
def test_several_sources_are_listed(action_workbook: Path, tool: Tool) -> None:
    _add(
        action_workbook,
        source_worksheets=["Sheet 1", "Sheet 2"],
        target_worksheets=["Sheet 3"],
    )
    reply = tool.run(action_workbook)
    assert _has_line(reply, tool.sources.format("Sheet 1, Sheet 2"))
    assert "[Dashboard]" not in reply
    assert tool.sources.format("Dash") not in reply


@TOOLS
def test_dashboard_source_without_exclude_sheet_lists_all_sheets(
    action_workbook: Path, tool: Tool
) -> None:
    root = _root(action_workbook)
    actions = etree.SubElement(root, "actions")
    action = etree.SubElement(actions, "action", caption="H", name="[Action1_H]")
    etree.SubElement(action, "activation", type="on-select")
    etree.SubElement(action, "source", dashboard="Dash", type="sheet")
    command = etree.SubElement(action, "command", command="tsc:brush")
    etree.SubElement(command, "param", name="target", value="Dash")
    reply = tool.run(action_workbook)
    assert _has_line(reply, tool.sources.format("Sheet 1, Sheet 2, Sheet 3"))
    assert _has_line(reply, tool.targets.format("Sheet 1, Sheet 2, Sheet 3"))


@TOOLS
@pytest.mark.parametrize(
    "targets", [["Sheet 2"], ["Sheet 2", "Sheet 3"], ["Sheet 1", "Sheet 2", "Sheet 3"]]
)
def test_targets_are_dashboard_sheets_minus_exclude(
    action_workbook: Path, tool: Tool, targets: list[str]
) -> None:
    _add(action_workbook, target_worksheets=targets)
    reply = tool.run(action_workbook)
    assert _has_line(reply, tool.targets.format(", ".join(targets)))


@TOOLS
def test_on_menu_is_shown_as_menu(action_workbook: Path, tool: Tool) -> None:
    _add(action_workbook, activation="on-menu")
    reply = tool.run(action_workbook)
    assert tool.menu in reply
    assert "explicit" not in reply


@TOOLS
def test_url_link_shows_url_and_no_mapping(action_workbook: Path, tool: Tool) -> None:
    _add(
        action_workbook,
        action_type="url",
        url="https://example.com/<Region>",
        target_worksheets=None,
    )
    reply = tool.run(action_workbook)
    assert tool.url_type in reply
    assert tool.url.format("https://example.com/<Region>") in reply
    assert "ield mappings" not in reply.lower()
    assert "`?` → `?`" not in reply


@TOOLS
def test_filter_mapping_is_shown(action_workbook: Path, tool: Tool) -> None:
    _add(action_workbook, field_mappings={"Region": "Order Date"})
    reply = tool.run(action_workbook)
    assert tool.filter_type in reply
    assert (
        tool.mappings.format(
            "[federated.sales].[none:Region:nk]",
            "[federated.sales].[none:Order Date:ok]",
        )
        in reply
    )
    assert "URL" not in reply


@pytest.mark.parametrize("field", ["worksheet_name", "dashboard_name"])
def test_analyze_unknown_name_is_an_error(action_workbook: Path, field: str) -> None:
    params = AnalyzeVisualsInput.model_validate(
        {"filepath": str(action_workbook), field: "Nope"}
    )
    reply = asyncio.run(tableau_analyze_visuals(params))
    assert reply.startswith("Error: "), reply
    assert "'Nope' not found" in reply
