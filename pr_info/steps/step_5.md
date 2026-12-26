# Step 5: `tableau_get_field_dependencies` lists formulas under their owner

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md`: add this step's
> test to `tests/tools/test_field_dependencies.py`, then make the calculated-fields section of
> `tableau_get_field_dependencies` skip the copies. Finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/field_dependencies.py`
- `tests/tools/test_field_dependencies.py`

## WHAT

No new functions; `tableau_get_field_dependencies` keeps its signature and docstring.

## HOW

- `field_dependencies.py` imports `_own_columns` from `tableau_local_mcp.xml_helpers`, next to
  `_SORT_TAGS`.
- In the "Calculated fields that reference this field" loop: `for col in _own_columns(ds):`
  instead of `ds.findall(".//column")`.
- The name-map loop at the top stays on `.//column`: a copy's caption and name still count as
  names of the field.

## ALGORITHM

```
for ds in the workbook's datasources, skipping Parameters:
    for col in _own_columns(ds):           # copies skipped
        formula = the column's calculation, if any
        if formula mentions the field and col is not the field: record (ds caption, col, formula)
```

## DATA

Unchanged report format: `- **<calc>** (<datasource caption>)` lines.

## TESTS

`tests/tools/test_field_dependencies.py` (imports `COPIES_TWB` from `schema_cases.schema_case`,
next to `BASE_TWB`):

- `test_field_dependencies_lists_copied_formula_under_owner`:
  `tableau_get_field_dependencies` on `COPIES_TWB` with `field_name="Target"`. The reply contains
  `- **Goal** (Targets)` and not `- **Goal** (Sales)`.

The existing tests in the same file keep passing.

Slow or integration tests: none.
