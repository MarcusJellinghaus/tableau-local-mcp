# Step 4 — Join an existing filter

## LLM prompt

> Read `pr_info/steps/summary.md`, `pr_info/steps/step_4.md` and issue #266 ("Without
> `values`"). Implement step 4 only, tests first. It builds on step 3. Keep the project's
> checks passing.

## WHERE

- `src/tableau_local_mcp/filter_sharing.py`, `tools/filters_worksheet.py`
- `docs/architecture/architecture.md`

## WHAT

- `filter_sharing.py`: `_existing_filter(sheets, info) -> tuple[Element, Element]` — the
  worksheet and `<filter>` to copy.
- `filters_worksheet.py`: with `shared_worksheet_names`, no `values` and mode `include`, use
  it instead of building a filter. Docstring and `values` description say so.

## HOW

- The join's checks, placement and reply sentences live in `filter_sharing.py`, as in step 3.
  `tools/filters_worksheet.py` must stay ≤600 lines.
- `mode='exclude'` without `values` is refused as an unused input (the copied filter decides
  include or exclude); it never joins.
- Before placing, resolve `info` again from the template's `column` (`_resolve_sheet_field`)
  and pass that to `_share_filter`, not the `info` of the input, so each target sheet gets
  dependencies and card cleanup for the template's column instance. Refuse when the resolved
  `qualified_ref` differs from the template's `column` (e.g. a legacy ref).
- Find filters with `field_lookup._same_field(info["qualified_ref"],
  legacy_ref=_legacy_ref(info))` over all named sheets.
- Number: the template's own `filter-group`, else `_next_filter_group`.
- Placement is `_share_filter` from step 3.
- For `_sharing_note`, pass only removed filters whose `filter-group` differs from the used
  number.

## ALGORITHM

```
found = [(ws, f) for ws in sheets for f in view filters on the field]
refuse if none
refuse if any is not categorical, or has a groupfilter function outside
    {level-members, member, union, except, range}
refuse if contents differ (canonical XML without filter-group, whitespace stripped)
    or more than one filter-group number
return the one with a number, else the first
```

## DATA

The whole `<filter>` element is copied. Reply adds `Copied from 'A'.` and, when sheets that
weren't named have the number too, `Shared by 'A', 'B', 'C'.` (`_shared_sheets`).

## TESTS

- `tests/tools/test_shared_filter_join.py`: join an unshared filter (new number); add a sheet
  later to a shared one (number kept, unnamed members stay); identical unshared filters on two
  sheets join; refused: none, different content, two group numbers, quantitative, relative
  date, Top N, condition, sheet of another data source, `mode='exclude'` without `values` —
  workbook unchanged.
- Same file, template whose column differs from the input's: by suffix, every target sheet
  gets the template's column, its column instance and no card cleanup for another instance;
  a legacy ref is refused, workbook unchanged.
- `tests/schema_cases/cases_filters.py`, `reply_cases_filters.py` + snapshots.
- Slow or integration tests: none.
