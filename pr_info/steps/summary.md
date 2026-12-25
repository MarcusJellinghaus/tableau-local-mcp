# Summary: failed tool calls leave the cached workbook unchanged (#46)

## Problem

`_parse_workbook` returns the cached `lxml` tree itself. A modifying tool edits that tree in place, so
an error or a "no changes" reply part-way through leaves half-finished edits in `_workbook_cache`, and
a later `tableau_save_workbook` writes them to disk. 34 of the 63 modifying tools are affected
(reproduced), including lxml's own `ValueError: All strings must be XML compatible` for text with
control characters.

## Design change

Copy on load, commit on success.

- New function `_parse_workbook_for_edit(filepath)` in `workbook_io.py`, next to `_parse_workbook`:
  returns `copy.deepcopy(_parse_workbook(filepath))`.
- All 63 modifying tools (every tool that contains `_workbook_cache[...] = tree`) call it instead of
  `_parse_workbook`. The existing line `_workbook_cache[os.path.expanduser(params.filepath)] = tree`,
  which each tool already runs only on success, becomes the commit. It stays the last statement before
  the success `return`.
- Read-only tools keep `_parse_workbook`, so they pay no copy cost.
- `_workbook_disk_state` is unchanged: the copy serialises byte-identically, so the "unsaved edits"
  hash check keeps working, and a failed call no longer counts as an unsaved edit (#19).
- `tableau_apply_theme` reports `header_font_family` as a change. Without this, a call with only that
  setting would be dropped by the new commit rule (today it is applied but answers "No theme
  properties were provided."). #45 contains the same fix; whichever merges second has nothing to do.

Rejected (from the issue): validating all input first, and restoring after a failure.
Not changed: tool schemas, `tests/tool_snapshot.json`, existing tests, per-file locking (#12).

Cost, measured in the issue: about 33 ms per modifying call for a 2.8 MB workbook, 130 ms for
10.8 MB. Accepted.

## Files

Created:
- `tests/test_failed_calls.py`: header font test (step 1); parametrised rollback test and guard test
  (step 2).

Modified:
- `src/tableau_local_mcp/workbook_io.py`: add `_parse_workbook_for_edit`.
- `src/tableau_local_mcp/tools/themes.py`: header font counts as a change (step 1).
- Loader swap and import change in the 22 modules holding modifying tools (step 2):
  `actions.py`, `annotations.py`, `calc_fields.py`, `dashboards.py`, `dashboard_layout.py`,
  `encodings.py`, `field_organization.py`, `field_properties.py`, `filters_datasource.py`,
  `filters_worksheet.py`, `formatting.py`, `groups_bins.py`, `parameters.py`, `sets.py`, `sorts.py`,
  `themes.py`, `tooltips.py`, `workbook.py`, `worksheets_combo.py`, `worksheets_create.py`,
  `worksheets_manage.py`, `worksheets_modify.py` (all under `src/tableau_local_mcp/tools/`).
- `docs/architecture/architecture.md`: "Data flow" section (step 2).

## Steps

1. `tableau_apply_theme` counts `header_font_family` as a change.
2. Modifying tools work on a copy and commit on success; rollback and guard tests; architecture doc.
