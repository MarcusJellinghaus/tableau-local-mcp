# Step 5: LLM test case WS-13: two measures as two charts below each other

## WHERE

- `tests/LLM_TEST_PLAN.md`: the WS table, the Coverage table, "What must be visible"
- `tests/llm_test_setups.py`: `BEFORE`

## WHAT

- New row after WS-12 in the WS table:
  `| WS-13 | In demo.twbx, show the sales and the net amount per region as two charts below each other, each with its own axis. Save. | Setup: field Net Amount. One sheet. The two measures sit on one shelf joined with ` + ` (`(… + …)`), never nested with ` / `; Region nested in front of them or on the other shelf | full | |`
- `BEFORE["WS-13"] = _with_fields(_NET)` (demo.twbx has only one measure).
- Coverage table: add WS-13 to the rows "Create, copy, rename, remove sheets" and
  "Change a sheet".
- "What must be visible": `- `WS-13`: two charts below each other per region, each with
  its own axis`. Put it in the first list: its setup exists.

## HOW

The check text must contain "Setup:", which `tests/test_llm_test_run.py` requires for
every case in `BEFORE`.

## ALGORITHM

None.

## DATA

None.

## TESTS

- Existing `tests/test_llm_test_run.py` covers the new entry (the plan lists it with
  "Setup:", and its setup runs on a copy of the sample).
- Slow or integration tests: none.

## LLM prompt

Read `pr_info/steps/summary.md` and `pr_info/steps/step_5.md`. Implement step 5 only:
add case WS-13 to `tests/LLM_TEST_PLAN.md` (WS table, Coverage table, "What must be
visible") and its setup to `BEFORE` in `tests/llm_test_setups.py`. Run the project's
checks and make one commit.
