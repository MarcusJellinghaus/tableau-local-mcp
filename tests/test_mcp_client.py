"""Tools called through an in-memory MCP client session, so the FastMCP layer is exercised.

Covers tool registration, the `{"params": ...}` argument wrapping and validation errors
reaching the client as `isError=True`.
"""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import CallToolResult, ListToolsResult, TextContent, Tool

from tableau_local_mcp import app, server  # noqa: F401
from tableau_local_mcp.tools import hyper

EXPECTED_TOOL_COUNT = 81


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


def _list_tools() -> ListToolsResult:
    """List the tools through an in-memory client session."""

    async def run() -> ListToolsResult:
        async with create_connected_server_and_client_session(app.mcp) as session:
            return await session.list_tools()

    return asyncio.run(run())


def test_list_tools() -> None:
    assert len(_list_tools().tools) == EXPECTED_TOOL_COUNT


def test_list_tools_with_sql_queries() -> None:
    hyper.enable_query_tool()
    tools = _list_tools().tools
    assert len(tools) == EXPECTED_TOOL_COUNT + 1
    assert "tableau_query_hyper" in [tool.name for tool in tools]


def test_tools_have_no_output_schema() -> None:
    hyper.enable_query_tool()
    assert all(tool.outputSchema is None for tool in _list_tools().tools)


def _input_properties(tool: Tool) -> dict[str, Any]:
    """Return the properties of the input model that the tool's `params` refers to."""
    schema = tool.inputSchema
    ref: str = schema["properties"]["params"]["$ref"]
    model = schema["$defs"][ref.rsplit("/", 1)[-1]]
    properties: dict[str, Any] = model["properties"]
    return properties


def _generated_entries(node: Any, path: str = "", is_def: bool = False) -> list[str]:
    """Return the paths of `title` keys and of `description` keys on `$defs` entries."""
    found: list[str] = []
    if isinstance(node, list):
        for index, item in enumerate(node):
            found += _generated_entries(item, f"{path}[{index}]")
    elif isinstance(node, dict):
        for key, value in node.items():
            if key in ("properties", "$defs"):
                for name, schema in value.items():
                    found += _generated_entries(
                        schema, f"{path}/{key}/{name}", is_def=key == "$defs"
                    )
            elif key == "title" or (key == "description" and is_def):
                found.append(f"{path}/{key}")
            elif key != "default":
                found += _generated_entries(value, f"{path}/{key}")
    return found


def test_no_generated_titles_or_model_descriptions() -> None:
    hyper.enable_query_tool()
    found = {
        tool.name: entries
        for tool in _list_tools().tools
        if (entries := _generated_entries(tool.inputSchema))
    }
    assert not found


def test_parameters_named_title_and_description_stay() -> None:
    tools = {tool.name: tool for tool in _list_tools().tools}
    for name in (
        "tableau_create_dashboard",
        "tableau_modify_dashboard",
        "tableau_create_worksheet",
        "tableau_modify_worksheet",
        "tableau_set_axis",
    ):
        assert "title" in _input_properties(tools[name]), name
    assert "description" in _input_properties(tools["tableau_set_field_description"])


def test_listed_schemas_offer_no_null() -> None:
    hyper.enable_query_tool()
    found = [
        tool.name
        for tool in _list_tools().tools
        if '{"type":"null"}'
        in (text := json.dumps(tool.inputSchema, separators=(",", ":")))
        or '"default":null' in text
    ]
    assert not found


def test_descriptions_have_no_cut_sections() -> None:
    hyper.enable_query_tool()
    tools = _list_tools().tools
    assert all(tool.description for tool in tools)
    found = [
        tool.name
        for tool in tools
        if any(
            line.strip() in ("Args:", "Returns:", "Raises:")
            for line in (tool.description or "").splitlines()
        )
    ]
    assert not found


WORKBOOK_PATH_TEXT = "Workbook path, relative to the project folder"
HYPER_PATH_TEXT = "Path to a .hyper or .twbx file, relative to the project folder"
HYPER_TOOLS = {
    "tableau_list_hyper_tables",
    "tableau_describe_hyper_table",
    "tableau_query_hyper",
}


def test_filepath_descriptions() -> None:
    hyper.enable_query_tool()
    found = {
        tool.name: props["filepath"].get("description")
        for tool in _list_tools().tools
        if "filepath" in (props := _input_properties(tool))
    }
    expected = {
        name: HYPER_PATH_TEXT if name in HYPER_TOOLS else WORKBOOK_PATH_TEXT
        for name in found
    }
    assert found == expected
    assert found.keys() >= HYPER_TOOLS


def test_describe_hyper_table_does_not_mention_sql() -> None:
    tools = {tool.name: tool for tool in _list_tools().tools}
    assert "SQL" not in (tools["tableau_describe_hyper_table"].description or "")


def test_save_description_names_changed_or_removed_file() -> None:
    tools = {tool.name: tool for tool in _list_tools().tools}
    text = " ".join((tools["tableau_save_workbook"].description or "").split())
    assert (
        "If the file was changed or removed on disk since it was read, "
        "the save is refused and the edits are discarded."
    ) in text


# Characters of all tool descriptions plus input schemas as compact JSON, as listed to a
# client with the SQL query tool enabled; names, annotations and output schemas don't count.
# The limit started as the measured size plus 5%. An issue that adds text on purpose
# raises it in the same PR.
# 89,000 while tableau_set_field_properties sits next to the five tools it replaces;
# back to 88,000 once they are removed.
TOOL_LIST_LIMIT = 89_000


def _tool_list_size(tools: list[Tool]) -> int:
    """Characters of all descriptions plus input schemas as compact JSON."""
    return sum(
        len(tool.description or "")
        + len(json.dumps(tool.inputSchema, separators=(",", ":")))
        for tool in tools
    )


def test_tool_list_size_budget() -> None:
    hyper.enable_query_tool()
    tools = _list_tools().tools
    assert len(tools) == EXPECTED_TOOL_COUNT + 1
    assert _tool_list_size(tools) <= TOOL_LIST_LIMIT


def test_explicit_null_still_works(twb_path: Path) -> None:
    result = _call(
        "tableau_list_fields", {"filepath": str(twb_path), "datasource_name": None}
    )
    assert not result.isError
    assert "Amount" in _text(result)


def test_reply_has_no_structured_copy(twb_path: Path) -> None:
    result = _call("tableau_list_fields", {"filepath": str(twb_path)})
    assert not result.isError
    assert "Amount" in _text(result)
    assert result.structuredContent is None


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


def test_validation_error_reaches_client() -> None:
    result = _call("tableau_list_fields", {"filepath": ""})
    assert result.isError


def test_log_file_holds_no_tool_parameters(
    tmp_path: Path,
    credit_limit_hyper: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(app.mcp, "run", lambda **kwargs: None)
    # A <connection> is needed so the username reaches the tool's write path.
    twb_path = tmp_path / "connection.twb"
    twb_path.write_text(
        "<?xml version='1.0' encoding='utf-8'?>\n"
        "<workbook version='18.1'><datasources>"
        "<datasource caption='Sales' name='federated.sales'>"
        "<connection class='federated' />"
        "</datasource></datasources></workbook>",
        encoding="utf-8",
    )
    log_file = tmp_path / "server.log"
    server.main(
        [
            "--project-dir",
            str(tmp_path),
            "--allow-sql-queries",
            "--log-level",
            "debug",
            "--log-file",
            str(log_file),
        ]
    )

    ok = _call(
        "tableau_query_hyper",
        {"filepath": str(credit_limit_hyper), "sql": 'SELECT 1 AS "marker_sql_ok"'},
    )
    failed = _call(
        "tableau_query_hyper",
        {
            "filepath": str(credit_limit_hyper),
            "sql": 'SELECT * FROM "marker_missing_table"',
        },
    )
    modified = _call(
        "tableau_modify_connection",
        {"filepath": str(twb_path), "username": "marker_user"},
    )

    # Each call must reach its tool code, or the log check below proves nothing.
    assert not ok.isError
    assert "marker_sql_ok" in _text(ok)
    assert failed.isError
    assert 'table "marker_missing_table" does not exist' in _text(failed)
    assert not modified.isError
    assert _text(modified).startswith("Modified connection")
    assert "username changed" in _text(modified)

    log = log_file.read_text(encoding="utf-8")
    assert "Starting tableau-local-mcp" in log
    assert "CallToolRequest" in log
    for marker in ("marker_sql_ok", "marker_missing_table", "marker_user"):
        assert marker not in log
