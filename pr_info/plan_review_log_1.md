# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:82 — medium — Step 1 requires every piece that `parameter_copies` inserts to be schema-valid, but no step 1 test checks this. Step 2 is the first check, and step_2.md:44-46 already plans to go back and fix step 1's fixture XML there. Fix: in step 1, add a test that `parameter_copies(BASE_TWB)` is schema-valid (like `test_copies_workbook_is_schema_valid`), or merge step 2 into step 1. Step 2 is only two `Case` entries and depends on step 1's fixture.
pr_info/steps/step_1.md:96 — low — `test_dependency_copies_finds_every_copy_of_a_field` uses only `[P]`/`[Q]`. The issue requires comparing names with `get()` because an apostrophe breaks an XPath string, and no test covers that. Fix: give one real copy a name with an apostrophe, e.g. `[P's]`.

**Decisions**:

tasks

- In pr_info/steps/step_1.md, add a test to step 1's test list that checks `parameter_copies(BASE_TWB)` is schema-valid (modelled on `test_copies_workbook_is_schema_valid`). Move the fixture XML fix planned in step_2.md:44-46 into step 1, so the fixture is valid from the start. Then update step_2.md so it no longer plans to fix step 1's fixture.
- In pr_info/steps/step_1.md, change `test_dependency_copies_finds_every_copy_of_a_field` so that one real copy has a name containing an apostrophe (e.g. `[P's]`). The test must still find every copy, which proves names are compared with `get()` and not built into an XPath string.

**Changes**:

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
