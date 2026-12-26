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
