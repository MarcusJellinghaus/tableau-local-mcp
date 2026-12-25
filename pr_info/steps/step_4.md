# Step 4: zone lookups in `modify_dashboard` and `set_dashboard_layout`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_4.md`). Implement step 4 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bugs fixed

- `tableau_modify_dashboard` answers "Modified" when the zone to remove doesn't exist.
- `tableau_set_dashboard_layout` with both `zone_id` and `zone_name` moves one zone and reports the other.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py` (`tableau_modify_dashboard`)
- `src/tableau_local_mcp/tools/dashboard_layout.py` (`tableau_set_dashboard_layout`)
- `tests/tools/test_dashboards.py`, `tests/tools/test_dashboard_layout.py`

## WHAT / HOW

- `modify_dashboard`: zone not found →
  `return f"Error: Zone '{params.remove_zone_id}' not found in dashboard '{params.dashboard_name}'."`
  The tool returns before storing the tree, so the other requested changes are not kept either.
- `set_dashboard_layout`: before the search, if both or neither of `zone_id` and `zone_name` are given →
  `"Error: Give either zone_id or zone_name."`. Then search with the one given.
- Update the `zone_name` field description to "Or (not both): worksheet/object name to find the zone".
  Descriptions are not in `tests/tool_snapshot.json`.

## ALGORITHM

None.

## DATA

Error replies as above.

## TESTS

- `tests/tools/test_dashboards.py`: `modify_dashboard(new_width=640, remove_zone_id="999")` → `Error …`,
  and the cached workbook is byte-identical to before.
- `tests/tools/test_dashboard_layout.py`: `set_dashboard_layout` with `zone_id` and `zone_name` → `Error …`;
  with neither → `Error …`; both leave the workbook unchanged.
- Existing tests that exercise this step: `tests/test_failed_calls.py` (`modify_dashboard` case).
- Slow / integration tests: none.
