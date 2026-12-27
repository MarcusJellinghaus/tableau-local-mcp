# Step 2: the sorted sample keeps both measures in describe and field dependencies

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`).
Step 1 fixed `_measure_values`; this step adds the tool-level tests of case FILT-06 on
`demo.twbx`. No source change is expected. One commit.

## Precondition

Sheet 1 of the sample must hold a `<column ... name='[Amount]' ... role='measure'>` copy in
its `<datasource-dependencies>`, which the repair of step 1 reads. If the new tests fail
because that copy is missing, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `tests/tools/test_describe_workbook_visuals.py`: next to
  `test_sample_lists_the_measures_behind_multiple_values`
- `tests/tools/test_field_dependencies.py`: next to
  `test_sample_amount_is_used_through_measure_values`

## WHAT

Two tests, each with the fixtures `sample` and `run_tool`. Each first sorts the sample:

```python
run_tool(
    sorts.tableau_add_sort,
    sorts.AddSortInput,
    filepath=str(path),
    worksheet_name="Sheet 1",
    field_name="Product",
    sort_type="field",
    sort_by_field="Amount",
    direction="DESC",
)
```

1. `test_sorted_sample_still_lists_both_measures` (describe): `_lines(run_tool, path,
   "Sheet 1")`; every line with `Measure Values` contains
   `Measure Values (row count, SUM(Amount))`, and there is at least one such line.
2. `test_sorted_sample_amount_is_used_by_sort_and_measure_values` (field dependencies):
   `_run(run_tool, path, "Amount")`; the reply names both `Measure Values (sum)` and
   `sort` for Sheet 1. Assert on the line that holds both, in the form the reply groups
   places of the same sheets (e.g. `Measure Values (sum), sort (1 sheet): Sheet 1`); run
   the test once to take the exact line.

## HOW

Import `sorts` from `tableau_local_mcp.tools` in both test files (if not imported yet).

## ALGORITHM

None.

## DATA

None.

## TESTS

- `tests/tools/test_describe_workbook_visuals.py`: test 1
- `tests/tools/test_field_dependencies.py`: test 2

Slow or integration tests: none.
