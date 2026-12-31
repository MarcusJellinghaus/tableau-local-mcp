"""Calling modify_dashboard_item on dashboard D and reading what it wrote."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from lxml import etree

from tableau_local_mcp.tools.dashboard_item_modify import (
    ModifyDashboardItemInput,
    modify_dashboard_item,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]


def _xml(path: Path) -> bytes:
    return etree.tostring(_parse_workbook(str(path)))


def _modify(run_tool: RunTool, path: Path, **fields: Any) -> str:
    return run_tool(
        modify_dashboard_item,
        ModifyDashboardItemInput,
        file_path=str(path),
        **fields,
    )


def _change(run_tool: RunTool, path: Path, item_id: str, **fields: Any) -> str:
    return _modify(run_tool, path, dashboard_name="D", item_id=item_id, **fields)


def _zone(path: Path, item_id: str) -> etree._Element:
    zone = _parse_workbook(str(path)).getroot().find(f".//zones//zone[@id='{item_id}']")
    assert zone is not None
    return zone


def _attrs(path: Path, item_id: str) -> dict[str, str]:
    return {str(k): str(v) for k, v in _zone(path, item_id).items()}


def _device(name: str, zones: str) -> str:
    return f"<devicelayout name='{name}'><zones>{zones}</zones></devicelayout>"


def _devices(*layouts: str) -> str:
    return f"<devicelayouts>{''.join(layouts)}</devicelayouts>"
