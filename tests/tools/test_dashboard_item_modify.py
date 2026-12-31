"""modify_dashboard_item.

Moving and resizing: how the dashboard is found and which inputs are refused.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp.tools.dashboard_item_modify import (
    ModifyDashboardItemInput,
    modify_dashboard_item,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]


@pytest.fixture
def path(write_twb: WriteTwb) -> Path:
    """BASE_TWB: dashboard Dash with a column (id 3) of a title (4) and Sheet 1 (5)."""
    return write_twb(BASE_TWB)


def _xml(path: Path) -> bytes:
    return etree.tostring(_parse_workbook(str(path)))


def _modify(run_tool: RunTool, path: Path, **fields: Any) -> str:
    return run_tool(
        modify_dashboard_item,
        ModifyDashboardItemInput,
        file_path=str(path),
        **fields,
    )


def test_modify_finds_the_dashboard_in_another_case(
    path: Path, run_tool: RunTool
) -> None:
    reply = _modify(run_tool, path, dashboard_name="DASH", item_id="5", h=50000)

    assert reply.startswith("Changed item 5 on 'Dash'."), reply


def test_modify_on_a_missing_dashboard_lists_the_dashboards(
    path: Path, run_tool: RunTool
) -> None:
    before = _xml(path)

    with pytest.raises(
        ToolFailure, match=r"^Dashboard 'Nope' not found\. Available: Dash$"
    ):
        _modify(run_tool, path, dashboard_name="Nope", item_id="5", h=50000)
    assert _xml(path) == before


@pytest.mark.parametrize("name", ["zone_id", "zone_name"])
def test_modify_refuses_an_unknown_input(name: str) -> None:
    with pytest.raises(ValidationError, match=name):
        ModifyDashboardItemInput.model_validate(
            {"file_path": "a.twb", "dashboard_name": "Dash", name: "5"}
        )
