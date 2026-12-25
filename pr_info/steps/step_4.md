# Step 4: Move groups and bins to `tools/groups_bins.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared procedure and registration template) and this file,
> `pr_info/steps/step_4.md`. Implement only this step: move the group and bin tools from
> `src/tableau_local_mcp/server.py` to `src/tableau_local_mcp/tools/groups_bins.py` with
> `move_symbol`, apply the hand edits listed here, run the checks and make exactly one commit.
> Code moves unchanged.

## WHERE

- New: `src/tableau_local_mcp/tools/groups_bins.py`
- Modified: `src/tableau_local_mcp/server.py`

## WHAT

Symbols, in this order:

```
AddGroupInput, tableau_add_group,
AddBinInput, tableau_add_bin
```

Signatures unchanged: `async def tableau_add_group(params: AddGroupInput) -> str`,
`async def tableau_add_bin(params: AddBinInput) -> str`.

## HOW

- Header and docstring of `groups_bins.py` (no pylint line):
  ```python
  # mypy: ignore-errors
  # ruff: noqa: D102, UP045
  """MCP tools that add custom groups and numeric bins to a datasource."""
  ```
- `server.py`:
  - Restore the registration block with `groups_bins` added.
  - Header: no code goes stale. Banners: none removed (the `Tier 2` banners still head the
    datasource filter code).
- No stray import is expected; if the F401 check shows one in `tools/`, delete it.

## ALGORITHM

```
dry run move_symbol(4 symbols); verify bodies; check git status
real move_symbol run
add header + docstring
restore registration block (+groups_bins)
format; checks; commit
```

## DATA

No data structures change. 80 tools registered.

## TESTS

- No test file changes.
- Snapshot test on its own, then the full suite. Slow/integration tests: none.
