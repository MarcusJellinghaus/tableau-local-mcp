# Step 1: Move the workbook tools to `tools/workbook.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared procedure and registration template) and this file,
> `pr_info/steps/step_1.md`. Implement only this step: move the workbook tools from
> `src/tableau_local_mcp/server.py` to `src/tableau_local_mcp/tools/workbook.py` with
> `move_symbol`, update the two test files, apply the hand edits listed here, run the checks
> and make exactly one commit. Code moves unchanged.

## Precondition

`src/tableau_local_mcp/tools/dashboards.py` and `tools/dashboard_layout.py` exist (split 6, #28).
If not, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- New: `src/tableau_local_mcp/tools/workbook.py`
- Modified: `src/tableau_local_mcp/server.py`, `tests/test_server.py`, `tests/test_round_trips.py`

## WHAT

Symbols, in this order (`symbol_names`):

```
tableau_read_workbook_structure, tableau_list_fields,
ModifyConnectionInput, tableau_modify_connection,
SaveWorkbookInput, tableau_save_workbook,
SetDatasourceCaptionInput, tableau_set_datasource_caption
```

Signatures stay unchanged, e.g. `async def tableau_save_workbook(params: SaveWorkbookInput) -> str`
and `async def tableau_list_fields(params: DatasourceSelector) -> str`.

## HOW

- Tools keep their `@mcp.tool(...)` decorators; `workbook.py` imports `mcp` from
  `tableau_local_mcp.app` and the core names it needs (`move_symbol` writes these imports).
- Header of `workbook.py`, then the docstring:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: D101, D102, D103, F841, S306, UP045
  # pylint: disable=unused-variable
  """MCP tools that read workbook structure and fields, and change, rename and save workbooks."""
  ```
- Delete the stray `from tableau_local_mcp.tools import dashboards` from `workbook.py` (it comes
  from a local variable named `dashboards` in `tableau_read_workbook_structure`).
- `server.py`:
  - Restore the registration block (template in the summary) with `workbook` added.
  - Header: remove `S306` from the `# ruff: noqa` line that holds it.
  - Remove banners: `# Tools` and `# Tool #65: Set Data Source Name/Caption`.
  - `move_symbol` drops the now unused imports (`_workbook_disk_state`, `_mtime_ns`,
    `_forget_workbook`, `shutil`, `tempfile`, `zipfile`, `datetime`, the `models_common` import).
    `_workbook_cache` stays.
- Tests (`move_symbol` rewrites the references; check the result):
  - `tests/test_server.py`: `tableau_list_fields`, `tableau_save_workbook` and
    `SaveWorkbookInput` come from `workbook` (`from tableau_local_mcp.tools import workbook`,
    no alias). Restore the `server` import that the move removes; the tool count needs it:
    ```python
    from tableau_local_mcp import app, hyper_engine, models_common, server, state  # noqa: F401
    ```
  - `tests/test_round_trips.py`: `tableau_save_workbook` and `SaveWorkbookInput` come from
    `workbook`; the now unused `server` import is removed.

## ALGORITHM

```
dry run move_symbol(server.py -> tools/workbook.py, 8 symbols); verify bodies; check git status
real move_symbol run
add header + docstring; delete stray dashboards import in workbook.py
restore registration block (+workbook); drop S306; remove 2 banners
restore server import in tests/test_server.py
format; checks; run tests/test_server.py alone once; commit
```

## DATA

No data structures change. Tools still return `str`. 80 tools registered.

## TESTS

- Changed: `tests/test_server.py`, `tests/test_round_trips.py` (imports only).
- Run `tests/test_server.py` on its own once: without the restored `server` import,
  `test_all_tools_are_registered_with_prefix_and_description` fails there.
- Snapshot test on its own, then the full suite. Slow/integration tests: none.
