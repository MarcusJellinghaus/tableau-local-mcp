# Step 25: quoted members of worksheet filters

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 25 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/filters_worksheet.py` (`tableau_add_worksheet_filter`)
- Tests: `tests/schema_cases/cases_filters.py`, `tests/tools/test_filters_worksheet.py`

## WHAT

String members are written quoted, as `tableau_add_datasource_filter` does:
`member='"East"'` (lxml writes `&quot;East&quot;`). Applies to include (one and several
values) and exclude.

```python
def _member(value: str, column: etree._Element) -> str:
    """Quote a member value for a string field; other datatypes stay as given."""
```

## HOW

- Same quoting as `tableau_add_datasource_filter` (`f'"{value}"'`), limited to fields of
  datatype `string` (the issue's "string members"); numbers and dates stay as given.
- A value already in quotes stays as is.
- The column is `info["column_elem"]` from `_resolve_field_full`.

## ALGORITHM

```
quote = info["column_elem"].get("datatype", "string") == "string"
member = f'"{v}"' if quote and not v.startswith('"') else v
```

## DATA

Reply as today (shows the unquoted values).

## Size

`filters_worksheet.py` is at risk (summary, "600-line limit"). If `_member` would push it past
600, `tableau_add_relative_date_filter` moves to a new `tools/filters_relative_date.py`
(registered in `server.py`), unless step 24 already moved it; the step says so.

## TESTS

- Cases: include one value, include two values, exclude (xpath
  `//groupfilter[@member='"East"']`).
- `test_filters_worksheet.py`: an integer field's member stays unquoted; existing tests that
  assert unquoted string members change.
- Slow / integration tests: none.
