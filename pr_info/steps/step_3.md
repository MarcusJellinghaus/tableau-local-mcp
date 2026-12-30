# Step 3: A sheet's legends and filter cards leave the dashboard with its last zone

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step only (`pr_info/steps/step_3.md`).
Write the tests first, then the change. One commit: tests and implementation, with all checks
passing.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`: the `remove_zone_id` branch of `tableau_modify_dashboard`
- Tests: new `tests/tools/test_dashboard_controls_cleanup.py`; one new case in
  `tests/schema_cases/reply_cases_dashboards.py` and its line in `tests/reply_snapshot.json`

## WHAT

There is no new function. The remove branch grows by about 15 lines. Import `_sheets_in`
(`dashboard_sizing`), `_SHEET_CONTROLS` (`dashboard_xml`) and `_zone_kind` (`xml_order`).

## ALGORITHM

```
before = set(_sheets_in(own_zones))           # after any add of this call
... existing: find target, count inside, notes = _remove_zones([target])
lost = before - set(_sheets_in(own_zones))
controls = [z for z in own_zones.iter("zone")
            if z.get("name") in lost and _zone_kind(z) in _SHEET_CONTROLS]
notes += _remove_zones(controls)              # repairs containers, as for the target
```

The add step only adds, so computing `before` just before the removal judges a call that adds
and removes after both changes. Legends and cards whose sheet was missing before the call stay.

## DATA

The reply part goes after the removal note, for example:
`Also removed 1 legend and 1 filter card of 'Sales', which left the dashboard.`
- The counts use `_count(n, "legend")` and `_count(n, "filter card")`. Drop an empty count and
  join the rest with " and ".
- The sheets come in document order, each quoted, joined with ", ".
- Without controls there is no such part.
- Repair notes are deduplicated (`dict.fromkeys`).

`tools/dashboards.py` has 536 lines; stay at or below 600.

## TESTS

`tests/tools/test_dashboard_controls_cleanup.py` (fixtures `run_tool`, `write_twb`, `BASE_TWB`;
build the board with `tableau_build_layout_tree`):
- Removing Sheet 1's only zone removes its color legend and filter card. The reply names them,
  and the result passes the schema (`schema_errors`).
- Removing a container that holds Sheet 1 removes Sheet 1's legend outside that container.
- Sheet 1 placed twice: removing one zone keeps the legend; removing the second removes it.
- One call with `add_worksheet='Sheet 1'` and `remove_zone_id` of Sheet 1's old zone keeps the legend.
- A legend of Sheet 2, whose sheet was never on the board, stays when an unrelated zone is removed.
  The setup writes that legend zone straight into the XML (for example with `_replace_once` on
  `BASE_TWB`): the tools refuse it since step 2.
- A legend in the board's phone layout (`devicelayouts`) stays.
- Another sheet's legend on the same board stays.

Reply case: `modify_dashboard-removed_sheet_controls`. Regenerate the reply snapshot with
`UPDATE_REPLY_SNAPSHOT=1`, review the diff, and rerun without it.

Slow or integration tests: none.
