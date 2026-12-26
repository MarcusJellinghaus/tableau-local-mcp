# Summary: unique sheet names across worksheets, dashboards and stories (#98)

## Problem

A worksheet and a dashboard can get the same name: each of the six tools that set a name
checks only its own kind, and the create tools compare case-sensitively. Once two sheets
share a name, the remove and rename tools find the `<window>` by name alone and damage the
other kind's window; `tableau_rename_worksheet` also rewrites action targets that mean
the dashboard, and changes zone `param` values (so a sheet named "vert" changes layout
containers).

## Goal

- Worksheet, dashboard and story names are unique together, ignoring case. The six tools
  (`tableau_create_worksheet`, `tableau_duplicate_worksheet`, `tableau_create_combo_chart`,
  `tableau_rename_worksheet`, `tableau_create_dashboard`, `tableau_rename_dashboard`)
  return `Error: A dashboard named 'Sheet 1' already exists.` (kind `worksheet`,
  `dashboard` or `story`, name as spelled in the workbook).
- In a workbook that already has the clash, remove, rename and duplicate leave the other
  kind alone.

## Architectural / design changes

- **One new shared helper**, `_check_sheet_name(root, name, own=None) -> str` in
  `xml_helpers.py`. It strips the name, refuses a blank one
  (`A name can't be blank.`), and compares ignoring case (`.lower()`) with the direct
  children of `<worksheets>` and `<dashboards>` only (stories hold nested `<worksheet>` /
  `<dashboard>` deltas, which must not count). `own` is skipped, so renaming to the same
  name in another case stays possible. It raises `ValueError`; tools return
  `f"Error: {e}"`. It returns the stripped name, which the tools write everywhere.
- **Kind of a sheet**: `<worksheet>` → "worksheet"; `<dashboard type="storyboard">` →
  "story"; other `<dashboard>` → "dashboard". A story's window has `class="dashboard"`
  (the schema allows only `worksheet` and `dashboard`).
- **Windows are matched by class and name.** No new helper: the existing window loops
  in the rename and remove tools get a `win.get("class") == ...` condition, as
  `_worksheet_window`, `_add_viewpoint` and `tableau_duplicate_worksheet` already do. A
  window without a class matches neither kind.
- **Action targets**: `_rename_sheet_refs` (`action_xml.py`) skips target params whose
  value is a dashboard's name; such a target means the dashboard. Dashboard rename and
  remove already handle it.
- **`tableau_rename_worksheet`** no longer strips `old_name` (the model drops
  `str_strip_whitespace`; the shared check strips `new_name`), and no longer touches
  zone `param`.
- **`tableau_rename_dashboard`** finds its target with the existing `_find_dashboard`
  (direct children only).
- **Test checker** `tests/workbook_check.py`: names unique ignoring case; each worksheet
  and dashboard has exactly one window of its own class.
- No new text in tool descriptions. Lookups of existing names (remove tools,
  `tableau_rename_dashboard`, `source_worksheet`) stay unstripped. References inside
  stories behave as today. Cards of a sheet (zones by `name`) are treated as today.

## Files

Modified:

- `src/tableau_local_mcp/xml_helpers.py` — `_check_sheet_name`
- `src/tableau_local_mcp/action_xml.py` — `_rename_sheet_refs` skips dashboard targets
- `src/tableau_local_mcp/tools/worksheets_create.py` — create, duplicate
- `src/tableau_local_mcp/tools/worksheets_combo.py` — combo chart
- `src/tableau_local_mcp/tools/worksheets_manage.py` — rename, remove worksheet
- `src/tableau_local_mcp/tools/dashboards.py` — create, rename, remove dashboard
- `docs/architecture/architecture.md` — mention `_check_sheet_name` under `xml_helpers.py`
- `tests/workbook_check.py` — window and case checks
- `tests/test_xml_helpers.py`, `tests/test_workbook_check.py`,
  `tests/tools/test_dashboards.py` — new and changed tests

Created:

- `tests/tools/test_sheet_names.py` — cross-tool tests: name check per tool and the
  workbook that already holds the clash

## Steps

1. `_check_sheet_name` in `xml_helpers.py`
2. `check_workbook`: one window per sheet of its own class, names unique ignoring case
3. Worksheet create tools use the shared check (create, combo, duplicate)
4. `tableau_rename_worksheet`: shared check, unstripped `old_name`, windows by class, no
   zone `param`, dashboard action targets left alone
5. `tableau_remove_worksheet`: window by class
6. Dashboard create and rename use the shared check
7. Dashboard rename and remove: windows by class

## Out of scope

References inside stories, repairing damaged workbooks, choosing between existing sheets
that differ only in case, `sheet-identifier` / `dashboard-identifier`, thumbnails (#101).
