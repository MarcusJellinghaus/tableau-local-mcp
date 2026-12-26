"""The wrapper applied at registration: `isError`, one log line per call, unchanged tool list.

Every tool registered on `TableauFastMCP` goes through `wrap_tool`, so a `ToolFailure`
reaches the client as `isError: true`, and each call logs one line without parameters or
messages.
"""

import asyncio
import inspect
import logging
from typing import Any

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import CallToolResult, TextContent
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import app, server  # noqa: F401
from tableau_local_mcp.app import TableauFastMCP
from tableau_local_mcp.tools import hyper

WRAPPER_LOGGER = "mcp_coder_utils.tool_wrapper"
ARGUMENT = "argument-marker"


async def _ok(marker: str) -> str:
    return f"ok {len(marker)}"


async def _fails(marker: str) -> str:
    raise ToolFailure("failure-message")


async def _crashes(marker: str) -> str:
    raise RuntimeError("crash-message")


def _test_server() -> TableauFastMCP:
    """Return a fresh server with the tools `ok`, `fails` and `crashes`."""
    test_mcp = TableauFastMCP("test")
    test_mcp.add_tool(_ok, name="ok")
    test_mcp.add_tool(_fails, name="fails")
    test_mcp.add_tool(_crashes, name="crashes")
    return test_mcp


def _call(test_mcp: FastMCP, name: str, args: dict[str, Any]) -> CallToolResult:
    """Call one tool through an in-memory client session."""

    async def run() -> CallToolResult:
        async with create_connected_server_and_client_session(test_mcp) as session:
            return await session.call_tool(name, args)

    return asyncio.run(run())


def _text(result: CallToolResult) -> str:
    """Join the TextContent blocks of a result."""
    return "\n".join(
        block.text for block in result.content if isinstance(block, TextContent)
    )


def _wrapper_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == WRAPPER_LOGGER]


def test_is_error_through_client_session() -> None:
    test_mcp = _test_server()
    ok = _call(test_mcp, "ok", {"marker": ARGUMENT})
    assert not ok.isError
    assert _text(ok) == f"ok {len(ARGUMENT)}"

    failed = _call(test_mcp, "fails", {"marker": ARGUMENT})
    assert failed.isError
    assert "failure-message" in _text(failed)

    crashed = _call(test_mcp, "crashes", {"marker": ARGUMENT})
    assert crashed.isError


@pytest.mark.parametrize(
    ("name", "type_name"),
    [("ok", None), ("fails", "ToolFailure"), ("crashes", "RuntimeError")],
)
def test_one_log_line_per_call(
    caplog: pytest.LogCaptureFixture, name: str, type_name: str | None
) -> None:
    test_mcp = _test_server()
    caplog.set_level(logging.INFO)
    _call(test_mcp, name, {"marker": ARGUMENT})

    records = _wrapper_records(caplog)
    assert len(records) == 1
    message = records[0].getMessage()
    assert name in message
    for secret in (ARGUMENT, "failure-message", "crash-message"):
        assert secret not in message
    if type_name is not None:
        assert type_name in message


def test_argument_validation_error_is_not_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    test_mcp = _test_server()
    caplog.set_level(logging.INFO)
    result = _call(test_mcp, "ok", {})
    assert result.isError
    assert not _wrapper_records(caplog)


def test_tool_list_unchanged_by_wrapper() -> None:
    hyper.enable_query_tool()
    registered = app.mcp._tool_manager.list_tools()
    assert all(hasattr(tool.fn, "__wrapped__") for tool in registered)

    plain = FastMCP("plain")
    for tool in registered:
        plain.add_tool(
            inspect.unwrap(tool.fn),
            name=tool.name,
            title=tool.title,
            description=tool.description,
            annotations=tool.annotations,
            structured_output=False,
        )

    wrapped_list = asyncio.run(FastMCP.list_tools(app.mcp))
    plain_list = asyncio.run(plain.list_tools())
    assert [tool.model_dump() for tool in wrapped_list] == [
        tool.model_dump() for tool in plain_list
    ]
