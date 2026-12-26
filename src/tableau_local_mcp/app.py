"""The FastMCP instance that every tool registers on."""

import logging
from collections.abc import Callable
from typing import Any

from mcp.server.fastmcp import FastMCP

# FastMCP(...) calls logging.basicConfig, which adds a RichHandler to the root logger unless
# the root logger has a handler already. Without this NullHandler every record appears twice
# on stderr, and with --log-file stderr still gets every record.
logging.getLogger().addHandler(logging.NullHandler())


class TableauFastMCP(FastMCP):
    """FastMCP that registers every tool without structured output."""

    def add_tool(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        """Register fn as a tool whose reply is sent once, as text only.

        Structured output would add an output schema to the tool list and send each reply a
        second time as `structuredContent`.
        """
        kwargs["structured_output"] = False
        super().add_tool(fn, *args, **kwargs)


mcp = TableauFastMCP("tableau_local_mcp")
