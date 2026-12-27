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

## Round 2 — 2026-12-27

**Findings**:

`pr_info/steps/step_2.md:60` — high — Test 3 says the first line of the refusal holds both `Measure Values (sum)` and `sort`, and that assertion will fail. In `field_removal.py`, `Measure Values (sum)` is not in `_SHEET_PLACES`, so it is not in `_CHANGEABLE`. The use therefore goes to the `fixed` list, which is printed on the second line as `Sheet 'Sheet 1' (Measure Values (sum)): no tool can change it.` The first line is only `Can't remove 'Double': first remove it from sheet 'Sheet 1' (sort).` (analytical). Because `field_removal.py` must stay unchanged (decision 4), the test should assert `sheet 'Sheet 1' (sort)` on the first line and `Measure Values (sum)` on the second.
`pr_info/steps/summary.md:51` — medium — "the reply names both uses" should say where each one appears: the sort in the "first remove it from" line, Measure Values in the "no tool can change it" note. Otherwise step 2 inherits the wrong expectation above.
`pr_info/steps/summary.md:63` — medium — `field_uses.py` is at 584 of 600 lines. The new repair code (about 12 lines) plus the longer docstring leaves almost no room. The plan gives no fallback if the file-size check fails, for example a shorter list comprehension for `measures` and `covered`, or a tighter docstring. Add a one-line instruction for that case, so the implementer doesn't add an allowlist entry or a new module, which the summary rules out ("Created: none").
`pr_info/steps/step_1.md:78` — low — The issue's Tests section lists "sorted by the average" and "continuous date filter" right after the `demo.twbx` cases. The plan covers both only with synthetic-XML unit tests. Either say that unit-level coverage is meant to be enough for these two, or add them to the parametrized tool tests in step 2.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (Test 3, around line 60), fix the expected refusal reply. `Measure Values (sum)` is not in `_CHANGEABLE` and `field_removal.py` stays unchanged, so it lands in the `fixed` list. Assert that the first line is `Can't remove 'Double': first remove it from sheet 'Sheet 1' (sort).` and that the second line contains `Sheet 'Sheet 1' (Measure Values (sum)): no tool can change it.`
- In pr_info/steps/summary.md (around line 51), replace 'the reply names both uses' with where each use appears: the sort in the 'first remove it from' line, and Measure Values in the 'no tool can change it' note.
- In pr_info/steps/summary.md (around line 63), add a one-line fallback for the case where `field_uses.py` goes over the 600-line limit. Shorten the `measures`/`covered` comprehensions and tighten the docstring. Do not add an allowlist entry or a new module.
- In pr_info/steps/step_1.md (around line 78), state explicitly that the synthetic-XML unit tests are enough for the 'sorted by the average' and 'continuous date filter' cases from the issue's Tests section, so no `demo.twbx` tool test is added for them.

**Changes**:

applied
applied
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
