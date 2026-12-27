# Summary: a measure stays in Measure Values when the sheet also sorts, filters or encodes by it (#200)

## Problem

`_measure_values` (`src/tableau_local_mcp/field_uses.py`) gives the measures a sheet shows
through Measure Values. For a sheet without a Measure Names filter it takes the
quantitative column instances of the sheet's `<datasource-dependencies>` and drops every
instance that a shelf, encoding, view filter or sort uses. A sort, a range filter or an
encoding on `SUM(Amount)` uses the same instance `[sum:Amount:qk]` that Measure Values
shows, so Amount drops out of the list:

| | Label of Sheet 1 in `tableau_describe_workbook` |
|---|---|
| Before `tableau_add_sort` | `Measure Values (row count, SUM(Amount))` |
| After | `Measure Values (row count)` |

`worksheet_view` (describe overview, details, the `describe` command) and `_Scanner`
(`tableau_get_field_dependencies`, the removal check) read this one function.

## Design change

Only `_measure_values` changes. The Measure Names filter branch stays as it is.

For a sheet without a Measure Names filter, the list gets one repair pass:

1. Today's list: the quantitative instances that nothing else uses, in file order.
2. The sheet's measures: the `<column role='measure'>` copies in its
   `<datasource-dependencies>`, keyed by (datasource, column name). A column without a
   copy is no measure. So a continuous date instance (relative date filter) is never put
   back, and the existing tests, whose dependencies hold no `<column>` copies, stay valid.
3. A measure that has no instance left in the list gets one of its used instances back:
   the `Sum` one first, else the `User` one (`usr:`, an aggregated calculation), else the
   first in file order. A stable `sorted` with the key
   `derivation not in ("Sum", "User")` gives exactly this order.
4. The result keeps file order (`row count, SUM(Amount)`).

Why it holds: without a Measure Names filter Tableau shows every measure of the sheet in
Measure Values, so a measure on the sheet is always among them. A measure that still has
an unused instance gets no extra one, so sorting by `AVG(Amount)` while `SUM(Amount)` is
shown does not add the average (decision 3).

What follows from it without further changes:

- describe (overview, details, the `describe` command) lists the measure again
- `tableau_get_field_dependencies` names the sort and `Measure Values (sum)`
- removing a calculated field that such a sheet is sorted by is refused as today, and the
  reply names both uses; `field_removal.py` stays unchanged (decision 4)

Not part of this change: listing measures from the datasource (decision 2), instances
left behind after removing a filter or sort, and Measure Names filters that exclude
members (decision 5).

## Files

Modified:

- `src/tableau_local_mcp/field_uses.py`: `_measure_values` gets the repair pass and an
  updated docstring (the file has 584 of 600 lines; the change needs about 12)
- `docs/architecture/architecture.md`: the description of `_measure_values`
- `tests/test_field_uses_scan.py`: unit tests of the repair
- `tests/tools/test_describe_workbook_visuals.py`: the sample, sorted, still lists both
  measures
- `tests/tools/test_field_dependencies.py`: Amount on the sorted sample is used by the
  sort and by Measure Values

Created: none.

## Steps

1. Repair pass in `_measure_values`, its unit tests, docstring and architecture doc.
2. Tool tests on `demo.twbx` sorted by `SUM(Amount)`: describe and field dependencies
   (case FILT-06).
