# Step 1: Move `modify_dashboard_item` into its own module

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`. Implement step 1 only: a pure
> move with no change in behaviour.

## WHERE

- New: `src/tableau_local_mcp/tools/dashboard_item_modify.py`
- `src/tableau_local_mcp/tools/dashboard_items.py`, `src/tableau_local_mcp/server.py`
- `docs/architecture/architecture.md`
- Tests importing the moved names (`tests/tools/test_dashboard_*.py`,
  `tests/schema_cases/cases_dashboards.py`, `tests/schema_cases/reply_cases_dashboards.py`;
  search for `modify_dashboard_item` and `ModifyDashboardItemInput`)
- `tests/test_tool_failures.py` (`CLIENT_CASES`)

## WHAT

Move `ModifyDashboardItemInput` and `modify_dashboard_item(params) -> str`, unchanged.

## HOW

- Use the `move_symbol` refactoring tool, then check the result: it must not leave a tool
  module importing another tool module.
- Add `dashboard_item_modify` to the `tools` import in `server.py`.
- Module docstring of the new file: "MCP tool that changes one dashboard item." Adjust the one
  of `dashboard_items.py` and drop its unused imports.
- `architecture.md`: in the sentence about `tools/dashboard_items.py`, name the new module.

## ALGORITHM / DATA

None; inputs and replies stay the same.

## TESTS

- No new tests. Move the `modify_dashboard_item`-only tests at the end of
  `tests/tools/test_dashboard_items.py` (`_modify` and the `test_modify_*` functions),
  unchanged, into a new `tests/tools/test_dashboard_item_modify.py`, with copies of the
  `path` fixture, `_xml` and the type aliases they use. Adjust both module docstrings and
  drop unused imports.
- `tests/test_tool_failures.py`: add the `CLIENT_CASES` row
  `("dashboard_item_modify", "modify_dashboard_item", {"dashboard_name": "Nope", "item_id": "1"}, "not found")`,
  which `test_every_tool_module_has_a_client_case` needs for the new module.
- Otherwise only imports change in the existing tests; all snapshots stay untouched.
- Slow or integration tests: none.
