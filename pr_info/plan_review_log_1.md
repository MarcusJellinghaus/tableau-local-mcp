# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_4.md:128 — high — The plan moves every case of `test_analysis_visuals.py` (~400 lines), `test_analysis_visuals_compact.py` (~335), `test_sheet_lists_compact.py` (~323) and the structure cases of `test_workbook.py` into the single new `tests/tools/test_describe_workbook.py`, on top of the new tests. That file would pass 600 lines, so the file-size check fails. The step needs a split, e.g. `test_describe_workbook.py` plus `test_describe_workbook_details.py`.
pr_info/steps/step_4.md:131 — high — `test_sheet_lists_compact.py` also tests `tableau_list_actions` (`_actions`, `_FOUR_ACTIONS`, about line 187 to the end), a tool that stays. Deleting the file, or moving those cases into `test_describe_workbook.py`, loses them or puts them in the wrong file (tests must mirror source). The plan should move them to the actions test file.
pr_info/steps/step_4.md:78 — medium — After the two callers (`analysis_visuals.py`, `tableau_list_dashboards`) are removed, `dashboard_layout_xml._format_dashboard_overview` is no longer used and vulture will report it. The plan should either reuse it in `_dashboard_line` or delete it and its tests.
pr_info/steps/step_5.md:113 — high — The TESTS item expects exactly one stderr line and exit 2 for "no argument" and "two arguments" (D9). The ALGORITHM (line 96) uses plain argparse, which prints a usage line plus an error line and raises SystemExit, so the test can't pass as planned. The plan must say how usage errors become one line, e.g. an `ArgumentParser.error` override.
pr_info/steps/step_6.md:67 — medium — The issue says a dashboard title is shown only when the dashboard has a title zone. Step 6 doesn't apply that rule to the command's dashboard section (only step 4 does, for the tool), and no TESTS item checks it for the command.

**Decisions**:

tasks

- pr_info/steps/step_4.md (~line 128): split the moved and new describe-workbook tests across two files so neither passes 600 lines, e.g. `tests/tools/test_describe_workbook.py` (structure and sheet-list cases) and `tests/tools/test_describe_workbook_details.py` (analysis-visual and compact cases). State which source test files go into which target file.
- pr_info/steps/step_4.md (~line 131): say that the `tableau_list_actions` cases in `test_sheet_lists_compact.py` (`_actions`, `_FOUR_ACTIONS`, about line 187 to the end) move to the actions tool's test file and are not deleted or put in the describe-workbook tests. Only after that may the rest of the file be deleted.
- pr_info/steps/step_4.md (~line 78): settle what happens to `dashboard_layout_xml._format_dashboard_overview` once its two callers (`analysis_visuals.py`, `tableau_list_dashboards`) are gone. Either reuse it in `_dashboard_line`, or delete it and its tests, so vulture doesn't report dead code.
- pr_info/steps/step_5.md (ALGORITHM ~line 96, TESTS ~line 113): say how argparse usage errors become exactly one stderr line with exit 2, e.g. an `ArgumentParser` subclass that overrides `error()` to write one line and exit with 2. Update the ALGORITHM so the 'no argument' and 'two arguments' TESTS items can pass.
- pr_info/steps/step_6.md (~line 67): apply the issue's rule to the command's dashboard section: show a dashboard title only when the dashboard has a title zone. Add a TESTS item that checks both cases, a dashboard with a title zone and one without.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_6.md:96 — high — `_worksheet_section` is the core of this step, but no TESTS item covers its main lines: shelves and marks in file order, sorts, reference lines without an id (D10), the `hidden` line, the `datasource` line only when there are several datasources, and datasource filters under `### Filters`. The order of sheets, dashboards and actions by name (D11) is untested too. The step 4 tool tests don't exercise the command, so for the command these D5 parts are untested.
pr_info/steps/step_7.md:42 — medium — HOW applies `_readable_text` inside the field reader in `describe/datasources.py`, but step 6 defines it in `describe/markdown.py`, which imports `datasources.py`. That makes an import cycle and mixes reading with writing (#96). The reader should return the `_runs_text` result, and the Markdown writer should apply `_readable_text`.
pr_info/steps/step_8.md:26 — medium — HOW applies `_readable_text` inside the `describe/sheets.py` reader, while the ALGORITHM (line 41) returns only `_runs_text`. `sheets.py` can't import `markdown.py` without a cycle. The step should say that the writer applies `_readable_text` to the annotation text.
pr_info/steps/step_7.md:94 — medium — D11 says aliases, groups and group members are sorted by value, but no TESTS item checks that order. "Each part appears / changes" doesn't catch unsorted output, which would break the stable-diff goal.
pr_info/steps/summary.md:31 — low — The summary says `_overview_line`, `_detail_block`, `_format_zone_block` and `_read_dashboard` move from `tools/analysis_visuals.py`. They already live in `worksheet_view.py` and `dashboard_layout_xml.py`; only `_match` and `_fit_overview` move. Moving the others into `tools` would make them unusable for the command.
pr_info/steps/step_5.md:95 — low — `_Parser` has no `description=` help text naming the exit codes, as `checks/command.py` has. The planning principles say commands are documented in their CLI help text.

**Decisions**:

tasks

- pr_info/steps/step_6.md (~line 96): add TESTS items for `_worksheet_section` in the command output. Cover shelves and marks in file order, sorts, reference lines with no id (D10), the `hidden` line, the `datasource` line shown only when there are several datasources, and datasource filters under `### Filters`. Also add a TESTS item that checks sheets, dashboards and actions come out sorted by name (D11).
- pr_info/steps/step_7.md (~line 42): change HOW so the field reader in `describe/datasources.py` returns only the `_runs_text` result. The Markdown writer in `describe/markdown.py` then applies `_readable_text`. This avoids the datasources→markdown import cycle and keeps reading apart from writing.
- pr_info/steps/step_8.md (~line 26): make HOW match the ALGORITHM (line 41). The `describe/sheets.py` reader returns only `_runs_text`, and the Markdown writer applies `_readable_text` to the annotation text. `sheets.py` must not import `markdown.py`.
- pr_info/steps/step_7.md (~line 94): add a TESTS item that feeds aliases, groups and group members in unsorted file order. It checks the output lists them sorted by value (D11).
- pr_info/steps/summary.md (~line 31): correct the list of moved helpers. Only `_match` and `_fit_overview` move from `tools/analysis_visuals.py`. `_overview_line`, `_detail_block`, `_format_zone_block` and `_read_dashboard` already live in `worksheet_view.py` and `dashboard_layout_xml.py` and stay there.
- pr_info/steps/step_5.md (~line 95): give `_Parser` a `description=` help text that names the exit codes, following `checks/command.py`.

**Changes**:

applied
applied
applied
applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

pr_info/steps/step_5.md:131 — high — The step builds the Sets, bin and Parameters sections of the command and sets D11/D10 rules for them: set members sorted by value, parameter list values in file order, set and bin references shown by caption. No TESTS item covers any of this. `demo.twbx` has no sets, parameters or bins (see `tests/sample_workbooks/basic/README.md`), so "the sections of demo.twbx" doesn't reach them. Needed: a markdown TESTS item on a workbook with a manual set whose members are stored unsorted, a top-N set, a bin with size, a range parameter with step and a list parameter (values in file order, not sorted). It checks the lines, the order and that references appear by caption.
pr_info/steps/step_6.md:40 — medium — The command's dashboard section prints device layouts ("one line each, name and zone count"), a layout part of D5, but no TESTS item in step 6 checks that line.

**Decisions**:

tasks

- pr_info/steps/step_5.md (~line 131): add a markdown TESTS item that runs on a workbook with a manual set (members stored unsorted), a top-N set, a bin with a size, a range parameter with a step, and a list parameter. It checks that the Sets, bin and Parameters lines appear, that set members are sorted by value, that list-parameter values keep file order (not sorted), and that set and bin references show by caption.

**Changes**:

applied
applied

## Round 4 — 2026-12-27

**Findings**:

pr_info/steps/step_5.md:128 — high — This UTF-8 test puts the emoji in a sheet name, but the step 5 output has no sheet sections yet (they come in step 6). The emoji never reaches stdout, so the test passes without checking UTF-8. Put the non-ASCII character in something step 5 prints: the file name in the `#` title, a datasource caption or a parameter value.
pr_info/steps/step_5.md:135 — high — This test asks that every changed line names the new calculated field, which the planned output can't satisfy. Under `### Calculated fields` (lines 57–62), one new field adds the type line `- real`, two lines of three backticks and the formula line. None of these can name the field itself. Change the assertion to a few added lines, nothing removed, and the field's own lines (`### Fields` item and `####` heading) present.

**Decisions**:

tasks

- pr_info/steps/step_5.md (~line 128): move the non-ASCII character (emoji) in the UTF-8 test to something step 5 already prints, such as the file name in the `#` title, a datasource caption or a parameter value. The test must check that this text reaches stdout as UTF-8. Don't put it in a sheet name: sheet sections only arrive in step 6.
- pr_info/steps/step_5.md (~line 135): change the new-calculated-field diff assertion. It should check that only a few lines were added and none removed, and that the field's own lines are present: its `### Fields` item and its `####` heading. Drop the rule that every changed line names the field, because the type line, the code fences and the formula line under `### Calculated fields` can't name it.

**Changes**:

applied
applied
applied

## Round 5 — 2026-12-27

**Findings**:

`pr_info/steps/step_6.md:36` — medium — Step 6's prompt promises a story section in the command ("dashboards and stories"), but HOW only describes dashboards, and no TESTS item checks how a story (its story points and their sheets) is written. The command could leave stories out and every planned test would still pass, against D5 ("layout") and D11 (sorted by name).

**Decisions**:

dismiss

**Changes**:

dismiss
