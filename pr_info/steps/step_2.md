# Step 2: worksheet remove deletes previews

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
> Step 1 is done: `src/tableau_local_mcp/sheet_refs.py` exists with `_rename_thumbnails`,
> `_count` and `_reply`. If it does not, write one line to `pr_info/.blocked.txt` and stop.
> Write the tests first, then the code, test-driven. Add `_remove_thumbnails` to `sheet_refs.py`.
> Make `tableau_remove_worksheet` delete the preview of the sheet and of every dashboard or story
> that lost a zone, and return the new one-line reply. Update the tool description, README and
> tool snapshot. Adapt existing tests that check the old remove reply. All checks must pass.
> Produce one commit.

## WHERE

- `src/tableau_local_mcp/sheet_refs.py` (add `_remove_thumbnails`)
- `src/tableau_local_mcp/tools/worksheets_manage.py` (`tableau_remove_worksheet`, and a small
  local helper `_and_join`)
- `README.md`
- `tests/tool_snapshot.json`
- `tests/tools/test_sheet_thumbnails.py`
- existing tests that check the remove reply

## WHAT

```python
# sheet_refs.py
def _remove_thumbnails(root: etree._Element, names: Iterable[str]) -> set[str]: ...

# worksheets_manage.py
def _and_join(items: list[str]) -> str: ...   # "a", "a and b", "a, b and c"
```

- `_remove_thumbnails`:
  - deletes every `thumbnails/thumbnail` whose name is exactly one of `names`;
  - removes `<thumbnails>` when this call deleted something and it is now empty.
  - Returns the names it deleted (an empty set when there was no `<thumbnails>`).
- `tableau_remove_worksheet`: lookup, the only-worksheet check, the window, viewpoint and action
  handling stay as they are; only the reporting and the previews change.

## HOW

- Import `_remove_thumbnails` beside the step 1 imports from `tableau_local_mcp.sheet_refs`.
- New description of `tableau_remove_worksheet`:
  "Remove a worksheet with its window, dashboard zones and preview image, the previews of the
  dashboards that showed it, and the actions left without sheets. The workbook's only worksheet
  can't be removed."
- README line for `tableau_remove_worksheet`: same wording.
- Regenerate the snapshot as in step 1 (`UPDATE_TOOL_SNAPSHOT=1`, review the diff, rerun without).

## ALGORITHM

```
boards = {}                                           # name -> "dashboard" | "story", document order
matches = [z for z in root.findall(".//zone") if z.get("name") == worksheet_name]
for zone in matches:                                  # a list: never remove while iter() runs
    db = next(zone.iterancestors("dashboard"), None)  # before removing the zone
    if db is not None: boards[db.get("name")] = "story" if db.get("type") == "storyboard" else "dashboard"
    remove zone; zones += 1
removed = _remove_thumbnails(root, [worksheet_name, *boards])
labels = [f"'{worksheet_name}'"] if worksheet_name in removed else []
labels += [f"{kind} '{n}'" for n, kind in boards.items() if n in removed and n != worksheet_name]
preview = "" if not labels else "preview image" if labels == [f"'{worksheet_name}'"] else \
          ("preview images of " if len(labels) > 1 else "preview image of ") + _and_join(labels)
return _reply(f"Removed worksheet '{name}'", "removed",
              ["window" if window else "", _count(zones, "dashboard zone"), _count(actions, "action"), preview])
```

Viewpoints are still removed but no longer reported.

## DATA

- `Removed worksheet 'Sheet 1'. Also removed: window, 1 dashboard zone, 1 action, preview images of 'Sheet 1' and dashboard 'Dash'. Not saved yet.`
- Only the sheet's own preview: `… preview image. Not saved yet.`
- Only a dashboard's preview: `… preview image of dashboard 'Dash'. Not saved yet.`
- Nothing but the window: `Removed worksheet 'Sheet 4'. Also removed: window. Not saved yet.`
- Error replies are unchanged.

## TESTS

Add to `tests/tools/test_sheet_thumbnails.py` (fixture `action_workbook`; helpers from step 1).
Each case keeps a second thumbnail that must stay, unless the case is about the last one.

- remove "Sheet 4" (on no dashboard) with previews `Sheet 4, Sheet 3` → `Sheet 3`; schema has no errors
- remove "Sheet 1" (on Dash) with previews `Sheet 1, Dash, Sheet 3` → `Sheet 3`; reply ends with
  `preview images of 'Sheet 1' and dashboard 'Dash'. Not saved yet.`
- a dashboard's preview after one of its sheets is removed: previews `Dash, Sheet 3`, remove
  "Sheet 2" → `Sheet 3`; reply has `preview image of dashboard 'Dash'`
- removing the only thumbnail: preview `Sheet 4` only → `<thumbnails>` is gone; schema has no errors
- a worksheet and a dashboard share the name: set Dash's name and window to "Sheet 4" by hand,
  preview `Sheet 4, Sheet 3`, remove worksheet "Sheet 4" → `Sheet 3`
- a story that loses a zone: add by hand
  `<dashboard name='Story' type='storyboard'><zones><zone id='1' name='Sheet 4'/></zones></dashboard>`
  to `<dashboards>`, previews `Story, Sheet 3`, remove "Sheet 4" → `Sheet 3`; reply has
  `preview image of story 'Story'` (no schema check here)
- three preview labels (the "a, b and c" form of `_and_join`): add the same story by hand and a
  zone `<zone id='99' name='Sheet 4'/>` to Dash's own `<zones>`, previews
  `Sheet 4, Dash, Story, Sheet 3`, remove "Sheet 4" → `Sheet 3`; reply has
  `preview images of 'Sheet 4', dashboard 'Dash' and story 'Story'` (Dash comes before Story in
  `<dashboards>`; no schema check here)
- remove, then rename: previews `Sheet 1` (height 1), `Sheet 2` (height 2); remove "Sheet 1",
  rename "Sheet 2" → "Sheet 1" → exactly one preview "Sheet 1", with height 2
- the same with a leftover: previews `Gone` (height 1, no sheet), `Sheet 2` (height 2); rename
  "Sheet 2" → "Gone" → exactly one preview "Gone", with height 2
- a workbook without `<thumbnails>`: remove works, no `<thumbnails>` is created
- replies:
  - with dashboard and action (filter action Sheet 1 → Sheet 2 via `tableau_add_action`):
    remove "Sheet 1" → `Removed worksheet 'Sheet 1'. Also removed: window, 1 dashboard zone, 1 action, preview images of 'Sheet 1' and dashboard 'Dash'. Not saved yet.`
    (previews `Sheet 1, Dash, Sheet 3`)
  - without: remove "Sheet 4" → `Removed worksheet 'Sheet 4'. Also removed: window. Not saved yet.`

Adapt existing tests on the worksheet remove reply:

- `tests/tools/test_action_refs.py`:
  - the `_remove_ws` helper itself: change its assertion `reply.startswith("✅")` to
    `reply.startswith("Removed worksheet")`. A search for `✅ Removed worksheet` won't find it;
  - callers of `_remove_ws`:
  - `"1 action(s)"` / `"2 action(s)"` → `"1 action"` / `"2 actions"`;
  - `"action(s)" not in reply` → `"action" not in reply`, which would otherwise always pass.
- Search `tests/` for other assertions on the old text: `✅ Removed worksheet`, `Cleaned up`,
  `viewpoint(s)`, `window entry`, `dashboard zone(s)`.

Slow / integration tests: none.
