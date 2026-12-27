# Step 2: the sample keeps both measures when Sheet 1 also sorts, filters or colours by Amount

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`).
Step 1 fixed `_measure_values`; this step adds the tool-level tests of case FILT-06 and of
decision 4 on `demo.twbx`. No source change is expected. One commit.

## Note

The repair of step 1 reads the `<column role='measure'>` copies in the sheet's
`<datasource-dependencies>`. Each tool used below (`tableau_add_sort`,
`tableau_add_worksheet_filter`, `tableau_add_encoding`) calls `_add_dependencies`, which
always copies the field's `<column>` (Amount, `role='measure'`; for the calculated field of
test 3 its own copy) into Sheet 1's `<datasource-dependencies>`. So the copy the repair
needs is always there.

## WHERE

- `tests/tools/test_describe_workbook_visuals.py`: next to
  `test_sample_lists_the_measures_behind_multiple_values`
- `tests/tools/test_field_dependencies.py`: next to
  `test_sample_amount_is_used_through_measure_values`
- `tests/tools/test_calc_field_remove.py`: next to
  `test_field_on_the_rows_of_a_sheet_is_refused`

## WHAT

Tests 1 and 2 are parametrized over the other use of `SUM(Amount)` on Sheet 1 of the
sample (fixtures `sample` and `run_tool`). Each case is one tool call, given as
`(tool, input model, kwargs, place)`; `place` is the name `tableau_get_field_dependencies`
gives that use. All three write `[sum:Amount:qk]`, the instance Measure Values already shows:

| id | tool call | place |
|---|---|---|
| `sort` | `sorts.tableau_add_sort` / `sorts.AddSortInput`, `worksheet_name="Sheet 1"`, `field_name="Product"`, `sort_type="field"`, `sort_by_field="Amount"`, `direction="DESC"` | `sort` |
| `range_filter` | `filters_worksheet.tableau_add_worksheet_filter` / `filters_worksheet.AddWorksheetFilterInput`, `worksheet_name="Sheet 1"`, `field_name="Amount"`, `filter_type="quantitative"`, `mode="min"`, `min_value="100"` | `filter` |
| `colour` | `encodings.tableau_add_encoding` / `encodings.AddEncodingInput`, `worksheet_name="Sheet 1"`, `encoding_type="color"`, `field_name="Amount"`, `aggregation="sum"` | `color` |

`filepath=str(path)` is added to each call. Share the three cases between the two test
files only if a common helper already exists; otherwise define the list in each file.

1. `test_sample_keeps_both_measures_when_amount_is_also_used` (describe): run the case's
   tool, then `_lines(run_tool, path, "Sheet 1")`; every line with `Measure Values`
   contains `Measure Values (row count, SUM(Amount))`, and there is at least one such line.
2. `test_sample_amount_is_used_by_measure_values_and_its_other_place` (field
   dependencies): run the case's tool, then `_run(run_tool, path, "Amount")`; assert
   `f"Measure Values (sum), {place} (1 sheet): Sheet 1" in reply.split("\n")`, i.e.
   `Measure Values (sum), sort (1 sheet): Sheet 1` for the sort case. Order:
   `_Scanner.walk` records the Measure Values uses when it enters the sheet, before it
   reads the sheet's children, and `_use_lines` moves only `rows`, `columns` and `pages`
   ahead of the rest; so `Measure Values (sum)` comes before `sort`, `filter` and `color`
   (analytical: the current code drops the Measure Values use, so this order can only
   be run after step 1).
3. `test_calc_field_sorted_by_and_in_measure_values_names_both` (decision 4), in
   `tests/tools/test_calc_field_remove.py`, fixtures `sample` and `run_tool`: add the
   calculated field `Double` with formula `[Amount] * 2` to the sample
   (`cf.tableau_add_calculated_field`), then sort Sheet 1 by it (`sorts.tableau_add_sort`,
   `field_name="Product"`, `sort_type="field"`, `sort_by_field="Double"`,
   `direction="DESC"`). `text = _refusal(run_tool, path, "Double")`; then
   `lines = text.splitlines()`. Assert
   `lines[0] == "Can't remove 'Double': first remove it from sheet 'Sheet 1' (sort)."` and
   `"Sheet 'Sheet 1' (Measure Values (sum)): no tool can change it." in lines[1]`.
   `Measure Values (sum)` is no place in `_CHANGEABLE` and `field_removal.py` stays
   unchanged, so this use goes into the "no tool can change it" note, not the first line.

## HOW

Import `sorts`, `filters_worksheet` and `encodings` from `tableau_local_mcp.tools` where
the test file does not import them yet.

## ALGORITHM

None.

## DATA

None.

## TESTS

- `tests/tools/test_describe_workbook_visuals.py`: test 1 (cases `sort`, `range_filter`,
  `colour`)
- `tests/tools/test_field_dependencies.py`: test 2 (the same cases)
- `tests/tools/test_calc_field_remove.py`: test 3

Slow or integration tests: none.
