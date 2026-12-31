"""Every tool carries all four MCP labels; readOnlyHint and idempotentHint match its behaviour."""

import asyncio
import contextlib
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.all_cases import CASES
from schema_cases.schema_case import run_call, start_case

from tableau_local_mcp import app, server, state  # noqa: F401
from tableau_local_mcp.tools import hyper
from tableau_local_mcp.workbook_io import _check_path


def test_every_tool_has_all_labels_and_read_only_matches(
    modifying_tools: dict[str, Any],
) -> None:
    hyper.enable_query_tool()
    tools = asyncio.run(app.mcp.list_tools())
    for tool in tools:
        labels = tool.annotations
        assert labels is not None, tool.name
        hints = (
            labels.readOnlyHint,
            labels.destructiveHint,
            labels.idempotentHint,
            labels.openWorldHint,
        )
        assert None not in hints, tool.name
        # These write to disk directly, without _store_workbook(.
        writing = ("tableau_save_workbook", "tableau_create_workbook")
        expected = tool.name not in modifying_tools and tool.name not in writing
        assert labels.readOnlyHint == expected, tool.name


def test_idempotent_hint_matches_a_double_call(tmp_path: Path) -> None:
    """A second identical call leaves the cached XML unchanged exactly when idempotentHint is set.

    A tool counts as idempotent only if every one of its schema cases is; a second call
    that fails counts by its effect on the XML, as a client retry would.
    """
    unchanged: dict[str, bool] = {}
    for i, case in enumerate(CASES):
        path = tmp_path / str(i) / "case.twb"
        filepath = start_case(case, path)
        args = {**filepath, **case.args}
        run_call(case.tool, case.model, args)
        first = etree.tostring(state.context.workbooks[_check_path(str(path))])
        with contextlib.suppress(ToolFailure):
            run_call(case.tool, case.model, args)
        second = etree.tostring(state.context.workbooks[_check_path(str(path))])
        name = case.tool.__name__
        unchanged[name] = unchanged.get(name, True) and first == second
    idempotent = {
        tool.name: tool.annotations is not None and tool.annotations.idempotentHint
        for tool in asyncio.run(app.mcp.list_tools())
    }
    assert unchanged == {name: idempotent[name] for name in unchanged}


@pytest.mark.parametrize(
    "name", ["tableau_modify_worksheet", "tableau_modify_dashboard"]
)
def test_settings_tool_is_idempotent_and_not_destructive(name: str) -> None:
    """It changes settings only and removes nothing; repeating a call changes nothing."""
    tools = {tool.name: tool for tool in asyncio.run(app.mcp.list_tools())}
    labels = tools[name].annotations
    assert labels is not None
    assert (labels.idempotentHint, labels.destructiveHint) == (True, False)
