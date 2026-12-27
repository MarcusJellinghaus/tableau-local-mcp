# Step 4 — Move the three add tools to `tools/dashboard_objects.py` (pure move)

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md`. This is a pure
> move with no change in behaviour. Use the refactoring tool, keep all existing tests green,
> and commit once.

## Why a step of its own

`tools/dashboard_layout.py` has 533 lines, and steps 5–9 grow the add tools (new inputs,
`_place_zone` calls, the parameter-control form); the issue expects it not to fit under the
600-line limit. A step makes exactly one commit, so the split can't be decided inside a
feature step. Moving first keeps the move out of every logic commit.

## WHERE

- from `src/tableau_local_mcp/tools/dashboard_layout.py`
- to the new `src/tableau_local_mcp/tools/dashboard_objects.py`
- `src/tableau_local_mcp/server.py`: imports the new module
- the imports in `tests/` and `tests/schema_cases/`
- `docs/architecture/architecture.md`: the tool modules, if the doc lists them

## WHAT

Move unchanged:

- `AddDashboardObjectInput`, `tableau_add_dashboard_object`
- `AddDashboardFilterInput`, `tableau_add_dashboard_filter`
- `AddDashboardContainerInput`, `tableau_add_dashboard_container`

`tools/dashboard_layout.py` keeps `tableau_set_dashboard_layout` and
`tableau_set_dashboard_size` with their models.

## HOW

- Use `mcp__mcp-tools-py__move_symbol` (source `tools/dashboard_layout.py`, the six symbols
  above, destination `tools/dashboard_objects.py`). It updates the imports.
- The new module gets a module docstring and only the imports it needs; drop imports left
  unused in `tools/dashboard_layout.py`.
- Add `dashboard_objects` to the `from tableau_local_mcp.tools import (...)` list of
  `server.py`, in alphabetical order.
- Tool modules don't import each other (`.importlinter`, contract `tools-independent`), so
  nothing in `tools/dashboard_layout.py` may be needed by the moved tools; shared helpers
  stay in core modules.
- If the registration order changes the order of the tool list, regenerate
  `tests/tool_snapshot.json` (`UPDATE_TOOL_SNAPSHOT=1`) and check the diff holds only
  reordering.

## ALGORITHM

None (move only).

## DATA

Unchanged.

## TESTS

- No new tests. The existing tests of the three add tools cover them; check that the test
  count is the same before and after the move and that no `patch` target still names
  `tools.dashboard_layout` for a moved symbol.
- `tests/test_tool_snapshot.py` and `tests/test_mcp_client.py` keep passing (tool list
  unchanged apart from order).
- Slow or integration tests: none.
