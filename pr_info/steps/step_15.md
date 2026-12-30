# Step 15 (E1): tool names without `tableau_`; function name = tool name

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 "List of names" (tools) and
this file. Implement step 15 only: tests first (the recognition of tools), then the
renames, then make every check pass. One commit. Mechanical: no behaviour change.

## WHERE

- Every tool module under `src/tableau_local_mcp/tools/`: `@mcp.tool(...)` loses
  `name=`; the coroutine is renamed to the tool name (use `rename_symbol`, which updates
  the imports and calls in `tests/`)
- `tools/hyper.py`: `tableau_query_hyper` → `query_extract` (in `enable_query_tool`)
- Every text naming a tool: hints (`checks/report.py`), errors, notes, descriptions,
  `INSTRUCTIONS` in `app.py`, `docs/`, `README.md`, `tests/LLM_TEST_PLAN.md` (coverage
  table, HYP-09, SAVE-06, LOOK-10, LOOK-11, texts outside the case tables),
  `tests/llm_test_run.py`, `tests/llm_test_setups.py`
- Tests that recognise tools by prefix:
  - `tests/test_server.py`: "no tool name starts with `tableau_`; each name equals its
    function's `__name__`"; `QUERY_TOOL = "query_extract"`
  - `tests/test_project_dir.py` `_filepath_tools`: a coroutine counts when its name is a
    registered tool (`{t.name for t in app.mcp.list_tools()}`), not by prefix
  - `tests/conftest.py`: `remove_tool("query_extract")`
  - `tests/test_workbook_structure.py`: `tools.get(name)` without the prefix
- Snapshots: tool, description and reply snapshots

## WHAT

Renames (left today, right new); the 44 others only lose `tableau_`:

| Today | New |
|---|---|
| `get_field_dependencies` | `list_field_dependencies` |
| `list_hyper_tables` | `list_extract_tables` |
| `describe_hyper_table` | `describe_extract_table` |
| `query_hyper` | `query_extract` |
| `set_datasource_caption` | `modify_data_source` |
| `set_field_properties` | `modify_field` |
| `format_field` | `modify_field_format` |
| `organize_folders` | `modify_folder` |
| `add_encoding` / `remove_encoding` | `add_mark_property` / `remove_mark_property` |
| `set_color_palette` | `modify_color_palette` |
| `set_legend` | `modify_legend` |
| `set_tooltip` | `modify_tooltip` |
| `set_worksheet_format` | `modify_worksheet_format` |
| `set_axis` | `modify_axis` |
| `apply_theme` | `modify_workbook_format` |
| `add_datasource_filter` / `remove_datasource_filter` | `add_data_source_filter` / `remove_data_source_filter` |

Python helpers of a module that already carry a new tool name are renamed first, so no
two names clash. `docs/scope.md` keeps its "Until #245" sentence until step 19.

## ALGORITHM

```
for each tool: rename_symbol(function, new) ; drop name= in its decorator
grep "tableau_[a-z_]+" in src/, tests/, docs/, README → only the package name may remain
```

## DATA

Tool names as in the issue's list; descriptions and replies unchanged except tool names.

## TESTS

- `tests/test_server.py`, `test_project_dir.py`, `test_workbook_structure.py`,
  `conftest.py` as above; `tests/test_tool_snapshot.py` (`query_extract` instead of
  `tableau_query_hyper`).
- All call sites in `tests/` through `rename_symbol`.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
