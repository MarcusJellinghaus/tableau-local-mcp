# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

`pr_info/steps/step_3.md:52` — medium — The pair `add_action-remove_action` (setup `_SHEET_2_ON_DASH`, `_FILTER_ACTION`, then `tableau_remove_action` `{"action_name": "A"}`) is the same call sequence as the existing case `remove_action-filter` (`tests/schema_cases/cases_dashboards.py:360-367`). Step 1 already makes the checker judge that case, so this pair adds a second test of the same thing. The `remove_worksheet_filter-*` and `remove_sort-*` cases cover "add, then remove" the same way. Either drop the pair and say in the plan that existing `CASES` cover "add, then remove", or swap it for an add/remove sequence that `CASES` doesn't have yet.
`pr_info/steps/summary.md:56` — medium — The pairs table and the count "6 pairs in `SUCCEEDS`" (line 67) list the duplicate `add_action-remove_action` pair. Update them with whatever the step_3 fix decides.
`pr_info/steps/step_1.md:36` — low — A `CHECKER_BUGS` entry puts a strict xfail on all of `test_modifying_tool_writes_valid_xml`. For that case, a later schema or xpath failure would also count as the expected failure and not show up. Consider limiting the mark to checker failures, for example by giving the checker assertion its own message and stating this limit in the dict's comment.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 52), drop the `add_action-remove_action` pair, because it repeats the existing `remove_action-filter` case in tests/schema_cases/cases_dashboards.py:360-367. Add a sentence saying that the existing `CASES` (`remove_action-*`, `remove_worksheet_filter-*`, `remove_sort-*`) already cover the 'add, then remove' sequence. Alternatively, replace the pair with an add/remove sequence that `CASES` does not have yet.
- In pr_info/steps/summary.md, update the pairs table (around line 56) and the count '6 pairs in `SUCCEEDS`' (line 67) so they match the step_3 change.
- In pr_info/steps/step_1.md (around line 36), give the checker assertion in `test_modifying_tool_writes_valid_xml` its own failure message. Then state in the `CHECKER_BUGS` dict's comment that a strict xfail entry also hides schema or xpath failures for that case, so entries must be removed as soon as the checker bug is fixed.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

`pr_info/steps/step_3.md:40` — low — The import list includes the `actions` tool module, but no pair calls an actions tool directly: both action pairs use `_FILTER_ACTION`, imported from `cases_dashboards`. As written, the new file gets an unused import, which ruff (F401) or pylint will flag. Drop `actions` from the list.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 40), remove the `actions` tool module from the import list. No pair calls an actions tool directly: both action pairs use `_FILTER_ACTION` from `cases_dashboards`, so the import would go unused and fail ruff F401 / pylint.

**Changes**:

applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
