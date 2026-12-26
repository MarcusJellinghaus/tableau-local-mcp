# review-implementation review log 2

## Round 1 — 2026-12-26

**Findings**:

`src/tableau_local_mcp/dashboard_xml.py:231` — medium — `_quick_filter_param` / `_column_caption` / `_FILTER_COLUMN` re-implement the shared field-in-column matcher `_ref_matches_field` (+ `_find_column_in_ds`) from #48. The copy is case-sensitive, scans connection raw columns via `ds.iter("column")`, and on multi-prefix refs such as `[ds].[pcto:sum:Amount:qk]` it reads the field as `sum:Amount`, so a field the worksheet does filter on gets the "add it with tableau_add_worksheet_filter" error (analytical, not run). Find the datasource from the column ref and use `_ref_matches_field` instead.
`src/tableau_local_mcp/tools/dashboard_layout.py:105` — low — With `object_type='text'` and no `text_content`, an invalid `font_size`/`font_color` (e.g. `"12pt"`, `"red"`) is silently accepted, because they are only checked inside `_add_formatted_text`. Every other invalid input here returns an error, so check them before the zone is added.
`tests/tools/test_dashboard_filter.py:1` — low — Tests for `tableau_add_dashboard_filter` (in `tools/dashboard_layout.py`) sit in a file that maps to no source module, against the "tests mirror source" rule; the summary's file list doesn't name it either. If the 600-line limit on `test_dashboard_layout.py` forces the split, say so in the module docstring.

**Decisions**:

tasks

- In src/tableau_local_mcp/dashboard_xml.py (around line 231), remove the duplicated field-in-column matching in `_quick_filter_param` / `_column_caption` / `_FILTER_COLUMN`: resolve the datasource from the column ref and match the field with the shared `_ref_matches_field` (and `_find_column_in_ds`) helpers from #48, so matching is case-insensitive, ignores connection raw columns, and handles multi-prefix refs such as `[ds].[pcto:sum:Amount:qk]` as field `Amount`. Add a test where the worksheet filters on a field through a multi-prefix ref and `tableau_add_dashboard_filter` succeeds instead of returning the 'add it with tableau_add_worksheet_filter' error.
- In src/tableau_local_mcp/tools/dashboard_layout.py (around line 105), validate `font_size` and `font_color` before the zone is added, whether or not `text_content` is given, so `object_type='text'` with an invalid value (e.g. `"12pt"`, `"red"`) returns an error like every other invalid input here. Add tests for both invalid values without `text_content`.
- In tests/tools/test_dashboard_filter.py, either move the `tableau_add_dashboard_filter` tests into the test module that mirrors `tools/dashboard_layout.py`, or, if the 600-line limit on `test_dashboard_layout.py` forces the split, add a module docstring saying these tests cover `tableau_add_dashboard_filter` from `tools/dashboard_layout.py` and are split out because of the file-size limit.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
