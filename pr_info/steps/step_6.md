# Step 6: Move the datasource filter tools to `tools/filters_datasource.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared procedure and registration template) and this file,
> `pr_info/steps/step_6.md`. Implement only this step: move the datasource filter tools from
> `src/tableau_local_mcp/server.py` to `src/tableau_local_mcp/tools/filters_datasource.py` with
> `move_symbol`, apply the hand edits listed here, run the checks and make exactly one commit.
> Code moves unchanged.

## WHERE

- New: `src/tableau_local_mcp/tools/filters_datasource.py`
- Modified: `src/tableau_local_mcp/server.py`

## WHAT

Symbols, in this order:

```
AddDatasourceFilterInput, tableau_add_datasource_filter,
RemoveDatasourceFilterInput, tableau_remove_datasource_filter
```

Signatures unchanged: `async def tableau_<verb>_<object>(params: <Model>) -> str`.

## HOW

- Header and docstring of `filters_datasource.py` (no pylint line):
  ```python
  # mypy: ignore-errors
  # ruff: noqa: D101, D102, D103, UP006, UP035, UP045
  """MCP tools that add and remove datasource filters."""
  ```
- `server.py`:
  - Restore the registration block with `filters_datasource` added.
  - Header: remove `D102`.
  - Remove banners: `# Input Models (Pydantic v2)`,
    `# --- Tier 2: Groups, Bins, Formatting, Aliases, Folders, Filters ---`,
    `# Tier 2: Groups, Bins, Formatting, Aliases, Folders, Datasource Filters`,
    `# Tool #54: Remove Datasource Filter`.
- No stray import is expected; if the F401 check shows one in `tools/`, delete it.

## ALGORITHM

```
dry run move_symbol(4 symbols); verify bodies; check git status
real move_symbol run
add header + docstring
restore registration block (+filters_datasource); drop D102; remove 4 banners
format; checks; commit
```

## DATA

No data structures change. 80 tools registered.

## TESTS

- No test file changes.
- Snapshot test on its own, then the full suite. Slow/integration tests: none.
