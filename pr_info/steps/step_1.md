# Step 1: a measure the sheet uses stays in Measure Values

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`).
Write the tests first and see them fail, then change `_measure_values`. Change no other
function. One commit: tests, implementation, docstring and architecture doc.

## WHERE

- `src/tableau_local_mcp/field_uses.py`: function `_measure_values`
- `docs/architecture/architecture.md`: the `field_uses.py` paragraph, the sentence on
  `_measure_values`
- `tests/test_field_uses_scan.py`: new tests next to
  `test_measure_values_without_filter_are_the_unused_measures`

## WHAT

Signature unchanged:

```python
def _measure_values(root: etree._Element, ws: etree._Element) -> list[tuple[str, str]]:
```

Only the branch for a sheet without Measure Names members changes (after
`used = {...}`). No new function, no new import, no new module.

## HOW

No change to the callers: `worksheet_view._worksheet_info` (describe) and
`_Scanner._measure_values` (field uses, removal check) read the corrected list.

## ALGORITHM

```
quantitative = [(deps datasource, inst) for each quantitative column-instance in the view's deps]
measures = {(deps datasource, column name) for each <column role='measure'> in the view's deps}
shown = {(ds, inst name) for (ds, inst) in quantitative if (ds, inst name) not in used}
covered = {(ds, inst column) for (ds, inst) in quantitative if (ds, inst name) in shown}
for ds, inst in sorted(quantitative, key=lambda q: q[1].get("derivation") not in ("Sum", "User")):
    if (ds, inst column) in measures and not in covered: add (ds, inst name) to shown and (ds, inst column) to covered
return [c for c in dict.fromkeys(names of quantitative, in file order) if c in shown]
```

The stable sort puts `Sum` and `User` instances first and keeps file order among the
rest.

## DATA

Unchanged: `list[tuple[str, str]]`, (datasource name, bracketed instance name) per
measure, file order, no duplicates; `[]` for a sheet without Measure Values.

Docstring: say that without members the measures are the quantitative instances no
shelf, encoding, view filter or sort uses, plus, for each measure of the sheet
(`role='measure'` in its dependencies) that has none of these, one of its used instances:
the sum or `usr:` one first, else the first in file order. Architecture doc: the same in
one clause.

## TESTS

`tests/test_field_uses_scan.py`, with the existing helpers `_book`, `_deps`, `_instance`,
`_panes`, `_MULTIPLE_TEXT`, `_sheet_1`, `_uses`. Add a small helper for a `<column>` copy
in the dependencies, e.g.
`"<column datatype='real' name='[Amount]' role='measure' type='quantitative' />"`.

1. `test_measure_values_keep_a_measure_the_sheet_also_uses`, parametrized over the other
   use of `[federated.x].[sum:Amount:qk]`:
   - sort: `<computed-sort column='[federated.x].[none:Region:nk]' direction='DESC'
     using='[federated.x].[sum:Amount:qk]' />` in the view
   - range filter: `<filter class='quantitative'
     column='[federated.x].[sum:Amount:qk]' included-values='in-range' />` in the view
   - colour: `<color column='[federated.x].[sum:Amount:qk]' />` in the pane next to
     `_MULTIPLE_TEXT`

   Dependencies: the Amount and Region `<column>` copies, the sum instance and the Region
   instance. Assert `_measure_values(...) == [("federated.x", "[sum:Amount:qk]")]` and
   that `("use", "sheet", "Sheet 1", "Measure Values (sum)")` is in `_uses(root)`.
2. `test_measure_values_add_no_other_instance`, parametrized:
   - sorted by the average: Amount copy, sum and avg instances, a computed sort using
     `[federated.x].[avg:Amount:qk]`; expected `[("federated.x", "[sum:Amount:qk]")]`
   - continuous date filter: Amount copy and sum instance, an
     `<column datatype='date' name='[Order Date]' role='dimension' type='ordinal' />`
     copy, a `quantitative` instance `[none:Order Date:qk]` (derivation `None`) and a
     `quantitative` filter on it; expected `[("federated.x", "[sum:Amount:qk]")]`

   These synthetic-XML unit tests are enough for the issue's "sorted by the average"
   and "continuous date filter" cases; no `demo.twbx` tool test is added for them.

The existing tests stay unchanged and must pass, among them
`test_measure_values_without_filter_are_the_unused_measures`,
`test_measure_values_of_the_sample`, `tests/test_field_uses_places_sheet.py`,
`tests/test_worksheet_view.py` and `tests/tools/test_describe_workbook_visuals.py`.

Slow or integration tests: none.
