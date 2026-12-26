# Step 2: `_find_column_in_ds` finds fields stored only in the connection; property tools stay "not found"

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of issue #93.
> Step 1 (`_field_column`, `_field_candidates`, `_resolve_field_full`) is done. Write the tests first,
> then the code. One commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py` — changed `_find_column_in_ds`, new `_find_own_column`
- `src/tableau_local_mcp/tools/field_properties.py` — `tableau_hide_field`,
  `tableau_set_field_description`, `tableau_set_default_aggregation`, `tableau_convert_field_role`,
  `tableau_set_geo_role` call `_find_own_column` instead of `_find_column_in_ds`
- `src/tableau_local_mcp/tools/field_organization.py` — `tableau_add_alias` calls `_find_own_column`
  (the folder and table-calculation tools keep `_find_column_in_ds`)
- `src/tableau_local_mcp/tools/formatting.py` — `tableau_format_field` calls `_find_own_column`
- `docs/architecture/architecture.md` — `xml_helpers.py` bullet
- Tests: `tests/test_xml_helpers.py`, `tests/tools/test_sample_fields.py`

## WHAT

```python
def _find_column_in_ds(
    ds: etree._Element, field_name: str, *, ignore_case: bool = False
) -> etree._Element | None: ...          # signature unchanged

def _find_own_column(
    ds: etree._Element, field_name: str, *, ignore_case: bool = False
) -> etree._Element | None:
    """The column a tool may write a field property on: only one that is part of the tree."""
```

Each of the seven tools keeps its current `ignore_case` argument; only the function name changes.
Remove `_find_column_in_ds` from an import list where it is no longer used.

## ALGORITHM

`_find_column_in_ds`:
```
wanted = field_name.lower() if ignore_case else field_name
if not wanted: return None                       # blank input never matches a caption-less column
for col in _field_candidates(ds):                # role first (direct first), then raw
    cap = col.get("caption", ""); name = col.get("name", "")
    name = name.strip("[]") if col.get("role") else name      # raw name as it stands
    (lower both when ignore_case)
    if wanted in (cap, name): return col if col.get("role") else _field_column(col)
return None
```
The role filter (`if not col.get("role"): continue`) goes away. Update the docstring.

`_find_own_column`:
```
col = _find_column_in_ds(ds, field_name, ignore_case=ignore_case)
return col if col is not None and col.getparent() is not None else None
```

## DATA

`_find_column_in_ds(ds, "Amount")` on the sample returns the detached
`<column datatype='real' name='[Amount]' role='measure' type='quantitative'/>`;
`_find_own_column(ds, "Amount")` returns None there and the existing column where one has a role.

## TESTS

`tests/test_xml_helpers.py`:
- Raw-only field: `_find_column_in_ds` returns a new column with role and bracketed name,
  `getparent() is None`, raw column unchanged; also with `ignore_case=True`.
- A nested column with a role is returned before a raw column of the same name that comes earlier in
  document order.
- Blank `field_name` returns None on a datasource with raw columns.
- `_find_own_column`: None for a raw-only field, the tree's own column for a direct column.
- The existing `test_find_column_in_ds_ignore_case` and `_ref_matches_field` tests keep passing.

`tests/tools/test_sample_fields.py` (fixture from step 1). Size rule from step 1: if the file gets close
to 600 lines, put these cases (lookup-only tools and the #95 tools) into a second test file and share
the `sample` fixture through `tests/tools/conftest.py` or a shared helper module:
- Lookup-only tools succeed on sample fields, are schema valid and leave the raw columns unchanged
  (read each tool's input model for the smallest valid call):
  - `tableau_add_relative_date_filter` on `Order Date`
  - `tableau_add_datasource_filter` on `Region` (filter `column='[Region]'`)
  - `tableau_add_sort` on `Product`, natural and by field `Amount`
  - `tableau_organize_folders` with `Amount`, `Region` → folder items `[Amount]`, `[Region]`
  - `tableau_add_table_calculation` with `addressing="Region"`
  - `tableau_add_group` on `Product` (calculation `column='[Product]'`)
  - `tableau_add_bin` on `Amount` (calculation `formula='[Amount]'`)
  - `tableau_add_set` on `Product`: with `members`, and with `top_n` / `top_by_field="Amount"`
    (expression `SUM([Amount])`)
- The seven #95 tools on a sample field (parametrized): the reply is an error saying "not found", and
  the workbook is unchanged (no cached entry, or the cached tree serializes as before).

Slow / integration tests: none.
