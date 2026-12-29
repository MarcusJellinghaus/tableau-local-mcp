# review-plan review log 1

## Round 1 — 2026-12-29

**Findings**:

`pr_info/steps/step_4.md:15` — medium — Steps 2, 3 and 4 put about 30 tests into one new file, `tests/tools/test_tooltip_dimensions.py`, and each test builds its own sheet. That file will probably go over the 600-line limit. Put step 4's `tableau_set_tooltip` tests in their own file, for example `tests/tools/test_tooltip_placeholders.py`.
`pr_info/steps/step_4.md:42` — low — `ref_for` uses the suffix of the typed placeholder. So a typed `none:Order Date:qk` won't find `attr:Order Date:ok` on Tooltip and stays `none:`. The issue says rule 2 also applies when the caller typed `none:`. Either look up the field's `attr:` by field name, or say in the plan that this edge case is accepted.
`pr_info/steps/step_6.md:6` — low — Step 6 only adds one row to `tests/LLM_TEST_PLAN.md` and has no tests. The planning principles say to merge tiny steps, so this belongs in step 5 (or step 3).

**Decisions**:

tasks

- In pr_info/steps/step_4.md, move the planned `tableau_set_tooltip` tests out of `tests/tools/test_tooltip_dimensions.py` into a new file `tests/tools/test_tooltip_placeholders.py`, and update the file list of step 4 to match. This keeps each test file under the 600-line limit.
- In pr_info/steps/step_4.md (around line 42), change `ref_for` so it finds the field's existing `attr:` instance on Tooltip by field name, not by the suffix of the typed placeholder. A typed `none:Order Date:qk` must then resolve to `attr:Order Date:ok`, as the issue requires for rule 2. Add a planned test for this case.
- Merge pr_info/steps/step_6.md into pr_info/steps/step_5.md: move the `tests/LLM_TEST_PLAN.md` row into step 5, delete step_6.md, and update any step numbering or references in pr_info/ (e.g. the summary or plan index).

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-29

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
