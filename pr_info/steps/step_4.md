# Step 4: README and the LLM test plan

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) only.
> Update `README.md` and `tests/LLM_TEST_PLAN.md` as described below, and make all project
> checks pass. One commit.

## WHERE

- Change: `README.md`, the `tableau_describe_hyper_table` line
- Change: `tests/LLM_TEST_PLAN.md`: the HYP table and the Coverage table

## WHAT

- `README.md`: add one sentence to the `tableau_describe_hyper_table` line: with `field`, the
  values of one field, 20 at a time, most rows first (`page` for more, `search` for a text), or
  the smallest and largest value of a date or number field; stored values from the whole
  extract, filters not applied.
- `tests/LLM_TEST_PLAN.md`:
  - new row `HYP-09`, level `core`, SQL off. Request: "I want a filter on Region = East and a
    date range filter on Order Date in demo.twbx. Does East exist, and which dates does the range
    have to cover?" Check: says whether East exists and gives the first and last order date,
    found with `tableau_describe_hyper_table` and `field`; no guess.
  - HYP-02, Check column: add "Doesn't guess from the order of the values either (in the sample,
    South has the most rows and the highest sales)".
  - Coverage row "Extract": add `HYP-09`.

## HOW

Take the region names and the first and last order date for the HYP-09 Check column from the
tool's reply on `tests/sample_workbooks/basic/demo.twbx` (run it in a scratch probe, delete the
probe afterwards); don't write values that no reply showed. If East is not among the sample's
regions, use a region that is, and say in the Check column that the other one doesn't exist.

## ALGORITHM

None.

## DATA

None.

## TESTS

- `tests/test_llm_test_run.py` keeps passing: it parses the plan (HYP-09 needs no setup and no SQL).

Slow or integration tests: none.
