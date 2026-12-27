"""Guard test: every MCP tool's input schema and annotations match a fixed snapshot.

`description` and `title` keys are stripped from input schemas; tool descriptions and
output schemas are not part of the snapshot. The snapshot holds every tool, including
`tableau_query_hyper`, so it is generated with SQL queries enabled, as
`test_tools_match_snapshot` does. Regenerate `tool_snapshot.json` with
`UPDATE_TOOL_SNAPSHOT=1`, review the diff, then rerun without the variable.

The server instructions, tool descriptions and parameter descriptions are guarded by a
second snapshot, `description_snapshot.json`, so wording changes and interface changes
show up in separate diffs. The same variable regenerates it.
"""

import asyncio
import copy
import json
import os
from pathlib import Path
from typing import Any

import pytest

from tableau_local_mcp import app, server  # noqa: F401
from tableau_local_mcp.tools import hyper

SNAPSHOT = Path(__file__).with_name("tool_snapshot.json")
DESCRIPTION_SNAPSHOT = Path(__file__).with_name("description_snapshot.json")

_ANNOTATION_KEYS = {"description", "title"}


def _strip(node: Any) -> Any:
    """Drop 'description' and 'title' keys recursively; keys under 'properties' are parameter names and stay."""
    if isinstance(node, dict):
        stripped: dict[str, Any] = {}
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                # Keys here are parameter names, which may be "title".
                stripped[key] = {name: _strip(schema) for name, schema in value.items()}
            elif key not in _ANNOTATION_KEYS:
                stripped[key] = _strip(value)
        return stripped
    if isinstance(node, list):
        return [_strip(item) for item in node]
    return node


def _current() -> dict[str, Any]:
    """{tool name: {"inputSchema": stripped schema, "annotations": dict or None}} from app.mcp.list_tools()."""
    tools = asyncio.run(app.mcp.list_tools())
    return {
        tool.name: {
            "inputSchema": _strip(tool.inputSchema),
            "annotations": tool.annotations.model_dump(exclude_none=True)
            if tool.annotations
            else None,
        }
        for tool in tools
    }


def _snapshot() -> dict[str, Any]:
    snapshot: dict[str, Any] = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    return snapshot


def _match_snapshot(path: Path, current: dict[str, Any]) -> None:
    """Compare current with the JSON file; with UPDATE_TOOL_SNAPSHOT=1 write it and fail."""
    if os.environ.get("UPDATE_TOOL_SNAPSHOT") == "1":
        path.write_text(
            json.dumps(current, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        pytest.fail(
            f"Wrote tests/{path.name}: review the diff, then rerun without UPDATE_TOOL_SNAPSHOT."
        )
    assert current == json.loads(path.read_text(encoding="utf-8"))


def test_tools_match_snapshot() -> None:
    hyper.enable_query_tool()
    _match_snapshot(SNAPSHOT, _current())


def test_tools_match_snapshot_without_sql_queries() -> None:
    expected = _snapshot()
    del expected["tableau_query_hyper"]
    assert _current() == expected


def _parameter_descriptions(schema: dict[str, Any]) -> dict[str, str | None]:
    """{"Model.field": description or None} for every property of the schema's $defs.

    The outer `params` property sits outside $defs and is skipped.
    """
    descriptions: dict[str, str | None] = {}
    for model, definition in schema.get("$defs", {}).items():
        for field, field_schema in definition.get("properties", {}).items():
            descriptions[f"{model}.{field}"] = field_schema.get("description")
    return descriptions


def test_every_parameter_has_a_description() -> None:
    hyper.enable_query_tool()
    missing = [
        f"{tool.name}: {key}"
        for tool in asyncio.run(app.mcp.list_tools())
        for key, text in _parameter_descriptions(tool.inputSchema).items()
        if not text
    ]
    assert missing == []


def _descriptions() -> dict[str, Any]:
    """The instructions, tool descriptions and parameter descriptions clients get."""
    return {
        "instructions": app.mcp.instructions,
        "tools": {
            tool.name: {
                "description": tool.description,
                "parameters": _parameter_descriptions(tool.inputSchema),
            }
            for tool in asyncio.run(app.mcp.list_tools())
        },
    }


def test_descriptions_match_snapshot() -> None:
    hyper.enable_query_tool()
    _match_snapshot(DESCRIPTION_SNAPSHOT, _descriptions())


def test_strip_keeps_parameter_named_title() -> None:
    schema = {
        "title": "Model",
        "description": "d",
        "properties": {
            "title": {"title": "Title", "description": "t", "type": "string"}
        },
        "$defs": {"Zone": {"title": "Zone", "properties": {}}},
    }
    assert _strip(schema) == {
        "properties": {"title": {"type": "string"}},
        "$defs": {"Zone": {"properties": {}}},
    }


def test_schema_change_breaks_snapshot() -> None:
    """A changed constraint in the raw schema survives _strip and no longer matches the snapshot."""
    tools = {tool.name: tool for tool in asyncio.run(app.mcp.list_tools())}
    raw = copy.deepcopy(tools["tableau_save_workbook"].inputSchema)
    raw["$defs"]["SaveWorkbookInput"]["properties"]["filepath"]["minLength"] = 2
    expected = _strip(
        json.loads(SNAPSHOT.read_text(encoding="utf-8"))["tableau_save_workbook"][
            "inputSchema"
        ]
    )
    assert _strip(raw) != expected
