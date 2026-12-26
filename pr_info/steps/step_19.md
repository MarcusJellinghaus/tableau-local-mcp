# Step 19: sets

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 19 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/sets.py` (`tableau_add_set`, `tableau_list_sets`)
- Tests: `tests/schema_cases/cases_datasource.py`, `tests/tools/test_sets.py` (new)

## WHAT

- `field_name` and `top_by_field` resolve with `_find_column_in_ds(ds, name,
  ignore_case=True)`; unknown → `Error`. Members' `level` is the internal name.
- `top_direction` must be `top` or `bottom`, else `Error`.
- Top N form:

```xml
<groupfilter count='5' end='top' function='end' units='records'>
  <groupfilter direction='DESC' expression='SUM([Amount])' function='order'>
    <groupfilter function='level-members' level='[Region]'/>
  </groupfilter>
</groupfilter>
```

- `expression`: `SUM([<by internal>])`; a calculated measure (column with a `<calculation>`,
  `usr:`) is already aggregated and is used alone: `[Calculation_1]`.
- `tableau_list_sets` Top N: **Field** = `level` of the inner `level-members`, **Ranked by** =
  `expression` of the `order` groupfilter (falls back to the old attributes).

## HOW

- Keep `ui-builder='filter-group'` on `<group>` (the list tool finds sets by it).
- `end` = `top_direction`; `direction='DESC'` for both ends (TK, checked in Tableau after merge).

## ALGORITHM

```
field = resolve(field_name); by = resolve(top_by_field) when top_n
expr = by.name if by has <calculation> else f"SUM({by.name})"
end = SubElement(group, "groupfilter", count=str(top_n), end=top_direction, function="end", units="records")
order = SubElement(end, "groupfilter", direction="DESC", expression=expr, function="order")
SubElement(order, "groupfilter", function="level-members", level=field.name)
```

## DATA

Replies as today.

## TESTS

- Cases: manual set on `region`; Top 5 by Amount; Bottom 3 by Profit Ratio (xpath on
  `@expression='[Calculation_1]'`).
- `test_sets.py`: `top_direction='up'` → `Error`; unknown field → `Error`;
  `tableau_list_sets` shows field `[Region]` and ranking `SUM([Amount])`.
- `tests/test_failed_calls.py` case `set_empty` and `tests/test_round_trips.py` case `set`
  still pass.
- Slow / integration tests: none.
