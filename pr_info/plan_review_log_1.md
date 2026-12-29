# review-plan review log 1

## Round 1 — 2026-12-29

**Findings**:

pr_info/steps/step_2.md:61 — medium — The issue says both encoding tools also remove the sheet's own legend card for the old field, but only the remove-colour test (line 59) checks the card. Add a card check to the replace test, i.e. a colour legend card shown with `tableau_set_legend` goes when `tableau_add_encoding` replaces the field.
pr_info/steps/step_3.md:49 — low — The issue says a legend "in a phone layout or a story" behaves as filter cards do. The refusal tests cover only the phone layout; add a legend in a story, which should give "no tool can change it".
pr_info/steps/step_1.md:115 — low — The layout-tree tests have no case for a legend node whose sheet lacks that encoding. That case should give the same "Worksheet 'X' has no … encoding." error as `tableau_add_dashboard_filter`.

**Decisions**:

tasks

- In pr_info/steps/step_2.md near line 61, add a test to the replace-encoding tests: show a colour legend card with `tableau_set_legend`, then replace the colour field with `tableau_add_encoding`, and assert the sheet's legend card for the old field is gone.
- In pr_info/steps/step_3.md near line 49, add a refusal test for a legend in a story. It should behave like filter cards and give the "no tool can change it" message, alongside the existing phone-layout case.
- In pr_info/steps/step_1.md near line 115, add a layout-tree test where a legend node names a sheet that lacks that encoding. Assert it raises the same "Worksheet 'X' has no … encoding." error as `tableau_add_dashboard_filter`.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-29

**Findings**:

pr_info/steps/step_4.md:40 — high — DASH-13's check text starts with "Setup:", but step 4 adds no entry to `BEFORE` in `tests/llm_test_setups.py`, and no existing setup puts a field on Sheet 1's Color. `test_setups_belong_to_cases_that_ask_for_one` in `tests/test_llm_test_run.py` requires every runnable case with "Setup:" to have a setup, so the step breaks the suite. Add `tests/llm_test_setups.py` to WHERE with a `DASH-13` setup: Overview from DASH-01 plus a hand-written `<color column=…>` and its column-instance on Sheet 1.
pr_info/steps/step_4.md:47 — high — The TESTS item "None new; the whole suite still passes" doesn't match the step. Adding DASH-13 with a setup needs that setup to pass `test_setups_belong_to_cases_that_ask_for_one` and `test_prepared_workbook_is_valid` (parametrized over `BEFORE`). Name these tests as the step's TESTS.
pr_info/steps/step_1.md:68 — medium — The new wrong-combination message replaces "Give parameter_name alone, or worksheet_name with field_name." The test at `tests/tools/test_parameter_control.py:118` matches the old text anchored with `\.$`, so it will fail. The step names neither that file nor the update.
pr_info/steps/step_2.md:57 — medium — Step 1 already puts about 13 test groups into `tests/tools/test_dashboard_legend.py`, and step 2 adds 9 more clean-up tests that run through the tools, which risks the 600-line limit. The clean-up tests cover `tools/encodings.py`, so they belong in their own file, e.g. `tests/tools/test_encoding_legends.py`.

**Decisions**:

tasks

- In pr_info/steps/step_4.md WHERE (near line 40), add `tests/llm_test_setups.py` and describe a `DASH-13` entry in `BEFORE`: the Overview dashboard from DASH-01 plus a hand-written `<color column=…>` encoding and its column-instance on Sheet 1, so that `test_setups_belong_to_cases_that_ask_for_one` passes.
- In pr_info/steps/step_4.md TESTS (near line 47), replace "None new; the whole suite still passes" with the tests the new DASH-13 setup must pass: `test_setups_belong_to_cases_that_ask_for_one` in `tests/test_llm_test_run.py` and `test_prepared_workbook_is_valid` (parametrized over `BEFORE`).
- In pr_info/steps/step_1.md near line 68, add `tests/tools/test_parameter_control.py` to WHERE and say that the test at line 118 must be updated to match the new wrong-combination message in place of "Give parameter_name alone, or worksheet_name with field_name."
- In pr_info/steps/step_2.md near line 57, put the encoding clean-up tests in a new file `tests/tools/test_encoding_legends.py` instead of `tests/tools/test_dashboard_legend.py`, and update the step's WHERE to match.

**Changes**:

applied
applied
applied
applied
applied

## Round 3 — 2026-12-29

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
