# Step 6: LLM test cases

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_6.md`, then implement step 6 only.
> Keep it minimal and leave the project's checks and tests passing. Don't run LLM test
> sessions.

## WHERE

- `tests/LLM_TEST_PLAN.md`
- `tests/llm_test_setups.py`

## WHAT

No new function. Two rows, two `BEFORE` entries and one field constant built with `_field`.

## HOW

- `READ-11` (level `full`, after `READ-10`): "Where is Sheet 1 in demo.twbx used, and how is
  its ratio calculated?"
  Check: "Setup: field `Ratio` on Sheet 1, which sits on the dashboard Overview. Names
  Overview and gives the formula".
- `WS-15` (level `full`, after `WS-14`): "Add a chart to demo.twbx with bars for the monthly
  sales and a line for the monthly net amount. Save."
  Check: "Setup: field Net Amount. One sheet, the two measures on Rows as a dual axis, Bar
  and Line, Order Date at month level on Columns".
- Setups reuse the existing helpers, with a row-level formula such as `[Amount] / 1000` and
  an unused calculation number:

```python
"READ-11": _with(_fields(_RATIO), *_on_sheet(<number>, _RATIO), *_dashboards("Overview")),
"WS-15": _with_fields(_NET),
```

- Coverage table: `READ-11` in the "Overview" row, `WS-15` in "Combo chart and totals".

## ALGORITHM

None.

## DATA

None.

## TESTS

`tests/test_llm_test_run.py` already checks that each setup belongs to a case with
`Setup:` and prepares a valid workbook; no new test.

Slow or integration tests: `tests/test_llm_test_run.py`.
