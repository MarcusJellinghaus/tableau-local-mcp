# Step 5: months

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_5.md`, then implement step 5 only.
> Write the tests first, then the code. Keep it minimal and leave the project's checks and
> tests passing.

## WHERE

- `src/tableau_local_mcp/field_refs.py`
- `src/tableau_local_mcp/tools/worksheet_shelves.py`, `worksheets_create.py`,
  `worksheets_combo.py`
- `README.md`, `docs/architecture/architecture.md`
- `tests/test_field_refs.py`, new `tests/tools/test_month_hint.py`

## WHAT

```python
def _month_hint(root: etree._Element, text: str, ds: etree._Element) -> str
```

## HOW

- `MONTH(…)` is not accepted. The lookup (`_resolve_field_full`) is unchanged; the helper is
  called only after a lookup failed.
- It matches `MONTH` and `MONTH-TRUNC` in any letter case, with or without brackets around
  the field, and never raises (catch `ToolFailure` of `_resolve_any_field`).
- Only for a real date field: datatype `date` or `datetime`, not a group
  (`_is_group`), not aggregated (`_is_aggregated`).
- Spell both forms with `_field_info`: short form for a field of `ds`, the long form
  `[datasource].[…]` for another datasource.
- Append it to the existing errors:
  - `_shelf_refs`: `Field 'X' not found in datasource.` + hint
  - `create_worksheet`: keep the list of all unresolved fields; add `.` and the hints only
    when there is a hint
  - `create_combo_chart`: the dimension and measure errors
- Descriptions (short; the tool-list limit is shared): explain both forms in the `rows`
  input of `modify_shelves` and `create_worksheet` (for the latter also covering color,
  size, label and detail) and in `dimensions` of `create_combo_chart`, where
  `['Order Date']` is replaced. Regenerate the tool and description snapshots.

## ALGORITHM

```
match = MONTH(-TRUNC)?( inner ) over the whole text, else ""
target, info = _resolve_any_field(root, inner, ds); ToolFailure or None: ""
column is no real date field: ""
spell mn:…:ok and tmn:…:qk
return the sentence
```

## DATA

```
 For all years added together (January to December) use 'mn:Order Date:ok'; for a timeline, one point per month and year, 'tmn:Order Date:qk'.
```

## TESTS

- Helper, parametrized: both function names, brackets, letter case; text field, unknown
  field, unknown datasource, plain text give `""`.
- Each of the three tools: the error carries both spellings, and the workbook is unchanged.
- The two spellings from the error work in `modify_shelves`.
- A field really named `MONTH(Order Date)` is used as that field.
- `create_worksheet` with `MONTH(Order Date)` and an unknown field lists both.

Slow or integration tests: `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`.
