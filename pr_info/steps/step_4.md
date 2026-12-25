# Step 4 — `calc_fields.py`: insert new calculated fields in datasource order

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_4.md`). Implement step 4 only:
> write the tests in `tests/tools/test_calc_fields.py` (new) and `tests/test_schemas.py` first, see them fail, then
> change `src/tableau_local_mcp/tools/calc_fields.py`. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/calc_fields.py`
- `tests/tools/test_calc_fields.py` (new; uses the `write_twb` and `run_tool` fixtures),
  `tests/test_schemas.py` (uses `run_tool`)

## WHAT

`tableau_add_calculated_field` (signature unchanged).

## HOW

- Import `_insert_in_ds_order` from `xml_helpers`.
- Replace `col_elem = etree.SubElement(ds, "column")` with `col_elem = _insert_in_ds_order(ds, "column")`.
  Attributes and the nested `<calculation>` stay as they are.

## ALGORITHM

None (one-line change).

## DATA

Reply unchanged.

## TESTS

`tests/tools/test_calc_fields.py`:
- Datasource with `<column …/>` then `<layout …/>`: after `tableau_add_calculated_field`, the new column
  comes directly after the last existing column, before `<layout>` (fails today: appended after `<layout>`).

`tests/test_schemas.py`:
- On `workbook_with_sheet`: `tableau_add_calculated_field` → `schema_errors(path) == []`.

Slow / integration tests: none.
