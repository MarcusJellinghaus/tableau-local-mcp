# Step 3: Move aliases, folders and table calculations to `tools/field_organization.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared procedure and registration template) and this file,
> `pr_info/steps/step_3.md`. Implement only this step: move the alias, folder and table
> calculation tools from `src/tableau_local_mcp/server.py` to
> `src/tableau_local_mcp/tools/field_organization.py` with `move_symbol`, apply the hand edits
> listed here, run the checks and make exactly one commit. Code moves unchanged.

## WHERE

- New: `src/tableau_local_mcp/tools/field_organization.py`
- Modified: `src/tableau_local_mcp/server.py`

## WHAT

Symbols, in this order:

```
AddAliasInput, tableau_add_alias,
OrganizeFoldersInput, tableau_organize_folders,
AddTableCalculationInput, tableau_add_table_calculation
```

Signatures unchanged: `async def tableau_<verb>_<object>(params: <Model>) -> str`.

## HOW

- Header and docstring of `field_organization.py`:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: D101, D102, D103, F541, UP006, UP035, UP045
  # pylint: disable=f-string-without-interpolation
  """MCP tools that add value aliases, field folders and table calculations."""
  ```
- `server.py`:
  - Restore the registration block with `field_organization` added.
  - Header: no code goes stale.
  - Remove banner: `# Tool #57: Add Table Calculation`.
- No stray import is expected; if the F401 check shows one in `tools/`, delete it.

## ALGORITHM

```
dry run move_symbol(6 symbols); verify bodies; check git status
real move_symbol run
add header + docstring
restore registration block (+field_organization); remove 1 banner
format; checks; commit
```

## DATA

No data structures change. 80 tools registered.

## TESTS

- No test file changes.
- Snapshot test on its own, then the full suite. Slow/integration tests: none.
