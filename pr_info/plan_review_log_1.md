# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_17.md:64 — medium — `SELECT 1.0/3` most likely returns a NUMERIC value (a Python Decimal), and today's code already prints Decimals unrounded. Only floats are rounded to two places, so this test probably passes before the change and never covers the removed rounding (worked out from the code, not run). Use a float such as `CAST(1 AS DOUBLE PRECISION)/3`; the size-budget query at line 69 has the same NUMERIC issue.
pr_info/steps/step_11.md:53 — medium — The overview does not handle sheets of kind "no view": the head line "the others with the default tooltip" would count them as default. The plan also doesn't say how today's second lookup ("Tooltip encoding" with text) maps to `_Tooltip.kind`, so that text could be lost against the issue's "what must stay readable" rule. There are no tests for either case.
pr_info/steps/step_9.md:88 — medium — The detail header shows only the sheet's own datasource. Today the reply lists every datasource the sheet depends on, so a sheet that blends several datasources loses information that is readable today.
pr_info/steps/step_9.md:7 — medium — Step 9 is too big for one commit: new formatters with unit tests, collector changes, the tool rewrite, the identifier round-trip tests and the rewrite of the old Markdown tests. Split it into (a) formatters and collector additions with `tests/test_worksheet_view.py`, then (b) the `tableau_analyze_visuals` rewrite.
pr_info/steps/step_5.md:48 — medium — The overview groups list captions only. The issue's rule "Fields with equal captions show their internal names too" is not applied to calculated fields, bins and groups, and no test covers it.
pr_info/steps/step_4.md:7 — low — Step 4 adds `name` to `DatasourceSelector`, so `tableau_list_calculated_fields` and `tableau_list_sets` show the parameter in their schema but ignore it until steps 5 and 6.
pr_info/steps/step_14.md:53 — low — No test checks that the action caption shown is accepted by `tableau_remove_action`, which the issue's Tests section requires ("Each identifier shown … is accepted by the tool that needs it").
pr_info/steps/step_10.md:56 — low — With `worksheet_name`, the reply lists the filters of every datasource, including datasources the sheet doesn't use. That conflicts with the rule that a narrowed call contains nothing about items that don't match.
pr_info/steps/step_9.md:72 — low — The overview's `N of M shown` counts worksheet lines, dashboard lines and the actions line as one total. That mixes kinds, so the count doesn't tell the reader how many worksheets were left out.

**Decisions**:

tasks

- In pr_info/steps/step_17.md (line 64 and the size-budget query at line 69), replace the NUMERIC-producing `SELECT 1.0/3` queries with float-producing ones (e.g. `CAST(1 AS DOUBLE PRECISION)/3`) so the tests fail before the change and actually cover the removed two-place float rounding.
- In pr_info/steps/step_11.md (~line 53), specify how sheets of kind "no view" are handled in the overview head line so they are not counted as default-tooltip sheets, state how today's "Tooltip encoding" lookup (with its text) maps to `_Tooltip.kind` so that text stays readable, and add tests for both cases.
- In pr_info/steps/step_9.md (~line 88), make the detail header list every datasource the sheet depends on (not only its own datasource), as today's reply does, and add a test with a sheet that blends several datasources.
- Split pr_info/steps/step_9.md into two steps: (a) formatters and collector additions with tests/test_worksheet_view.py, (b) the `tableau_analyze_visuals` rewrite with the identifier round-trip tests and the rewrite of the old Markdown tests; renumber later steps and update references in the summary/plan accordingly.
- In pr_info/steps/step_5.md (~line 48), apply the issue's rule "Fields with equal captions show their internal names too" to the overview's calculated fields, bins and groups lists, and add a test covering duplicate captions.
- In pr_info/steps/step_14.md (~line 53), add a test that the action caption shown in the reply is accepted by `tableau_remove_action`, per the issue's identifier round-trip requirement.
- In pr_info/steps/step_10.md (~line 56), when `worksheet_name` is given, restrict the reply to filters of the datasources that sheet uses, and add a test that filters of unused datasources are absent.

**Changes**:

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

pr_info/steps/step_10.md:54 — medium — When both `worksheet_name` and `dashboard_name` are given, today's reply shows the worksheet details and the dashboard zone blocks. The new algorithm returns only `_fit(blocks)` of the worksheets, so the zone blocks are silently dropped. The plan doesn't specify this combined case and no test covers it.
pr_info/steps/step_9.md:82 — medium — The detail lines `rows:` and `columns:` are built from chains found by `_chains`, and the plan doesn't say how the shelf structure is kept. Today the raw shelf text shows nesting `/`, crossing `*` and the parentheses of blended axes. The issue requires that whatever is readable today stays readable, so this structure would be lost. No test uses a shelf with several nested or crossed fields.
pr_info/steps/step_9.md:72 — medium — The overview line joins several shelf, encoding and filter fields with ", " but doesn't pass them through `_quoted`. This breaks the issue's rule "A name with a comma stands in quotes". Step_15.md:47 has the same gap for action sources and targets. Neither step tests a name that holds a comma.

**Decisions**:

tasks

- In pr_info/steps/step_10.md (~line 54), specify the combined case where both `worksheet_name` and `dashboard_name` are given so the reply keeps both the worksheet details and the dashboard zone blocks (as today), and add a test for this combined call.
- In pr_info/steps/step_9.md (~line 82), specify how the `rows:` and `columns:` detail lines keep the shelf structure (nesting `/`, crossing `*`, parentheses of blended axes) instead of only listing chains from `_chains`, and add a test using a shelf with several nested and crossed fields.
- In pr_info/steps/step_9.md (~line 72) and pr_info/steps/step_15.md (~line 47), pass each joined name (shelf, encoding and filter fields; action sources and targets) through `_quoted` so names holding a comma stand in quotes, and add a test in each step with a name that contains a comma.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

pr_info/steps/step_5.md:41 — high — Step 5 can't be built as written. It wants `_field_labels` run over all of the datasource's fields, but step 4 (pr_info/steps/step_4.md:42) puts the helper that collects those fields, `_datasource_fields`, in `tools/workbook.py`. `tools/calc_fields.py` may not import it: the `.importlinter` rule "Tool modules don't import each other" forbids that. Fix: in step 4, put `_datasource_fields` in a core module (e.g. `datasource_info.py`, next to `_field_labels`) so both tools can import it.

**Decisions**:

tasks

- In pr_info/steps/step_4.md (~line 42), place the `_datasource_fields` helper in a core module (e.g. `datasource_info.py`, next to `_field_labels`) instead of `tools/workbook.py`, and update pr_info/steps/step_5.md (~line 41) and any other step that uses it to import it from that core module, so `tools/calc_fields.py` does not import another tool module and the `.importlinter` rule "Tool modules don't import each other" holds.

**Changes**:

applied
applied

## Round 4 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
