# Step 3 — `tableau_query_hyper` registered only with `--allow-sql-queries`

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #71 (Constraints, "Registration and tests"), then
> implement `pr_info/steps/step_3.md`: write the tests first, then the code, so they pass. One commit.

## WHERE

- `src/tableau_local_mcp/state.py`
- `src/tableau_local_mcp/tools/hyper.py`
- `src/tableau_local_mcp/server.py`
- `tests/conftest.py`
- `tests/test_server.py`, `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`,
  `tests/test_project_dir.py`, `tests/tools/test_hyper.py`

## WHAT

```python
# state.py, ServerContext
allow_sql_queries: bool = False  # True once enable_query_tool() registered tableau_query_hyper

# tools/hyper.py
def enable_query_tool() -> None:
    """Register tableau_query_hyper and mark SQL as enabled; main() calls it for --allow-sql-queries."""
```

## HOW

- `state.py`: new field; `clear()` docstring: "project_dir and allow_sql_queries are kept".
- `tools/hyper.py`:
  - Remove `@mcp.tool(...)` from `tableau_query_hyper`. Move its `ToolAnnotations(...)` unchanged
    into `enable_query_tool`.
  - `enable_query_tool`: `context.allow_sql_queries = True`, then
    `mcp.add_tool(tableau_query_hyper, name="tableau_query_hyper", annotations=ToolAnnotations(...))`.
    The `add_tool` call references the function, so vulture sees it used.
  - Import `from tableau_local_mcp.state import context`.
  - `tableau_list_hyper_tables`: docstring no longer names `tableau_query_hyper`; the closing hint
    names it only when `context.allow_sql_queries`.
  - `tableau_describe_hyper_table`: the closing hint about `tableau_query_hyper` is added only when
    `context.allow_sql_queries`.
- `server.py`: `parser.add_argument("--allow-sql-queries", action="store_true", help=...)`. Help:
  registers `tableau_query_hyper`; a query must be one SELECT or WITH and may not name `external`
  or use a `U&` escape; this check is not a complete sandbox, so leave the flag off unless needed.
  After the project folder is set: `if args.allow_sql_queries: hyper.enable_query_tool()`.
- `tests/conftest.py`, `fresh_context`: before the test set `allow_sql_queries = False`; after it,
  set it to `False` again and `with contextlib.suppress(ToolError): app.mcp.remove_tool("tableau_query_hyper")`
  (`ToolError` from `mcp.server.fastmcp.exceptions`).

## ALGORITHM

```
main(argv):
    ... parse, check and set project_dir (unchanged)
    if args.allow_sql_queries:
        hyper.enable_query_tool()
    mcp.run(transport="stdio")
```

## DATA

- Tool list: 79 tools by default, 80 after `enable_query_tool()`.
- Hint suffixes in the list/describe replies depend on `context.allow_sql_queries`.

## TESTS

- `tests/test_server.py`:
  - `test_all_tools_are_registered_with_prefix_and_description`: 79 tools, no
    `tableau_query_hyper`, and no tool description contains `tableau_query_hyper` (covers the
    `tableau_list_hyper_tables` docstring, which is sent to the client). New `..._with_sql_queries`: after `hyper_tools.enable_query_tool()`,
    80 tools including it.
  - `test_main_with_allow_sql_queries_registers_query_tool`: `mcp.run` patched as in the existing
    test; `server.main(["--project-dir", str(tmp_path), "--allow-sql-queries"])`; the tool is listed
    and `state.context.allow_sql_queries` is True. The existing `main` test asserts the tool is not
    listed.
- `tests/test_mcp_client.py`: `test_list_tools` → 79; new `test_list_tools_with_sql_queries` → 80.
- `tests/test_tool_snapshot.py`:
  - `test_tools_match_snapshot`: calls `enable_query_tool()`, compares the whole snapshot, and holds
    the `UPDATE_TOOL_SNAPSHOT=1` branch. Module docstring: regenerate with the tool enabled, which
    this test does.
  - New `test_tools_match_snapshot_without_sql_queries`: the snapshot minus `tableau_query_hyper`.
- `tests/test_project_dir.py`, `test_all_tools_with_a_filepath_refuse_outside_paths`: call
  `hyper.enable_query_tool()` first.
- `tests/tools/test_hyper.py`, `test_hints_name_query_tool_only_when_enabled`: list and describe
  `credit_limit_hyper` (schema `public`) without the flag → `tableau_query_hyper` not in either
  reply; after `enable_query_tool()` → in both.

Slow or integration tests: none.
