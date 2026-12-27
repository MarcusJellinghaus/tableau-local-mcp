# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_2.md:39 — medium — The issue's Tests section asks for the range-filter and colour variants on `demo.twbx`, the same as the sort case (describe label and `tableau_get_field_dependencies`). The plan covers them only in step 1's synthetic-XML unit tests. Either add them as parametrized cases to the two step-2 tool tests, or say explicitly that unit-level coverage is enough.
pr_info/steps/step_2.md:45 — low — Test 2 tells the implementer to "run the test once to take the exact line". That makes the assertion copy whatever the code prints. The plan should state the expected reply line, including the order of `Measure Values (sum)` and `sort`, so the test checks a specified contract.
pr_info/steps/step_2.md:11 — low — The precondition and its `.blocked.txt` stop can never trigger. `tableau_add_sort` calls `_add_dependencies`, which always copies the sort-by field's `<column>` (Amount, `role='measure'`) into the sheet's `<datasource-dependencies>`. Drop the section or replace it with that fact.
pr_info/steps/summary.md:30 — low — The rationale "the existing tests, whose dependencies hold no `<column>` copies, stay valid" is not true for every test. `BASE_TWB` Sheet 1 holds an `[Amount]` `role='measure'` copy with `SUM(Amount)` on cols. So the `measure_values_aggregated_calc` place case in `tests/test_field_uses_places_sheet.py` will now also list `[sum:Amount:qk]`. That test still passes because it checks containment, but the stated reason should be corrected so the implementer isn't surprised.
pr_info/steps/summary.md:46 — low — The plan says decision 4 (a refused removal now names both the sort and Measure Values) follows from the change, but no step tests it. Add one removal-reply assertion, or mark it as unverified.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 39), add the range-filter and colour variants on `demo.twbx` as parametrized cases next to the sort case in both step-2 tool tests: the describe label test and the `tableau_get_field_dependencies` test. This meets the issue's Tests section.
- In pr_info/steps/step_2.md (around line 45), replace the instruction to 'run the test once to take the exact line' with the exact expected reply line for Test 2. Give the specified order of `Measure Values (sum)` and `sort`.
- In pr_info/steps/step_2.md (around line 11), remove the precondition and its `.blocked.txt` stop. Replace them with a note that `tableau_add_sort` calls `_add_dependencies`, which always copies the sort-by field's `<column>` (Amount, `role='measure'`) into the sheet's `<datasource-dependencies>`.
- In pr_info/steps/summary.md (around line 30), correct the rationale. `BASE_TWB` Sheet 1 holds an `[Amount]` `role='measure'` copy with `SUM(Amount)` on cols, so the `measure_values_aggregated_calc` place case in `tests/test_field_uses_places_sheet.py` will now also list `[sum:Amount:qk]`. It still passes because it checks containment.
- In the plan's step files, add a test for decision 4 (pr_info/steps/summary.md around line 46). Assert that a refused removal reply names both the sort and Measure Values.

**Changes**:

applied
applied
applied
applied
applied
applied
