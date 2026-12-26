# Step 17: number format

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 17 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/formatting.py` (`tableau_format_field`)
- `src/tableau_local_mcp/tools/workbook.py` (`tableau_list_fields`)
- Tests: `tests/schema_cases/cases_datasource.py` (new, added to `CASES`),
  `tests/tools/test_formatting.py`, `tests/tools/test_workbook.py`, `tests/test_round_trips.py`

## WHAT

- `tableau_format_field` sets `default-format='*' + format_string` on the `<column>` (TK) and
  writes no `<format>` child.
- `tableau_list_fields` shows `default-format` without the leading `*` in its Format column;
  the old `<format>` children of older workbooks are still read when there is no attribute.

## HOW

- `target_col.set("default-format", f"*{params.format_string}")`.
- Docstring of `tableau_format_field`: writes the field's default number / date format.
- `tableau_list_fields`: `fmt = col.get("default-format")`; `fmt.removeprefix("*")`.

## ALGORITHM

```
col = _find_column_in_ds(ds, field_name, ignore_case=True) or error
col.set("default-format", "*" + format_string)
```

## DATA

Reply as today.

## Size

`formatting.py` is at risk (summary, "600-line limit"); this step shrinks
`tableau_format_field`. If the file would still be past 600, `tableau_format_field` with its
input model moves to a new `tools/formatting_field.py` (registered in `server.py`), unless step
6 or 7 already moved it; the step says so. `workbook.py` stays below 600.

## TESTS

- Cases: format Amount with `$#,##0`
  (xpath `//column[@name='[Amount]'][@default-format='*$#,##0']`).
- `test_formatting.py` (line ~266) and `test_round_trips.py` (`FORMAT_XPATH`) assert the
  attribute instead of the `<format>` child.
- `test_workbook.py`: `tableau_list_fields` shows `` `$#,##0` `` for the formatted field.
- Slow / integration tests: none.
