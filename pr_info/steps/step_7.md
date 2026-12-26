# Step 7: dashboard rename and remove touch only the dashboard's window

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_7.md`):
make `tableau_rename_dashboard` and `tableau_remove_dashboard` match windows by class
`dashboard` and name. Tests first, in `tests/tools/test_sheet_names.py`. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py` — window loops of
  `tableau_rename_dashboard` and `tableau_remove_dashboard`
- `tests/tools/test_sheet_names.py`

## WHAT

Both loops get `win.get("class") == "dashboard" and win.get("name") == <old name>`.
Actions stay with `_rename_dashboard_refs` / `_remove_dashboard_actions` (already right:
a target that is a dashboard's name means the dashboard).

## HOW

Condition only; no new helper. Stories have `class="dashboard"` windows, so renaming or
removing a story keeps working.

## ALGORITHM

none beyond the condition above.

## DATA

Replies unchanged; the rename count no longer counts the worksheet's window.

## TESTS

`tests/tools/test_sheet_names.py`, on `clash_workbook` (both orders):

- Remove dashboard "Sheet 1" → `("worksheet", "Sheet 1")` window stays with its cards,
  `("dashboard", "Sheet 1")` is gone, worksheet "Sheet 1" stays.
- Rename dashboard "Sheet 1" → "Board" → windows are `("worksheet", "Sheet 1")` and
  `("dashboard", "Board")`.
- A `<window>` without a class named "Dash" (added right before the dashboard's window, so the
  first window with the name is the classless one):
  renaming dashboard "Dash" → "Board" leaves it named "Dash"; removing dashboard "Dash"
  leaves it in place. This covers the `class == "dashboard"` condition.
- Action target for the dashboard kind: an action with
  `<param name='target' value='Sheet 1'/>` → renamed to "Board" by the dashboard rename;
  the action is removed by the dashboard remove.
- After each operation, compare `_windows` directly: each remaining sheet has exactly
  one window of its own class.

Slow or integration tests: `tests/tools/test_dashboards.py` and
`tests/schema_cases/test_schema_cases.py` (dashboard cases) must still pass.
