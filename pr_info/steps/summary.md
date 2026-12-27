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
   back, and the unit tests of `tests/test_field_uses_scan.py`, whose dependencies hold no
   `<column>` copies, keep their results. `BASE_TWB` Sheet 1 does hold an `[Amount]`
   `role='measure'` copy with `SUM(Amount)` on cols, so the
   `measure_values_aggregated_calc` place case in `tests/test_field_uses_places_sheet.py`
   now also lists `[sum:Amount:qk]`; it still passes because it checks only that its
   expected use is among the uses found.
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
- removing a calculated field that such a sheet is sorted by is refused as today; the
  reply names the sort in its "first remove it from" line and Measure Values in its
  "no tool can change it" note; `field_removal.py` stays unchanged (decision 4, tested in
  step 2)

Not part of this change: listing measures from the datasource (decision 2), instances
left behind after removing a filter or sort, and Measure Names filters that exclude
members (decision 5).

## Files

Modified:

- `src/tableau_local_mcp/field_uses.py`: `_measure_values` gets the repair pass and an
  updated docstring (the file has 584 of 600 lines; the change needs about 12). If the
  file goes over 600 lines, shorten the `measures`/`covered` comprehensions and tighten
  the docstring; no allowlist entry, no new module.
- `docs/architecture/architecture.md`: the description of `_measure_values`
- `tests/test_field_uses_scan.py`: unit tests of the repair
- `tests/tools/test_describe_workbook_visuals.py`: the sample, sorted, filtered or
  coloured by Amount, still lists both measures
- `tests/tools/test_field_dependencies.py`: Amount on that sample is used by Measure
  Values and by the sort, filter or colour
- `tests/tools/test_calc_field_remove.py`: removing a calculated field the sample is
  sorted by is refused, naming the sort and Measure Values

Created: none.

## Steps

1. Repair pass in `_measure_values`, its unit tests, docstring and architecture doc.
2. Tool tests on `demo.twbx` sorted, filtered or coloured by `SUM(Amount)`: describe and
   field dependencies (case FILT-06); the removal refusal of decision 4.
