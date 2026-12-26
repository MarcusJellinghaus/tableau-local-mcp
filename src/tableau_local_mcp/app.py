"""The FastMCP instance that every tool registers on."""

import logging
from collections.abc import Callable
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import Tool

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

    async def list_tools(self) -> list[Tool]:
        """List the tools with the compact schema the client gets.

        The listed tools are copies: the registered tools keep their full schema, and each
        tool's pydantic model still checks the arguments.

        Returns:
            The registered tools, each with its input schema passed through
            `_compact_schema`.
        """
        return [
            tool.model_copy(update={"inputSchema": _compact_schema(tool.inputSchema)})
            for tool in await super().list_tools()
        ]


def _compact_schema(node: Any, is_def: bool = False) -> Any:
    """Return a copy of a JSON schema node without generated entries.

    Drops every `title` and, on a `$defs` entry, its `description` (the input model's
    docstring). Drops `"default": null` and the `{"type": "null"}` alternative of an
    `anyOf`; a single remaining alternative moves up into the node. Optional parameters are
    then listed without `null`, and a client leaves them out instead. Keys under
    `properties` and `$defs` are names and always stay; other `default` values are data and
    are kept as they are. New dicts and lists are built throughout, so the node passed in is
    never changed.
    """
    if isinstance(node, list):
        return [_compact_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    compact: dict[str, Any] = {}
    for key, value in node.items():
        if key in ("properties", "$defs"):
            compact[key] = {
                name: _compact_schema(schema, is_def=key == "$defs")
                for name, schema in value.items()
            }
        elif key == "title" or (key == "description" and is_def):
            continue
        elif key == "default":
            if value is not None:
                compact[key] = value
        else:
            compact[key] = _compact_schema(value)
    if "anyOf" in compact:
        alternatives = [alt for alt in compact["anyOf"] if alt != {"type": "null"}]
        if len(alternatives) == 1:
            del compact["anyOf"]
            compact = {**alternatives[0], **compact}
        else:
            compact["anyOf"] = alternatives
    return compact


mcp = TableauFastMCP("tableau_local_mcp")
