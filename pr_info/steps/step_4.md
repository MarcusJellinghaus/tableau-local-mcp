# Step 4: `tableau_rename_worksheet` leaves the other kind alone

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`):
make `tableau_rename_worksheet` use `_check_sheet_name`, look up `old_name` unstripped,
rename only the worksheet's window, stop changing zone `param`, and leave action targets
that mean a dashboard alone. Tests first, in `tests/tools/test_sheet_names.py` (created in
step 3). One commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_manage.py` — `RenameWorksheetInput`,
  `tableau_rename_worksheet`
- `src/tableau_local_mcp/action_xml.py` — `_rename_sheet_refs`
- `tests/tools/test_sheet_names.py`

## WHAT

1. `RenameWorksheetInput.model_config = ConfigDict(extra="forbid")` — drop
   `str_strip_whitespace`, so `old_name` keeps its spaces. Fields, descriptions and
   `min_length`/`max_length` stay.
2. Target lookup keeps its order (exact match first, then ignoring case), now on the
   unstripped `old_name`, and searches `root.findall("./worksheets/worksheet")` instead
   of `root.findall(".//worksheet")` (also for the "Available" list): only direct
   children of `<worksheets>`, so a story's nested `<worksheet>` is never the target.
   This also makes `target_ws`, passed as `own` to `_check_sheet_name`, one of the
   elements that check compares against.
3. Replace the own-kind "already exists" loop with
   `new_name = _check_sheet_name(root, params.new_name, own=target_ws)`
   (`ValueError` → `return f"Error: {e}"`), before `_check_sheet_rename`.
4. Zone loop: keep the `name` branch, delete the `param` branch.
5. Window loop: rename `window@name` only when `window.get("class") == "worksheet"`;
   the viewpoint loop inside stays as is.
6. `_rename_sheet_refs(root, old, new) -> int` (signature unchanged): skip a target
   param when `old` is the name of a dashboard.

## HOW

Import `_check_sheet_name` from `tableau_local_mcp.xml_helpers`. No new text in the tool
description or docstring beyond keeping it accurate.

## ALGORITHM

`_rename_sheet_refs`:
```
dashboards = {db.get("name") for db in root.findall("./dashboards/dashboard")}
for action in _workbook_actions(root):
    for elem, attr in _name_refs(action, "worksheet"):
        if elem.tag == "param" and old in dashboards: continue   # target means the dashboard
        if elem.get(attr) == old: elem.set(attr, new); count += 1
    ... exclude param as today ...
```

## DATA

Reply text unchanged; the reference count no longer counts zone `param`s or the
dashboard's window.

## TESTS

`tests/tools/test_sheet_names.py`:

- Name check: rename "Sheet 2" to `"dash"` → `Error: A dashboard named 'Dash' already exists.`;
  to `"story 1"` → story error; to `"SHEET 1"` → worksheet error; to `" Sheet 3 "` →
  sheet and window called "Sheet 3"; blank `"   "` → `Error` reply or
  `ValidationError` (accept both).
- Own name in another case: "Sheet 2" → "SHEET 2" succeeds.
- `clash_workbook` (both orders): rename worksheet "Sheet 1" → "Renamed": the worksheet
  window is "Renamed", the dashboard window and `<dashboard name='Sheet 1'>` keep
  "Sheet 1" (compare `_windows`).
- A `<window>` without a class named "Sheet 1" (added next to the worksheet's window)
  keeps its name when worksheet "Sheet 1" is renamed to "Renamed".
- Action targets: add to the clash XML one `<actions>` action with
  `<source dashboard='Sheet 1' type='sheet' worksheet='Sheet 1'/>` and
  `<command command='tsc:tsl-filter'><param name='target' value='Sheet 1'/></command>`.
  After renaming the worksheet to "Renamed": `source@worksheet` is "Renamed",
  `source@dashboard` and the target param stay "Sheet 1" (they mean the dashboard).
- Unstripped `old_name`: a workbook with worksheets "Sheet 1" and "Sheet 1 " → renaming
  `"Sheet 1 "` renames that one; a sheet `"Only "` can be renamed with
  `old_name="Only "`.
- "vert": a worksheet named "vert" on a dashboard whose layout container has
  `param='vert'` (built with `tableau_create_dashboard`, vertical layout) → after the
  rename the container keeps `param='vert'`.
- Story nesting: a workbook whose story holds a nested `<worksheet name='Sheet 1'/>`
  (anywhere inside the story `<dashboard>`; schema validity not needed) → renaming
  "Sheet 1" to "SHEET 1" succeeds.

Slow or integration tests: `tests/schema_cases/test_schema_cases.py` (case
`rename_worksheet`), `tests/tools/test_action_refs.py` (rename tests) and
`tests/test_tool_snapshot.py` must still pass; the snapshot must not change.
