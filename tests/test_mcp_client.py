"""Tools called through an in-memory MCP client session, so the FastMCP layer is exercised.

Covers tool registration, the `{"params": ...}` argument wrapping and validation errors
reaching the client as `isError=True`.
"""

import asyncio
from pathlib import Path
from typing import Any

from lxml import etree
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import CallToolResult, ListToolsResult, TextContent

from tableau_local_mcp import app, server  # noqa: F401

EXPECTED_TOOL_COUNT = 80


def _call(name: str, args: dict[str, Any]) -> CallToolResult:
    """Call one tool through an in-memory client session; the tool's model goes under "params"."""

    async def run() -> CallToolResult:
        async with create_connected_server_and_client_session(app.mcp) as session:
            return await session.call_tool(name, {"params": args})

    return asyncio.run(run())


def _text(result: CallToolResult) -> str:
    """Join the TextContent blocks of a result."""
    return "\n".join(
        block.text for block in result.content if isinstance(block, TextContent)
    )


def test_list_tools() -> None:
    async def run() -> ListToolsResult:
        async with create_connected_server_and_client_session(app.mcp) as session:
            return await session.list_tools()

    result = asyncio.run(run())
    assert len(result.tools) == EXPECTED_TOOL_COUNT


def test_read_through_client(twb_path: Path) -> None:
    result = _call("tableau_list_fields", {"filepath": str(twb_path)})
    assert not result.isError
    assert "Amount" in _text(result)


def test_write_and_save_through_client(twb_path: Path) -> None:
    added = _call(
        "tableau_add_calculated_field",
        {"filepath": str(twb_path), "field_name": "Double", "formula": "[Amount] * 2"},
    )
    assert not added.isError
    saved = _call("tableau_save_workbook", {"filepath": str(twb_path)})
    assert not saved.isError
    root = etree.parse(str(twb_path)).getroot()
    assert [calc.get("formula") for calc in root.iter("calculation")] == [
        "[Amount] * 2"
    ]


def test_validation_error_reaches_client(tmp_path: Path) -> None:
    result = _call("tableau_list_fields", {"filepath": str(tmp_path / "sales.txt")})
    assert result.isError
