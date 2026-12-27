"""The server instructions and the tool descriptions, as an MCP client gets them."""

import asyncio

from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import InitializeResult

from tableau_local_mcp import app, server  # noqa: F401

MISSION = (
    "Design and improve Tableau dashboards in local workbook files, the way a person does in "
    "Tableau. Look at data only as far as the design needs it."
)


def _initialize() -> InitializeResult:
    """Return the initialize result of an in-memory client session."""

    async def run() -> InitializeResult:
        async with create_connected_server_and_client_session(app.mcp) as session:
            return await session.initialize()

    return asyncio.run(run())


def test_instructions_are_sent() -> None:
    instructions = _initialize().instructions
    assert instructions is not None
    assert instructions.startswith(MISSION)
    for tool in (
        "tableau_save_workbook",
        "tableau_create_workbook",
        "tableau_read_workbook_structure",
        "tableau_list_hyper_tables",
    ):
        assert tool in instructions


def test_no_description_mentions_saving() -> None:
    tools = asyncio.run(app.mcp.list_tools())
    mentioning = [
        tool.name
        for tool in tools
        if tool.name != "tableau_save_workbook"
        and "tableau_save_workbook" in (tool.description or "")
    ]
    assert not mentioning
