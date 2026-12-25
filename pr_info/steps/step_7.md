# Step 7 — `filters_datasource.py`: add and remove datasource filters correctly

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_7.md`). Implement step 7 only:
> write the tests in `tests/tools/test_filters_datasource.py` (new) and `tests/test_schemas.py` first, see them fail,
> then change `src/tableau_local_mcp/tools/filters_datasource.py`. All checks must pass; finish with one
> commit.

## WHERE

- `src/tableau_local_mcp/tools/filters_datasource.py`
- `tests/tools/test_filters_datasource.py` (new; uses the `write_twb` and `run_tool` fixtures),
  `tests/test_schemas.py` (uses `run_tool`)

## WHAT

`tableau_add_datasource_filter`, `tableau_remove_datasource_filter` (signatures unchanged).

## HOW

Imports: add `_find_column_in_ds`, `_ref_matches_field` from `xml_helpers`.

`tableau_add_datasource_filter`:
- `col = _find_column_in_ds(ds, params.field_name, ignore_case=True)`; `None` →
  `Error: Field 'X' not found in datasource '…'.`
- `field_ref = col.get("name")` (internal name, bracketed) instead of `f"[{params.field_name}]"`.
- Check that one of include/exclude/min/max is given **before** changing anything (move the final
  `else` error up).
- Remove existing `ds.findall("filter")` whose `column == field_ref`, then insert as today via
  `_insert_in_ds_order(ds, "filter")`.
- Range: `etree.SubElement(filter_elem, "min").text = …` / `"max"` instead of attributes.

`tableau_remove_datasource_filter`:
- `ds, _ = _find_datasource(tree, params.datasource_name)` instead of the loop over `.//datasource`.
- With `field_name`: remove filters where `_ref_matches_field(ds, filt.get("column", ""), params.field_name)`;
  without: remove all direct `filter` children.

## ALGORITHM

```
ds, cap = _find_datasource(tree, params.datasource_name)
if no criteria: return error
col = _find_column_in_ds(ds, field, ignore_case=True); if None: return error
for f in ds.findall("filter"): if f.get("column") == col.get("name"): ds.remove(f)
filter_elem = _insert_in_ds_order(ds, "filter"); fill as today (range → <min>/<max> children)
```

## DATA

Replies unchanged on success; new error texts. Range filter XML:
`<filter class="quantitative" column="[Amount]" included-values="in-range"><min>1</min><max>9</max></filter>`.

## TESTS

`tests/tools/test_filters_datasource.py`:
- Add, caption `Amount` of `[Amount_1]` → `column="[Amount_1]"`; unknown field → error, no filter added.
- Add twice on the same field → exactly one filter on that field.
- Add range → `<min>`/`<max>` children, no `min`/`max` attributes.
- Remove without `datasource_name`, two datasources with one filter each → error listing both; both
  filters stay (fails today: both removed).
- Remove `Sales` with filters on `[Sales]` and `[Sales Target]` → only `[Sales]` removed.
- Remove by caption of a calculated field (`Profit Ratio` → `[Calculation_1]`) → removed.

`tests/test_schemas.py`:
- On `workbook_with_sheet`: categorical and range `tableau_add_datasource_filter` →
  `schema_errors(path) == []`.

Slow / integration tests: none.
