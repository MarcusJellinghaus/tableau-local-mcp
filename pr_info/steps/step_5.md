# Step 5: Move the worksheet filter tools to `tools/filters_worksheet.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared procedure and registration template) and this file,
> `pr_info/steps/step_5.md`. Implement only this step: move the worksheet filter tools from
> `src/tableau_local_mcp/server.py` to `src/tableau_local_mcp/tools/filters_worksheet.py` with
> `move_symbol`, apply the hand edits listed here, run the checks and make exactly one commit.
> Code moves unchanged.

## WHERE

- New: `src/tableau_local_mcp/tools/filters_worksheet.py`
- Modified: `src/tableau_local_mcp/server.py`
- Not touched: `src/tableau_local_mcp/tools/filters.py`

## WHAT

Symbols, in this order:

```
AddWorksheetFilterInput, tableau_add_worksheet_filter,
RemoveWorksheetFilterInput, tableau_remove_worksheet_filter,
AddRelativeDateFilterInput, tableau_add_relative_date_filter
```

Signatures unchanged: `async def tableau_<verb>_<object>(params: <Model>) -> str`.

## HOW

- Header and docstring of `filters_worksheet.py`:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: D101, D103, DOC201, F541, UP006, UP035, UP045
  # pylint: disable=f-string-without-interpolation
  """MCP tools that add and remove worksheet filters, including relative date filters."""
  ```
- `server.py`:
  - Restore the registration block with `filters_worksheet` added.
  - Header: remove `DOC201`.
  - Remove banners: `# --- Tool #35: Add Worksheet Filter ---`,
    `# Tool #50: Remove Worksheet Filter`, `# Tool #67: Add Relative Date Filter`.
  - `# --- Tier 4: Phase 2 God Mode Write Tools ---` stays (sorts remain under it).
- No stray import is expected; if the F401 check shows one in `tools/`, delete it.

## ALGORITHM

```
dry run move_symbol(6 symbols); verify bodies; check git status
real move_symbol run
add header + docstring
restore registration block (+filters_worksheet); drop DOC201; remove 3 banners
format; checks; commit
```

## DATA

No data structures change. 80 tools registered.

## TESTS

- No test file changes.
- Snapshot test on its own, then the full suite. Slow/integration tests: none.
