# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

- `pr_info/steps/step_5.md:45` — high — The TESTS item says "None", but this step edits `tests/LLM_TEST_PLAN.md`, which `tests/test_llm_test_run.py` reads. Clearing CALC-05's "waits for" cell makes the case runnable, so `test_setups_belong_to_cases_that_ask_for_one` will now check that it has a setup. TESTS should name that test file as the check for this step.
- `pr_info/steps/step_1.md:61` — low — The tool description in step 1 leaves out two limits that `summary.md` ("Known limits (stated in the tool description)") says it states: extract values aren't touched, and new fields in the formula may be missing from a sheet's dependencies. Make the two files agree before the snapshot is regenerated in step 1.

**Decisions**:

tasks

- In pr_info/steps/step_5.md (TESTS item, ~line 45), replace "None" with tests/test_llm_test_run.py. Say that clearing CALC-05's "waits for" cell makes the case runnable, so test_setups_belong_to_cases_that_ask_for_one must pass for it, and that this step runs that test file as its check.
- In pr_info/steps/step_1.md (~line 61), add the two limits that summary.md says the tool description states: extract values are not touched, and new fields referenced in the formula may be missing from a sheet's dependencies. The step 1 description text and summary.md's 'Known limits' list must match before the snapshot is regenerated.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:140 — low — The issue's Decisions table requires the reply to show the warnings from `_resolve_formula`, and the step 1 reply format includes them (line 111), but no TESTS item covers this. Add one case: a formula that references a datasource with no physical fields, and assert that the reply contains the `**Warning:**` line.

**Decisions**:

tasks

- In pr_info/steps/step_1.md, add an item to the TESTS section (~line 140): call the tool with a formula that references a datasource with no physical fields, and assert that the reply contains the `**Warning:**` line produced by `_resolve_formula`. This covers the issue's Decisions-table requirement that the reply shows resolver warnings.

**Changes**:

applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
