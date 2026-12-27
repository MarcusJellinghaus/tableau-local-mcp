"""The wrapper applied at registration: `isError`, one log line per call, limits, tool list.

Every tool registered on `TableauFastMCP` goes through `wrap_tool`, so a `ToolFailure`
reaches the client as `isError: true`, each call logs one line without parameters or
messages, a long reply is cut and ends with a hint, and a long error message is cut.
"""

import asyncio
import inspect
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import CallToolResult, TextContent
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import app, server  # noqa: F401
from tableau_local_mcp.app import _CHANGE_HINT, _READ_HINT, TableauFastMCP
from tableau_local_mcp.tools import calc_fields, hyper

WRAPPER_LOGGER = "mcp_coder_utils.tool_wrapper"
ARGUMENT = "argument-marker"


async def _ok(marker: str) -> str:
    return f"ok {len(marker)}"


async def _fails(marker: str) -> str:
    raise ToolFailure("failure-message")


async def _crashes(marker: str) -> str:
    raise RuntimeError("crash-message")


async def _fails_long(marker: str) -> str:
    raise ToolFailure("x" * 10_000)


def _test_server() -> TableauFastMCP:
    """Return a fresh server with the tools `ok`, `fails`, `crashes` and `fails_long`."""
    test_mcp = TableauFastMCP("test")
    test_mcp.add_tool(_ok, name="ok")
    test_mcp.add_tool(_fails, name="fails")
    test_mcp.add_tool(_crashes, name="crashes")
    test_mcp.add_tool(_fails_long, name="fails_long")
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


def test_long_tool_failure_is_cut() -> None:
    result = _call(_test_server(), "fails_long", {"marker": ARGUMENT})
    assert result.isError
    prefix = "Error executing tool fails_long: "
    text = _text(result)
    assert text.startswith(prefix)
    message = text[len(prefix) :]
    assert len(message) == 4_000
    assert message.endswith(" [message truncated: 10000 chars]")


def _long_formula_workbook(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> Path:
    """Write BASE_TWB with a 1,200-line formula for Profit Ratio, in the cache."""
    path = write_twb(BASE_TWB)
    formula = (
        "\n".join(f"// line {i} " + "x" * 30 for i in range(1_200)) + "\nSUM([Amount])"
    )
    run_tool(
        calc_fields.tableau_modify_calculated_field,
        calc_fields.ModifyCalculatedFieldInput,
        filepath=str(path),
        field_name="Profit Ratio",
        new_formula=formula,
    )
    return path


def test_reading_tool_reply_is_cut_with_read_hint(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = _long_formula_workbook(write_twb, run_tool)
    result = _call(
        app.mcp,
        "tableau_list_calculated_fields",
        {"params": {"filepath": str(path), "name": "Profit Ratio"}},
    )
    assert not result.isError
    text = _text(result)
    assert len(text) <= 24_000
    assert "chars omitted" in text
    assert text.splitlines()[-1] == _READ_HINT


def test_changing_tool_reply_is_cut_with_change_hint(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = _long_formula_workbook(write_twb, run_tool)
    result = _call(
        app.mcp,
        "tableau_modify_calculated_field",
        {
            "params": {
                "filepath": str(path),
                "field_name": "Profit Ratio",
                "new_formula": "SUM([Amount])",
            }
        },
    )
    assert not result.isError
    text = _text(result)
    assert len(text) <= 24_000
    assert text.splitlines()[-1] == _CHANGE_HINT


def test_query_hyper_reply_is_cut_by_lines(credit_limit_hyper: Path) -> None:
    hyper.enable_query_tool()
    result = _call(
        app.mcp,
        "tableau_query_hyper",
        {
            "params": {
                "filepath": str(credit_limit_hyper),
                "sql": "SELECT generate_series(1, 5000) AS n",
                "limit": 5000,
            }
        },
    )
    assert not result.isError
    lines = _text(result).splitlines()
    assert len(lines) <= 1_000
    assert any("lines /" in line for line in lines)
    assert lines[-1] == _READ_HINT
    assert lines[-2].startswith("5000 rows")
