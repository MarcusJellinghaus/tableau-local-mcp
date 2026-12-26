# Step 2: the shared lookups skip the copies

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`: add this step's
> tests to `tests/tools/test_field_copies.py`, then make `_find_column_in_ds` and
> `_resolve_field_full` fall back to `_own_columns(ds)` instead of `.//column`. Finish with one
> commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`
- `tests/tools/test_field_copies.py`

## WHAT

No new functions. Signatures stay as they are:

```python
def _resolve_field_full(simple_name: str, ds_elem: etree._Element, ds_name: str) -> dict[str, Any] | None
def _find_column_in_ds(ds: etree._Element, field_name: str, *, ignore_case: bool = False) -> etree._Element | None
```

## HOW

- `_resolve_field_full`: `columns = ds_elem.findall("column") + _own_columns(ds_elem)`.
- `_find_column_in_ds`: `for col in ds.findall("column") + _own_columns(ds):`.
- Update both comments/docstrings: direct columns first, then the other nested columns, never the
  copies in `<datasource-dependencies>`.
- Callers stay unchanged: each already returns an error when the lookup gives `None`.

## ALGORITHM

```
columns = direct <column> children of ds, then _own_columns(ds)
for each match rule (unchanged):
    return the first column that matches
return None
```

## DATA

Unchanged: the info dict of `_resolve_field_full`, the column element (or `None`) of
`_find_column_in_ds`.

## TESTS

`tests/tools/test_field_copies.py`:

- `test_name_only_a_copy_uses_is_an_error_and_changes_nothing`, parametrized; every row on
  `COPIES_TWB` with `datasource_name="Sales"`:
  - `tableau_hide_field`, `field_name="Goal"` (`_find_column_in_ds`);
  - `tableau_set_field_description`, `field_name="Threshold"`, `description="x"` (this made the
    workbook invalid);
  - `tableau_create_worksheet`, `worksheet_name="New"`, `rows=["Goal"]`, `cols=[]`
    (`_resolve_field_full`).

  Assert: the reply starts with `"Error"`, and `_check_path(str(path)) not in
  state.context.workbooks` (a modifying tool stores a workbook only on success, so nothing
  changed, the copy included).
- `test_reorder_shelves_keeps_parameter_ref`: `tableau_reorder_shelves` on `COPIES_TWB`, Sheet 1,
  `rows=["[Parameters].[Parameter 1]"]`. The reply is not an error, and the cached Sheet 1's
  `<rows>` text is `[Parameters].[Parameter 1]`. It guards a constraint of the issue and passes
  before and after this step's change. Precondition: if it already fails before the change,
  write one line to `pr_info/.blocked.txt` and stop.

Existing tests that pin the fallback and must keep passing: `tests/test_xml_helpers.py`
(`test_resolve_field_full_prefers_direct_column`), `tests/tools/test_encodings.py`
(`test_raw_connection_column_gets_one_clean_dependency`).

Slow or integration tests: none.
