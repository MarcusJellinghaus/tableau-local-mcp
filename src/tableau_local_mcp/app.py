"""The FastMCP instance that every tool registers on."""

import inspect
import logging
from collections.abc import Callable
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import Icon, Tool, ToolAnnotations
from mcp_coder_utils.tool_wrapper import wrap_tool

# FastMCP(...) calls logging.basicConfig, which adds a RichHandler to the root logger unless
# the root logger has a handler already. Without this NullHandler every record appears twice
# on stderr, and with --log-file stderr still gets every record.
logging.getLogger().addHandler(logging.NullHandler())


class TableauFastMCP(FastMCP):
    """FastMCP that wraps every tool and registers it without structured output."""

    def add_tool(
        self,
        fn: Callable[..., Any],
        name: str | None = None,
        title: str | None = None,
        description: str | None = None,
        annotations: ToolAnnotations | None = None,
        icons: list[Icon] | None = None,
        meta: dict[str, Any] | None = None,
        structured_output: bool | None = None,
    ) -> None:
        """Register fn wrapped by `wrap_tool`, as a tool whose reply is sent once, as text.

        The wrapper turns a `ToolFailure` into FastMCP's `ToolError`, so the client gets
        `isError: true` with the message; other exceptions pass through and are reported
        as errors by FastMCP. It logs one line per call: tool name, duration, outcome and
        exception type name, never parameters or messages. `@mcp.tool` calls this method
        and returns the plain function, so the module functions stay unwrapped.

        Structured output is off: it would add an output schema to the tool list and send
        each reply a second time as `structuredContent`, so `structured_output` is
        ignored. The other parameters go to `FastMCP.add_tool` unchanged.
        """
        del structured_output
        wrapped = wrap_tool(fn, error_class=ToolError, name=name or fn.__name__)
        super().add_tool(
            wrapped,
            name=name,
            title=title,
            description=description,
            annotations=annotations,
            icons=icons,
            meta=meta,
            structured_output=False,
        )

    async def list_tools(self) -> list[Tool]:
        """List the tools with the compact schema and description the client gets.

        The listed tools are copies: the registered tools keep their full schema and
        docstring, and each tool's pydantic model still checks the arguments.

        Returns:
            The registered tools, each with its input schema passed through
            `_compact_schema` and its description through `_client_description`.
        """
        listed: list[Tool] = []
        for tool in await super().list_tools():
            update: dict[str, Any] = {"inputSchema": _compact_schema(tool.inputSchema)}
            if tool.description:
                update["description"] = _client_description(tool.description)
            listed.append(tool.model_copy(update=update))
        return listed


_CUT_SECTIONS = frozenset({"Args:", "Returns:", "Raises:"})


def _client_description(doc: str) -> str:
    """Return the docstring as sent to clients: dedented, without the cut sections.

    A section starts at a line that is exactly `Args:`, `Returns:` or `Raises:` and runs up
    to the next non-blank line without indentation; a blank line inside it doesn't end it.
    The parameters are described in the input schema already. Other text, such as a
    sentence starting with "Returns" or an `Examples:` block, stays. `inspect.cleandoc`
    gives the same result whether Python keeps the docstring's indentation or not.
    """
    kept: list[str] = []
    skipping = False
    for line in inspect.cleandoc(doc).splitlines():
        if line in _CUT_SECTIONS:
            skipping = True
            continue
        if skipping and (not line.strip() or line[0].isspace()):
            continue
        skipping = False
        kept.append(line)
    return "\n".join(kept).strip()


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


INSTRUCTIONS = (
    "Design and improve Tableau dashboards in local workbook files, the way a person does in "
    "Tableau. Look at data only as far as the design needs it. "
    "Edits stay in memory until tableau_save_workbook writes them. "
    "Files must lie in the project folder. "
    "Close the workbook in Tableau before editing it. "
    "Start with tableau_read_workbook_structure for .twb and .twbx, and with "
    "tableau_list_hyper_tables for .hyper, which the first tool does not accept."
)

mcp = TableauFastMCP("tableau_local_mcp", instructions=INSTRUCTIONS)
