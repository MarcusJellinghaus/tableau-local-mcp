# Step 5 — `formatting.py`: find the right column, error for an unknown field

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_5.md`). Implement step 5 only:
> write the tests in `tests/tools/test_formatting.py` (new) first, see them fail, then change
> `src/tableau_local_mcp/tools/formatting.py`. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/formatting.py`
- `tests/tools/test_formatting.py` (new; uses the `write_twb` and `run_tool` fixtures)

## WHAT

`tableau_format_field` (signature unchanged). The `<format>` element it writes stays (out of scope).

## HOW

- Replace the `.//column` loop with `target_col = _find_column_in_ds(ds, params.field_name, ignore_case=True)`.
- `None` → `return f"Error: Field '{params.field_name}' not found in datasource '{ds_caption}'."`;
  remove the code that creates a new column.

## ALGORITHM

```
ds, cap = _find_datasource(tree, params.datasource_name)
col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
if col is None: return "Error: Field ... not found ..."
replace format-string <format> as today
```

## DATA

Reply unchanged on success; new error text for an unknown field.

## TESTS

`tests/tools/test_formatting.py`:
- Unknown field → `Error: Field 'X' not found …`; the datasource has no new column (fails today).
- Datasource whose `<connection>` holds a raw `<column name='Amount'/>` → the `<format>` lands on the
  top-level `[Amount]` column.
- `tests/test_round_trips.py` (existing "format" case) keeps passing.

Slow / integration tests: none.
