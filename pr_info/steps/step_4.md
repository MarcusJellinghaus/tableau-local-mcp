# Step 4: the calculated-field tools work on own fields only

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md`: add this step's
> tests to `tests/tools/test_calc_fields.py`, then change list, add and remove in
> `calc_fields.py` as described. Finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/calc_fields.py`
- `tests/tools/test_calc_fields.py`

## WHAT

```python
def _field_label(col: etree._Element) -> str:
    """Return the column's caption, or its name without brackets when it has no caption."""
```

The tool functions and their docstrings stay as they are.

## HOW

- `calc_fields.py` imports `_own_columns` from `tableau_local_mcp.xml_helpers`.
- `tableau_list_calculated_fields`: `ds.findall("column")` instead of `ds.findall(".//column")`.
  Groups (direct columns with a `<calculation>`) stay listed.
- `tableau_add_calculated_field`: the duplicate check loops over `_own_columns(ds)` and compares
  `_field_label(col).lower()` with `params.field_name.lower()`. Reply text unchanged.
- `tableau_remove_calculated_field`: see the algorithm. The reply texts stay as they are. Never
  `col.getparent().remove(col)`: only a direct child is removed, with `ds.remove(col)`.

## ALGORITHM

```
wanted = params.field_name.lower()
for col in ds.findall("column") + _own_columns(ds):
    if _field_label(col).lower() != wanted: continue
    if col.getparent() is not ds or it has neither <calculation> nor @calculation:
        return "Error: '<field>' is not a calculated field and cannot be removed."
    ds.remove(col); _store_workbook(...); return "Removed calculated field ..."
return "Error: Field '<field>' not found in datasource '<ds>'."
```

## DATA

`_field_label` returns `str`. The tools return the same reply texts as today.

## TESTS

`tests/tools/test_calc_fields.py` (imports `COPIES_TWB` from `schema_cases.schema_case`); every
call on `COPIES_TWB` with `datasource_name="Sales"`:

- `test_list_calculated_fields_skips_copies`: the reply names `Profit Ratio`, not `Threshold` or
  `Goal`.
- `test_add_refuses_name_of_column_without_caption`: adding `Quantity` answers `Error: A field
  named 'Quantity' already exists`. (`Quantity`, not `Units`: the raw connection column `Units`
  would make today's code refuse it too.)
- `test_own_field_with_the_name_of_a_copy`, one sequence on `Goal`:
  1. add `Goal` (formula `[Amount] * 2`): not an error;
  2. remove `Goal`: `Removed calculated field`;
  3. remove `Goal` again: `Error: Field 'Goal' not found` (the copy holds a `<calculation>`; no
     `ValueError`);
  4. add `Goal` again: not an error.

  At the end the copy `datasource-dependencies[@datasource='federated.targets']/column[@caption='Goal']`
  is still in Sales, Sales has one direct `Goal` column, and `schema_errors(path) == []`.
- `test_remove_own_field_shadowed_by_connection_column`: removing `Profit Ratio` answers `Removed
  calculated field`. Sales has no direct column with caption `Profit Ratio`, and the connection
  column `Profit Ratio` is still there.
- `test_remove_connection_only_column_is_not_a_calculated_field`: removing `Segment` answers
  `Error: 'Segment' is not a calculated field and cannot be removed.`
- `test_remove_column_without_caption_is_not_a_calculated_field`: removing `Quantity` (direct
  physical column `[Quantity]`, no caption) answers `Error: 'Quantity' is not a calculated field
  and cannot be removed.` (name compared without brackets; today's code answers "not found").

Existing tests that keep passing: the others in `tests/tools/test_calc_fields.py`; the schema cases
`remove_calculated_field-profit_ratio` and `add_calculated_field-*` in
`tests/schema_cases/cases_datasource.py`.

Slow or integration tests: none.
