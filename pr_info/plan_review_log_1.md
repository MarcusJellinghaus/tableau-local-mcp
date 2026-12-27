# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

`pr_info/steps/step_10.md:19` — high — Plan creates an import cycle. Step 5 (`step_5.md:40`, `:53`) makes `describe/field_parts.py` import `_readable_text` from `describe/markdown_sheets.py`, which imports `describe/sheets.py` at module level. Step 10 then makes `describe/sheets.py` import `_compute_using` from `field_parts`. That gives sheets → field_parts → markdown_sheets → sheets, an ImportError at load time. Fix: put `_compute_using` in `describe/sheets.py` and import it from there in `field_parts`, or move `_readable_text` down into `describe/sheets.py`.
`pr_info/steps/step_4.md:69` — high — TESTS leaves out a test that must change. The ALGORITHM (`step_4.md:46`) replaces the error "Give title_text, hide_title or both." with "Give title_text, hide_title or a font option.", but `test_set_title_without_text_or_hide_title_is_an_error` (`tests/tools/test_titles_and_texts.py:381`) asserts the old text and is not listed.
`pr_info/steps/step_4.md:46` — medium — The new error text contradicts the summary's "no new reply texts" (`summary.md:3-5`, `:57-59`). Either keep the old message or state the new one in the summary.
`pr_info/steps/step_6.md:20` — medium — KISS: `SetInfo` already has a `field` attribute, and `_set_info` sets it to "" for manual sets (`describe/datasources.py:423`). Filling it there from the first member's `level` would let `_set_details` and `_set_text` show it the way they already show Top N's field. That makes the new `_set_field(root, ds, group)` unnecessary, and also the zipping of `_sets` with `_read_sets` in both `tools/sets.py` and `describe/markdown.py` (where `_set_lines` sorts after reading, so zipping is awkward).
`pr_info/steps/step_7.md:30` — medium — DRY: the plan adds a new local `_bare` helper to strip one pair of quotes. `value_keys._bare_key` already does this, and `worksheet_view` may import it because it sits in a lower layer. A second `_bare` would also clash in meaning with `reply_stop._bare`, which strips brackets and letter case.
`pr_info/steps/step_10.md:24` — medium — The plan reads only `column/calculation/table-calc` in `<datasource-dependencies>`. Quick table calculations that Tableau writes as `<column-instance>` children with their own `<table-calc>` (e.g. `pcto:` instances) are missed, so their "compute using" on a sheet is never shown. Either cover them or say in the step that they are out of scope.
`pr_info/steps/summary.md:62` — medium — "raise it in the same step if the added words need it" lets one issue grow `TOOL_LIST_LIMIT` on its own, but the issue says that budget (1,544 characters) is shared with the other issues of epic #195. If the budget doesn't fit, ask the owner instead of raising the limit; this applies to every step's TESTS line about `TOOL_LIST_LIMIT`.
`pr_info/steps/step_8.md:32` — low — `root` is a parameter of `_sheet_settings` that goes unused until step 9. Add it in step 9, where the legend part needs it, so step 8 leaves no unused argument for vulture to report.

**Decisions**:

tasks

- Break the import cycle in the plan: in pr_info/steps/step_10.md, put `_compute_using` in `describe/sheets.py`, and have `describe/field_parts.py` import it from there. Check that step_5.md (lines 40 and 53) and step_10.md (line 19) agree, so that sheets.py never imports field_parts or markdown_sheets.
- In pr_info/steps/step_4.md TESTS (around line 69), list the change to `test_set_title_without_text_or_hide_title_is_an_error` in tests/tools/test_titles_and_texts.py:381. It must assert the new error text "Give title_text, hide_title or a font option."
- In pr_info/steps/summary.md (lines 3-5 and 57-59), state the new title error reply "Give title_text, hide_title or a font option." as a changed reply text, so the summary no longer says there are no new reply texts.
- Simplify pr_info/steps/step_6.md: drop the new `_set_field(root, ds, group)` and the zipping of `_sets` with `_read_sets` in tools/sets.py and describe/markdown.py. Instead, have `_set_info` (describe/datasources.py:423) fill `SetInfo.field` for manual sets from the first member's `level`, so the existing `_set_details` / `_set_text` paths show it as they already do for Top N.
- In pr_info/steps/step_7.md (around line 30), drop the new local `_bare` helper and reuse `value_keys._bare_key` in `worksheet_view`.
- In pr_info/steps/step_10.md (around line 24), add a line saying that quick table calculations written as `<column-instance>` children with their own `<table-calc>` (for example `pcto:` instances) are out of scope for this step, so the plan's coverage is explicit.
- In pr_info/steps/summary.md:62 and in every step's TESTS line about `TOOL_LIST_LIMIT`, replace "raise it in the same step if the added words need it" with: the 1,544-character budget is shared across epic #195; if the added words don't fit, stop and ask the owner instead of raising the limit.
- In pr_info/steps/step_8.md (around line 32), remove the `root` parameter from `_sheet_settings`, and add it in step_9.md, where the legend part first uses it.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

`pr_info/steps/step_6.md:42` — medium — Contradiction: `_set_details` is told to show `s.field` "as `_set_line` already shows the field of a Top N set". That value is the stored column name `[Region]`, because `tableau_add_set` writes `level` from `field_col.get("name")`. But DATA (`step_6.md:58`) and TESTS (`step_6.md:67`) expect `field: Region`. Say whether the tool unbrackets the name, or change the expected text to `field: [Region]`.
`pr_info/steps/step_5.md:78` — medium — TESTS has no case where `name` matches several fields and checks that each match gets its detail lines. The issue requires this ("every match gets the extra details", analysis decision 3), and HOW (`step_5.md:58`) claims it, but no test covers it.

**Decisions**:

tasks

- Fix the contradiction in pr_info/steps/step_6.md. `SetInfo.field` holds the stored column name `[Region]`, because `tableau_add_set` writes `level` from `field_col.get("name")`. Choose one: (a) say in step 6 at line 42 that `_set_details` / `_set_line` strip the brackets before showing the field, or (b) change the expected text in DATA (line 58) and TESTS (line 67) to `field: [Region]`. Every place in the step must give the same expected output.
- In pr_info/steps/step_5.md TESTS (around line 78), add a test where `name` matches several fields. It must check that every match gets its own detail lines, as HOW (line 58) and the issue's analysis decision 3 require.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
