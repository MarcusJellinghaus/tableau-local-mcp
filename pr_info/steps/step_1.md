# Step 1: core module `sheet_refs.py` + worksheet rename

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
> Write the tests first, then the code, test-driven. Create `src/tableau_local_mcp/sheet_refs.py`
> with `_rename_thumbnails`, `_count` and `_reply`. Make `tableau_rename_worksheet` rename the
> preview and return the new one-line reply. Make `_rename_sheet_refs` return the number of
> changed actions. Update the tool docstring, README, `.importlinter`, `architecture.md` and the
> tool snapshot. Adapt existing tests that check the old rename reply. All checks must pass.
> Produce one commit.

## WHERE

- New: `src/tableau_local_mcp/sheet_refs.py`
- New: `tests/test_sheet_refs.py`
- New: `tests/tools/test_sheet_thumbnails.py`
- Modified:
  - `src/tableau_local_mcp/tools/worksheets_manage.py` (`tableau_rename_worksheet`)
  - `src/tableau_local_mcp/action_xml.py` (`_rename_sheet_refs`)
  - `.importlinter`
  - `docs/architecture/architecture.md`
  - `README.md`
  - `tests/tool_snapshot.json`
  - existing tests that check the rename reply

## WHAT

`sheet_refs.py` (module docstring: preview images of sheets, and the one-line reply of the
rename and remove tools):

```python
def _rename_thumbnails(root: etree._Element, old: str, new: str) -> bool: ...
def _count(n: int, noun: str) -> str: ...
def _reply(head: str, label: str, items: list[str]) -> str: ...
```

- `_rename_thumbnails`:
  - is called with `old != new`, **before** the sheet element is renamed;
  - first deletes thumbnails named exactly `new`;
  - then renames those named exactly `old`, unless both a direct `./worksheets/worksheet` and a
    direct `./dashboards/dashboard` have exactly the name `old`;
  - removes `<thumbnails>` when this call deleted something and it is now empty.
  - Returns whether any thumbnail was renamed.
- `_count(0, "action") == ""`, `_count(1, "action") == "1 action"`,
  `_count(2, "dashboard zone") == "2 dashboard zones"`.
- `_reply(head, label, items)`:
  - `head + "."`;
  - plus `f" Also {label}: {', '.join(non-empty items)}."` when any item is non-empty;
  - plus `" Not saved yet."`

`action_xml._rename_sheet_refs`: unchanged behaviour. It returns the number of actions in which
at least one reference changed. Update the docstring's `Returns:`.

## HOW

- `worksheets_manage.py` imports `_count`, `_rename_thumbnails`, `_reply` from
  `tableau_local_mcp.sheet_refs`.
- `.importlinter`: last layer becomes
  `app | state | xml_helpers | models_common | twb_writer | datasource_info | sheet_refs`.
- `sheet_refs.py` imports only `lxml.etree`.
- `architecture.md`, core module list, add a bullet:
  "`sheet_refs.py`: the preview images in `<thumbnails>` that renaming and removing a worksheet
  or dashboard update, and the one-line reply of those tools".
- New docstring first line of `tableau_rename_worksheet` (becomes the tool description):
  "Rename a worksheet and update its window, preview image, dashboard zones and actions."
  Drop "all references"; keep the save hint and the `Returns:` section (update its text).
- README line for `tableau_rename_worksheet`: same wording as the docstring.
- README "Important Notes", add one bullet:
  "**Preview images**: previews show the state of the last save in Tableau, including data
  removed since."
- Regenerate the snapshot: run `tests/test_tool_snapshot.py` with env
  `UPDATE_TOOL_SNAPSHOT=1`, review the diff (only this description changes), then rerun without
  the variable.

## ALGORITHM

`tableau_rename_worksheet` after the name checks:

```
if new_name == old_name: return _reply(f"Renamed worksheet '{old_name}' → '{new_name}'", "updated", [])
preview = _rename_thumbnails(root, old_name, new_name)      # before target_ws.set("name", …)
target_ws.set("name", new_name); zones = count zones renamed (as today); window = worksheet window renamed?
actions = _rename_sheet_refs(root, old_name, new_name); viewpoints renamed as today, not counted
_store_workbook(...)
return _reply(head, "updated", ["window" if window else "", "preview image" if preview else "",
              _count(zones, "dashboard zone"), _count(actions, "action")])
```

`_rename_sheet_refs`: per action, set `changed = True` whenever a ref or the `exclude` item is
set; add 1 per action with `changed`.

## DATA

- Reply: `Renamed worksheet 'Sheet 1' → 'Sales'. Also updated: window, preview image, 1 dashboard zone, 1 action. Not saved yet.`
- Same name: `Renamed worksheet 'Sheet 1' → 'Sheet 1'. Not saved yet.`
- Error replies are unchanged.

## TESTS

New `tests/test_sheet_refs.py`, mirroring `sheet_refs.py`; small unit tests on hand-built
`etree.fromstring` workbooks:

- `_count`: `(0, "action") → ""`, `(1, "action") → "1 action"`,
  `(2, "dashboard zone") → "2 dashboard zones"` (parametrized)
- `_reply`: no items → `"H. Not saved yet."`; only empty items → the same; items
  `["window", "", "1 action"]` with label `"updated"` → `"H. Also updated: window, 1 action. Not saved yet."`
- `_rename_thumbnails` and `<thumbnails>`: a call that deletes the only thumbnail (named `new`)
  removes `<thumbnails>`; an empty `<thumbnails/>` that the call didn't empty stays; no
  `<thumbnails>` → returns False and creates none

New `tests/tools/test_sheet_thumbnails.py`.

Helpers in the file:

- `_add_thumbnails(path, *names)` adds `<thumbnail height='1' name=… width='1'/>` to the cached
  tree (`state.context.workbooks[_check_path(str(path))]`). It creates `<thumbnails>` with
  `_insert_in_order(root, "thumbnails", _WORKBOOK_ORDER)`; check `is None` explicitly, never
  truthiness of an lxml element.
- `_thumbnails(path) -> list[str | None]` lists the cached names in order.

Fixture: `action_workbook` (Sheet 1–3 on "Dash", Sheet 4 not on it).

Cases (each with a second thumbnail that must stay):

- rename "Sheet 1" → "Sales" with previews `Sheet 1, Sheet 3` → `Sales, Sheet 3`; schema has no errors
- a copy of `tests/sample_workbooks/basic/demo.twbx` in `tmp_path`: rename "Sheet 1" → "Sales" → the
  sample's thumbnail is named "Sales" and its text is unchanged
- same name: previews `Sheet 1, Sheet 3` stay; reply is exactly the same-name form
- new name with umlauts, quotes, brackets and `&` (e.g. `Ümsatz "Q1" [neu] & 'alt'`) → thumbnail
  carries exactly that name
- leftover preview already named "Sales": previews `Sheet 1, Sales, Sheet 3` → `Sales, Sheet 3`,
  where the remaining "Sales" is the former "Sheet 1" (tell them apart by `height`)
- a worksheet and a dashboard share the name: set Dash's name and its window's name to "Sheet 4" by
  hand; rename worksheet "Sheet 4" → "X" → preview "Sheet 4" stays
- a workbook without `<thumbnails>`: rename works, no `<thumbnails>` is created
- reply without dashboard and action (`sheet_workbook`): `… Also updated: window. Not saved yet.`
  The worksheet tool creates the window; if this workbook has no window, drop "window" from the
  expected text.
- reply with dashboard, action and preview (`action_workbook` + a filter action Sheet 1 → Sheet 2 on
  Dash via `tableau_add_action`): `Renamed worksheet 'Sheet 1' → 'Sales'. Also updated: window, preview image, 1 dashboard zone, 1 action. Not saved yet.`
- one action naming the renamed sheet in two places: hand-insert into `<actions>` one action
  whose `source@worksheet` and target param are both "Sheet 4" (as `_insert` in
  `test_action_refs.py` does); rename "Sheet 4" → "Fourth" → both places hold "Fourth" and the
  reply reports `1 action` (actions are counted, not references)
- `tableau_duplicate_worksheet` (unchanged tool, row of the issue's table): previews
  `Sheet 1, Sheet 3`, duplicate "Sheet 1" as "Copy" → previews stay `Sheet 1, Sheet 3`; the copy
  gets no thumbnail

Adapt existing tests that check the old worksheet rename reply (`startswith("Successfully")` on
`tableau_rename_worksheet`) to `startswith("Renamed worksheet")`:

- `tests/tools/test_action_refs.py` (`_rename_ws` callers)
- `tests/tools/test_sheet_names.py`
- `tests/tools/test_worksheets_manage.py`

Search `tests/` for other assertions on that reply.

Slow / integration tests: none.
