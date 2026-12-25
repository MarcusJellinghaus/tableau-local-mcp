"""Action listings name the action type, URL and activation, not the command name."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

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
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 placed on dashboard "Dash"."""
    path = sheet_workbook(["Amount"], ["Region"])
    params = CreateDashboardInput.model_validate(
        {
            "filepath": str(path),
            "dashboard_name": "Dash",
            "worksheets": [{"worksheet_name": "Sheet 1"}],
        }
    )
    reply = asyncio.run(tableau_create_dashboard(params))
    assert not reply.startswith("Error")
    return path


def _add(path: Path, name: str, action_type: str, **kwargs: Any) -> None:
    fields: dict[str, Any] = {
        "filepath": str(path),
        "dashboard_name": "Dash",
        "action_name": name,
        "action_type": action_type,
        "source_worksheets": ["Sheet 1"],
        **kwargs,
    }
    if action_type != "url":
        fields.setdefault("target_worksheets", ["Sheet 1"])
    reply = asyncio.run(tableau_add_action(AddActionInput.model_validate(fields)))
    assert reply.startswith("Successfully"), reply


def _list(path: Path) -> str:
    params = ListActionsInput.model_validate({"filepath": str(path)})
    reply: str = asyncio.run(tableau_list_actions(params))
    return reply


def test_filter_action(workbook: Path) -> None:
    _add(workbook, "F", "filter")
    reply = _list(workbook)
    assert "**Type:** Filter" in reply
    assert "**Activation:** On Select" in reply
    assert "tsc:" not in reply
    assert "**URL:**" not in reply


def test_highlight_action_on_hover(workbook: Path) -> None:
    _add(workbook, "H", "highlight", activation="on-hover")
    reply = _list(workbook)
    assert "**Type:** Highlight" in reply
    assert "**Activation:** On Hover" in reply
    assert "tsc:" not in reply


def test_url_action(workbook: Path) -> None:
    _add(workbook, "U", "url", url="https://example.com")
    reply = _list(workbook)
    assert "**Type:** URL" in reply
    assert "**URL:** `https://example.com`" in reply
    assert "tsc:" not in reply


def test_analyze_visuals_shows_type_and_url(workbook: Path) -> None:
    _add(workbook, "F", "filter")
    _add(workbook, "U", "url", url="https://example.com")
    params = AnalyzeVisualsInput.model_validate({"filepath": str(workbook)})
    reply = asyncio.run(tableau_analyze_visuals(params))
    assert "**F** (type: filter)" in reply
    assert "**U** (type: url)" in reply
    assert "URL: `https://example.com`" in reply
    assert "tsc:" not in reply
