# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_13.md:35 — medium — The `_check_font(str(fontsize) or None, …)` pseudocode turns a missing font size into the string `"None"`. `_check_font` rejects that, so every tooltip segment without a font size would return `Error`. It should be `str(fontsize) if fontsize is not None else None`.
pr_info/steps/step_3.md:10 — medium — The issue's constraint "one title helper" is not met: `tableau_create_worksheet` still builds `<layout-options><title>` by hand (worksheets_create.py:175-180). No step moves it to `_set_layout_title`.
pr_info/steps/step_3.md:11 — low — WHERE lists only `tools/dashboards.py` as a caller of the renamed `_set_dashboard_title`. `tools/dashboard_layout.py` (import line 16, call line 112) also calls it and must change.
pr_info/steps/step_7.md:13 — medium — The test location for `_check_color` is ambiguous and points at the wrong module ("`tests/test_xml_helpers.py` or the existing dashboard_xml tests"). `_check_color` lives in `dashboard_xml.py` and has no test file yet. The TESTS item should name a new `tests/test_dashboard_xml.py`, matching the source layout.
pr_info/steps/summary.md:116 — medium — The issue's 600-line constraint gets no handling. `analysis_visuals.py` (547 lines) gains three readers in steps 10, 12 and 16. `worksheets_create.py` (542) changes in steps 1, 8, 22 and 23, `worksheets_modify.py` (535) in steps 8 and 24, `filters_worksheet.py` (534) in steps 24 and 25, `parameters.py` (518) in step 20. No step says where code goes when a file crosses 600, so a step can end with CI red.
pr_info/steps/step_24.md:10 — medium — One commit changes five tools in three modules, including the `_shelf_ref` signature change and the replacement of the `field_map` lookup in `tableau_modify_worksheet`. Split it into (a) `tableau_modify_worksheet` and `tableau_reorder_shelves` and (b) worksheet filters, relative date filter and sorts. That keeps each step to one fix-and-commit cycle.
pr_info/steps/step_24.md:64 — low — The case "`add_cols` on a nested shelf (setup: reorder to two fields)" can't be built as written. `tableau_reorder_shelves` only reorders fields already on a shelf, and Sheet 1's cols hold only Amount. The setup should add a second field first, e.g. with `tableau_modify_worksheet add_cols`.

**Decisions**:

tasks

- In pr_info/steps/step_13.md:35, change the pseudocode `_check_font(str(fontsize) or None, ...)` to `_check_font(str(fontsize) if fontsize is not None else None, ...)`. With the current code, a missing font size becomes the string "None", which `_check_font` rejects.
- In pr_info/steps/step_3.md, meet the issue's "one title helper" constraint. Add `tableau_create_worksheet` in tools/worksheets_create.py (the hand-built `<layout-options><title>` block, around lines 175-180) to the step's WHERE/WHAT, so it uses `_set_layout_title`. Add a test that the created worksheet's title XML comes from that helper.
- In pr_info/steps/step_3.md WHERE, list tools/dashboard_layout.py (import at line 16, call at line 112) as a caller of the renamed `_set_dashboard_title`, next to tools/dashboards.py.
- In pr_info/steps/step_7.md:13, replace the ambiguous test location with a new `tests/test_dashboard_xml.py` for the `_check_color` tests, matching the source module `dashboard_xml.py`.
- In pr_info/steps/summary.md, near line 116, add a rule for the 600-line limit. Name the files at risk (analysis_visuals.py, worksheets_create.py, worksheets_modify.py, filters_worksheet.py, parameters.py). Say that a step which would push one of them past 600 lines moves the new or touched code into a sibling module under tools/, and says so in that step. Add a matching note to the affected steps (10, 12, 16, 20, 22-25), or check that each one stays under 600.
- In pr_info/steps/step_24.md:64, fix the setup for the "`add_cols` on a nested shelf" test case. First add a second field to Sheet 1's cols, e.g. with `tableau_modify_worksheet add_cols`, then reorder or nest. `tableau_reorder_shelves` cannot add fields.

**Changes**:

applied
applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:57 — high — The prescribed imports `import cases_worksheets` and `from schema_case import BASE_TWB, Case` fail mypy strict. `pyproject.toml` sets `mypy_path = ["src", "tests"]` with `explicit_package_bases`, so mypy names these files `schema_cases.cases_worksheets` and `schema_cases.schema_case` and can't resolve the bare names (`import-not-found`). This conclusion is analytical (not run). Every later case file inherits the pattern. Use `from schema_cases.schema_case import …` / `from schema_cases import cases_worksheets` instead: `tests/` is on `sys.path` through `tests/conftest.py`, and mypy resolves the same names.
pr_info/steps/summary.md:127 — medium — The at-risk list for the 600-line rule leaves out `formatting.py` (500 lines) and `encodings.py` (467), which the issue names as close to the limit. `formatting.py` grows in steps 6, 7 and 17. `encodings.py` grows in steps 5, 9 and 10, where step 10 adds four palette forms plus `_workbook_palette`. Add both files to the list and give those steps the same fallback note.
pr_info/steps/step_10.md:84 — medium — "`encodings.py` stays well below 600" has no basis. The file is at 467 lines before steps 5, 9 and 10 add legend cards, the encoding tag map, aggregation checks and four palette forms. Replace the claim with the summary's move rule, e.g. `tableau_set_color_palette` moves to a new `tools/color_palette.py`.
pr_info/steps/step_26.md:18 — medium — One commit adds cases for about 29 tools across three or more case files. It may also need production fixes, plus the completeness test. That breaks "one step = one commit, one fix-and-commit cycle". Split it into (a) datasource and worksheet cases, (b) dashboard and action cases, and (c) the completeness test with any leftover tools.

**Decisions**:

tasks

- In pr_info/steps/step_2.md near line 57, replace the bare imports `import cases_worksheets` and `from schema_case import BASE_TWB, Case` with package-qualified ones: `from schema_cases import cases_worksheets` and `from schema_cases.schema_case import BASE_TWB, Case`. mypy (mypy_path=[src, tests], explicit_package_bases) and pytest (tests/ on sys.path through conftest.py) both resolve these names. Apply the same import pattern in every later step that adds or imports a schema case file.
- In pr_info/steps/summary.md near line 127, add `formatting.py` (500 lines) and `encodings.py` (467 lines) to the 600-line at-risk list. Add the move-rule fallback note to the steps that grow them: steps 6, 7 and 17 for formatting.py, steps 5, 9 and 10 for encodings.py.
- In pr_info/steps/step_10.md near line 84, replace the unfounded claim "`encodings.py` stays well below 600" with the summary's move rule. Name the target explicitly: if encodings.py would pass 600 lines, `tableau_set_color_palette` and `_workbook_palette` move to a new `tools/color_palette.py`.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
