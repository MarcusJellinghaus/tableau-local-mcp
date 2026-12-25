# Step 2: Move the field property tools to `tools/field_properties.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared procedure and registration template) and this file,
> `pr_info/steps/step_2.md`. Implement only this step: move the field property tools from
> `src/tableau_local_mcp/server.py` to `src/tableau_local_mcp/tools/field_properties.py` with
> `move_symbol`, apply the hand edits listed here, run the checks and make exactly one commit.
> Code moves unchanged.

## WHERE

- New: `src/tableau_local_mcp/tools/field_properties.py`
- Modified: `src/tableau_local_mcp/server.py`

## WHAT

Symbols, in this order:

```
HideFieldInput, tableau_hide_field,
SetFieldDescriptionInput, tableau_set_field_description,
SetDefaultAggregationInput, tableau_set_default_aggregation,
ConvertFieldRoleInput, tableau_convert_field_role,
SetGeoRoleInput, tableau_set_geo_role
```

Signatures unchanged: `async def tableau_<verb>_<object>(params: <Model>) -> str`.

## HOW

- Header and docstring of `field_properties.py` (no pylint line):
  ```python
  # mypy: ignore-errors
  # ruff: noqa: D101, D103, UP045
  """MCP tools that hide fields and set their description, aggregation, role and geographic role."""
  ```
- `server.py`:
  - Restore the registration block with `field_properties` added (keep `workbook`).
  - Header: no code goes stale.
  - Remove banners: `# Tool #56: Hide/Unhide Field`, `# Tool #58: Set Field Description`,
    `# Tool #59: Set Default Aggregation`, `# Tool #60: Convert Field Role (Dimension ↔ Measure)`,
    `# Tool #61: Set Geographic Role`.
- No stray import is expected in `field_properties.py`; if the F401 check shows one, delete it.

## ALGORITHM

```
dry run move_symbol(10 symbols); verify bodies; check git status
real move_symbol run
add header + docstring
restore registration block (+field_properties); remove 5 banners
format; checks; commit
```

## DATA

No data structures change. 80 tools registered.

## TESTS

- No test file changes (no test calls these tools; the compact diff proves the pure move).
- Snapshot test on its own, then the full suite. Slow/integration tests: none.
