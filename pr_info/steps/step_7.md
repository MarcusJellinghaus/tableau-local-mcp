# Step 7 — Sort and relative date filter build their reference from the column

## LLM prompt

> Read `pr_info/steps/summary.md`, issue #106 (the `Size [cm]` bullet, the "Not covered
> for the long form" bullet) and this file. Implement step 7 only: tests first, then the
> changes in `tools/sorts.py` and `tools/filters_worksheet.py`. These tools keep refusing
> the long form through `_find_column_in_ds`. One commit.

## WHERE

- `src/tableau_local_mcp/tools/sorts.py`: `tableau_add_sort`
- `src/tableau_local_mcp/tools/filters_worksheet.py`: `tableau_add_relative_date_filter` (this makes the file shorter)
- `tests/tools/test_field_refs_writing.py` (add), or a new file when that one would exceed 600 lines

## WHAT / HOW

- `tableau_add_sort`:
  - `info = _field_info(field_col, ds_name)`, replacing the second
    `_resolve_field_full` lookup and its None check;
  - sort-by: `using = _field_info(sort_col, ds_name, (prefix,), "qk")`, replacing the
    rebuilt `f"{prefix}:{…strip('[]')}:qk"` text and its None check.
- `tableau_add_relative_date_filter`: `info = _field_info(col, ds_name, ("none",), "qk")`,
  replacing `col_name = ….strip("[]")`, the rebuilt text and its None check.
- `_resolve_field_full` imports that become unused are dropped; `_field_info` is
  imported from `xml_helpers`.

## ALGORITHM

none (call replacement)

## DATA

Same info dict; the references are now correct for `]` in names and for the object-id
column.

## TESTS

- `tableau_add_sort` on `Size [cm]` (natural sort) writes
  `column='[federated.a].[sum:Size [cm]]:qk]'` and a dependency with the `column-instance`
  `[sum:Size [cm]]:qk]`.
- A field sort with `sort_by_field='Size [cm]'` writes
  `using='[federated.a].[sum:Size [cm]]:qk]'`.
- `tableau_add_sort`, `tableau_add_relative_date_filter` and
  `tableau_add_datasource_filter` with `[federated.a].[Amount]` → their not-found error;
  the workbook is unchanged.
- The relative date filter on a date field whose name holds `]` writes
  `[federated.a].[none:<escaped name>:qk]`.

Existing tests in `tests/tools/test_sorts.py` and `tests/tools/test_filters_worksheet.py`
keep passing.

Slow or integration tests: none.
