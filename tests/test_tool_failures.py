"""Tools report failures by raising `ToolFailure`, which reaches the client as `isError`.

The source scan keeps `Error…` reply text and `except Exception` blocks that turn any
exception into a reply out of the package. The client table runs one failing call per tool
module through a real MCP client session.
"""

import ast
import asyncio
import pkgutil
from pathlib import Path
from typing import Any

import pytest
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import CallToolResult, TextContent

import tableau_local_mcp
import tableau_local_mcp.tools
from tableau_local_mcp import app, server  # noqa: F401
from tableau_local_mcp.tools import hyper

PACKAGE = Path(tableau_local_mcp.__file__).parent

# (module, tool name, arguments without filepath, part of the expected message)
CLIENT_CASES: list[tuple[str, str, dict[str, Any], str]] = [
    (
        "workbook",
        "tableau_set_datasource_caption",
        {"datasource_name": "Nope", "new_caption": "X"},
        "not found",
    ),
    (
        "workbook_check",
        "tableau_check_workbook",
        {"filepath": "missing.twb"},
        "File not found",
    ),
    (
        "hyper",
        "tableau_list_hyper_tables",
        {"filepath": "missing.hyper"},
        "File not found",
    ),
    (
        "hyper",
        "tableau_query_hyper",
        {"filepath": "missing.hyper", "sql": "DELETE FROM t"},
        "Query refused",
    ),
    (
        "dashboards",
        "tableau_modify_dashboard",
        {"dashboard_name": "Nope", "new_name": "X"},
        "not found",
    ),
    (
        "dashboard_items",
        "tableau_add_dashboard_item",
        {"dashboard_name": "Nope", "item_type": "vertical_container"},
        "not found",
    ),
    (
        "dashboard_tree",
        "tableau_modify_dashboard_layout",
        {"dashboard_name": "Nope", "layout": {}},
        "not found",
    ),
    (
        "actions",
        "tableau_remove_action",
        {"action_name": "Nope"},
        "not found",
    ),
    (
        "worksheets_create",
        "tableau_duplicate_worksheet",
        {"source_worksheet": "Nope", "new_name": "X"},
        "not found",
    ),
    (
        "worksheets_manage",
        "tableau_modify_worksheet",
        {"worksheet_name": "Nope", "new_name": "X"},
        "not found",
    ),
    (
        "worksheet_shelves",
        "tableau_modify_shelves",
        {"worksheet_name": "Nope", "swap": True},
        "not found",
    ),
    (
        "worksheets_combo",
        "tableau_create_combo_chart",
        {
            "worksheet_name": "Combo",
            "dimensions": ["Nope"],
            "measure_1": "Nope",
            "measure_2": "Nope",
        },
        "could not be resolved",
    ),
    (
        "calc_fields",
        "tableau_remove_calculated_field",
        {"field_name": "Nope"},
        "not found",
    ),
    (
        "calc_fields",
        "tableau_add_calculated_field",
        {"field_name": "Word", "formula": "REGEXP_MATCH([Region], '\b')"},
        "\\u0008",
    ),
    (
        "field_organization",
        "tableau_add_alias",
        {"field_name": "Nope", "aliases": {"a": "b"}},
        "not found",
    ),
    (
        "field_properties",
        "tableau_set_field_properties",
        {"field_name": "Nope", "hidden": True},
        "not found",
    ),
    (
        "field_dependencies",
        "tableau_get_field_dependencies",
        {"filepath": "missing.twb", "field_name": "Region"},
        "File not found",
    ),
    (
        "groups_bins",
        "tableau_add_bin",
        {"field_name": "Nope", "bin_size": 10},
        "not found",
    ),
    (
        "sets",
        "tableau_remove_set",
        {"set_name": "Nope"},
        "not found",
    ),
    (
        "parameters",
        "tableau_remove_parameter",
        {"param_name": "Nope"},
        "No parameters found",
    ),
    (
        "custom_sql",
        "tableau_list_custom_sql",
        {"filepath": "missing.twb"},
        "File not found",
    ),
    (
        "filters",
        "tableau_list_filters",
        {"worksheet_name": "Nope"},
        "not found",
    ),
    (
        "filters_datasource",
        "tableau_add_datasource_filter",
        {"field_name": "Nope", "include_values": ["East"]},
        "not found",
    ),
    (
        "filters_worksheet",
        "tableau_remove_worksheet_filter",
        {"worksheet_name": "Nope"},
        "not found",
    ),
    (
        "sorts",
        "tableau_add_sort",
        {"worksheet_name": "Nope", "field_name": "Region"},
        "not found",
    ),
    (
        "encodings",
        "tableau_remove_encoding",
        {"worksheet_name": "Nope", "encoding_type": "color"},
        "not found",
    ),
    (
        "color_palette",
        "tableau_set_color_palette",
        {"worksheet_name": "Nope", "mark_color": "#4e79a7"},
        "not found",
    ),
    (
        "formatting",
        "tableau_set_axis",
        {"worksheet_name": "Nope"},
        "No axis changes specified.",
    ),
    (
        "themes",
        "tableau_apply_theme",
        {"theme_name": "Plain"},
        "No theme properties were provided.",
    ),
    (
        "tooltips",
        "tableau_list_tooltips",
        {"worksheet_name": "Nope"},
        "not found",
    ),
    (
        "annotations",
        "tableau_remove_reference_line",
        {"worksheet_name": "Nope"},
        "not found",
    ),
    (
        "describe_workbook",
        "tableau_describe_workbook",
        {"name": "Nope"},
        "is no worksheet, dashboard or story",
    ),
    (
        "workbook_create",
        "tableau_create_workbook",
        {"filepath": "new.twbx", "csv_path": "missing.csv"},
        "File not found",
    ),
]


SCANNED = [
    pytest.param(path, id=path.relative_to(PACKAGE).as_posix())
    for path in sorted(PACKAGE.rglob("*.py"))
]


def _error_literals(tree: ast.AST) -> list[int]:
    """Line numbers of string literals and f-strings that start with `Error`."""
    in_fstring = {
        id(part)
        for node in ast.walk(tree)
        if isinstance(node, ast.JoinedStr)
        for part in node.values
    }
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            first = node.values[0] if node.values else None
            text = first.value if isinstance(first, ast.Constant) else None
        elif isinstance(node, ast.Constant) and id(node) not in in_fstring:
            text = node.value
        else:
            continue
        if isinstance(text, str) and text.startswith("Error"):
            found.add(node.lineno)
    return sorted(found)


def _exception_handlers_returning(tree: ast.AST) -> list[int]:
    """Line numbers of `except Exception` handlers that contain a `return`."""
    found: list[int] = []
    for handler in ast.walk(tree):
        if not isinstance(handler, ast.ExceptHandler):
            continue
        caught = handler.type
        types = caught.elts if isinstance(caught, ast.Tuple) else [caught]
        names = {node.id for node in types if isinstance(node, ast.Name)}
        if "Exception" in names and any(
            isinstance(node, ast.Return) for node in ast.walk(handler)
        ):
            found.append(handler.lineno)
    return found


def _parse(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


@pytest.mark.parametrize("path", SCANNED)
def test_no_error_text(path: Path) -> None:
    """No string literal starts with `Error`: failures are raised, not returned as text."""
    name = path.relative_to(PACKAGE).as_posix()
    found = [f"{name}:{line}" for line in _error_literals(_parse(path))]
    assert not found, found


@pytest.mark.parametrize("path", SCANNED)
def test_no_except_exception_returns_text(path: Path) -> None:
    """No `except Exception` block returns: unexpected exceptions must propagate."""
    name = path.relative_to(PACKAGE).as_posix()
    found = [f"{name}:{line}" for line in _exception_handlers_returning(_parse(path))]
    assert not found, found


def test_scan_finds_error_text_and_returning_handlers() -> None:
    """The scan helpers report what they look for, so an empty result means something."""
    tree = ast.parse(
        "def f(x):\n"
        "    try:\n"
        "        return 'ok'\n"
        "    except (ValueError, Exception):\n"
        "        return f'Error: {x}'\n"
        "    except Exception:\n"
        "        raise\n"
        "\n"
        "A = 'Error'\n"
        "B = f'{A} Error'\n"
        "C = 'No Error'\n"
    )
    assert _error_literals(tree) == [5, 9]
    assert _exception_handlers_returning(tree) == [4]


def _text(result: CallToolResult) -> str:
    """Join the TextContent blocks of a result."""
    return "\n".join(
        block.text for block in result.content if isinstance(block, TextContent)
    )


@pytest.mark.parametrize(("module", "tool", "args", "expected"), CLIENT_CASES)
def test_failure_reaches_client_as_error(
    twb_path: Path, module: str, tool: str, args: dict[str, Any], expected: str
) -> None:
    """A failing call of each tool module reaches the client with `isError` set."""
    del module
    if tool == "tableau_query_hyper":
        hyper.enable_query_tool()

    async def run() -> CallToolResult:
        async with create_connected_server_and_client_session(app.mcp) as session:
            return await session.call_tool(
                tool, {"params": {"filepath": str(twb_path), **args}}
            )

    result = asyncio.run(run())

    assert result.isError, _text(result)
    assert expected in _text(result)


def test_every_tool_module_has_a_client_case() -> None:
    modules = {
        info.name for info in pkgutil.iter_modules(tableau_local_mcp.tools.__path__)
    }
    assert modules <= {row[0] for row in CLIENT_CASES}
