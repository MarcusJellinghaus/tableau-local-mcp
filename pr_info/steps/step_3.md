# Step 3: dashboard rename and remove keep previews consistent

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only.
> Steps 1 and 2 are done: `src/tableau_local_mcp/sheet_refs.py` has `_rename_thumbnails`,
> `_remove_thumbnails`, `_count` and `_reply`. If it does not, write one line to
> `pr_info/.blocked.txt` and stop.
> Write the tests first, then the code, test-driven. Make `tableau_rename_dashboard` and
> `tableau_remove_dashboard` rename or delete the dashboard's preview and return the one-line
> reply. Make `_rename_dashboard_refs` return the number of changed actions. Update both tool
> descriptions, README and tool snapshot. Adapt existing tests that check the old dashboard
> replies. Keep `dashboards.py` under 600 lines. All checks must pass. Produce one commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py` (`tableau_rename_dashboard`, `tableau_remove_dashboard`)
- `src/tableau_local_mcp/action_xml.py` (`_rename_dashboard_refs`)
- `README.md`
- `tests/tool_snapshot.json`
- `tests/tools/test_sheet_thumbnails.py`
- existing tests that check the dashboard replies

## WHAT

- `_rename_dashboard_refs(root, old, new) -> int`: unchanged behaviour. It returns the number of
  actions in which a ref or the `tsl:` link changed. Update the docstring's `Returns:`.
- `tableau_rename_dashboard`: same early return and reply form as the worksheet rename.
- `tableau_remove_dashboard`: deletes the dashboard's previews and reports the window, actions
  and preview.

## HOW

- `dashboards.py` imports `_count`, `_remove_thumbnails`, `_rename_thumbnails`, `_reply` from
  `tableau_local_mcp.sheet_refs`.
- New descriptions:
  - `tableau_rename_dashboard`: "Rename a dashboard and update its window, preview image and actions."
  - `tableau_remove_dashboard`: "Remove a dashboard with its window, device layouts, preview
    image and the actions that name it."
- README lines for both tools: same wording.
- Regenerate the snapshot as in step 1 (`UPDATE_TOOL_SNAPSHOT=1`, review the diff, rerun without).

## ALGORITHM

Rename, after `_check_sheet_name`:

```
old = params.old_name                                 # _find_dashboard matches exactly
if new_name == old: return _reply(f"Renamed dashboard '{old}' → '{new_name}'", "updated", [])
preview = _rename_thumbnails(root, old, new_name)     # before target.set("name", …)
target.set("name", new_name); window = dashboard window renamed?   # loop as today
actions = _rename_dashboard_refs(root, old, new_name)
store; return _reply(head, "updated", ["window" if window else "", "preview image" if preview else "", _count(actions, "action")])
```

Remove: as today, plus `window = True` when the dashboard window was removed, and
`preview = bool(_remove_thumbnails(root, [name]))`. Then
`_reply(f"Removed dashboard '{name}'", "removed", ["window" if window else "", _count(actions, "action"), "preview image" if preview else ""])`.

## DATA

- `Renamed dashboard 'Dash' → 'Board'. Also updated: window, preview image, 1 action. Not saved yet.`
- `Renamed dashboard 'Dash' → 'Dash'. Not saved yet.`
- `Removed dashboard 'Dash'. Also removed: window, 1 action, preview image. Not saved yet.`
- Error replies are unchanged.

## TESTS

Add to `tests/tools/test_sheet_thumbnails.py` (fixture `action_workbook`; helpers from step 1):

- rename "Dash" → "Board" with previews `Dash, Sheet 1` → `Board, Sheet 1`; schema has no errors
- remove "Dash" with previews `Dash, Sheet 1` → `Sheet 1`; reply
  `Removed dashboard 'Dash'. Also removed: window, preview image. Not saved yet.`
- rename to the same name keeps preview `Dash`; reply is exactly the same-name form
- leftover preview already named "Board": previews `Dash` (height 1), `Board` (height 2) → one
  `Board` with height 1
- a worksheet and a dashboard share the name: set Dash's name and window to "Sheet 4" by hand,
  previews `Sheet 4, Sheet 1`:
  - renaming the dashboard "Sheet 4" → "Board" keeps preview `Sheet 4`;
  - removing the dashboard deletes it.
- a workbook without `<thumbnails>`: rename and remove work, no `<thumbnails>` is created
- removing the dashboard's only thumbnail removes `<thumbnails>`
- reply with an action (filter action via `tableau_add_action` with a field mapping, i.e. several
  references in one action): rename "Dash" → "Board" with preview `Dash` →
  `Renamed dashboard 'Dash' → 'Board'. Also updated: window, preview image, 1 action. Not saved yet.`

Adapt existing tests on the dashboard replies:

- `tests/tools/test_action_refs.py`:
  - `_rename` / `_remove` helpers: `startswith("✅")` → `"Renamed dashboard"` / `"Removed dashboard"`;
  - `test_rename_counts_action_references`: `"**Updated 5 references.**"` → `"1 action."`
    (rename the test to say actions);
  - `"**Removed N action(s).**"` → `"1 action"` / `"3 actions"`;
  - `"action(s)" not in reply` → `"action" not in reply`.
- `tests/tools/test_dashboards.py`: `"✅ Renamed dashboard **A** → **A**"` →
  `"Renamed dashboard 'A' → 'A'. Not saved yet."`; `startswith("✅")` on remove →
  `startswith("Removed dashboard")`.
- `tests/tools/test_sheet_names_dashboards.py` and `tests/tools/test_sheet_names.py`: assertions
  on these two replies (`startswith("✅")`, `"**New**" in reply`) → the new form, e.g. `"'New'"`.
  `test_dashboard_tools_strip_outer_spaces` runs over `DASHBOARD_TOOLS` (create and rename): the
  expected text depends on the tool. Only the rename case changes to `"'New'"`; the create case
  keeps `startswith("✅")` and `"**New**" in reply`.
- Search `tests/` for other assertions on the old dashboard rename or remove text.

Slow / integration tests: none.
