# Step 1: `_own_columns`, `tableau_list_fields` and the test workbook

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`: add the test workbook
> `COPIES_TWB` to `tests/schema_cases/schema_case.py`, add this step's tests to
> `tests/schema_cases/test_schema_cases.py` and `tests/tools/test_workbook.py`, then add
> `_own_columns` to `xml_helpers.py` and use it in `tableau_list_fields`. Finish with one commit.

## WHERE

- `tests/schema_cases/schema_case.py`
- `tests/schema_cases/test_schema_cases.py`
- `tests/tools/test_workbook.py`
- `src/tableau_local_mcp/xml_helpers.py`
- `src/tableau_local_mcp/tools/workbook.py`
- `docs/architecture/architecture.md`

## WHAT

```python
# xml_helpers.py
def _own_columns(ds: etree._Element) -> list[etree._Element]:
    """Return the datasource's columns in document order, without the copies in <datasource-dependencies>."""
```

The docstring says why: a copy stands for a field of another datasource, which a formula of this
datasource uses.

## HOW

- `workbook.py` imports `_own_columns` from `tableau_local_mcp.xml_helpers`.
- `tableau_list_fields`: `columns = _own_columns(ds)` instead of `ds.findall(".//column")`.
  Nothing else changes in the tool.
- `architecture.md`: on the `xml_helpers.py` line, name `_own_columns` (a datasource's columns
  without the copies in `<datasource-dependencies>`).

## ALGORITHM

```
for each <column> under ds, in document order:
    keep it if it has no <datasource-dependencies> ancestor
return the kept columns
```

## DATA

- `_own_columns` returns `list[etree._Element]`; document order is kept, so the
  `tableau_list_fields` rows stay in today's order.

## TESTS

`tests/schema_cases/schema_case.py`:

- `COPIES_TWB`, built from `BASE_TWB` exactly as described in the summary's "Test workbook"
  section, with `_replace_once(text, old, new)`: it raises `ValueError` unless `text.count(old)
  == 1`, so a change to `BASE_TWB` can't leave an edit silently unapplied. A comment above
  `COPIES_TWB` says what it adds: copies of another datasource's fields in Sales.

`tests/schema_cases/test_schema_cases.py`:

- `test_copies_workbook_is_schema_valid`: write `COPIES_TWB` with `write_twb`, load it with
  `_parse_workbook(str(path))`, assert `schema_errors(path) == []`.

`tests/tools/test_workbook.py` (imports `COPIES_TWB` from `schema_cases.schema_case`):

- `test_list_fields_skips_copies_and_keeps_connection_columns`: `tableau_list_fields` with
  `datasource_name="Sales"`. The Name column of the table rows, in order, is
  `["Profit Ratio", "Units", "Segment", "Amount", "Region", "Order Date", "Profit Ratio", "[Units]", "[Quantity]"]`,
  and the reply ends with `**Total fields:** 9`. Neither `Threshold` nor `Goal` appears.

Precondition: if the schema rejects `COPIES_TWB` and no change to the test XML that keeps the
names and places from the summary's table fixes it, write one line to `pr_info/.blocked.txt` and
stop.

Slow or integration tests: none.
